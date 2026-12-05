# Ubuntu Touch 24.04 (Halium 15) dla Xiaomi Mi 5 (`gemini`)

Port Ubuntu Touch 24.04 (`24.04-2.x`) na **Xiaomi Mi 5 (`gemini`)** wykorzystujący metodę **Standalone Kernel + Halium 15 GSI** (`halium-generic-adaptation-build-tools`) oraz nowoczesny kernel **Linux 4.4.302** z [Inkypen79/android_kernel_xiaomi_msm8996](https://github.com/Inkypen79/android_kernel_xiaomi_msm8996).

## Wymagania na telefonie (baza `/vendor`)
1. Odblokowany bootloader + LineageOS Recovery (lub starsze TWRP 3.5.2/3.6.2 z ADB).
2. Wgrany jako baza **LineageOS 22.2 (Android 15)** dla `gemini` — dostarcza statyczną partycję `/vendor` (na fizycznej partycji `cust`) oraz firmware modemu/DSP/BT zgodne z **Halium 15**.
3. Partycja `/data` sformatowana jako `ext4` (bez szyfrowania Androida przed pierwszą instalacją UT).

## Wymagania na komputerze (Ubuntu / Debian)
```bash
sudo apt update
sudo apt install -y \
  bc bison build-essential ca-certificates cpio curl fakeroot flex git kmod \
  libelf-dev libssl-dev lz4 python3 sudo unzip wget xz-utils zstd \
  android-sdk-libsparse-utils jq
```

## Budowanie

### 1. Zbudowanie kernela, `boot.img` i paczki adaptacji (`device_gemini.tar.xz`):
```bash
./build.sh
```

### 2. Zbudowanie gotowych obrazów do wgrania (`out/boot.img` + `out/ubuntu.img`):
```bash
./build.sh --flashable
```
Skrypt automatycznie:
1. Pobierze `halium-generic-adaptation-build-tools`, kernel `Inkypen79/android_kernel_xiaomi_msm8996` (`lineage-22.2`) oraz toolchain Clang/LLVM.
2. Wstrzyknie fragment [`kernel/halium.config`](kernel/halium.config) (AppArmor, namespaces, cgroups, binderfs, Bluebinder VHCI, `usb-moded`, Waydroid).
3. Skompiluje `Image.gz-dtb` oraz złoży `out/boot.img` z ramdyskiem Halium.
4. Pobierze rootfs Ubuntu Touch `24.04-2.x` + Halium 15/16 GSI i wygeneruje `out/ubuntu.img`.

## Wgrywanie na Xiaomi Mi 5 (pierwsze uruchomienie)

1. Upewnij się, że na telefonie działa **LineageOS 22.2** (nie formatuj partycji `cust` / `/vendor`!).
2. Uruchom telefon w **LineageOS Recovery** (**Vol+ + Power**):
   - Wybierz *Factory reset → Format data / factory reset* (usuwa szyfrowanie Androida i formatuje `/data` jako `ext4`).
   - Wejdź w *Advanced → Enable ADB*.
3. Zamontuj `/data` i wgraj `out/ubuntu.img` (5 GiB, obraz raw ext4 — nie mieści się na fizycznej partycji `system` 3 GiB w Mi 5) na `/data/ubuntu.img`:
   ```bash
   adb shell mount /dev/block/bootdevice/by-name/userdata /data
   adb push out/ubuntu.img /data/ubuntu.img
   adb shell umount /data
   ```
4. Uruchom telefon w trybie **fastboot** i wgraj `out/boot.img`:
   ```bash
   fastboot flash boot out/boot.img
   fastboot reboot
   ```

## Diagnostyka i zbieranie logów po pierwszym starcie

Po podłączeniu telefonu kablem USB do komputera z Linuxem powinien pojawić się interfejs sieciowy USB (`rndis0` / `usb0`, adres telefonu `10.15.19.82`):
- **Wczesny start (initramfs / telnet, gdy system nie przeszedł jeszcze do rootfs):**
  ```bash
  telnet 192.168.2.15
  ```
- **Po starcie Ubuntu Touch (SSH, domyślne hasło użytkownika `phablet` / kod PIN to `1234` lub ustawione przy konfiguracji):**
  ```bash
  ssh phablet@10.15.19.82
  ```
- **Kluczowe logi do dalszego dopracowania portu:**
  ```bash
  dmesg > dmesg.log
  journalctl -b > journal.log
  sudo lxc-info -n android
  mount | grep -E 'android|vendor|cust'
  ```

## Co już uwzględniono w tym porcie
- **Mapowanie partycji `cust` → `/vendor`:** reguła udev w `overlay/system/usr/lib/udev/rules.d/70-gemini.rules` wystawia fizyczną partycję `cust` jako `/dev/disk/by-partlabel/vendor`, dzięki czemu `lxc-android-config` automatycznie montuje `/vendor` z LineageOS 22.2.
- **Skalowanie ekranu Mi 5 (1080×1920, 5.15"):** `GridUnit: 21` w `overlay/system/etc/deviceinfo/devices/gemini.yaml`.
- **Dual-SIM RIL (binder):** `overlay/system/etc/ofono/ril_subscription.d/gemini.conf`.
- **Inicjalizacja IPA (dane komórkowe) i Wi-Fi (`qcacld-2.0`):** `overlay/system/usr/libexec/lxc-android-config/device-hacks`.
- **Bluetooth (Bluebinder):** włączone `CONFIG_BT_HCIVHCI=y` w `kernel/halium.config`.
