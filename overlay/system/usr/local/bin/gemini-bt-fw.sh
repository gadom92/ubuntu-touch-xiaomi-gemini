#!/bin/sh
# Qualcomm vendor.qti.bluetooth@1.0 looks for btfw32.tlv/btnv32.bin in
# /bt_firmware/image/ (absent in read-only android-rootfs.img) and falls back
# to /vendor/firmware/. Because /vendor/bt_firmware is VFAT (unsupported as an
# overlayfs lowerdir on Linux 4.4), copy the ~65 KB BT firmware into tmpfs
# inside Android and overlay-merge it under /vendor/firmware.
/usr/bin/lxc-attach -n android -- /system/bin/sh -c '
export PATH=/system/bin:/vendor/bin:/sbin:/bin
if [ ! -f /vendor/firmware/btfw32.tlv ] && [ -d /vendor/bt_firmware/image ]; then
    mkdir -p /mnt/bt_fw
    cp -f /vendor/bt_firmware/image/bt* /mnt/bt_fw/
    chmod 755 /mnt/bt_fw
    chmod 644 /mnt/bt_fw/*
    mount -t overlay overlay -o lowerdir=/vendor/firmware:/mnt/bt_fw /vendor/firmware
fi
'
