# WSL2 build host

Windows cannot build the `.nro` natively. The build needs POSIX devkitPro,
`pkg-config` and a host LLVM 21 build of the guest IR pass
([Nintendo Switch](switch.md) → "Building"). This note is the Windows host
recipe: Ubuntu 24.04 under WSL2, the devkitPro toolchain, and the evidence the
repository expects from it.

This note is host setup only. It does not change the build, add a Windows build
target, or stand in for console acceptance. The `ubuntu-24.04` CI job stays the
release-build authority and a Switch 1 with Atmosphère stays the acceptance
authority (ADR 0002).

## Requirements

- Windows 11 with WSL2 and Ubuntu 24.04 LTS, matching the CI baseline.
- About 3 GB for the Linux packages and devkitPro, 3 GB for the pinned LLVM
  download and extraction, and 120 MB for the ELF and `.nro`.
- No disc, BIOS, memory card, save or key. The build needs none of them.

## Install WSL2 and Ubuntu

In an elevated PowerShell:

```powershell
wsl --install -d Ubuntu-24.04
```

Reboot, then create the UNIX user on first launch. In a normal PowerShell:

```powershell
wsl --update
wsl --set-default-version 2
wsl -l -v          # Ubuntu-24.04, VERSION 2
```

If the distro does not register, install it without launching and run the setup
as root:

```powershell
wsl --install -d Ubuntu-24.04 --no-launch
wsl -d Ubuntu-24.04 -u root -- bash
```

`%UserProfile%\.wslconfig` keeps the VM from taking the whole machine. On a
16 GB host, 8 GB of RAM and 8 processors leave Windows responsive while the
build runs:

```ini
[wsl2]
memory=8GB
processors=8
swap=2GB
```

## Linux packages

Run as root inside WSL. The list is what `tools/switch/llvm_guest.py` and the
CMake host tests actually need:

```sh
apt-get update
apt-get install -y --no-install-recommends \
    build-essential cmake pkg-config git wget ca-certificates \
    xz-utils file zlib1g-dev libzstd-dev libxml2-dev libpng-dev
```

## devkitPro

The installer adds the key and the apt repository, then asks apt to confirm
installing `devkitpro-pacman`. Without a terminal it aborts at that prompt, so
finish that step explicitly:

```sh
wget -q -U dkp-apt -O /tmp/install-devkitpro-pacman https://apt.devkitpro.org/install-devkitpro-pacman
chmod +x /tmp/install-devkitpro-pacman
/tmp/install-devkitpro-pacman || dpkg --configure -a || true
apt-get install -y devkitpro-pacman
```

Cloudflare on `pkg.devkitpro.org` rejects a generic User-Agent. The release
workflow's `XferCommand` is the mitigation (`.github/workflows/switch-release.yml`):

```sh
sed -i 's|^\[options\]|[options]\nXferCommand = /usr/bin/wget -U "dkp-pacman" --passive-ftp -c -O %o %u|' \
    /opt/devkitpro/pacman/etc/pacman.conf
/opt/devkitpro/pacman/bin/pacman -Sy --noconfirm
/opt/devkitpro/pacman/bin/pacman -S --noconfirm --needed \
    switch-dev switch-sdl2 switch-mesa switch-freetype \
    switch-libpng switch-zlib switch-harfbuzz
```

`switch-dev` is a package group, not a package: verify it with `pacman -Qg
switch-dev`. `DEVKITPRO` defaults to `/opt/devkitpro` in
`tools/switch/switch_deps.py`, so no environment variable is required for the
build. Adding `/opt/devkitpro/tools/bin` to `PATH` only helps `nxlink` in an
interactive shell.

## Checkout

Build from the Linux filesystem, not from `/mnt/c`. The 9p mount is slow and
any output under OneDrive starts a sync. Clone from the Windows checkout once,
then point `origin` at GitHub:

```sh
mkdir -p ~/src && cd ~/src
git clone file:///mnt/c/Users/<name>/OneDrive/Dokumente/YuGiOh YuGiOh
cd YuGiOh
git remote set-url origin https://github.com/Hellsing/Forbidden-Memories-Recompiled-Switch-Enhanced.git
```

After that, the Windows checkout stays the editing surface: commit and push
there, then `git pull --ff-only` in WSL.

## Build and verify

```sh
git pull --ff-only
python3 tools/switch/dist.py --jobs 8
cd dist && sha256sum -c *.sha256 && cd ..
```

`dist.py` sets `MEMORIES_VERSION`, builds into `tmp/switch`, packages into
`dist/`, runs the package smoke test and writes a `.build-info.json`. A local
build uses the stable label `dev-local`; the previous build's files are
removed first, so repeated runs overwrite instead of accumulating labels. Add
`--debug` to copy the ELF, the provenance and the logs to
`dist/debug/dev-local/` (also replaced on each run). The first build fetches
the pinned LLVM 21.1.8 archive into `tmp/switch` and checks its SHA-256; no
system LLVM is used. `DEVKITPRO` defaults to `/opt/devkitpro`, including from a
shell that never sourced the profile.

`build_switch.py` exits with code 2 in a checkout under `/mnt/` and names this
flow: a full build through 9p takes about an hour instead of ten minutes.
`MEMORIES_ALLOW_9P_BUILD=1` overrides it deliberately and prints a warning.

The host tests are separate:

```sh
cmake -S . -B tmp/switch/cmake-test -DBUILD_TESTING=ON
cmake --build tmp/switch/cmake-test -j 8
ctest --test-dir tmp/switch/cmake-test --output-on-failure
```

## Collect the artifacts on Windows

Build on ext4 and copy only `dist/`. `tmp/switch/` holds about 5 GB of
intermediates and OneDrive would sync all of it.

```sh
DEST=/mnt/c/Users/laris/OneDrive/Dokumente/YuGiOh/dist
mkdir -p "$DEST"
# Replace the previous copy instead of merging into it.
find "$DEST" -maxdepth 1 -type f -name 'yfm-redecomp-*-switch.*' -delete
rm -rf "$DEST/debug"
cp -a "$HOME/src/YuGiOh/dist/." "$DEST/"
```

The same folder is visible in Explorer at
`\\wsl.localhost\Ubuntu-24.04\home\laris\src\YuGiOh\dist`.

Verify the copy on Windows before using it:

```powershell
Get-ChildItem dist\*.sha256 | ForEach-Object {
  $expected = (Get-Content $_ -TotalCount 1).Split()[0]
  $file = Join-Path $_.DirectoryName ($_.Name -replace '\.sha256$','')
  $actual = (Get-FileHash $file -Algorithm SHA256).Hash.ToLower()
  if ($actual -ne $expected) { throw "hash mismatch: $file" }
}
"all sidecars match"
```

`dist/` is gitignored. OneDrive uploads each build; pause it or copy to a
local folder if that matters. Unzip the ZIP on the SD card's root, or copy the
`.nro` to `sdmc:/switch/`.

## Verified on this Windows host (2026-12-04)

| Item | Value |
| --- | --- |
| Provenance | `dist/*.build-info.json` (commit, sizes, hashes) |
| Distro | Ubuntu 24.04.5 LTS, WSL2 |
| LLVM | 21.1.8 (pinned archive) |
| devkitA64 GCC | 16.1.0 |
| libnx | 4.12.0-1 |
| CMake / Python | 3.28.3 / 3.12.3 |
| Switch build | PASS, no disc |
| Package smoke test | PASS (14 checks) |
| Host tests | 9/9 passed |
| Artifact hashes | beside each file in `dist/*.sha256` |
| Console run | NOT PERFORMED |

The WSL2 build is a local Linux build with the same pinned toolchain as CI. It
does not prove CI reproducibility and it does not prove console behavior.

## Deploy

`nxlink -s tmp/switch/memories.nro` needs the console's IP under WSL2's NAT;
broadcast discovery usually fails. Pass it explicitly:

```sh
nxlink -a <console-ip> -s tmp/switch/memories.nro
```

Copying the `.nro` to the SD card avoids the network entirely.

## Rollback

```powershell
wsl --unregister Ubuntu-24.04
```

That removes the distro, devkitPro and the WSL checkout. Delete
`%UserProfile%\.wslconfig` to drop the resource cap. The Windows checkout,
tracked files, tags and releases are untouched.
