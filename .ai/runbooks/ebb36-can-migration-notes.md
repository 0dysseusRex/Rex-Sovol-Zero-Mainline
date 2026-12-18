# EBB36 Gen2 / Cartographer V4 → CAN migration — executed-procedure notes

Order: `01a28aac-0028-7881-b310-d280ff8455e0` (2026-12-18)
Related ids: D-20261209l (Sequence B), operator 2026-12-18 order to follow the vendor v4 USB→CAN page.
Status: **BLOCKED AT PRE-FLIGHT — nothing was written to the probe, WSL, CB1, printer or CAN bus.**
Authoritative procedure: <https://docs.cartographer3d.com/cartographer-probe/installation-and-setup/v4-switching-from-usb-to-can/>
In-house cross-reference: `.ai/runbooks/ebb36-gen2-migration-window.md` §10.3 (V4-to-CAN flash card, doc-only).

## 1. Pre-flight inventory (read-only, 2026-12-18)

### The probe, as this PC sees it
- Windows PnP: `USB\VID_1D50&PID_614E\4F0028001850303655333520` — Status `OK`, Class `Ports`,
  FriendlyName **`USB Serial Device (COM11)`**. VID/PID `1d50:614e` = the Klipper USB-CDC descriptor that
  the 6.3.0 Cartographer image presents (Manufacturer renamed `Cartographer` → `Klipper` on 6.3.0).
  Serial `4F0028001850303655333520` — **the serial is the key; matched on the serial, not on the name**.
- `usbipd list`: `11-4  1d50:614e  USB Serial Device (COM11)` — state **Shared** (bound for WSL) but **NOT Attached**.
  From WSL: no `/dev/ttyACM*`, no `/dev/ttyUSB*`, no `/dev/serial/by-id`.
- The probe was NOT opened, NOT written, NOT reset, NOT put into a bootloader. It is still sitting in its
  6.3.0 USB app on COM11.

### The CAN talker (the missing peripheral)
- **Windows:** no USB-CAN adapter present. PnP scan for CAN-class / `gs_usb` / candleLight / slcan / PEAK /
  Kvaser / Innomaker / `VID_1D50` (beyond the probe) / `VID_1209` / `VID_0C72` / `VID_1CD6` → **none**.
  `usbipd persisted` lists only ST-Link, STM32-Bootloader, a COM6 device and mass-storage — no CAN adapter.
  `Get-NetAdapter` → Ethernet 2 + Wi-Fi + Bluetooth PAN; no CAN adapter.
- **WSL `Ubuntu-25.10`** (kernel `5.15.167.4-microsoft-standard-WSL2`): `ip -br link` = `lo`, `eth0..eth3`,
  `loopback0` only; `/sys/class/net` has **no `can*`**; `lsmod | grep -i can` → none.
  So **there is no `can0` reachable from this PC**, and no physical CAN adapter to create one.

### Tooling that DOES exist on this PC (in WSL Ubuntu-25.10)
- `~/cartographer_firmware` — clean git checkout (pulled today, 2026-12-18 12:36):
  - `fw_update.sh` (83,472 B) with `--switch-to-can`
  - `firmware/v4/firmware/6.3.0/`: `CartographerV4_6.3.0_CAN_1M_full_8kib_offset.bin`,
    `CartographerV4_6.3.0_CAN_1M_lite_8kib_offset.bin`,
    `CartographerV4_6.3.0_USB_full_8kib_offset.bin`, `CartographerV4_6.3.0_USB_lite_8kib_offset.bin`
  - `firmware/v4/katapult-deployer/`: `katapult_deployer_v4_CAN_1M.bin`, `_CAN_250K.bin`, `_CAN_500K.bin`, `_USB.bin`
  - `firmware/v4/combined-firmware/`: 5.1.0, 6.0.0, 6.1.0, 6.2.0, **6.4.0** — **no 6.3.0 combined dir**
- `~/katapult/scripts/flash_can.py` (Katapult flasher)
- `~/klippy-env/bin/python` (but **no `pyserial`** in it — `import serial` fails)
- `/usr/bin/dfu-util` (present)
- **`~/klipper` is MISSING** — no `~/klipper/scripts/flash_usb.py`. A klipper checkout exists at
  `~/h36klipper/scripts/flash_usb.py`, so the script's `usb_enter_katapult` helper (`import flash_usb`)
  would need `~/klipper/scripts` provided (symlink/copy or a shallow clone).

### Database / registry lookup (read-only HTTP GET)
- `GET https://api.cartographer3d.com/q/device_name/usb-Klipper_stm32g431xx_4F0028001850303655333520-if00` → **404** (no record)
- `GET https://api.cartographer3d.com/q/device_name/usb-Cartographer_stm32g431xx_4F0028001850303655333520-if00` → **404** (no record)
  → the vendor API cannot supply this board's CAN UUID, same as the 2026-12-07 finding.

## 2. Vendor v4 USB→CAN page vs. the real device — line-by-line deviations

| Vendor page step (as written) | Reality on this bench | Consequence |
|---|---|---|
| "Connect the probe to your Pi with a USB cable" / run `./fw_update.sh --switch-to-can` (bash, `/dev/serial/by-id`, `can0`) | Probe is on **Windows 11** as COM11 (USB-CDC `1d50:614e`, serial `4F002800…`); Linux tooling lives in **WSL Ubuntu-25.10**; the probe is `usbipd Shared` but **not Attached** to WSL | The vendor script cannot see the probe until `usbipd attach --wsl --busid 11-4` (and the WSL tooling gaps are fixed) |
| Script auto-detects the probe by `^usb-Cartographer_` in `/dev/serial/by-id` | 6.3.0 image renamed the USB descriptor → would appear as `usb-Klipper_stm32g431xx_4F0028001850303655333520-if00` | **Detection fails** (known from 2026-12-07); use the documented **manual method (Katapult deployer)** instead — as the order expects |
| Script looks up the probe's CAN UUID from the Cartographer3D API by USB device name | Both candidate names return **HTTP 404** | The script cannot obtain the UUID by API; the UUID must come from the CAN bus (`canbus_query.py can0`) or from the derived value below |
| Step 3: script replaces the bootloader with the CAN version over USB (`flash_usb` → Katapult → deployer over USB) | WSL: `~/klipper/scripts/flash_usb.py` absent; `klippy-env` lacks `pyserial`; probe not attached to WSL | Fixable tooling prep (copy/symlink `flash_usb.py` from `~/h36klipper/scripts`, `pip install pyserial`, `usbipd attach`), **not** attempted (pre-flight STOP) |
| Step 4: "Power off, unplug USB, connect the probe to the CAN port, power back on — the script flashes the CAN firmware" | **No CAN interface exists on this PC** (no adapter, no `can0` in WSL) and the printer's `can0` (H743 bridge) is excluded by the order | **Cannot execute the CAN half here** — the flash has NOT been started |
| Step 5: script prints `canbus_uuid` | `canbus_query.py can0` on whatever host owns the CAN bus after the probe runs CAN firmware | UUID pending; the Sequence-B upload does not have it from the flash yet |

### Derived CAN UUID (informational, NOT verified on a bus)
The USB serial is the STM32 96-bit UID: `4F0028001850303655333520`.
Klipper/Katapult compute `canbus_uuid = low-6-bytes-LE(fasthash64(UID, 12, 0xA16231A7))`, printed with
`uuid[0]` most-significant. Computed locally (`canbus_uuid_calc.py`):

- `fasthash64(4f0028001850303655333520, 12, 0xA16231A7)` = `0x9507b9c758dd2261`
- `CanData.uuid` (LE low 6 bytes) = `61 22 dd 58 c7 b9` → **`canbus_uuid = 6122dd58c7b9`**

This is the vendor firmware's Klipper/Katapult canserial scheme (same algorithm as
`~/katapult/src/canbus.c` and Klipper `src/generic/canserial.c`). Treat it as a **candidate**: the
authoritative value is what `canbus_query.py can0` reports after the probe is on the CAN bus.

## 3. Missing peripheral and the bench routes (the question handed to the operator)

Missing: **a CAN interface (CAN talker) reachable from this PC** — e.g. a USB-CAN adapter at 1 Mbit/s
(our printer CAN is 1 Mbit/s) plus a powered CAN harness for the probe.

1. **Add a USB-CAN adapter to this PC.** Bind + `usbipd attach` the adapter (and the probe) into WSL
   Ubuntu-25.10, bring up `can0` at 1 Mbit/s, supply the CAN harness power, then run the vendor manual
   route entirely from WSL:
   `flash_can.py -f .../katapult_deployer_v4_CAN_1M.bin -d <probe's Katapult USB by-id>` →
   attach the probe to the bench CAN bus, find the UUID with `canbus_query.py can0` →
   `flash_can.py -i can0 -f .../CartographerV4_6.3.0_CAN_1M_full_8kib_offset.bin -u <uuid>`.
   Needs the WSL prep listed above (`flash_usb.py`, `pyserial`).
2. **Do the CAN half on the printer's own `can0`** (separate operator-authorised window, because this order
   excludes the CB1/printer CAN bus): wire the probe to the printer CAN bus (power off first), run the same
   manual CAN commands from the CB1, read the UUID with `canbus_query.py can0`. The USB half (CAN Katapult
   deployer) can still be done from this PC before moving the probe to the printer.
3. **DFU recovery route on this PC (USB-only, no CAN talker needed):** put the V4 into STM32 DFU
   (`0483:df11`) by hand and flash a **combined Katapult+CAN** image with the WSL `dfu-util`
   (usbipd-attached). Caveats: entering DFU is a manual board action per the vendor docs; the cloned
   repo has combined CAN images for 6.0.0/6.1.0/6.2.0/6.4.0 but **not 6.3.0** (so this changes the
   firmware version from the board's 6.3.0); it replaces the whole bootloader+app; and the 6.4.0
   entry is the vendor's "backtracked for now" line.

## 4. Where the CAN bus is expected to terminate / what the operator physically does next

- The probe joins the **printer's existing 1 Mbit/s CAN bus** — the H743 mainboard's own CAN screw terminals
  (already carrying `EBB36 cd2e6e579199` and `EBB42 7e6b0e05d61f`; both EBB 120 Ω jumpers fitted → ~60 Ω at rest).
- The Cartographer V4's own CAN termination is **Disabled by default** and may stay disabled: on this bus
  the probe is a spur off an already-terminated bus (vendor termination table: V4 = Disabled, "termination
  is optional, can be left as a spur"). Do **not** add a 120 Ω on the probe; keep it disabled.
- Vendor wiring rule: **never USB and CAN at the same time** on one probe; power the printer off before
  plugging the CAN harness; wire CAN H and CAN L (twisted) + the probe's power pair from the printer.
- After the probe runs CAN firmware and is plugged into the printer CAN bus:
  `~/klippy-env/bin/python ~/klipper/scripts/canbus_query.py can0` (on the CB1) — or `flash_can.py -q -i can0` — to read the
  12-hex CAN UUID; then the Sequence-B config upload swaps the two lines in `cartographer.cfg.proposed`
  (`[mcu scanner]`: comment `serial: /dev/serial/by-id/usb-Klipper_...4F002800...` and uncomment
  `#canbus_uuid: <V4-UUID-UNKNOWN>` with that UUID) — a separate task, not this one.

## 5. Evidence trail (read-only commands run)

- Windows: `Get-PnpDevice -PresentOnly` (USB and Ports classes), `Get-NetAdapter`, `usbipd list`,
  `Get-PnpDeviceProperty` for the probe.
  → saved in `.tmp/preflight-inventory.txt`; probe = `USB\VID_1D50&PID_614E\4F0028001850303655333520`,
  COM11, OK; no CAN adapter anywhere.
- WSL `Ubuntu-25.10`: `uname -a`, `ip -br link`, `ls /sys/class/net`, `lsmod | grep -i can`,
  `ls /dev/ttyACM* /dev/serial/by-id`, `ls ~`, tool paths, `dfu-util`.
  → saved in `.tmp/preflight-inventory-wsl.txt`; no `can*`, no probe tty.
- Vendor docs fetched (read-only): the v4 USB→CAN page, `switching-protocols`, `re-flashing`,
  `can-termination`, `wiring-diagrams`, `before-you-begin` (text extracts in `.tmp/doc-*.txt`).
- API lookups: both `device_name` GETs → HTTP 404.
- UUID derivation: `.tmp/canbus_uuid_calc.py` → `6122dd58c7b9` (candidate only).

## 6. Not touched

- The probe: no serial open, no `enter_bootloader`, no flash.
- The CB1 / printer / can0 / EBB36 `cd2e6e579199` / EBB42: nothing.
- The frozen config pack: `printer.cfg.proposed` sha256
  `4E3EC67DACDBCF50A8344C6553C8A22D3D1BA4B6C1E82CAEB077B14CC7C1B67F` (unchanged); `tools/make_proposed.py`
  untouched.
