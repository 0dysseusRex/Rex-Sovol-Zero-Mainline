# EBB36 Gen2 / Cartographer V4 → CAN migration — executed-procedure notes

Order: `01a28aac-0028-7881-b310-d280ff8455e0` (2026-12-18), re-examined under `01a28abb-a08e-7ac0-b68c-2a03f85b8f81` (same day).
Related ids: D-20261209l (Sequence B), D-20261218a (flash authority with Coding), D-20261218b (operator correction), operator 2026-12-18 order to follow the vendor v4 USB→CAN page.
Status: **RE-EXAMINED AND EXECUTED 2026-12-18 under order 01a28abb — §7 supersedes the §3/§4 "blocked at pre-flight"
conclusion. RESULT: the probe was switched USB→CAN over USB alone (CAN app 6.3.0 CAN_1M_full_8kib_offset deployed
via `flash_can.py -d`); it no longer enumerates on USB. The CAN UUID is still unconfirmed (no CAN talker on this
PC) and the bootloader remains the USB Katapult (deployer skipped) — see §7.5.**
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

## 7. Re-examination 2026-12-18 (order `01a28abb`) — USB-only CAN deploy: source verdict, recovery route, result

**This section supersedes the §3 / §4 "blocked" conclusion.** The operator's correction (D-20261218b, verbatim):

> "The cartographer is currently running usb firmware, meaning it is reachable via usb. The cartographer
> flashing utility should be able to find it, then flash it with CAN firmware. Once flashed the cartographer
> will stop showing up as a USB device."

### 7.1 What the vendor page / switch script says (source: WSL `~/cartographer_firmware/fw_update.sh`)

The vendor's own switch flow **cannot finish USB-only**:
- `switch_to_can()` (`fw_update.sh:1731`) flashes in two stages:
  1. `ub_update_katapult` → line 1844 `usb_enter_katapult "$carto"` then line 1846
     `_run_flash_tool "$FWU_DEPLOYER" -d "$KATAPULT_DEV"` = the **CAN deployer**
     (`katapult_deployer_v4_CAN_1M.bin`) over the USB Katapult node (`-d`). Per the vendor page this replaces
     the bootloader with the CAN Katapult and **erases the Cartographer firmware**.
  2. lines 1851-1883: `"Please unplug the USB probe and re-install it in CAN mode."`, then loops until a CAN
     interface (`$FWU_CAN_INTERFACE`, `can0`) is up and flashes the CAN app with
     `perform_firmware_flash` CAN branch line 1263: `_run_flash_tool "$fw_bin" -i "$FWU_CAN_INTERFACE" -u "$uuid_hex"`.
- After stage 1 the probe is a CAN Katapult bootloader with no app: invisible on USB, silent unless a CAN talker
  is present. Stage 2 needs the CAN bus. ⇒ **the vendor switch flow does not complete on this PC as is.**

### 7.2 What the tooling can actually do (source: WSL `~/katapult/scripts/flashtool.py` ≡ `flash_can.py`)

- `BaseSocket._check_firmware()` (`flashtool.py:569`) only checks `self._fw_path.is_file()` — **no transport or
  image-type validation**: nothing stops a CAN image being written through a USB node.
- `SerialSocket` (`flashtool.py:861`) is the `-d <serial/by-id>` transport. `SerialSocket.run()` (`:1038`)
  accepts a device running **Klipper** (`usb_mfr == "klipper" or usb_id == KLIPPER_USB_ID`, `1d50:614e`, line 88)
  and performs the bootloader request itself: `_request_usb_bootloader()` (`:962`, 1200-baud DTR toggle, 4 s
  wait for re-enumeration) then accepts `mfr == "katapult" or usb_id == KATAPULT_USB_ID` (`1d50:6177`, line 87);
  a device already in Katapult is accepted directly.
- The flash is `CanFlasher.connect_btl()` / `send_file()` / `verify_file()` / `finish()` (`:273 / :409 / :459 / :492`):
  it writes the given file at the bootloader-reported `app_start_addr` (0x08002000 for the 8 KiB-offset Katapult —
  the `..._8kib_offset.bin` images are linked for it).
- The vendor's own script has this exact mode: `perform_firmware_flash()` CAN branch (`:1257-1275`) — when
  `canbus_uuid` is empty and a Katapult USB device exists, it prints
  `"  (No canbus_uuid in config; using serial -d mode.)"` (`:1273`) and runs
  `_run_flash_tool "$fw_bin" -d "$KATAPULT_DEV"` (`:1274`): **a CAN-protocol firmware over USB**.
- **Verdict:** the CAN app image **can** be deployed over USB alone with
  `flash_can.py -f <CAN app bin> -d <probe's Klipper USB by-id>` — the vendor's Katapult USB flash accepting a
  CAN-protocol file. `flash_can.py` is byte-identical to `flashtool.py`; the WSL system `python3` (3.13.7,
  pyserial 3.5) runs it, so neither `~/klipper/scripts/flash_usb.py` nor the `~/klippy-env` pyserial gap is
  needed for this path (`_request_usb_bootloader` in the tool does the 1200-baud bootloader request).
- **Honest caveat (the deployer is deliberately skipped):** this leaves the **USB Katapult bootloader** on the
  board (not the CAN Katapult). The probe runs CAN 6.3.0 and joins the printer CAN bus normally, but the
  vendor's CAN-side update (`flash_can.py -i can0 -u <uuid>`) will not find it later: Klipper's
  `bootloader_request()`/`try_request_canboot()` resets into whatever Katapult is installed, and a USB Katapult
  listens on USB only. Installing the CAN Katapult deployer later means getting the probe back to USB Katapult
  over USB (CAN `REQUEST_BOOTLOADER` resets it into the USB Katapult, then plug USB) and then flashing the
  deployer + CAN app over a CAN bus (the printer's CB1 `can0`, once the probe is wired there).

### 7.3 Image set chosen

| Choice | Value | Why |
|---|---|---|
| Version / protocol | 6.3.0, CAN 1M | matches the on-board 6.3.0 (command count 103) and the printer's 1 Mbit/s CAN bus |
| Full vs Lite | **Full** | `fw_update.sh:1067-1074` Full is the default/recommended build; Lite is only for slow hosts (Pi 2 class / host MCU); on-board build is Full |
| Offset | **`8kib_offset`** | Katapult app start 0x08002000, same as the on-board `..._USB_full_8kib_offset.bin` |
| File | `firmware/v4/firmware/6.3.0/CartographerV4_6.3.0_CAN_1M_full_8kib_offset.bin`, 33,888 B, sha256 `08ae4d2044462a82f407f629ecbef0378ea04faf8c0883132b443e50d37f83c6` | official `firmware_list.csv` 6.3.0 row |
| Deployer | **not flashed** | skipping it is what makes the USB-only deploy possible (see 7.2 caveat) |
| Combined FW / DFU | **not used** | no 6.3.0 combined image exists (official list stops at 6.2.0 combined; the 6.4.0 tree was "backtracked for now", `cartographer_firmware` HEAD `11052ab`) |

### 7.4 Recovery route stated BEFORE any write (hard guardrail)

A board flashed to CAN on this bench with no CAN talker is unreachable from this PC until **either** put in DFU
by hand **or** moved onto the printer's CAN bus. Both paths are confirmed available for this V4 board:

1. **DFU (STM32G431 ROM bootloader, `0483:df11`)** — vendor page *Re-flashing → Recovery via DFU*: with the
   probe unplugged, bridge the **BT0 / BOOT0** pads to 3V3 while plugging USB (power-cycle); the board enumerates
   as `0483:df11`. Tooling on this PC: `/usr/bin/dfu-util` present in WSL Ubuntu-25.10; attach the DFU device
   with `usbipd attach --wsl --busid <new busid> --auto-attach`. Recovery image: a vendor **combined**
   Katapult+app file — official `firmware_list.csv` has
   `v4/combined-firmware/6.2.0/Katapult_plus_CartographerV4_6.2.0_USB_full.bin` (and `..._CAN_1M_full.bin`);
   recovery only, it would leave 6.2.0 and need an update to 6.3.0 afterwards. The probe has been DFU-flashed
   before (2026-12-07, 6.3.0), so DFU entry works on this board; the operator has the probe in hand at the PC.
2. **Printer CAN bus** — printer `192.168.1.250` (CB1), `can0` = H743 USB-CAN bridge at 1 Mbit/s already
   carrying `EBB36 cd2e6e579199` and `EBB42 7e6b0e05d61f`; on the CB1,
   `~/klippy-env/bin/python ~/klipper/scripts/canbus_query.py can0` lists an unconfigured Klipper CAN node's
   12-hex UUID. The probe is then wired to the mainboard CAN screw terminals (power off first; never USB and CAN
   at once; V4 termination disabled / spur). That is also the gate for Sequence B: `canbus_uuid:` in
   `[mcu scanner]` (candidate `6122dd58c7b9` derived from serial `4F0028001850303655333520`).

No other writes: the CB1 / printer / can0 / EBB36 / EBB42 are untouched; `printer.cfg.proposed` stays frozen at
`4E3EC67DACDBCF50A8344C6553C8A22D3D1BA4B6C1E82CAEB077B14CC7C1B67F`.

### 7.5 Execution and result — **SUCCESS (USB-only CAN app deploy)**

Commands run on the operator's PC, 2026-12-18:

1. `usbipd attach --wsl --busid 11-4 --auto-attach` → attached `1d50:614e` to WSL:
   `/dev/serial/by-id/usb-Klipper_stm32g431xx_4F0028001850303655333520-if00` → `/dev/ttyACM0`.
2. `python3 ~/katapult/scripts/flash_can.py -f ~/cartographer_firmware/firmware/v4/firmware/6.3.0/CartographerV4_6.3.0_CAN_1M_full_8kib_offset.bin -d /dev/serial/by-id/usb-Klipper_stm32g431xx_4F0028001850303655333520-if00`
   → the tool detected "USB device running Klipper" and sent the 1200-baud DTR bootloader request
   (`_request_usb_bootloader`, `flashtool.py:962`). The probe re-enumerated on Windows as `1d50:6177`
   (Katapult USB bootloader), but usbipd did **not** auto re-attach it, so the tool's 4 s reconnect wait ended
   with "Waiting for USB Reconnect.........timed out" — **nothing had been written** at that point.
3. `usbipd bind --busid 11-4` (elevated, UAC prompt) then `usbipd attach --wsl --busid 11-4` → WSL saw
   `/dev/serial/by-id/usb-katapult_stm32g431xx_4F0028001850303655333520-if00`.
4. `python3 ~/katapult/scripts/flash_can.py -f ~/cartographer_firmware/firmware/v4/firmware/6.3.0/CartographerV4_6.3.0_CAN_1M_full_8kib_offset.bin -d /dev/serial/by-id/usb-katapult_stm32g431xx_4F0028001850303655333520-if00`
   → exit 0:
   ```
   Connecting to Serial Device /dev/serial/by-id/usb-katapult_stm32g431xx_4F0028001850303655333520-if00, baud 250000
   Detected USB device running Katapult
   Attempting to connect to bootloader
   Katapult Connected
   Software Version: v0.0.1-104-gfcb2f84-dirty
   Protocol Version: 1.1.0
   Block Size: 64 bytes
   Application Start: 0x8002000
   MCU type: stm32g431xx
   Flashing '/home/rex/cartographer_firmware/firmware/v4/firmware/6.3.0/CartographerV4_6.3.0_CAN_1M_full_8kib_offset.bin'...
   Write complete: 17 pages
   Verifying (block count = 530)...
   Verification Complete: SHA = 1E25FA0B4FE28F6087C75C317608D7D289FE9D46
   Programming Complete
   ```

Content check: file 33,888 B, sha256 `08ae4d2044462a82f407f629ecbef0378ea04faf8c0883132b443e50d37f83c6`, raw SHA1
`9b1c6aa003f2866d1d9af1b68105b7bfd70a9415`; the verified SHA1 `1E25FA0B…` is the SHA1 of the same bytes
0xFF-padded to the 64-byte block boundary (530 × 64 = 33,920) — recomputed and matching, so "Verification Complete"
is a true device read-back content match. `Application Start: 0x8002000` confirms the 8 KiB offset.

Post-flash verification (absence from USB = the expected success signal):
- **Gone from USB**: `usbipd list` has no `11-4` entry; Windows PnP has no `1D50:*` / `0483:*` device present and
  no COM port for it; WSL has no `/dev/serial/by-id/` and no `/dev/ttyACM*`.
- ⇒ the probe now runs **Cartographer V4 6.3.0 CAN 1M Full 8 KiB offset**, no longer enumerating on USB.
- **Not claimed:** the CAN UUID could not be read here (no CAN talker on this PC). Derived candidate
  `6122dd58c7b9` (fasthash64 of 96-bit UID `4F0028001850303655333520`); **confirm on the printer's `can0`** with
  `~/klippy-env/bin/python ~/klipper/scripts/canbus_query.py can0` after wiring the probe to the bus — the next
  gate of Sequence B (`[mcu scanner] canbus_uuid:`, in the frozen `cartographer.cfg.proposed`; the pack stays
  byte-frozen at `4E3EC67DACDBCF50A8344C6553C8A22D3D1BA4B6C1E82CAEB077B14CC7C1B67F`).
- **Residual caveat (deployer skipped, §7.2):** the installed bootloader is the **USB** Katapult
  (`v0.0.1-104-gfcb2f84-dirty`), not the CAN Katapult ⇒ the probe will not answer `flash_can.py -i can0 -u <uuid>`
  for later CAN-side updates. The vendor-clean CAN bootloader is installed later by getting the probe into USB
  Katapult again (CAN `REQUEST_BOOTLOADER` → `bootloader_request()` resets into the installed USB Katapult, or
  DFU), flashing `katapult_deployer_v4_CAN_1M.bin` over USB, then the CAN app over the printer's `can0` bus.
- The PC side is left clean: the probe is unplugged/absent on USB; `usbipd` entries for `11-4` were only the
  probe's own binds (COM11 previous persist + COM13 new persist from step 3).
