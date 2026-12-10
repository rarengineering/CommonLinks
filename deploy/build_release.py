"""Build an offline release archive for the Ubuntu server.

Run on a machine WITH internet access (e.g. the developer PC, Windows or Linux):

    uv run python deploy/build_release.py
    uv run python deploy/build_release.py --python-version 3.14

Needs: uv, npm. Result:

    dist/commonlinks-<version>.tar.gz
    dist/commonlinks-<version>.tar.gz.sha256

The archive contains the built frontend, the backend code, all Python packages
as Linux wheels (pinned via uv.lock, with hashes) and the deploy/ files.
Install it on the server with deploy/install.sh (see docs/installation.md).
"""

import argparse
import hashlib
import shutil
import subprocess
import sys
import tarfile
import tomllib
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILD_DIR = ROOT / "build"
DIST_DIR = ROOT / "dist"

DEFAULT_PYTHON_VERSION = "3.14"  # python3 of Ubuntu 26.04 LTS

# Wheels for x86_64 Linux. Ubuntu 26.04 has glibc 2.4x, so every manylinux
# tag from glibc 2.17 up to 2.39 is compatible.
PLATFORM_TAGS = [f"manylinux_2_{minor}_x86_64" for minor in range(17, 40)] + [
    "manylinux2014_x86_64"
]

# Copied into the release as they are (relative to the repository root).
APP_PATHS = ["backend", "models", "pyproject.toml", "uv.lock"]
DEPLOY_FILES = [
    "deploy/install.sh",
    "deploy/commonlinks-cli",
    "deploy/backup.sh",
    "deploy/commonlinks.env.example",
    "deploy/nginx/commonlinks.conf",
    "deploy/nginx/commonlinks-proxy.conf",
    "deploy/systemd/commonlinks.service",
    "deploy/systemd/commonlinks-backup.service",
    "deploy/systemd/commonlinks-backup.timer",
    "docs/installation.md",
]
EXECUTABLES = {"deploy/install.sh", "deploy/commonlinks-cli", "deploy/backup.sh"}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--python-version",
        default=DEFAULT_PYTHON_VERSION,
        help=f"Python version of the server, e.g. 3.14 (default {DEFAULT_PYTHON_VERSION})",
    )
    args = parser.parse_args()

    version = release_version()
    name = f"commonlinks-{version}"
    stage = BUILD_DIR / name
    print(f"Building {name} for Python {args.python_version} (Linux x86_64)")

    if stage.exists():
        shutil.rmtree(stage)
    stage.mkdir(parents=True)

    build_frontend(stage)
    copy_app_files(stage)
    download_python_packages(stage, args.python_version)
    write_release_file(stage, version, args.python_version)

    archive = create_archive(stage, name)
    print(f"\nDone: {archive}")
    print(f"      {archive}.sha256")
    return 0


def release_version() -> str:
    """'<pyproject version>-<UTC timestamp>', e.g. 0.1.0-20261209-1830."""
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    timestamp = datetime.now(UTC).strftime("%Y%m%d-%H%M")
    return f"{pyproject['project']['version']}-{timestamp}"


def build_frontend(stage: Path) -> None:
    """Build the frontend in a separate copy, so the developer's node_modules
    and a running dev server are not touched."""
    step("Frontend: npm ci && npm run build (in build/frontend)")
    workdir = BUILD_DIR / "frontend"
    if workdir.exists():
        shutil.rmtree(workdir)
    shutil.copytree(
        ROOT / "frontend",
        workdir,
        ignore=shutil.ignore_patterns(
            "node_modules", "dist", "test-results", "playwright-report", "*.tsbuildinfo"
        ),
    )
    # Clean install exactly from package-lock.json, for a reproducible build.
    run([tool("npm"), "ci", "--no-audit", "--no-fund"], cwd=workdir)
    run([tool("npm"), "run", "build"], cwd=workdir)
    shutil.copytree(workdir / "dist", stage / "frontend" / "dist")


def copy_app_files(stage: Path) -> None:
    step("Copy backend and deploy files")
    ignore = shutil.ignore_patterns("__pycache__", "*.pyc")
    for relative in APP_PATHS:
        source = ROOT / relative
        if source.is_dir():
            shutil.copytree(source, stage / relative, ignore=ignore)
        else:
            shutil.copy2(source, stage / relative)

    for relative in DEPLOY_FILES:
        target = stage / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        # Normalize line endings: a Windows checkout may contain CRLF,
        # which breaks shell scripts and systemd units on Linux.
        content = (ROOT / relative).read_bytes().replace(b"\r\n", b"\n")
        target.write_bytes(content)


def download_python_packages(stage: Path, python_version: str) -> None:
    step("Python packages: pinned requirements for Linux")
    BUILD_DIR.mkdir(exist_ok=True)
    universal = BUILD_DIR / "requirements-universal.txt"
    requirements = stage / "requirements.txt"

    # 1. Exact versions from uv.lock (all platforms, with environment markers).
    run(
        [
            tool("uv"),
            "export",
            "--frozen",
            "--no-dev",
            "--no-emit-project",
            "--no-hashes",
            "--no-header",
            "--format",
            "requirements.txt",
            "--output-file",
            str(universal),
        ]
    )
    # 2. Resolve the markers for the server (Linux, target Python) and add hashes.
    #    The versions stay exactly as pinned in uv.lock.
    run(
        [
            tool("uv"),
            "pip",
            "compile",
            str(universal),
            "--python-version",
            python_version,
            "--python-platform",
            "x86_64-manylinux_2_28",
            "--generate-hashes",
            "--no-header",
            "--quiet",
            "--output-file",
            str(requirements),
        ]
    )

    step("Python packages: download Linux wheels")
    wheels = stage / "wheels"
    platform_args = [arg for tag in PLATFORM_TAGS for arg in ("--platform", tag)]
    pip_download = [
        tool("uvx"),
        "pip",
        "download",
        "--disable-pip-version-check",
        "--no-cache-dir",
        "--quiet",
    ]
    run(
        [
            *pip_download,
            "--requirement",
            str(requirements),
            "--dest",
            str(wheels),
            "--only-binary=:all:",
            "--implementation",
            "cp",
            "--python-version",
            python_version,
            *platform_args,
        ]
    )
    # pip itself: install.sh runs it straight from the wheel file, so the
    # server needs neither internet nor the python3-venv package.
    run([*pip_download, "pip", "--no-deps", "--only-binary=:all:", "--dest", str(wheels)])

    count = len(list(wheels.glob("*.whl")))
    print(f"{count} wheels in {wheels}")


def write_release_file(stage: Path, version: str, python_version: str) -> None:
    """Key=value file that install.sh reads with `source`."""
    lines = [
        f"RELEASE_VERSION={version}",
        f"PYTHON_VERSION={python_version}",
        f"BUILD_TIME={datetime.now(UTC).isoformat(timespec='seconds')}",
        f"GIT_COMMIT={git_commit()}",
    ]
    (stage / "RELEASE").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def git_commit() -> str:
    git = shutil.which("git")
    if git is None:
        return "none"
    result = subprocess.run(  # noqa: S603  (fixed command)
        [git, "rev-parse", "--short", "HEAD"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    return result.stdout.strip() if result.returncode == 0 else "none"


def create_archive(stage: Path, name: str) -> Path:
    step("Create archive")
    DIST_DIR.mkdir(exist_ok=True)
    archive = DIST_DIR / f"{name}.tar.gz"

    def normalize(info: tarfile.TarInfo) -> tarfile.TarInfo:
        # Files built on Windows carry no Unix permissions: set them explicitly.
        relative = info.name.removeprefix(f"{name}/")
        if info.isdir() or relative in EXECUTABLES:
            info.mode = 0o755
        else:
            info.mode = 0o644
        info.uid = info.gid = 0
        info.uname = info.gname = "root"
        return info

    with tarfile.open(archive, "w:gz") as tar:
        tar.add(stage, arcname=name, filter=normalize)

    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    checksum_file = archive.with_name(archive.name + ".sha256")
    checksum_file.write_text(f"{digest}  {archive.name}\n", encoding="utf-8", newline="\n")
    return archive


def tool(name: str) -> str:
    path = shutil.which(name)
    if path is None:
        sys.exit(f"Error: '{name}' not found on PATH")
    return path


def run(command: list[str], cwd: Path = ROOT) -> None:
    subprocess.run(command, cwd=cwd, check=True)  # noqa: S603  (commands built in this file)


def step(title: str) -> None:
    print(f"\n==> {title}", flush=True)


if __name__ == "__main__":
    sys.exit(main())
