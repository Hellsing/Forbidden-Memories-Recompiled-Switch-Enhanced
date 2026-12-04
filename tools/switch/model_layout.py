"""Repository paths for the model-gate readers.

The tables name files the way the repository does: src/..., config/pc/....
The matching and SDK tools that used to read another layout live in the
original repository.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def path(name: str, root: Path | None = None) -> Path:
    """The file or folder the repository calls `name`, under `root` or ROOT."""
    return Path(root) / name if root is not None else ROOT / name


def glob(pattern: str, root: Path | None = None) -> list[Path]:
    """Files matching a repository-relative pattern."""
    return list((Path(root) if root is not None else ROOT).glob(pattern))
