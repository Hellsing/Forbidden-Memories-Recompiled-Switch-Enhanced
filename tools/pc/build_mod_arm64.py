"""Build native macOS code mods while retaining PS1 guest data layouts.

This uses the game's structured LLVM translation, not an ordinary LP64
recompile. The existing ELF object is preserved for Linux/Windows.
"""

import hashlib
import json
import re
import subprocess
import tempfile
from pathlib import Path

from build_config import MACOS_MINIMUM
from build_mod import module_definitions, module_pins, unit_flags
from guest_build import (
    CHECKED_LIBC,
    HOST_LIBC,
    guest_frontend_flags,
    maps,
)
from llvm_guest import ROOT, inspect, normalize, process, toolchain, validate_c_abi
from macos_deps import sdk_path


# Pointer-free math entries from src/pc/mods/mod_libc.c. Calls taking guest
# pointers must use the game's translated wrappers, never libSystem directly.
SYSTEM_MATH_IMPORTS = frozenset({
    "acos", "asin", "atan", "atan2", "atan2f", "ceil", "ceilf", "cos", "cosf",
    "exp", "expf", "fabs", "fabsf", "floor", "floorf", "fmod", "fmodf", "log",
    "log10", "logf", "pow", "powf", "sin", "sinf", "sqrt", "sqrtf", "tan", "tanf",
})
SYSTEM_RUNTIME_IMPORTS = {"abort", "dyld_stub_binder"}


def mod_pins(summary, pin_tables):
    """Build mod guest pins without replacing native PC-owned storage."""
    pc_storage_globals = summary.get("pc_storage_globals")
    if not isinstance(pc_storage_globals, list) or any(
        not isinstance(symbol, str) for symbol in pc_storage_globals
    ):
        raise SystemExit(
            "game summary is missing the pc_storage_globals list; rebuild the ARM64 game"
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
                raise SystemExit(f"ARM64 mod ABI mismatch for {name}: {key}")
    return has_entry


def compile_units(sources, folder, compiler, sdk, flags, aliases, signatures, pins,
                  object_flags=None, unit_prefix="MemoriesModRegisterUnit_"):
    """Compile original C at O0, lower guest accesses, then generate O2 objects.

    object_flags replace the macOS ones for the O2 step (the Switch:
    switch_deps.compile_flags()); unit_prefix names each unit's registration
    routine, unique per mod where several are linked into one game."""
    if object_flags is None:
        object_flags = ["-isysroot", sdk, f"-mmacosx-version-min={MACOS_MINIMUM}"]
    objects, routines = [], []
    has_entry = False
    # Every unit to IR first (a unit that asks for the game's flags gets
    # them, build_mod.unit_flags), and the module-range names any of them
    # defines: one unit's own copy is never pinned in another (module_pins).
    defined = set()
    for index, source in enumerate(sources):
        raw = folder / f"{index}.raw.ll"
        subprocess.run(
            [compiler, *flags, *unit_flags(str(source)), "-S", "-emit-llvm", str(source), "-o", str(raw)],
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
            [
                compiler,
                *object_flags,
                "-O2",
                "-c",
                str(ir),
                "-o",
                str(obj),
            ],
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


def link_library(folder, library_name, objects, routines, compiler, sdk, exported):
    """Pair global registration/cleanup and reject imports absent from the game."""
    registration = folder / "registration.c"
    registration.write_text(registration_source(routines))
    staged = folder / library_name
    staged.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            compiler,
            "-isysroot",
            sdk,
            f"-mmacosx-version-min={MACOS_MINIMUM}",
            "-dynamiclib",
            "-Wl,-undefined,dynamic_lookup",
            *objects,
            str(registration),
            "-o",
            str(staged),
        ],
        check=True,
    )
    # dyld resolves these without consulting game exports. Only pointer-free
    # math and runtime helpers may bypass the translated guest wrappers.
    rows = subprocess.check_output(["nm", "-u", "-m", str(staged)], text=True).splitlines()
    system_imports = set()
    for line in rows:
        match = re.search(r' external (\S+) \(from libSystem\)$', line)
        if match:
            name = match.group(1)
            system_imports.add(name[1:] if name.startswith('_') else name)
    # Mach-O prepends one underscore; preserve names beginning with one.
    imports = {
        line.strip()[1:] if line.strip().startswith("_") else line.strip()
        for line in subprocess.check_output(
            ["nm", "-u", str(staged)], text=True
        ).splitlines()
        if line.strip()
    }
    unsafe_system = system_imports - SYSTEM_MATH_IMPORTS - SYSTEM_RUNTIME_IMPORTS
    if unsafe_system:
        raise SystemExit(
            "ARM64 mod cannot import from libSystem: "
            + ", ".join(sorted(unsafe_system))
        )
    missing = imports - exported - system_imports - SYSTEM_RUNTIME_IMPORTS
    if missing:
        raise SystemExit("ARM64 game does not provide: " + ", ".join(sorted(missing)))
    return staged


def builtin_symbol(mod_id):
    """The C suffix a linked-in mod's entry points take: its id, as C."""
    return re.sub(r"[^A-Za-z0-9_]", "_", mod_id)


def build_builtin(directory, build, *, compiler, host_flags, aliases, signatures, pins, tools):
    """One code mod as a relocatable object to link into a game that cannot
    load code (the Switch, builtin_mods.h).

    The units are translated as for build(); then they and the registration
    are merged (ld -r), MemoriesModInit becomes MemoriesModInit__<symbol>,
    and every other name the mod defines is made local, so that no two mods
    and no mod and the game collide. tools holds "ld" and "objcopy" for the
    target. Returns (library, symbol, object, hash)."""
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
        *guest_frontend_flags(None, host=host_flags),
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
                        path.read_bytes()
                        for path in sorted(directory.glob("*.h"))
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
                        ROOT / "tools/pc/llvm_guest.py",
                        ROOT / "tools/pc/llvm/guest_ir.cpp",
                        ROOT / "tools/pc/guest_build.py",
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
            sources, folder, compiler, None, flags, aliases, signatures, pins,
            object_flags=host_flags, unit_prefix=f"MemoriesModRegisterUnit_{symbol}_",
        )
        registration = folder / "registration.c"
        registration.write_text(registration_source(routines, "__" + symbol))
        subprocess.run(
            [compiler, *host_flags, "-O2", "-c", str(registration), "-o", str(folder / "registration.o")],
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
            [tools["objcopy"], f"--redefine-sym=MemoriesModInit={entries[0]}", str(merged), str(renamed)],
            check=True,
        )
        staged = folder / f".{symbol}.o"
        subprocess.run(
            [tools["objcopy"], *[f"--keep-global-symbol={name}" for name in entries], str(renamed), str(staged)],
            check=True,
        )
        staged.replace(final)
    digest = int(hashlib.sha256(final.read_bytes()).hexdigest()[:8], 16)
    print(f"{final}: {library}, {len(sources)} translated source(s), linked in", flush=True)
    return library, symbol, final, digest


def builtin_files(directory):
    """A linked-in mod's folder as the Switch writes it (builtin_mods.h):
    its tracked files under mods/, without sources."""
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
    """builtin_mods.c: the rows of builtin_mods.h for build_builtin's mods,
    and their folders' files (builtin_files)."""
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


def build(directory, out=None, *, game=None):
    directory = Path(directory).resolve()
    sources = sorted(directory.glob("*.c"))
    if not sources:
        raise SystemExit(f"{directory}: no C sources")
    manifest = json.loads((directory / "mod.json").read_text(encoding="utf-8-sig"))
    library = manifest.get("library")
    if not library or Path(library).is_absolute() or ".." in Path(library).parts:
        raise SystemExit("mod.json must specify a relative library name inside the mod")
    library_name = (
        library
        if "." in library and not library.endswith(".o")
        else (library[:-2] if library.endswith(".o") else library) + ".dylib"
    )
    output = Path(out).resolve() / library_name if out else directory / library_name
    output.parent.mkdir(parents=True, exist_ok=True)
    game = Path(game).resolve() if game else ROOT / "tmp/pc/macos"
    if not (game / "exports.txt").is_file():
        raise SystemExit(
            "build the ARM64 game first; its exports.txt validates mod imports"
        )
    exported = set((game / "exports.txt").read_text().split())
    signatures = json.loads((game / "mod_signatures.json").read_text())
    game_summary_path = game / "summary.json"
    game_summary_bytes = game_summary_path.read_bytes()
    game_summary = json.loads(game_summary_bytes)
    aliases = dict(game_summary["aliases"])
    aliases.update(
        dict(
            line.split()
            for line in (ROOT / "config/pc/host_symbol_renames.txt")
            .read_text()
            .splitlines()
            if line.strip()
        )
    )
    aliases.update(rand="Mods_ModRand", srand="Mods_ModSrand")
    compiler = str(toolchain() / "bin/clang")
    sdk = str(sdk_path())
    flags = [
        *guest_frontend_flags(sdk),
        "-fno-common",
        "-DMEMORIES_MOD",
        "-I" + str(directory),
        "-Wno-gnu-folding-constant",
        "-Wno-pointer-to-int-cast",
    ]
    revision = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
    ).strip()
    compiler_version = subprocess.check_output(
        [compiler, "--version"], text=True
    ).splitlines()[0]
    game_fingerprint = game / "build-fingerprint.txt"
    fingerprint_data = {
        "revision": revision,
        "compiler": compiler,
        "compiler_version": compiler_version,
        "sdk": sdk,
        "flags": flags,
        "object_flags": ["-O2"],
        "mod_builder": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "sources": [
            (path.name, hashlib.sha256(path.read_bytes()).hexdigest())
            for path in sources
        ],
        "mod_directory": str(directory),
        "manifest": hashlib.sha256((directory / "mod.json").read_bytes()).hexdigest(),
        "game_fingerprint": game_fingerprint.read_text().strip()
        if game_fingerprint.exists()
        else None,
        "game_summary": hashlib.sha256(game_summary_bytes).hexdigest(),
        "llvm_guest": hashlib.sha256(
            (ROOT / "tools/pc/llvm_guest.py").read_bytes()
        ).hexdigest(),
        "guest_ir": hashlib.sha256(
            (ROOT / "tools/pc/llvm/guest_ir.cpp").read_bytes()
        ).hexdigest(),
        "guest_build": hashlib.sha256(
            (ROOT / "tools/pc/guest_build.py").read_bytes()
        ).hexdigest(),
        "marshalling": hashlib.sha256(
            (ROOT / "tools/pc/native_call_marshalling.py").read_bytes()
        ).hexdigest(),
        "toolchain_config": hashlib.sha256(
            (ROOT / "tools/pc/macos_toolchain.json").read_bytes()
        ).hexdigest(),
    }
    cache_key = hashlib.sha256(
        json.dumps(fingerprint_data, sort_keys=True).encode()
    ).hexdigest()
    folder = ROOT / "tmp/pc/mod-build-arm64" / cache_key[:20]
    folder.mkdir(parents=True, exist_ok=True)
    pins = mod_pins(game_summary, maps().values())
    objects, routines = compile_units(
        sources, folder, compiler, sdk, flags, aliases, signatures, pins
    )
    staged = link_library(
        folder, library_name, objects, routines, compiler, sdk, exported
    )
    with tempfile.NamedTemporaryFile(
        dir=output.parent, prefix="." + output.name, delete=False
    ) as temporary:
        temporary.write(staged.read_bytes())
        temporary_path = Path(temporary.name)
    temporary_path.chmod(0o755)
    temporary_path.replace(output)
    print(f"{output}: macOS ARM64, {len(sources)} translated source(s)")
    return output
