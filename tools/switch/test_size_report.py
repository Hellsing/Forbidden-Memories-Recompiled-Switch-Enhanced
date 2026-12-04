#!/usr/bin/env python3
"""Tests for the Switch .nro size report.

    python -m unittest discover -s tools/switch -p "test_size_report.py"
"""

from __future__ import annotations

import json
import struct
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import size_report as report  # noqa: E402


def homebrew_nro(text: int = 0x2000, rodata: int = 0x1000, data: int = 0x1000) -> bytes:
    """A devkitPro-style .nro header and enough padding to hold it."""
    total = text + rodata + data
    header = bytearray(0x40)
    struct.pack_into("<I", header, 0x00, 0x14000020)
    header[0x08:0x10] = b"HOMEBREW"
    header[0x10:0x14] = b"NRO0"
    struct.pack_into("<I", header, 0x18, total)
    struct.pack_into("<II", header, 0x20, 0, text)
    struct.pack_into("<II", header, 0x28, text, rodata)
    struct.pack_into("<II", header, 0x30, text + rodata, data)
    struct.pack_into("<I", header, 0x38, 0x4000)
    return bytes(header) + b"\0" * (total + 0x100 - len(header))


class NroHeaderTests(unittest.TestCase):
    def test_reads_the_homebrew_layout(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "test.nro"
            path.write_bytes(homebrew_nro())
            parsed = report.parse_nro(path)
        self.assertEqual(parsed["layout"], "homebrew")
        self.assertEqual(parsed["header"]["text"]["size"], 0x2000)
        self.assertEqual(parsed["header"]["rodata"]["size"], 0x1000)
        self.assertEqual(parsed["header"]["data"]["size"], 0x1000)
        self.assertEqual(parsed["header"]["bss_size"], 0x4000)
        self.assertEqual(parsed["header"]["overhead"], parsed["file_size"] - 0x4000)

    def test_rejects_a_file_without_the_magic(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "bad.nro"
            path.write_bytes(b"\0" * 0x100)
            with self.assertRaises(ValueError):
                report.parse_nro(path)

    def test_a_missing_elf_keeps_the_section_table(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "test.nro"
            path.write_bytes(homebrew_nro())
            parsed = report.build_report(path)
        self.assertFalse(parsed["code"]["available"])
        self.assertEqual(parsed["header"]["text"]["size"], 0x2000)


class SymbolTests(unittest.TestCase):
    def test_model_symbols_split_by_kind_and_slot(self) -> None:
        self.assertEqual(
            report.symbol_group("model_variant_54__func_8013B004"),
            "model variant slot A",
        )
        self.assertEqual(
            report.symbol_group("Memories_Unhooked_model_variant_645__func_8013B004"),
            "model variant slot A",
        )
        self.assertEqual(
            report.symbol_group("Memories_Unhooked_model_variant_645_slot1__func_8017B004"),
            "model variant slot B",
        )
        self.assertEqual(
            report.symbol_group("model_variant_54_slot1__func_8017B004"),
            "model variant slot B",
        )
        self.assertEqual(
            report.symbol_group("model_primary_38_slot1__copy"),
            "model primary slot B",
        )

    def test_other_symbols_fall_into_two_buckets(self) -> None:
        self.assertEqual(
            report.symbol_group("GuestRuntime_memcpy"),
            "port runtime and libraries",
        )
        self.assertEqual(report.symbol_group("func_80012345"), "game, libc and other")

    def test_nm_parser_keeps_only_sized_code(self) -> None:
        text = "\n".join(
            (
                "0000000000000000 0000000000000100 T model_variant_1__func_8013B004",
                "0000000000000100 0000000000000080 t helper",
                "0000000000000180 0000000000000020 D data",
                "00000000000001a0 0000000000000010 W weak",
                "no symbols",
            )
        )
        symbols = report.parse_nm(text)
        self.assertEqual(
            symbols,
            [
                {"name": "model_variant_1__func_8013B004", "size": 100},
                {"name": "helper", "size": 80},
                {"name": "weak", "size": 10},
            ],
        )

    def test_code_report_groups_and_sorts(self) -> None:
        symbols = [
            {"name": "model_variant_1__f", "size": 300},
            {"name": "model_variant_1_slot1__f", "size": 300},
            {"name": "Memories_Init", "size": 100},
        ]
        code = report.code_report(symbols)
        self.assertEqual(code["total"], 700)
        self.assertEqual(code["groups"][0]["name"], "model variant slot A")
        self.assertEqual(code["groups"][0]["bytes"], 300)
        self.assertEqual(code["top"][0], {"name": "model_variant_1__f", "bytes": 300})

    def test_section_spanning_symbols_are_separated(self) -> None:
        symbols = [
            {"name": "_start", "size": 0x1000},
            {"name": "func_80012345", "size": 0x100},
        ]
        kept, skipped = report.split_oversized(symbols, 0x800)
        self.assertEqual(kept, [{"name": "func_80012345", "size": 0x100}])
        self.assertEqual(skipped, [{"name": "_start", "size": 0x1000}])

    def test_json_round_trip(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "test.nro"
            path.write_bytes(homebrew_nro())
            parsed = report.build_report(path)
            encoded = json.dumps(parsed)
            decoded = json.loads(encoded)
        self.assertEqual(decoded["header"]["total_size"], 0x4000)


if __name__ == "__main__":
    unittest.main()
