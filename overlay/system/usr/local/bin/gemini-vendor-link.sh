#!/bin/sh
# Ensure /dev/disk/by-partlabel/vendor points to Mi 5's physical 'cust'
# partition before mount-android-partitions runs (LineageOS 22.2 stores /vendor on cust).
set -u

if [ -e /dev/disk/by-partlabel/vendor ]; then
    exit 0
fi

mkdir -p /dev/disk/by-partlabel

i=0
while [ ! -e /dev/disk/by-partlabel/cust ] && [ "$i" -lt 30 ]; do
    sleep 0.1
    i=$((i + 1))
done

if [ -e /dev/disk/by-partlabel/cust ]; then
    ln -sf cust /dev/disk/by-partlabel/vendor
    exit 0
fi

# Fallback: locate block device with PARTNAME=cust directly from sysfs
for uevent in /sys/class/block/*/uevent; do
    if grep -q '^PARTNAME=cust$' "$uevent" 2>/dev/null; then
        dev=$(sed -n 's/^DEVNAME=//p' "$uevent")
        if [ -n "$dev" ] && [ -e "/dev/$dev" ]; then
            ln -sf "../../$dev" /dev/disk/by-partlabel/vendor
            exit 0
        fi
    fi
done

exit 0
