#!/usr/bin/env bash
# Tests for make-offline-stick.sh and make-data-stick.sh (the USB sticks of the
# offline route, docs/adr/0069), with the bundle and export tools stubbed.
#
#   bash admin-tools/test-offline-stick.sh
#
# The launchers on the stick (offline-stick/install-smallworlds and
# restore-smallworlds) need root and a machine to install on; they are checked
# for syntax here and proven by the VM drill (design-offline-install.md §3.5).
set -uo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
work="$(mktemp -d /tmp/sw-stick-test.XXXXXX)"   # /tmp: tmpfs, never encrypted
trap 'rm -rf "$work"' EXIT
failures=0
pass() { printf 'ok    %s\n' "$1"; }
fail() { printf 'FAIL  %s\n' "$1"; failures=$((failures + 1)); }
check() { if eval "$2"; then pass "$1"; else fail "$1"; fi; }

for script in make-offline-stick.sh make-data-stick.sh offline-stick/install-smallworlds \
              offline-stick/restore-smallworlds; do
    check "$script parses" "bash -n '$here/$script'"
done

# A copy of admin-tools with the two Python tools stubbed.
tools="$work/admin-tools"
mkdir -p "$tools/offline-stick"
cp "$here/make-offline-stick.sh" "$here/make-data-stick.sh" "$tools/"
cp "$here/offline-stick/"* "$tools/offline-stick/"
cat > "$tools/make-offline-bundle.py" <<'EOF'
#!/bin/sh
# stub: --out DIR --ref REF --arch ARCH
mkdir -p "$2/images" && echo image > "$2/images/a.tar" && echo "$4" > "$2/ref" && echo sums > "$2/SHA256SUMS"
echo "$6" > "$2/architecture" && echo "$2" > "$2/out"
EOF
cat > "$tools/export-community-data.py" <<'EOF'
#!/bin/sh
echo "$@" >> "$SW_TEST_LOG"
case " $* " in *" --plan "*) exit "${SW_TEST_PLAN_STATUS:-0}" ;; esac
out=""; while [ $# -gt 0 ]; do [ "$1" = --out ] && out="$2"; shift; done
mkdir -p "$out" && echo '{}' > "$out/manifest.json"
EOF
chmod +x "$tools"/*.py "$tools"/*.sh
export SW_STICK_ANY_DIR=1 SW_TEST_LOG="$work/export.log"

# --- the software stick ---------------------------------------------------------------------
stick="$work/stick" && mkdir -p "$stick"
bundle="$work/bundle" && mkdir -p "$bundle/images"
echo image > "$bundle/images/a.tar"; echo sums > "$bundle/SHA256SUMS"

out="$("$tools/make-offline-stick.sh" "$stick" --bundle "$bundle" --domain familie.test --apps nextcloud,immich 2>&1)"
check "a bundle is copied to the stick" "[ -f '$stick/smallworlds-offline/images/a.tar' ]"
check "with both launchers and the README" \
    "[ -f '$stick/install-smallworlds' ] && [ -f '$stick/restore-smallworlds' ] && [ -f '$stick/README.txt' ]"
check "the settings make the one command need no options" \
    "grep -qx 'DOMAIN=familie.test' '$stick/smallworlds-settings.env' && grep -qx 'APPS=nextcloud,immich' '$stick/smallworlds-settings.env'"
check "it says what to run" "grep -q 'sudo bash <stick>/install-smallworlds' <<<\"\$out\""

rm "$bundle/images/a.tar"; echo other > "$bundle/images/b.tar"
"$tools/make-offline-stick.sh" "$stick" --bundle "$bundle" >/dev/null 2>&1
check "running it again brings the stick up to date" \
    "[ -f '$stick/smallworlds-offline/images/b.tar' ] && [ ! -e '$stick/smallworlds-offline/images/a.tar' ]"

rm "$bundle/SHA256SUMS"
check "an unfinished bundle is refused" "! '$tools/make-offline-stick.sh' '$stick' --bundle '$bundle' >/dev/null 2>&1"
echo sums > "$bundle/SHA256SUMS"
check "--domain without --apps is refused" \
    "! '$tools/make-offline-stick.sh' '$stick' --bundle '$bundle' --domain x.test >/dev/null 2>&1"
check "the root filesystem is not a stick" \
    "! SW_STICK_ANY_DIR= '$tools/make-offline-stick.sh' / --bundle '$bundle' >/dev/null 2>&1"

# A stick that gave back a wrong byte: same size and time, so rsync skips it;
# only reading it back finds it.
( cd "$bundle" && sha256sum images/b.tar > SHA256SUMS )
"$tools/make-offline-stick.sh" "$stick" --bundle "$bundle" >/dev/null 2>&1
printf 'otheR\n' > "$work/flipped" && touch -r "$stick/smallworlds-offline/images/b.tar" "$work/flipped"
cp -p "$work/flipped" "$stick/smallworlds-offline/images/b.tar"
out="$("$tools/make-offline-stick.sh" "$stick" --bundle "$bundle" 2>&1)"
check "a file that reads back different is written again" \
    "grep -q 'writing it again: images/b.tar' <<<\"\$out\" && cmp -s '$bundle/images/b.tar' '$stick/smallworlds-offline/images/b.tar'"
check "and then the stick passes" "grep -q 'every file reads back as written' <<<\"\$out\""
mkdir -p "$work/shim"
cat > "$work/shim/cat" <<'EOF2'
#!/bin/sh
case "$1" in *images/b.tar) printf garbled ;; *) exec /usr/bin/cat "$@" ;; esac
EOF2
cat > "$work/shim/dd" <<'EOF2'
#!/bin/sh
case "$*" in *images/b.tar*) printf garbled ;; *) exec /usr/bin/dd "$@" ;; esac
EOF2
chmod +x "$work/shim/cat" "$work/shim/dd"
check "a stick that keeps giving back different content is refused" \
    "! PATH='$work/shim':\$PATH '$tools/make-offline-stick.sh' '$stick' --bundle '$bundle' >/dev/null 2>&1"
check "--no-verify does not read it back" \
    "PATH='$work/shim':\$PATH '$tools/make-offline-stick.sh' '$stick' --bundle '$bundle' --no-verify >/dev/null 2>&1"
echo sums > "$bundle/SHA256SUMS"

fresh="$work/fresh" && mkdir -p "$fresh"
SW_BUNDLE_DIR="$work/made" "$tools/make-offline-stick.sh" "$fresh" --ref v9.9.9 >/dev/null 2>&1
check "without --bundle it makes one for --ref first" \
    "[ \"\$(cat '$fresh/smallworlds-offline/ref')\" = v9.9.9 ]"
check "for amd64 unless told otherwise" "grep -qx amd64 '$fresh/smallworlds-offline/architecture'"
arm="$work/arm" && mkdir -p "$arm"
HOME="$work/home" "$tools/make-offline-stick.sh" "$arm" --ref v9.9.9 --arch arm64 >/dev/null 2>&1
check "an arm64 bundle is made in its own directory" \
    "grep -qx arm64 '$arm/smallworlds-offline/architecture' && grep -qx '$work/home/smallworlds-offline-arm64' '$arm/smallworlds-offline/out'"
check "--arch must name amd64 or arm64" \
    "! '$tools/make-offline-stick.sh' '$fresh' --bundle '$bundle' --arch x86_64 >/dev/null 2>&1"
check "a bundle without the file is amd64, so --arch arm64 refuses it" \
    "! '$tools/make-offline-stick.sh' '$fresh' --bundle '$bundle' --arch arm64 >/dev/null 2>&1"
echo arm64 > "$bundle/architecture"
out="$("$tools/make-offline-stick.sh" "$fresh" --bundle "$bundle" --arch arm64 --no-verify 2>&1)"
check "and accepts one made for arm64, saying so" "grep -q 'for linux/arm64 machines' <<<\"\$out\""
rm "$bundle/architecture"

# --- the data stick -------------------------------------------------------------------------
data="$work/data" && mkdir -p "$data"
touch "$work/kubeconfig"
check "an unencrypted data stick is refused" \
    "! '$tools/make-data-stick.sh' '$data' --kubeconfig '$work/kubeconfig' >/dev/null 2>&1"
check "and nothing was exported" "[ ! -e '$data/smallworlds-export' ]"

: > "$SW_TEST_LOG"
out="$("$tools/make-data-stick.sh" "$data" --kubeconfig "$work/kubeconfig" --allow-unencrypted \
       --age-recipient age1example 2>&1)"
check "with --allow-unencrypted it exports to the stick" "[ -f '$data/smallworlds-export/manifest.json' ]"
check "measuring first" "head -1 '$SW_TEST_LOG' | grep -q -- '--plan'"
check "the recipient reaches the export" "sed -n 2p '$SW_TEST_LOG' | grep -q -- '--age-recipient age1example'"
check "the restore launcher is on the data stick" "[ -f '$data/restore-smallworlds' ] && [ ! -e '$data/install-smallworlds' ]"

: > "$SW_TEST_LOG"; rm -rf "$data/smallworlds-export"
check "a stick too small stops before the export" \
    "! SW_TEST_PLAN_STATUS=1 '$tools/make-data-stick.sh' '$data' --kubeconfig '$work/kubeconfig' --allow-unencrypted >/dev/null 2>&1"
check "and the export never ran" "[ \"\$(wc -l < '$SW_TEST_LOG')\" = 1 ] && [ ! -e '$data/smallworlds-export' ]"
check "a missing kubeconfig is refused" \
    "! '$tools/make-data-stick.sh' '$data' --kubeconfig '$work/none' --allow-unencrypted >/dev/null 2>&1"

if [ "$failures" -gt 0 ]; then
    printf '%d failed\n' "$failures"
    exit 1
fi
echo "all passed"
