#!/bin/bash
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$HERE"

BUILD_DIR="workdir"
OUT_DIR="out"
BUILD_FLASHABLE=false
ONLY_KERNEL=false
MENUCONFIG=false

usage() {
    cat <<EOF
Usage: $0 [options]

Options:
  -b DIR          Work directory (default: workdir)
  -o DIR          Output directory (default: out)
  -k              Build only kernel + boot.img
  -m              Run kernel menuconfig before compiling
  --flashable     Also fetch UBports 24.04 rootfs + Halium 15 GSI and build out/ubuntu.img + out/boot.img
  -h, --help      Show this help
EOF
}

while [ $# -gt 0 ]; do
    case "$1" in
        -b) BUILD_DIR="$2"; shift ;;
        -o) OUT_DIR="$2"; shift ;;
        -k) ONLY_KERNEL=true ;;
        -m) MENUCONFIG=true ;;
        --flashable) BUILD_FLASHABLE=true ;;
        -h|--help) usage; exit 0 ;;
        *) echo "Unknown option: $1" >&2; usage; exit 1 ;;
    esac
    shift
done

if [ ! -d "$HERE/build" ]; then
    echo ">>> Cloning UBports halium-generic-adaptation-build-tools..."
    git clone --depth 1 -b main \
        https://gitlab.com/ubports/porting/community-ports/halium-generic-adaptation-build-tools.git \
        "$HERE/build"
fi

source "$HERE/deviceinfo"
KERNEL_REPO_NAME="$(basename "${deviceinfo_kernel_source}" .git)"
KERNEL_DIR="$(realpath -m "$BUILD_DIR")/downloads/${KERNEL_REPO_NAME}"

echo ">>> Step 1/3: Fetching kernel and toolchains..."
./build/build.sh -b "$BUILD_DIR" -o "$OUT_DIR" -c

echo ">>> Step 2/3: Installing Halium kernel config fragment (vendor/xiaomi/halium.config)..."
cp -v "$HERE/kernel/halium.config" "$KERNEL_DIR/arch/arm64/configs/vendor/xiaomi/halium.config"

# Apply any kernel source patches in kernel/patches/ if present
if [ -d "$HERE/kernel/patches" ] && ls "$HERE/kernel/patches"/*.patch >/dev/null 2>&1; then
    echo ">>> Applying kernel patches..."
    for p in "$HERE/kernel/patches"/*.patch; do
        if git -C "$KERNEL_DIR" apply --reverse --check "$p" 2>/dev/null; then
            echo "    Already applied: $(basename "$p")"
        else
            git -C "$KERNEL_DIR" apply "$p"
            echo "    Applied: $(basename "$p")"
        fi
    done
fi

BUILD_ARGS=(-b "$BUILD_DIR" -o "$OUT_DIR")
$ONLY_KERNEL && BUILD_ARGS+=(-k)
$MENUCONFIG && BUILD_ARGS+=(-m)

echo ">>> Step 3/3: Building kernel, boot.img, and device tarball..."
./build/build.sh "${BUILD_ARGS[@]}"

# Copy boot.img directly to OUT_DIR for convenience
if [ -f "$BUILD_DIR/tmp/partitions/boot.img" ]; then
    cp -f "$BUILD_DIR/tmp/partitions/boot.img" "$OUT_DIR/boot.img"
fi

if $BUILD_FLASHABLE && ! $ONLY_KERNEL; then
    echo ">>> Preparing Ubuntu Touch 24.04 + Halium 15 flashable image (out/ubuntu.img + out/boot.img)..."
    rm -rf "$BUILD_DIR/ota"
    mkdir -p "$BUILD_DIR/ota"
    ./build/prepare-fake-ota.sh "$OUT_DIR/device_${deviceinfo_codename}.tar.xz" "$BUILD_DIR/ota"
    ./build/system-image-from-ota.sh "$BUILD_DIR/ota/ubuntu_command" "$OUT_DIR"
    if [ -f "$OUT_DIR/rootfs.img" ]; then
        mv -f "$OUT_DIR/rootfs.img" "$OUT_DIR/ubuntu.img"
    fi
    echo ">>> Flashable artifacts ready in $OUT_DIR/:"
    ls -lh "$OUT_DIR/boot.img" "$OUT_DIR/ubuntu.img" 2>/dev/null || ls -lh "$OUT_DIR"
fi

echo ">>> Build finished successfully!"
