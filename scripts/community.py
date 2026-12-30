#!/usr/bin/env python3
"""Run the pinned CVAT Community engine with Annotriqo presentation assets."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
COMMUNITY = ROOT / "community"
SOURCE = ROOT / ".annotriqo-community" / "source"
PIN = json.loads((COMMUNITY / "UPSTREAM.json").read_text(encoding="utf-8"))
PROJECT = "annotriqo-community"


def run(args, **kwargs):
    return subprocess.run([str(x) for x in args], check=True, **kwargs)


def output(args):
    return run(args, capture_output=True, text=True).stdout.strip()


def prepare():
    if not shutil.which("git"):
        raise RuntimeError("Install Git first: https://git-scm.com/downloads")
    if not SOURCE.exists():
        SOURCE.parent.mkdir(parents=True, exist_ok=True)
        run(["git", "clone", "--depth", "1", "--single-branch", "--branch", PIN["tag"],
             PIN["repository"], SOURCE])
    if not (SOURCE / ".git").is_dir():
        raise RuntimeError("Community source directory is not a Git checkout. Move it aside and retry.")
    head = output(["git", "-C", SOURCE, "rev-parse", "HEAD"])
    if head != PIN["commit"]:
        raise RuntimeError(f"Unexpected upstream commit {head}. Move the source folder aside; no files were overwritten.")
    if output(["git", "-C", SOURCE, "status", "--porcelain", "--untracked-files=no"]):
        raise RuntimeError("Tracked upstream source files are modified. Restore them or move the folder aside.")
    if (SOURCE / "LICENSE").read_bytes() != (COMMUNITY / "CVAT-LICENSE.txt").read_bytes():
        raise RuntimeError("Upstream license does not match the reviewed release")
    print(f"Verified CVAT Community {PIN['tag']} ({head[:12]})", flush=True)


def docker_ready():
    if not shutil.which("docker"):
        raise RuntimeError("Install and start Docker Desktop (WSL2 backend on Windows), or Docker Engine with Compose v2 on Linux.")
    try:
        version = output(["docker", "compose", "version", "--short"])
        match = re.search(r"(\d+)\.(\d+)\.(\d+)", version)
        if not match or tuple(map(int, match.groups())) < (2, 24, 4):
            raise RuntimeError("Docker Compose v2.24.4 or later is required for safe port overrides.")
        run(["docker", "info", "--format", "{{.ServerVersion}}"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except subprocess.CalledProcessError as e:
        raise RuntimeError("Docker Engine is not running or Compose is unavailable. Start Docker and retry.") from e


def compose_env():
    env = os.environ.copy()
    # Keep setup local, deterministic and isolated from unrelated global CVAT overrides.
    env.update(CVAT_VERSION=PIN["tag"], CVAT_HOST="localhost",
               ANNOTRIQO_COMMUNITY_DIR=COMMUNITY.as_posix())
    return env


def compose_command():
    return ["docker", "compose", "--project-name", PROJECT,
            "--project-directory", str(SOURCE),
            "-f", str(SOURCE / "docker-compose.yml"),
            "-f", str(COMMUNITY / "compose.annotriqo.yml")]


def compose(*args, **kwargs):
    return run(compose_command() + list(args), env=compose_env(), **kwargs)


def validate_config():
    """Refuse to start if Compose merging exposes other ports or data volumes."""
    result = compose("config", "--format", "json", capture_output=True, text=True)
    config = json.loads(result.stdout)
    services = config["services"]
    if not all(s.get("container_name", "").startswith("annotriqo_") for s in services.values()):
        raise RuntimeError("Container names are not safely isolated.")
    ports = [(name, port) for name, service in services.items() for port in service.get("ports", [])]
    if len(ports) != 1 or ports[0][0] != "traefik":
        raise RuntimeError("Expected exactly one published port on the Annotriqo proxy.")
    port = ports[0][1]
    if str(port.get("published")) != "8080" or port.get("target") != 8080 or port.get("host_ip") != "127.0.0.1":
        raise RuntimeError("Community port is not bound to local loopback.")
    if not all(vol.get("name", "").startswith(PROJECT + "_") for vol in config["volumes"].values()):
        raise RuntimeError("A data volume is not isolated.")
    if config["networks"]["cvat"].get("name") != "annotriqo_community_cvat":
        raise RuntimeError("The network must be isolated from other CVAT installations.")
    print(f"Validated {len(services)} services, isolated volumes/network and loopback-only port 8080.", flush=True)


def wait_ready(seconds=900):
    url = "http://localhost:8080/api/server/health/"
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=5) as r:
                if r.status == 200:
                    print("Community is healthy at http://localhost:8080", flush=True)
                    return
        except OSError:
            pass
        time.sleep(5)
    raise RuntimeError("Community is not healthy yet. Inspect logs; do not delete volumes.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["prepare", "config", "start", "admin", "status", "logs", "stop", "wait", "test"])
    args = parser.parse_args()
    try:
        if args.action in ("prepare", "config", "start"):
            prepare()
        elif not (SOURCE / ".git").is_dir():
            raise RuntimeError("Run the Community setup first.")
        if args.action == "prepare":
            return
        docker_ready()
        if args.action == "config":
            validate_config()
        elif args.action == "start":
            validate_config()
            compose("up", "-d", "--build")
            print("Starting at http://localhost:8080 (first download/migrations can take several minutes).")
        elif args.action == "admin":
            compose("exec", "cvat_server", "python3", "/home/django/manage.py", "createsuperuser")
        elif args.action == "status":
            compose("ps")
        elif args.action == "logs":
            compose("logs", "--tail", "100", "cvat_server", "cvat_ui", "traefik")
        elif args.action == "stop":
            compose("stop")
            print("Containers stopped. All Community data volumes preserved.")
        elif args.action == "wait":
            wait_ready()
        elif args.action == "test":
            run([sys.executable, ROOT / "scripts" / "community_smoke.py"])
    except (RuntimeError, subprocess.CalledProcessError, OSError) as e:
        print(f"Annotriqo Community: {e}", file=sys.stderr)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
