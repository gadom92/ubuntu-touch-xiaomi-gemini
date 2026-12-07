#!/usr/bin/env python3
"""
Read-only rootfs-safe runtime overlays for Xiaomi Mi 5 (gemini):
1. Wire Mi 5 physical bottom keys (Home / Menu / Back) in Lomiri Shell &
   Lomiri.Components (AdaptivePageLayout & PageStack).
2. Add HALIUM_13 OTA fallback in Waydroid initializer.py until upstream
   publishes HALIUM_15.json.

Patched copies are written into /run/gemini-tweaks/ (tmpfs) and bind-mounted
read-only over the target files, keeping the rootfs untouched and OTA-safe.
"""

import os
import subprocess
import sys

RUN_DIR = "/run/gemini-tweaks"


def is_mountpoint(path: str) -> bool:
    return subprocess.run(["mountpoint", "-q", path]).returncode == 0


def bind_patch(target: str, tag: str, replacements: list) -> None:
    if not os.path.isfile(target) or is_mountpoint(target):
        return
    try:
        with open(target, "r", encoding="utf-8") as f:
            text = f.read()
    except Exception as exc:
        print(f"gemini-ui-tweaks: cannot read {target}: {exc}", file=sys.stderr)
        return

    updated = text
    for old, new in replacements:
        if new in updated:
            continue
        if old not in updated:
            print(f"gemini-ui-tweaks: pattern not found in {target}, skipping", file=sys.stderr)
            return
        updated = updated.replace(old, new, 1)

    if updated == text:
        return

    os.makedirs(RUN_DIR, exist_ok=True)
    dst = os.path.join(RUN_DIR, tag)
    with open(dst, "w", encoding="utf-8") as f:
        f.write(updated)
    os.chmod(dst, 0o644)
    subprocess.run(["mount", "--bind", dst, target], check=False)
    subprocess.run(["mount", "-o", "remount,ro,bind", target], check=False)


def main() -> int:
    bind_patch("/usr/share/lomiri/Stage/Stage.qml", "Stage.qml", [(
"""    function closeSpread() {
        spreadItem.highlightedIndex = -1;
        priv.goneToSpread = false;
    }""",
"""    function closeSpread() {
        spreadItem.highlightedIndex = -1;
        priv.goneToSpread = false;
    }

    function toggleSpread() {
        if (spreadShown) {
            closeSpread();
        } else if (spreadEnabled) {
            priv.goneToSpread = true;
        }
    }"""
    )])

    bind_patch("/usr/share/lomiri/Components/PhysicalKeysMapper.qml", "PhysicalKeysMapper.qml", [
        (
"""    signal powerKeyLongPressed;
    signal volumeDownTriggered;
    signal volumeUpTriggered;
    signal screenshotTriggered;""",
"""    signal powerKeyLongPressed;
    signal volumeDownTriggered;
    signal volumeUpTriggered;
    signal screenshotTriggered;
    signal homeKeyTriggered;
    signal menuKeyTriggered;
    signal backKeyTriggered;

    property bool shellOverlayOpen: false

    function isHomeKey(e) { return e.key == Qt.Key_Home || e.nativeScanCode == 102 || e.nativeScanCode == 110; }
    function isMenuKey(e) { return e.key == Qt.Key_Menu || e.key == Qt.Key_MenuKB || e.nativeScanCode == 139 || e.nativeScanCode == 147; }
    function isBackKey(e) { return e.key == Qt.Key_Back || e.nativeScanCode == 158 || e.nativeScanCode == 166; }"""
        ),
        (
"""        } else if (event.key == Qt.Key_Alt || (root.controlInsteadOfAlt && event.key == Qt.Key_Control)) {
            d.altPressed = true;""",
"""        } else if (isHomeKey(event) || isMenuKey(event) || (isBackKey(event) && root.shellOverlayOpen)) {
            event.accepted = true;
        } else if (event.key == Qt.Key_Alt || (root.controlInsteadOfAlt && event.key == Qt.Key_Control)) {
            d.altPressed = true;"""
        ),
        (
"""        } else if (event.key == Qt.Key_Alt || (root.controlInsteadOfAlt && event.key == Qt.Key_Control)) {
            if (d.altTabPressed) {""",
"""        } else if (isHomeKey(event)) {
            if (!event.isAutoRepeat) root.homeKeyTriggered();
            event.accepted = true;
        } else if (isMenuKey(event)) {
            if (!event.isAutoRepeat) root.menuKeyTriggered();
            event.accepted = true;
        } else if (isBackKey(event) && root.shellOverlayOpen) {
            if (!event.isAutoRepeat) root.backKeyTriggered();
            event.accepted = true;
        } else if (event.key == Qt.Key_Alt || (root.controlInsteadOfAlt && event.key == Qt.Key_Control)) {
            if (d.altTabPressed) {"""
        ),
    ])

    bind_patch("/usr/share/lomiri/Shell.qml", "Shell.qml", [(
"""        onPowerKeyLongPressed: dialogs.showPowerDialog();
        onVolumeDownTriggered: volumeControl.volumeDown();
        onVolumeUpTriggered: volumeControl.volumeUp();
        onScreenshotTriggered: itemGrabber.capture(shell);""",
"""        onPowerKeyLongPressed: dialogs.showPowerDialog();
        onVolumeDownTriggered: volumeControl.volumeDown();
        onVolumeUpTriggered: volumeControl.volumeUp();
        onScreenshotTriggered: itemGrabber.capture(shell);
        shellOverlayOpen: stage.spreadShown || launcher.progress > 0 || inputMethod.visible
        onHomeKeyTriggered: {
            if (!greeter.active) {
                if (stage.spreadShown) stage.closeSpread();
                launcher.toggleDrawer(false, false, true);
            }
        }
        onMenuKeyTriggered: {
            if (!greeter.active) {
                stage.toggleSpread();
            }
        }
        onBackKeyTriggered: {
            if (!greeter.active) {
                if (stage.spreadShown) {
                    stage.closeSpread();
                } else if (launcher.progress > 0) {
                    launcher.toggleDrawer(false, false, true);
                } else if (inputMethod.visible) {
                    Qt.inputMethod.hide();
                }
            }
        }"""
    )])

    bind_patch(
        "/usr/lib/aarch64-linux-gnu/qt5/qml/Lomiri/Components/1.3/AdaptivePageLayout.qml",
        "AdaptivePageLayout.qml",
        [
            ("import QtQuick 2.4", "import QtQuick 2.9"),
            (
"""    Component {
        id: backActionComponent

        Action {
            // used when the Page has a Page.header property set.
            id: backAction
            objectName: "apl_back_action"
            iconName: "back"
            text: "Back\"""",
"""    property var _backActions: []
    Shortcut {
        sequences: ["Back", StandardKey.Back]
        onActivated: {
            for (var i = layout._backActions.length - 1; i >= 0; i--) {
                if (layout._backActions[i] && layout._backActions[i].visible) {
                    layout._backActions[i].trigger();
                    break;
                }
            }
        }
    }

    Component {
        id: backActionComponent

        Action {
            // used when the Page has a Page.header property set.
            id: backAction
            objectName: "apl_back_action"
            iconName: "back"
            text: "Back"
            Component.onCompleted: layout._backActions.push(backAction)
            Component.onDestruction: {
                var idx = layout._backActions.indexOf(backAction);
                if (idx >= 0) layout._backActions.splice(idx, 1);
            }"""
            ),
        ],
    )

    bind_patch(
        "/usr/lib/aarch64-linux-gnu/qt5/qml/Lomiri/Components/1.3/PageStack.qml",
        "PageStack.qml",
        [
            ("import QtQuick 2.4", "import QtQuick 2.9"),
            (
"""    Action {
        // used when the Page has a Page.header property set.
        id: backAction""",
"""    Shortcut {
        sequences: ["Back", StandardKey.Back]
        enabled: pageStack.depth > 1
        onActivated: pageStack.pop()
    }

    Action {
        // used when the Page has a Page.header property set.
        id: backAction"""
            ),
        ],
    )

    bind_patch(
        "/usr/lib/waydroid/tools/actions/initializer.py",
        "waydroid-initializer.py",
        [(
            "for vendor in [device_codename, get_vendor_type(args)]:",
            'for vendor in [device_codename, get_vendor_type(args), "MAINLINE"]:',
        )],
    )

    bind_patch(
        "/usr/lib/waydroid/tools/helpers/drivers.py",
        "waydroid-drivers.py",
        [
            ("                args.BINDER_DRIVER = node\n", "                args.BINDER_DRIVER = node\n                break\n"),
            ("                args.VNDBINDER_DRIVER = node\n", "                args.VNDBINDER_DRIVER = node\n                break\n"),
            ("                args.HWBINDER_DRIVER = node\n", "                args.HWBINDER_DRIVER = node\n                break\n"),
        ],
    )

    bind_patch(
        "/usr/lib/waydroid/tools/helpers/images.py",
        "waydroid-images.py",
        [(
            "        if os.path.isdir(egl_path):",
            '        if tools.config.load(args)["waydroid"].get("vendor_type") != "MAINLINE" and os.path.isdir(egl_path):',
        )],
    )

    bind_patch(
        "/usr/lib/waydroid/tools/helpers/lxc.py",
        "waydroid-lxc.py",
        [
            (
                '    # Mount host permissions\n    make_entry(tools.config.defaults["host_perms"],\n               "vendor/etc/host-permissions", options="bind,optional 0 0")',
                '    # Mount host permissions\n    if args.vendor_type != "MAINLINE":\n        make_entry(tools.config.defaults["host_perms"],\n                   "vendor/etc/host-permissions", options="bind,optional 0 0")',
            ),
            (
                '    gralloc = find_hal("gralloc")',
                '    gralloc = None if args.vendor_type == "MAINLINE" else find_hal("gralloc")',
            ),
            (
                '    vulkan = find_hal("vulkan")',
                '    vulkan = None if args.vendor_type == "MAINLINE" else find_hal("vulkan")',
            ),
            (
                '            gralloc = "default"\n            egl = "swiftshader"',
                '            gralloc = "default"\n            egl = "swiftshader"\n            props.append("debug.sf.nobootanimation=1")',
            ),
        ],
    )

    return 0


if __name__ == "__main__":
    sys.exit(main())
