#!/usr/bin/python3 -I
"""Forced SSH command for myblog-deploy. Install as root, run as the blog user."""

import fcntl
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import signal
import subprocess
import sys
import tarfile
import tempfile
import time
from urllib.request import ProxyHandler, build_opener


STATE = Path("/srv/myblog/state")
LIVE = STATE / "live"
GIT = ["git", "--git-dir=" + str(STATE / "repository.git")]
RESTART = ["/usr/bin/sudo", "-n", "/usr/bin/systemctl", "restart", "myblog-web.service"]


def receive_file(stream, path, length, digest):
    remaining = int(length)
    if not 0 < remaining <= 256 * 1024 * 1024:
        raise ValueError("Invalid package size")
    checksum = hashlib.sha256()
    with path.open("wb") as output:
        while remaining:
            block = stream.read(min(1024 * 1024, remaining))
            if not block:
                raise ValueError("Upload interrupted")
            output.write(block)
            checksum.update(block)
            remaining -= len(block)
    if checksum.hexdigest() != digest:
        raise ValueError("Checksum mismatch: " + path.name)


def receive(stream, directory):
    signal.alarm(180)
    base, target, bundle_size, bundle_hash, dist_size, dist_hash = stream.readline(512).decode("ascii").split()
    if not all(re.fullmatch("[0-9a-f]{40}", value) for value in (base, target)):
        raise ValueError("Invalid Git revision")
    receive_file(stream, directory / "revision.bundle", bundle_size, bundle_hash)
    receive_file(stream, directory / "dist.tar.gz", dist_size, dist_hash)
    if stream.read(1):
        raise ValueError("Unexpected trailing data")
    signal.alarm(0)
    return base, target


def unpack_dist(archive, release):
    # Only materialize regular files under the fresh dist/ directory.
    (release / "dist").mkdir()
    with tarfile.open(str(archive), "r|gz") as tar:
        for member in tar:
            parts = PurePosixPath(member.name).parts
            if not parts or parts[0] != "dist" or ".." in parts:
                raise ValueError("Invalid dist path")
            path = release.joinpath(*parts)
            if member.isdir():
                path.mkdir(parents=True, exist_ok=True)
            elif member.isfile():
                path.parent.mkdir(parents=True, exist_ok=True)
                with tar.extractfile(member) as src, path.open("xb") as output:
                    shutil.copyfileobj(src, output)
            else:
                raise ValueError("Unsupported archive member")
    if not (release / "dist/server/entry.mjs").is_file() or not (release / "dist/client").is_dir():
        raise ValueError("Incomplete Astro build")


def stage(directory, base, target):
    # The first offline release may only be present as an unreferenced object.
    subprocess.run(GIT + ["update-ref", "refs/myblog/live", base], check=True)
    heads = subprocess.check_output(GIT + ["bundle", "unbundle", str(directory / "revision.bundle")])
    if not re.fullmatch(target.encode() + rb" refs/myblog-upload/[a-f0-9]{32}\n", heads):
        raise ValueError("Unexpected bundle revision")
    subprocess.run(GIT + ["merge-base", "--is-ancestor", base, target], check=True)
    release = directory / "release"
    release.mkdir()
    source = directory / "source.tar"
    subprocess.run(GIT + ["archive", "-o", str(source), target], check=True)
    subprocess.run(["tar", "-xf", str(source)], cwd=str(release), check=True)
    subprocess.run(
        ["pnpm", "install", "--offline", "--frozen-lockfile", "--store-dir", str(STATE / "pnpm-store")],
        cwd=str(release), check=True, timeout=120, stdin=subprocess.DEVNULL,
    )
    unpack_dist(directory / "dist.tar.gz", release)
    with (release / ".commit").open("x") as marker:
        marker.write(target + "\n")
    return release


def restart_and_wait():
    subprocess.run(RESTART, check=True, timeout=45)
    client = build_opener(ProxyHandler({}))
    for _ in range(20):
        try:
            with client.open("http://127.0.0.1:14321/api/health", timeout=2) as response:
                healthy = json.load(response).get("ok") is True
            with client.open("http://127.0.0.1:14321/", timeout=3) as response:
                if healthy and response.status == 200 and b"<html" in response.read().lower():
                    return
        except (OSError, ValueError):
            pass
        time.sleep(1)
    raise RuntimeError("Blog failed to start")


def activate(release, target):
    previous = os.readlink(str(LIVE))
    destination = STATE / "releases" / (target + "." + release.parent.name)
    release.rename(destination)
    link = release.parent / "next"
    link.symlink_to(destination)
    try:
        link.replace(LIVE)
        restart_and_wait()
        # Keep the new commit reachable for the next incremental bundle.
        subprocess.run(GIT + ["update-ref", "refs/myblog/live", target], check=True)
    except Exception:
        rollback = release.parent / "previous"
        rollback.symlink_to(previous)
        rollback.replace(LIVE)
        restart_and_wait()
        print("Previous release restored.", file=sys.stderr)
        raise


def main():
    mode = os.environ.get("SSH_ORIGINAL_COMMAND")
    if mode not in ("preflight-v1", "prebuilt-v1") or os.geteuid() == 0:
        sys.exit("Use the restricted blog deployment account.")
    os.umask(0o022)
    os.environ.update(PATH="/opt/myblog-node/bin:/usr/bin:/bin", HOME=str(STATE / "home"), CI="true")
    with tempfile.TemporaryDirectory(dir=str(STATE), prefix="upload-") as scratch:
        directory = Path(scratch)
        base, target = receive(sys.stdin.buffer, directory)
        with (STATE / "deploy.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            if (LIVE / ".commit").read_text().strip() != base:
                raise RuntimeError("Live version changed during build. Check status and retry.")
            release = stage(directory, base, target)
            if mode == "preflight-v1":
                print("Staged successfully:", target)
                return
            signal.signal(signal.SIGHUP, signal.SIG_IGN)
            activate(release, target)
            print("Published:", target)


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError, tarfile.TarError, subprocess.SubprocessError) as error:
        sys.exit("Release failed: " + str(error))
