#!/usr/bin/env bash
# Fill a USB stick with a community's data, for restoring it into an offline
# install (docs/adr/0069): the export of export-community-data.py plus the one
# command that restores it.
#
#   ./admin-tools/make-data-stick.sh <stick mount point> --kubeconfig <file>
#                                    [--age-recipient <recipient>]... [--no-quiesce] [--allow-unencrypted]
#
# Run it on a machine that reaches the running community (kubectl, rclone and
# age installed). It measures first (--plan) and stops if the stick is too
# small, then exports into <stick>/smallworlds-export: buckets while members
# keep working, then a quiet period of a few minutes for the databases and
# volumes. The secrets are encrypted with age: to a passphrase it asks for
# (default), or to --age-recipient. On the stick:
#
#   smallworlds-export/      the export (manifest.json, databases/, buckets/, volumes/, secrets.json.age)
#   restore-smallworlds      sudo bash <stick>/restore-smallworlds   (on the installed machine)
#   README.txt
#
# The stick may be the software stick (make-offline-stick.sh) if it has room.
# It must have a Linux filesystem (ext4, btrfs, xfs): object names hold ':'
# and FAT/exFAT refuse them. The export is everybody's files and photos in
# the clear, so the stick should be LUKS-encrypted; an unencrypted one is
# refused unless --allow-unencrypted says so.
# Running it again updates the export: only changed objects are copied.
# Tests: admin-tools/test-offline-stick.sh.
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
say() { printf '>>> %s\n' "$*"; }
die() { printf '!!! %s\n' "$*" >&2; exit 1; }

stick="" kubeconfig="" allow_unencrypted="" export_args=()
while [ $# -gt 0 ]; do
    case "$1" in
        --kubeconfig) kubeconfig="$2"; shift 2 ;;
        --age-recipient) export_args+=(--age-recipient "$2"); shift 2 ;;
        --no-quiesce) export_args+=(--no-quiesce); shift ;;
        --allow-unencrypted) allow_unencrypted=1; shift ;;
        -h|--help) sed -n '2,27p' "$0"; exit 0 ;;
        -*) die "unknown option $1" ;;
        *) [ -z "$stick" ] || die "one stick at a time"; stick="$1"; shift ;;
    esac
done
[ -n "$stick" ] && [ -n "$kubeconfig" ] \
    || die "usage: make-data-stick.sh <stick mount point> --kubeconfig <file> [--age-recipient R]"
[ -d "$stick" ] || die "$stick is not a directory"
[ -f "$kubeconfig" ] || die "no kubeconfig at $kubeconfig"
stick="$(cd "$stick" && pwd)"

target="$(findmnt -no TARGET -T "$stick")"
fstype="$(findmnt -no FSTYPE -T "$stick")"
source="$(findmnt -no SOURCE -T "$stick")"
if [ "${SW_STICK_ANY_DIR:-}" != 1 ] && [ "$target" = / ]; then
    die "$stick is on this machine's root filesystem, not a stick (mount the stick and name its mount point)"
fi
case "$fstype" in
    ext4|ext3|btrfs|xfs|f2fs|tmpfs) ;;
    *) die "$stick is $fstype, which refuses names with ':' (Nextcloud's objects have them): format it ext4" ;;
esac
# dm-crypt below the mount means LUKS; anything else is personal data in the clear.
if ! lsblk -sno TYPE "$source" 2>/dev/null | grep -qx crypt; then
    if [ -z "$allow_unencrypted" ]; then
        die "$stick is not encrypted, and the export is everybody's files and photos in the clear.
    Encrypt the stick (GNOME Disks: Format Partition → ext4, \"Password protect volume (LUKS)\";
    or cryptsetup luksFormat), or pass --allow-unencrypted to accept it"
    fi
    say "the stick is not encrypted (--allow-unencrypted): keep it like the data it carries"
fi

out="$stick/smallworlds-export"
say "measuring the community's data"
"$here/export-community-data.py" --kubeconfig "$kubeconfig" --out "$out" --plan \
    || die "the stick is too small for the export (above: how much it needs)"

say "exporting into $out"
"$here/export-community-data.py" --kubeconfig "$kubeconfig" --out "$out" "${export_args[@]}"

for file in restore-smallworlds README.txt; do
    cp "$here/offline-stick/$file" "$stick/$file"
done
say "writing everything out to the stick (sync)"
sync -f "$out/manifest.json"
say "the stick is ready. On the installed machine: sudo bash <stick>/restore-smallworlds"
