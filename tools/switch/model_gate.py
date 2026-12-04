"""The Switch build's model-module table reader.

config/pc/model_gate.csv (the variant modules) and
config/pc/model_primary_gate.csv (the primary ones) describe the C modules
the game links for each shape. build_config.py turns their native rows into
build targets; this module only parses them. The matching and migration
tools that wrote the tables live in the original repository.
"""

from __future__ import annotations

import csv
import re
from pathlib import Path

import model_layout as layout  # noqa: E402

ROOT = layout.ROOT
TABLE = layout.path("config/pc/model_gate.csv")
COLUMNS = (
    "shape",
    "backend",
    "span",
    "data_start",
    "sources",
    "command_table",
    "identifier_a",
    "identifier_b",
    "images",
    "sha256_a",
    "sha256_b",
    "note",
)
INDEX_WIDTH = {"index8": 1, "index16": 2, "index32": 4}
IMAGE_SIZE = 0x5000
BASE = {"A": 0x8013B000, "B": 0x8017B000}
SLOT_SUFFIX = {"A": "", "B": "_slot1"}
MODULUS = re.compile(r"mod(\d+)")


class Kind:
    """The variant or primary modules: their table and build names."""

    def __init__(
        self,
        name: str,
        table: str,
        header: str,
        macro: str,
        prefix: str,
        base: dict[str, int],
        image_size: int,
        folder: str,
    ):
        self.name, self.table, self.header, self.macro = (
            name,
            layout.path(table),
            layout.path(header),
            macro,
        )
        self.table_name = table
        self.prefix, self.base, self.image_size, self.folder = (
            prefix,
            base,
            image_size,
            folder,
        )


VARIANT = Kind(
    "variant",
    "config/pc/model_gate.csv",
    "src/pc/overlays/model_gate_table.inc",
    "MODEL_GATE_ROW",
    "model_variant_",
    BASE,
    IMAGE_SIZE,
    "model_variant",
)
PRIMARY = Kind(
    "primary",
    "config/pc/model_primary_gate.csv",
    "src/pc/overlays/model_primary_gate_table.inc",
    "MODEL_PRIMARY_ROW",
    "model_primary_",
    {"A": 0x8013A000, "B": 0x8017A000},
    0x1000,
    "spanish_model_primary",
)


class Row(dict):
    """One shape's row; the numbers parsed."""

    KIND = VARIANT

    @property
    def shape(self) -> int:
        return int(self["shape"])

    @property
    def span(self) -> int:
        return int(self["span"], 0)

    @property
    def data_start(self) -> int | None:
        return int(self["data_start"], 0) if self["data_start"] else None

    @property
    def sources(self) -> list[int]:
        """The upstream header numbers the module's C is named after."""
        return (
            [int(number) for number in self["sources"].split(";")]
            if self["sources"]
            else [self.shape]
        )

    @property
    def command_table(self) -> tuple[int, int, int, int, int] | None:
        """(table offset, entry size, entries covered, work-area offset of the
        entry pointer or of the stored command index, the index's width in
        bytes: 0 for a pointer), None for `none` or no table."""
        text = self["command_table"]
        if text in ("", "none"):
            return None
        parts = text.split(":")
        if not 4 <= len(parts) <= 6:
            raise ValueError(text)
        table, stride, count, field = (int(part, 0) for part in parts[:4])
        if min(table, stride, count, field) < 0:
            raise ValueError(text)
        width = 0
        for extra in parts[4:]:
            if extra in INDEX_WIDTH and not width:
                width = INDEX_WIDTH[extra]
            elif not (
                MODULUS.fullmatch(extra)
                and int(extra[3:]) > 0
                and extra == parts[-1]
            ):
                raise ValueError(text)
        return table, stride, count, field, width

    @property
    def command_modulus(self) -> int:
        """N when the C indexes the table with command % N, else 0."""
        parts = self["command_table"].split(":")
        return (
            int(parts[-1][3:])
            if len(parts) > 4 and MODULUS.fullmatch(parts[-1])
            else 0
        )

    def identifier(self, slot: str) -> int:
        return int(self["identifier_" + slot.lower()])

    def sha256(self, slot: str) -> str:
        return self["sha256_" + slot.lower()]

    def module(self, slot: str) -> str:
        """The build's name for the shape's module in a slot."""
        return f"{self.KIND.prefix}{self.shape}{SLOT_SUFFIX[slot]}"

    def entry(self, slot: str) -> str:
        """The C's entry as the build names it."""
        return f"{self.module(slot)}__func_{self.KIND.base[slot] + 4:08X}"


class PrimaryRow(Row):
    """A primary module's shape; its sources stay empty."""

    KIND = PRIMARY


def row_class(kind: Kind) -> type:
    return PrimaryRow if kind.name == "primary" else Row


def load_table(path: Path = TABLE, kind: Kind = VARIANT) -> list[Row]:
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        if tuple(reader.fieldnames or ()) != COLUMNS:
            raise SystemExit(
                f"{path}: the columns are {reader.fieldnames}, not {list(COLUMNS)}"
            )
        return [row_class(kind)(row) for row in reader]


def native_rows(path: Path = TABLE) -> list[Row]:
    return [row for row in load_table(path) if row["backend"] == "native"]


def primary_rows(root: Path = ROOT) -> list[Row]:
    return load_table(layout.path(PRIMARY.table_name, root), PRIMARY)


def native_primary_rows(root: Path = ROOT) -> list[Row]:
    return [row for row in primary_rows(root) if row["backend"] == "native"]


_LISTED: dict[tuple, dict[str, list[str]]] = {}


def listed_sources(root: Path = ROOT) -> dict[str, list[str]]:
    """{module: [C files]} from config/pc/model_gate_sources.txt."""
    import model_gate_port

    path = layout.path("config/pc/model_gate_sources.txt", root)
    key = (str(path), path.stat().st_mtime_ns if path.exists() else 0)
    if key not in _LISTED:
        _LISTED[key] = model_gate_port.read_sections(path)
    return _LISTED[key]


def source_patterns(row: Row, slot: str, root: Path = ROOT) -> tuple[str, ...]:
    """The module's C files in a slot: the written list, or the shape's globs."""
    listed = listed_sources(root).get(row.module(slot))
    if listed:
        return tuple(listed)
    folder = row.KIND.folder + SLOT_SUFFIX[slot]
    return tuple(
        f"src/native_overlays/{folder}/variant{number}_*.c" for number in row.sources
    )
