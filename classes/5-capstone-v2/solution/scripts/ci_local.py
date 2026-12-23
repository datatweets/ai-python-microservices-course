"""Run the CI workflow's jobs on your machine, in order: a dry run before you push.

Usage:  make ci-local                      (every job)
        make ci-local JOBS="lint unit"     (only some jobs)

What it does, for each job of .github/workflows/ci.yml in `needs:` order:
- skips the `uses:` steps (GitHub actions such as checkout; your code is already here);
- starts the job's `services:` with `docker run` on a free port Docker picks, waits for
  their health check, and points `localhost:<port>` in the job's env at that port;
- runs every `run:` step in this folder with the workflow and job `env:`;
- stops at the first failing step, removes the service containers, prints a checklist.

Inside the Dev Container, `docker run` starts the services on your LAPTOP (Docker outside
of Docker), so they are reached at host.docker.internal instead of localhost. Set
CI_LOCAL_HOST to use another host name.

What it can't tell you: anything about GitHub's runners themselves (their Docker,
caches, network or minutes). A green dry run means the commands are right.
"""

from __future__ import annotations

import argparse
import os
import shlex
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import yaml

PROJECT = Path(__file__).resolve().parent.parent
WORKFLOW = PROJECT / ".github" / "workflows" / "ci.yml"


def in_container() -> bool:
    """True inside a container, such as the Dev Container (Docker creates /.dockerenv)."""
    return Path("/.dockerenv").exists()


def service_host() -> str:
    """Where the service containers' published ports are reached from here."""
    default = "host.docker.internal" if in_container() else "localhost"
    return os.environ.get("CI_LOCAL_HOST", default)


def job_order(jobs: dict[str, Any]) -> list[str]:
    """Job names sorted so every job comes after the jobs it `needs` (a topological sort)."""
    order: list[str] = []

    def visit(name: str, path: tuple[str, ...] = ()) -> None:
        if name in order:
            return
        if name in path:
            raise SystemExit(f"✘ needs: has a cycle: {' -> '.join((*path, name))}")
        needs = jobs[name].get("needs", [])
        for before in [needs] if isinstance(needs, str) else needs:
            visit(before, (*path, name))
        order.append(name)

    for name in jobs:
        visit(name)
    return order


def start_service(name: str, spec: dict[str, Any], env: dict[str, str]) -> str:
    """docker run one service; rewrite localhost:<port> in env to where it really listens."""
    args = ["docker", "run", "-d", "--rm", "--name", f"ci-local-{name}-{os.getpid()}"]
    for key, value in spec.get("env", {}).items():
        args += ["-e", f"{key}={value}"]
    container_ports = [str(mapping).split(":")[-1] for mapping in spec.get("ports", [])]
    # Docker picks a free host port. On the laptop, only for this machine (127.0.0.1); in the
    # Dev Container on all interfaces, so the container can reach it via host.docker.internal.
    bind = "" if in_container() else "127.0.0.1::"
    for container_port in container_ports:
        args += ["-p", f"{bind}{container_port}"]
    args += shlex.split(spec.get("options", "")) + [spec["image"]]
    container = subprocess.run(args, check=True, capture_output=True, text=True).stdout.strip()
    try:
        host = service_host()
        for container_port in container_ports:
            host_port = published_port(container, container_port)
            for key, value in env.items():
                env[key] = value.replace(f"localhost:{container_port}", f"{host}:{host_port}")
        wait_healthy(container, name)
    except BaseException:  # never leave a service running behind
        subprocess.run(["docker", "rm", "-f", "-v", container], capture_output=True)
        raise
    return container


def published_port(container: str, container_port: str) -> str:
    """The host port Docker picked for a container port (`docker port`)."""
    out = subprocess.run(
        ["docker", "port", container, f"{container_port}/tcp"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    return out.splitlines()[0].rsplit(":", 1)[-1]  # "127.0.0.1:55001" or "0.0.0.0:55001"


def wait_healthy(container: str, name: str, timeout: float = 90) -> None:
    """Wait for the container's health check (like GitHub does before the first step)."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        status = subprocess.run(
            [
                "docker",
                "inspect",
                "-f",
                "{{if .State.Health}}{{.State.Health.Status}}{{end}}",
                container,
            ],
            capture_output=True,
            text=True,
        ).stdout.strip()
        if status in ("healthy", ""):  # "" = the service has no health check
            print(f"    service {name}: {status or 'started'}")
            return
        time.sleep(1)
    raise SystemExit(f"✘ service {name} did not become healthy in {timeout:.0f} s")


def run_job(name: str, job: dict[str, Any], workflow_env: dict[str, str]) -> bool:
    """Run one job's steps. True if every step passed."""
    print(f"\n▶ job {name}  ({job.get('name', name)})")
    env = {**os.environ, **{k: str(v) for k, v in {**workflow_env, **job.get("env", {})}.items()}}
    env.setdefault("CI", "true")  # GitHub sets it on every runner; our error hints read it
    containers: list[str] = []
    try:
        for service, spec in job.get("services", {}).items():
            containers.append(start_service(service, spec, env))
        for step in job.get("steps", []):
            if "uses" in step:
                print(f"    skip  uses: {step['uses']} (a GitHub action; not needed locally)")
                continue
            command = str(step["run"])
            print(f"    run   {command}", flush=True)
            if subprocess.run(command, shell=True, cwd=PROJECT, env=env).returncode != 0:
                print(f"    ✘ step failed: {command}")
                return False
        return True
    finally:
        for container in containers:
            subprocess.run(["docker", "rm", "-f", "-v", container], capture_output=True)


def main() -> int:
    """CLI entry point."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("jobs", nargs="*", help="only these jobs (default: all, in order)")
    args = parser.parse_args()
    workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    jobs = workflow.get("jobs") or {}
    if not jobs:
        print("✘ ci.yml has no jobs: restore .github/workflows/ci.yml from the course repo.")
        return 1
    unknown = sorted(set(args.jobs) - jobs.keys())
    if unknown:
        parser.error(f"unknown jobs: {', '.join(unknown)}")
    order = [name for name in job_order(jobs) if not args.jobs or name in args.jobs]
    results: dict[str, bool | None] = dict.fromkeys(order)
    started = time.perf_counter()
    for name in order:
        results[name] = run_job(name, jobs[name], workflow.get("env", {}))
        if not results[name]:
            break  # later jobs `need` this one, so GitHub would not start them either
    print(f"\nLocal CI run ({time.perf_counter() - started:.0f} s):")
    for name, ok in results.items():
        mark = {True: "✔", False: "✘", None: "–"}[ok]
        print(f"  {mark} {name}{'' if ok is not None else '  (not run: an earlier job failed)'}")
    return 0 if all(results.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
