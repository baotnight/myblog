"""Build an already pushed revision locally and upload it using the workspace SSH key."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from urllib.request import ProxyHandler, build_opener
import uuid


ROOT = Path(__file__).resolve().parents[1]
SITE = "https://112.126.71.29"
SSH = [
    "ssh", "-T", "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=yes",
    "-o", "ClearAllForwardings=yes", "-o", "ConnectTimeout=10",
    "-o", "ServerAliveInterval=10", "-o", "ServerAliveCountMax=3", "myblog-deploy",
]


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def online_revision():
    status = subprocess.check_output([*SSH, "status"], text=True, encoding="utf-8", timeout=30)
    match = re.search(r"^current=([0-9a-f]{40})$", status, re.MULTILINE)
    if not match or "active" not in status.splitlines():
        raise RuntimeError("Cannot determine the active blog revision.")
    return match[1]


def check_public_site():
    client = build_opener(ProxyHandler({}))
    with client.open(SITE + "/api/health", timeout=12) as response:
        if json.load(response).get("ok") is not True:
            raise RuntimeError("Public health check failed.")
    with client.open(SITE + "/", timeout=12) as response:
        if response.status != 200 or b"<html" not in response.read().lower():
            raise RuntimeError("Public homepage check failed.")
    print(f"OK {SITE}/ and /api/health")


def build(directory, revision):
    source = directory / "source"
    source.mkdir()
    archive = directory / "source.tar"
    git("archive", "--format=tar", "-o", str(archive), revision)
    subprocess.run(["tar", "-xf", archive, "-C", source], check=True)

    pnpm = shutil.which("pnpm.cmd" if os.name == "nt" else "pnpm")
    if not pnpm:
        raise RuntimeError("Install pnpm before deploying.")
    for command in (["install", "--frozen-lockfile", "--prefer-offline"], ["check"], ["build"]):
        subprocess.run([pnpm, *command], cwd=source, check=True)

    dist = source / "dist"
    if not (dist / "server/entry.mjs").is_file() or not (dist / "client").is_dir():
        raise RuntimeError("Incomplete Astro build.")
    package = directory / "dist.tar.gz"
    with tarfile.open(package, "w:gz") as tar:
        tar.add(dist, arcname="dist")
    return package


def make_bundle(directory, base, revision):
    # A private ref pins the commit even if another agent pushes during the build.
    bundle = directory / "revision.bundle"
    ref = f"refs/myblog-upload/{uuid.uuid4().hex}"
    git("update-ref", ref, revision)
    try:
        git("bundle", "create", str(bundle), f"{base}..{ref}")
    finally:
        git("update-ref", "-d", ref, revision)
    return bundle


def upload(directory, base, revision, check_only):
    dist = build(directory, revision)
    bundle = make_bundle(directory, base, revision)
    payload = directory / "upload.bin"
    with payload.open("wb") as stream:
        fields = [base, revision]
        for path in (bundle, dist):
            with path.open("rb") as src:
                fields.extend([str(path.stat().st_size), hashlib.file_digest(src, "sha256").hexdigest()])
        stream.write((" ".join(fields) + "\n").encode("ascii"))
        for path in (bundle, dist):
            with path.open("rb") as src:
                shutil.copyfileobj(src, stream)

    action = "preflight-v1" if check_only else "prebuilt-v1"
    print(f"Uploading {payload.stat().st_size} bytes ({action})", flush=True)
    with payload.open("rb") as stream:
        subprocess.run([*SSH, action], stdin=stream, check=True, timeout=420)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--commit", default="HEAD", help="Pushed commit hash (default: local HEAD)")
    parser.add_argument("--check-only", action="store_true", help="Stage and discard without switching live")
    args = parser.parse_args()
    if args.commit != "HEAD" and not re.fullmatch(r"[a-fA-F0-9]{7,40}", args.commit):
        parser.error("--commit expects a Git hash or HEAD")
    revision = git("rev-parse", "--verify", args.commit + "^{commit}")
    base = online_revision()
    print(f"Live: {base}\nTarget: {revision}", flush=True)
    if revision == base:
        print("Already live. Skipping publish.")
    else:
        for older, newer, error in [
            (revision, "refs/remotes/origin/main", "Push the commit to origin/main or fetch it first."),
            (base, revision, "Target must include the live revision. Sync main first."),
        ]:
            if git("merge-base", older, newer) != older:
                raise RuntimeError(error)
        # pnpm caches dependencies per drive on this Windows workspace.
        with tempfile.TemporaryDirectory(prefix="myblog-build-", dir=ROOT.parent) as scratch:
            upload(Path(scratch), base, revision, args.check_only)
        if args.check_only:
            print("Preflight complete. No switch requested.")
            return
        if online_revision() != revision:
            raise RuntimeError("Live revision changed. Run ssh myblog-deploy status.")
    check_public_site()
    print(f"Live: {revision}")


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, OSError, ValueError, subprocess.SubprocessError) as error:
        sys.exit(f"Deployment failed: {error}")
