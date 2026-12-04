"""Linked-in Switch code mods with PS1 guest data layouts.

Horizon gives homebrew no executable memory to load code from a file, so the
repository's code mods are translated and linked into the .nro
(MEMORIES_BUILTIN_CODE_MODS, src/pc/mods/builtin_mods.h). The game's LLVM
translation is used for each mod, not an ordinary LP64 recompile.
"""

import hashlib
import json
import re
import subprocess
from pathlib import Path

from guest_build import CHECKED_LIBC, HOST_LIBC, guest_frontend_flags
from llvm_guest import ROOT, inspect, normalize, process, validate_c_abi

MODULE_DATA = re.compile(r"^D_801[37][A-F][0-9A-F]{3}$")
IR_GLOBAL = re.compile(r'^@"?([\w.$]+)"? = (\S+)', re.M)
GAME_FLAGS_MARKER = b"memories-build: game-flags"
GAME_FLAGS = ["-O0", "-fwrapv", "-fno-strict-aliasing"]


def module_data(name):
    """Whether the game binds `name` by its address (MODULE_DATA, in range)."""
    if not MODULE_DATA.match(name):
        return False
    address = int(name[2:], 16)
    return 0x8013A000 <= address < 0x80140000 or 0x8017A000 <= address < 0x80180000


def module_definitions(text):
    """The module-range data names a unit's LLVM IR defines."""
    return {
        name
        for name, linkage in IR_GLOBAL.findall(text)
        if module_data(name) and linkage != "external"
    }


def module_pins(text, pins, mod_defined=()):
    """The pins a translated unit goes through the guest pass with.

    `pins` is the game's pinned data, plus each module-range data name the
    unit declares and does not define, pinned to its address as the game's
    own data is. A module-range name the unit defines is left out, even one
    the game pins: the pass replaces every global of a pinned name, a
    definition too, and the mod's own copy must stay its own. So is one
    another of the mod's units defines (`mod_defined`).
    """
    declared, defined = set(), set(mod_defined)
    for name, linkage in IR_GLOBAL.findall(text):
        if module_data(name):
            (declared if linkage == "external" else defined).add(name)
    if not declared and not defined:
        return pins
    pins = {name: address for name, address in pins.items() if name not in defined}
    for name in declared - defined:
        pins.setdefault(name, int(name[2:], 16))
    return pins


def unit_flags(source):
    """GAME_FLAGS for a source naming GAME_FLAGS_MARKER in its first KiB."""
    try:
        with open(source, "rb") as handle:
            return list(GAME_FLAGS) if GAME_FLAGS_MARKER in handle.read(1024) else []
    except OSError:
        return []


def mod_pins(summary, pin_tables):
    """Build mod guest pins without replacing native PC-owned storage."""
    pc_storage_globals = summary.get("pc_storage_globals")
    if not isinstance(pc_storage_globals, list) or any(
        not isinstance(symbol, str) for symbol in pc_storage_globals
    ):
        raise SystemExit(
            "game summary is missing the pc_storage_globals list; rebuild the Switch game"
        )
    native_storage = set(pc_storage_globals)
    pins = {}
    for table in pin_tables:
        for symbol, address in table.items():
            if symbol not in native_storage:
                pins.setdefault(symbol, address)
    return pins


def validate_imports(text, signatures):
    """Validate the entry ABI and every known game import before translation."""
    has_entry = False
    for name, signature in inspect(text)["signatures"].items():
        if name == "MemoriesModInit" and signature["definition"]:
            validate_c_abi(name, signature)
            if (
                signature["result"] != "i32"
                or signature["variadic"]
                or signature["parameters"]
                != [
                    {"kind": "ptr", "signext": False},
                    {"kind": "ptr", "signext": False},
                ]
            ):
                raise SystemExit(
                    "MemoriesModInit must return int and accept (const MemoriesModHost *, MemoriesMod *)"
                )
            has_entry = True
        if signature["definition"] or name not in signatures:
            continue
        validate_c_abi(name, signature)
        expected = signatures[name]
        for key in (
            "result",
            "result_signext",
            "parameters",
            "variadic",
            "calling_convention",
        ):
            if signature[key] != expected[key]:
                raise SystemExit(f"Switch mod ABI mismatch for {name}: {key}")
    return has_entry


def compile_units(
    sources,
    folder,
    compiler,
    flags,
    aliases,
    signatures,
    pins,
    object_flags,
    unit_prefix="MemoriesModRegisterUnit_",
):
    """Compile original C at O0, lower guest accesses, then generate O2 objects."""
    objects, routines = [], []
    has_entry = False
    # Every unit to IR first (a unit that asks for the game's flags gets
    # them, unit_flags), and the module-range names any of them defines: one
    # unit's own copy is never pinned in another (module_pins).
    defined = set()
    for index, source in enumerate(sources):
        raw = folder / f"{index}.raw.ll"
        subprocess.run(
            [
                compiler,
                *flags,
                *unit_flags(str(source)),
                "-S",
                "-emit-llvm",
                str(source),
                "-o",
                str(raw),
            ],
            check=True,
        )
        defined |= module_definitions(raw.read_text())
    for index, source in enumerate(sources):
        raw = folder / f"{index}.raw.ll"
        routine = f"{unit_prefix}{index}"
        text = normalize(raw.read_text(), aliases)
        has_entry = validate_imports(text, signatures) or has_entry
        text = normalize(
            text,
            {
                name: "GuestRuntime_" + name
                for name in HOST_LIBC
                | CHECKED_LIBC
                | {"malloc", "calloc", "realloc", "free"}
            },
        )
        text = process(
            "translate",
            text,
            pins=module_pins(text, pins, defined),
            registration=routine,
            mod_unit=True,
        )
        ir = folder / f"{index}.ll"
        ir.write_text(text)
        obj = folder / f"{index}.o"
        subprocess.run(
            [compiler, *object_flags, "-O2", "-c", str(ir), "-o", str(obj)],
            check=True,
        )
        objects.append(str(obj))
        routines.append(routine)
    if not has_entry:
        raise SystemExit("mod sources do not define MemoriesModInit")
    return objects, routines


def registration_source(routines, suffix=""):
    """MemoriesModRegisterGlobals/UnregisterGlobals over each unit's routine."""
    return (
        "".join(
            f"extern void {name}(void); extern void {name}_Unregister(void);\n"
            for name in routines
        )
        + f"void MemoriesModRegisterGlobals{suffix}(void) {{\n"
        + "".join(f"{name}();\n" for name in routines)
        + "}\n"
        + f"void MemoriesModUnregisterGlobals{suffix}(void) {{\n"
        + "".join(f"{name}_Unregister();\n" for name in reversed(routines))
        + "}\n"
    )


def builtin_symbol(mod_id):
    """The C suffix a linked-in mod's entry points take: its id, as C."""
    return re.sub(r"[^A-Za-z0-9_]", "_", mod_id)


def build_builtin(directory, build, *, compiler, host_flags, aliases, signatures, pins, tools):
    """Build one code mod as a relocatable object to link into the .nro.

    The units are translated as for the game; then they and the registration
    are merged (ld -r), MemoriesModInit becomes MemoriesModInit__<symbol>,
    and every other name the mod defines is made local, so that no two mods
    and no mod and the game collide. tools holds "ld" and "objcopy" for the
    target. Returns (library, symbol, object, hash).
    """
    directory = Path(directory).resolve()
    sources = sorted(directory.glob("*.c"))
    if not sources:
        raise SystemExit(f"{directory}: no C sources")
    manifest = json.loads((directory / "mod.json").read_text(encoding="utf-8-sig"))
    library = manifest.get("library")
    if not library or "/" in library or "." in library.removesuffix(".o"):
        raise SystemExit(f"{directory}: a linked-in mod's library must be a plain name")
    library = library.removesuffix(".o")
    symbol = builtin_symbol(manifest.get("id") or directory.name)
    flags = [
        *guest_frontend_flags(host_flags),
        "-fno-common",
        "-DMEMORIES_MOD",
        "-I" + str(directory),
        "-Wno-gnu-folding-constant",
        "-Wno-pointer-to-int-cast",
    ]
    key = hashlib.sha256(
        json.dumps(
            {
                "flags": flags,
                "compiler": compiler,
                "sources": [
                    (path.name, hashlib.sha256(path.read_bytes()).hexdigest())
                    for path in sources
                ],
                "headers": hashlib.sha256(
                    b"".join(
                        path.read_bytes() for path in sorted(directory.glob("*.h"))
                    )
                ).hexdigest(),
                "manifest": hashlib.sha256((directory / "mod.json").read_bytes()).hexdigest(),
                "aliases": aliases,
                "signatures": signatures,
                "pins": pins,
                "tools": [
                    hashlib.sha256(path.read_bytes()).hexdigest()
                    for path in (
                        Path(__file__),
                        ROOT / "tools/switch/llvm_guest.py",
                        ROOT / "tools/switch/llvm/guest_ir.cpp",
                        ROOT / "tools/switch/guest_build.py",
                    )
                ],
            },
            sort_keys=True,
        ).encode()
    ).hexdigest()
    folder = Path(build) / "mods" / f"{symbol}-{key[:16]}"
    final = folder / f"{symbol}.o"
    if not final.is_file():
        folder.mkdir(parents=True, exist_ok=True)
        objects, routines = compile_units(
            sources,
            folder,
            compiler,
            flags,
            aliases,
            signatures,
            pins,
            host_flags,
            unit_prefix=f"MemoriesModRegisterUnit_{symbol}_",
        )
        registration = folder / "registration.c"
        registration.write_text(registration_source(routines, "__" + symbol))
        subprocess.run(
            [
                compiler,
                *host_flags,
                "-O2",
                "-c",
                str(registration),
                "-o",
                str(folder / "registration.o"),
            ],
            check=True,
        )
        merged, renamed = folder / "merged.o", folder / "renamed.o"
        subprocess.run(
            [tools["ld"], "-r", "-o", str(merged), *objects, str(folder / "registration.o")],
            check=True,
        )
        entries = [
            f"MemoriesModInit__{symbol}",
            f"MemoriesModRegisterGlobals__{symbol}",
            f"MemoriesModUnregisterGlobals__{symbol}",
        ]
        subprocess.run(
            [
                tools["objcopy"],
                f"--redefine-sym=MemoriesModInit={entries[0]}",
                str(merged),
                str(renamed),
            ],
            check=True,
        )
        staged = folder / f".{symbol}.o"
        subprocess.run(
            [
                tools["objcopy"],
                *[f"--keep-global-symbol={name}" for name in entries],
                str(renamed),
                str(staged),
            ],
            check=True,
        )
        staged.replace(final)
    digest = int(hashlib.sha256(final.read_bytes()).hexdigest()[:8], 16)
    print(f"{final}: {library}, {len(sources)} translated source(s), linked in", flush=True)
    return library, symbol, final, digest


def builtin_files(directory):
    """A linked-in mod's folder as the Switch writes it (builtin_mods.h)."""
    directory = Path(directory).resolve()
    tracked = subprocess.check_output(
        ["git", "ls-files", "-z", "--", str(directory)], cwd=ROOT, text=True
    ).split("\0")
    files = []
    for name in sorted(name for name in tracked if name):
        path = ROOT / name
        if path.suffix in (".c", ".h", ".o", ".dylib") or not path.is_file():
            continue
        files.append((path.relative_to(directory.parent).as_posix(), path.read_bytes()))
    return files


def builtin_table(mods, files=()):
    """builtin_mods.c: the rows of builtin_mods.h and the mods' data files."""
    lines = ['#include "pc/mods/builtin_mods.h"\n']
    for _, symbol, _, _ in mods:
        lines.append(
            f"int MemoriesModInit__{symbol}(const MemoriesModHost *, MemoriesMod *);\n"
            f"void MemoriesModRegisterGlobals__{symbol}(void);\n"
            f"void MemoriesModUnregisterGlobals__{symbol}(void);\n"
        )
    lines.append("const MemoriesBuiltinMod Memories_BuiltinMods[] = {\n")
    for library, symbol, _, digest in mods:
        lines.append(
            f'    {{"{library}", MemoriesModInit__{symbol}, MemoriesModRegisterGlobals__{symbol}, '
            f"MemoriesModUnregisterGlobals__{symbol}, 0x{digest:08x}u}},\n"
        )
    if not mods:
        lines.append("    {0, 0, 0, 0, 0},\n")
    lines.append("};\n")
    lines.append(f"const unsigned Memories_BuiltinModCount = {len(mods)};\n")
    for index, (_, data) in enumerate(files):
        body = ",".join(str(byte) for byte in data) or "0"
        lines.append(f"static const unsigned char builtin_file_{index}[] = {{{body}}};\n")
    lines.append("const MemoriesBuiltinModFile Memories_BuiltinModFiles[] = {\n")
    for index, (path, data) in enumerate(files):
        lines.append(f"    {{{json.dumps(path)}, builtin_file_{index}, {len(data)}u}},\n")
    if not files:
        lines.append("    {0, 0, 0},\n")
    lines.append("};\n")
    lines.append(f"const unsigned Memories_BuiltinModFileCount = {len(files)};\n")
    return "".join(lines)
