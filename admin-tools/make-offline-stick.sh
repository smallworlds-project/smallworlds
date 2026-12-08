#!/usr/bin/env bash
# Fill a USB stick with everything a Linux machine needs to install SmallWorlds
# without internet, by one command on that machine (docs/adr/0069).
#
#   ./admin-tools/make-offline-stick.sh <stick mount point> [--bundle <dir> | --ref <commit|tag>]
#                                       [--arch amd64|arm64] [--domain <domain> --apps <apps>]
#
# Run it on a machine with internet. Without --bundle it makes (or completes)
# the Offline Bundle for --ref (default HEAD) in $SW_BUNDLE_DIR (default
# ~/smallworlds-offline, ~/smallworlds-offline-arm64 for arm64) first, then
# copies it. --arch is the architecture of the machine the stick installs on:
# amd64 (default; most PCs and laptops, an Intel Mac's VM) or arm64 (an Apple
# Silicon Mac's VM, a Raspberry Pi 5). With --bundle it must match the bundle.
# On the stick:
#
#   smallworlds-offline/        the Offline Bundle (about 11 GB)
#   install-smallworlds         sudo bash <stick>/install-smallworlds   (the one command)
#   restore-smallworlds         for when the data export is on this stick too
#   smallworlds-settings.env    --domain and --apps, so the command needs no options
#   README.txt
#
# The stick needs a filesystem for files over 2 GB: exFAT (any machine reads it),
# ext4, btrfs or xfs. FAT32 works while every file stays under 4 GiB (checked).
# Before it says "ready" it reads every file back from the stick, past the
# page cache, and rewrites once what comes back different: cheap sticks and
# card readers have returned a wrong byte that the write never noticed.
# --no-verify skips that (it reads the whole stick again, slow on USB 2).
# Running it again updates the stick: only changed files are copied.
# Tests: admin-tools/test-offline-stick.sh.
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
say() { printf '>>> %s\n' "$*"; }
die() { printf '!!! %s\n' "$*" >&2; exit 1; }

stick="" bundle="" ref="HEAD" domain="" apps="" verify=1 arch=""
while [ $# -gt 0 ]; do
    case "$1" in
        --bundle) bundle="$2"; shift 2 ;;
        --ref) ref="$2"; shift 2 ;;
        --domain) domain="$2"; shift 2 ;;
        --apps) apps="$2"; shift 2 ;;
        --arch) arch="$2"; shift 2 ;;
        --no-verify) verify=""; shift ;;
        -h|--help) sed -n '2,31p' "$0"; exit 0 ;;
        -*) die "unknown option $1" ;;
        *) [ -z "$stick" ] || die "one stick at a time"; stick="$1"; shift ;;
    esac
done
[ -n "$stick" ] || die "usage: make-offline-stick.sh <stick mount point> [--bundle <dir> | --ref <commit>] [--domain D --apps A]"
[ -d "$stick" ] || die "$stick is not a directory"
stick="$(cd "$stick" && pwd)"
if { [ -n "$domain" ] && [ -z "$apps" ]; } || { [ -z "$domain" ] && [ -n "$apps" ]; }; then
    die "--domain and --apps go together"
fi
case "$arch" in
    ""|amd64|arm64) ;;
    *) die "--arch is amd64 or arm64" ;;
esac

# A directory on the machine's own disk is almost certainly a typo for the
# stick; SW_STICK_ANY_DIR=1 is for tests and for preparing a stick image.
target="$(findmnt -no TARGET -T "$stick")"
fstype="$(findmnt -no FSTYPE -T "$stick")"
if [ "${SW_STICK_ANY_DIR:-}" != 1 ] && [ "$target" = / ]; then
    die "$stick is on this machine's root filesystem, not a stick (mount the stick and name its mount point)"
fi
case "$fstype" in
    exfat|ext4|ext3|btrfs|xfs|f2fs|ntfs3|fuseblk|tmpfs) ;;
    vfat) ;;  # checked below
    *) die "$stick is $fstype; use exFAT, ext4, btrfs or xfs" ;;
esac

if [ -z "$bundle" ]; then
    arch="${arch:-amd64}"
    # One bundle directory holds one architecture (make-offline-bundle.py refuses another).
    default="$HOME/smallworlds-offline"
    [ "$arch" = amd64 ] || default="$HOME/smallworlds-offline-$arch"
    bundle="${SW_BUNDLE_DIR:-$default}"
    say "making the linux/$arch Offline Bundle for $ref in $bundle (only what is missing is fetched)"
    "$here/make-offline-bundle.py" --out "$bundle" --ref "$ref" --arch "$arch"
fi
bundle="$(cd "$bundle" && pwd)"
[ -f "$bundle/SHA256SUMS" ] || die "$bundle is not a finished Offline Bundle (no SHA256SUMS)"
made_for=amd64  # bundles made before the architecture was written down
if [ -f "$bundle/architecture" ]; then made_for="$(tr -d '[:space:]' < "$bundle/architecture")"; fi
if [ -n "$arch" ] && [ "$arch" != "$made_for" ]; then
    die "$bundle is a linux/$made_for bundle, not linux/$arch"
fi

if [ "$fstype" = vfat ]; then
    big="$(find "$bundle" -type f -size +4194303k | head -1)"
    [ -z "$big" ] || die "$stick is FAT32, which cannot hold $big (over 4 GiB): format it exFAT"
fi

# Room for what is not on the stick yet, plus a little for the launchers.
need=$(du -sb "$bundle" | cut -f1)
have=0
[ -d "$stick/smallworlds-offline" ] && have=$(du -sb "$stick/smallworlds-offline" | cut -f1)
free=$(df --output=avail -B1 "$stick" | tail -1 | tr -d ' ')
if [ $((need - have + 16 * 1024 * 1024)) -gt "$free" ]; then
    die "the bundle needs $((need / 1024 / 1024 / 1024 + 1)) GB on the stick, $((free / 1024 / 1024 / 1024)) GB are free (16 GB stick at least, 32 GB leaves room for an update)"
fi

say "copying the bundle ($((need / 1024 / 1024)) MB) to $stick/smallworlds-offline"
if command -v rsync >/dev/null 2>&1; then
    # Times and content, no owners or modes (exFAT keeps neither); a FAT
    # filesystem stores times to two seconds.
    rsync -rt --delete --modify-window=2 --info=progress2 "$bundle/" "$stick/smallworlds-offline/"
else
    rm -rf "$stick/smallworlds-offline"
    cp -r "$bundle" "$stick/smallworlds-offline"
fi

for file in install-smallworlds restore-smallworlds README.txt; do
    cp "$here/offline-stick/$file" "$stick/$file"
done
if [ -n "$domain" ]; then
    printf 'DOMAIN=%s\nAPPS=%s\n' "$domain" "$apps" > "$stick/smallworlds-settings.env"
    say "settings on the stick: $domain with $apps"
fi

say "writing everything out to the stick (sync)"
sync -f "$stick/smallworlds-offline/SHA256SUMS"

# What the stick gives back, not what the page cache remembers: O_DIRECT where
# the filesystem has it (vfat, exFAT, ext4 do; tmpfs in the tests does not).
readback() {
    if [ -n "$direct" ]; then dd if="$1" iflag=direct bs=4M status=none; else cat "$1"; fi
}
mismatches() {  # files on the stick whose content differs from SHA256SUMS
    while read -r sum file; do
        [ "$(readback "$stick/smallworlds-offline/$file" | sha256sum | cut -d' ' -f1)" = "$sum" ] || echo "$file"
    done < "$bundle/SHA256SUMS"
}
if [ -n "$verify" ]; then
    direct=""
    dd if="$stick/smallworlds-offline/SHA256SUMS" iflag=direct bs=4M status=none >/dev/null 2>&1 && direct=1
    say "reading every file back from the stick (--no-verify skips this)"
    bad="$(mismatches)"
    if [ -n "$bad" ]; then
        printf '%s\n' "$bad" | while read -r file; do
            say "came back different, writing it again: $file"
            cp "$bundle/$file" "$stick/smallworlds-offline/$file"
        done
        sync -f "$stick/smallworlds-offline/SHA256SUMS"
        bad="$(mismatches)"
        [ -z "$bad" ] || die "the stick still gives back different content for:
$bad
    It does not keep what is written to it, or its reader garbles reads: use another stick"
    fi
    say "every file reads back as written"
fi
say "the stick is ready, for linux/$made_for machines. On the Linux machine: sudo bash <stick>/install-smallworlds"
say "(the installer checks every file against SHA256SUMS before it uses one)"
