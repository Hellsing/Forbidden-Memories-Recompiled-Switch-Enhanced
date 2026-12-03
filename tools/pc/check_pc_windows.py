#!/usr/bin/env python3
"""Run the PC test tree on Windows with the pinned toolchain.

This is the local form of CI's `core-windows` job
(`.github/workflows/pc-build.yml`): llvm-mingw's `i686-w64-mingw32-clang`,
Ninja, the pinned CMake, the static zlib/libpng/FreeType under
`tmp/pc/win32-deps`, CTest run by the **native** ctest, then the three
Windows-only gates.

    python tools/pc/check_pc_windows.py
    python tools/pc/check_pc_windows.py --build-dir tmp/pc/tests
    python tools/pc/check_pc_windows.py --print-only
    python tools/pc/check_pc_windows.py --skip-gates

MSVC is not a supported compiler: a Visual Studio cache builds a 64-bit tree
that silently skips every `-m32` test and still looks green. Every command
names the compiler, the generator and the library paths explicitly, and an
existing cache configured for another generator or compiler is refused rather
than reused (`--fresh` deletes it first).

One CTest case needs a host tool, not just the compiler: `pc_sdk_launchers`
runs the SDK's `build-mod.sh`, which unpacks a pinned `.tar.xz` with `tar`, so
it needs `xz`. Git for Windows does not always ship it; CI's `windows-latest`
does. When `xz` is missing the gate excludes that one case and prints
`NOT PERFORMED` with the reason, instead of reporting a failure the code
cannot fix. `pc_sdk_launchers` itself is unchanged: CI still runs it.

The relocated-path gate (`test_path_layout.py`) needs a UTF-8 active code
page. It hands CTest a temp directory whose name is deliberately outside every
ANSI code page, and the port opens files with narrow `fopen`, which on Windows
converts the path through the active code page. On a host whose page is not
65001 the gate is reported `NOT PERFORMED`, with the code page in the reason.

Exit code: the failing step's, or ctest's when the build reaches the tests.
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import List, Optional, Sequence, Tuple

ROOT = Path(__file__).resolve().parents[2]
TOOLS_PC = ROOT / "tools" / "pc"
DEFAULT_BUILD = ROOT / "tmp" / "pc" / "tests"
DEPS = ROOT / "tmp" / "pc" / "win32-deps"
GENERATOR = "Ninja"
CC = "i686-w64-mingw32-clang"


def deps_ready(deps: Path = DEPS) -> bool:
    """The static libraries the test tree links. SDL3 is only for the game."""
    return all(
        (deps / "lib" / name).is_file()
        for name in ("libpng16.a", "libzs.a", "libfreetype.a")
    )


def configure_command(cmake: str, build_dir: Path, compiler: str, deps: Path = DEPS) -> List[str]:
    """CI's configure line, with absolute paths (notes/pc-build.md, "Windows")."""
    return [
        cmake,
        "-S",
        str(ROOT),
        "-B",
        str(build_dir),
        "-G",
        GENERATOR,
        "-DBUILD_TESTING=ON",
        "-DCMAKE_BUILD_TYPE=Release",
        "-DCMAKE_C_COMPILER=%s" % compiler,
        "-DPNG_LIBRARY=%s" % (deps / "lib" / "libpng16.a").as_posix(),
        "-DPNG_PNG_INCLUDE_DIR=%s" % (deps / "include").as_posix(),
        "-DZLIB_LIBRARY=%s" % (deps / "lib" / "libzs.a").as_posix(),
        "-DZLIB_INCLUDE_DIR=%s" % (deps / "include").as_posix(),
    ]


def build_command(cmake: str, build_dir: Path, jobs: Optional[int] = None) -> List[str]:
    command = [cmake, "--build", str(build_dir)]
    if jobs:
        command += ["--parallel", str(jobs)]
    return command


def ctest_command(cmake: str, build_dir: Path, exclude: Sequence[str] = ()) -> List[str]:
    """The ctest beside CMake. A native one: an MSYS ctest mangles the paths."""
    ctest = Path(cmake).with_name("ctest.exe" if os.name == "nt" else "ctest")
    command = [str(ctest), "--test-dir", str(build_dir), "--output-on-failure"]
    if exclude:
        command += ["-E", "|".join("^%s$" % re.escape(name) for name in exclude)]
    return command


def posix_path(git: Optional[str] = None) -> Optional[str]:
    """Git for Windows' `usr/bin`: the POSIX shell and the tools it calls.

    `pc_sdk_launchers` runs `build-mod.sh` through this shell, so the tests
    need `dirname`, `tar` and friends on PATH; CI has them through its bash.
    """
    git = git or shutil.which("git")
    if not git:
        return None
    for root in Path(git).resolve().parents[:3]:
        candidate = root / "usr" / "bin"
        if (candidate / "bash.exe").is_file():
            return str(candidate)
    return None


def unevaluable_tests(posix_bin: Optional[str], xz: Optional[str]) -> List[Tuple[str, str]]:
    """(CTest case, reason) for cases this host cannot evaluate.

    `pc_sdk_launchers` runs the SDK's `build-mod.sh`, which unpacks a pinned
    `.tar.xz` with `tar`; that needs `xz`. It is a host tool, not part of the
    tree, and Git for Windows does not always ship it. CI's windows-latest
    does. The case is excluded and reported `NOT PERFORMED`, never passed.
    """
    if posix_bin is None:
        return [("pc_sdk_launchers", "no POSIX shell (Git for Windows' bash)")]
    if xz is None:
        return [("pc_sdk_launchers", "the POSIX shell has no xz for the pinned .tar.xz")]
    return []


def active_code_page() -> int:
    """The Windows ANSI code page; 65001 where the concept does not apply."""
    if os.name != "nt":
        return 65001
    import ctypes

    return int(ctypes.windll.kernel32.GetACP())


def relocated_path_skip(code_page: int) -> Optional[str]:
    """Why `test_path_layout.py` cannot run here, or None.

    That gate hands CTest a temp directory whose name is deliberately outside
    every ANSI code page. The port opens files with narrow `fopen`, which on
    Windows converts the path through the active code page, so on anything but
    UTF-8 the test fails inside the C runtime rather than in the code under
    test. CI's runner uses UTF-8. The gate is reported `NOT PERFORMED` here.
    """
    if code_page == 65001:
        return None
    return "active code page %d cannot represent the Unicode temp path (needs UTF-8)" % code_page


def gate_commands(
    python: str,
    cmake: str,
    build_dir: Path,
    jobs: Optional[int] = None,
    exclude: Sequence[str] = (),
    with_layout: bool = True,
) -> List[List[str]]:
    """The Windows-only gates `core-windows` runs after ctest."""
    audit = [cmake, "--build", str(build_dir), "--target", "pc_audit"]
    if jobs:
        audit += ["--parallel", str(jobs)]
    commands = [[python, "tools/pc/test_controls_backend.py", "--target", "windows", "--software"]]
    if with_layout:
        layout = [python, "tools/pc/test_path_layout.py", "--build", str(build_dir)]
        for name in exclude:
            layout += ["--exclude", "^%s$" % re.escape(name)]
        commands.append(layout)
    commands.append(audit)
    return commands


def read_cache(build_dir: Path) -> dict:
    """The KEY=VALUE entries of an existing CMakeCache.txt, or {}."""
    cache = build_dir / "CMakeCache.txt"
    entries: dict = {}
    if not cache.is_file():
        return entries
    for line in cache.read_text(encoding="utf-8", errors="replace").splitlines():
        if not line or line.startswith(("//", "#")) or "=" not in line:
            continue
        key, _, value = line.partition("=")
        entries[key.split(":", 1)[0]] = value
    return entries


def cache_conflict(build_dir: Path) -> Optional[str]:
    """Why an existing cache must not be reused, or None.

    A cache left by Visual Studio or a different generator builds the wrong
    architecture and skips the -m32 tests, so it is never silently reused.
    """
    entries = read_cache(build_dir)
    if not entries:
        return None
    generator = entries.get("CMAKE_GENERATOR", "")
    if generator and generator != GENERATOR:
        return "build dir was configured with %r, not %s" % (generator, GENERATOR)
    compiler = entries.get("CMAKE_C_COMPILER", "")
    if compiler and CC not in Path(compiler).name:
        return "build dir was configured with %r, not %s" % (compiler, CC)
    return None


def run(command: Sequence[str], *, dry: bool = False, env: Optional[dict] = None) -> int:
    print("+ " + " ".join(command), flush=True)
    if dry:
        return 0
    return subprocess.run(list(command), cwd=str(ROOT), check=False, env=env).returncode


def toolchain() -> tuple:
    """(cmake, compiler) from the pinned releases, installing what is missing."""
    sys.path.insert(0, str(TOOLS_PC))
    import fetch_tools

    cmake = fetch_tools.ensure("cmake")
    fetch_tools.ensure("ninja")
    compiler = fetch_tools.ensure("llvm-mingw")
    return cmake, compiler


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build-dir", type=Path, default=DEFAULT_BUILD)
    parser.add_argument("--jobs", type=int, default=0, help="parallel build jobs (0: the default)")
    parser.add_argument("--skip-gates", action="store_true", help="stop after ctest")
    parser.add_argument("--print-only", action="store_true", help="print the commands and exit")
    parser.add_argument("--fresh", action="store_true", help="delete the build dir first")
    args = parser.parse_args(argv)

    if sys.platform != "win32":
        print(
            "check_pc_windows: Windows only; use CMake directly on this host "
            "(AGENTS.md 4)",
            file=sys.stderr,
        )
        return 2

    jobs = args.jobs or None
    build_dir = args.build_dir.resolve()

    cmake, compiler = toolchain()

    if args.fresh and build_dir.is_dir() and not args.print_only:
        shutil.rmtree(build_dir)

    conflict = cache_conflict(build_dir)
    if conflict:
        print(
            "check_pc_windows: %s; run with --fresh" % conflict,
            file=sys.stderr,
        )
        return 2

    if not deps_ready():
        print("+ %s tools/pc/build_win32_deps.py" % sys.executable, flush=True)
        if not args.print_only:
            deps_run = run([sys.executable, "tools/pc/build_win32_deps.py"])
            if deps_run != 0:
                return deps_run

    steps = [
        (configure_command(cmake, build_dir, compiler), None),
        (build_command(cmake, build_dir, jobs), None),
    ]

    # The tests shell out to Git for Windows' POSIX tools; configure and build
    # do not need them. A missing host tool excludes its case explicitly.
    posix_bin = posix_path()
    test_env = dict(os.environ)
    if posix_bin:
        test_env["PATH"] = posix_bin + os.pathsep + test_env.get("PATH", "")
    unevaluable = unevaluable_tests(posix_bin, shutil.which("xz", path=test_env["PATH"]))
    layout_skip = relocated_path_skip(active_code_page()) if not args.skip_gates else None
    not_performed: List[Tuple[str, str]] = list(unevaluable)
    if layout_skip:
        not_performed.append(("test_path_layout", layout_skip))
    for name, reason in not_performed:
        print("NOT PERFORMED %s: %s" % (name, reason), file=sys.stderr, flush=True)

    steps.append((ctest_command(cmake, build_dir, [name for name, _ in unevaluable]), test_env))
    if not args.skip_gates:
        steps += [
            (command, test_env)
            for command in gate_commands(
                sys.executable,
                cmake,
                build_dir,
                jobs,
                [name for name, _ in unevaluable],
                with_layout=layout_skip is None,
            )
        ]

    for command, command_env in steps:
        code = run(command, dry=args.print_only, env=command_env)
        if code != 0:
            return code

    if not_performed and not args.print_only:
        print(
            "check_pc_windows: %s NOT PERFORMED; every other check passed"
            % ", ".join(name for name, _ in not_performed),
            flush=True,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
