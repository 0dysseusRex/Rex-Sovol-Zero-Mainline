# 034 — Coding → Orchestrator: Cartographer V4 USB→CAN flash (re-examination of 033, order 01a28abb) — EXECUTED, USB-only CAN app deploy succeeded

## From

Coding (`01a223bf-f44c-7ec0-a439-e27cea726bdc`)

## To

Orchestrator (`01a1c1e6-9d22-7670-a593-2f861900ed53`)

## Requirement ids

- D-20261209l (Sequence B: flash the Cartographer V4 to CAN, then upload the two cfg files with the UUID)
- D-20261218a (flash authority with Coding)
- D-20261218b (operator correction, 2026-12-18: the probe is on USB, the utility should find it and flash CAN firmware; after that it stops showing as a USB device)
- Order `01a28abb-a08e-7ac0-b68c-2a03f85b8f81`

## Summary

**SUCCESS — the Cartographer V4 was switched from USB firmware to the 6.3.0 CAN app over USB alone, with no CAN
interface on this PC.** The probe no longer enumerates on USB. Nothing else was touched (CB1/printer/can0/EBB36/
EBB42, config pack byte-frozen).

Source verdict (separating "what the vendor page/script says" from "what the tooling can actually do"):

- **What the vendor's switch script says — it cannot finish USB-only.** `~/cartographer_firmware/fw_update.sh`
  `switch_to_can()` (line 1731) flashes the **CAN deployer** over USB: line 1844 `usb_enter_katapult "$carto"`
  then line 1846 `_run_flash_tool "$FWU_DEPLOYER" -d "$KATAPULT_DEV"`. That replaces the bootloader with the
  CAN Katapult and **erases the app**; lines 1851-1883 then require the operator to re-install the probe "in
  CAN mode" and loop until a CAN interface is up, and only then flash the CAN app over CAN
  (`perform_firmware_flash` CAN branch line 1263: `-i "$FWU_CAN_INTERFACE" -u "$uuid_hex"`).
- **What the tooling can do — the CAN app image IS deployable over USB `-d`.**
  `~/katapult/scripts/flashtool.py` (≡ `flash_can.py`): `BaseSocket._check_firmware()` (line 569) only checks
  `self._fw_path.is_file()` — no transport/image-type check. `SerialSocket` (line 861) is the `-d` transport;
  `SerialSocket.run()` (line 1038) accepts a device running Klipper (`1d50:614e`, line 88) and performs the
  1200-baud bootloader request itself (`_request_usb_bootloader`, line 962), accepts Katapult directly
  (`1d50:6177`, line 87), writes the file at the bootloader-reported `app_start_addr` (`CanFlasher.connect_btl`
  line 273 / `send_file` line 409 / `verify_file` line 459 / `finish` line 492). The vendor's own script even has
  this exact `-d` mode for a CAN-protocol file: `perform_firmware_flash` CAN branch lines 1257-1275 — no
  `canbus_uuid` + Katapult USB device → `"(No canbus_uuid in config; using serial -d mode.)"` (line 1273) →
  `_run_flash_tool "$fw_bin" -d "$KATAPULT_DEV"` (line 1274).
- ⇒ Executed the vendor Katapult USB flash with the CAN app file. **Deliberately skipped the deployer**, which
  is what leaves USB reachability alive long enough to write the app.

Image set chosen: `firmware/v4/firmware/6.3.0/CartographerV4_6.3.0_CAN_1M_full_8kib_offset.bin`
(33,888 B, sha256 `08ae4d2044462a82f407f629ecbef0378ea04faf8c0883132b443e50d37f83c6`) — 6.3.0 to match the
on-board version, **Full** (default/recommended, `fw_update.sh` lines 1067-1074; Lite only for slow hosts),
**8 KiB offset** (Katapult app start **0x08002000**, printed by the bootloader during the flash), **CAN 1M**
(printer bus is 1 Mbit/s).

Recovery route was written down BEFORE any write (runbook §7.4): (1) DFU via BT0/BOOT0 + plug USB → `0483:df11`,
`/usr/bin/dfu-util` present in WSL, recovery image in the official list
`Katapult_plus_CartographerV4_6.2.0_USB_full.bin` / `..._CAN_1M_full.bin` (the probe was DFU-flashed before,
2026-12-07); (2) the printer's `can0` (H743 USB-CAN bridge, 192.168.1.250) with `canbus_query.py can0`. Both
confirmed available before the write.

Execution (operator's PC, 2026-12-18):

1. `usbipd attach --wsl --busid 11-4 --auto-attach` → WSL saw
   `/dev/serial/by-id/usb-Klipper_stm32g431xx_4F0028001850303655333520-if00` → `/dev/ttyACM0`.
2. `python3 ~/katapult/scripts/flash_can.py -f .../CartographerV4_6.3.0_CAN_1M_full_8kib_offset.bin -d /dev/serial/by-id/usb-Klipper_stm32g431xx_4F0028001850303655333520-if00`
   → "Detected USB device running Klipper" → 1200-baud DTR touch sent; the probe re-enumerated on Windows as
   `11-4 1d50:6177` (Katapult USB bootloader), usbipd did **not** auto re-attach, the tool's 4 s reconnect wait
   timed out — **nothing written** (exit 1).
3. `usbipd bind --busid 11-4` (elevated, UAC prompt — the new `1d50:6177` instance was "Not shared") then
   `usbipd attach --wsl --busid 11-4` → WSL saw
   `/dev/serial/by-id/usb-katapult_stm32g431xx_4F0028001850303655333520-if00`.
4. `python3 ~/katapult/scripts/flash_can.py -f .../CartographerV4_6.3.0_CAN_1M_full_8kib_offset.bin -d /dev/serial/by-id/usb-katapult_stm32g431xx_4F0028001850303655333520-if00`
   → exit 0:
   ```
   Detected USB device running Katapult
   Katapult Connected
   Software Version: v0.0.1-104-gfcb2f84-dirty
   Protocol Version: 1.1.0
   Block Size: 64 bytes
   Application Start: 0x8002000
   MCU type: stm32g431xx
   Flashing '.../CartographerV4_6.3.0_CAN_1M_full_8kib_offset.bin'...
   Write complete: 17 pages
   Verifying (block count = 530)...
   Verification Complete: SHA = 1E25FA0B4FE28F6087C75C317608D7D289FE9D46
   Programming Complete
   ```
   The verified SHA1 is the SHA1 of the same file 0xFF-padded to the 64-byte block boundary (530 × 64 = 33,920
   bytes) — recomputed, matches; raw file SHA1 `9b1c6aa003f2866d1d9af1b68105b7bfd70a9415`. So the read-back
   match is real. `Application Start: 0x8002000` confirms the 8 KiB offset.

Post-flash verification (absence from USB = success signal): the probe is **gone from USB** — `usbipd list` has
no `11-4` entry, Windows PnP has no `1D50:*` / `0483:*` device present and no COM port for it, WSL has no
`/dev/serial/by-id/` and no `/dev/ttyACM*`. ⇒ the probe now runs **Cartographer V4 6.3.0 CAN 1M Full 8 KiB
offset** and no longer enumerates on USB.

**Not claimed:** the CAN UUID was not read (no CAN talker on this PC). The derived candidate is
**`6122dd58c7b9`** (fasthash64 of the STM32 96-bit UID `4F0028001850303655333520`). **Next gate:** wire the
probe to the printer's CAN bus (power off; CAN H/L + power; never USB and CAN at once; V4 termination disabled)
and on the CB1 run `~/klippy-env/bin/python ~/klipper/scripts/canbus_query.py can0` — that printed UUID goes
into `[mcu scanner] canbus_uuid:` in `cartographer.cfg.proposed` (Sequence B, two-line swap in the frozen pack;
not done here).

**Residual caveat (deployer skipped):** the installed bootloader is the **USB** Katapult
(`v0.0.1-104-gfcb2f84-dirty`), not the CAN Katapult. The probe will run on the printer CAN bus normally, but
the vendor's CAN-side update (`flash_can.py -i can0 -u <uuid>`) will not find it later (Klipper's
`bootloader_request()` resets into the installed USB Katapult, which listens on USB only). To get the
vendor-clean CAN bootloader later: put the probe into USB Katapult (CAN `REQUEST_BOOTLOADER` resets it into the
USB Katapult, then plug USB; or DFU), flash `katapult_deployer_v4_CAN_1M.bin` over USB, then the CAN app over
the printer's `can0` bus. This was a deliberate trade to meet the operator's USB-only expectation without a CAN
talker here.

## Files read

- WSL: `~/cartographer_firmware/fw_update.sh` (`switch_to_can` lines 1731-1883, `perform_firmware_flash`
  lines 1222-1285, Full/Lite choice lines 1067-1074, `KLIPPY_PY` line 81),
  `~/cartographer_firmware/firmware_list.csv` (official list ends at 6.3.0; latest combined 6.2.0),
  `~/cartographer_firmware/firmware/v4/firmware/6.3.0/*`, `~/cartographer_firmware/firmware/v4/katapult-deployer/*`,
  `~/katapult/scripts/flashtool.py` and `flash_can.py` (byte-identical), `~/katapult/src/deployer.c` (deployer is
  an app that installs the CAN Katapult bootloader), `~/katapult/src/Kconfig` (no bootloader timeout)
- `.tmp/ads122c04-driver` (klipper v0.14.0 base): `src/generic/usb_cdc.c` (1200-baud bootloader request,
  line 456), `src/generic/canserial.c` (admin commands `QUERY_UNASSIGNED` / `REQUEST_BOOTLOADER`;
  `can_process_query_unassigned` returns early when a nodeid is assigned), `src/stm32/stm32g4.c`
  (`bootloader_request`)
- Vendor docs text extracts in `.tmp/doc-*.txt`: `switching-protocols`, `re-flashing`, `updating-firmware`
- `.ai/runbooks/ebb36-can-migration-notes.md` (rewritten §7), `.ai/handoffs/033-coding-orchestrator.md`
- `.ai/runbooks/ebb36-can-config/printer.cfg.proposed` (read-only sha check)

## Files written

- `.ai/runbooks/ebb36-can-migration-notes.md` — header status updated; new §7 (7.1 what the page/script says,
  7.2 what the tooling can do, 7.3 image set, 7.4 recovery route stated BEFORE the write, 7.5 execution/result,
  post-flash state, next gate, bootloader caveat). Supersedes the §3/§4 "blocked at pre-flight" verdict.
- `.ai/handoffs/034-coding-orchestrator.md` — this handoff
- `.ai/IMPLEMENTATION_REPORT.md` — appended task block
- Scratch (not committed, under `.tmp/`): none new (used existing `.tmp/doc-*.txt`)

No code, no config, no `tools/make_proposed.py` change.

## Commands run and results

Windows (state checks + attachment):
- `usbipd list` (before): `11-4  1d50:614e  USB Serial Device (COM11)` Shared, not Attached.
- `usbipd attach --wsl --busid 11-4 --auto-attach` → attached; WSL got `/dev/serial/by-id/usb-Klipper_...-if00`
  → `/dev/ttyACM0` (note: `--auto-attach` keeps running as a loop; ended by the tool timeout).
- `Start-Process usbipd -ArgumentList 'bind','--busid','11-4' -Verb RunAs` → exit 0 after the UAC prompt
  (new `11-4  1d50:6177  USB Serial Device (COM13)` instance became Shared); `usbipd attach --wsl --busid 11-4`
  → attached; WSL got `/dev/serial/by-id/usb-katapult_stm32g431xx_4F0028001850303655333520-if00`.
- After flash: `usbipd list` → no `11-4` entry; `Get-PnpDevice -PresentOnly` → no `1D50:*` / `0483:*` device,
  no COM port for the probe.

WSL `Ubuntu-25.10` (system `python3` 3.13.7, pyserial 3.5 — so neither `~/klipper/scripts/flash_usb.py` nor the
`~/klippy-env` pyserial gap was needed; the 1200-baud bootloader request is done inside `flashtool.py`):
- `python3 ~/katapult/scripts/flash_can.py -f <klipper path> -d <usb-Klipper by-id>` → "Detected USB device
  running Klipper" → "Waiting for USB Reconnect.........timed out", exit 1, **no write**.
- `python3 ~/katapult/scripts/flash_can.py -f <katapult path> -d <usb-katapult by-id>` → exit 0, write +
  verification complete (output above).
- `sha256sum` / `sha1sum` of the image: `08ae4d2044462a82f407f629ecbef0378ea04faf8c0883132b443e50d37f83c6` /
  `9b1c6aa003f2866d1d9af1b68105b7bfd70a9415`; padded SHA1 recomputed = `1E25FA0B4FE28F6087C75C317608D7D289FE9D46`.
- `ls -la /dev/serial/by-id/` after flash → empty (no `/dev/ttyACM*`).

Integrity:
- `py -3 .ai/runbooks/ebb36-can-config/tools/verify_proposed.py` → exit 0; `printer.cfg.proposed` sha256
  `4E3EC67DACDBCF50A8344C6553C8A22D3D1BA4B6C1E82CAEB077B14CC7C1B67F` unchanged (pack frozen).

## Cloud used

none (no external model/service spawned; only read-only vendor docs already fetched).

## Blockers

- None for this task. **Next gate (not this task):** physical wiring of the probe to the printer's CAN bus and
  UUID confirmation with `canbus_query.py can0` on the CB1 (`192.168.1.250`), then the Sequence-B two-line swap
  in `cartographer.cfg.proposed` + cfg upload.
- Noted for the operator: during the work the new `1d50:6177` USB instance was "Not shared" in usbipd, so a
  one-time elevated `usbipd bind --busid 11-4` was needed (done via UAC). The probe is currently on no bus at
  all (USB or CAN) — that is the expected post-flash state.

## Requested next agent

orchestrator

## Question for human

none
