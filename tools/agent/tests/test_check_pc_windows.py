#!/usr/bin/env python3
"""Tests for the Windows PC test gate (tools/pc/check_pc_windows.py).

    python -m unittest discover -s tools/agent/tests

The commands are checked, not run: the gate needs the downloaded toolchain and
several minutes of compilation, and this suite must stay offline and instant.
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools" / "pc"))

import check_pc_windows as gate  # noqa: E402


class ConfigureTests(unittest.TestCase):
    def test_names_the_compiler_and_generator(self) -> None:
        command = gate.configure_command(
            "cmake", Path("build"), "C:/tc/bin/i686-w64-mingw32-clang.exe", Path("deps")
        )
        self.assertEqual(command[command.index("-G") + 1], "Ninja")
        self.assertIn("-DCMAKE_C_COMPILER=C:/tc/bin/i686-w64-mingw32-clang.exe", command)
        self.assertIn("-DBUILD_TESTING=ON", command)
        self.assertIn("-DCMAKE_BUILD_TYPE=Release", command)

    def test_points_at_the_static_deps(self) -> None:
        command = gate.configure_command("cmake", Path("build"), "cc", Path("deps"))
        joined = " ".join(command)
        self.assertIn("deps/lib/libpng16.a", joined)
        self.assertIn("deps/lib/libzs.a", joined)
        self.assertIn("-DPNG_PNG_INCLUDE_DIR=deps/include", command)
        self.assertIn("-DZLIB_INCLUDE_DIR=deps/include", command)

    def test_deps_paths_use_forward_slashes(self) -> None:
        """CMake on Windows treats backslashes in -D values as escapes."""
        command = gate.configure_command("cmake", Path("build"), "cc", Path("deps"))
        deps = [item for item in command if item.startswith("-D") and "deps" in item]
        self.assertTrue(deps)
        for item in deps:
            self.assertNotIn("\\", item)


class CTestTests(unittest.TestCase):
    def test_ctest_sits_beside_cmake(self) -> None:
        command = gate.ctest_command("C:/cmake/bin/cmake.EXE", Path("build"))
        self.assertEqual(Path(command[0]).parent, Path("C:/cmake/bin"))
        self.assertTrue(Path(command[0]).name.startswith("ctest"))
        self.assertIn("--output-on-failure", command)
        self.assertEqual(command[command.index("--test-dir") + 1], "build")

    def test_excluded_cases_are_anchored_regexes(self) -> None:
        command = gate.ctest_command("cmake", Path("build"), ["pc_sdk_launchers"])
        self.assertEqual(command[command.index("-E") + 1], "^pc_sdk_launchers$")

    def test_no_exclusion_leaves_the_command_alone(self) -> None:
        self.assertNotIn("-E", gate.ctest_command("cmake", Path("build"), []))

    def test_a_native_ctest_is_preferred_over_path(self) -> None:
        """An MSYS ctest mangles the test paths (notes/pc-build.md)."""
        command = gate.ctest_command("C:/pinned/cmake/bin/cmake.exe", Path("build"))
        self.assertNotEqual(Path(command[0]).name, "ctest")


class GateTests(unittest.TestCase):
    def test_gates_match_ci(self) -> None:
        commands = gate.gate_commands("python", "cmake", Path("build"))
        joined = [" ".join(command) for command in commands]
        self.assertTrue(
            any("test_controls_backend.py --target windows --software" in line for line in joined)
        )
        self.assertTrue(any("test_path_layout.py --build build" in line for line in joined))
        self.assertTrue(any(line.endswith("--target pc_audit") for line in joined))

    def test_an_excluded_case_reaches_the_relocated_path_check(self) -> None:
        commands = gate.gate_commands("python", "cmake", Path("build"), None, ["pc_sdk_launchers"])
        layout = next(
            command for command in commands if "tools/pc/test_path_layout.py" in command
        )
        self.assertEqual(layout[layout.index("--exclude") + 1], "^pc_sdk_launchers$")

    def test_the_relocated_path_check_can_be_omitted(self) -> None:
        commands = gate.gate_commands("python", "cmake", Path("build"), with_layout=False)
        joined = [" ".join(command) for command in commands]
        self.assertFalse(any("test_path_layout.py" in line for line in joined))
        self.assertTrue(any(line.endswith("--target pc_audit") for line in joined))

    def test_skip_gates_leaves_only_the_build_steps(self) -> None:
        self.assertEqual(len(gate.gate_commands("python", "cmake", Path("build"))), 3)


class DepsTests(unittest.TestCase):
    def test_not_ready_when_empty(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            self.assertFalse(gate.deps_ready(Path(directory)))

    def test_ready_when_the_static_libraries_exist(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            lib = Path(directory) / "lib"
            lib.mkdir()
            (lib / "libpng16.a").write_bytes(b"")
            (lib / "libzs.a").write_bytes(b"")
            self.assertFalse(gate.deps_ready(Path(directory)))
            (lib / "libfreetype.a").write_bytes(b"")
            self.assertTrue(gate.deps_ready(Path(directory)))


class HostToolTests(unittest.TestCase):
    def test_without_xz_the_sdk_case_is_not_evaluable(self) -> None:
        cases = gate.unevaluable_tests("C:/Git/usr/bin", None)
        self.assertEqual([name for name, _ in cases], ["pc_sdk_launchers"])
        self.assertIn("xz", cases[0][1])

    def test_without_a_shell_the_sdk_case_is_not_evaluable(self) -> None:
        cases = gate.unevaluable_tests(None, "C:/usr/bin/xz.exe")
        self.assertIn("POSIX shell", cases[0][1])

    def test_a_shell_with_xz_runs_everything(self) -> None:
        self.assertEqual(gate.unevaluable_tests("C:/Git/usr/bin", "C:/usr/bin/xz.exe"), [])

    def test_posix_path_finds_git_usr_bin(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "Git"
            (root / "cmd").mkdir(parents=True)
            (root / "usr" / "bin").mkdir(parents=True)
            (root / "usr" / "bin" / "bash.exe").write_bytes(b"")
            fake_git = root / "cmd" / "git.exe"
            fake_git.write_bytes(b"")
            self.assertEqual(Path(gate.posix_path(str(fake_git))), root / "usr" / "bin")

    def test_posix_path_without_git(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            self.assertIsNone(gate.posix_path(str(Path(directory) / "git.exe")))


class CodePageTests(unittest.TestCase):
    def test_utf8_runs_the_relocated_path_gate(self) -> None:
        self.assertIsNone(gate.relocated_path_skip(65001))

    def test_a_non_utf8_code_page_is_not_evaluable(self) -> None:
        reason = gate.relocated_path_skip(1252)
        self.assertIn("1252", reason)
        self.assertIn("UTF-8", reason)

    def test_only_utf8_is_accepted(self) -> None:
        for code_page in (437, 850, 932, 1252, 65000):
            self.assertIsNotNone(gate.relocated_path_skip(code_page), code_page)


class CacheTests(unittest.TestCase):
    def write_cache(self, directory: Path, **entries: str) -> Path:
        lines = ["# a cache", ""]
        for key, value in entries.items():
            lines.append("%s:STRING=%s" % (key, value))
        cache = directory / "CMakeCache.txt"
        cache.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return cache

    def test_no_cache_is_no_conflict(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            self.assertIsNone(gate.cache_conflict(Path(directory)))

    def test_reuses_its_own_cache(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.write_cache(
                root,
                CMAKE_GENERATOR="Ninja",
                CMAKE_C_COMPILER="C:/tc/bin/i686-w64-mingw32-clang.exe",
            )
            self.assertIsNone(gate.cache_conflict(root))

    def test_refuses_a_visual_studio_cache(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.write_cache(
                root,
                CMAKE_GENERATOR="Visual Studio 18 2026",
                CMAKE_C_COMPILER="C:/Program Files/Microsoft Visual Studio/cl.exe",
            )
            conflict = gate.cache_conflict(root)
            self.assertIsNotNone(conflict)
            self.assertIn("Visual Studio 18 2026", conflict)

    def test_refuses_a_wrong_compiler_in_a_ninja_cache(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.write_cache(root, CMAKE_GENERATOR="Ninja", CMAKE_C_COMPILER="C:/msvc/cl.exe")
            conflict = gate.cache_conflict(root)
            self.assertIsNotNone(conflict)
            self.assertIn("i686-w64-mingw32-clang", conflict)


if __name__ == "__main__":
    unittest.main()
