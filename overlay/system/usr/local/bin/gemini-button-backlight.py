#!/usr/bin/env python3
"""
Xiaomi Mi 5 (gemini) capacitive button backlight controller and Back-key helper.

- Illuminates button-backlight & button-backlight1 on touchscreen or button
  activity while LCD backlight is on, and dims them after 4 seconds of idle
  (or immediately when LCD turns off).
- Emits real hardware Alt+Left (StandardKey.Back) via /dev/uinput on KEY_BACK
  release so the physical Back button navigates back inside Lomiri apps and
  Morph Browser.
"""

import fcntl
import glob
import os
import select
import struct
import time

LEDS = [
    "/sys/class/leds/button-backlight/brightness",
    "/sys/class/leds/button-backlight1/brightness",
]
LCD = "/sys/class/leds/lcd-backlight/brightness"
TIMEOUT = 4.0

UI_SET_EVBIT = 0x40045564
UI_SET_KEYBIT = 0x40045565
UI_DEV_CREATE = 0x5501
EV_SYN, EV_KEY = 0, 1
KEY_LEFTALT, KEY_LEFT, KEY_BACK = 56, 105, 158


def create_uinput():
    try:
        fd = os.open("/dev/uinput", os.O_WRONLY | os.O_NONBLOCK)
        fcntl.ioctl(fd, UI_SET_EVBIT, EV_KEY)
        for k in list(range(1, 59)) + [KEY_LEFT]:
            fcntl.ioctl(fd, UI_SET_KEYBIT, k)
        dev = struct.pack("80s4HI256i", b"gemini-nav-kbd", 0x03, 0x1234, 0x5678, 1, 0, *([0] * 256))
        os.write(fd, dev)
        fcntl.ioctl(fd, UI_DEV_CREATE)
        return fd
    except Exception:
        return None


def emit(ufd, ev_type, code, value):
    if ufd is not None:
        os.write(ufd, struct.pack("qqHHi", 0, 0, ev_type, code, value))


def send_alt_left(ufd):
    if ufd is None:
        return
    time.sleep(0.02)
    emit(ufd, EV_KEY, KEY_LEFTALT, 1)
    emit(ufd, EV_SYN, 0, 0)
    emit(ufd, EV_KEY, KEY_LEFT, 1)
    emit(ufd, EV_SYN, 0, 0)
    time.sleep(0.01)
    emit(ufd, EV_KEY, KEY_LEFT, 0)
    emit(ufd, EV_SYN, 0, 0)
    emit(ufd, EV_KEY, KEY_LEFTALT, 0)
    emit(ufd, EV_SYN, 0, 0)


def lcd_on():
    try:
        with open(LCD) as f:
            return int(f.read().strip()) > 0
    except Exception:
        return True


def set_leds(val):
    s = str(val)
    for p in LEDS:
        try:
            with open(p, "w") as f:
                f.write(s)
        except Exception:
            pass


def open_inputs():
    fds = []
    for name_path in sorted(glob.glob("/sys/class/input/event*/device/name")):
        try:
            with open(name_path) as f:
                name = f.read().strip()
        except Exception:
            continue
        if name in ("synaptics_dsx", "gpio-keys"):
            ev = name_path.split("/")[4]
            try:
                fds.append(os.open("/dev/input/" + ev, os.O_RDONLY | os.O_NONBLOCK))
            except Exception:
                pass
    return fds


def main():
    ufd = create_uinput()
    fds = open_inputs()
    lit = False
    off_at = 0.0
    if lcd_on():
        set_leds(255)
        lit = True
        off_at = time.monotonic() + TIMEOUT
    while True:
        wait = max(0.2, off_at - time.monotonic()) if lit else 1.0
        r, _, _ = select.select(fds, [], [], wait)
        activity = False
        back_released = False
        for fd in r:
            try:
                while True:
                    chunk = os.read(fd, 240)
                    if not chunk:
                        break
                    activity = True
                    for i in range(0, len(chunk) - (len(chunk) % 24), 24):
                        _, _, t, c, v = struct.unpack_from("qqHHi", chunk, i)
                        if t == EV_KEY and c == KEY_BACK and v == 0:
                            back_released = True
            except BlockingIOError:
                pass
        now = time.monotonic()
        screen = lcd_on()
        if activity and screen:
            if not lit:
                set_leds(255)
                lit = True
            off_at = now + TIMEOUT
            if back_released:
                send_alt_left(ufd)
        elif lit and (not screen or now >= off_at):
            set_leds(0)
            lit = False


if __name__ == "__main__":
    main()
