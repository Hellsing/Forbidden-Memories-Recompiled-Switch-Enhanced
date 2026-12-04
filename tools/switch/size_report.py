#!/usr/bin/env python3
"""Report where a Switch homebrew .nro's bytes go.

    python3 tools/switch/size_report.py
    python3 tools/switch/size_report.py --nro dist/yfm-redecomp-*.nro \\
        --elf tmp/switch/memories.elf --json dist/report.size.json

The .nro header gives the text, rodata and data segment sizes and the bss
size. When the build's ELF is kept, the target's nm adds the code size of
every symbol, grouped by build module: the generated model overlays can be
told apart from the resident game, the runtime and the libraries.

The report is evidence, not a build gate. Exit status is 1 only when the
.nro cannot be read; a missing ELF or nm leaves the section table intact.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import struct
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
NRO_MAGIC = b"NRO0"
HEADER_SIZE = 0x40
CODE_TYPES = {"T", "t", "W", "w"}
MODEL_SYMBOL = re.compile(
    r"^(?:Memories_Unhooked_)?(model_variant|model_primary)_(\d+)(_slot1)?__"
)
MODEL_LABELS = {"model_variant": "model variant", "model_primary": "model primary"}
RUNTIME_PREFIXES = (
    "GuestRuntime_",
    "Memories_",
    "SoftGpu_",
    "Mods_",
    "Switch_",
    "Settings_",
    "Recorder_",
    "ReplayFile_",
    "Paths_",
    "Text_",
    "Cards_",
    "Saves_",
    "Audio_",
    "Render_",
    "SDL_",
    "FT_",
    "png_",
    "inflate",
)


def align(value: int, boundary: int = 0x1000) -> int:
    return (value + boundary - 1) & ~(boundary - 1)


def _layout(data: bytes, path: Path) -> tuple[str, dict]:
    """The segment table of either NRO header layout."""
    if data[0x10:0x14] == NRO_MAGIC:
        # devkitPro's homebrew NRO: a 0x10-byte Homebrew ABI prefix, then the
        # header with explicit segment offsets. This is what elf2nro writes
        # and what package_switch.py accepts.
        total = struct.unpack_from("<I", data, 0x18)[0]
        text_offset, text_size = struct.unpack_from("<II", data, 0x20)
        ro_offset, ro_size = struct.unpack_from("<II", data, 0x28)
        data_offset, data_size = struct.unpack_from("<II", data, 0x30)
        bss_size = struct.unpack_from("<I", data, 0x38)[0]
        return "homebrew", {
            "total_size": total,
            "text": {"offset": text_offset, "size": text_size},
            "rodata": {"offset": ro_offset, "size": ro_size},
            "data": {"offset": data_offset, "size": data_size},
            "bss_size": bss_size,
        }
    if data[0x04:0x08] == NRO_MAGIC:
        # The older libnx NroHeader: sizes only, segments contiguous.
        total = struct.unpack_from("<I", data, 0x08)[0]
        text_size, ro_size, data_size, bss_size = struct.unpack_from("<4I", data, 0x0C)
        ro_offset = align(text_size)
        data_offset = align(ro_offset + ro_size)
        return "libnx", {
            "total_size": total,
            "text": {"offset": 0, "size": text_size},
            "rodata": {"offset": ro_offset, "size": ro_size},
            "data": {"offset": data_offset, "size": data_size},
            "bss_size": bss_size,
        }
    raise ValueError(f"{path}: no NRO0 header at 0x10 or 0x04")


def parse_nro(path: Path) -> dict:
    """The .nro's file size and its header's segment table."""
    with path.open("rb") as handle:
        data = handle.read(HEADER_SIZE)
    if len(data) < HEADER_SIZE:
        raise ValueError(f"{path}: shorter than an NRO header")
    layout, header = _layout(data, path)
    file_size = path.stat().st_size
    if header["total_size"] > file_size:
        raise ValueError(
            f"{path}: header total {header['total_size']} exceeds the file's {file_size}"
        )
    segments = [header["text"], header["rodata"], header["data"]]
    for index, segment in enumerate(segments):
        end = segment["offset"] + segment["size"]
        if end > file_size:
            raise ValueError(f"{path}: segment {index} ends past the file")
    return {
        "nro": str(path),
        "layout": layout,
        "file_size": file_size,
        "header": {
            "total_size": header["total_size"],
            "overhead": file_size - header["total_size"],
            "text": header["text"],
            "rodata": header["rodata"],
            "data": header["data"],
            "bss_size": header["bss_size"],
        },
    }


def symbol_group(name: str) -> str:
    """The build module a code symbol belongs to."""
    match = MODEL_SYMBOL.match(name)
    if match:
        kind, _shape, slot1 = match.groups()
        return f"{MODEL_LABELS[kind]} slot {'B' if slot1 else 'A'}"
    if name.startswith(RUNTIME_PREFIXES):
        return "port runtime and libraries"
    return "game, libc and other"


def parse_nm(text: str) -> list[dict]:
    """Code symbols and their sizes from `nm --print-size` output."""
    symbols = []
    for line in text.splitlines():
        fields = line.split()
        if len(fields) != 4 or fields[2] not in CODE_TYPES:
            continue
        try:
            size = int(fields[1], 10)
        except ValueError:
            continue
        if size:
            symbols.append({"name": fields[3], "size": size})
    return symbols


def find_nm(explicit: str | None = None) -> str:
    if explicit:
        return explicit
    devkit = Path(os.environ.get("DEVKITPRO", "/opt/devkitpro"))
    candidate = devkit / "devkitA64/bin/aarch64-none-elf-nm"
    if candidate.is_file():
        return str(candidate)
    for name in ("aarch64-none-elf-nm", "llvm-nm", "nm"):
        found = shutil.which(name)
        if found:
            return found
    raise FileNotFoundError("no nm found; set DEVKITPRO or pass --nm")


def code_report(symbols: list[dict], top: int = 15) -> dict:
    """Code bytes by build module and the largest symbols."""
    total = sum(symbol["size"] for symbol in symbols)
    grouped: dict[str, int] = {}
    for symbol in symbols:
        group = symbol_group(symbol["name"])
        grouped[group] = grouped.get(group, 0) + symbol["size"]
    groups = [
        {
            "name": name,
            "bytes": size,
            "share": size / total if total else 0.0,
        }
        for name, size in sorted(grouped.items(), key=lambda item: -item[1])
    ]
    largest = [
        {"name": symbol["name"], "bytes": symbol["size"]}
        for symbol in sorted(symbols, key=lambda item: -item["size"])[:top]
    ]
    return {"total": total, "groups": groups, "top": largest}


def split_oversized(symbols: list[dict], limit: int) -> tuple[list[dict], list[dict]]:
    """Separate symbols that carry a whole section from real code sizes.

    The linker gives `_start` the size of the .text section it opens, which
    would otherwise count the complete text a second time.
    """
    kept = [symbol for symbol in symbols if symbol["size"] <= limit]
    skipped = [symbol for symbol in symbols if symbol["size"] > limit]
    return kept, skipped


def build_report(nro: Path, elf: Path | None = None, nm: str | None = None, top: int = 15) -> dict:
    """The complete report; a missing ELF only drops the code breakdown."""
    report = parse_nro(nro)
    if elf is None or not elf.is_file():
        report["code"] = {
            "elf": str(elf) if elf else None,
            "available": False,
            "reason": "no ELF kept beside the build",
        }
        return report
    try:
        tool = find_nm(nm)
        result = subprocess.run(
            [tool, "--print-size", "--size-sort", "--radix=d", str(elf)],
            capture_output=True,
            text=True,
        )
        if result.returncode:
            raise RuntimeError(f"{tool} failed: {result.stderr.strip()}")
        symbols = parse_nm(result.stdout)
        limit = max(report["header"]["text"]["size"] // 2, 1)
        symbols, skipped = split_oversized(symbols, limit)
        code = code_report(symbols, top=top)
        code.update({"elf": str(elf), "available": True, "nm": tool})
        if skipped:
            code["skipped"] = [
                {"name": symbol["name"], "bytes": symbol["size"]}
                for symbol in skipped
            ]
        report["code"] = code
    except (OSError, RuntimeError, FileNotFoundError) as error:
        report["code"] = {
            "elf": str(elf),
            "available": False,
            "reason": str(error),
        }
    return report


def _row(label: str, size: int, share: float | None) -> str:
    percent = f"{share:6.1%}" if share is not None else "      "
    return f"  {label:<34}{size:>14,}{percent:>8}"


def render(report: dict) -> str:
    """The human-readable table."""
    lines = [
        f"file: {report['nro']}",
        f"size: {report['file_size']:,} bytes",
        "",
        "segments",
    ]
    header = report["header"]
    total = max(header["total_size"], 1)
    for name in ("text", "rodata", "data"):
        size = header[name]["size"]
        lines.append(_row("." + name, size, size / total))
    lines.append(_row("header, icon, nacp", header["overhead"], header["overhead"] / report["file_size"]))
    lines.append(_row("bss (not in the file)", header["bss_size"], None))
    code = report.get("code", {})
    if code.get("available"):
        lines += ["", f"code by module (nm: {code['nm']})"]
        for group in code["groups"]:
            lines.append(_row(group["name"], group["bytes"], group["share"]))
        lines.append(_row("total", code["total"], 1.0))
        if code.get("skipped"):
            names = ", ".join(
                f"{symbol['name']} ({symbol['bytes']:,})" for symbol in code["skipped"][:5]
            )
            lines.append(f"  skipped as section-spanning: {names}")
        if code["top"]:
            lines += ["", "largest symbols"]
            for symbol in code["top"]:
                lines.append(f"  {symbol['bytes']:>12,}  {symbol['name']}")
    else:
        lines += ["", f"code: not reported ({code.get('reason', 'no ELF')})"]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--nro", type=Path, default=ROOT / "tmp/switch/memories.nro")
    parser.add_argument("--elf", type=Path, help="default: memories.elf beside the .nro")
    parser.add_argument("--nm", help="the target's nm; default: devkitA64's")
    parser.add_argument("--json", type=Path, help="also write the report here")
    parser.add_argument("--top", type=int, default=15, help="largest symbols to list (default 15)")
    args = parser.parse_args()

    elf = args.elf if args.elf is not None else args.nro.parent / "memories.elf"
    try:
        report = build_report(args.nro, elf, args.nm, top=args.top)
    except (OSError, ValueError) as error:
        print(f"size report: {error}")
        return 1
    print(render(report))
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(report, indent=2) + "\n")
        print(f"\njson: {args.json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
