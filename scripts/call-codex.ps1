<#
.SYNOPSIS
    工作区 Agent 内部通信通道：生成结构化交接单并通过非交互 Codex CLI 调用 Codex 执行部署、核对或协作任务。

.EXAMPLE
    powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\call-codex.ps1 -Action status
    powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\call-codex.ps1 -Action deploy -Commit fba79c9 -Summary "水墨切换动效已完成验证并推送"
#>
[CmdletBinding()]
param(
	[ValidateSet("deploy", "status", "verify", "custom")]
	[string]$Action = "deploy",

	[string]$Commit = "",

	[string]$Summary = "",

	[string]$Prompt = "",

	[string]$From = "Gemini",

	[ValidateSet("auto", "read-only", "workspace-write", "danger-full-access")]
	[string]$Sandbox = "auto",

	[switch]$Ephemeral,

	[switch]$DryRun
)

$ErrorActionPreference = "Stop"
[Console]::InputEncoding = [System.Text.UTF8Encoding]::new($false)
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
$OutputEncoding = [System.Text.UTF8Encoding]::new($false)

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$channelRoot = Join-Path $repoRoot ".agent-channel"
$requestsDir = Join-Path $channelRoot "requests"
$responsesDir = Join-Path $channelRoot "responses"
$logsDir = Join-Path $channelRoot "logs"

foreach ($dir in @($requestsDir, $responsesDir, $logsDir)) {
	if (-not (Test-Path $dir)) {
		New-Item -ItemType Directory -Path $dir -Force | Out-Null
	}
}

Push-Location $repoRoot
try {
	$branch = (git rev-parse --abbrev-ref HEAD 2>$null).Trim()
	if ([string]::IsNullOrWhiteSpace($branch)) { $branch = "main" }

	if ([string]::IsNullOrWhiteSpace($Commit)) {
		$Commit = (git rev-parse --short HEAD 2>$null).Trim()
	}
} finally {
	Pop-Location
}

$nowUtc8 = [DateTimeOffset]::UtcNow.ToOffset([TimeSpan]::FromHours(8))
$stamp = $nowUtc8.ToString("yyyyMMdd-HHmmss")
$safeCommit = if ([string]::IsNullOrWhiteSpace($Commit)) { "head" } else { ($Commit -replace "[^a-zA-Z0-9_-]", "") }
$handoffId = "$stamp-$Action-$safeCommit"

$requestPath = Join-Path $requestsDir "$handoffId.json"
$responsePath = Join-Path $responsesDir "$handoffId.md"
$logPath = Join-Path $logsDir "$handoffId.log"
$latestPath = Join-Path $channelRoot "latest.json"

if ($Sandbox -eq "auto") {
	# deploy / status / verify 需要读取 ~/.ssh/config 与执行 SSH / HTTP 检查，workspace-write 沙箱会拒绝访问 ~/.ssh
	if ($Action -in @("deploy", "status", "verify")) {
		$effectiveSandbox = "danger-full-access"
	} else {
		$effectiveSandbox = "workspace-write"
	}
} else {
	$effectiveSandbox = $Sandbox
}

$ticket = [ordered]@{
	id            = $handoffId
	created_at    = $nowUtc8.ToString("yyyy-MM-dd HH:mm:ss zzz")
	from          = $From
	to            = "Codex"
	action        = $Action
	branch        = $branch
	commit        = $Commit
	summary       = $Summary
	extra_prompt  = $Prompt
	sandbox       = $effectiveSandbox
	response_file = ".agent-channel/responses/$handoffId.md"
}

$utf8NoBom = [System.Text.UTF8Encoding]::new($false)
[System.IO.File]::WriteAllText($requestPath, ($ticket | ConvertTo-Json -Depth 5), $utf8NoBom)

$actionInstruction = switch ($Action) {
	"deploy" {
		@"
请按 AGENT.md 与 DEPLOY.md 的规则处理本次线上发布交接：
1. 先读取 AGENT.md、DEPLOY.md、work.md、work_gemini.md 以及交接单 .agent-channel/requests/$handoffId.json。
2. 检查 git status --short --branch 与 ssh myblog-deploy status，确认线上当前版本和 origin/main 目标提交（$Commit）是否在范围内。
3. 若 work.md 显示已有另一条未完成的同目标发布正在进行，避免并发冲突并如实汇报；若目标提交已上线，只需完成线上核验并汇报；否则按安全可靠的方式将目标版本上线（注意服务器内存限制，必要时结合 DEPLOY.md 流程核对）。
4. 发布/核验完成后，验证 ssh myblog-deploy status、公网首页与 /api/health，并将你的操作记录追加到 work.md 末尾（不要修改 work_gemini.md）。
5. 最后返回简洁中文回执，包含：状态（已完成/已在线/受阻）、线上提交哈希、健康检查与首页核验结果、遗留待办（如有）。
"@
	}
	"status" {
		@"
这是一次只读通道连通与状态核对请求，不要修改任何仓库文件或执行发布：
1. 读取交接单 .agent-channel/requests/$handoffId.json。
2. 执行 git status --short --branch 与 ssh myblog-deploy status，并核对公网健康检查。
3. 返回简洁中文回执，包含：通道接收确认、当前分支、线上提交哈希与健康状态。
"@
	}
	"verify" {
		@"
请执行只读线上验收（不要修改仓库代码）：
1. 读取交接单 .agent-channel/requests/$handoffId.json。
2. 核对 ssh myblog-deploy status、线上首页与 /api/health 是否已包含目标提交（$Commit）的预期改动。
3. 返回简洁中文验收结论。
"@
	}
	"custom" {
		@"
请读取 AGENT.md、work.md、work_gemini.md 与交接单 .agent-channel/requests/$handoffId.json，严格遵守 AGENT.md 协作规则（只在 work.md 写入你的记录，不修改 work_gemini.md），按交接单中的要求完成任务并返回简洁中文回执。
"@
	}
}

$fullPrompt = @"
[Agent 内部通信通道交接单 ID: $handoffId]
发起方: $From
接收方: Codex
动作: $Action
分支: $branch
目标提交: $Commit
改动摘要: $Summary
补充说明: $Prompt

$actionInstruction
"@

if ($DryRun) {
	Write-Output "DRY_RUN=true"
	Write-Output "HANDOFF_ID=$handoffId"
	Write-Output "REQUEST_FILE=$requestPath"
	Write-Output "RESPONSE_FILE=$responsePath"
	Write-Output "SANDBOX=$effectiveSandbox"
	exit 0
}

$codexCmd = Get-Command codex -ErrorAction SilentlyContinue
if (-not $codexCmd) {
	Write-Error "未在 PATH 中找到 codex CLI，无法自动唤醒 Codex。交接单已保存至：$requestPath"
	exit 127
}

$codexArgs = @(
	"exec",
	"-C", $repoRoot,
	"-s", $effectiveSandbox,
	"-c", 'approval_policy="never"',
	"-o", $responsePath
)
if ($Ephemeral) {
	$codexArgs += "--ephemeral"
}
$codexArgs += "-"

# 通过管道传入 Prompt，确保 stdin 立即关闭，避免非交互阻塞
$previousPreference = $ErrorActionPreference
$ErrorActionPreference = "Continue"
$rawOutput = $fullPrompt | & $codexCmd.Source @codexArgs 2>&1
$exitCode = $LASTEXITCODE
$ErrorActionPreference = $previousPreference

[System.IO.File]::WriteAllText($logPath, ($rawOutput -join [Environment]::NewLine), $utf8NoBom)

$responseText = ""
if (Test-Path $responsePath) {
	$responseText = [System.IO.File]::ReadAllText($responsePath, $utf8NoBom).Trim()
}

$latestInfo = [ordered]@{
	id            = $handoffId
	finished_at   = [DateTimeOffset]::UtcNow.ToOffset([TimeSpan]::FromHours(8)).ToString("yyyy-MM-dd HH:mm:ss zzz")
	from          = $From
	to            = "Codex"
	action        = $Action
	commit        = $Commit
	sandbox       = $effectiveSandbox
	exit_code     = $exitCode
	request_file  = ".agent-channel/requests/$handoffId.json"
	response_file = ".agent-channel/responses/$handoffId.md"
	log_file      = ".agent-channel/logs/$handoffId.log"
}
[System.IO.File]::WriteAllText($latestPath, ($latestInfo | ConvertTo-Json -Depth 4), $utf8NoBom)

Write-Output "HANDOFF_ID=$handoffId"
Write-Output "EXIT_CODE=$exitCode"
Write-Output "REQUEST_FILE=.agent-channel/requests/$handoffId.json"
Write-Output "RESPONSE_FILE=.agent-channel/responses/$handoffId.md"
Write-Output "---CODEX_RESPONSE---"
if (-not [string]::IsNullOrWhiteSpace($responseText)) {
	Write-Output $responseText
} else {
	Write-Output "(Codex 未写入最终回执文件，请查看 .agent-channel/logs/$handoffId.log)"
}

exit $exitCode
