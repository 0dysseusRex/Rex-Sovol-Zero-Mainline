# 6.18.70 kernel regression: CB1 stops seeing the mainboard USB-CAN bridge (`1d50:606f`)

**Who this is for:** users of a BigTreeTech CB1 (Armbian) running Klipper where the printer mainboard exposes a USB-CAN bridge (STM32H743, USB ID `1d50:606f`, `gs_usb` driver).

**Symptom in one line:** after an Armbian kernel update to the 6.18.70-era image and a reboot, the CB1 no longer enumerates the mainboard's USB-CAN bridge, so there is no `can0` and Klipper cannot connect to its `[mcu]`.

**Status:** confirmed regression on the hardware below; resolved by rolling the kernel image + DTB back to the 26.8.3 pair (`6.18.44-current-sunxi64`). The two `.deb` files are in this folder.

**On kernel 7.3 or later:** no rollback needed. Set `overlays=usb-otg-host` in `/boot/armbianEnv.txt` and reboot. Armbian's CB1 images from 26.11.11 already ship with it. The 6.18 packages don't include that overlay, so on 6.18 use the rollback below.

---

## 1. Does this match your printer?

- `lsusb` shows only root hubs (plus camera hub / keyboard / other devices if attached) — **no `1d50:606f`** device.
- `ip -br link` shows **no `can0`** (normally created once `gs_usb` binds to the bridge).
- `klippy.log` ends with something like `mcu 'mcu': Unable to connect` → `Error configuring printer`, and Klipper sits in state `error`.
- Restarting Klipper, rebooting, and cold power-cycling the printer do not help.
- Nothing in your printer configuration changed.

Note that on many mainboards the USB-CAN bridge is **also** the `[mcu]` CAN node, so when the bridge is missing from USB everything on the printer becomes unreachable: no homing, no motion, no sensors.

If `can0` exists and is `UP` but Klipper still reports `mcu 'mcu': Unable to connect`, this is **not** the problem described here — check bitrate, CAN wiring/termination, and the MCU UUID/interface instead.

## 2. Diagnosis summary (what was checked on the affected board)

Short version: the USB host controller is healthy; the bridge simply never attaches at the device level.

- **Device-level absence:** the kernel log shows no attach/enumeration event for the bridge at all — not even a failed enumeration. The port simply never reports a device.
- **Controller healthy:** the OHCI controller the bridge is attached to (`ohci-platform 5101400.usb` on the H616) probes and binds cleanly, its device-tree node is `status = "okay"`, and a manual unbind/bind of the controller re-initialises it without error. The `gs_usb` kernel module is present.
- **Device tree (DTB):** a normalised comparison of the old and new DTB shows no changes to the USB, USB-PHY, regulator or VBUS nodes — only unrelated CPU OPP / display / pinctrl / PWM differences.
- **Kernel USB config:** identical USB host / OHCI / PHY options in both kernels (same built-in set).
- **Firmware blobs:** the `armbian-firmware` update that came in the same batch touched no sunxi USB-PHY blob.
- **Bootloader:** u-boot was not rewritten by the update, and `/boot` loads fixed file names (`Image`, `uInitrd`, `dtb/...`), so the same boot mechanism loads either kernel.
- **Cold power-cycle does not help:** repeated boots into the new kernel, including a full mains cycle with the mainboard confirmed powered down, fail the same way.
- **Sibling-port enumeration test — caveat:** a known-good USB keyboard *does* enumerate on the new kernel, but on a **different** OHCI controller (`ohci-platform 5310400.usb`), not on the bridge's port. Because the bridge is wired directly on the mainboard there was no way to plug another device into that same port. So this test shows USB/OHCI is not globally broken and narrows the problem to the bridge's controller/port chain; it does not by itself prove what any other device on that exact port would do.
- **The decisive test:** installing the previous kernel package pair (26.8.3 → `6.18.44-current-sunxi64`) and rebooting brought the bridge back immediately. It was the only thing changed.

## 3. Confirmed cause (as observed on this hardware)

**Host-side kernel regression in `6.18.70-current-sunxi64` on the H616 OHCI port chain the USB-CAN bridge is connected to (`ohci-platform 5101400.usb`).**

With identical printer config, identical USB device-tree nodes, identical kernel USB options and the same hardware:

- on `6.18.70-current-sunxi64` (package 26.11.10) the bridge **never enumerates** (reproduced across several boots), and
- on `6.18.44-current-sunxi64` (package 26.8.3) the bridge enumerates on `ohci-platform 5101400.usb`, `gs_usb` binds, `can0` comes up, and Klipper reaches `ready`.

The exact source-level root cause (file/commit in the kernel) has not been identified; this is what was observed and reproduced on this board. Other H616 boards, kernel builds or images may behave differently.

## 4. Rollback runbook

This reinstalls the previous kernel image together with its matching device-tree package — both 26.8.3 / kernel `6.18.44-current-sunxi64` — from the two `.deb` files bundled next to this README. Run the commands on the CB1 over SSH.

### 4.1 Verify the bundled packages first

```bash
cd /path/to/can-bridge-kernel-6.18.70   # the folder containing this README and the two .deb files
sha256sum linux-image-current-sunxi64_26.8.3_arm64.deb linux-dtb-current-sunxi64_26.8.3_arm64.deb
```

Expected output:

```text
d0c9253a77d1fbe94790cd1259ef0982c85aa24cfac0b334b8e63f9df5426b25  linux-image-current-sunxi64_26.8.3_arm64.deb
7aa765c8ddd4ea72938c3cbd40349079dad7d7c75d0dfdb7cd5c1030c51dec74  linux-dtb-current-sunxi64_26.8.3_arm64.deb
```

Do not continue if either hash differs.

### 4.2 Install the two packages

```bash
sudo dpkg -i ./linux-image-current-sunxi64_26.8.3_arm64.deb ./linux-dtb-current-sunxi64_26.8.3_arm64.deb
```

The running kernel does not change until you reboot.

If `dpkg` reports missing dependencies, stop there and seek help rather than running `apt --fix-broken install`, which can pull the newer kernel back in.

### 4.3 Reboot

```bash
sudo reboot
```

### 4.4 Verify after the reboot

```bash
uname -r
# expect: 6.18.44-current-sunxi64

lsusb -d 1d50:606f
# expect: one device line (the STM32H743 USB-CAN bridge)
# nothing printed => the bridge did not come back: see section 6

ip -br link show can0
# expect: can0 with state UP

curl -s http://localhost:7125/printer/info
# expect: "state": "ready"   (adjust host/port if your Moonraker differs)
```

Also confirm in `klippy.log` / your printer UI that all MCUs are loaded and that there is no `Unable to connect` or `Error configuring printer`.

## 5. After the rollback: pin the kernel, or the problem returns

The apt package index still lists the newer kernel. Any `apt upgrade` / `apt full-upgrade` (or anything that calls it) will install the 6.18.70-era kernel again, and the fault returns at the next reboot.

Hold the two packages at the working version:

```bash
sudo apt-mark hold linux-image-current-sunxi64 linux-dtb-current-sunxi64
apt-mark showhold
```

When an Armbian/kernel fix is available and you want to try a newer kernel again, un-hold and upgrade:

```bash
sudo apt-mark unhold linux-image-current-sunxi64 linux-dtb-current-sunxi64
sudo apt update
sudo apt full-upgrade
sudo reboot
```

If the bridge is missing again after that reboot, roll back again with the same two `.deb` files.

Two more points from the affected setup:

- A kernel update only takes effect at the **next reboot**. After any update, check `uname -r` and `dpkg -l | grep linux-image` before rebooting, and keep this rollback folder at hand.
- Other updates from the same Armbian batch (u-boot, firmware, bsp, libc, systemd, ...) were left in place when we rolled back and the bridge still came back. Only the kernel image and its DTB need to match each other — install both from the same version.

## 6. If the rollback does not bring the bridge back

Stop and get help before doing anything else.

- **Do not reflash the mainboard, the bridge, or any MCU "to fix CAN".** A bridge that fails to enumerate is a USB device missing from the CB1's host port; this failure was a host-side kernel problem, and reflashing does not fix a host-side problem — it can brick the mainboard MCU/bridge.
- Re-check the rollback: both `.deb` files installed (not just the image), `uname -r` reports the older kernel after the reboot, and the hashes matched.
- Collect `uname -a`, `lsusb`, `dmesg | tail -100`, `ip -br link`, and the last lines of `klippy.log`, then ask for help with those attached.

## 7. Notes and caveats

- **Package names and versions differ per Armbian image.** The names used above (`linux-image-current-sunxi64`, `linux-dtb-current-sunxi64`) are those of the image where this issue was hit — an Armbian build for a BigTreeTech CB1. On a different board or Armbian branch the kernel package names and versions differ; adapt the commands to your image, and only roll back to a kernel/DTB pair previously known to work on your board. The sha256 values listed above apply only to the two files bundled in this folder.
- Only the 26.8.3 image + DTB pair is bundled here; it is the pair observed to restore the bridge on this hardware.
- This is a **workaround**, not an upstream kernel fix.
- **Scope of the claim:** confirmed on a CB1 running `6.18.70-current-sunxi64` (package 26.11.10) with the bridge on `ohci-platform 5101400.usb`; working on `6.18.44-current-sunxi64` (package 26.8.3).

## 8. Files in this folder

| file | bytes | sha256 |
|---|---:|---|
| `linux-image-current-sunxi64_26.8.3_arm64.deb` | 30,495,872 | `d0c9253a77d1fbe94790cd1259ef0982c85aa24cfac0b334b8e63f9df5426b25` |
| `linux-dtb-current-sunxi64_26.8.3_arm64.deb` | 159,692 | `7aa765c8ddd4ea72938c3cbd40349079dad7d7c75d0dfdb7cd5c1030c51dec74` |
| `README.md` | this document | — |
