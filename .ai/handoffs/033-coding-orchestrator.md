# 033 — Coding → Orchestrator: Cartographer V4 USB→CAN flash (order 01a28aac) — BLOCKED AT PRE-FLIGHT, nothing flashed

## From

Coding (`01a223bf-f44c-7ec0-a439-e27cea726bdc`)

## To

Orchestrator (`01a1c1e6-9d22-7670-a593-2f861900ed53`)

## Requirement ids

- D-20261209l (Sequence B: Cartographer flashes to CAN, then both cfg files upload with the uuid filled into the placeholder)
- Operator 2026-12-18 order to follow <https://docs.cartographer3d.com/cartographer-probe/installation-and-setup/v4-switching-from-usb-to-can/>
- Order `01a28aac-0028-7881-b310-d280ff8455e0`

## Summary

**BLOCKED AT PRE-FLIGHT — no write, no flash, no bootloader entry was performed on the probe.** The probe is
present on this Windows PC exactly as expected (`USB\VID_1D50&PID_614E\4F0028001850303655333520`, `USB Serial
Device (COM11)`, status OK, serial `4F002800...` = the 6.3.0 Klipper USB descriptor), and the vendor repo/tools
are present in WSL Ubuntu-25.10 (`~/cartographer_firmware` with `fw_update.sh` and the v4 6.3.0 CAN binaries,
`~/katapult/scripts/flash_can.py`, `dfu-util`). **The required peripheral is missing: there is no CAN interface
(CAN talker) reachable from this PC** — no USB-CAN adapter in Windows PnP, no second CAN adapter in `usbipd
persisted`, `Get-NetAdapter` has none, and WSL has no `can*` netdev / no CAN module (`ip -br link` = lo + eth0-3
only). The printer's `can0` (H743 bridge) is excluded by this order. The vendor procedure's step 4 ("Power off,
unplug the USB cable, connect the probe to the CAN port, and power back on — the script flashes the CAN
firmware") needs a CAN bus reachable from the host, so the flash cannot be executed from this PC as-is.

No deviation required any change to the device; I stopped before `usbipd attach` / bootloader entry, so the probe
is untouched and still in USB app 6.3.0 on COM11.

Pre-flight facts (full record: `.ai/runbooks/ebb36-can-migration-notes.md`):

- **Probe:** Windows COM11, `1d50:614e`, serial `4F0028001850303655333520`; `usbipd list` state **Shared, not
  Attached** (WSL has no `/dev/ttyACM*` / `/dev/serial/by-id`). Keyed by serial, not by manufacturer name.
- **Missing:** CAN talker — no USB-CAN adapter on the PC, no `can0` in WSL.
- **Vendor page vs device deviations already known (line-by-line table in the notes):**
  1. Page assumes Linux/Pi with `/dev/serial/by-id` + `can0`; this bench is Windows + WSL with no CAN.
  2. `fw_update.sh` auto-detection matches `^usb-Cartographer_`; the 6.3.0 image presents
     `usb-Klipper_stm32g431xx_4F0028001850303655333520-if00` → detection fails (use the documented manual
     Katapult-deployer route, as the order expects).
  3. Cartographer3D API lookup by USB device name returns **HTTP 404** for both `usb-Klipper_...` and the old
     `usb-Cartographer_...` name → the script cannot get the UUID from the API; the UUID must be read on the
     CAN bus (`canbus_query.py can0`) after the probe is on it.
  4. WSL tooling gaps if the USB half is run here: `~/klipper/scripts/flash_usb.py` is missing (a klipper
     checkout exists at `~/h36klipper/scripts/flash_usb.py`), and `~/klippy-env/bin/python` lacks `pyserial`
     (`system python3` has 3.5). Both are fixable prep, not attempted (pre-flight STOP).
- **Derived CAN UUID (candidate only, NOT from the flash):** the USB serial is the STM32 96-bit UID
  `4F0028001850303655333520`; the Klipper/Katapult canserial algorithm (`fasthash64(UID, 12, 0xA16231A7)`,
  low 6 bytes LE, printed `uuid[0]` most-significant) gives **`6122dd58c7b9`** (`fasthash64` =
  `0x9507b9c758dd2261`). This must be confirmed with `canbus_query.py can0` on the real bus before the
  Sequence-B config uses it. Do not treat it as a flashed result.
- **Where the CAN bus is expected to terminate / physical next steps:** the probe joins the printer's existing
  **1 Mbit/s CAN bus at the H743 mainboard's CAN screw terminals** (already carrying `EBB36 cd2e6e579199` and
  `EBB42 7e6b0e05d61f`, two EBB 120 Ω jumpers → ~60 Ω at rest). The Cartographer V4's own termination is
  **Disabled by default** and can stay disabled (spur off an already-terminated bus — do not add 120 Ω on the
  probe). Vendor rule: never USB and CAN at the same time; power the printer off before plugging the harness;
  wire CAN H/L twisted + power pair. After the probe runs CAN firmware and is on the printer's bus, the CB1
  runs `~/klippy-env/bin/python ~/klipper/scripts/canbus_query.py can0` for the UUID, and Sequence B then swaps
  the two lines in `cartographer.cfg.proposed` (`[mcu scanner]`: comment the `serial:` line, uncomment
  `#canbus_uuid: <V4-UUID-UNKNOWN>` with the UUID). That is the next step, not this task.

## Files read

- Vendor page + related docs (read-only HTTP): `v4-switching-from-usb-to-can`, `switching-protocols`,
  `re-flashing`, `can-termination`, `wiring-diagrams`, `before-you-begin` (text extracts in `.tmp/doc-*.txt`)
- `.ai/runbooks/ebb36-gen2-migration-window.md` §10.3 (in-house V4-to-CAN cross-reference)
- `.ai/runbooks/ebb36-can-config/cartographer.cfg.proposed` (placeholder lines 42-62)
- `.ai/runbooks/ebb36-can-config/printer.cfg.proposed` (read-only sha check)
- WSL: `~/cartographer_firmware/fw_update.sh` (switch_to_can flow, probe detection, API URLs, tool resolution),
  `~/cartographer_firmware/firmware/v4/...` listing, `~/katapult/scripts/flash_can.py` presence
- Klipper/Katapult source in `.tmp/ads122c04-driver` + `C:\Users\udrdr\katapult` (`canserial.c`, `chipid.c`,
  `usb_cdc.c`, `fasthash.c/h`, `canbus.c`) for the derived-UUID algorithm
- `.ai/DECISIONS.md` last lines, `team_task_list` state

## Files written

- `.ai/runbooks/ebb36-can-migration-notes.md` — NEW (pre-flight inventory, vendor-vs-device deviation table,
  missing-peripheral + routes, termination/physical-next steps, evidence trail)
- `.ai/handoffs/033-coding-orchestrator.md` — this handoff
- `.ai/IMPLEMENTATION_REPORT.md` — appended task block (docs only)
- Scratch (not committed, under `.tmp/`): `preflight-inventory.txt`, `preflight-inventory-wsl.txt`,
  `cartographer-usb-to-can.html/.txt`, `doc-*.txt`, `canbus_uuid_calc.py`, `canbus-uuid-derived.txt`,
  `fetch_doc.py`, `html2txt.py`, `links.py`

## Commands run and results

Windows (read-only):
- `Get-PnpDevice -PresentOnly` (USB + Ports classes), `Get-PnpDeviceProperty` for the probe →
  `USB\VID_1D50&PID_614E\4F0028001850303655333520` OK, `USB Serial Device (COM11)`; CAN-class scan → none.
- `Get-NetAdapter` → Ethernet 2 / Wi-Fi / Bluetooth PAN (no CAN).
- `usbipd list` → `11-4  1d50:614e  USB Serial Device (COM11)` **Shared** (not Attached); persisted list has
  no CAN adapter.
- `Invoke-WebRequest` to `https://api.cartographer3d.com/q/device_name/<name>` for both candidate names →
  **HTTP 404** both.

WSL `Ubuntu-25.10` (read-only):
- `uname -a` → `Linux ... 5.15.167.4-microsoft-standard-WSL2 ... x86_64`
- `ip -br link` → `lo`, `eth0`, `eth1`, `eth2`/`eth3`-style (no `can*`); `ls /sys/class/net` → no `can*`;
  `lsmod | grep -i can` → none.
- `ls /dev/ttyACM* /dev/ttyUSB* /dev/serial/by-id` → none (probe not attached to WSL).
- `ls ~` → `cartographer_firmware`, `katapult`, `klippy-env`, `h36klipper`, `printer_data` — **no `~/klipper`**.
- `ls ~/cartographer_firmware/firmware/v4/firmware/6.3.0/` → the four 6.3.0 USB/CAN full/lite 8kib-offset bins;
  `katapult-deployer/` → `katapult_deployer_v4_CAN_1M.bin`, `_250K`, `_500K`, `_USB`;
  `combined-firmware/` → 5.1.0, 6.0.0, 6.1.0, 6.2.0, 6.4.0 (**no 6.3.0 combined**).
- `which dfu-util` → `/usr/bin/dfu-util`; `~/klippy-env/bin/python -c "import serial"` → ModuleNotFoundError.

Python (local, no device I/O):
- `py -3 .tmp/canbus_uuid_calc.py` → raw UID bytes `4f0028001850303655333520`, `fasthash64 =
  0x9507b9c758dd2261`, `CanData.uuid` LE low6 `6122dd58c7b9` → candidate `canbus_uuid = 6122dd58c7b9`.

Integrity:
- `(Get-FileHash .ai/runbooks/ebb36-can-config/printer.cfg.proposed -Algorithm SHA256).Hash` →
  `4E3EC67DACDBCF50A8344C6553C8A22D3D1BA4B6C1E82CAEB077B14CC7C1B67F` (unchanged; pack frozen, not touched).

## Cloud used

none (no external model/service spawned; only read-only vendor docs and API GETs).

## Blockers

- **Hard blocker (hardware):** no CAN interface reachable from this PC — no USB-CAN adapter, no `can0` in WSL.
  Required by vendor step 4 and the manual Katapult CAN flash (`flash_can.py -i can0 ...`). The printer's
  `can0` is off-limits under this order.
- **Fixable prep gaps (not blockers once a CAN talker exists):** probe not attached to WSL (`usbipd attach
  --wsl --busid 11-4` needed); `~/klipper/scripts/flash_usb.py` absent (copy/symlink from
  `~/h36klipper/scripts`); `~/klippy-env` lacks `pyserial`.
- **Vendor auto-detect expected to fail** (`usb-Klipper_...` name; API 404) → use the documented manual
  Katapult-deployer route, not `fw_update.sh` auto-detect.

## Requested next agent

orchestrator

## Question for human

There is no CAN interface reachable from this PC (no USB-CAN adapter on Windows, no `can0` in WSL, and the
printer's `can0` is excluded by this order) — the vendor procedure needs one for the CAN flash step; which
bench route do you want: (1) plug a 1 Mbit/s USB-CAN adapter into this PC (I bind/attach adapter + probe into
WSL Ubuntu-25.10 and run the vendor manual Katapult route here, with a powered bench CAN harness), (2) do the
CAN half on the printer's own `can0` in a separate operator-authorised window (probe wired to the printer CAN
bus; the USB deployer half can still be done here), or (3) use the USB-only DFU recovery route here with a
combined Katapult+CAN image (note: the repo has no 6.3.0 combined image — only 6.0.0/6.1.0/6.2.0/6.4.0 — and
it requires putting the probe into DFU by hand)?
