#!/bin/sh
# Mi 5 kernel 4.4 runs with CONFIG_VT disabled (ttynull console), so
# lomiri-system-compositor must use --console-provider=none instead of vt.
set -eu

SRC="/usr/share/ubuntu-touch-session/lsc-wrapper"
DST="/run/gemini-lsc-wrapper"

if [ -f "$SRC" ] && ! mountpoint -q "$SRC"; then
    sed 's/--console-provider=vt/--console-provider=none/g' "$SRC" > "$DST"
    chmod 755 "$DST"
    mount --bind "$DST" "$SRC"
    mount -o remount,ro,bind "$SRC" 2>/dev/null || true
fi
