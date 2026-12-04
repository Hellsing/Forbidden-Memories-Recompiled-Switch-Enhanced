"""Shared guest address tables and host compiler flags for games and mods."""

from build_config import ROOT

HOST_LIBC = {
    "printf",
    "sprintf",
    "strcmp",
    "strcpy",
    "bzero",
    "qsort",
    "memcpy",
    "memset",
    "memmove",
    "strlen",
    "strcat",
    "strncmp",
    "strncpy",
    "memcmp",
    "snprintf",
    "vsnprintf",
    "strchr",
    "strrchr",
    "strnlen",
    "strcspn",
    "strspn",
    "strstr",
    "memchr",
    "strtol",
    "strtoul",
    "strtod",
    "atoi",
    "strncat",
    "bsearch",
    "fgets",
    "fread",
    "fwrite",
    "fseek",
    "ftell",
    "fclose",
    "isalnum",
    "isdigit",
    "isspace",
    "tolower",
}
CHECKED_LIBC = {
    "__memcpy_chk",
    "__memmove_chk",
    "__memset_chk",
    "__strcpy_chk",
    "__strncpy_chk",
    "__strcat_chk",
    "__strncat_chk",
    "__sprintf_chk",
    "__snprintf_chk",
    "__vsprintf_chk",
    "__vsnprintf_chk",
    "__strlcpy_chk",
    "__strlcat_chk",
}


def maps():
    result, active = {}, None
    for line in (ROOT / "config/pc/guest_addresses.txt").read_text().splitlines():
        if line.startswith("["):
            active = line[1:-1]
            result[active] = {}
        elif active and len(line.split()) == 2:
            name, address = line.split()
            result[active][name] = int(address, 16)
    return result


def guest_frontend_flags(host_flags):
    """Preserve the PS1 layout until structured guest-memory lowering.

    host_flags are the Switch's target flags from switch_deps.compile_flags().
    """
    return [
        *host_flags,
        "-std=gnu11",
        "-fms-extensions",
        "-O0",
        "-fno-strict-aliasing",
        "-ffp-contract=off",
        "-fwrapv",
        "-fno-stack-protector",
        "-DMEMORIES_PC",
        "-DMEMORIES_TRANSLATED",
        "-D_LANGUAGE_C",
        "-DLANGUAGE_C",
        "-D_DEFAULT_SOURCE",
        "-I" + str(ROOT / "src"),
    ]
