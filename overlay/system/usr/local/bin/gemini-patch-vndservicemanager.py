#!/usr/bin/env python3
"""
Runtime ARM64 patcher for LineageOS 22.2 (Android 15) /vendor/bin/vndservicemanager
on Xiaomi Mi 5 (gemini) when booted with SELinux disabled (AppArmor active).

Without this patch, LineageOS 22.2's vndservicemanager aborts on:
  Check failed: selinux_status_open(true) >= 0
causing Android init to restart class 'hal' every 5 seconds.

Every offset is verified against its exact original ARM64 instruction before
patching; the patched binary lives in /run (tmpfs) and is bind-mounted read-only
over /vendor/bin/vndservicemanager prior to Android LXC startup.
"""

import os
import subprocess
import sys

SRC = "/android/vendor/bin/vndservicemanager"
DST = "/run/gemini-vndservicemanager"
TARGETS = [
    "/android/vendor/bin/vndservicemanager",
    "/var/lib/lxc/android/rootfs/vendor/bin/vndservicemanager",
]

# Verified bit-for-bit against LineageOS 22.2 gemini /vendor/bin/vndservicemanager (70184 bytes)
PATCHES = [
    (0x6404, bytes.fromhex("131b0094"), bytes.fromhex("1f2003d5")),  # bl selinux_status_open -> nop
    (0x6408, bytes.fromhex("8001f837"), bytes.fromhex("1f2003d5")),  # tbnz abort -> nop
    (0x6410, bytes.fromhex("201b0094"), bytes.fromhex("1f2003d5")),  # bl getcon -> nop
    (0x6414, bytes.fromhex("c0030035"), bytes.fromhex("1f2003d5")),  # cbnz abort -> nop
    (0x685C, bytes.fromhex("ff8301d1"), bytes.fromhex("20008052")),  # actionAllowedFromLookup -> mov w0, #1
    (0x6860, bytes.fromhex("fd7b02a9"), bytes.fromhex("c0035fd6")),  # -> ret
    (0x6A54, bytes.fromhex("ff4301d1"), bytes.fromhex("20008052")),  # Access::canList -> mov w0, #1
    (0x6A58, bytes.fromhex("fd7b03a9"), bytes.fromhex("c0035fd6")),  # -> ret
    (0xC50C, bytes.fromhex("fd030094"), bytes.fromhex("1f2003d5")),  # bl BBinder::setRequestingSid -> nop
]


def is_mountpoint(path: str) -> bool:
    return subprocess.run(["mountpoint", "-q", path]).returncode == 0


def main() -> int:
    if not os.path.isfile(SRC):
        print(f"gemini-patch-vndservicemanager: {SRC} not found, skipping", file=sys.stderr)
        return 0

    with open(SRC, "rb") as f:
        data = bytearray(f.read())

    already_patched = all(
        data[off:off + len(new)] == new for off, _, new in PATCHES if off + len(new) <= len(data)
    )
    if already_patched:
        return 0

    for off, orig, new in PATCHES:
        if off + len(orig) > len(data) or data[off:off + len(orig)] != orig:
            print(
                f"gemini-patch-vndservicemanager: mismatch at 0x{off:x}, refusing to patch",
                file=sys.stderr,
            )
            return 0
        data[off:off + len(new)] = new

    with open(DST, "wb") as f:
        f.write(data)
    os.chmod(DST, 0o755)

    for target in TARGETS:
        if os.path.isfile(target) and not is_mountpoint(target):
            subprocess.run(["mount", "--bind", DST, target], check=False)
            subprocess.run(["mount", "-o", "remount,ro,bind", target], check=False)

    return 0


if __name__ == "__main__":
    sys.exit(main())
