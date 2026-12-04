"""Readers for the Switch build's generated model-gate lists.

config/pc/model_gate_sources.txt maps each native module to its C files;
config/pc/model_gate_names.txt gives upstream's names for resident functions
the ported modules call. The tools that generated them from upstream live in
the original repository.
"""

from pathlib import Path

import model_layout as layout  # noqa: E402

NAMES = layout.path("config/pc/model_gate_names.txt")


def read_sections(path: Path) -> dict[str, list[str]]:
    """{module: [C files]} from a bracketed list, as model_gate_sources.txt."""
    sections: dict[str, list[str]] = {}
    current = None
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if line.startswith("["):
                current = sections.setdefault(line[1:-1], [])
            elif current is not None:
                current.append(line)
    return sections


def read_names(path: Path = NAMES) -> dict[str, int]:
    """{symbol: address} from model_gate_names.txt."""
    names = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            parts = line.split()
            if len(parts) == 2 and not parts[0].startswith("#"):
                names[parts[0]] = int(parts[1], 16)
    return names
