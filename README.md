# Ubuntu Touch 24.04 (Halium 15) dla Xiaomi Mi 5 (`gemini`)

Port **Ubuntu Touch 24.04 (`24.04-2.x`) + Halium 15** na **Xiaomi Mi 5 (`gemini`, Qualcomm MSM8996)** wykorzystujący metodę **Standalone Kernel + Halium 15 GSI** (`halium-generic-adaptation-build-tools`) oraz kernel **Linux 4.4.302** z [LineageOS/android_kernel_xiaomi_msm8996](https://github.com/LineageOS/android_kernel_xiaomi_msm8996) (`lineage-22.2`).

## Status działania (przetestowane na urządzeniu)
- **Ekran (1080×1920) + GPU Adreno 530 (HWC2 / OpenGL ES 3.2) + Lomiri** — działa płynnie
- **Dotyk (`synaptics_dsx`)** — działa
- **Wi-Fi (`qcacld-2.0`, stała nazwa `wlan0`)** — działa, pamięta sieci po restarcie
- **Bluetooth (`bluebinder` + overlay firmware `btfw32.tlv` / `btnv32.bin`)** — działa automatycznie po restarcie
- **Dźwięk (PulseAudio + wzmacniacz `tfa98xx`)** — działa
- **Aparat (przedni i tylny + `media-hub` z łatką AppArmor `SO_PEERSEC`)** — działa
- **OpenStore i aplikacje Click (AppArmor włączony domyślnie)** — działa
- **Przyciski fizyczne + dolne przyciski pojemnościowe (Home / Ostatnie / Wstecz) + podświetlenie LED** — działa (z automatycznym wygaszaniem LED po 4 s / wyłączeniu ekranu)
- **Waydroid** — działa! (`anbox-binder`, `anbox-hwbinder`, `anbox-vndbinder` + automatyczny tryb `MAINLINE` + `swiftshader` w `gemini-ui-tweaks.py`)
- **Modem / SIM** — przygotowana konfiguracja RIL (`ofono`), do przetestowania z kartą SIM

## Wymagania na telefonie (baza `/vendor`)
1. Odblokowany bootloader + Recovery z ADB (np. LineageOS Recovery lub TWRP).
2. Wgrany jako baza **LineageOS 22.2 (Android 15)** dla `gemini` — dostarcza statyczną partycję `/vendor` (na fizycznej partycji `cust`) oraz firmware modemu/DSP/BT zgodne z **Halium 15**.
3. Partycja `/data` sformatowana jako `ext4` (bez szyfrowania Androida przed pierwszą instalacją UT).

## Budowanie (GitHub Actions lub lokalnie na Ubuntu/Debian)

### Lokalnie:
```bash
./build.sh -k          # szybki build samego kernela i out/boot.img (~5 min)
./build.sh --flashable # pełny build: out/boot.img + out/ubuntu.img (5 GiB raw ext4)
```
Na **GitHub Actions** (`.github/workflows/build.yml`):
- push zmieniający `overlay/` lub `build.sh` automatycznie buduje pełny zestaw (`boot.img` + `ubuntu.img`),
- pozostałe pushe budują szybki `boot.img` (~5 min),
- ręczne uruchomienie *Actions → Run workflow* pozwala zaznaczyć `build_flashable`.

## Wgrywanie na Xiaomi Mi 5

1. Upewnij się, że na telefonie działa **LineageOS 22.2** (nie formatuj partycji `cust`!).
2. Uruchom telefon w Recovery (**Vol+ + Power**), sformatuj `/data` (*Format data*) przy pierwszej instalacji i włącz ADB.
3. Wgraj `out/ubuntu.img` na `/data/ubuntu.img`:
   ```bash
   adb shell mount /dev/block/bootdevice/by-name/userdata /data
   adb push out/ubuntu.img /data/ubuntu.img
   adb shell umount /data
   ```
4. Przejdź do **fastboot** i wgraj `out/boot.img`:
   ```bash
   fastboot flash boot out/boot.img
   fastboot reboot
   ```

## Waydroid
Po uruchomieniu Ubuntu Touch otwórz Terminal na telefonie (hasło `sudo` to Twój PIN ustawiony przy pierwszym uruchomieniu):
```bash
sudo waydroid init           # czysty Android (LineageOS Vanilla)
# lub:
sudo waydroid init -s GAPPS  # z Google Play
```
Następnie uruchom **Waydroid** z paska aplikacji (albo jako zwykły użytkownik `phablet`, bez `sudo`: `waydroid show-full-ui`).

## Co zawiera port
### Łatki kernela (`kernel/patches/` + `kernel/halium.config`)
- `0001..0003`: dopasowanie DTB do limitu bootloadera LK Mi 5 (<14.2 MB).
- `0004`: sterownik `ttynull` (`console=ttynull`, wyłączone `CONFIG_VT`).
- `0005`: poprawka NULL deref w `f_mtp.c` przy kolizji configfs USB (`usb-moded` vs Android `init`).
- `0006`: dodatkowe ścieżki firmware `/vendor/firmware`, `/vendor/firmware_mnt/image` dla Adreno (`a530_pm4.fw`), audio (`tfa98xx.cnt`) i Wi-Fi.
- `0007`: obsługa `FLAT_BINDER_FLAG_TXN_SECURITY_CTX` bez SELinux (`-EOPNOTSUPP` w `binder.c` — odblokowuje `/dev/vndbinder` i HWC2).
- `0008`: implementacja `socket_getpeersec_stream` (`SO_PEERSEC`) w AppArmor 4.4 — odblokowuje `media-hub` i Aparat.
- `kernel/halium.config` + `deviceinfo`: AppArmor domyślnie włączony (`apparmor=1 security=apparmor`), `CONFIG_BT_BREDR/LE/HCIVHCI`, `CONFIG_ANDROID_BINDER_DEVICES="binder,hwbinder,vndbinder,anbox-binder,anbox-hwbinder,anbox-vndbinder"`, `net.ifnames=0`, `systemd.unified_cgroup_hierarchy=0`.

### Adaptacja systemowa (`overlay/system/`)
- **Automatyczne mapowanie `cust` → `/dev/disk/by-partlabel/vendor`** (`70-gemini.rules` + `gemini-vendor-link.sh` przed `mount-android-partitions.service`).
- **Uprawnienia GPU / ION / Binder / Waydroid** (`70-gemini.rules`).
- **Patch `vndservicemanager` w locie** (`gemini-patch-vndservicemanager.py` przed `lxc-android-config.service` — omija wymóg SELinux w binarnym `vndservicemanager` z LineageOS 22.2 bez przechowywania binarnych plików w repozytorium).
- **LSC bez VT** (`gemini-lsc-patch.sh` — `--console-provider=none` dla `lomiri-system-compositor`).
- **Bluetooth firmware overlay** (`gemini-bt-fw.sh` przed `bluebinder.service` — kopiuje `bt*` z VFAT `/vendor/bt_firmware/image` do `tmpfs` i nakłada `overlayfs` na `/vendor/firmware`).
- **Dolne przyciski (Home / Ostatnie / Wstecz) + podświetlenie LED + fallback Waydroid `HALIUM_13`** (`gemini-button-backlight.py` + `gemini-ui-tweaks.py`).
- **Profil urządzenia i RIL** (`gemini.yaml` z `GridUnit: 21`, `ofono/ril_subscription.d/gemini.conf`, `device-hacks`).
