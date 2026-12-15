"""Cross-package the macOS app from platform-specific runtimes and wheels."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
import hashlib
import os
from pathlib import Path, PurePosixPath
import plistlib
import re
import shutil
import stat
import subprocess
import sys
import tarfile
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import requests


ROOT = Path(__file__).resolve().parent
WORK = ROOT / ".build" / "macos"
DIST = ROOT / "dist"
PYTHON_VERSION = "3.13.18"
PYTHON_RELEASE = "20261211"
BROWSER_VERSION = "160.0.8195.19"
BROWSER_REVISION = "1259"
BUNDLE = "发行日报.app/Contents"
RESOURCES = BUNDLE + "/Resources"


@dataclass(frozen=True)
class Target:
    name: str
    python_arch: str
    wheel_arch: str
    browser_arch: str
    python_sha256: str


TARGETS = (
    Target("Apple芯片", "aarch64", "arm64", "arm64",
           "20f92cc152f5aa46ea47acace237833feb7c1b2a538e7845cca186aa69f99041"),
    Target("Intel", "x86_64", "x86_64", "x64",
           "55b6910ea46be6277d7076bae8a837f941907af146cba5327076a6d3e22d63ae"),
)


def download(url, destination, expected_hash=None):
    if destination.is_file():
        if expected_hash is None:
            with ZipFile(destination):
                return destination
        with destination.open("rb") as existing:
            if hashlib.file_digest(existing, "sha256").hexdigest() == expected_hash:
                return destination
    temporary = destination.with_suffix(destination.suffix + ".partial")
    for attempt in range(3):
        try:
            with requests.get(url, stream=True, timeout=(15, 65)) as response:
                response.raise_for_status()
                with temporary.open("wb") as output:
                    for part in response.iter_content(1024 * 1024):
                        output.write(part)
            break
        except requests.RequestException:
            if attempt == 2:
                raise
    if expected_hash:
        with temporary.open("rb") as source:
            if hashlib.file_digest(source, "sha256").hexdigest() != expected_hash:
                raise ValueError(f"Checksum mismatch: {destination.name}")
    else:
        with ZipFile(temporary):
            pass
    temporary.replace(destination)
    return destination


def python_archive(target, directory):
    asset = f"cpython-{PYTHON_VERSION}%2B{PYTHON_RELEASE}-{target.python_arch}-apple-darwin-install_only_stripped.tar.gz"
    url = f"https://github.com/astral-sh/python-build-standalone/releases/download/{PYTHON_RELEASE}/{asset}"
    return download(url, directory / "python.tar.gz", target.python_sha256)


def browser_archive(target, directory):
    suffix = f"mac-{target.browser_arch}"
    asset = f"chrome-headless-shell-{suffix}.zip"
    url = f"https://cdn.playwright.dev/builds/cft/{BROWSER_VERSION}/{suffix}/{asset}"
    return download(url, directory / asset)


def download_wheels(target, directory):
    destination = directory / "wheels"
    command = [
        sys.executable, "-m", "pip", "download", "--disable-pip-version-check",
        "--only-binary=:all:", "--platform", f"macosx_14_0_{target.wheel_arch}",
        "--python-version", "3.13", "--implementation", "cp", "--abi", "cp313",
        "-r", str(ROOT / "requirements-macos.txt"), "-d", str(destination),
        "--find-links", str(destination),
    ]
    if destination.is_dir():
        cached = subprocess.run(command + ["--no-index"], capture_output=True)
        if cached.returncode == 0:
            return sorted(destination.glob("*.whl"))
    subprocess.run(command, check=True)
    return sorted(destination.glob("*.whl"))


def build_launcher(target, directory):
    host_tool = WORK / "toolchain" / "go" / "bin" / ("go.exe" if os.name == "nt" else "go")
    compiler = str(host_tool) if host_tool.is_file() else shutil.which("go")
    if not compiler:
        raise RuntimeError("Go is required to build the native macOS launcher.")
    output = directory / "launch"
    architecture = "arm64" if target.wheel_arch == "arm64" else "amd64"
    env = {**os.environ, "CGO_ENABLED": "0", "GOOS": "darwin", "GOARCH": architecture,
           "GOTOOLCHAIN": "local", "GOCACHE": str(WORK / "go-cache")}
    subprocess.run(
        [compiler, "build", "-trimpath", "-buildvcs=false", "-ldflags=-s -w",
         "-o", str(output), str(ROOT / "macos" / "launch.go")],
        env=env, check=True,
    )
    return output


def prepare(target):
    directory = WORK / target.wheel_arch
    directory.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=3) as pool:
        python = pool.submit(python_archive, target, directory)
        browser = pool.submit(browser_archive, target, directory)
        wheels = pool.submit(download_wheels, target, directory)
        return python.result(), browser.result(), wheels.result()


def safe_name(name):
    path = PurePosixPath(name)
    if path.is_absolute() or ".." in path.parts:
        raise ValueError(f"Unexpected absolute or relative archive path: {name}")
    return path.as_posix()


def entry(name, mode):
    if stat.S_ISDIR(mode):
        name = name.rstrip("/") + "/"
    info = ZipInfo(name)
    info.create_system = 3
    info.external_attr = mode << 16
    if stat.S_ISDIR(mode):
        info.external_attr |= 0x10
    info.compress_type = ZIP_DEFLATED
    return info


def copy_entry(archive, name, source, mode):
    with archive.open(entry(name, mode), "w", force_zip64=True) as output:
        shutil.copyfileobj(source, output, length=1024 * 1024)


def add_python(archive, path):
    with tarfile.open(path) as runtime:
        for member in runtime:
            name = RESOURCES + "/" + safe_name(member.name)
            if member.issym():
                archive.writestr(entry(name, stat.S_IFLNK | 0o777), member.linkname)
            elif member.isdir():
                archive.writestr(entry(name, stat.S_IFDIR | 0o755), b"")
            elif member.isfile() or member.islnk():
                with runtime.extractfile(member) as source:
                    copy_entry(archive, name, source, stat.S_IFREG | member.mode)


def add_zip(archive, path, root, wheel=False):
    with ZipFile(path) as package:
        for member in package.infolist():
            name = safe_name(member.filename)
            if wheel and ".data/" in name:
                relocated = name.split(".data/", 1)[1].split("/", 1)
                if len(relocated) != 2 or relocated[0] not in {"purelib", "platlib"}:
                    continue
                name = relocated[1]
            raw_mode = member.external_attr >> 16
            if member.is_dir():
                if not wheel:
                    archive.writestr(entry(root + "/" + name, stat.S_IFDIR | 0o755), b"")
                continue
            mode = (stat.S_IFLNK | 0o777) if stat.S_ISLNK(raw_mode) else (stat.S_IFREG | (raw_mode & 0o777 or 0o644))
            if name == "playwright/driver/node" or name.endswith("/chrome-headless-shell"):
                mode = stat.S_IFREG | 0o755
            with package.open(member) as source:
                copy_entry(archive, root + "/" + name, source, mode)


def build(target, inputs):
    python, browser, wheels = inputs
    launcher = build_launcher(target, WORK / target.wheel_arch)
    DIST.mkdir(parents=True, exist_ok=True)
    result = DIST / f"发行日报-macOS-{target.name}.zip"
    scratch = result.with_suffix(".zip.partial")
    app_version = re.search(r"^VERSION = (\d+)$", (ROOT / "app.py").read_text(encoding="utf-8"), re.M)[1]
    plist = {
        "CFBundleDevelopmentRegion": "zh_CN",
        "CFBundleDisplayName": "发行日报",
        "CFBundleName": "发行日报",
        "CFBundleIdentifier": "cn.local.maoyan-daily-report",
        "CFBundleExecutable": "launch",
        "CFBundlePackageType": "APPL",
        "CFBundleShortVersionString": app_version + ".0",
        "CFBundleVersion": app_version,
        "LSMinimumSystemVersion": "14.0",
        "LSUIElement": True,
    }
    with ZipFile(scratch, "w", compression=ZIP_DEFLATED, compresslevel=4) as archive:
        archive.writestr(entry(BUNDLE + "/Info.plist", stat.S_IFREG | 0o644), plistlib.dumps(plist))
        archive.writestr(entry(BUNDLE + "/MacOS/launch", stat.S_IFREG | 0o755), launcher.read_bytes())
        sources = [ROOT / name for name in ("app.py", "maoyan.py", "screenshot.py")]
        sources.extend((ROOT / "web").glob("*"))
        sources.append(ROOT / "ocr" / "macos_ocr.py")
        for source in sources:
            name = (PurePosixPath(RESOURCES) / "app" / source.relative_to(ROOT).as_posix()).as_posix()
            archive.writestr(entry(name, stat.S_IFREG | 0o644), source.read_bytes())
        add_python(archive, python)
        for wheel in wheels:
            add_zip(archive, wheel, RESOURCES + "/python/lib/python3.13/site-packages", wheel=True)
        add_zip(archive, browser, RESOURCES + f"/browsers/chromium_headless_shell-{BROWSER_REVISION}")
    scratch.replace(result)
    print(f"{result.name} ({result.stat().st_size / (1024 * 1024):.1f} MiB)", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--download-only", action="store_true")
    args = parser.parse_args()
    def prepare_target(target):
        inputs = prepare(target)
        if not args.download_only:
            build(target, inputs)

    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(prepare_target, TARGETS))


if __name__ == "__main__":
    main()
