#!/usr/bin/env python3
"""Pinned host tools for the Switch build on macOS.

macos_deps.py builds zstd (for the guest LLVM pass) with CMake and Ninja.
Both come from PATH when installed, else from their pinned official
releases. Every archive is checked against its SHA-256 before it is
unpacked. ensure() puts the tool's directory first on PATH, so later
commands in the same process find it.
"""
import hashlib, os, shutil, stat, sys, tarfile, urllib.request, zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TOOLS = os.path.join(ROOT, "tmp", "switch", "tools")
# name: (url, sha256, directory holding the program inside the archive)
if sys.platform == "darwin":
    RELEASES = {
        "cmake": (
            "https://github.com/Kitware/CMake/releases/download/v4.4.3/cmake-4.4.3-macos-universal.tar.gz",
            "0c5d65251c14cc884bfa16bdbed3c263ce5bffe2e21c0d0d00962cb0610464fa",
            "cmake-4.4.3-macos-universal/CMake.app/Contents/bin",
        ),
        "ninja": (
            "https://github.com/ninja-build/ninja/releases/download/v1.13.2/ninja-mac.zip",
            "c99048673aa765960a99cf10c6ddb9f1fad506099ff0a0e137ad8960a88f321b",
            ".",
        ),
    }
else:
    RELEASES = {
        "cmake": (
            "https://github.com/Kitware/CMake/releases/download/v4.4.3/cmake-4.4.3-linux-x86_64.tar.gz",
            "d6c83076c575bc00b823522ac974bda66d0af05d6ddc30e739c12385cf32c6cc",
            "cmake-4.4.3-linux-x86_64/bin",
        ),
        "ninja": (
            "https://github.com/ninja-build/ninja/releases/download/v1.13.2/ninja-linux.zip",
            "5749cbc4e668273514150a80e387a957f933c6ed3f5f11e03fb30955e2bbead6",
            ".",
        ),
    }
PROGRAMS = {"cmake": "cmake", "ninja": "ninja"}


def download(url, digest):
    path = os.path.join(TOOLS, "downloads", os.path.basename(url))
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        print(f"fetch {url}", flush=True)
        with urllib.request.urlopen(url, timeout=300) as response, open(path + ".part", "wb") as handle:
            shutil.copyfileobj(response, handle)
        os.replace(path + ".part", path)
    sha = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            sha.update(block)
    if sha.hexdigest() != digest:
        os.remove(path)
        sys.exit(f"{path}: SHA-256 {sha.hexdigest()}, expected {digest}; run again")
    return path


def unpack(archive, destination):
    os.makedirs(destination, exist_ok=True)
    if archive.endswith(".zip"):
        with zipfile.ZipFile(archive) as bundle:
            for member in bundle.infolist():
                if os.path.isabs(member.filename) or ".." in member.filename.split("/"):
                    sys.exit(f"{archive}: an entry outside the archive: {member.filename}")
            bundle.extractall(destination)
            for member in bundle.infolist():   # zip keeps Unix modes in the high bits
                mode = member.external_attr >> 16
                if mode & 0o111:
                    path = os.path.join(destination, member.filename)
                    os.chmod(path, os.stat(path).st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    else:
        with tarfile.open(archive) as bundle:
            if hasattr(tarfile, "data_filter"):
                bundle.extractall(destination, filter="data")
            else:
                bundle.extractall(destination)


def ensure(name, *, pinned=False):
    """The tool on PATH: the installed one, else the pinned release."""
    program = PROGRAMS[name]
    url, digest, inner = RELEASES[name]
    destination = os.path.join(TOOLS, name)
    fetched = os.path.join(destination, inner)
    if os.path.isdir(fetched):
        add_to_path(fetched)
    if os.path.isfile(os.path.join(fetched, program)):
        return os.path.join(fetched, program)
    if not pinned and shutil.which(program):
        return shutil.which(program)
    shutil.rmtree(destination, ignore_errors=True)
    unpack(download(url, digest), destination)
    add_to_path(fetched)
    if not shutil.which(program):
        sys.exit(f"{name}: {program} is not in {fetched} after unpacking")
    return shutil.which(program)


def add_to_path(directory):
    directory = os.path.abspath(directory)
    if directory not in os.environ["PATH"].split(os.pathsep):
        os.environ["PATH"] = directory + os.pathsep + os.environ["PATH"]


if __name__ == "__main__":
    for tool in sys.argv[1:] or ["cmake", "ninja"]:
        print(ensure(tool))
