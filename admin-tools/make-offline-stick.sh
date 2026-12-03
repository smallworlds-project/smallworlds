#!/usr/bin/env bash
# Fill a USB stick with everything a Linux machine needs to install SmallWorlds
# without internet, by one command on that machine (docs/adr/0069).
#
#   ./admin-tools/make-offline-stick.sh <stick mount point> [--bundle <dir> | --ref <commit|tag>]
#                                       [--domain <domain> --apps <apps>]
#
# Run it on a machine with internet. Without --bundle it makes (or completes)
# the Offline Bundle for --ref (default HEAD) in $SW_BUNDLE_DIR (default
# ~/smallworlds-offline) first, then copies it. On the stick:
#
#   smallworlds-offline/        the Offline Bundle (about 11 GB)
#   install-smallworlds         sudo bash <stick>/install-smallworlds   (the one command)
#   restore-smallworlds         for when the data export is on this stick too
#   smallworlds-settings.env    --domain and --apps, so the command needs no options
#   README.txt
#
# The stick needs a filesystem for files over 2 GB: exFAT (any machine reads it),
# ext4, btrfs or xfs. FAT32 works while every file stays under 4 GiB (checked).
# Running it again updates the stick: only changed files are copied.
# Tests: admin-tools/test-offline-stick.sh.
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
say() { printf '>>> %s\n' "$*"; }
die() { printf '!!! %s\n' "$*" >&2; exit 1; }

stick="" bundle="" ref="HEAD" domain="" apps=""
while [ $# -gt 0 ]; do
    case "$1" in
        --bundle) bundle="$2"; shift 2 ;;
        --ref) ref="$2"; shift 2 ;;
        --domain) domain="$2"; shift 2 ;;
        --apps) apps="$2"; shift 2 ;;
        -h|--help) sed -n '2,22p' "$0"; exit 0 ;;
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
    bundle="${SW_BUNDLE_DIR:-$HOME/smallworlds-offline}"
    say "making the Offline Bundle for $ref in $bundle (only what is missing is fetched)"
    "$here/make-offline-bundle.py" --out "$bundle" --ref "$ref"
fi
bundle="$(cd "$bundle" && pwd)"
[ -f "$bundle/SHA256SUMS" ] || die "$bundle is not a finished Offline Bundle (no SHA256SUMS)"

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
say "the stick is ready. On the Linux machine: sudo bash <stick>/install-smallworlds"
say "(the installer checks every file against SHA256SUMS before it uses one)"
