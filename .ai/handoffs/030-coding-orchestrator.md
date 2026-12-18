# Handoff 030 — Coding → Orchestrator

**Task:** `01a24f51-ba21-73a2-92b0-0766ff3ca4e2` — support + verify the V4 v6.3 FULL re-flash;
`01a24f8c` — docs-read of the V4.0 onboard-accel shape (§0.11/§0.11a);
`01a25377` — PA0 guarded-boot test (§0.12, aborted at pre-flight);
`01a253a1` — read-only forensics on the post-5V/GND-removal scanner connect failure (§0.13);
`01a253b5` — post-power-cycle confirmation: signature unchanged, no churn, klipper left running (§0.14);
`01a253be` — GND re-pin verified: scanner alive, all three MCUs loaded/configured, X-home clean in logs (§0.15),
plus the read-only CAN-emitter appendix that rides on it (§0.15.6) and the follow-up it opened (§0.15.7);
`01a253e7` — **PA0 window executed and PASSED** (§0.16): `cs_pin: scanner:PA0` configures the Cartographer and
`ACCELEROMETER_QUERY` reads a real chip.
**Authorisation:** **D-20261206j + D-20261207a + D-20261207b** (commits `c1fa94e`, `ba8ca27`), plus the ruling
**D-20261207c** (commit `7546ba8`) that `CARTOGRAPHER 6.3.0` satisfies the version gate. D-20261206j:
operator flashes via the official on-printer updater. D-20261207a: route (ii), the documented manual USB
fallback, in the operator's hands. D-20261207b: the one-line `cartographer.cfg` serial update for the renamed
node, then Phase 1. I support and verify only; I execute no part of the flash, and the only addressable device
is the V4's own by-id node.
**Status: the board is on 6.3.0 (§0.9), the accel fault REPRODUCED, and the §1.3 verdict is CLAIMED under
D-20261207c. The operator power-cycled, the machine is back on bisect stage 1 and Ready inside a clean session
(§0.10), and the `Live Printer/` snapshot has been realigned to that live state. A read-only docs pass (§0.11)
has now found the likely real fault — the scanner accel chip-select is the V3 pin `PA3`, and V4.0/V4.1 want
`PA0` — and is waiting on the lead for one guarded test; nothing has been changed on the box. The operator then
confirmed V4.0 and the PA0 window was dispatched, but it **aborted at pre-flight with zero writes** (§0.12):
the CB1 had been power-cycled by someone else and the toolhead hub wedged (`error -62`), so the by-id node was
absent and PA0 was never applied. **Not a PASS, not a FAIL — untested.** The pack has since been rebased onto the
live config (§0.12a) and the next move is a power cycle by the operator, then a fresh dispatch. That is on hold:
after the operator removed 5V/GND from the USB-C cable the scanner no longer answers identify at all (§0.13 —
**present-but-not-responding**, not absent, not a node-name mismatch; hub and bus clean this boot), so PA0 is
stood down under D-20261207j and the box is his to diagnose. After the operator's true power-cycle (D-20261207n)
the failure is **bit-for-bit the same** (§0.14 — identical normalized signature hash, 0 open failures), the chain
enumerates cleanly with zero kernel errors, and klipper is **not** churn-looping (NRestarts 0, session count flat),
so the service was left running. **Then the operator re-pinned the USB GND (5V still out) and the chain came back
completely (§0.15): scanner `103 commands CARTOGRAPHER 6.3.0`, H36 `143 commands`, main MCU 140, Moonraker ready,
zero link events, X-home visible as an error-free command burst — so PA0 is finally testable again, subject to a
fresh GO.** The read-only CAN appendix has now named the `tx_error` emitter once and for all — the **H743's own CAN
peripheral** reported through `canbus_stats mcu`, not host `can0`, which is clean and `ERROR-ACTIVE` — and recorded
**`benign-no-partner`** with a standing baseline rule (§0.15.6). Its follow-up also proved the old
`G28` → `MCU 'mcu' shutdown` pairs are **historical**: last occurrence 18:16:47, none in any of the seven sessions
since 19:25:31, so §0.15.2's clean X-home stands (§0.15.7).
**UPDATE (§0.16): the human then gave the fresh GO directly (Orchestrator rate-limited) and the PA0 window ran —
it PASSED.** One in-window snapshot, one stop, one start: `Loaded MCU 'scanner' 103 commands (CARTOGRAPHER 6.3.0)`
→ **`Configured MCU 'scanner' (1024 moves)`** (the line that never appeared on PA3), all three MCUs configured,
Moonraker `ready` in 21 s, zero error signatures, and `ACCELEROMETER_QUERY` twice returned ≈1 g on Z
(`-518.144159, 0.000000, 9806.022374` / `-666.185348, 0.000000, 9882.631924`). **The vendor pin was right; the
`cartographer-klipper` v1.2.5 `PA3` was the V3 pin and the whole fault.** The live config is now `7feaabab…`/18192 B
(scanner accel active on `PA0`, H36 accel parked verbatim); the fail-revert object
`printer.cfg.pre-pa0-20261207-2135` (stage-1 sha) is on the box, and `Live Printer/` has been refreshed because this
was a PASS. Still owed, operator's chain: `CARTOGRAPHER_CALIBRATE` → `G28 Z` → fresh mesh → `SHAPER_CALIBRATE`.
**UPDATE (§0.17–§0.18, human-directed, read-only): the macro audit found 16/16 cartographer commands live** — the
"standard macro set" for this plugin generation is Python-registered, not `[gcode_macro]`, so there was nothing to
add; the real gaps are state (`model = None`, `mode` unset ⇒ scan, eddy-era saved mesh). **Then the bed-mesh
inspection found a real defect:** the `[bed_mesh]` block was copied verbatim from the eddy, and with the V4's
`y_offset: 19.22` its `mesh_min_y: 12` lands the very first scan point at nozzle `y = −7.22` against
`position_min: −2` — `Move out of range`, `PRINT_START` dead at `Macro.cfg:251`. The macro call itself is fine
(bare `BED_MESH_CALIBRATE` reaches the scanner; no `METHOD=rapid_scan` survives). Two keys are inert for the scan
(`horizontal_move_z`, `scan_overshoot`) and `zero_reference_position 77.50,76.25` is exactly the vendor
`position_max/2` and must not be touched. **Fixed 2026-12-07 23:25 in a guarded window** — `mesh_min: 12,12` →
`12, 20` (one value; `cartographer.cfg` `683f61da…` → `22b052eb…`, snapshot `…pre-meshbounds-20261207-232514`), one
stop/one start, ready in 27 s, all three MCUs configured, and the path arithmetic from the running config now puts the
first row at nozzle `y = 0.780` with 2.78 mm of floor margin (§0.18.5–§0.18.6). The scan itself is still owed to the
operator's calibration chain, and it is the first thing that will exercise the fix.

---

## 0. Phase 0 — what was done and what is true now

### 0.1 Documentation read (from the CB1, curl, 2026-12-07)

Pages fetched: `https://docs.cartographer3d.com/cartographer-probe/firmware/updating-firmware/` and
`https://docs.cartographer3d.com/cartographer-probe/firmware/` (the firmware overview that carries the
Full-vs-Lite section). Saved at `.tmp/fwupd2.txt` and `.tmp/fwover.txt`.

What the updating page actually says:

* Update method: `cd ~/cartographer_firmware` then `./fw_update.sh` — it runs **on the printer host**, over
  USB or CAN, and it is the same script for both.
* Detection, verbatim: it detects "whether you have a V3 or V4, whether it is on USB or CAN, and flashes
  the right file", "by reading your klippy.log, by querying Moonraker, and by querying the Cartographer API."
* Menu: protocol (USB shown first) → **version, latest selected by default** → Full or Lite, "Full is the
  default (option 1)".
* Before writing it "shows which firmware it will write, from which path, and over which interface …
  If anything looks off, press N".
* After writing: "You are done … Restart Klipper and run your calibration again if the release notes ask
  for it."
* A manual fallback exists "if the script cannot find your probe but it is connected over USB and responds
  normally": first `enter_bootloader` through `flash_usb`, then wait for the Katapult by-id node, then flash
  through Katapult.

**The v6.3 version number is NOT in the docs.** The page's worked examples still say 6.2.0 (dated 2026-05-29)
— the docs text is older than the firmware repo. The version list is read from the repo, not the page, so
this is a stale-prose artefact, not a contradiction. The operator's v6.3 target is real (see 0.2).

What the firmware overview says about Full vs Lite, verbatim:

> "Full and Lite firmware behave the same, except that Lite sends fewer samples to the host to reduce its
> load. Use Lite if your host is a lower-powered board such as the one in a Creality K1 or K2, a Qidi, or a
> Raspberry Pi Zero 2, or if you see connection losses with Full. Otherwise use Full."

Recorded as a fact only: the operator chose FULL, which is the documented default and the correct choice for
a CB1 (not a low-power host). The page does not describe Lite as a fix for a firmware-activation fault.

It also defines the two image families: `..._8kib_offset.bin` is the **update** image, written **through
Katapult** (app at `0x08002000`); `combined-firmware/Katapult_plus_...` is written **only via DFU at
`0x08000000`** and must never be written through Katapult or at `0x08002000`. This matters for 0.2.

### 0.2 Updater staged on the CB1 (pre-stage action, disclosed)

`~/cartographer_firmware` did not exist. I cloned it (read-only w.r.t. this project, no Moonraker
`update_manager` entry added, so nothing auto-updates):

* head `4678981fcc5a6edb65a9074c38e12b0928a9420b`, `git describe` = **6.3.0**, dated 2026-12-04,
  `Merge pull request #11 from Cartographer3D/lis2dw-support`, working tree clean.
* `fw_update.sh` present; `v4_switch.sh` present (USB/CAN switching); `firmware_list.csv` is what populates
  the menu.

The target image the operator's selection resolves to:

| field | value |
|---|---|
| path | `~/cartographer_firmware/firmware/v4/firmware/6.3.0/` |
| USB full | `CartographerV4_6.3.0_USB_full_8kib_offset.bin` |
| size / sha256 | 34672 B / `0df98daf160483f569b3e8bb0e99c3a3321745c9eb83fc3db1b4e1e6bb9d64d3` |

The 6.3.0 directory contains exactly four images: USB full, USB lite, CAN 1M full, CAN 1M lite — all
`_8kib_offset` update images.

**Facts about the script that bear on the window** (read from the staged copy; I did not modify it):

1. Detection prefers `klippy.log` and looks for `[mcu cartographer]` **and** `[mcu scanner]`. Our log has
   `[mcu scanner]`, so detection still has a source with klipper stopped. The Moonraker and Cartographer-API
   queries will fail while klipper is down; the log path is the one that carries us.
2. It flashes by first calling `flash_usb.enter_bootloader('/dev/serial/by-id/<cartographer node>')` and then
   waiting for a `katapult` by-id node. **This requires the port to be free and a Cartographer app node to be
   present — both true right now.** It does not need a button press.
3. It calls **no** `systemctl`. It will not restart klipper; Phase 1 does that.
4. `min_plugin_version` for the 6.3.0 USB full row is `1.6.0`, and the same number applies to the 6.2.0 rows
   we are running today, so the firmware/plugin pairing is not a new mismatch. **But** the script's plugin
   check uses `pip list` in `klippy-env`, and our plugin is a git checkout symlinked into
   `klipper/klippy/extras` (v1.2.5, `cartographer3d-plugin` is NOT pip-installed). The function returns early
   when the pip package is absent, the comparison then sees no installed version, and the script will
   therefore decide the plugin is below 1.6.0 and **run `pip install --upgrade cartographer3d-plugin`
   unattended**. Expected console line: `Firmware 6.3.0 needs cartographer3d-plugin 1.6.0 or newer …`.
   Impact on attribution: the running Klipper plugin code is the symlinked git checkout, and Klipper loads
   from `klippy/extras`, so site-packages cannot quietly replace the loaded module — but `klippy-env` does
   acquire a package mid-window. I snapshotted the pre-state (`/tmp/v63-presnap/pip-freeze.txt`,
   `pip-list.txt`) and the plugin file hashes, and will diff after the flash. **Decision for you/operator,
   not for me:** accept the pip line, or have him abort (Ctrl-C) if it appears. I recommend accepting it and
   diffing — it is the documented tool doing its documented thing.
   → **DECIDED (lead, 2026-12-07): let it run.** Rationale adopted: it is the documented tool's own path, the
   loaded driver stays the symlinked checkout so attribution holds, and `/tmp/v63-presnap` is the control.
   Any diff beyond the expected `cartographer3d-plugin` addition gets reported as a finding.
5. 6.3.0 ships **no** combined-firmware (Katapult+Cartographer DFU) image; the combined images in the repo
   are older (6.2.0 row present). So a DFU recovery, if it were ever needed, lands back on an older combined
   image, not on 6.3.0. That is a recovery-scope fact for the operator, not a Phase 1 step; DFU is not in my
   scope and `1d50:606f` is never touched.

### 0.2b Transport, variant and disclosure — read out of the staged script, not inferred

* **The flash is over USB serial, not the board's network.** Line 1194 calls
  `enter_bootloader('/dev/serial/by-id/${carto}')` through klippy-env's `flash_usb`, then flashes through
  `lib/canboot/flash_can.py` (or `lib/katapult/flashtool.py`) with `-u <uuid>` against the Katapult node.
  That is the reason the port must be free, and the reason Phase 0 disabled klipper.
* The V4's own networking is only the **detection** channel: `FWU_V4_VIA` ∈ {`api_usb`, `api_uuid`,
  `moonraker`} — lookups against `https://api.cartographer3d.com/q/device_name` and `/q/uuid`, plus
  Moonraker on `127.0.0.1:7125`, plus `klippy.log`. Internet is available on the CB1; our log carries
  `[mcu scanner]`, so detection has a live source with klipper stopped.
* **FULL is the right variant on this host.** `FWU_USB_BUILD=full` is the default; `lite` is forced only when
  `/etc/os-release` contains `ID=buildroot` (K1/K2/Qidi style hosts). The CB1 is not buildroot, so the
  operator's Full selection is what gets flashed.
* Disclosure, for the record: the tool sends an anonymous usage report to
  `https://api.cartographer3d.com/report` — protocol, identifier (device name derived from the serial path),
  firmware, flavour, probe version, and baudrate on CAN. Visibility only; nothing here is posted.

### 0.3 Box state — turnkey

> **Superseded by §0.6.** This was the window state before the updater's detection dead end. The machine has
> since been returned to service on stage 1; re-entering the window is one command, on instruction.

| item | state |
|---|---|
| `klipper.service` | **disabled**, **inactive** — stopped 2026-12-07 00:08:42 box-local; `pgrep -f klippy` = **0** |
| port holders | none (`fuser` on the Cartographer node: nothing) |
| `moonraker` | **active** (the web UI is up and will show "Klippy Host not connected" — that is intentional) |
| V4 node | `usb-Cartographer_stm32g431xx_4F0028001850303655333520-if00` → `ttyACM0` (this boot) |
| H36 node | `usb-Klipper_stm32g431xx_470062000B50475531373820-if00` → `ttyACM1` (this boot) |
| boot | `up 29 minutes` at 07:14Z; both ACMs enumerated 7.5 s after boot; **no USB event since** |
| running config | `.ai`-recorded **bisect stage 1**, sha `6bc09714614cdab08b67d25f986448bec73cd7c618c2c8ac3a0b60bb9936de1f`, 18134 B |
| restore source | `printer.cfg.pre-bisect-20261206-233801`, sha `a178fc220da772d90a2c341aa67a271710dadfac3c8e2bba120fc15e5d50f05e`, 17979 B — **intact**, `[adxl345] cs_pin: scanner:PA3` + `spi_bus: spi1` active |
| revert source | `printer.cfg.bisect-stage1-20261207-001004`, same sha as the running stage-1 file (verified) |
| last known good log line | `Loaded MCU 'scanner' 102 commands (CARTOGRAPHER v4 6.2.0 / )` — the version Phase 1 must see change to 6.3.0 |

The machine is **not usable for printing until Phase 1 finishes.** That is the cost of freeing the port.

### 0.4 What the operator should see / not do

* He should see the probe detected as V4 over USB, be offered protocol → version (6.3.0) → Full, and get the
  pre-write summary with path `.../firmware/v4/firmware/6.3.0/CartographerV4_6.3.0_USB_full_8kib_offset.bin`.
* He should **not** try to restart Klipper from the UI afterwards — the service is disabled, so a UI RESTART
  will fail or race. He tells you, and Phase 1 brings it back.
* He should **not** run `v4_switch.sh` or any protocol switch. The target is USB, which is what it already is.
* Bench rule stands: **no UI RESTART while booting or during the test.**
* If the updater cannot identify the probe and offers the manual path, he should stop and tell you — not
  guess. The manual path is still his action; I will not run a flasher.

---

## 0.5 The updater's stop-condition: detection never gets a probe type

The operator ran `fw_update.sh`, it found `klippy.log`, found `[mcu scanner]`, parsed the V4 serial and chose
the USB link, then stopped at "Could not determine probe type automatically". Traced in the staged 6.3.0
script; the cause is not the Phase-0 disable.

* Type comes from exactly two places: `query_cartographer_api_v4` (line 387, URL line 393
  `https://api.cartographer3d.com/q/device_name/<name>?update=1`, success needs HTTP 200 plus a body with
  `serial_number|device_uuid|mcu_type|firmware_version`), and Moonraker via `is_v4_mcu_in_response`
  (line 508, and line 511 is `grep -qiE 'stm32g431|stm32g474'`).
* **The REST input is missing at the vendor, not on this box.** Live lookups from the CB1: four name variants
  (`usb-…-if00`, `Cartographer_…-if00`, `Cartographer_…`, bare UID) all return **404**
  `{"error":"Not found","message":"No record found with device name …"}`, and `/q/uuid/4F002800…` returns
  **404** too. The probe has no registry record, so the USB REST path cannot succeed.
* **Moonraker cannot rescue it**, on the vendor's own evidence: line 507 says "V4 CAN probes: Moonraker object
  query often reports stm32g431xx (**USB path uses REST API instead**)". Even the fallback queries the wrong
  object (line 561 hardcodes `mcu cartographer`, ours is `scanner`) and the `stm32g431` grep cannot match a
  `mcu_version` of `CARTOGRAPHER v4 6.2.0` (our log: `Loaded MCU 'scanner' 102 commands (CARTOGRAPHER
  v4 6.2.0 / )`). **Starting klipper is therefore pointless** — the lead's option (b) is refuted by code, and
  it would have cost a boot cycle.
* **No manual type selection exists**: no `getopts`, no flags, no `FWU_*` type/skip override, no prompt.
  `show_firmware_recommendation` (1297) returns with `FWU_FW_SELECTED_PATH` empty, and the flash is gated at
  1890 by `if [[ -n "${FWU_FW_SELECTED_PATH:-}" ]]`. **At that screen the tool cannot flash anything** — it
  ends at the thanks/stats prompt. Exiting writes nothing.
* Legitimate ways forward, both the operator's call: (i) get the probe into Cartographer's registry and re-run
  the same script, or (ii) the documented manual path (`enter_bootloader`, then `flash_can.py -u
  4F0028001850303655333520 -f …/CartographerV4_6.3.0_USB_full_8kib_offset.bin`, sha256 `0df98daf…`) — the
  manual route the lead already excluded; named here only as the other documented mechanism, not recommended.

State after the stop: nothing flashed, board untouched, klipper still disabled, port free, production config
untouched, stage-1 preserved — so the host can be returned to service at any time.

---

## 0.6 Machine returned to service (lead instruction, after the updater dead end)

`printer.cfg` restored from `printer.cfg.bisect-stage1-20261207-001004`; `systemctl enable --now klipper`.
Proof, session-scoped from the new `Starting Klippy` (log line 3394):

* `printer.cfg` = `6bc09714614cdab08b67d25f986448bec73cd7c618c2c8ac3a0b60bb9936de1f`, 18134 B — stage 1.
* `Loaded MCU 'scanner' 102 commands (CARTOGRAPHER v4 6.2.0 / )` → `Configured MCU 'scanner' (1024 moves)`.
* Moonraker `/printer/info` → `"state": "ready"`, `"Printer is ready"`; `is-enabled` = enabled, `is-active` =
  active, `NRestarts=0`, one klippy process.
* Bonus evidence for §0.5: the live `mcu scanner` object reports `mcu_version: "CARTOGRAPHER v4 6.2.0"` and
  `mcu_build_versions: ""` — no `stm32g431` anywhere, so line 511's grep can never match. The Moonraker route
  is dead not just by code reading but by observed data.
* Re-entering the window is one command (`systemctl disable --now klipper`) and I run it only on instruction.

---

## 0.7 Appendix — the documented manual fallback, PREPARED, NOT RUN

Only if the operator explicitly approves route (ii). **I never execute any of this**; it is his paste, his
hands. Source: the vendor's own page, section "If the script cannot find your probe but it is connected over
USB and responds normally" → "Manual update via Katapult over USB" (docs.cartographer3d.com/cartographer-probe/
firmware/updating-firmware/). The commands below are the page's, with the only change the page itself tells
you to make: "For a different release, change the folder and file name to match."

**Pre-flight (mine, before he starts — must all be true):**

* `systemctl is-enabled klipper` → `disabled`; `is-active` → `inactive`; `pgrep -c -f klippy` → `0`; no `fuser`
  holder on the node. (Today it is enabled+running, so this is my one command.)
* `ls -l /dev/serial/by-id/` shows `usb-Cartographer_stm32g431xx_4F0028001850303655333520-if00`.
* Image verified **before** flashing: `sha256sum ~/cartographer_firmware/firmware/v4/firmware/6.3.0/
  CartographerV4_6.3.0_USB_full_8kib_offset.bin` → `0df98daf160483f569b3e8bb0e99c3a3321745c9eb83fc3db1b4e1e6bb9d64d3`,
  34672 B. Any other hash ⇒ stop, do not flash.
* Backups intact, so nothing is at risk: live config stage 1 `6bc0971…`/18134 B, production
  `a178fc22…`/17979 B (`printer.cfg.pre-bisect-20261206-233801`), stage-1 copy
  `printer.cfg.bisect-stage1-20261207-001004`. Recovery of the board, if it were ever needed, is the 6.2.0
  combined image by DFU — not this procedure.
* Tools present: `~/klipper/scripts/flash_usb.py` and `~/katapult/scripts/flash_can.py` (symlink to
  `flashtool.py`, katapult head `ec59b9b`, 2026-03-20).

**Step 1 — enter bootloader (his; page's snippet, page's "Step 1 - Enter bootloader mode"):**

```
ls -l /dev/serial/by-id/
cd ~/klipper/scripts
~/klippy-env/bin/python -c 'import flash_usb as u; u.enter_bootloader("/dev/serial/by-id/usb-Cartographer_stm32g431xx_4F0028001850303655333520-if00")'
```

Expected: the command returns in about a second and the `usb-Cartographer_…` node is **gone**, replaced by a
`usb-katapult_stm32g431xx_…` node. (`flash_usb.enter_bootloader` uses the 1200-baud DTR touch; it needs the
port free, which is why klipper is stopped.) The `stm32g431xx` in that name is the page's own V4 marker.
If the katapult node does not appear: **stop**, do not retry, report — the board is in bootloader and only the
lead/operator decides the next move.

**Step 2 — flash (his; page's "V4" tab, version folder/file updated per the page's instruction):**

```
KATAPULT=$(ls /dev/serial/by-id/ 2>/dev/null | grep -i katapult | head -n 1)
cd ~/cartographer_firmware/firmware/v4/firmware/6.3.0
~/klippy-env/bin/python ~/katapult/scripts/flash_can.py -f CartographerV4_6.3.0_USB_full_8kib_offset.bin -d /dev/serial/by-id/$KATAPULT
```

Expected: a progress bar in square brackets, then `Waiting for USB Reconnect.` and a zero exit. The by-id
should come back as the `usb-Cartographer_…` node (the app firmware re-enumerates) — same name and serial as
before, because the USB device name and chip UID do not change with the firmware version.

> **Flag note — `-d`, not `-u`.** This transport is USB, so the device is addressed with `-d`. In
> `flashtool.py` the two options are different things: `-d, --device` is "Flash device to connect to (serial
> device path)", while `-u, --uuid` is "Can device uuid" and is parsed with `int(args.uuid, 16)`. Passing the
> chip UID through `-u` would take the CAN branch and fail. The vendor's manual USB section also uses `-d`.

**If Step 2 exits non-zero or reports a failure:** stop. Do not retry, do not power-cycle, do not run anything
else. The board is recoverable (it will still enumerate in katapult, and DFU recovery via an older combined
image exists for 6.2.0) but that is an operator/vendor decision, not mine. `1d50:606f` is never touched, and
the only device this procedure may address is the V4's own by-id node.

**Post-flight he can run himself (same SSH session):**

```
ls -l /dev/serial/by-id/                      # must show usb-Cartographer_stm32g431xx_4F002800…-if00
lsusb | grep -i -E '0483:df11|1d50' || echo "no DFU / no katapult-style node visible"
~/klippy-env/bin/pip list | grep -i cartographer || echo "cartographer3d-plugin not installed"
```

Success looks like: the **Cartographer application node is back** — not a `katapult` node, not `0483:df11`
(that DFU identity would mean the board is sitting in the ST bootloader, which is a stop-and-report condition),
and not `1d50:606f` (never a target here). If `pip list` shows `cartographer3d-plugin`, the earlier updater run
did pip-install it; the control is `/tmp/v63-presnap/pip-list.txt` from Phase 0. I run the full diff either way
and report anything beyond that single package.

**Post-flight (mine, Phase 1 unchanged):** `systemctl enable klipper` → single `start` → `pgrep` = 1 →
session-scoped log → confirm `CARTOGRAPHER v4 6.3.0` in `Loaded MCU 'scanner'` → `Sending MCU 'scanner'
printer configuration…` → `Configured MCU 'scanner'` → Ready. Note that this path does **not** touch the
plugin, so the pip-install caveat in §0.2 does not arise here.

## 0.8 The flash was executed (route (ii)), and it renamed the USB node

Between the restore (§0.6) and the relay of §0.7, the operator ran the manual path himself. Kernel timeline
(seconds since boot; boot ≈ 23:45 box-local, so 3016 s ≈ 00:35:16):

| t (s) | event |
|---|---|
| 3016.6 | `usb 5-1.2: USB disconnect, device number 3` |
| 3016.9 | `idVendor=1d50, idProduct=6177 … Manufacturer: katapult, SerialNumber: 4F0028001850303655333520` — **V4 in Katapult** |
| 3038.3 | disconnect |
| 3038.6 | `idProduct=614e … Manufacturer: Klipper, Product: stm32g431xx` — **back from the write, 22 s later** |
| 3060.5–3061.8 | hub re-enumeration: `usb 8-1 → 1d50:606f` (H743 mainboard, its normal identity; never a target) and both stm32g431 nodes back as `614e` |

Consequences, all observed:

* **The by-id name changed.** 6.2.0 reported `Manufacturer: Cartographer`; the new image reports
  `Manufacturer: Klipper`. Node is now
  `usb-Klipper_stm32g431xx_4F0028001850303655333520-if00` → `ttyACM0` (serial unchanged, still
  `4F0028001850303655333520`, still `1d50:614e`, `bcdDevice 1.00`).
* `cartographer.cfg` line 45 still had the old name, so the klippy session that started at 00:31 (on stage 1,
  which was fine for four minutes) could not reconnect after 3016 s:
  `mcu 'scanner': Unable to open serial port … No such file or directory` → `mcu 'scanner': Unable to connect`.
* **Klipper stopped to halt the churn**: `is-active: inactive`, `is-enabled: enabled`, 0 klippy processes,
  `NRestarts=0`. Nothing is looping and the port is free.
* **Nothing here was run by me.** No flash tool was invoked from this shell at any point; the only host actions
  in this turn were `systemctl enable --now klipper` (§0.6) and then `systemctl stop klipper` above.

**Pending a one-question answer from the lead:** authorisation for the single-line live edit
`cartographer.cfg:45` → `serial: /dev/serial/by-id/usb-Klipper_stm32g431xx_4F0028001850303655333520-if00`
(timestamped on-box backup first, no git, snapshot refresh deferred), which is the only way to read the version
string and therefore the only way to start Phase 1. **Answered: D-20261207b — GO, executed in §0.9.**

**Do not assume the image is 6.3.0 from the rename.** The manufacturer switch is consistent with the
2026-12-04 `lis2dw-support` build, but it could equally be a different image. The first `Loaded MCU 'scanner'`
line settles it: expect `CARTOGRAPHER v4 6.3.0`. Anything else ⇒ verdict "wrong image", stop and report — not a
survive/drop result.

## 0.9 Phase 1 executed — 6.3.0 confirmed, and the accel fault reproduces

Authorised by D-20261207b. Steps and raw results:

1. **Serial line updated** (`cartographer.cfg`, the only line touched): backup
   `cartographer.cfg.pre-v63-20261207-004116`, then line 45 →
   `serial: /dev/serial/by-id/usb-Klipper_stm32g431xx_4F0028001850303655333520-if00`. New sha256
   `683f61dac97b236297c8eb9efe35b16c8a32e5465ac9b261c57c10fb6508a938`. Production config restored for the
   test: `printer.cfg` = `a178fc22…`/17979 B, `[adxl345] cs_pin: scanner:PA3` + `spi_bus: spi1` active.
2. **Single guarded start** — one process, `NRestarts=0`.
3. **The firmware identifies as 6.3.0 and then the fault fires**, same shape as the 6.2.0 failures:

```
Loaded MCU 'scanner' 103 commands (CARTOGRAPHER 6.3.0 / )
...
Sending MCU 'scanner' printer configuration...
b'Got EOF when reading from device'
[ 3390.563851] usb 5-1.2: USB disconnect, device number 7
```

   The scanner node never came back: `/dev/serial/by-id/` now holds only the H36 node, `lsusb` shows only one
   `1d50:614e`. That is the known "detach without re-enumeration" signature, and the board needs a power cycle
   to return. 6.2.0 advertised **102** commands, this build advertises **103**.

4. **Gate string — flagged, then ruled sufficient.** The authorised gate required the first `Loaded MCU 'scanner'`
   line to read `CARTOGRAPHER v4 6.3.0`; it reads **`CARTOGRAPHER 6.3.0`** — the `v4` token is gone. The version
   number is right and the drop is real, but by the letter of the gate I did not declare the §1.3 verdict on my
   own authority; the lead decides whether the string is an acceptable 6.3.0 identification.
   → **Ruled (D-20261207c, commit `7546ba8`): `CARTOGRAPHER 6.3.0` satisfies the gate.** The `v4` token is a
   build-string artefact of this image, not an ambiguity about the version, so the verdict below is mine to
   claim. Recorded as ruled, not smoothed over: the mismatch was real and was escalated before the claim.
5. **Machine state now**: `printer.cfg` reverted to stage 1 (`6bc0971…`/18134 B); `cartographer.cfg` **keeps**
   the new serial (it is the only name the 6.3.0 firmware answers on); klipper **stopped** to halt the churn
   (`enabled/inactive`, 0 processes, `NRestarts=0`), because with the board absent klippy fails
   `mcu 'scanner': Unable to connect` and the unit restarts forever. A power cycle is needed before the machine
   is usable, and that is the operator's action.

**What this establishes (the verdict itself is claimed in §0.9a).** The "bad 6.2.0 flash image" hypothesis is
**refuted**: a clean 6.3.0 USB FULL image, flashed through the documented path, reproduces the identical fault at
the identical point. The fault lives in the scanner's accelerometer/SPI path, not in the image that was on the
board.

### 0.9a §1.3 verdict — CLAIMED

The gate was satisfied by D-20261207c, so the verdict is claimed formally here rather than left implied:

> **The drop reproduces on 6.3.0. The bad-image hypothesis is dead. The fault lives in the scanner's
> accelerometer/SPI config path, not in the firmware image that was on the board.**

What that closes and what it does not:

* Closed by test: the 6.2.0-vs-6.3.0 axis. A clean 6.3.0 USB FULL image, flashed through the documented path,
  fails at the identical point (EOF on `Sending MCU 'scanner' printer configuration` → USB detach, no
  re-enumeration), so re-flashing cannot be the cure and the "something went awry when flashing" theory (§0.5)
  is retired.
* Retired: the `config_spi` lever stays retired; nothing about the drop is a version-selection problem.
* Not closed: **which** part of the accel/SPI path faults. §1.4's limit stands — the drop does not name one of
  the three commands. The only live lever is the `[lis2dw]`-vs-`[adxl345]` question below, and that is the
  operator's call, not a window I can open on my own authority.
* Recorded as the state of the machine: board absent pending one operator power cycle, klipper
  `enabled/inactive`, `NRestarts=0`, stage 1 live-ready, production config intact.

**Next diagnostic lever, recorded and NOT acted on:** 6.3.0's head is the 2026-12-04 `lis2dw-support` merge and
the command count went 102 → 103, while the plugin still writes `[adxl345] cs_pin: scanner:PA3` + `spi_bus:
spi1` (the plugin's own `setup.py` still emits exactly that). If the 6.3.0 image moved the onboard accel to a
different interface, the vendor's config for it may now be a `[lis2dw]` section rather than `[adxl345]`. That is
a vendor-docs question and a config change, so it needs authorisation — it was not tested.

**If that lever is green-lit, the first move is docs-reading, not a machine window:** the vendor's own 6.3
changelog/docs and the plugin checkout searched for an actual `[lis2dw]` section, costing **zero** cycles and
zero config flips. Only if the vendor's own text names the section does it become a config question, and that
question goes to the lead before anything on the box changes.

→ **That docs-reading has since been done (§0.11): it retires this lever.** For a V4.0/V4.1 the section is not
`[lis2dw]` at all — the fault is the **chip-select pin** (`PA3` is the V3 pin; V4.0/V4.1 want `PA0` on the same
`spi1`), and the vendor documents the wrong pin as causing an endless boot loop. §0.11 holds the verdict and the
one test it would take, gated on the lead.

**Window hygiene, checked after the fact:** `/tmp/v63-presnap` pip diff = **none**, `cartographer3d-plugin` still
not pip-installed, plugin symlinks intact (`cartographer.py`, `scanner.py` → `~/cartographer-klipper`). The
manual path never touched the plugin, so nothing in this test is contaminated by a package change.

**Watch item (do not act):** because the new firmware stamps the USB manufacturer as `Klipper`, the node is
`usb-Klipper_…` instead of `usb-Cartographer_…`. The vendor updater resolves USB probes through
`api.cartographer3d.com/q/device_name/<node name>`, so a renamed node will fail its detection again next time —
which is exactly the §0.5 outcome, now with a second cause.

**Ordering note for the record:** the on-box order was flash (00:35:16) → this side's restore proof (00:31,
already committed) → lead's GO on the serial edit. The operator ran route (ii) from his own knowledge of the
docs, before the paste block was relayed. No governance breach; his hands assumed. The klipper churn that
forced the earlier stop was the unit's `Restart=always` retrying a dead by-id path, not a fault of ours.

---

## 1. Phase 1 — the guarded window (only after you tell me the flash is done)

**Budget: one power-cycle, only if the board is absent.** One guarded klipper start. No further config
flips, no second window, no calibration.

### 1.1 Sequence

> **This sequence is superseded by execution — §0.9 and §0.9a hold the results.** It was written for the
> pre-6.3.0 box: the node is now `usb-Klipper_…`, the version reads `CARTOGRAPHER 6.3.0`, and the production
> re-test is closed because the drop reproduced. What survives of it after the operator's power cycle is the
> recovery list at the end of §0.9 — one guarded start, Ready proof, snapshot — not steps 2–5 below.

1. **Identity, before touching anything**
   `ls -l /dev/serial/by-id/` → expect `usb-Cartographer_stm32g431xx_4F0028001850303655333520-if00`.
   Serial only — bus/port numbers move every boot.
   *Absent* → ask you for one operator power-cycle, re-check, and if still absent stop and report.
   *Present but named `katapult` or visible as `0483:df11`* → the board did not leave the bootloader; stop,
   report, operator decides. I do not flash.
2. **Restore production config**
   `cd ~/printer_data/config && cp -p printer.cfg.pre-bisect-20261206-233801 printer.cfg`
   then `sha256sum printer.cfg` → must read `a178fc22…` and 17979 bytes. This re-activates
   `[adxl345] cs_pin: scanner:PA3` / `spi_bus: spi1` — the exact production shape that failed 3/3.
3. **Re-enable and start, single process**
   `sudo systemctl enable klipper` → `sudo systemctl start klipper` → `pgrep -c -f klippy` must be **1**.
   Two processes ⇒ stop and investigate; that condition confounded the 23:30 boot.
4. **Session-scoped log reading only.** Take `start=$(grep -a -n "Starting Klippy" klippy.log | tail -1)`
   and work from `tail -n +$start`. Naive greps match the previous sessions' ENODEV lines and have already
   produced one false positive.
5. **Version, then the three-line test**
   * `Loaded MCU 'scanner' … (CARTOGRAPHER v4 6.3.0 / )` — **confirm the 6.3.0**, that is the whole point.
   * `Sending MCU 'scanner' printer configuration...`
   * `Configured MCU 'scanner' (1024 moves)` and `state: ready`.
6. **Ready proof**: Moonraker `curl -s http://127.0.0.1:7125/printer/info` → `"state": "ready"`; then
   `objects/query?mcu=scanner` and note `send_seq`/`receive_seq` equality and `mcu_version`.

### 1.2 If it SURVIVES (cure confirmed)

> **VOID — this branch did not occur.** The drop reproduced on 6.3.0 (§0.9a), so nothing in this branch may be
> executed: there is no cure to confirm, no production re-test, and no `SHAPER_CALIBRATE` hand-off. Kept only so
> the record shows what was planned before the result.

* Leave it running; services normal; klipper **enabled**.
* `Live Printer/` snapshot goes back to the **production** config — `a178fc22…` is again both live and
  snapshotted, so snapshot==live realignment is free. Update `manifest.tsv` (re-point the printer.cfg row)
  and `README.txt` with the 6.3.0 outcome.
* Handoff section closes the whole accel saga: the fault was the 6.2.0 flash image, the cure was 6.3.0, and
  `SHAPER_CALIBRATE` now measures the V4 rather than the H36 toolhead. Record the version transition
  (6.2.0 → 6.3.0) with both log lines as evidence.
* **Do not** run homing, mesh, `CARTOGRAPHER_CALIBRATE` or `SHAPER_CALIBRATE` — that chain is the operator's.

### 1.3 If it STILL DROPS on 6.3.0 (the fault is not the image)

* Capture immediately, before anything else: the 6.3.0 `Loaded MCU` line, the drop markers
  (`Got error -1 in write: (19)No such device`, `Got EOF when reading from device`), the kernel
  `USB disconnect` line with its bus/port, `dmesg | grep -i usb | tail`, `pgrep`, and the port's
  `over_current_count`/`disable` if the port is still present.
* Stop klipper (`systemctl stop`), revert:
  `cp printer.cfg.bisect-stage1-20261207-001004 printer.cfg` → sha `6bc097…`.
* `systemctl enable klipper`, start it, verify one process and Ready, and stop there.
* Report: v6.3 changes the hypothesis from "bad flash" to "something in the scanner's SPI/accelerometer
  path", and the recorded §14.3 limits still hold. **No further power-cycles, no further config flips** —
  the operator decides next.
* **Status of this branch: EXECUTED, minus the last step — see §0.9a.** Capture, stop and revert are done. The
  re-enable/start is deliberately not done, because the board is absent after the detach and a start would only
  churn `Restart=always`; it waits on the operator's one power cycle and is then a single guarded start.

### 1.4 Known limits of this window

* It tests one axis (firmware version) and one config (production `[adxl345]` on `scanner:PA3`). A survive
  confirms the cure; a drop does not identify which of the three commands faults — that lever is retired.
* If the updater's detection fails with klipper down, the operator's manual path is documented but is his
  action; the window then slips and I report rather than improvise.
* The pip line in 0.2 mutates `klippy-env` during the window; I will diff against `/tmp/v63-presnap` and say
  so in the result either way.

### 0.10 Recovery executed — power cycle received, machine back on stage 1 and Ready

*When:* operator power-cycled per the lead's relay; verified on the box 07:53–07:59Z. The CB1 has no RTC, so
every ordering statement below is **monotonic**, not wall-clock.

**1. Enumeration — both nodes back, neither in a bootloader:**

```
usb-Klipper_stm32g431xx_4F0028001850303655333520-if00 -> ../../ttyACM0   V4 on 6.3.0
usb-Klipper_stm32g431xx_470062000B50475531373820-if00 -> ../../ttyACM1   H36 toolhead
```

No `katapult`, no `0483:df11`, no `1d50:606f` in the toolhead chain.

**2. Config state — exactly the authorised edits, nothing else:**

| file | bytes | sha256 |
|---|---|---|
| `printer.cfg` (bisect stage 1) | 18134 | `6bc09714614cdab08b67d25f986448bec73cd7c618c2c8ac3a0b60bb9936de1f` |
| `cartographer.cfg` (new serial, line 45) | 4016 | `683f61dac97b236297c8eb9efe35b16c8a32e5465ac9b261c57c10fb6508a938` |

**3. klipper — no start command issued, and that is deliberate.** The unit is `enabled`, so the boot brought
klippy up itself at monotonic **9.84 s**; issuing a start would have required a stop first, which is exactly the
extra cycle the bench rule forbids. The end state is the one the scope asked for:

* `is-enabled` = `enabled`, `is-active` = `active`, **one** klippy process (PID 514), `NRestarts=0`, `MainPID`
  unchanged across every check.
* Moonraker: `{"state": "ready", "state_message": "Printer is ready"}`; toolhead position `[0, 0, 0, 0]`, no
  axes homed.

**4. Version + configuration proof** (current printer session, klippy log from line 28010):

```
Loaded MCU 'mcu' 140 commands
Loaded MCU 'scanner' 103 commands (CARTOGRAPHER 6.3.0 / )     <- 6.2.0 read 102
Loaded MCU 'extruder_mcu' 143 commands
Sending MCU 'mcu' printer configuration...
Sending MCU 'scanner' printer configuration...
Sending MCU 'extruder_mcu' printer configuration...
Configured MCU 'mcu' (1024 moves)
Configured MCU 'scanner' (1024 moves)
Configured MCU 'extruder_mcu' (2048 moves)
```

The scanner is live, not merely connected: `mcu_version` = `CARTOGRAPHER v4 6.3.0`, internal `freq ≈ 169 999 676`,
`coil_temp 26.5 C`, counters advancing, `print_time` frozen at 11.169 with no motion queued.

**Command count correction:** the scope's step 3 expected `102 commands`; the board reports **103**. The count is
a property of the **firmware image**, not of the config (6.2.0 = 102, 6.3.0 = 103 — measured in Phase 1 and
again now), so 103 is the correct 6.3.0 number and not a deviation. Flagged rather than smoothed.

**5. Boot-time churn, recorded honestly — it is NOT the accel fault.** The boot was not quiet: the hub brought
the toolhead chain up at monotonic 63 s and re-enumerated it at 77 s, so klippy's first two printer sessions lost
MCUs (`Failed automated reset of MCU 'scanner'` in `moonraker.log`; klippy logged `Restarting printer` at 63.5 s
and 78.3 s) before the third session came up at **78.3 s**. Since then: no kernel USB event, no EOF, no shutdown,
no `Unable to open`, `NRestarts` still 0 — **≈ 370 s quiet** at capture, Moonraker `ready` throughout. The
distinction matters: the accel fault never re-enumerates at all (the device is gone until a power cycle), and
stage 1 carries no scanner SPI/accel section, so this boot had nothing to trip it.

**6. Snapshot realigned — `Live Printer/` (snapshot only, never committed to git).** `printer.cfg`
(18134 / `6bc09714…`) and `cartographer.cfg` (4016 / `683f61da…`, new `usb-Klipper_…` serial on line 45)
refreshed from the box; `manifest.tsv` rewritten (duplicate `cartographer.cfg` row deduped); `README.txt` header
sha updated plus a new closing block covering the flash verdict, the node rename, the refined bisect outcome, the
live state and the boot-churn caveat.

**Verdict:** machine is back on the accepted stage-1 configuration, Ready on 6.3.0, the cure still unknown and
parked with the operator (lis2dw docs-reading first). Nothing else was run.

### 0.11 Docs-read: the correct onboard-accel shape is `cs_pin: scanner:PA0` — our PA3 is the V3 pin

Task `01a24f8c`, read-only (docs fetches + SSH reads; **no board writes, no restarts, no power cycles** — the
printer stayed `ready` on stage 1 throughout). Appended to 030 rather than a new 031: it is the same live thread
and the same saga, and §0.9a's "next lever" line is what this answers.

**Sources actually read (not recalled):**

| source | what it says |
|---|---|
| `docs.cartographer3d.com/cartographer-probe/installation-and-setup/software-configuration/klipper-setup/` (current plugin) | version-keyed accelerometer table, quoted verbatim below |
| `docs.cartographer3d.com/legacy/scanner-plugin/klipper-configuration/` (**our** plugin generation, last updated 2024-12-11) | one block for "adxl345 based probes" and one for "lis2dw based probes", **both at `scanner:PA3` / `spi1`** |
| `docs.cartographer3d.com/cartographer-probe/which-version/` | V1–V4 generation chart; "V4 and newer"; legacy pages marked superseded |
| `~/cartographer-klipper` (`d8fbed7`, v1.2.5) `scripts/setup.py:480-499` | writes `[adxl345] cs_pin: scanner:PA3 / spi_bus: spi1` unconditionally; `git log -S "PA0"` = **no commit has ever touched PA0** |
| `~/cartographer_firmware` (6.3.0) `firmware_list.csv` | firmware is keyed to `probe_version=v4` only — **the vendor does not ship separate images per V4 sub-revision** |
| `~/cartographer_firmware/firmware/v4/firmware/{6.2.0,6.3.0}/*_USB_full_*.bin` | binaries carry no recoverable command/accel strings, so the images cannot be diffed for sensor support (checked with a printable-run extractor, 0 accel/spi hits in both) |

**The vendor's current table, verbatim:**

> **Danger — The wrong cs_pin causes an endless boot loop. Use only the block for your probe version.**
> Cartographer V3 (ADXL345): `[adxl345] cs_pin: cartographer:PA3 spi_bus: spi1`
> Cartographer V4.0 and V4.1 (ADXL345): `[adxl345] cs_pin: cartographer:PA0 spi_bus: spi1`
> Cartographer V4.2 (LIS2DW, requires firmware 6.3.0): `[lis2dw] i2c_mcu: cartographer i2c_bus: i2c1_PA13_PA14 i2c_address: 25`

(`cartographer:` there is their `[mcu cartographer]` prefix; our MCU is `[mcu scanner]`, so the same pin is
`scanner:PA0`.)

**What we are actually running** (production config line 71-72, still on the box as
`printer.cfg.pre-bisect-20261206-233801`):

```
[adxl345]
cs_pin: scanner:PA3        <- the V3 pin
spi_bus: spi1
```

So the shape the whole saga has been testing is the **Cartographer V3 block applied to a V4** board — and the
vendor documents that exact mistake as causing an **endless boot loop**. That also disposes of the comment I
wrote into that file on 2026-12-04 ("V4 onboard LIS2DW ... SPI1 with PA3"): it is wrong on both counts for a V4.0
— the sensor in the V4.0/V4.1 block is an ADXL345, and the pin is PA0. My LIS2DW guess came from the 6.3.0 merge
title, not from the vendor's revision table, and it should not be repeated as fact.

**Answers:**

1. **Correct config for a V4.0 on 6.3.0 USB FULL:** `[adxl345]` with `cs_pin: scanner:PA0` and `spi_bus: spi1`;
   `[resonance_tester] accel_chip: adxl345` is already right in `shaketune.cfg` and needs no change. **Not**
   `[lis2dw]` — that block is V4.2-only *and* is I2C (`i2c_mcu: scanner`, `i2c_bus: i2c1_PA13_PA14`,
   `i2c_address: 25`). **Not PA3** — that is the V3 pin.
2. **PA3/spi1 does not match V4.0 hardware.** spi1 is still the right bus; the chip-select pin is not. Nothing in
   the firmware suggests the sensor *moved* in 6.3.0 — 6.3.0 added the V4.2 LIS2DW variant, it did not re-pin
   V4.0/V4.1.
3. **Correlation with the fault — this is the first hypothesis that explains every observation:**
   * the drop happens exactly at `Sending MCU 'scanner' printer configuration...`, i.e. where `config_spi` and
     `config_adxl345` are first transmitted — the only thing stage 1 removes;
   * it is identical on 6.2.0 and 6.3.0, which a *config* fault predicts and a firmware bug does not;
   * it ends with a USB detach that never re-enumerates, i.e. the MCU-side hang the vendor calls an endless boot
     loop, and only a power cycle clears it;
   * stage 1 boots clean forever because no CS pin is ever driven.
   **Caveat, stated plainly:** the vendor documents *that* the wrong pin boot-loops; they do not document the
   mechanism, and I have not measured PA0. "The documented mistake matches our symptom" is a strong inference,
   not a proof — the proof is the one test below.
4. **Root cause of the installer path:** `cartographer-klipper` v1.2.5 `setup.py` hard-codes the V3 pin, and the
   2024 legacy docs repeat it for both chip variants. Any V4.0/V4.1 user who runs that installer gets PA3. This
   is the repro worth having internally; it stays internal per D-20261206i, nothing posted.

**ONE recommended next step (needs the lead's go — it implies a boot, and possibly a power cycle):**

Change exactly two lines of the production accel block — `cs_pin: scanner:PA3` → `cs_pin: scanner:PA0`, keep
`[adxl345]` and `spi_bus: spi1` — restore the production `printer.cfg` (byte-check `a178fc22…`), and run **one**
guarded start.

**Explicit go/no-go gate:**

* **GO only if** (a) the lead authorises one guarded config test, and (b) the operator re-confirms the probe is
  **V4.0 or V4.1** and not V4.2. If he says V4.2, the shape changes completely to the `[lis2dw]`/I²C block and
  the PA0 test must not be run.
* **Success =** `Loaded MCU 'scanner'` → `Sending MCU 'scanner' printer configuration...` → **no EOF** →
  `Configured MCU 'scanner'` → `ready`. That would close the saga: the fault was never the flash and never the
  firmware version.
* **Stop rules / no-go:** any detach ⇒ capture, revert to stage 1, stop, operator power cycle, **no retry**.
  Budget is one start and at most one power cycle — the same envelope as before.
* Not in this step: `CARTOGRAPHER_CALIBRATE`, homing, mesh, `SHAPER_CALIBRATE` — those stay the operator's chain
  after a clean boot.

**Not done, deliberately:** no config edit, no restart, no flash, no live-box write, no lis2dw test, no vendor
contact.

### 0.11a Follow-up: 6.3.0 release contents, the merge, and the plugin's `[lis2dw]` handling

Added after the lead's brief asked specifically for the 6.3.0 release notes / `lis2dw-support` merge contents /
plugin handling, and fixed the identity as **V4.0** (not "V4 generically"). Still read-only: SSH reads, the PyPI
sdist, and docs fetches; the printer stayed `ready`.

**6.3.0 has no changelog, and its own artefacts say nothing about the accelerometer.** The repo ships no
CHANGELOG/release file (`ls`: `firmware/ firmware_list.csv fw_update.sh resources/ v4_switch.sh`), and the release
commit body is literally `6.3.0 Initial Push` (`38830da`, 2026-12-03). The `lis2dw-support` branch is a **single
commit**, and its merge (`4678981`, 2026-12-04) changes **5 files, 4 insertions**: four new binaries
(`CAN_1M_full/lite` 33888 B, `USB_full/lite` 34672 B) plus four `firmware_list.csv` rows. Nothing removed, no
config schema, no pin table. So the only place the vendor says "LIS2DW needs 6.3.0" is the **docs**, and that
statement is scoped to **V4.2**.

**Plugin `[lis2dw]` handling: none exists.** In `cartographer-klipper` v1.2.5 (`d8fbed7`) `lis2dw` appears at
exactly one place — `scripts/setup.py:25`, the list of section headers it *comments out* when rewriting config.
It never writes a `[lis2dw]` block; `setup.py:480-499` writes `[adxl345] cs_pin: scanner:PA3 spi_bus: spi1`
unconditionally, and `grep -r PA0` over the whole repo returns nothing, on any revision or branch.

**The current plugin doesn't touch the accelerometer either.** `cartographer3d-plugin` 1.11.0 (PyPI sdist,
downloaded read-only) contains **no** `adxl345`, `lis2dw`, `cs_pin`, `accel` or `resonance` string anywhere in the
package. So neither plugin generation owns the pin — it is documentation-only, which is exactly how the V3 pin can
survive inside an installer for years.

**Host side confirms both shapes are structurally legal** (`~/klipper/klippy/extras/`): `lis2dw.py` emits
`config_lis2dw` + `query_lis2dw` and accepts **SPI** (`cs_pin`) *or* **I²C** (`i2c_mcu`/`i2c_bus`/`i2c_address`);
`adxl345.py` builds its bus with `MCU_SPI_from_config` (i.e. `cs_pin` + `spi_bus`). `[lis2dw]` over SPI is valid
Klipper — it is simply not what a V4.0 board carries.

**Answers in the brief's numbering**

1. **V4.0 @ 6.3.0 USB FULL:** `[adxl345]`, `cs_pin: scanner:PA0`, `spi_bus: spi1` — section name unchanged, bus
   unchanged, **pin changed**; `[resonance_tester] accel_chip: adxl345` unchanged. PA3/spi1 is **not** right for a
   V4.0; PA3 is the V3 pin per the vendor's own table. (No separate "input shaper" page exists on the current
   docs site — the accel block lives on the `klipper-setup` page — and the only input-shaper block that mentions
   `scanner:PA3` is the superseded 2024 legacy scanner-plugin page.)
2. **Did 6.3 move/rename it?** No. 6.3.0 added the V4.2 LIS2DW path and changed nothing about the V4.0/V4.1 ADXL
   interface. Our shape is therefore not "made wrong by 6.3" — it was equally wrong on 6.2.0, which is precisely
   why the drop reproduced identically. And it is **not merely stale but actively fault-inducing**: the vendor
   documents the wrong `cs_pin` as causing an **endless boot loop**, which is the failure class we observe (hard
   MCU hang at the first accel config send, no re-enumeration, power-cycle-only recovery).
3. **Correlation verdict:** switching to PA0 is the leading explanation and is expected to avoid the drop —
   (i) the only difference between the clean stage-1 shape and the failing production shape is the accel/SPI
   config, (ii) the failure is firmware-version-independent, (iii) the vendor ties this exact config to this exact
   failure. The competing hypothesis — *the firmware crashes on any ADXL init on this MCU* — is **not** excluded by
   the evidence so far. PA0 is the experiment that separates them: **clean on PA0 ⇒ the pin was the fault;
   identical drop on PA0 ⇒ the fault is in the firmware's ADXL init path**, and the next documented shape to try is
   the V4.2 `[lis2dw]` block (which 6.3.0 now supports). One boot each, neither authorised.

---

## Artifacts

* Local: `.tmp/fwupd.html|txt`, `.tmp/fwupd2.txt`, `.tmp/fwover.html|txt`, run scripts `.tmp/n1.sh`–`.tmp/n22.out`,
  recovery scripts `.tmp/n65.sh`–`.tmp/n73.out`, `.tmp/snap_live.py` + `.tmp/snap-now.out`, `.tmp/msg-032.txt`.
* On box: `~/cartographer_firmware` (6.3.0), `/tmp/v63-presnap/{pip-freeze,pip-list}.txt`,
  `~/printer_data/config/printer.cfg.bisect-stage1-20261207-001004`.
* Updater image identity: `0df98daf160483f569b3e8bb0e99c3a3321745c9eb83fc3db1b4e1e6bb9d64d3`.

**Update: the power-cycle report arrived and the recovery has been executed — §0.10.** The list below is the
scope as it was pre-agreed, kept so the record shows the plan matched the doing. I hold the scope exactly:

1. `ls -l /dev/serial/by-id/` → `usb-Klipper_stm32g431xx_4F0028001850303655333520-if00` present (serial only;
   bus/port move every boot). Absent or `katapult`/`0483:df11` ⇒ stop and report.
2. **One** `systemctl start klipper` (`enabled` already set). No enable/disable, no config flips.
3. `pgrep -c -f klippy` = 1, `NRestarts` stays 0, session-scoped log from the new `Starting Klippy` →
   `Loaded MCU 'scanner' … (CARTOGRAPHER 6.3.0 / )` → `Sending MCU 'scanner' printer configuration…` →
   stage-1 stable with Moonraker `"state": "ready"`.
4. Refresh `Live Printer/` to **stage-1-live + the new `usb-Klipper_…` serial line** so the record matches the
   box again (snapshot only — never committed to git).
5. Report, then stop: no production re-test, no calibration, no bisect, nothing else.

---

## §0.12 PA0 window: ABORTED AT PRE-FLIGHT — hub dead, PA0 never applied

**Task:** `01a25377` (D-20261207e/f, V4.0 confirmed by the operator as "V4.0 test").
**Shape attempted:** exactly the PA0 branch of `.tmp/queued-pa0.md` — fail-closed pre-flight, work-on-a-copy,
two-hunk diff (restore production accel block with `cs_pin: scanner:PA0`, keep `[adxl345]` + `spi_bus: spi1`,
fold in the queued comment correction), then stop-once → apply → diff-verify → ONE start.
**Outcome:** the pre-flight **fail-closed gate fired at step 1** (`ls /dev/serial/by-id/` → *No such file or
directory*) and the script exited **before any write**. The window never opened. **PA0 is still untested.**

### Verdict split

| Axis | Verdict |
|---|---|
| PA0 hypothesis | **NOT TESTED.** Neither PASS nor FAIL — no boot occurred with PA0 in the file. |
| This window | **ABORTED AT PRE-FLIGHT** (fail-closed), zero writes, zero klipper actions. |
| Stage-1 shape | Still clean: it configured **all three MCUs, scanner included**, on this very boot (see below). |
| Tonight's fault | **Hub / H36 link side**, on the CB1's QinHeng hub — not the accel path, not a PA0 result. |

### Deviations from the brief's assumed starting state (recorded, not smoothed)

The brief described "Ready on stage-1, PID 514, untouched". At GO the box was already **not** in that state:

1. **The CB1 had been power-cycled by someone else** — `uptime` 292 s, kernel session start at monotonic
   9.66 s, klippy `PID 518` (not 514). Nothing in this handoff asked for or performed that cycle.
2. **Live `printer.cfg` had changed** to `0698cdc0820c8f360fb3ce65345f063af99d221b7cb3002dfbfae98c3e5ccfd3`
   / 18138 B (mtime 12-07 13:10:46 local). The only diff against the stage-1 backup `6bc09714…`/18134 B is
   `run_current: 3` → `2.5` on `[stepper_x]` and `[stepper_y]` — **an operator edit, not mine.** The accel
   block is still parked (`#cs_pin: scanner:PA3`, `#spi_bus: spi1`).
3. **The toolhead chain is gone.** `ttyACM0`/`ttyACM1` enumerated at 7.41/7.42 s, then **both disconnected at
   33.70/33.71 s**; the QinHeng hub `usb 5-1` wedged with *device descriptor read/all, error -62*,
   *hub_ext_port_status failed (err = -62)*, *Failed to suspend device, error -62* over 33.9–35.3 s and **never
   re-enumerated** (~6 min later `/dev/serial` still absent). Moonraker:
   `{"state":"shutdown","state_message":"Lost communication with MCU 'extruder_mcu'…"}`.

### Bonus evidence from that boot (worth keeping)

Before the hub died, stage 1 had already finished the scanner handshake cleanly:

```
Loaded MCU 'scanner' 103 commands (CARTOGRAPHER 6.3.0 / )
Sending MCU 'scanner' printer configuration...
Configured MCU 'scanner' (1024 moves)
```

then EOF ×2 and shutdown on `extruder_mcu` when the hub went away. This re-confirms (a) the stage-1 accel-free
shape is clean, (b) 103 commands is the 6.3.0 image property (not config), and (c) **tonight's failure is
hub/H36-side**, unrelated to PA0.

### Fail-path revert-target correction (carry forward)

The brief's FAIL branch says "revert live to stage-1 `6bc09714…`". That target is now **stale**: reverting to it
would silently discard the operator's `run_current: 3 → 2.5` change. **The correct revert target is the
then-current live config** (`0698cdc0…`/18138 B at abort time, or whatever it is if the operator edits again),
snapshotted immediately before the apply. `6bc09714…` is the reference for *what the accel block should look
like*, not for a whole-file restore.

### Writes and state

* **No write occurred.** Verified: no `printer.cfg.pre-pa0-*` backup, no `printer.cfg.pa0-work`, production
  source `a178fc22…`/17979 B intact, live file untouched at `0698cdc0…`.
* **No klipper action occurred** — no start, no stop, no restart, no enable/disable. `NRestarts` untouched.
* **`Live Printer/` deliberately NOT updated** — per the brief it moves only on PASS. It stays on stage-1
  (`config/printer.cfg` `6bc09714…`), which is now *behind* the box by the operator's `run_current` edit; that
  drift is expected and is recorded here rather than papered over.
* **PA0 files:** `.tmp/queued-pa0.md` (pack, unchanged), `.tmp/p1.sh` (pre-flight, exited at the gate),
  `.tmp/p1.out`, `.tmp/p2.sh`/`p2.out`/`p2b.out`, `.tmp/p3.sh`/`p3.out` (hub forensics).

### Needed next action

**Operator power-cycles the CB1 / re-seats the toolhead hub** (the same recovery class as §0.10). Only after
`/dev/serial/by-id/usb-Klipper_stm32g431xx_4F0028001850303655333520-if00` is back **and** stage 1 is Ready may
the PA0 window be re-dispatched — still **one stop, one start**, with the revert target corrected as above.
No retry was made and none will be made without a fresh GO.

---

## §0.12a Pack rebased onto the live config (D-20261207h) — forward path, not just the revert path

The lead accepted the abort (D-20261207h, `a383123`) and ruled that the pack must be **revised first, then
re-dispatched as a new task after recovery** — both, in that order — because the live-config drift **breaks the
forward path too, not only the fail path**:

* **The test must not be built from `a178fc22…`.** That production backup **predates** the operator's live
  `run_current: 3 → 2.5` on `[stepper_x]`/`[stepper_y]`. A wholesale `a178fc22` restore to "get the enabled
  accel block back" would silently **clobber his motor tuning** — a worse outcome than the stale revert target
  already recorded above.
* Therefore the base is **whatever `printer.cfg` is live at re-dispatch time**, re-hashed at pre-flight (any
  further operator edit invalidates the known shas), and the only change made is the accel block itself:
  uncomment + `cs_pin: scanner:PA0`, `spi_bus: spi1`, corrected comment, with `[adxl345]` kept.
* The fail-revert object is now taken **inside the window** (`cp printer.cfg printer.cfg.pre-pa0-<stamp>` as the
  first write) and that snapshot is what a failure restores. `a178fc22…`/`6bc09714…` are demoted to **references
  for what the accel block should contain**, never whole-file restore targets. This is written into the pack's
  §2/§4 so the reasoning survives any re-dispatch.

Pack revised in scratch only (`.tmp/queued-pa0.md`, untracked — never `git add .tmp/`), zero box writes, so it is
byte-ready the moment the chain is back. The pack now carries a **fail-closed builder** rather than a hand-edit
instruction: `.tmp/p400_apply.py <base> <out>` replaces only the `[adxl345]` block, asserts the result is exactly
one hunk, and **refuses** (exit 2, nothing written) on: no or duplicate `[adxl345]`, no or duplicate
`cs_pin: scanner:PA?`, wrong pin namespace, real content inside the block, CRLF line endings, or a file that
already carries the target block. Tested 2026-12-07 against a synthetic parked base (one hunk, 456 → 898 B) plus
the refusal matrix in `.tmp/p401_tests.py` (5/5 as specified: `two_cs`, `junk_between`, `wrong_ns`,
`no_section` all refuse; a hand-built junk-inside case was caught after the first pass missed it — the check now
scans every line inside the replaced range). Re-dispatch gate, all three in order: (1) operator power-cycles /
re-seats the hub **and both** toolhead nodes return — `usb-Klipper_stm32g431xx_4F002800…` **and** the H36
`extruder_mcu` node, the whole chain, not just the scanner; (2) stage-1 Ready re-proven on that healthy chain;
(3) the lead's fresh GO on a new task. Nothing on the box is touched until then.

### Cross-thread note (docs only, no investigation): this is the second toolhead-link drop

The §0.12 wedge is now the **second** toolhead-link-drop data point, after the `13:22:57` push event (§0.10 era:
USB bus detach at `usb 8-1.4`, machine idle). Tonight's is on the **other** side of the same link — the CB1's
QinHeng hub `usb 5-1` wedging at boot with `error -62`, both ACM ports gone and never re-enumerating. Same
physical chain (CB1 USB → hub → V4 + H36). The **parked X-crash AH1 / USB-path thread** should be read with this
in mind: boot-time hub flakiness and in-print drops may share a root (hub, cable, or power), which is a plausible
common cause for both the 13:22:57 detach and tonight's wedge. **Recorded as a hypothesis only** — no
investigation was opened, no test run, and this does not change the PA0 plan (the accel hypothesis is unaffected
either way; a healthy chain is a precondition of the test, not evidence about it).

---

## §0.13 READ-ONLY forensics: scanner "unable to connect" after the 5V/GND removal (task `01a253a1`)

**Read-only. Zero writes, zero restarts, zero config edits; the machine was left exactly as found** (only
`ls`/`cat`/`stat`/`dmesg`/`journalctl`/`udevadm info`/`curl` GET/`grep`/`sed` were run, and `klippy.log` was only
read).

### Classification (one paragraph)

**PRESENT-but-not-responding.** The scanner is on the USB bus, its node exists, Klipper opens it without error,
and the MCU never answers the identify handshake — **18 × `Timeout on connect`** (17–18 × `Wait for
identify_response`) per boot, then the 90-second deadline raises `Unable to connect`. It is **not absent** (no
`ENOENT`: the log's 76 `Unable to open serial port … Errno 2` lines are all from the earlier no-node window,
before the aborted PA0 pre-flight, and **zero** appear in any session after 19:53) and **not a node-name mismatch**
(the configured serial is character-for-character the existing by-id symlink). The hub and the whole bus are **clean this boot**:
no `error -62`, no `hub_ext_port_status`, no over-current, no descriptor-read errors, no disconnect of `4-1`,
`4-1.2` or `4-1.4`. The failure is inside the scanner's data/application path, not in bus presence — and it
appeared in the same window as the cable modification (last healthy session loaded+configured the scanner; the
next boot could not identify it at all).

### 1. dmesg since this boot — hub enumeration, errors, ordering

* No RTC on the CB1: `dmesg -T`, `journalctl` and `/proc` wall stamps differ by up to ~1 min after the NTP step
  (`btime` 1796698734; session monotonic 14.9/310/395). Ordering below is by **monotonic/log line**, not wall time.
* Chain enumerates once, cleanly: `4-1` QinHeng hub (`1a86:8091`, 4 ports, OHCI, 12 M), then `4-1.2`
  `1d50:614e` scanner → `cdc_acm 4-1.2:1.0 → ttyACM0` and `4-1.4` `1d50:614e` H36 → `ttyACM1`; both ACM ports
  registered ~7 s apart, both still present at capture time.
* Error-class counts for the whole boot (journal **and** dmesg): `error -62` = **0**, `hub_ext_port_status` =
  **0**, over-current = **0**, `device descriptor read` errors = **0**, toolhead-chain disconnect = **0**.
* The only USB disconnect this boot is **not** the toolhead: `7-1` (the H743, `1d50:606f`, `stm32h743`) drops at
  20:04:03 and re-enumerates at 20:04:04 — the same second as the 20:04:02 Moonraker config upload/klipper
  restart. Bus 4 (toolhead) is unaffected. Note the hub's bus number changed since §0.12 (was `usb 5-1`, now
  `usb 4-1`) — bus numbering is not stable across reboots.

### 2. `lsusb -t` — hub and devices

```
4-1  QinHeng (1a86:8091)  4 ports, 12M
 4-1.2  1d50:614e  cdc_acm
 4-1.4  1d50:614e  cdc_acm
```
The QinHeng hub is **present**; under it are exactly **two** `1d50:614e` devices (scanner + H36); no device is in
a configure loop (`lsusb` returns both with manufacturer `Klipper` and full descriptors). udev confirms identity:
`DEVPATH=…/usb4/4-1/4-1.2/4-1.2:1.0/tty/ttyACM0`, `ID_SERIAL=Klipper_stm32g431xx_4F0028001850303655333520`.

### 3. `/dev/serial/by-id`

Both nodes exist and resolve to live devices: `usb-Klipper_stm32g431xx_470062000B50475531373820-if00 → ttyACM1`
(H36) and `usb-Klipper_stm32g431xx_4F0028001850303655333520-if00 → ttyACM0` (scanner). `cartographer.cfg:42-45`
carries that scanner string verbatim. (Observation: `ttyACM0`'s node mtime moved to 20:06 during the failing
window while `ttyACM1` kept its boot stamp; identity and `DEVPATH` are unchanged and there is no kernel event, so
this is an access/udev artifact, not a re-enumeration.)

### 4. klippy.log — THE discriminator

```
mcu 'scanner': Starting serial connect
mcu 'scanner': Wait for identify_response   (×18)
mcu 'scanner': Timeout on connect           (×18)
serialhdl.error: mcu 'scanner': Unable to connect / No communication with MCU
```

`serialhdl.connect_uart()` opens the port (a failure logs `Unable to open serial port: <err>` and retries every
5 s), and `connect_uart` raises `Unable to connect` only when the 90 s deadline expires. **`Unable to open serial
port` count in every session from 19:53 onward = 0**, so the node exists, opens, and the write goes out — the
device simply never answers. The 76 `Errno 2` occurrences in the log all sit before the 19:53 boot and belong to
the earlier missing-node window.

### 5. Moonraker

`{"state":"error","state_message":"mcu 'scanner': Unable to connect … Error configuring printer"}`, process_id
516. Config was aborted at the scanner, so the MCUs actually *Loaded* this session are only `mcu` (the H743,
140 commands, `v0.13.0-579-g6416d3e2`); `scanner` never loaded and `extruder_mcu` was never attempted (the object
list still shows `mcu scanner`/`mcu extruder_mcu` because that is the config's object registry, not a connect
proof).

### 6. H36 link side (ground-loop thread)

Kernel-clean this boot: `4-1.4` enumerated, `0` × `-62`, `0` × EOF, no disconnect, node present. But **klippy
never reached it** this session (0 attempts). The positive evidence is one boot earlier: the **19:25 session
loaded AND configured both toolhead MCUs** (`Loaded MCU 'scanner' 103 commands (CARTOGRAPHER 6.3.0 / )`, plus
`extruder_mcu`) with **0** connect timeouts and **0** EOF — i.e. the H36 path and the scanner's USB link both
worked ~28 min before the change, and the config (sha `0698cdc0…`, 18138 B, stage 1 with the **H36 accel active**
on `extruder_mcu:PA4`) is byte-identical to now.

### Session timeline (monotonic-ordered)

| # | Session (wall, unreliable) | MCUs loaded | connect timeouts | EOF | verdict |
|---|---|---|---|---|---|
| 1 | 18:16:47 | mcu, scanner, extruder_mcu | 0 | 2 | the recorded accel fault (EOF at config send) |
| 2 | 19:25:31 | mcu, scanner, extruder_mcu | **0** | **0** | scanner + H36 both connect — last healthy |
| 3 | 19:53:41 | mcu only | 18 | 0 | scanner dead at identify |
| 4 | 19:58:12 (current boot, mono 14.9) | mcu only | 18 | 0 | scanner dead at identify |
| 5 | 20:04:04 | — | 0 | 0 | killed by the next config upload |
| 6 | 20:05:29 (current session) | mcu only | 18 | 0 | **scanner dead; `Error configuring printer`** |

Two Moonraker config uploads (20:04:02, 20:05:28) each restarted klippy; `printer.cfg` sha is unchanged
(`0698cdc0820c8f360fb3ce65345f063af99d221b7cb3002dfbfae98c3e5ccfd3`, 18138 B), so the uploads carried identical
content — no config variable moved between the healthy and the dead sessions.

### What this implies about the 5V/GND removal (facts only)

* The scanner **still gets VBUS and still runs its USB stack**: it enumerates as `1d50:614e` with the right
  serial and full descriptors, and the ACM interface binds. Removing 5V+GND from the USB-C cable therefore did
  **not** take the board off the bus and did not strip its USB PHY of power.
* What is gone is the **application-level dialogue**: the host writes identify, and nothing comes back — while
  the same board answered that exact handshake in session 2 (19:25) and, earlier today, answered and even reached
  `Configured MCU 'scanner'` before the accel config send.
* So the observable state is "powered and enumerating, not executing its protocol", i.e. the failure is in the
  device's data/run path rather than in bus presence. No kernel error accompanies it, which is expected: a
  dead/silent application link logs nothing on the host side.
* Nothing in this capture is evidence about the **accel pin** (PA0) or the firmware image: the current config
  does not use the scanner accel (H36 accel is active), and the identical config connected at 19:25.

**No rewiring recommendation is made here** — that is the operator's hardware call. The facts above are what the
host can see.

---

## §0.14 Post-power-cycle confirmation (D-20261207n): signature unchanged, no churn, klipper left running

**Task `01a253b5`.** Read-only except the churn decision; that decision was **"leave it"** (no disable — see §0.14.4).
Boot captured: `btime` 1796700528 (2026-12-08T03:28:48Z / 20:28:48 local), capture at uptime 205 s. Same no-RTC
caveat as before, and it bit again: this boot's log wall stamps are **~3.4 min behind** (klippy's "20:25:39" is
really boot+14 s ≈ 20:29:02). Ordering is by monotonic/log line.

### §0.14.1 Signature: SAME, bit-for-bit after normalization

Normalized signature = the per-session counts of the connect vocabulary; `SIG_SHA256` is the sha256 of that
string (the re-run diff key).

| Session | SIG_SHA256 (16) | Starting | Wait | Timeout | OpenFail | Unable | NoComm | Loaded mcu | Loaded scanner | Loaded extruder | Configured scanner | EOF | ErrConfig |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 19:58 (pre-cycle) | `a898b146075b43f8` | 1 | 18 | 18 | **0** | 4 | 36 | 1 | 0 | 0 | 0 | 0 | 1 |
| 20:05 (pre-cycle)  | `a898b146075b43f8` | 1 | 18 | 18 | **0** | 4 | 36 | 1 | 0 | 0 | 0 | 0 | 1 |
| **20:29 (post-cycle)** | **`a898b146075b43f8`** | 1 | 18 | 18 | **0** | 4 | 36 | 1 | 0 | 0 | 0 | 0 | 1 |

Same hash, not merely similar: the power cycle changed nothing. Still **port opens** (`Unable to open serial
port` = 0), **18 × `Timeout on connect`**, **90 s deadline → `Unable to connect`**, **`Error configuring
printer`**, **nothing beyond the scanner attempted** (`Loaded MCU 'extruder_mcu'` = 0, because config aborts at
the scanner). No new failure mode, no node-name change, no open failures.

### §0.14.2 Boot, bus and nodes (this boot)

* Toolhead hub is now **bus 5**: `5-1` QinHeng `1a86:8091` (12 M, 4 ports) → `5-1.2` scanner `1d50:614e` →
  `ttyACM0`, `5-1.4` H36 `1d50:614e` → `ttyACM1`. It has been `4-1 → 5-1 → 4-1 → 5-1` across the last four boots:
  **key by serial, never by bus.**
* Both `cdc_acm` interfaces bind at boot+8 s. dmesg error classes this boot: `error -62` **0**,
  `hub_ext_port_status` **0**, over-current **0**, descriptor-read errors **0**, resets **0**, toolhead-chain
  disconnects **0**.
* `/dev/serial/by-id`: both nodes present and resolving — `usb-Klipper_stm32g431xx_4F0028001850303655333520-if00
  → ttyACM0` and `…_470062000B50475531373820-if00 → ttyACM1`. **The scanner node name is still
  `usb-Klipper_…`**, i.e. the post-6.3.0 descriptor stamp has not moved back.
* Config unchanged: `printer.cfg` `0698cdc0…`/18138 B, `cartographer.cfg` `683f61da…`/4016 B (stage-1 shape, H36
  accel active, scanner accel parked).
* Non-toolhead USB on this boot, for completeness: camera hub `1a40:0101` with MGS1 `040a:2814` (bus 4), and the
  H743 CAN bridge `1d50:606f` on bus 8. None involved in the failure.

### §0.14.3 Moonraker

`{"state":"error","state_message":"mcu 'scanner': U…"}` — unchanged; klippy halted in config, `MainPID` 514.

### §0.14.4 Churn control: NOT looping — service left running, no disable issued

| Check t0 | t0+45 s |
|---|---|
| `NRestarts=0`, `ActiveState=active`, `SubState=running`, `MainPID=514` | identical |
| `pgrep -c klippy.py` = 1 | 1 |
| `Starting Klippy` markers = 17 | **17** (no new session) |
| scanner `urbnum` (5-1.2) = 94180 | **94180** (no traffic growth) |

`Restart=always` / `RestartUSec=10s` is configured, but the process has **not exited**, so systemd never restarted
it: one 90 s connect attempt after boot, then a quiet halt. That is not the retry-storm condition the disable
precedent (D-20261206g/07c) addresses, so **`systemctl disable --now klipper` was deliberately NOT run** and the
service was left exactly as found. If a later pass shows `NRestarts` climbing or the session count growing, the
disable is the correct move.

### §0.14.5 What is and is not knowable about the H36 (`47006200…`, `ttyACM1`)

* **Knowable (kernel level): alive and quiet.** Enumerated as `1d50:614e`, `bcdDevice 1.00`, `bMaxPower 100 mA`,
  `speed 12` (full-speed), `authorized=1`, `cdc_acm` bound → `ttyACM1`; **zero** kernel errors on `5-1.4`; no
  disconnect since enumeration. `urbnum` = 14 (enumeration/probe only) and **static** over 3 s.
* **Not knowable: application health.** Klipper never opened it — `extruder_mcu` never appears as attempted in the
  session (config aborts at the scanner), so there is no `Loaded MCU 'extruder_mcu'`, and no probe was made
  (explicitly out of scope against a board mid-diagnosis). Its Klipper app may be perfectly healthy; this failure
  order simply cannot show it.
* Practical consequence: until the scanner answers, **the H36's silence is inherited, not observed.** A future
  pass can only prove H36 health by getting past the scanner (or by a scoped manual open, which is not authorised).

### §0.14.6 Re-run recipe (structured so a repeat diffs cleanly)

`.tmp/p601.sh` (snapshot) + `.tmp/p602.sh` (normalized `SIG=`/`SIG_SHA256=`, bus-agnostic device list, 45 s churn
watch) are re-runnable as-is. Expected constants on a repeat: `SIG_SHA256=a898b146075b43f8…`,
`Unable to open serial port=0`, `Loaded MCU 'extruder_mcu'=0`, `NRestarts=0` with a constant session count, and
both by-id nodes present with the same two serials. Any deviation in that set is the finding.

---

## §0.15 GND re-pin verified (D-20261207p): scanner alive, full chain loaded, no link events

**Task `01a253be`.** Read-only throughout — no edits, no restarts, no motion commands, no PA0. Ran the staged
tooling (`.tmp/p601.sh`, `.tmp/p602.sh`) plus three extra read-only probes for homing evidence and baseline
comparison. Boot: `btime` 1796701079 (2026-12-08T03:37:59Z / 20:37:59 local), captured at uptime 249 s.

**Verdict: the re-pin works. Everything that was broken at §0.14 is now healthy, and nothing new broke.**

### §0.15.1 Same/different vs the §0.14 baseline

| Item | §0.14 (pre-pin) | §0.15 (post-pin) |
|---|---|---|
| `SIG_SHA256` | `a898b146075b43f8…` | **`d354693f5cfccc19…` — differs** |
| `Timeout on connect` | 18 | **0** |
| `Unable to open serial port` | 0 | 0 |
| `Unable to connect` / `No communication` | 4 / 36 | **0 / 0** |
| `Loaded MCU 'scanner'` | 0 | **1 — `103 commands (CARTOGRAPHER 6.3.0 / )`** |
| `Configured MCU 'scanner'` | 0 | **1 (1024 moves)** |
| `Loaded MCU 'extruder_mcu'` | 0 (never attempted) | **1 — `143 commands (v0.14.0-7-ge6c3e65f)`** |
| `Configured MCU 'extruder_mcu'` | 0 | **1** |
| `Loaded MCU 'mcu'` | 1 (140 commands) | 1 — `140 commands (v0.13.0-579-g6416d3e2)` |
| `Got EOF` / `Error configuring printer` | 0 / 1 | 0 / **0** |
| Moonraker | `error` | **`ready`** — `"Printer is ready"` |
| klippy | PID 514, halted | PID 513, running, `NRestarts=0`, sessions 18→18 (flat, 45 s watch) |
| Hub bus | `5-1` | **`1-1`** (bus numbering moved again — key by serial) |
| `printer.cfg` / `cartographer.cfg` | `0698cdc0…`/18138 B, `683f61da…`/4016 B | **unchanged, byte-identical** |
| Scanner node | `usb-Klipper_stm32g431xx_4F002800…` | **same string** (6.3.0 stamp intact) |

Scanner `mcu_version` CARTOGRAPHER v4 6.3.0, `freq 169 999 397`; H36 `freq 170 005 234`; main MCU `399 999 537`.
Scanner `coil_temp=25.7`, counters quiet. **H36 app health is now OBSERVED, not inherited** — the same session
loaded and configured it.

### §0.15.2 Homing evidence (and what is inference)

Klipper **does not log a successful home** — there is no "homing completed" line at info level; only failures log.
So the X-home is established indirectly, and the report should not pretend otherwise:

* `print_time` advanced as motion was queued and settled at **160.042 s** with `buffer_time=0.000`,
  `print_stall=0` — moves were queued and fully drained, with no stall.
* The largest post-config command burst of the session is at **t≈131.2–133.2 s**: `mcu` `bytes_write`
  **+2600 / +2504 / +974 B/s** and `extruder_mcu` **+3058 / +1601 / +230 B/s**, against medians of **144 / 76 B/s**.
  `[stepper_x] endstop_pin = ^extruder_mcu:PB3`, so a homing burst on `extruder_mcu` is exactly the expected
  signature.
* **Zero errors around it**: no `shutdown`, no `Lost communication`, no `Got EOF`, no MCU timeout, no
  `Error configuring printer` at or after that window.
* **Zero kernel USB events** — the point of the check: `journalctl -k -b` for this boot gives
  `USB disconnect = 0`, `error -62 = 0`, `reset = 0`, over-current = 0, descriptor errors = 0. After enumeration
  (20:38:08) the kernel log contains only CAN core registration (20:38:26) and unrelated WiFi noise. Quotes from
  enumeration:
  ```
  [20:38:01] usb 1-1: New USB device found, idVendor=1a86, idProduct=8091, bcdDevice=17.10
  [20:38:08] cdc_acm 1-1.2:1.0: ttyACM0: USB ACM device
  [20:38:08] cdc_acm 1-1.4:1.0: ttyACM1: USB ACM device
  ```
  So the home left **no USB footprint at all** — the exact thing that used to fall over mid-motion.
* **Z is untouched**, as expected: `[stepper_z] endstop_pin = probe:z_virtual_endstop`, `position_min = -5`,
  `position_max = 161.5`, `homing_speed = 2`, i.e. Z only moves after a `CARTOGRAPHER_CALIBRATE`/`G28 Z` that has
  never been run. Note for anyone reading the log: `Pausing toolhead to calculate stepper_z phase offset` is
  **`tmc.py:468` (TMC driver init)**, not a Z probe event — do not read it as Z work.

### §0.15.3 Not-a-finding (baseline, already there before the re-pin)

* `TMC 'stepper_x' reports GSTAT: 00000005 … reset=1(Reset) uv_cp=1(Undervoltage!)` (and the same for `stepper_y`,
  `stepper_z` with `00000001 reset=1`) appear at init and clear to `00000000` in the same second. They appear in
  **8 of the earlier sessions too, including the healthy 19:25 one** (00:47, 12:56, 13:10, 13:19, 18:06, 18:16,
  19:25). Chronic driver-startup artefact, not a re-pin consequence, not new.
* `canstat_mcu: bus_state=passive rx_error=0 tx_error=1 359 746 tx_retries=0` — also present in earlier healthy
  sessions (16 885 early in the 19:25 session), i.e. chronic and unrelated to the re-pin. Recorded here, **attributed
  in §0.15.6** (emitter named, verdict `benign-no-partner`, standing rule recorded).

### §0.15.4 What the wiring state is, per this evidence

* **USB data + GND are present and healthy:** both toolhead MCUs completed the full Klipper handshake through the
  same hub in the same session, with zero kernel link events and zero MCU timeouts.
* **No cable VBUS is needed for the observed behaviour:** the boards enumerate, run their USB stacks and take
  motion commands, so they are powered from their own rail with the USB ground referenced through the re-pinned
  GND. Software cannot *prove* the absence of cable VBUS — only that the link and the boards work without it being
  required.
* **The PA0/cs-pin question is untouched:** the live config is still `0698cdc0…` (stage 1) — scanner accel block
  parked, H36 accel active on `extruder_mcu:PA4`. This pass says nothing about PA0.

### §0.15.5 Re-run recipe (unchanged mechanics, new constants)

`.tmp/p601.sh` + `.tmp/p602.sh` still work, but two script caveats surfaced this boot: `p602`'s sysfs probes are
hard-coded to `5-1.2`/`5-1.4` and the hub now enumerates on **`1-1`**, so those two lines came back empty (the
rest of the pass is bus-agnostic); and `p604`/`p606`/`p607` were added this session for homing evidence. Expected
healthy constants: `SIG_SHA256=d354693f5cfccc19…`, all three `Loaded`/`Configured` = 1, `Timeout`/`Unable`/`NoComm`
= 0, `Error configuring printer=0`, Moonraker `ready`, `NRestarts=0`, both by-id serials present. **Any deviation is
the finding.**

### §0.15.6 CAN appendix (D-20261207q) — the emitter, named once and for all

**One line:** the ever-growing `tx_error` / error-passive state is produced by **klipper's `canbus_stats mcu` object —
the STM32H743's own CAN peripheral registers** (`extras/canbus_stats.py` → `get_canbus_status` → `src/stm32/can.c`
`CAN_Errors.tx_error`), **not** the CB1's kernel `can0` socketcan link, whose error counters are all **0** and stay 0;
measured delta **`tx_error` 8 237 003 → 8 282 240 = +45 237 in 6.27 s (≈7.2 k/s; klippy's own 1 s Stats lines show a
rock-steady +7 540 per line)**, with `bus_state=passive`, `rx_error=0`, `tx_retries=0`; **verdict `benign-no-partner`**
(D-20261207q — the OEM CAN toolhead is unplugged, the access path to it has no ACK partner, so the peripheral stays
error-passive and its TX-error counter marches forever); **standing rule: `canstat_mcu: bus_state=passive
tx_error=<ever-growing>` is expected baseline on this machine — never fault evidence, and never something to "fix"
(no `ip link set`, no config edit, nothing aimed at `1d50:606f`).**

Two emitters, two samples. Strictly observational: `ip -details -statistics link show` plus a Moonraker
`objects/query`; no interface state change, no config change (`.tmp/p610.out`, `.tmp/p613.out`).

| Emitter | Sample A | Sample B (Δ) | Moves? |
|---|---|---|---|
| Host **`can0`** — kernel socketcan over `gs_usb`, USB `8-1`, `1d50:606f` "Geschwister Schneider CAN adapter", sysfs `product=stm32h743xx serial=33003C001851333232373631` | `state UP`, **`can state ERROR-ACTIVE restart-ms 0`**, bitrate 1 000 000, sample-point 0.750; `re-started 0 bus-errors 0 arbit-lost 0 error-warn 0 error-pass 0 bus-off 0`; RX 489 180 B / 74 926 pkt, TX 166 934 B / 25 194 pkt, **errors 0/0** | identical state, identical **all-zero** error row; RX 491 355 / 75 260, TX 167 639 / 25 301, errors 0/0 (Δ 5.02 s) | payload only — **+2 175 B / +334 pkt RX, +705 B / +107 pkt TX**, zero errors |
| **`canstat_mcu`** — klipper `canbus_stats mcu`, sampled by object `eventtime` 1122.480 → 1128.748 | `bus_state=passive rx_error=0 tx_error=8 237 003 tx_retries=0` | `bus_state=passive rx_error=0 tx_error=8 282 240 tx_retries=0` | **+45 237 / 6.27 s ≈ 7 215/s** |

Supporting evidence, so the naming is not archaeological guesswork:

* **Kernel**: `journalctl -k -b` has **0** lines mentioning `can0`. This boot contains only
  `gs_usb 8-1:1.0: Configuring for 1 interfaces`, `usbcore: registered new interface driver gs_usb`,
  `can: controller area network core`, `can: raw protocol`. Modules `gs_usb 0`, `can_dev 1`, `can_raw 1`, `can 1`.
  No bus-off, no error-warning, no restart on the host side at all.
* **Config/consumers**: the only CAN transport reference is `[mcu] canbus_uuid = 570424c137dd` (`printer.cfg:2941`)
  and klippy's `mcu 'mcu': Starting CAN connect` (`klippy.log:3330`); Moonraker subscribes `canbus_stats mcu`.
  Nothing else in klipper.cfg or Moonraker touches CAN.
* **Code path**: `klippy/extras/canbus_stats.py` resolves the **mcu object** behind the `canstat_<name>` prefix and
  requests `get_canbus_status`; `src/stm32/can.c` owns `CAN_Errors.tx_error` and derives `bus_state` from the
  peripheral's ESR. The number can only come from the H743 block — a host `ip` counter cannot produce it, and the
  host row above shows it doesn't.
* **It is not the klipper link**: in the same window `bytes_retransmit = 0`, `bytes_invalid` is static at **69**, and
  `send_seq`/`receive_seq` stayed equal (12 794/12 794 → 12 866/12 866). The CAN transport klipper actually uses is
  clean; the growing counter sits beside it. That is what "benign" rests on.
* **Sampling note for re-runs**: klippy log lines carry `print_time`, which freezes when idle, so two status lines can
  share `print_time=160.042` (that is the `.tmp/p610.out` C8 pair — *not* a time delta). Use the Moonraker object
  query's `eventtime`, as in `.tmp/p613.out`.
* **Not excluded**, stated for honesty with no action attached: a broken segment or missing termination on the same
  unpopulated access path would present the same MCU-side signature. The record adopts the operator's no-ACK-partner
  reading (D-20261207q); the evidence is consistent with it and nothing contradicts it.
* **Discipline of the pass**: no `ip link set`, no `ip link down/up`, no config change, nothing written to or aimed at
  `1d50:606f`.

### §0.15.7 Follow-up the appendix opened: the old `G28` → `MCU 'mcu' shutdown` pairs are historical, not current

Probing klippy.log for CAN context surfaced lines where a Moonraker `gcode/script` **`G28 X`** (or `G28 Y`) is
followed inside the same second by `MCU 'mcu' shutdown:` — which, if current, would have contradicted §0.15.2.
Attribution settles it (`.tmp/p616.out`, read-only): **all of them are old.**

* klippy.log holds exactly **7** `MCU 'mcu' shutdown:` events (21 lines: each followed by the `scanner` and
  `extruder_mcu` cascade 211 lines later). The **last is line 73 194, in the session started 18:16:47**. The current
  session starts at line **96 538** (`Start printer at … 20:34:31`).
* **Zero** `MCU '…' shutdown` lines in the current session — and zero in **all seven** sessions since 19:25:31
  (19:25:31, 19:53:41, 19:58:12, 20:04:04, 20:05:29, 20:25:39, 20:34:31). A plain `shutdown` grep over the
  last-session window returns only config artefacts: `{action_call_remote_method("shutdown_machine")}`,
  `[menu __main __setup __shutdown]`, two `shutdown_value = 0`, and
  `webhooks: registering remote method 'shutdown_machine'`. The `G28` hits in that window are macro **source text** in
  the config dump, not executed commands.
* All seven events carry an **empty** reason (`MCU 'mcu' shutdown:` with nothing after the colon) and cascade in the
  normal all-MCU broadcast order; only the first cascade's last line differs (`extruder_mcu shutdown: Command
  request`).

| event line | session start | immediately before it |
|---|---|---|
| 7 031 | 00:31:05 | Moonraker `objects/query` for `mcu scanner` at print_time 2852.39 (no `G28`) |
| 22 636 | 00:47:27 | `gcode/script` **`G28 X`** at 48.99 |
| 38 856 | 12:56:37 | `gcode/script` **`G28 Y`** at 104.12 |
| 53 520 | 13:10:26 | `gcode/script` **`G28 Y`** at 54.38 |
| 57 848 | 13:19:35 | `gcode/script` **`G28 X`** at 53.56 |
| 62 135 | 18:06:01 | `gcode/script` **`G28 X`** at 32.47 |
| 73 194 | 18:16:47 | `gcode/script` **`G28 Y`** at 32.50 |

Reading: this is the **historical** homing-shutdown family — the parked X-crash AH1 / USB-path thread of §0.12a. Six
of the seven land within a second of an operator/UI `G28`; the seventh immediately follows a status query aimed at the
scanner. It has **not** recurred after 18:16:47, so §0.15.2 stands uncorrected and the 20:34 X-home is clean. What it
adds to the parked thread: the symptom is now **datable and bounded** — last occurrence 18:16:47, six `G28`-triggered
events on 00:47 / 12:56 / 13:10 / 13:19 / 18:06 / 18:16, and the 13:19:35 session is the same session that carries the
13:22:57 push event noted in §0.12a (that shutdown is at ≈13:20:28, a different moment). Docs note only — no
investigation opened here.

---

## §0.16 PA0 WINDOW — **PASSED**: `cs_pin: scanner:PA0` is the correct V4.0/V4.1 pin (task `01a253e7`, 2026-12-07 21:30)

Authorized directly by the human (Orchestrator rate-limited; "next step is the PA0 test"), which satisfies gate 3 of
D-20261207h. Gates 1 and 2 were re-proven read-only at 21:2x before any write: both by-id nodes present
(`4F0028001850303655333520` → ttyACM0, `470062000B50475531373820` → ttyACM1), klipper active since 21:05:30,
`NRestarts=0`, one klippy, Moonraker `ready`, idle, live config **`0698cdc0…`/18138 B** exactly as expected.

### §0.16.1 A **second pack defect**, found at pre-flight and fixed before any write

`.tmp/queued-pa0.md` §3 said the scanner pair could be re-enabled and "the commented H36 alternative below it stays
untouched". **That is false for the live base.** Stage 1 has the **H36 accel ACTIVE** and the scanner pair parked:

```
64 [adxl345]
65-70  (stale V4/LIS2DW comment block)
71 #cs_pin: scanner:PA3   # BISECT stage 1: parked
72 #spi_bus: spi1             # BISECT stage 1: parked
75 cs_pin: extruder_mcu:PA4            # BISECT stage 1: active
76 spi_software_sclk_pin: extruder_mcu:PA5   # BISECT stage 1
77 spi_software_mosi_pin: extruder_mcu:PA7   # BISECT stage 1
78 spi_software_miso_pin: extruder_mcu:PA6   # BISECT stage 1
79 #axes_map: -y,z,-x
```

Klipper permits exactly one `cs_pin` per `[adxl345]`, so the PA0 window is necessarily a **mirror-image swap**: the
scanner pair becomes active (`scanner:PA0` + `spi_bus: spi1`) and the four H36 lines are **parked verbatim**
(prefix `#`, original text kept, so un-commenting restores stage 1 exactly). Also, `p400_apply.py`'s `CS_RE`
(`…:PA\d+\s*$`) cannot match the live commented line because it carries the trailing `# BISECT stage 1: parked`
annotation — **the pack's own builder would have refused**, which is the correct failure mode but means the pack was
not byte-ready as claimed. Recorded as a real defect of mine, not worked around silently.

Fix, in scratch only, before touching the box:

* **`.tmp/p402_apply.py`** (new; `p400_apply.py` kept untouched as history). Takes the live base, refuses unless it is
  recognisably the stage-1 shape, **derives the parked H36 lines from the base text**, asserts the produced section
  carries exactly one active `cs_pin` (`scanner:PA0`) and one active `spi_bus`, asserts the diff is **exactly one
  hunk** and that everything outside the section is byte-identical. Refuses: CRLF, no `[adxl345]`, two active
  `cs_pin`, a non-`extruder_mcu` active chip (i.e. the pre-bisect S2 shape), a missing commented `scanner:PA3` hint,
  any unexpected line inside the section, and "already applied".
* **`.tmp/p403_tests.py`** — refusal matrix run against the **real downloaded live base** (sha verified against the
  box): `live_base_stage1` pass, `already_applied`, `no_section`, `two_active_cs`, `junk_inside`, `crlf`,
  `prebisect_shape`, `wrong_namespace`, `no_scanner_hint` — **9/9 pass**, every refusal exit 2 **and** leaving no
  output file. Expected output pinned: **`7feaabab…` / 18192 B** (from 18138 B, +54 B).

### §0.16.2 The window (`.tmp/p701.sh`, stamp `20261207-2135`) — one stop, one start, no retries

Pre-verify live sha → copy the **in-window snapshot** `printer.cfg.pre-pa0-20261207-2135` (sha re-checked = the live
stage-1 sha; this is the fail-revert object, never `a178fc22`/`6bc09714`) → build on the box with `p402` →
**work-copy sha asserted equal to the locally verified `7feaabab…`** → stop klipper (verified `inactive`,
`klippy_procs=0`) → install (sha re-checked) → **one** `systemctl start`.

Note for future readers: the snapshot's **mtime reads 20:05**, because `cp --preserve=timestamps` kept the live
file's timestamp — the snapshot was taken at 21:30 and its **content sha is the stage-1 sha**; the mtime is not a
date of capture.

### §0.16.3 Verdict: PASS — the scanner configured, and the chip reads

```
mcu 'scanner': Starting serial connect
Loaded MCU 'scanner' 103 commands (CARTOGRAPHER 6.3.0 / )
…
Configured MCU 'scanner' (1024 moves)      <-- never once happened on PA3
Configured MCU 'mcu' (1024 moves)
Configured MCU 'extruder_mcu' (1024 moves)
```

* Moonraker `ready` (`Printer is ready`), service `active`, `NRestarts=0`, **one** klippy process, config sha
  `7feaabab…`/18192 B on the box.
* Error-signature counts over the window's log slice: `Timeout on connect` **0**, `Unable to open serial port` **0**,
  `Unable to connect` **0**, `No communication with MCU` **0**, `Got EOF` **0**, `Error configuring printer` **0**,
  `MCU '<x>' shutdown` **0**.
* **Chip proof (motionless, no heaters), `ACCELEROMETER_QUERY` ×2:** `accelerometer values (x, y, z):
  -518.144159, 0.000000, 9806.022374` and `-666.185348, 0.000000, 9882.631924` — ≈1 g on Z, stable — with
  `ADXL345 starting/finished 'adxl345' measurements` around them. The SPI path on PA0 reads a real chip.
* Baseline carried over unchanged: `canstat_mcu: bus_state=passive tx_error=372 154 → 424 911` (§0.15.6's benign
  signature; the absolute value restarted from 0 at the 21:30:32 re-enumeration — the counter's **source** is what
  §0.15.6 settled, and that is unchanged).
* Post-window state check (`.tmp/p703`/`p704`, read-only, 21:36): config `7feaabab…`/18192 B, the installed
  `[adxl345]` block exactly as designed (scanner active, H36 parked verbatim), `active`, `MainPID=2657`,
  `NRestarts=0`, one klippy, Moonraker `ready`. A plain `shutdown`/`Lost communication`/`Got EOF`/`Error configuring`
  grep over the current session matches **5** lines and all five are config artefacts
  (`{action_call_remote_method("shutdown_machine")}`, `[menu __main __setup __shutdown]`, two `shutdown_value = 0`,
  `webhooks: registering remote method 'shutdown_machine'`); the real event forms
  (`MCU '…' shutdown:` / `Lost communication with MCU` / `Got EOF` / `Error configuring printer`) match **0**.

### §0.16.4 One anomaly, captured and bounded

Two session boundaries 12 s apart (`Start printer at 21:30:21` and `21:30:33`), and at **21:30:32 the kernel logged
USB detach/re-enumerate on the whole chain** — `usb 5-1.4: USB disconnect, device number 4` (the toolhead hub port
the H36 lives on), plus `5-1.2` and `8-1` re-attaching with the same serials. Facts:

* There was **exactly one** `systemctl start` from me; the second session was not mine.
* **No** `MCU '<x>' shutdown`, **no** `Lost communication`, **no** `Got EOF`, **no** `Error configuring printer`
  anywhere in the slice (`MCU 'mcu' shutdown` count = 0), and the **service never restarted** (`NRestarts=0`, one
  klippy PID throughout).
* The interrupted session got as far as `Configured MCU 'mcu'`; the settled session then configured all three MCUs.
* Both sessions carried the same PA0 config, so the verdict does not depend on which one is counted.

Recorded, no action. Note for the parked toolhead-link-drop thread (§0.15.7's family): this is a **recovered**
detach on `X-1.4` inside a window where the USB devices were being opened/closed by a service stop/start, not the
permanent-detach signature — but it is another data point on the same port.

### §0.16.5 What this settles, and what it hands to the operator

* **`PA0` is confirmed for this board.** The vendor table is right: V4.0/V4.1 use `cs_pin: PA0` on `spi1`;
  `cartographer-klipper` v1.2.5 `scripts/setup.py` hard-codes the **V3** pin `PA3`, and that was the whole
  "endless boot loop" / permanent USB-detach fault. The 6.3.0 image was never the problem (already exonerated in
  §0.12).
* **Input shaping now measures the Cartographer**, not the toolhead: `shaketune.cfg`'s `[resonance_tester]` already
  says `accel_chip: adxl345`, and that section is now the scanner's chip. First shaper run should be sanity-checked
  against the H36 numbers (~20 k rpm fan peak etc.).
* **Still owed, operator's chain:** `CARTOGRAPHER_CALIBRATE` → `G28 Z` → fresh bed mesh → `SHAPER_CALIBRATE`.
  `position_max` note from §0.15 still applies (Z unprobed).
* **Revert in one line** (restores stage 1 exactly, H36 accel active):
  `cp ~/printer_data/config/printer.cfg.pre-pa0-20261207-2135 ~/printer_data/config/printer.cfg && sudo systemctl restart klipper`
* Discipline held: one stop/start, no flash, nothing pushed, no PA3 retry, snapshot kept on the box, `Live Printer/`
  refreshed **only because this was a PASS**.

---

## §0.17 Cartographer macro audit — **all of them are already there**; what is missing is *state*, not macros (task `01a253f3`)

Asked by the human: "make sure all the cartographer macros that should be in a standard cartographer setup are
there." Read-only audit; **no config change was made, so there is nothing to revert.** Five probes:
`/printer/gcode/help` (what the printer actually accepts), the active driver source (`klippy/extras/scanner.py`),
the installed checkout (`~/cartographer-klipper`, tag v1.2.5 — it ships **no macro file**), a static scan of every
`gcode:` line in all 20 config files, and the runtime `scanner` object.

### §0.17.1 The key structural fact

For this plugin generation the Cartographer "macro set" is **not a set of `[gcode_macro]` sections at all** — the
driver registers the commands in Python at load time. `~/cartographer-klipper` contains no `[gcode_macro …]` except
inside its CI fixture `cartographer_ci_test.cfg`. So the correct audit is *live command surface vs what the driver
registers*, and any `[gcode_macro]` we "added to be standard" would be our invention, not the vendor's.

### §0.17.2 Result: 16/16 registered commands are live

| command (live help text) | source | live |
|---|---|---|
| `CARTOGRAPHER_CALIBRATE` — "Calibrate scanner response curve" | `scanner.py` | yes |
| `CARTOGRAPHER_TOUCH` — "Home in TOUCH mode" | `scanner.py` | yes |
| `CARTOGRAPHER_THRESHOLD_SCAN` — "Scan THRESHOLD in TOUCH mode" | `scanner.py` | yes |
| `CARTOGRAPHER_ESTIMATE_BACKLASH` — "Estimate Z axis backlash" | `scanner.py` | yes |
| `CARTOGRAPHER_QUERY` / `CARTOGRAPHER_STREAM` | `scanner.py` | yes / yes |
| `CARTOGRAPHER_MODEL_SELECT` / `_SAVE` / `_REMOVE` / `_LIST` | `scanner.py` | yes ×4 |
| `PROBE` / `PROBE_ACCURACY` — "Probe Z-height at/accuracy…" | `scanner.py` (shadowing) | yes / yes |
| `PROBE_SWITCH` — "swith between scan and touch" (vendor typo = proof it is theirs) | `scanner.py` | yes |
| `Z_OFFSET_APPLY_PROBE` — "Adjust the probe's z_offset" | `scanner.py` | yes |
| `BED_MESH_CALIBRATE` — "Perform Mesh Bed Leveling" | `scanner.py` override | yes, and **no `BED_MESH_CALIBRATE1` left behind**, i.e. the takeover was clean |

Names are `{sensor.upper()}_*`, and `[scanner] sensor: cartographer` is what makes them `CARTOGRAPHER_*` — so the
prefix itself proves the section is bound to the right sensor.

### §0.17.3 What looks like it is missing, and why it is not

* **`PROBE_CALIBRATE` does not exist** — only `PROBE_CALIBRATE1`. The `…1` family
  (`PROBE_CALIBRATE1`, `PROBE_ACCURACY1`, `PROBE_PRESSURE1`, `Z_OFFSET_APPLY_PROBE1`) is **Sovol's load-cell module**
  (`extras/probe_pressure.py`, which registers those names **literally, with the `1` hard-coded**, because Klipper
  raises `gcode command X already registered` on any duplicate — `gcode.py:142-144`, verified). Cartographer's
  z-calibration entry point is `CARTOGRAPHER_CALIBRATE` + `Z_OFFSET_APPLY_PROBE`, not `PROBE_CALIBRATE`; adding a
  `[probe]` section to get the stock command would hit exactly that `already registered` error against the scanner's
  `PROBE`. So this is the vendor design, not a gap.
* **The printer's own macros call `Z_OFFSET_APPLY_PROBE1`** (`GP3D_Macro.cfg:93`, `display_macros.cfg:293,335`) —
  that is the **load-cell** variant, and it is correct for this machine: `END_PRINT_G` / the display save flows persist
  the offset the operator tuned with the load-cell nozzle touch (`_SAVE_Z_LATER` ← `BED_LOADCELL_Z_OFFSET`). Left as
  is, deliberately: switching them to the cartographer variant would change which probe's offset gets written.
* **Static reference audit**: across all **36** `.cfg` files in the config dir (including the dated `printer-2026*`
  backups), 95 distinct command tokens appear in `gcode:` blocks; every one that is an *extended* command resolves
  against the live table. The only unresolved tokens are standard G/M codes (`G0/G1/G28/G90/G91/G92/G4/G10/G11`,
  `M104/M109/M117/M140/M190/M220/M221/M400/M82/M83/M84`), which `/printer/gcode/help` does not list by design.
  **No typo, no reference to a command that does not exist.**

### §0.17.4 The real gaps are state, not macros

* **`scanner.model = None`** — no calibration model is loaded, and `scanner.last_sample = None`. The driver's own
  error path for that is *"No model currently selected - make sure you have run CARTOGRAPHER_CALIBRATE first"*. This
  is the owed step, unchanged from §0.16.5.
* **`mode` is not set anywhere** (`grep '^mode:'` → none), so the driver default applies: `scan` (settable by
  `PROBE_SWITCH TOUCH|SCAN`, which writes `[scanner] mode` and asks for `SAVE_CONFIG`). That is a **behaviour
  decision for the operator**, not an audit defect: touch needs no model and is the physical trigger path
  (`CARTOGRAPHER_TOUCH` = "Home in TOUCH mode"), scan is the fast continuous path the mesh uses. Recorded, not
  changed — changing it would be a requirement of its own.
* **The saved mesh is eddy-era**: `bed_mesh.profiles.default` is a full 15×15 grid collected before the Cartographer
  (mesh frame `min 12/12 → max 131.98/139.96`). It still loads, but it must be re-probed with the new probe — which
  is already the "fresh bed mesh" item on the owed chain.

### §0.17.5 Verdict

**No macro is missing, so no config change was made.** Evidence is reproducible: `curl -s
127.0.0.1:7125/printer/gcode/help`, `grep register_command ~/klipper/klippy/extras/scanner.py`,
`sed -n '/^\[scanner\]/,/^\[/p' ~/printer_data/config/cartographer.cfg`, and the static token audit
(`.tmp/p710`–`p719`). The "standard cartographer setup" is complete at the command level; what is left is the
operator's calibration chain: `CARTOGRAPHER_CALIBRATE` → `G28 Z` → fresh bed mesh → `SHAPER_CALIBRATE`.

---

## §0.18 Bed mesh: the eddy-era `[bed_mesh]` cannot work with the V4's `y_offset: 19.22` — the first mesh move is out of range

*Follow-up to `01a253f3` (no new task id issued). Asked: "Inspect the bed mesh macro. it was copied verbatim from the old
eddy setup. Make sure it will work as intended for the cartographer." Read-only inspection, 12 probes
(`.tmp/p730`–`p741`), all exit 0. **No config write, no motion, no stop/start.***

**Verdict: it will not work as intended, and the reason is arithmetic, not taste.** The block is the eddy's, and the one
thing the cartographer changed that the eddy never exercised is the **Y probe offset**. With `y_offset: 19.22`,
`mesh_min: 12,12` puts the scanner's very first path point at nozzle `y = −7.22` against `position_min: −2` →
`Move out of range`, and `PRINT_START` dies on `Macro.cfg:251`. The macro *call* is correct — it does reach the
scanner; the *bounds* are not. Everything else in the block is either honored-and-fine or inert. **Fixed and installed
in a guarded window (§0.18.5–§0.18.6)** once the operator confirmed the V4 sits 19.22 mm behind the nozzle: one value,
`mesh_min: 12,12` → `12, 20`, and the first scan point moved from nozzle `y = −7.22` to `0.78`.

### §0.18.1 The consumption map — which keys the scan actually reads

`ScannerMeshHelper.__init__(scanner, config, mesh_config)` (`scanner.py:3155`) is handed **both** `[scanner]` and
`[bed_mesh]`, so the mesh block is a real tuning surface, not decoration:

| `[bed_mesh]` key | live value | read by | effect |
|---|---|---|---|
| `mesh_min` 12,12 / `mesh_max` 132,140 | ✔ | `def_min_x/y`, `def_max_x/y` → `_generate_path` (`~3302`) | the path's two ranges |
| `probe_count` 15,15 | ✔ | `def_res_x/y` | path density (225 samples) |
| `speed` 150 | ✔ | `self.speed` (`3165`), then `speed = gcmd.get_float("SPEED", self.speed)` | **the only mesh speed** (vendor template: 200) |
| `zero_reference_position` 77.50,76.25 | ✔ | `self.zero_ref_pos` (`3179`) | mesh Z anchor |
| `adaptive_margin` 3 | ✔ | `self.adaptive_margin` | only with `ADAPTIVE=1`; `:251` passes nothing ⇒ inactive |
| `algorithm` / `bicubic_tension` / `split_delta_z` / `mesh_pps` / `fade_*` | ✔ | the **real** `bed_mesh` object (`self.bm = load_object(mesh_config, "bed_mesh")` → `set_mesh` → `save_profile`) | interpolation + fade, unchanged from the eddy era |
| `horizontal_move_z` 2.0 | ✘ | **no consumer in `scanner.py`** (`grep` = 0 hits) | inert for the scan; still *required* by stock `[bed_mesh]` — keep it |
| `scan_overshoot` 2 | ✘ | stock `rapid_scan` only (retired with the eddy) | dead; the scanner uses `[scanner] mesh_overscan` (unset ⇒ auto) |
| `relative_reference_index` | – | `self.rri` | unset |
| `faulty_region_*` | none | supported | — |

`[scanner]`-side knobs the mesh reads, all at their defaults: `mesh_main_direction` = `x`, `mesh_overscan` = `−1`
(auto), `mesh_cluster_size` = `1`, `mesh_runs` = `1` (the vendor template writes `2`), `zero_reference_cluster_size`
= `1`.

Note for the record: the block's own comment justifies leaving `scan_overshoot`/`adaptive_margin` alone as "Klipper
ignores unknown options". Both are **known** options; `scan_overshoot` is simply a `rapid_scan`-path knob, so on this
printer it is inert rather than unknown. Same practical outcome, wrong reason — worth not repeating when the block is
next edited.

### §0.18.2 The hard defect: `mesh_min_y: 12` sits 5.22 mm outside the machine envelope

Sign convention, taken from the driver rather than assumed: **probe coordinate = nozzle coordinate + offset**.
`_collect_zero_ref` moves the toolhead to `[x − xo, y − yo]`, and the sample callback converts back with
`x += xo; y += yo` — the same sense as Klipper's `[probe]` (`ProbePointsHelper` does `x − offsets[0]`).

With `x_offset: 0.0`, `y_offset: 19.22` and the live envelopes (`[stepper_x] −10…155`, `[stepper_y] −2…152.5`):

* probe reach = Y `[−2 + 19.22, 152.5 + 19.22]` = `[17.22, 171.72]` in machine terms; and because the probed
  point's coordinate *is* the probe's coordinate, every row must also sit on the bed (`0…152.5`). The usable window is
  therefore **`[17.22, 152.5]`** — the **nozzle** limit binds the front (the first 17.22 mm of the bed is
  unreachable behind a 19.22 mm rear offset), the **bed edge** binds the rear;
* `_generate_path` with `dir = x` sets `range_perpendicular = [mesh_min_y − yo, mesh_max_y − yo]` =
  **`[−7.22, 120.78]`** and hands those straight to `toolhead.manual_move([x, y, None], speed)` (`~3514`);
* `−7.22 < position_min −2` ⇒ `MoveError.move_error()` → `Move out of range: 12.000 -7.220 …`
  (`toolhead.py:62-65`), and it fails on the **first** perpendicular, before any sample is taken.

This is sign-independent: had the operator meant the opposite sense (probe = nozzle − 19.22), reach would be
`[−21.22, 133.28]` and `mesh_max_y: 140` would break the *last* row at nozzle `159.22 > 152.5`. **A 128 mm Y mesh
cannot be placed at 12…140 either way.** The eddy at `y_offset: −0.75` had `y − (−0.75) = y + 0.75`, so its bottom
row sat at nozzle `12.75` and nothing ever complained — that is exactly why the verbatim copy looked harmless.

The config still *loads*: stock `bed_mesh`'s config-time checks are parse/ordering only (`bed_mesh.py:42-52`), and the
contradiction only appears when the path is generated. So a clean `config check` is **not** evidence here.

### §0.18.3 Why the driver's own overscan guard does not catch it

The auto-overscan (`_handle_mcu_identify`) inspects **only the aligned axis**:

```
dir = "x" → range = [mesh_min_x − xo, mesh_max_x − xo] = [12, 132], machine = [−10, 155], count = def_res_y
          → space    = 120 / 14 = 8.571
          → overscan = min(max(0, 12−(−10)) = 22, max(0, 155−132) = 23, 8.571+2 = 10.571) = 10.571 mm
```

So the lead-in is a healthy 10.571 mm and `corner_radius = min(step/2 = (128/14)/2 = 4.571, 10.571) = 4.571`; the
corner arcs stay at X `1.429…142.571`, inside the envelope (the count/space mismatch — `def_res_y` over the X range —
is a driver quirk that is moot at 15,15). **Nothing checks the perpendicular range**, which is where the `−7.22`
lives. Consequence: the guard cannot be relied on to reject a bad mesh; the perpendicular extremes have to be
computed by hand, as above.

One more driver detail that matters for what evidence we may trust afterwards: `_is_valid_position` has a
one-character typo — `self.min_y <= y <= self.min_y` (should be `max_y`, `scanner.py:3536`) — and its only caller is
the invalid-sample counter in `_sample_mesh` (`:3564`). So the `!! Encountered N invalid samples!` warning
**undercounts to near-zero**, and "0 invalid samples" must not be read as "the probe stayed over the bed". The
acceptance evidence after a fix is the two positive lines instead: `Sampled N total points over N runs` and
`Samples binned in N clusters`, plus a non-empty `bed_mesh` object — not the absence of a warning. (Cross-check: the
frame arithmetic above is corroborated by `_sample_mesh`, which does `min_x, min_y = self.min_x, self.min_y` and
`x += xo; y += yo`, i.e. `mesh_min` is probe-frame while the path is toolhead-frame.)

### §0.18.4 What is right and stays right

* **`zero_reference_position: 77.50, 76.25`** is *exactly* the vendor formula — `setup.py:298` computes
  `x_mid, y_mid = position_max/2` = `155/2, 152.5/2`, and `setup.py:479` writes it as `zero_reference_position`.
  Reachable in the probe frame (nozzle `77.5, 57.03`). **Do not touch it.**
* **The call chain reaches the scanner.** `Macro.cfg:250-251` is `BED_MESH_CLEAR` then a bare `BED_MESH_CALIBRATE`;
  `scanner.py:3246` does `method = gcmd.get("METHOD", "scanner").lower()` and only a non-`scanner` value falls
  through to `prev_gcmd`. No `METHOD=rapid_scan` survives anywhere in the live config (the eddy wrapper is retired,
  `cartographer.cfg:58-63`) ⇒ no bypass. `CLEAN_NOZZLE:80` also clears the mesh; harmless pre-print.
* **`probe_count: 15,15`** is legal for bicubic (stock guard needs ≥4) and the driver's own `min_res` floor is a
  no-op at 15.
* **`fade_target: 0`** keeps us out of `bed_mesh`'s "fade target out of range" branch (`bed_mesh.py:140-146` — it
  only runs when `base_fade_target is None`).
* `algorithm: bicubic`, `bicubic_tension: 0.5`, `split_delta_z: 0.0125`, `mesh_pps: 3,3`, `fade_start: 1`,
  `fade_end: 10` — all consumed by the real `bed_mesh` object after the scan, exactly as before.
* Cold mesh (`M104 S0`/`M140 S0` around it) is the operator's deliberate design, not an artefact of the copy.

Adjacent, not part of this answer: the `SAVE_CONFIG` block still carries the eddy-era `[axis_twist_compensation]
z_compensations` and the 15×15 `[bed_mesh default]` (`min_x 12.0 … max_y 139.96`). That profile is restored at klippy
start (`bed_mesh.py:1720`), so a stale eddy grid is live between boots until something clears it; `PRINT_START` clears
and re-scans, so prints are covered once the bounds are fixed.

### §0.18.5 The fix — applied in a guarded window; the window any new bounds must satisfy

**Correction to the first draft of this section** (written before the operator answered): it stated
`mesh_min_y ≥ 19.22 + margin` / `mesh_max_y ≤ 171.72 − margin`. Both numbers were confused. The correct constraint is
below; `19.22` is the *offset*, not a bound, and `171.72` is the axis limit, not the bed.

**Constraint window** (probe frame, `dir = x`; the probe's coordinate and the probed point's coordinate are the same
number): `mesh_min_y ≥ 17.22 + margin` (nozzle floor `−2` + offset `19.22`), `mesh_max_y ≤ 152.5 − margin` (bed edge;
the axis could reach `171.72` but the probe would be past the bed), `mesh_min_x ≥ −10`, `mesh_max_x ≤ 155`.
**Y was the only axis that had to move**; X `12…132` sits inside the envelope and already enjoys the 10.571 mm lead-in.

**The operator confirmed 2026-12-07: the Cartographer is physically 19.22 mm behind the nozzle** — the code's sense, so
the frame shifts **up** in Y. Applied, minimal: **`mesh_min: 12,12` → `mesh_min: 12, 20`**, nothing else touched
(`mesh_max` stays `132,140`; the span shrinks 128 → 120 mm at the front, which is unreachable anyway). Three comment
lines above it carry the arithmetic so the next editor does not "tidy" it back.

Rejected alternatives, for the record: keeping the 128 mm span (`12, 24` / `132, 152`) puts the last row 0.5 mm from the
bed's rear edge for no gain; the vendor-shaped 50 mm inset (`50,50` / `105,102.5`, `setup.py:298,307`) is offset-proof
by construction but throws away mesh area the operator had.

Unchanged by design: `zero_reference_position`, the `algorithm`/`fade_*` set, `horizontal_move_z` (stock `bed_mesh`
wants it), `scan_overshoot`.

### §0.18.6 Window evidence

| step | result |
|---|---|
| preconditions | klipper+moonraker active, `state=ready`, `homed_axes=''` (nothing in motion), base `683f61da…`/4016 B |
| snapshot | `cartographer.cfg.pre-meshbounds-20261207-232514`, `683f61da…`, 4016 B |
| builder | `.tmp/p801_apply.py`, fail-closed, 9/9 refusal matrix (`.tmp/p802_tests.py`): CRLF, no section, junk value, two `mesh_min`, wrong anchor, non-audited sha, already-applied, section-at-EOF; output deterministic `22b052eb…`/4282 B |
| install | payload == installed == `22b052eb…`/4282 B |
| restart | **one** stop (`rc=0`, inactive) → **one** start (`rc=0`), `NRestarts=0`, `ActiveEnterTimestamp 23:25:20` |
| readiness | `ready after 27s`, `state_message: Printer is ready` |
| running config (not the file) | `configfile.settings`: `bed_mesh.mesh_min=[12.0, 20.0]`, `mesh_max=[132.0, 140.0]`, `scanner.y_offset=19.22`, `mode=scan` |
| MCUs | 3 × `Configured MCU`, scanner `103 commands (CARTOGRAPHER 6.3.0)` |
| **path arithmetic** (from the running config) | first point `(12.000, 0.780)` (was `(12.000, −7.220)`), last `(132.000, 120.780)`; Y floor margin **2.780 mm**; `overscan 10.571`, `corner_radius 4.286`, arcs X `1.429…142.571` — **all inside the envelopes** |
| `can0` | still `UP` / `ERROR-ACTIVE`, untouched by the restart |
| `printer.cfg` | unchanged `7feaabab…`/18192 B — no `SAVE_CONFIG` yet, because no mesh has run |

**Anomaly recorded and classified:** this boot logged **5 × `mcu 'extruder_mcu': Wait for identify_response`** where the
adjacent boot had 0. It is **not** a link drop: `dmesg -T` shows **no USB event** at 23:25 (last USB activity 22:16), both
`1d50:614e` devices stayed enumerated (`…4F002800…` scanner, `…470062000B50475531373820` extruder_mcu), and all three
MCUs finished `Configured`. A per-boot census of all 35 boots in `klippy.log` shows the same identify-retry pattern
elsewhere and worse (boots 22/23/25/26 at 19:53–20:34: 17–18 retries; the `scanner` had 6–7 at lines 96221–96509), so
this is the known slow-CDC cold-start retry, distinct from the H36 **bus detach** signature (which always shows
`usb 5-1.4: USB disconnect` and never re-enumerates without a power cycle).

**Not run, deliberately:** `BED_MESH_CALIBRATE`. `scanner.calibrate()` does **not** guard on `model is None` (`:3361`) —
it goes straight to the path and the moves, and the scanner is still uncalibrated (`CARTOGRAPHER_CALIBRATE` never run),
so a scan now would fly at 150 mm/s with an unvalidated probing height. The mesh run stays in the operator's owed chain;
what this window proves is that the **bounds** can no longer abort it.

### §0.18.7 What this settles

* The bed-mesh block was **not** re-derived for the V4: the macro *call* was migrated, the *geometry* was not. That is
  the whole of the "copied verbatim from the eddy" problem, and it is one line wide.
* `[bed_mesh] horizontal_move_z` and `scan_overshoot` are **decorative** for the scan path — do not "align them to the
  vendor template" expecting an effect.
* New standing note for our sha discipline: the first successful scan calls `save_profile("default")`
  (`scanner.py:3792-3800`), i.e. **`SAVE_CONFIG` rewrites `printer.cfg` on its own.** After a mesh, the on-box sha
  changes with nobody editing it — take snapshots *after* a mesh run, and never read a changed sha as unexplained
  drift.
* Owed and unchanged: `CARTOGRAPHER_CALIBRATE` → `G28 Z` → fresh bed mesh → `SHAPER_CALIBRATE`, now with the bounds
  fixed first — and with the acceptance evidence to look for being the positive
  `Sampled N total points over N runs` / `Samples binned in N clusters` lines, not the absence of the
  (typo-broken) invalid-sample warning.
* One-line revert, if needed: `sudo cp -p ~/printer_data/config/cartographer.cfg.pre-meshbounds-20261207-232514
  ~/printer_data/config/cartographer.cfg` then one stop/start — back to `683f61da…`/4016 B (`mesh_min: 12,12`).

## §0.19 Calibration sequence derived from the installed driver, handed to the operator (task `01a223bf`, 2026-12-08)

State when the derivation started (Moonraker `printer.objects.query`, no motion): `homed_axes: 'xy'` — **Z is not homed** —
toolhead `[74.5, 72.5, 5.0]`, `scanner.model: None`, `last_sample: None`, `mode: scan`, `trigger_distance 2.0`,
extruder 28.09 °C / bed 24.07 °C, `[stepper_z] endstop_pin: probe:z_virtual_endstop`, `[safe_z_home]` present.
With `model: None` the scanner cannot home Z at all (`_update_thresholds` returns early when `dist_to_freq` is `None`,
`scanner.py:1764-1768`), so `G28` / `G28 Z` / `BED_MESH_CALIBRATE` are all blocked behind `CARTOGRAPHER_CALIBRATE`.
The order is not a preference; it is forced by the chicken-and-egg.

### §0.19.1 Two code facts that decide the procedure

* **The manual-probe branch deliberately lies about Z, and that is safe.** `_start_calibration` with `z` unhomed takes the
  `else` branch: `pos[2] = axis_maximum[2] - 2.0 - ceil(cal_ceil)`, `set_position(pos, homing_axes=[2, "z"])`,
  `forced_z = True` (`scanner.py:1614-1631`). With `position_max 161.5` and `cal_ceil 5.0` the printer will declare
  **Z = 154.5 and mark Z homed**, while the nozzle has not moved. Everything after that is relative: on `ACCEPT` the
  helper re-sets the kinematic frame to the accepted height, and `_calibrate` then computes
  `cal_min_z = touch_z - 0.1 + 0.1 = touch_z` and `cal_max_z = touch_z - 0.1 + 5.0 = touch_z + 4.9`
  (`scanner.py:1671-1674`). The absolute lie cancels; the **displayed Z number is meaningless during the jog** and must
  not be used to judge clearance.
* **`SKIP_MANUAL_PROBE=1` is a dead branch in this build.** It calls `_calibrate(..., cal_nozzle_z=None, manual_mode=False)`,
  and `_calibrate` then raises *"A calculated nozzle Z position is required if not in manual mode, this is an error in our
  code."* (`scanner.py:1675-1679`). So the touch is not optional here, regardless of how well Z is known.

### §0.19.2 The handed-over sequence (operator runs; I verify from Moonraker/logs, never by asking them to read numbers)

0. `CARTOGRAPHER_QUERY` — no motion. Expect `Last reading: <Hz>Hz, <T>C, no model` (`scanner.py:2151`). Confirms I2C/CAN
   liveness before anything moves. **Correction (§0.21):** this line first said `SCANNER_QUERY`, which is not a
   registered command; the prefix comes from the `sensor:` option, not from the `[scanner]` section name.
1. `CARTOGRAPHER_CALIBRATE` — response-curve fit, the step that creates the model. It declares `z 154.5`, marks `z`
   homed, moves the **nozzle** to `touch_location` at 40 mm/s, then enters Klipper's `ManualProbeHelper`.
   `touch_location` here is `zero_reference_position` = **(77.50, 76.25)** (`scanner.py:156-162`) — a *nozzle* target
   even though the same pair is a *probe* position for `[bed_mesh]`; the frame is re-applied later by
   `curpos[1] -= offset["y"]` (`:1690-1691`), which lands the nozzle at y 57.03 so the **probe** ends on 76.25.
   Operator jogs down with `TESTZ Z=-1` / `-0.1` until the nozzle just kisses the bed (paper drag), then `ACCEPT`
   (`ABORT` bails out cleanly). Then it is hands-off: it lifts to `touch_z + 4.9 + backlash_comp`, shifts to the probe
   spot, and descends at `cal_speed 1.0 mm/s` (~5 s) while streaming, fits a degree-9 polynomial on `1/freq`,
   sets `[scanner model default]`, re-applies the trigger threshold, sets the nozzle frame to `cal_floor 0.1`, hops 5.1,
   and prints `Scanner calibrated at ... from ... to ..., speed 1.00 mm/s, temp ...C` (`scanner.py:1687-1760`).
   Expect a `SAVE_CONFIG` prompt at the end — the model is **dirty config**, not yet on disk.
2. `SAVE_CONFIG` — writes the model block and restarts klippy (second controlled restart). `printer.cfg` sha will change
   from `7feaabab…`/18192 B with nobody editing it. Wait for `Printer is ready`.
3. `CARTOGRAPHER_QUERY` — now expect a real distance in mm instead of `no model` (originally written here as
   `SCANNER_QUERY`; that name is not registered — see §0.21).
4. `G28` — full home; X/Y to their endstops, then `[safe_z_home]` `home_xy_position: 76.2, 76.2` → probe at
   (76.2, 95.42), on the bed, so the Z home is now legitimate.
5. *(optional, cheap, improves Z repeatability)* `CARTOGRAPHER_ESTIMATE_BACKLASH`.
6. `BED_MESH_CALIBRATE` — the bounds are already fixed (§0.18), first path point is probe-frame `(12.000, 20.000)` →
   nozzle `(12.000, 0.780)`. Acceptance evidence is the **positive** `Sampled N total points over N runs` and
   `Samples binned in N clusters` lines; the absence of `!! Encountered N invalid samples!` proves nothing
   (`_is_valid_position` typo, §0.18.3). A successful scan calls `save_profile("default")` → **another** `SAVE_CONFIG`
   prompt, otherwise the mesh is lost on the next restart and the stale eddy-era 15×15 `[bed_mesh default]` survives.
7. `SHAPER_CALIBRATE` — separate job on the H36 accelerometer (PA4 stage-1), unaffected by the scanner; do it after the
   mesh, not as part of the probe chain.

**Not done by me:** nothing was executed on the printer. No config was touched in this task; the only live mutations are
the ones the operator's `SAVE_CONFIG` will perform. Owed after the run: capture the model block, the fresh
`[bed_mesh default]`, and the post-`SAVE_CONFIG` shas — and re-snapshot `cartographer.cfg.pre-*` **after** a mesh, not
before (§0.18.6).

## §0.20 Incident: klippy shutdown inside `CARTOGRAPHER_CALIBRATE` — the calibration succeeded, the plugin crashed on the first enriched sample (2026-12-08)

Operator report: "Klipper shutdown during calibration." Forensics are read-only (`p822`–`p828`, all exit 0); nothing was
executed on the machine and no config was edited.

### §0.20.1 What actually happened, in order

1. `CARTOGRAPHER_CALIBRATE` ran the manual-probe path exactly as §0.19 predicted: forced `z = 154.5`, nozzle moved to
   `(77.500, 76.250)`, operator jogged down to `32.000`, `ACCEPT`.
2. The scan ran clean: `z 36.900 -> 32.000` at `1.00 mm/s`, 61 samples in
   `/tmp/scanner-calibrate-20261207_234923.csv` (89912 B), frequencies 458891→424814 Hz.
3. It printed **`Scanner calibrated at 77.500,57.030 from 32.000 to 36.900, speed 1.00 mm/s, temp 26.02C`** and staged
   the model: `model_range: 0.100000,5.000000`, `model_fw_version: CARTOGRAPHER 6.3.0`, 35 coefficients.
4. It applied the threshold, set the nozzle frame to `cal_floor 0.1` and zhopped to ~5.0.
5. **One more streaming sample was enriched with the model now present** →
   `TypeError: Scanner._handle_connect.<locals>.get_z_compensation_value() missing 1 required positional argument: 'pos'`
   at `scanner.py:1831` → unhandled exception → `Transition to shutdown state: Unhandled exception during run`.
6. `MCU 'scanner' shutdown: Command request` and `MCU 'mcu' shutdown: ...` are the **consequence**, not the cause:
   klippy's shutdown path sends the MCU `emergency_stop`, whose handler in `src/basecmd.c:349` is
   `shutdown("Command request")`.

So the probe produced a valid model and the geometry was right. The crash is a plugin defect that fires *after* the model
exists, which is why nothing before tonight ever hit it.

### §0.20.2 Root cause

`_enrich_sample` does `sample["dist"] -= self.mod_axis_twist_comp(pos)` only when `dist is not None` (`scanner.py:1829-1831`).
`mod_axis_twist_comp` is installed in `_handle_connect`:

* `:1283` `if hasattr(axis_twist_comp, "get_z_compensation_value")` — this Klipper (`v0.14.0-7-ge6c3e65f`) **does not have
  that method**. Modern Klipper applies twist compensation on the `probe:update_results` event instead
  (`axis_twist_compensation.py:53-76`), so the check is a stale capability probe and the fallback should not run at all.
* `:1287` `self.raw_axis_twist_comp = self.mod_axis_twist_comp` — assigns **None**, then `:1306` calls
  `self.raw_axis_twist_comp._update_z_compensation_value(temp)`.
* `:1294-1308` the `manual_probe.ProbeResult` variant is defined as **`def get_z_compensation_value(self, pos)`** — a
  stray `self` on a *nested plain function* that is then called with one argument, so `pos` binds to `self` and the real
  `pos` is missing. This is the exact TypeError in the log.

Three defects in one block; the first one is the only one that had to be true. Worth reporting upstream (internal repro
bundle, still not posted).

### §0.20.3 Why disabling `[axis_twist_compensation]` is the minimal correct fix tonight

`probe_pressure.cfg:86` has an `[axis_twist_compensation]` section with **no `z_compensations:`** — it is configured but
never calibrated. Stock `_update_z_compensation_value` guards `if self.z_compensations:` (`axis_twist_compensation.py:60`),
and both `probe_pressure._get_axis_twist_z_compensation` (`probe_pressure.py:126-133`) and `[axis_twist_pressure]`
(`axis_twist_pressure.py:16-18`) return 0. when the object is absent. Therefore **disabling the section is a functional
no-op today** (zero compensation everywhere already) and it makes the crash path unreachable — `mod_axis_twist_comp`
stays `None` and the subtraction is skipped.

It must be re-enabled only together with (a) a real `AXIS_TWIST_COMPENSATION_CALIBRATE` and (b) a fix for the plugin
defect; otherwise the same TypeError returns the moment a model exists.

### §0.20.4 Collateral state

* The model is **lost**: `configfile.set` stages it, `SAVE_CONFIG` writes it, and the crash beat the operator to it.
  `printer.cfg` is still `7feaabab…`/18192 B with 62 `#*#` lines, so no model block landed. Re-run needed (~5 mm of
  jogging this time, the nozzle is physically ~5 mm above the bed at `(77.5, 57.03, 5.0)`).
* The head is parked at `(77.5, 57.03, 5.0)` with a *correct* z frame from the finished calibration, but a restart clears
  homing, so nothing may move in Z until the next `CARTOGRAPHER_CALIBRATE` / `G28`.
* Observed and out of scope: `axis_twist_pressure.py:132` is inverted (`if calibrater.results is not None: return 0.`),
  i.e. it drops compensation exactly when results exist. Noted for whoever owns that module; not touched.

## §0.21 Calibration PASSED, model persisted, crash path gone — plus a naming correction I owe the operator (2026-12-08)

Operator: "it calibrated. `SCANNER_QUERY` gives an unknown command error." Forensics `p829`/`p830`, read-only.

### §0.21.1 The naming error was mine, in §0.19.2

`SCANNER_QUERY` does not exist. The driver registers its commands as `self.name.upper() + "_..."`, and `self.name` is the
**`sensor:` option** (`sensor: cartographer`), not the section name. So the whole family is `CARTOGRAPHER_*`:
`CARTOGRAPHER_QUERY`, `_CALIBRATE`, `_TOUCH`, `_MODEL_LIST/SELECT/SAVE/REMOVE`, `_ESTIMATE_BACKLASH`,
`_THRESHOLD_SCAN`. The object is still `[scanner]`, and `[scanner]`'s status keys are still `scanner.*` — the section name
and the command prefix are simply different strings. §0.19.2 items 0 and 3 are corrected in place rather than silently
rewritten, because the operator acted on the wrong text.

### §0.21.2 Result of the re-run: everything we wanted

* `Scanner calibrated at 77.500,57.030 from 140.500 to 145.400, speed 1.00 mm/s, temp 26.40C` — clean, no exception.
* `SAVE_CONFIG` wrote `printer.cfg` and made its own backup (`printer-20261208_000651.cfg`).
  `printer.cfg` is now **`6263e5de…`**, 72 `#*#` lines, and `#*# [scanner model default]` with `model_coef` is on disk.
* `[axis_twist_compensation]` is commented at `probe_pressure.cfg:86` (`fa8e0c47…`), and the **running** config confirms
  it: `configfile.settings` has no `axis_twist_compensation` key.
* **The crash is gone and the model works**: `scanner.last_received_sample.dist = 4.981302089277267` — an enriched,
  model-backed sample with `mod_axis_twist_comp is None`, which is the exact code path that raised the TypeError in
  §0.20. `Printer is ready`, no shutdown.
* Live scanner config for reference: `mode scan`, `probe_speed 5`, `speed 5`, `samples 5` (`median`, tolerances
  0.2/retries 4), `trigger_distance 2.0`, `backlash_comp 0.5`, `x_offset 0.0`, `y_offset 19.22`,
  `safe_z_home {home_xy_position: [76.2, 76.2], z_hop 5.0}` — no `[probe]` section is required; the plugin registers the
  `probe` object itself.

### §0.21.3 Remaining chain (operator)

`CARTOGRAPHER_QUERY` (expect a mm reading) → `G28` (`homed_axes` is empty after the SAVE_CONFIG restart) →
`BED_MESH_CALIBRATE` → `SAVE_CONFIG` again, because the mesh profile is saved the same staged way and the stale
eddy-era 15×15 `[bed_mesh default]` must be replaced. `CARTOGRAPHER_ESTIMATE_BACKLASH` stays optional.

Note for the record: this run's touch landed at machine z `140.500` (i.e. ~14 mm of jogging), whereas the crashed run's
was `32.000` (~122 mm). Same command, same forced `154.5` start — the only variable is how high the gantry was left. The
jog length is therefore never a red flag; the declared Z is meaningless both times.

## §0.22 Incident: klippy shutdown in `G28` at the Z home — the shared USB hub reset and took both toolhead MCUs (2026-12-08 00:10:20)

Operator: "Klipper shutdown during homing, when it tried to home z." Read-only forensics `p831`–`p836`.

### §0.22.1 The kernel log is unambiguous

```
[304.355908] usb 6-1.2: USB disconnect, device number 3     <- V4     (serial 4F002800…)
[304.371970] usb 6-1.4: USB disconnect, device number 4     <- H36    (serial 470062000B5…)
[304.575201] usb 6-1:   reset full-speed USB device number 2 using ohci-platform
[305.087119] usb 6-1.2: new full-speed USB device number 5  -> ttyACM2
[305.311120] usb 6-1.4: new full-speed USB device number 6  -> ttyACM3
```

Both children drop **16 ms apart**, then the hub device itself is reset, then both re-enumerate ~1 s later on new
device numbers. No `over-current`, no `error -71`, no descriptor failure. `6-1` is the QinHeng `1a86:8091`, 12 Mbps,
**4-port hub on the CB1 camera header**, and both toolhead MCUs sit behind it. This is the standing topology weakness
noted in the memory index, but this is the first time it took **both** devices: the previous three boots have
**0 USB disconnects**, so this is a new, one-off hub-level event, not a chronic one.

### §0.22.2 How Klipper reacted (all correct, none of it a defect)

* klippy clock is `time.monotonic()`, i.e. host uptime, so `Stats 304.3` == kernel 304.3 == 00:10:20. The freeze and the
  kernel event are the same instant. The last good sample before it: `Last reading: 3898874.63Hz, 26.38C, 4.98530mm`
  at 00:10:0x.
* The first sign is on the *other* link: `extruder_mcu` `send_seq=2485 receive_seq=2484 bytes_retransmit=16 rto=0.100` at
  304.3, then both links freeze (`bytes_read`/`send_seq` stop advancing, `upcoming_bytes` climbs).
* The Z home had the scanner bulk stream armed, so klippy's `_stream_timeout` fired
  (`scanner.py:1852-1858`, `msg = "Scanner sensor not receiving data"` → `invoke_shutdown`) → shutdown at 307.3.
  `MCU 'extruder_mcu': No communication with MCU` is the same event seen from the other side.
* `buffer_time` 1.064 and `print_time` still advancing confirm a homing move was in the planner. Steppers were disabled
  by the shutdown; the head position is therefore only known approximately — **check the nozzle and gantry physically
  before the next `G28`.**

### §0.22.3 Recovery and retry

The devices came back on their own, but klippy still holds the dead fds and there is no supervisor in the path, so
`FIRMWARE_RESTART` cannot help — a **full klipper restart** is required. Nothing was lost this time: the model is in
`printer.cfg` from the 00:06:51 `SAVE_CONFIG`.

Retry order unchanged: restart → `CARTOGRAPHER_QUERY` → `G28`. If the hub drops again at the same point, the mitigation
is a load split (move the V4 to a different CB1 port so one hub failure cannot take both MCUs, or feed the hub from a
dedicated 5 V supply) — that is a bench decision, not a config change. Until then, `BED_MESH_CALIBRATE` is the riskiest
step in the chain, because it streams continuously for minutes.

## §0.23 EBB36 Gen2 migration research: fact sheet, H36 IO diff, loadcell ADC path (read-only, 2026-12-08)

Task `01a25928`. Sources pulled: (1) `github.com/bigtreetech/EBB` `EBB_GEN2/EBB36_GEN2` — official
`sample-bigtreetech-ebb36-gen2-v1.0.cfg` + `Hardware/BIGTREETECH_EBB36_GEN2_SCH.pdf` (5 sheets, text extracted);
(2) `canbus.esoterical.online/.../BigTreeTech EBB36 Gen2/README.html`; (3) `global.bttwiki.com/EBB36_GEN2.html`.
Supporting: TI `ads1120.pdf` + `ti.com/product/ADS1120`, and Klipper `v0.14.0` source (`load_cell.py`, `ads1220.py`,
`ads1x1x.py`, `hx71x.py`, `cs1237.py`).

**Two caveats about this section.** (i) The CB1 was unreachable during the research (TCP/22 timing out, host likely down
for the H36 work), so §0.23.3 uses the `Live Printer/config` snapshot: `printer.cfg` `7feaabab…`/18192 B — that is the
pre-`SAVE_CONFIG` file; the live one is `6263e5de…` with the model block appended. Pins are unchanged by that save, so the
inventory stands, but the drift is real and must be re-verified before any migration window. (ii) Everything below is
read-only research; no box writes, no config changes, nothing flashed.

### §0.23.1 A. EBB36 Gen2 fact sheet

| Item | Fact | Source |
|---|---|---|
| MCU | **STM32G0B1CBT6**, Cortex-M0+, 64 MHz, LQFP48, 128 KB flash | wiki spec; schematic U4 "STM32G0B1CBT6" |
| Klipper pre-flashed? | **UNKNOWN** — none of the three sources says whether the board ships with Katapult, with a BTT bootloader, or blank. Treat first bring-up as a DFU job and verify by USB enumeration | all three silent (checked) |
| Flash layout | `No bootloader` → app at `0x08000000`; `8KiB bootloader` (Katapult) → app at `0x08002000` | wiki menuconfig rows |
| Katapult / first flash | DFU: power off, **remove** the USB/CAN jumper (USB mode), USB from host to the *adapter* Type-C, hold BOOT, tap RST, count 5, release BOOT; then `make flash FLASH_DEVICE=0483:df11`. Afterwards Katapult over CDC | esoterical "DFU" steps 1-7 |
| Stepper drivers | **1× TMC2209**, UART, 2 A max, flyback+ESD TVS per coil, onboard NTC under the driver | wiki "Motor Interface" |
| Onboard accelerometer | **LIS2DW12TR** (schematic U12), SPI2: `cs PB1`, `sck PB10`, `miso PB2`, `mosi PB11` | schematic sheet 1; sample cfg `[lis2dw]` |
| Heater outputs | 1× HE0, 120 W (24 V / 5 A), flyback protected, fused on the adapter board, screw terminals | wiki "Heater Interface" |
| Thermistor inputs | 1× external TH0 (`PA3`, 2 kΩ pull-up, PT1000 or NTC) **plus** 1× onboard driver NTC (`PA0`, 2 kΩ) | wiki + sample cfg `[extruder]`/`[temperature_sensor EBB36]` |
| Fan outputs | `FAN0 PD3`, `FAN1 PA5` (2-pin) and `FAN2 PD2` + **tach `PA4`** (3-pin). Per-fan **5 V/24 V jumpers**, and FAN0/FAN2 jumpers are **reversed pin order** | wiki "Fan Interface"; sample cfg |
| Fan current | 24 V: 1 A per output. 5 V: 1.5 A total across all three. 5 V peak 1.5 A on the mainboard rail | wiki "Notes" |
| RGB | 1× 3-pin, buffered to a **full 5 V swing**, pin `PC7`, ESD + Schottky clamp | wiki "RGB Interface"; sample cfg |
| Switch inputs | **Filament `PD0`**, **Endstop `PA15`**, both pulled to 3.3 V, ESD/Zener/current-limit protected | wiki "Switch Interface" |
| Probe port | multiplexed MicroProbe / BLTouch / 24 V inductive; `PB8` sensor, `PB5` servo; 5 V/24 V jumper. **The servo pin has no protection by design** | wiki "Probe Interface" |
| Extra output | `PA2` single pin ("Output" connector) | sample cfg `[output_pin OUTPUT_PIN]` |
| I²C | dedicated port, **10 kΩ pull-ups to 3.3 V**, 5 V + GND on the same header; sample cfg shows `i2c3_PA7_PA6` (hardware) *and* `i2c_software_scl_pin: PA7` / `sda: PA6` | wiki "I²C Interface"; schematic P6; sample cfg |
| USB | native STM32 FS device on `PA11/PA12` **plus** `TUSB212RWBR` redriver (U9), `FE1.1S` 4-port hub (U10) and 2× `FSUSB42MUX` (U5/U8) | schematic sheet 5 |
| Passthrough | `P7` 4-pin `5V/GND/OUT_DM/OUT_DP`, a **USB downstream port of the on-board FE1.1S hub** in USB mode | wiki ("the passthrough port will adapt"); schematic P7/U10 |
| CAN | `PB12/PB13`, jumper select, optional 120 Ω termination jumper, JST-XH (CAN only — not for USB) | wiki |
| Power | adapter board **mandatory**; 24 V via XT30/AMASS 2+2 (`P8`); `LN5016` buck → 5 V, `RT9020-33` → 3.3 V; **the adapter's Type-C cannot power the board** | wiki; schematic sheets 4-5 |
| Environment | tested to a 75 °C chamber; fan recommended above 60 °C | wiki |

**"Same slow-CDC class as our scanner/H36?"** Yes in kind — the G0B1's USB is the same full-speed (12 Mbit) native device
peripheral class as the G431 on the H36, so per-device throughput is no better. What *is* different is the electrical
path: an on-board **TUSB212 redriver**, a deliberate hub topology, and (per the wiki) "signal boosters to ensure rock
solid USB connectivity". That is a genuine improvement over the H36's bare trace, but it is not a fix for the
**hub-level** reset seen in §0.22 — see §0.23.6.

### §0.23.2 B. What the H36 is actually doing today (`extruder_mcu`, H36 Combo V2, G431CBT6)

| Function | H36 pin | Config location |
|---|---|---|
| X endstop | `PB3` (IO.0), pull-up, no invert | `[stepper_x] endstop_pin: ^extruder_mcu:PB3` |
| Extruder step/dir/en | `PB9` / `PC15` / `!PC14` | `[extruder]` |
| Extruder TMC2209 UART | `PB6`, `run_current 0.7`, `sense_resistor 0.110`, `stealthchop_threshold 0` | `[tmc2209 extruder]` |
| Heater HE0 | `PB13` | `[extruder] heater_pin` |
| Hotend thermistor TE0 | `PA3`, 2 kΩ | `[extruder] sensor_pin` |
| Driver NTC | `PA0`, **4.7 kΩ** pull-up | `[temperature_sensor driver_temp]` |
| Hotend fan PWM | `PB12` | `[heater_fan hotend_fan] pin` |
| Hotend fan tach | `PB14`, **no `^`** (internal pull-up deliberately off) | same section, `tachometer_pin` |
| Part cooling ×2 (paralleled) | `PB2` + `PB0` | `[multi_pin part_cooling_pins]` |
| Toolhead LEDs | `PB5`, 3× WS2812 | `[neopixel toolhead_leds]` |
| Plimsoll load cell (ADS1220, soft SPI) | `CS PA14`, `DRDY PA1`, `SCLK PB7`, `MOSI PA13`, `MISO PA15` | `[load_cell plimsoll]`, `sample_rate 330`, `gain 128`, `counts_per_gram 127.5427` |
| ADXL345 | *parked*: `CS PA4`, `SCLK PA5`, `MOSI PA7`, `MISO PA6` (commented "BISECT stage 1") — the live accel is on the **Cartographer** (`[adxl345] cs_pin: scanner:PA0`) | commented block |
| Toolhead MCU temp | internal `temperature_mcu` | `[temperature_sensor toolhead_mcu…]` |
| EXP1 header (alias map) | `PA8, PC9, PA10, PA9, PC11, PC10, PD8, PC12` | `[board_pins]` |
| EXP2 header (alias map) | `PB14, PB13, PC7, PB12, PC6, PB15, PC8, RST` | `[board_pins]` |

Not on the toolhead: main MCU is `canbus_uuid 570424c137dd` (H743); Y endstop `^PD1`; Z endstop `probe:z_virtual_endstop`
(Cartographer); filament runout switch `PB2` on the **main** MCU — same pin number as the H36's part-cooling pin, but a
different chip, so no conflict.

#### Comparison

| Function | H36 today | EBB36 Gen2 | Verdict |
|---|---|---|---|
| X endstop | `PB3` (IO.0 connector) | `PA15` (Endstop connector) | **fits**, needs a re-terminated 2/3-pin plug |
| Extruder stepper | `PB9/PC15/PC14` | `PB14/PA8/PB6` | **fits**, config-only |
| TMC2209 UART | `PB6`, sense 0.110 | `PB3`, sense **UNKNOWN** (verify board revision) | **fits**, verify `sense_resistor` |
| Heater | `PB13` | `PB4` | **fits** |
| Hotend thermistor | `PA3`, 2 kΩ | `PA3`, 2 kΩ | **fits**, no change |
| Driver NTC | `PA0`, **4.7 kΩ** | `PA0`, **2.2 kΩ** + onboard NTC | **fits**, `pullup_resistor` must change to 2200 and the type to match BTT's sample |
| Hotend fan + tach | `PB12` + tach `PB14` | `FAN2` = `PD2` + tach **`PA4`**, 3-pin | **fits**; the EBB tach assumes 100 % duty — ours is `fan_speed: 1`, so OK. Whether `PA4` carries an internal pull-up is **UNKNOWN** (the same trap that cost us days on `PB14`) |
| Part cooling ×2 | `PB2`+`PB0` in parallel | `FAN0 PD3` + `FAN1 PA5`, separate outputs | **fits**, better: two outputs instead of one paralleled pair; use `[multi_pin]` to keep one klipper pin |
| Neopixel ×3 | `PB5`, 3-pin | `RGB PC7`, 3-pin, buffered 5 V | **fits**, verify the strip is 5 V and the connector pin order |
| Load cell | ADS1220 soft-SPI, 5 pins | **no 5-pin header**; free pins are `PA2`, `PD0`, `PA6/PA7` (I²C), `PB5` (unprotected) | **GAP** — see §0.23.4 |
| ADXL345 | parked | onboard LIS2DW (`PB1/PB2/PB10/PB11`) | **not needed** — accel lives on the Cartographer |
| Toolhead MCU temp | internal | internal | **fits** |

### §0.23.3 C. Gap list

1. **Load cell (the only hard gap).** The ADS1220 needs 5 signals. The EBB36 exposes: `PA2` (Output, 1), `PD0` (Filament,
   1), `PA6`/`PA7` (I²C, 2), `PB5` (servo, 1, explicitly unprotected). That is 5 usable pins **but** across four different
   connectors, and `PB8` sits behind an opto-coupler with a jumper-selected (5 V or 24 V) pull-up rail, so it must be
   treated as a probe input rather than a general GPIO. See §0.23.4 for the ranked
   answer; the best one depends on where the load cell physically lives.
2. **Fan current budget.** H36 drove the two part-cooling blowers as one paralleled pair, which is a hint that a single
   H36 output could not carry them. The EBB36 gives two outputs but the **total 24 V fan budget is 1 A per output and
   1.5 A peak on the 5 V rail**, and the wiki is explicit that all three outputs share limits. Measure the blowers before
   committing (`UNKNOWN` today).
3. **Fan jumper pin order.** FAN0 and FAN2 voltage jumpers are **reversed relative to each other** on the silkscreen.
   Wrong jumper = 24 V onto a 5 V fan. This is a documented burn hazard; it belongs in the migration checklist.
4. **No BLTouch/probe port needed** — the Cartographer is USB on the passthrough. That frees `PB8`/`PB5`, but see (1).
5. **Nothing else is missing.** One endstop, one heater, one thermistor, one stepper, three fans, RGB, I²C, USB, CAN all fit.

### §0.23.4 D. Loadcell ADC feasibility

**(a) "mini ADS1120 on the EBB36 I²C pins" → NO, twice over.**
* The ADS1120 is **SPI-only**. TI's own device-comparison table in the ADS1120 datasheet lists the ADS1120 interface as
  `SPI`, and the I²C members of that family are the **ADS1119 / ADS1219 / ADS112C04 / ADS122C04** (`ads1120.pdf`, device
  comparison table; also `ti.com/product/ADS1120` "Interface type: SPI"). There is no ADS1120 I²C mode to enable.
* Even if it had I²C, Klipper `v0.14.0` `[load_cell]` accepts only `hx71x` (`hx711`/`hx717`), `ads1220`, `cs1237`,
  `ads131m0x` (`load_cell.py` sensor factory). There is **no I²C sensor type** in `[load_cell]` at all, so the I²C route
  is blocked in software as well as hardware.

**(b) "ADS1120 over the EBB36 SPI bus" → NO without a new driver, and the pins are not exposed.**
* Klipper's `ads1220.py` is ADS1220-specific: `WREG_CMD 0x40`, `RREG_CMD 0x20`, 4-bit register select, 24-bit samples.
  The ADS1120 uses 16-bit commands with an 8-bit payload and a different register map, so the driver cannot talk to it.
* The only SPI bus on the board is `spi2` and its four pins are consumed by the onboard LIS2DW (`PB1/PB2/PB10/PB11`), which
  are not broken out to a header. Reusing them means desoldering U12 and microsoldering, plus a fifth wire for `DRDY`
  (the LIS2DW footprint has no data-ready line). Possible for an expert, not a migration plan.
* Therefore the correct move on the SPI side is **stay with an ADS1220-type device** (24-bit, 2 kSPS, SPI, klipper-native)
  and solve the *pin* problem, not the chip problem.

**(c) Ranked alternatives**

| Rank | Option | Pins needed on EBB36 | Klipper driver | Rate | Verdict |
|---|---|---|---|---|---|
| 1 | **Keep the load cell off the toolhead** — wire the ADS1220 to the main H743 MCU | main-board header (5) | `ads1220` (native) | 330 SPS as today | Best *if* the sensor is really bed-mounted: the config comment in `[load_cell plimsoll]` already calls it a "**bed** load cell", in which case putting it on the toolhead board was always an accident of convenience. Needs a free 5-pin header on the OEM mainboard — `UNKNOWN`, must be checked. |
| 2 | **CS1237 board** on the I²C header used as plain GPIO | 2 (`PA6`,`PA7`) + 5 V/GND from the same header | `cs1237` (native, in-tree) | 10 / 40 / **640** / 1280 SPS | Cleanest toolhead-side option: one 4-pin connector, no soldering. 640 SPS is enough for slow Z-offset probing; it is **not** a tap sensor. |
| 3 | **HX717** on the I²C header as GPIO | 2 + 5 V/GND | `hx71x` (`hx717`) | 320 / 80 / 20 / 10 SPS | Same wiring, 24-bit, native driver. 320 SPS max is *below* today's 330 SPS. |
| 4 | **ADS122C04** (TI's I²C twin of the ADS1220: 24-bit, 2 kSPS, 4-ch, I²C) | 2 (`PA6`,`PA7`) | **none** — would need a new ~150-line module | 2 kSPS | Best *hardware* fit for the I²C port and the only option that keeps today's rate/behaviour; costs a driver. Note the ADS122C04 is **not** a drop-in for `ads1220.py`. |
| 5 | **ADS1115 / ADS1015** on I²C | 2 | `ads1x1x` (native) | 128-860 SPS | **Not usable as a load cell**: `ads1x1x` is a generic ADC pin source, not a `[load_cell]` sensor. Fine for an aux temperature/analog input only. |
| — | ADS1120 (any transport) | — | none and incompatible | — | Rejected by (a)/(b). |

Note for every option: `[load_cell]` requires the ADC to be on the **same MCU** (`hx71x.py`/`cs1237.py` raise if
`sclk_pin['chip']` differs from `dout_pin['chip']`), so "put an I²C ADC on another board and read it remotely" is not a
path either.

### §0.23.5 E. Proposed target map + migration checklist + risks

Target (USB transport, one cable, Cartographer on the passthrough):

| Function | EBB36 Gen2 | Config delta |
|---|---|---|
| MCU | `[mcu extruder_mcu] serial: /dev/serial/by-id/usb-Klipper_stm32g0b1_<serial>-if00` | **keep the section name `extruder_mcu`** so every existing `extruder_mcu:` pin reference stays valid |
| X endstop | `PA15` | `endstop_pin: ^extruder_mcu:PA15` |
| Extruder | `PB14` / `PA8` / `!PB6` | step/dir/en |
| TMC2209 | UART `PB3`, `sense_resistor` per board (verify) | uart_pin; resistor only if different |
| Heater / thermistor | `PB4` / `PA3` | `heater_pin` |
| Driver NTC | `PA0`, **pullup 2200** | `pullup_resistor: 2200`, thermistor type per BTT sample |
| Hotend fan + tach | `PD2` + `PA4` | `pin`, `tachometer_pin` (and `tachometer_ppr`/`poll_interval` re-verify) |
| Part cooling | `PD3` + `PA5` via `[multi_pin]` | update the two pins |
| LEDs | `PC7` | neopixel `pin` |
| Accel | unchanged — Cartographer `scanner:PA0` | none |
| Load cell | per §0.23.4 decision | pending |
| `[board_pins]` EXP1/EXP2 aliases | delete (H36-only) | cleanup |

Migration window checklist: snapshot `printer.cfg`/`cartographer.cfg`/`probe_pressure.cfg` with timestamped backups and
keep the H36 config as a named fallback file; flash/verify the EBB36 and confirm the `by-id` path before touching pins;
change the toolhead block only; set every fan jumper to match the fan's voltage **after** checking the reversed FAN0/FAN2
ordering; never have USB and CAN connected at the same time (wiki: host damage); verify `sense_resistor`; run
`QUERY_ENDSTOPS`, `PID_CALIBRATE`, `CARTOGRAPHER_QUERY`, then a guarded `G28` before any mesh.

Risks: (1) first-flash path is DFU and the factory state is `UNKNOWN`; (2) the adapter board is mandatory and the Type-C
cannot power the board — 24 V must come from the XT30; (3) the 1 A/24 V fan budget with two blowers on one harness;
(4) the reversed fan jumpers; (5) the load cell gap is unresolved; (6) **this migration does not by itself fix the
§0.22 shutdown** — that was a *hub-level* reset of the external QinHeng 4-port at `usb 6-1`. What it does fix is the
topology: with the Cartographer behind the EBB's own passthrough, the toolhead needs **one** USB cable and the external
hub leaves the toolhead path entirely. That is a real reduction in failure surface, but it moves the Cartographer behind
the EBB's FE1.1S hub — one more hop, never a guarantee.

### §0.23.6 F. Open questions for the operator

1. **Which exact "mini ADS1120" board?** Link or photo. The verdict in §0.23.4 (a) is chip-level and holds either way,
   but if the board is actually an ADS1220/ADS122C04 the answer changes completely.
2. **Where is the load cell physically mounted** — toolhead/nozzle force, or the bed? `[load_cell plimsoll]`'s own comment
   says "bed load cell", which would mean it should move to the main H743, not the toolhead.
3. **Must the hotend fan tach survive?** It fits (`FAN2 PA4`), but we should verify `PA4` has no internal pull-up before
   the window, given the `PB14` history.
4. **CAN as a fallback transport?** The H743 already runs `can0` and the EBB36 has CAN on `PB12/PB13` with termination.
   A CAN toolhead would remove USB from the toolhead path entirely and is arguably the most robust answer to §0.22 — but
   it is a different flashing/bring-up job and needs the adapter's JST-XH harness.
5. **Part-cooling blower current** (per fan, at 24 V) to check the 1 A budget.
6. **Is the toolhead LED strip 5 V WS2812** and does it fit a 3-pin RGB header?

---

## §0.24 Loadcell re-verify with the CORRECTED board — `mulcmu/Plimsoll` `mini_ads1220` (ADS1220) on the EBB36 Gen2 (read-only, 2026-12-08)

Task `01a25935`. **Supersedes §0.23.4 on the loadcell question; corrects one row of §0.23.1.** Sources, all read this
session: `github.com/mulcmu/Plimsoll` — repo-root `README.md` (2 726 B, quoted verbatim below), the `mini_ads1220/` file
listing via the GitHub API, `mini_ads1220-schematic.pdf` (416 075 B, text-extracted, 1 sheet), `plimsoll.kicad_sch`
(724 011 B, parsed for connector geometry); `wiki.fysetc.com/docs/H36-Combo-V2` (307 402 B); `global.bttwiki.com/EBB36_GEN2.html`
and BTT's own `EBB_GEN2/EBB36_GEN2/sample-bigtreetech-ebb36-gen2-v1.0.cfg`; and the Klipper `v0.14.0-7-ge6c3e65f` sources
already deployed on the CB1 (`klippy/extras/ads1220.py`, `klippy/extras/load_cell.py`). **No printer access was required and
none was attempted: no box writes, no config changes, no flashing, nothing pushed.**

**Headline, three lines.**

1. **The device was mis-identified in §0.23.4, favourably.** It is not "an ADS1120 on I²C"; it is `mini_ads1220`, built on
   the **ADS1220** — the exact chip Klipper's native `[load_cell] sensor_type: ads1220` already drives on the H36 today.
   Every chip-level objection in §0.23.4 evaporates, and **there is no new driver to write**.
2. **The obstacle is pins, not software.** A faithful H36→EBB36 migration leaves **four** wireable GPIOs free
   (`PA6`, `PA7`, `PB5`, `PD0`); this board needs **five** signals. Exactly one pin has to be bought somewhere (§0.24.4).
3. **The upstream H36-V2 example is wrong**: its `spi_software_mosi_pin: PB13` is the **hotend heater** on a V2, and its
   three `spi_software_*` lines omit the `toolhead:` prefix. Our live `[load_cell plimsoll]` holds the correct V2 mapping.
   Do not copy the README block.

### §0.24.1 Item 1 — the board, verbatim from the repository

`mini_ads1220/` contains: `mini_ads1220-schematic.pdf` (416 075 B), `plimsoll.kicad_sch`, `mini.jpg`, `installed.jpg`,
`installed2.jpg`, `jlcpcb/`, `plimsoll-Library.pretty/`, plus symbol and footprint tables. **There is no BOM file and no
per-board README** — the board's documentation is the repository-root `README.md`.

`README.md`, verbatim (`README.md:31-37,45-73`; `**…**` and `_…_` are the README's own markup):

> `### Mini HX717 / Mini ADS1220`
> "Addon for a FYSETC H36 **v1** Toolhead board. Uses the 2x6 2mm expansion pin headers for mounting. Hardware spi works
> for the H36_COMBO. The H36_COMBO_V2 changed the header pins."
> "Straight needle 2mm 2x6 female pin header (4.3mm plastic body) fits with 6mm standoff but doesn't clear the _IO.0+1_
> with a cable installed. A bent needle 2mm 2x6 header works (6mm plastic body) with 8mm standoff after bending the pins
> to be straight."
> "Klipper configs for ADS1220/HX717 configs."
> "Users have reported **software SPI** is functional on the v2 boards."

Config blocks, verbatim (`README.md:48-73`):

```
H36 V1
sensor_type: ads1220
cs_pin: toolhead:PB6
spi_bus: spi1a
data_ready_pin: toolhead:PC13

sensor_type: hx717
sclk_pin: toolhead:PB3
dout_pin: toolhead:PB4
```

```
H36 V2
sensor_type: ads1220
cs_pin: toolhead:PA14
data_ready_pin: toolhead:PA1
spi_software_sclk_pin:PB7
spi_software_mosi_pin:PB13
spi_software_miso_pin:PA15
spi_speed: 256000

sensor_type: hx717
sclk_pin: toolhead:PB7
dout_pin: toolhead:PA15
```

**The board has no MCU.** Unlike the repo's original "alpha" board (`README.md:9-29`, STM32F072 + HX717, with the warning
"Crystal less main clock is problematic with Klipper"), `mini_ads1220` is a bare ADC + LDO + ESD hanging off the toolhead's
SPI. So there is **no firmware, no USB device, no CAN node, nothing to flash** — and Klipper's same-MCU rule is satisfied
for free (§0.24.3).

**Schematic** (`mini_ads1220-schematic.pdf`, one sheet, nets and refs extracted):

- `U1 ADS1220xPW` — the ADC. `U5 RS3236-3.3` LDO **fed from the header's `VBUS`** ⇒ the board expects **5 V** on the
  header, not 3.3 V; a second low-noise LDO makes `+3.3VADC` for the analog rail. `C11 10u` on VBUS, `C7/C8/C9 100n`.
- `J1 Conn_02x06_Odd_Even` — the toolhead mating header: 2×6, **2 mm pitch, not keyed**.
- `J3 LoaddCell` — the cell: `Signal+`, `Signal−`, `Excitation+`, `Excitation−`.
- `D2`/`D3` ESD diodes on the SPI/DRDY nets; `R7`/`R8` 100 Ω series; **`JP2` sits on the `~{CS}` net** (purpose
  **UNKNOWN** from the text extraction — see §0.24.4 R2; **resolved in §0.25.5: a 3-pad CS selector**).
- `REFP0`/`REFP1` are on the `+3.3VADC` net, but the driver runs `vref: internal` today, so the reference is unchanged
  whatever the board does with them.

**J1 pinout, derived from geometry — not guessed.** J1 is placed at `(93.98, 54.61)`, rotation 0, in
`plimsoll.kicad_sch`; its five signal wires sit on a 2.54 mm row grid and carry **two labels each** — the signal name and
the *H36-v1 MCU pin name*. The pairing is unambiguous:

| J1 row | signal | header position label | H36 v1 MCU pin | STM32G0 SPI1 role |
|---|---|---|---|---|
| 1 | `~{CS}` | `B6` | `PB6` | chip select (GPIO) |
| 2 | `MOSI` | `B5` | `PB5` | SPI1_MOSI |
| 3 | `MISO` | `B4` | `PB4` | SPI1_MISO |
| 4 | `CLK` | `B3` | `PB3` | SPI1_SCK |
| 5 | `~{DRDY}` | `C13` | `PC13` | data ready (GPIO) |
| 6 | power | — | — | `VBUS` (5 V), `+3V3`, `GND` as power symbols |

The mapping is self-consistent three ways: it reproduces the README's V1 block (`cs PB6`, `drdy PC13`, hardware `spi1a`), it
matches `PB3/PB4/PB5 = SPI1_SCK/MISO/MOSI`, and it explains the V1 HX717 block (`sclk PB3`, `dout PB4` = the CLK and MISO
positions). The **signal→name** map is settled; the **power/GND pin positions** on the 12-pin header still have to be read
off the silkscreen before crimping.

### §0.24.2 Item 2 — honest amendment of §0.23.4

§0.23.4 was written against "a mini ADS1120 board" and returned five verdicts. Amended:

| §0.23.4 finding | status now |
|---|---|
| The **ADS1120 is SPI-only** (TI comparison table in `ads1120.pdf`), not I²C | **STANDS** as a chip fact, still true — and now **IRRELEVANT**: the board carries an ADS1220, not an ADS1120 |
| `[load_cell]` has **no I²C sensor type** (only `hx71x`, `ads1220`, `cs1237`, `ads131m0x`) | **STANDS** and still binding — this is what kills every I²C proposal, ADS122C04 included |
| ADS1120-over-SPI is out because `ads1220.py` is ADS1220-specific | **MOOT** — the chip *is* the ADS1220 |
| The ADC must be on the **same MCU** as its driver (`ads1220.py:83-87` enforces it for `data_ready_pin`; `hx71x`/`cs1237` enforce it for their pins) | **STANDS** — it is why the ADC belongs on the toolboard, not the mainboard |
| Only `PB10`/`PB11` remain on the H36 V2 once the LIS2DW takes SPI2 | **STANDS** but H36-scoped; irrelevant to the EBB36 |

Net: **the loadcell question is REOPENED and has collapsed to pins plus a mechanical mount.** Nothing about the chip is in
doubt any more.

### §0.24.3 Item 3 — feasibility verdict: ADS1220 over Klipper SOFT SPI on the EBB36 Gen2

**Driver side: YES, with zero Klipper code changes.** From `klippy/extras/ads1220.py` (`v0.14.0-7-ge6c3e65f`):

- `:76` `self.spi = bus.MCU_SPI_from_config(config, 1, default_speed=spi_speed)` — the generic helper, **mode 1**
  (CPOL 0 / CPHA 1; the ADS1220 supports modes 1 and 3). The helper builds hardware SPI from `spi_bus`, and **software SPI
  from `spi_software_sclk_pin` / `_mosi_pin` / `_miso_pin` plus any `cs_pin`** ⇒ arbitrary GPIOs are permitted, exactly as
  the upstream README's V2 block already does and as our live H36 section proves empirically.
- `:80` `drdy_pin = config.get('data_ready_pin')` — **required**, not optional; `:83-87` resolves it and raises
  `"data_ready_pin must be on the same MCU"` if the SPI pins and DRDY disagree.
- `:75-76` `spi_speed = 512000 if self.is_turbo else 256000`, injected as `default_speed`; `spi_speed:` is still honoured by
  the helper (floor 100 000), so the rate is tunable downward if soft SPI misbehaves.
- `:37`, `:45`, `:55`, `:63-65` `gain` / `sample_rate` / `input_mux` / `vref` are all `getchoice` with defaults
  `128` / 330-normal / `AIN0_AIN1` / `internal` — **exactly the values in our live `[load_cell plimsoll]`** ⇒ the port is a
  **pin rename, not a re-tune**. `counts_per_gram: 127.5427`, `reference_tare_counts: -115000` and `spi_speed: 256000` all
  carry across unchanged (same chip, same cell, same gain and mux).

**Timing side: comfortable, bounded.** A 24-bit read is ≈4 bytes ≈ 32 SCLK cycles; at 256 kHz that is ~125 µs, i.e. ~4 %
duty at 330 SPS. Soft SPI on the EBB36's **Cortex-M0+ at 64 MHz** gets ~125 cycles per half-clock against Klipper's ~10-20;
the 170 MHz G431 on the H36 already runs soft SPI at 256 kHz with this driver, and Klipper's `hx71x`/`cs1237` bit-bang
comparable rates on far slower boards. **No timing objection.** The first bench check is a 60 s `LOAD_CELL_READ` stability
run plus the MCU load figure; `spi_speed: 128000` is the escape hatch.

**Pin side: NO — it does not fit as a 5-wire drop-in.** Free-pin ledger for a faithful H36→EBB36 migration, from BTT's own
`sample-bigtreetech-ebb36-gen2-v1.0.cfg` plus `bttwiki.txt:389-448`:

| EBB36 Gen2 pin | connector | needed by the migration? | free? |
|---|---|---|---|
| `PB14`/`PA8`/`PB6`, `PB3` | Motor (+ TMC UART) | yes | no |
| `PB4` | Heater | yes | no |
| `PA3` | TH | yes | no |
| `PA0` | TMC NTC (`driver_temp`) | yes | no |
| `PD3`, `PA5`, `PD2` | FAN0 / FAN1 / FAN2 | yes | no |
| `PA4` | FAN2 tach | yes (Q3) | no |
| `PC7` | RGB (5 V buffered — **output only**) | yes (Q6) | no |
| `PA15` | Endstop | yes — this **is** the X endstop (`^extruder_mcu:PB3` today) | no |
| `PD0` | Filament (runout) | **no** — the runout sensor is on the mainboard (`switch_pin: PB2`) | **YES** |
| `PA6`, `PA7` | I²C | **no** | **YES, two** |
| `PB5` | Servo (probe port) | **no** — the probe is the Cartographer over USB | **YES** |
| `PB8` | Probe sensor | **no** | **NO — input-only**: opto / over-voltage stage with a **jumper-selected 5 V or 24 V** pull-up rail (`bttwiki.txt:420-428`) |
| `PA2` | `#[output_pin rled]` — onboard run LED | n/a | **NO connector** — see the §0.23.1 correction below |
| `PB1`/`PB2`/`PB10`/`PB11` | onboard LIS2DW | n/a | not headered |

⇒ **four** wireable GPIOs (`PA6`, `PA7`, `PB5`, `PD0`) against **five** required signals (CS, SCLK, MOSI, MISO, DRDY).

**Correction to §0.23.1**, row *"Extra output | PA2 single pin ('Output' connector)"*: wrong. BTT's Gen2 sample config has
`#[output_pin rled]` / `pin: EBB:PA2` — the onboard run LED — and the wiki's interface list (Power, Fans ×3, Thermistor,
RGB, Communication, Probe, Heater, Motor, Switches ×2, I²C; `bttwiki.txt:389-448`) contains **no output/single-pin port**.
`PA2` exists on the MCU but is not brought out, so it cannot carry a wire.

### §0.24.4 Item 3 (cont.) — pin-role assignment, and the three ways to buy the fifth pin

The assignment is nearly forced by *what kind of signal each free pin tolerates*:

| signal | pin | why |
|---|---|---|
| `SCLK` | **`PA7`** | must be a push-pull output; I²C-header pin with a 10 kΩ pull-up to **3.3 V** (`bttwiki.txt:445`) and a 470 Ω series + 3.3 V Schottky clamp (`sch36.txt` ≈165-167). Harmless at 256 kHz (≈0.33 mA through the pull-up) and 3.3 V-clamped, so it can never inject 5 V into the ADC |
| `MOSI` | **`PA6`** | same header, same reasoning; rides the same 4-way connector as `SCLK` |
| `MISO` | **`PB5`** | the **only** free pin with "no protection at all … a direct connection to the MCU" (`bttwiki.txt:429`) — the right place for the fast, ADC-driven line |
| `~{DRDY}` | **`PD0`** | a slow signal (3 ms at 330 SPS), so the filament input's "ESD, Zener + current-limiting resistor" and 3.3 V pull-up (`bttwiki.txt:439-440`) are irrelevant; the push-pull DRDY only has to charge the pin |
| `5 V` + `GND` | **I²C header** | `U5` is fed from `VBUS`, so the board wants **5 V**, and the I²C header is the only free connector carrying 5 V + GND beside `PA6`/`PA7` (5 V @ 3 A budget — trivially enough) |
| `~{CS}` | — | **the missing fifth pin** — one of R1/R2/R3 |

**R1 — free `PA15` by moving the X endstop to the main H743.** The X endstop is the toolhead switch
(`endstop_pin: ^extruder_mcu:PB3` today); the mainboard's X input is unused (Y is `^PD1` on the mainboard, Z is
`probe:z_virtual_endstop`). Cost: one 2-wire lead re-routed down the gantry plus a config change. **No exotic
assumptions.** Preferred if the operator accepts the wiring.

**R2 — strap `~{CS}` low in the harness and give Klipper a phantom `cs_pin`.** With a single device on the bus, tying the
ADS1220's `~{CS}` to GND is the classic single-slave trick, and `cs_pin` can point at `EBB:PA2` — a real, unused MCU pin
that is **not wired anywhere**, so Klipper's toggling only blinks the onboard run LED. Cost: nothing. ~~**UNKNOWN and
therefore blocking:** whether the ADS1220's serial interface re-frames correctly on an 8-clock boundary with `CS`
permanently low is a datasheet question (SBAS501), not something to assume.~~ **RESOLVED 2026-12-08 — see §0.25: the
datasheet explicitly supports a permanently-low `~CS` (with an SPI-timeout self-resync), and the board even ships a CS
selector (`JP2`) for exactly this ⇒ R2 is SAFE and is now the recommended option.**

**R3 — use the probe-port `PB8` for `~{DRDY}`.** Only if a measurement shows `PB8` is a plain 3.3 V input with the voltage
jumper out (the wiki says the probe pin is "protected against over voltage via an opto-coupler" and pulled up to the
jumper-selected 5 V/24 V rail; a logic-level DRDY cannot drive an opto LED, so this needs a **measurement, not a guess**).

**Do not** use `PC7` (5 V buffered output), `PA2` as a wire, or `PD1` (TMC DIAG — two drivers on one net).

### §0.24.5 Item 4 — updated target map: the loadcell row, wiring, and risks

**Loadcell row** (replaces the loadcell rows of §0.23.1/§0.23.2):

| Item | Target (EBB36 Gen2) | Notes |
|---|---|---|
| Load-cell ADC | `mini_ads1220` (ADS1220), **no MCU**: `[load_cell] sensor_type: ads1220` | keep the section name `[load_cell plimsoll]`, and keep `extruder_mcu` as the **MCU name** (`[mcu extruder_mcu]`) so no other pin reference in `printer.cfg` churns |
| SPI | **software**: `spi_software_sclk_pin: PA7`, `spi_software_mosi_pin: PA6`, `spi_software_miso_pin: PB5`, `spi_speed: 256000` | `ads1220.py:76`, mode 1 |
| DRDY | `data_ready_pin: PD0` | required and same-MCU (`ads1220.py:80-87`) |
| CS | `cs_pin:` per R1/R2/R3 — **R2 recommended and proven safe (§0.25)**: `cs_pin: EBB:PA2` (phantom) + JP2 pads 2–3 | the only open decision, now cheap |
| Power | 5 V + GND from the **I²C header** | `U5` is fed from `VBUS`; **never** take power from the probe port, whose rail is jumper-selected 5 V/24 V — 24 V onto `VBUS` destroys `U5` and the ADC |
| Tuning | `input_mux: AIN0_AIN1`, `gain: 128`, `sample_rate: 330`, `vref: internal`, `counts_per_gram: 127.5427`, `reference_tare_counts: -115000` | carry across verbatim |

**Wiring / connector notes.** Four different mating systems: the I²C header (4-way: 5 V, GND, `PA6`, `PA7`), the servo pin
in the probe port (`PB5`), the filament pin (`PD0`), and the ADC's own **2 mm 2×6 unkeyed** `J1`. Build the I²C harness
first (it carries four of the seven conductors), bring `PB5`/`PD0` as single wires in the same sleeve, and use a **keyed**
2×6 housing with pin 1 marked — a one-row shift on an unkeyed 2 mm header puts 3.3 V or 5 V onto a signal pin.

**Risks.**

- *Jumpers*: the probe port's voltage jumper sets a **5 V or 24 V** rail — it must be out (or left at 5 V), and its power
  pin must not feed the ADC. `JP2` on the ADC board is **resolved in §0.25.5** (CS selector; factory = header CS, 2–3 =
  ADC `~{CS}` to GND) — it is the jumper that makes R2 a one-blob rework instead of a harness hack.
- *I²C pull-ups*: 10 kΩ to **3.3 V** on `PA6`/`PA7`, plus a 470 Ω series and a 3.3 V Schottky clamp — harmless for
  push-pull SPI at 256 kHz and 3.3 V-clamped, so no back-feed into a 3.3 V part. **No pull-up removal needed.** The bus
  must have no other device on `PA6`/`PA7`.
- *Connector mix across four headers*: the risk is mis-plugging, not electrical — key and label the harness.
- *Mechanical (highest field-failure probability)*: the board is designed to be **screwed onto the H36's 2 mm header stack**
  (`README.md:37`: needle header, 6/8 mm standoffs, `IO.0`/`IO.1` clearance). On the EBB36 there is **no header and no
  mount**: the ADC becomes a free-hanging board carrying a load-cell harness on a moving toolhead. Needs a bracket or a
  strain-relieved pouch.
- *Analog*: `J3`'s `Excitation±`/`Signal±` stay on the toolhead (a few cm) — the entire reason this board beats a mainboard
  ADC. Keep the cell leads short and away from the heater and fan PWM.
- *EMI*: 256 kHz soft SPI over a sleeve-length harness next to a 120 W heater and three fan outputs; drop to
  `spi_speed: 128000` (floor 100 000) if reads look noisy.
- *Documentation*: the upstream V2 block must not be copied (§0.24.6).

### §0.24.6 The two documentation defects — and why our live config is right

1. **`spi_software_mosi_pin: PB13` in the README's H36-V2 block is wrong.** FYSETC's H36 V2 pin map gives **`PB13` =
   `Heat`** and **`PA13` = `Driver_DIAG`**, and lists the V2 expansion header's seven exposed pins as `PA13, PA14, PA15,
   PB7, PA1, PB10, PB11` (`h36v2.txt`, "Extra Pins"/pin table). Our live config uses `CS PA14` / `DRDY PA1` / `SCLK PB7` /
   `MOSI PA13` / `MISO PA15` — five of those seven — and the board's own row order (`~CS`→`PA14`, `MOSI`→`PA13`,
   `MISO`→`PA15`, `CLK`→`PB7`, `~DRDY`→`PA1`) is consistent with it. `PB13` cannot be MOSI on a V2 (it is the heater); it
   is not right for a V1 either (`PB5` is MOSI there). Most likely a V1→V2 carry-over.
2. **The README's V2 block omits the `toolhead:` prefixes** on its three `spi_software_*` pins, so as written Klipper would
   resolve them against the **main** MCU and fail. Not a pin problem — one more reason to treat that block as illustrative
   rather than literal.

Both are upstream documentation defects, not board defects; our live `[load_cell plimsoll]` (operator-confirmed wiring) is
correct. One inconsistency in our own file: its comment says "spi_speed is left to Klipper" while the section sets
`spi_speed: 256000` — cosmetic, fix opportunistically.

### §0.24.7 Item 5 — revised ranking

1. **ADS1220 soft SPI on the EBB36 Gen2 toolhead** (this board) — **option 1**, conditional only on one of R1/R2/R3. Zero
   Klipper code changes, every tuning value carries over, and the analog path stays on the toolhead. If R2 checks out it is
   a **4-wire + power** build.
2. **CS1237 on the EBB36** — promoted from §0.23.4 rank 3: it needs only **two** GPIOs (`SCLK` + bidirectional `DIO`), a
   native driver (`cs1237.py`), and it therefore *dissolves* the pin shortage. Cost: a different board, a new tare and a new
   `counts_per_gram`. Choose this if R1/R2/R3 all fail and the X endstop must stay on the toolboard.
3. **ADS1220 soft SPI on the main H743** — still possible (was §0.23.4 rank 1, voided by `D-20261208g`): it removes every
   pin worry but turns the cell's microvolt leads into a long run through the cable chain, and needs a free 5-pin header on
   the mainboard (**UNKNOWN**). Keep as the fallback if the toolboard truly cannot spare the pins.
4. **HX717 on the EBB36** — two wires like the CS1237 and shares the `hx71x` driver, but **320 SPS is below today's 330**
   and it needs the same harness and board work.
5. **ADS122C04 (I²C)** — electrically the nicest fit (2 wires, 3.3 V, no SPI), but `[load_cell]` has **no I²C sensor type**,
   so it means a new ~150-line driver. Only if I²C simplicity beats "no code change".
6. **ADS1120-on-I²C** — **DEAD**: the chip has no I²C interface at all. Retained as history (§0.23.4 (a)).

### §0.24.8 Item 6 — open questions, refreshed

**Resolved** (were Q1/Q2 of §0.23.6; now `D-20261208g`): the load cell is **toolhead-mounted** and the board is
**`mini_ads1220`**. `D-20261208h` also settles Q3–Q6 (PA4 tach kept, USB transport locked, 24 V fans, PC7 LED).

**Still open — and these gate the loadcell window:**

1. **Which fifth pin** (§0.24.4): **R2 is now PROVEN SAFE (§0.25) and recommended** — `cs_pin: EBB:PA2` (phantom) + JP2
   pads 2–3 ⇒ 4-wire build, zero rework beyond one solder blob. **R1** (move the X endstop to the mainboard) stays as the
   no-rework alternative; **R3** (measure `PB8`) is no longer needed. Operator still confirms the JP2 continuity check.
2. ~~**`JP2`** — what the solder jumper on the `~{CS}` net actually does~~ **RESOLVED (§0.25.5):** a 3-pad
   `SolderJumper_3_Bridged12` CS selector — factory 1–2 = header CS → ADC, 2–3 = **ADC `~{CS}` → GND**.
3. **Mechanical mount** on the EBB36 Gen2: bracket or pouch, plus strain relief for the load-cell harness.
4. **Header power-pin positions** on `J1` — read off the silkscreen (`mini.jpg` or the board in hand) before crimping; the
   five signals are settled, the power/GND positions are not.
5. **Soft-SPI bench gate**: 60 s `LOAD_CELL_READ` stability + MCU load + a tare/`CALIBRATE_LOAD_CELL` re-run at
   `spi_speed: 256000`, and again at `128000` if noisy.
6. Nothing else about the load cell needs answering. The **migration** window remains gated by the USB-hub mitigation of
   `D-20261208d` (physical nozzle/gantry check; V4 to another port if the hub drops again).

**Requested next step:** none from me beyond this section. If the lead wants **R2** unblocked, the next read is the ADS1220
datasheet (SBAS501) on `CS`-low framing — one page, no box access.

### §0.24.9 Operator answers to Q3–Q6, folded in (received 2026-12-08 while this pass ran)

**Q3 TACH — "prefer the hotend fan tach to survive, but it can be cut if absolutely necessary."** Plan stays: keep a tach,
fallback (tach cut → fixed-speed fan) is acceptable and **no pin contortion for it**. Two consequences for the target map:

- On the EBB36 Gen2 the **only tach-capable fan output is FAN2 (`PD2`) with tach `PA4`** — the vendor sample has
  `#[heater_fan 3w_fan2] pin: EBB:PD2` / `#tachometer_pin: EBB:PA4`, while `[heater_fan hotend_fan] pin: EBB:PA5` has
  **no tach line at all** (`sample-bigtreetech-ebb36-gen2-v1.0.cfg:52-59`). So "hotend fan tach survives" ⇒ the **hotend
  fan must be wired to FAN2**, and part cooling takes FAN0/FAN1. If the blowers need FAN2's PWM, the tach is what gets cut —
  which the operator has already accepted.
- **PA4 pull-up check (the PB14 lesson):** the vendor sample writes the tach as `tachometer_pin: EBB:PA4` with **no `^`**
  (the only `^` in the whole file are the probe `^!PB8` and the diag `^PD1`, lines 65/79). The PB14 failure on the H36 was a
  `^` internal pull-up fighting the fan's open-collector tach, so **configure PA4 without `^`** and treat "rpm stuck at 0" as
  a signal-level question, never as "add a pull-up". Matches §0.23.1's FAN2/`PA4` row.

**Q4 TRANSPORT — "might switch to CAN at a later date. At the moment I just need the printer to work and USB is already
shown to work on the Zero. If I did go CAN I would use a USB-to-CAN board, as I'm still unsure about the mainboard's CAN
implementation."** Recorded and **not re-opened**: USB is the locked decision for this migration. Honest context, stated once:
the **main MCU already runs CAN through the CB1's `gs_usb` adapter** with no issues for months, so the uncertainty is about
the *toolhead* CAN path (two dead H36 boards, `D-20261128b`) — which is fair. If a USB-CAN dongle is ever added it becomes a
**separate `can1` interface**, not a change to the CB1's existing `can0` role.

**Q5 FANS — "Yes, 24V per fan."** All three (hotend + two blowers) run on the **24 V jumper setting**; the **amperage is
still unmeasured**, so `1 A/output` stays a **checklist item, not a blocker**: *verify no brownout at full duty on all three
fans simultaneously*. **Window-checklist hazard, carried from §0.23.1: the FAN0 and FAN2 voltage-jumper pin order is
reversed** on the EBB36 — set each jumper against the silkscreen, not by assuming FAN2 mirrors FAN0.

**Q6 LED — "Yes, 3-pin plug."** 5 V WS2812-class strip on the 3-pin RGB port, `PC7`. PC7 is **5 V-buffered** but still
**3.3 V logic in**, which is exactly what Klipper drives — fine, no level shifter, no pin change.

---

## §0.25 R2 check: ADS1220 with `~CS` strapped permanently low — datasheet read (TI **SBAS501**), plus the **JP2** answer (2026-12-08)

Task `01a25940`. Read-only: one datasheet PDF plus the board's own schematic file. No box access, no config change, nothing
flashed, nothing pushed.

**Source:** `https://www.ti.com/lit/ds/symlink/ads1220.pdf` (3.2 MB PDF, 54 pages, text-extracted with `pypdf`; revision line
"SBAS501D – MAY 2013 – REVISED MAY 2026", p.36 footer). Page numbers below are the PDF's own printed page numbers.

> ### **VERDICT: R2 SAFE.**
> The ADS1220 is *explicitly designed* for a permanently-low `~CS` and has a documented self-resynchronising SPI timeout,
> which removes the only thing that could have made this unsafe. R2 also turns out to be **supported by the board itself**:
> `JP2` is a CS selector with a factory-default "CS from the toolhead" position and an alternative "**ADC `~CS` → GND**"
> position.

### §0.25.1 (a) Does the interface frame correctly without `CS` edges?

Yes — framing is by **clock count**, and the datasheet says so in three places:

- p.36 §8.5.1: "…**If the serial bus is not shared with any other device, CS can be tied low permanently** so that only
  signals SCLK, DIN, and DOUT/DRDY are required to communicate with the device."
- p.36 §8.5.1.1: "CS must remain low for the duration of the serial communication. When CS is taken high, the serial
  interface is reset… **If the serial bus is not shared with another peripheral, CS can be tied low.**"
- p.36 §8.5.1.6: "This feature is especially useful in applications where **CS is permanently tied low and is not used to
  frame a communication sequence.** … For the RREG and WREG commands, **a complete command includes the command byte plus
  the register bytes** that are read or written."

That maps one-to-one onto Klipper's driver, which already issues complete commands per transfer: `send_command()` is a
one-byte `spi_send` (RESET `0x06`, START/SYNC `0x08` are single-byte commands), `read_reg()` is one `spi_transfer` of
command + data, `write_reg()` is one `spi_send` of command + register bytes (`klippy/extras/ads1220.py:206-218`).

### §0.25.2 (b) Any prohibition or caveat?

**No prohibition** — CS-to-GND is endorsed in three independent places: the pin table (p.4: "CS … Chip select; active low.
**Connect to DGND if not used**"), the timing-table footnote (p.9, note 2: "CS can be tied low permanently in case the serial
bus is not shared with any other device"), and §8.5.1/§8.5.1.1/§8.5.1.6 (p.36).

Three caveats, all benign in our topology:

- p.36 §8.5.1.5: "DOUT/DRDY goes to a high-impedance state when **CS is high**" ⇒ with CS low it is **always driven**. Safe
  only because the bus is single-slave (MISO goes to `PB5` and nowhere else).
- p.36 §8.5.1.3: "The DRDY pin is **always actively driven, even when CS is high**" ⇒ the dedicated `DRDY` trigger keeps
  working, which is also what Klipper requires (`data_ready_pin` is mandatory, `ads1220.py:80-87`).
- The "clock 8 extra SCLKs to force DOUT high" note in §8.5.6 (p.41) belongs to the **CS-polling** method and does not apply.
- Klipper will still toggle its phantom `cs_pin` around every transfer. With `cs_pin: EBB:PA2` that only blinks the onboard
  run LED; the ADS1220 sees a continuous low and nothing else changes.

### §0.25.3 (c) Can a partial/garbled transfer desync it permanently?

**No.** p.36 §8.5.1.6: "Whenever a complete command is not sent within **14000 × t_MOD** (normal mode, duty-cycle mode) or
**28000 × t_MOD** (turbo mode), **the serial interface resets and the next SCLK pulse starts a new communication cycle.**"
With `t_MOD = 1/f_MOD` and `f_MOD = 256 kHz` normal / `512 kHz` turbo (p.9 timing footnote), that is a **fixed ≈54.7 ms**
self-recovery in both modes. Independently, Klipper validates the reset state on every start: `reset_chip()` sends RESET
(`0x06`) and then requires all four configuration registers to equal the reset image, else it raises *"Invalid ads1220 reset
state"* (`ads1220.py:179-192`) — a Klipper restart always lands in a known state. **There is no permanent desync path**, and no
START/SYNC rescue command is needed.

### §0.25.4 (d) Does power-on timing and pre-conversion register access still work `CS`-low?

Yes — p.51 §9.1.6 pseudo-code makes **exactly one step conditional on CS**: "**If the CS pin is not tied low permanently**,
configure the microcontroller GPIO connected to CS as an output". Everything else is unconditional and identical: POR delay
(min. 50 µs), RESET `06h`, WREG configuration, optional RREG read-back, START/SYNC `08h`, then the loop "wait for DRDY low →
24 SCLK rising edges". That is precisely Klipper's `reset_chip()` → `setup_chip()` → DRDY-triggered batch read.

### §0.25.5 `JP2` — **resolved** (was UNKNOWN in §0.24.1/§0.24.4): the board has a built-in CS-strap option

From `plimsoll.kicad_sch`: **`JP2` is `Jumper:SolderJumper_3_Bridged12`** at `(256.54, 181.61)`, rotation 270 — a **3-pad
SPDT solder jumper with pads 1+2 factory-bridged**, i.e. a *selector*, not a simple strap. Its three nets, resolved from the
symbol's own pin geometry (pin 2 is at local `(0, −3.81)` and maps exactly onto the wire end at `(252.73, 181.61)`; pins 1/3
are at local `(∓5.08, 0)` mapping to `(256.54, 176.53)` and `(256.54, 186.69)`):

| pad | coordinate | net | evidence |
|---|---|---|---|
| 1 (top) | 256.54, 176.53 | `~{CS}` / `B6` — the **toolhead header's CS** | wire to the `~{CS}` label at 262.89, 176.53 |
| 2 (middle) | 252.73, 181.61 | the **ADS1220's `~{CS}` pin** | wire runs toward `U1`, which sits at x = 218.44 |
| 3 (bottom) | 256.54, 186.69 | **GND** | wire down to the GND power symbol at 194.31 |

⇒ **Factory state (1–2) = header CS → ADC CS = normal SPI**, which is what the H36 install does today. Re-bridging **2–3
grounds the ADC's `~{CS}`** and leaves the header's CS line dangling — that *is* R2, and it is **designed in**, not a hack.

*Residual:* the pad-1-vs-pad-2 orientation comes from geometry, not from a silkscreen photo. **Confirm on the physical board
before reworking:** in factory state pads 1 and 2 ring together and **pad 3 is the isolated one** (and rings to GND). If the
opposite ever held, R2 still stands — bridge the ADC-side pad (or the ADS1220's TSSOP pin 2) to GND directly. **`JP2`
affects elegance, not the verdict.**

### §0.25.6 What this changes, and the conditions attached

R2 moves from *"UNKNOWN, blocking"* to **SAFE and board-supported**: `cs_pin: EBB:PA2` (phantom, toggles only the run LED) +
JP2 pads 2–3 ⇒ the load cell becomes a **4-wire + 5 V/GND** build — `SCLK PA7`, `MOSI PA6`, `MISO PB5`, `DRDY PD0`, power
from the I²C header. R1 (move the X endstop to the mainboard) remains the zero-rework alternative; **R3 (measure `PB8`) is no
longer needed**.

**Conditions for "SAFE", all of which hold or are trivial:** (1) single slave on the soft-SPI bus — true, `PA6`/`PA7`/`PB5`
carry nothing else; (2) the phantom `cs_pin` must be a pin with no other function (`PA2`; any unused MCU pin would do);
(3) the dedicated `DRDY` pin stays (Klipper requires it anyway); (4) do the JP2 rework **after** the continuity check;
(5) no `^` pull-ups on the SPI pins; (6) with CS strapped low there is no per-transfer interface reset, so a soft-SPI abort
costs **≈55 ms of stale samples** instead of one command — the loud failure mode is Klipper's *"Invalid ads1220 reset state"*,
and a restart always recovers.

*Prior art:* not needed, and not retrievable here — GitHub code search requires authentication, so other ADS1220 configs could
not be surveyed. **UNKNOWN** whether anyone else straps it low; the datasheet is explicit enough that it does not matter.

---

## §0.26 Load-cell alternatives: `mini_ads1220`-R2 baseline vs ADS1115 / CS1237 / ADS122C04 / Mellow ALPS (2026-12-08)

**Status:** read-only research pass. No box writes, no config edits, no flash, no `DECISIONS.md` / `PROJECT_STATUS.md` touches. Team task `01a25952`.
**Sources actually read for this section:** the box's installed Klipper tree (`git describe` = **v0.14.0-7-ge6c3e65f**, read over SSH, no writes); TI **SBAA355/SBAS… ADS1115** datasheet (`ti.com/lit/ds/symlink/ads1115.pdf`, text-extracted); TI **ADS122C04** datasheet (`ti.com/lit/ds/symlink/ads122c04.pdf`); `github.com/CrispyButtermilkChickenSalad/ALPS-logger` `README.md`; `github.com/G0BL1N/autopa/blob/main/docs/ALPS.md`; §0.23/§0.24/§0.25 of this handoff for the EBB36 pin ledger and the R1/R2/R3 options.

**One-line verdict — R2 stays primary.** R2 is the only option that is *native driver + already-owned board + a strapping option the board was designed to offer* (§0.25.5). Nothing below beats it on the two criteria that actually gate this migration (pin cost and zero new code). **The single best fallback if R2 disappoints is R1 on the same board** (free `PA15` by moving the X endstop to the mainboard, §0.24.4) — not a different ADC. The only *board* fallback worth keeping on the sheet is **CS1237**, and only if the disappointment is "pins did not work out"; it is not a fallback for noise and not a fallback for mounting (§0.26.3).

### §0.26.1 The baseline and the common criteria

Baseline = **`mini_ads1220` in R2 shape**:
- 4 EBB36 pins: `SCLK PA7`, `MOSI PA6`, `MISO PB5`, `DRDY PD0`; power 5 V + GND from the I²C header (board has its own `U5 RS3236-3.3` LDO fed from header VBUS, §0.24.1).
- `~{CS}` strapped low via JP2 pads 2–3, phantom `cs_pin: EBB:PA2` (onboard `rled`, not brought out — §0.24.1/§0.25.5). Datasheet-cleared: self-resync in ≈54.7 ms normal / ≈27.4 ms turbo without `CS` edges (§0.25.1–§0.25.4).
- **0 lines of Klipper code.** `ads1220.py` is already the driver in production today (`Live Printer/config/printer.cfg:521` `sensor_type: ads1220`).
- Tuning **carries with the board, not the host**: `gain: 128`, `sample_rate: 330`, `vref: internal`, `input_mux: AIN0_AIN1`, `counts_per_gram: 127.5427`, `reference_tare_counts: -115000` (`printer.cfg:527-533`) are re-derived by `CALIBRATE_LOAD_CELL` in about a minute, so *any* option here pays that cost — it is not a differentiator.
- Mount: one through-hole, operator states it remains usable ⇒ §0.24.8's mount risk drops from "blocking" to "bracket it".

Common criteria used for each option: **(1)** EBB36 interface cost — how many of the **4** free wireable pins (`PA6`, `PA7`, `PB5`, `PD0`; §0.23.5) and which connector; **(2)** Klipper support — native / new driver / new firmware / new MCU; **(3)** MCU count and transport; **(4)** size + mounting reality on a moving toolhead; **(5)** cost class; **(6)** performance vs the two uses (slow Z-offset probing at ~330 SPS today, future tap-test = Order 6); **(7)** wiring complexity; **(8)** collision with locked constraints (USB transport locked; Cartographer owns the EBB USB passthrough; 24 V toolhead rails); **(9)** what it displaces or re-opens.

Pin-cost floor for everything below: **2 pins minimum** for any 2-wire part (I²C needs SCL+SDA — *soft* I²C is supported on arbitrary GPIOs in this tree: `klippy/extras/bus.py:302-327` accepts `i2c_software_scl_pin` / `i2c_software_sda_pin` from `:314-320`, min `i2c_speed` 100000 at `:307`), **4 pins** for a 4-wire SPI part with a DRDY line, **5 pins** for a 4-wire SPI part *without* the CS strap (that is exactly the §0.24.4 shortfall).

### §0.26.2 (A) ADS1115 I²C module — **no `[load_cell]` path exists, and it is a 16-bit part behind a missing analog front end**

Operator's characterization ("cheap, tiny, easy mount — would need a driver") is **half right and materially understated**: the missing piece is not only a driver, it is a **bridge front end**.

Chip facts (TI ADS1115 datasheet): 16-bit ΔΣ, **8 SPS – 860 SPS** programmable, I²C, internal reference, on-chip PGA with FSR **±0.256 V to ±6.144 V** (p.1, p.3, p.4); PGA is a switched-capacitor amplifier with gains 2/3…16 (p.15); one `ADDR` pin gives **4 selectable addresses**, up to 4 devices on one bus (p.20, p.31).

Klipper facts (installed tree, verified — this is the decisive part):
- `[load_cell]` accepts exactly four sensor families: `hx71x` (`hx711`/`hx717`), `ads1220`, `cs1237`, `ads131m0x` (`klippy/extras/load_cell.py:534-541`). `[load_cell_probe]` accepts the **same four** (`klippy/extras/load_cell_probe.py:673-680`). There is **no I²C member and no generic ADC member**.
- `ads1x1x.py` exists in-tree (`klippy/extras/ads1x1x.py`, 398 lines) and does cover the ADS1115 — but it publishes the chip as a **pin type `adc`**, nothing else: `setup_pin()` accepts `pin_type == 'adc'` only (`ads1x1x.py:206-212`, the check at `:208`) and exposes `setup_adc_sample` / `setup_adc_callback` (`:382`, `:385`), with the I²C bus from `bus.MCU_I2C_from_config` (`:195`). In this tree the consumers of an `adc` pin are thermistor-style sensors and analog buttons/filament-width sensors — `buttons.py:108`, `temperature_mcu.py:32`, `adc_temperature.py:23`, `hall_filament_width_sensor.py:65,69`, `adc_scaled.py:15,55`, `tsl1401cl_filament_width_sensor.py:35`, and `[gcode_button]` analog range (`gcode_button.py:16-20`) — **none of them is `[load_cell]`**, and `load_cell.py` contains no `adc` reference at all.
- So "use the in-tree ADS1x15 module" does **not** give load-cell semantics: no `counts_per_gram`, no `LOAD_CELL_TARE`/`CALIBRATE_LOAD_CELL`, no `[load_cell_probe]`, no probe-pressure path.

Performance reality (arithmetic on our own recorded tuning; **assumptions stated**): the ADS1220 at `gain: 128` + internal 2.048 V reference has an LSB of `2·2.048/(128·2²³)` = **1.907 nV**, and our measured `counts_per_gram: 127.5427` (`printer.cfg:532`) therefore corresponds to **≈243 nV/g** in the present cell+harness. The ADS1115's *best* case is PGA gain 16 → FSR ±0.256 V → LSB `0.512/65536` = **7.81 µV**, i.e. **≈32 g per count**. Even with a ×100 external instrumentation amplifier it would be ≈0.32 g/count — still ~40× coarser than today, and now with an analog stage whose gain drift, excitation and offset live outside Klipper's calibration model. (The cell's true sensitivity/excitation are **UNKNOWN**; if the cell is more sensitive the absolute grams-per-count improves but the *ratio* to the ADS1220 stays ~4100:1.) Effective resolution also falls with data rate (TI ADS1115 p.11, Table 6-2) — not extracted numerically here.

- **Pins:** 2 (`SCL`+`SDA`), and they can be soft-I²C. Same header as R2's 5 V/GND.
- **Klipper:** new `[load_cell]` sensor module (~150-200 lines copying `cs1237.py`'s bulk-reader shape, not `ads1220.py`'s SPI shape) **plus** an analog front end (bridge excitation + amp) **plus** re-tare.
- **Verdict: reject.** It is not "cheap and tiny" in system terms — it is a new driver *and* a new analog design in front of a part that is 8 bits short for the job. Keep it only as the "if someone already sells a load-cell-shaped ADS1115 board with the amp built in" case, and even then the 16-bit ceiling stands.
- **What it would re-open:** nothing structural (2 of 4 free pins), so this is one of the few rejects that is cheap to *revisit* — but only against a driver+front-end decision, not against R2.

### §0.26.3 (B) CS1237 — **native driver, 2 pins, dissolves the pin problem; mounting and rate are the open questions**

- **Klipper: native and already a `[load_cell]` type** — `CS1237_SENSOR_TYPE = {'cs1237': CS1237}` (`klippy/extras/cs1237.py:124`), registered by `load_cell.py:534-541`. Two wires plus power: `sclk_pin` + `dout_pin`, both required on the **same MCU** (`cs1237.py:30-40`), so on the EBB it must be `EBB:` pins — which is fine.
- **Rate:** `rate_options {'10':0,'40':1,'640':2,'1280':3}` with default **640** (`cs1237.py:19-28`). Our 330 SPS is *not* a native rate: it becomes 640 (faster, fine) or 40 (far too slow for probing). Note this is a genuine behavioural change — the probe-pressure filter tuning in `probe_pressure.cfg` is built around the ADS1220's 330 SPS stream.
- **Gain:** `gain_options {'1':0,'2':1,'64':2,'128':3}` (`cs1237.py:22-26`) — same top gain as the ADS1220, and `reference_output` exists as an option. Resolution is 24-bit class, but noise performance is **UNKNOWN** to me; I did not read a CS1237 datasheet, so no noise/ENOB claim is made either way.
- **Pins:** 2 (one clock, one bidirectional data). With 4 free that leaves **2 spare** — the first option on this sheet that actually *fixes* the `§0.24.4` 4-vs-5 shortfall rather than avoiding it.
- **Mounting / physical profile: UNKNOWN.** The operator's "boards bigger/harder to mount" is plausible but I could not source a single citable dimension: a DuckDuckGo HTML query for CS1237 module board dimensions returned the engine's own landing page (bot-blocked), and per the task's no-retry-loop rule I stopped there rather than guessing. Structurally what *is* knowable: a CS1237 module is a bare breakout with 4 header/solder-pad connections to the printer + 4 to the cell, i.e. **no cartridge-style 2×6 stack** like the Plimsoll's J1, so it cannot reuse that mechanical interface.
- **Wiring:** simple per-lane but point-to-point (no header), and it *replaces* the Plimsoll rather than adding to it — so it also gives up the board we already own.
- **Verdict: keep as the #2 board option, conditional on the dimensions question.** It stays #2 for the right reason (native driver + 2 pins) and it should **not** be ranked above R2, because R2 costs 4 pins we demonstrably have (§0.24.4/§0.25) and CS1237 costs a new board + a re-tune + an unverified mount.
- **What it would displace:** the `mini_ads1220` and its J1 stack; everything else (driver, units, calibration flow) stays.

### §0.26.4 (C) ADS122C04 — **best hardware fit, worst availability; a chip, not a board**

Chip facts (TI ADS122C04 datasheet): **24-bit**, 4-channel, **2 kSPS**, ΔΣ with PGA 1–128, **I²C** interface (it is the I²C sibling in the ADS122x family — the ADC core and 4-configuration-register architecture are the same design, register map documented at **p.41, Table 17**; I did **not** diff the bit fields against the ADS1220's `SBAS501 §8.6`, so treat it as a *structural* port, not a field-level one); **16 pin-configurable addresses** from A0/A1; `DRDY` pin which the datasheet explicitly says to connect to **DVDD through a pull-up**; separate `RESET` pin; packages **WQFN 3.0×3.0×0.75 mm** and TSSOP.

- **Interface cost:** 2 pins (soft I²C supported, `bus.py:302-327`) **plus** a `DRDY` pin — so realistically **3**, and `DRDY` should be a real GPIO on the same MCU (the same-MCU rule `ads1220.py:80-87` enforces for SPI would have to be re-imposed by the new module). With 4 free that still fits.
- **Klipper:** **no support at all** — it is not in `load_cell.py:534-541`. A new `[load_cell]` sensor module is required: `MCU_I2C_from_config`, a config-register read/write pair, a `data_ready_pin` with same-MCU validation, and a `bulk_sensor.FixedFreqReader` — the `ads1220.py` *structure* (229 lines) with I²C transport substituted for SPI. Realistic size **≈150-220 lines**, i.e. the same class of change as `cs1237.py` (124 lines) but with more state (address, 4 registers, reset sequence). This is a genuine "commission it as a task later" item, not a bench afternoon.
- **Availability / price class: UNKNOWN, and that is the finding.** It is sold as a **chip only** (3×3 mm WQFN is beyond hand-soldering without a stencil/reflow); my bounded search surfaced no hobby breakout board, and TI's store pricing page is JS-rendered so no citable figure was captured. The operator's "expensive" is recorded as an unverified operator statement, not a sourced number. The practical consequence is not price at all — it is that choosing this means **spinning a tiny PCB** with the load-cell connector, which re-opens §0.24.8 mount questions that the single-hole Plimsoll had just closed.
- **Performance:** the best of the four on paper (24-bit, 2 kSPS ⇒ up to 6× our current rate, real DRDY). If future tap-test (Order 6) ever needed more than 330-640 SPS over a *quiet* bus, this is the technically right part.
- **Verdict: technically the best fit, practically the worst.** Rank it **last on schedule risk**, not last on capability. It is the option to revisit if and only if someone later wants a custom load-cell board designed anyway.
- **What it would displace/re-open:** the Plimsoll + a PCB fabrication step + a new driver + the migration window's timeline.

### §0.26.5 (D) Mellow ALPS — **it is an MCU board, not an ADC board — and that is what disqualifies it here**

Identification (this is where the operator's description needs correcting):
- The product is **Mellow FLY-ALPS** (the `autopa` doc names the revision **"Mellow Fly ALPSv6"**, `autopa/docs/ALPS.md:1`). It is described as a "pressure module" that streams **raw/filtered ADC data over USB-C serial** (`ALPS-logger/README.md:3`), with the protocol reverse-engineered from Mellow's own web tool (`mellow.klipper.cn/en/docs/ToolsDoc/fly-alps-tool`, `README.md:10-11`), **115200 baud, newline-terminated text** (`README.md:78`), ≈**488 SPS** through a host bridge (`README.md:45`).
- It is **an MCU board**: flashing Klipper "client" firmware onto **its internal STM32F072 over USB** is the documented path (`autopa/docs/ALPS.md:3-5`), via ROM DFU `0483:df11` with *no* bootloader offset. The **24-bit ADS131M02 ADC sits behind that MCU and streams over USB** (`ALPS.md:137`) — the Klipper config proves the topology: `[mcu alps]`, then `[load_cell_probe]` with `sensor_type: ads131m02`, `cs_pin: alps:PA15`, `spi_bus: spi1_PB4_PB5_PB3` (`ALPS.md:84-101`). Those `alps:` pins are the **ALPS's own** MCU bit-banging its own ADC. **The EBB36 can never speak to that ADC directly.**
- Consequence: `sensor_type: ads131m02` *is* in-tree (`ads131m0x.py:406-409` `{"ads131m02","ads131m04"}` → `load_cell.py:534-541`), which makes the ALPS look native — but it is only reachable **through the ALPS's own MCU**, which means a **4th MCU** on this printer.
- Operator characterization check: "**custom firmware**" — **not quite**. It is a stock Klipper MCU build (`make menuconfig` → STM32F072 / USB PA11-12 / no bootloader), i.e. the same flashing job we have done three times, not a firmware project. "**flashable with klipper + USB**" — correct. "**the cartographer takes up the usb on the ebb36**" — **correct and decisive**: the ALPS is a device that needs its own USB (or CAN) port; it is not a peripheral that hangs off the EBB's spare GPIOs.
- So its real cost is: one more USB cable/port to the moving toolhead (the EBB passthrough is occupied by the Cartographer, §0.23/§0.24; the §0.22 evidence says the QinHeng hub under the toolboard already drops both toolhead MCUs when it resets — putting a **third** device behind it is a direct §0.22 escalation), or **CAN**, which re-opens the transport the operator locked (D-20261208h) and needs the external USB-CAN dongle he floated.
- Calibration: "Mellow does not publish the ALPS sensor, gain or sensitivity" (`ALPS-logger/README.md:203`) ⇒ a full known-mass fit is mandatory, and `autopa` itself warns a known-mass fit describes only the tested direction/contact point/temperature (`:210`).
- Mounting, springs, included cell and price: **UNKNOWN**. The docs I read confirm it is a *pressure probe assembly* (not a bare ADC), but none of them states what springs/load cell it ships with, nor a price. What is knowable is that adopting it **replaces the whole sense element**, i.e. it is a different mechanical design on the X carriage, not a new ADC on the existing cell.
- **Verdict: reject for this migration.** It is the only option that violates two locked constraints at once (USB transport; MCU count/hub risk) to buy something we do not need (a complete probe assembly when the cells and the Plimsoll already exist). It stays on the sheet as the answer to "if we ever want an off-the-shelf pressure probe" — with CAN as the only sane transport.

### §0.26.6 (E) Comparison table

| Criterion | **Baseline: `mini_ads1220` R2** | **A: ADS1115 module** | **B: CS1237** | **C: ADS122C04** | **D: Mellow FLY-ALPS** |
|---|---|---|---|---|---|
| EBB36 pins used (of 4 free) | **4** (`PA7/PA6/PB5/PD0`) + phantom `PA2` for CS | 2 (soft I²C) | 2 | 2 + DRDY = 3 | **0** — needs its own port |
| Connector | I²C header (5 V/GND) + 4 signals; board has J1 2×6 stack | header + 4 wires to cell | 4 wires + 4 to cell | custom PCB needed | own cable to toolhead |
| Klipper support | **native, in production today** | `ads1x1x.py` = `adc` pin only ⇒ **no `[load_cell]`** | **native** (`cs1237.py:124`) | **none** | native *as an MCU* (`ads131m02`) |
| New code | **0** | `[load_cell]` module + analog front end | 0 (re-tune only) | ≈150-220 lines | 0 (menuconfig build) |
| New MCU / transport | none | none | none | none | **4th MCU on USB (locked) or CAN (re-opened)** |
| ADC resolution / rate vs now | 24-bit @ 330 SPS (today) | 16-bit, 8-860 SPS; **≈32 g/count** unamplified | 24-bit class, rates 10/40/**640**/1280 | 24-bit, **2 kSPS** | 24-bit ADS131M02, ≈488 SPS |
| Mounting | single hole, operator-confirmed usable | tiny, easy | **UNKNOWN** dims; no header stack | chip-only, needs own PCB | aimed at a whole probe assembly; springs/price **UNKNOWN** |
| Cost class | already owned | cheap (module) | cheap (module) | operator: expensive — **unverified**; no module found | operator: good price — **unverified** |
| Wiring complexity | medium (4 wires, one solder blob) | low | low-medium | high (PCB + assembly) | medium (but a 2nd cable to the toolhead) |
| Collides with locked constraints | no | no | no | no | **yes — USB locked / hub risk §0.22 / CAN re-open** |
| Displaces / re-opens | nothing (§0.25 cleared the strap) | adds an analog design problem | replaces the board we own | new driver + fabrication + schedule | replaces the sense element + adds a bus |

### §0.26.7 (E) Recommendation

**R2 remains primary, unchanged.** The comparison does not move it: R2 is the only entry with zero new code, a board already in hand, and a CS-strap that the board's own jumper was designed for (§0.25.5). Everything it costs — 4 of 4 free pins — is a cost we have already proven we can pay (§0.24.4 + §0.25), and the one risk it carried (single-hole mounting) was downgraded by the operator's own confirmation.

**Single best fallback: R1 on the same `mini_ads1220`** — move the X endstop to the mainboard to free `PA15`, keep the real `cs_pin`, still zero new code, still the same board, ~one extra wire and one endstop re-pin. That is the fallback for the *worst* case, the JP2 continuity check failing or the strap being physically impractical: no new part, no new driver, no new bus.

Why not a different board as the fallback: the failure modes and their answers differ, and none of them is "swap to C or D".
- **Noise / soft-SPI flakiness** ⇒ the fix is electrical, in order: shorten/route the 4-wire harness, keep the sensor wires away from the heater pair, drop `spi_speed` to 128000, then re-tare. No option on this sheet is *known* quieter — CS1237 noise is **UNKNOWN** to me, and ADS122C04's quiet I²C path costs a new driver + a PCB.
- **Mounting** ⇒ a printed bracket for the single hole; the only "mount-forgiving" option is the ALPS, and it is exactly the one that breaks the USB lock and adds a hub client under a hub with a §0.22 history.
- **Pins** ⇒ R1 (above), or CS1237 if we also want to stop depending on the strap.
- **Rate / future tap-test (Order 6)** ⇒ nothing here *needs* changing now; 330 SPS is the shipped rate and 640 (CS1237) or 2 kSPS (ADS122C04) are only relevant if tap-testing ever demands it. Re-open the ADS122C04 question *only* together with a decision to fabricate a board.

**Ranking to carry forward:** **1) R2** · **2) R1** (same board, if the strap fails) · **3) CS1237** (only if the board itself must go, and only after the dimension/mount question is answered on a real board) · **4) ADS122C04** (technically best, schedule-worst; revisit only with a PCB decision) · **5) ADS1115** (16-bit + no `[load_cell]` + needs an amp; keep only as a "board with the amp built in" curiosity) · **6) ALPS** (a whole different probe + a 4th MCU; not a migration option).

### §0.26.8 UNKNOWNs left open by this pass (not guessed)

1. **CS1237 module dimensions / mass** — the one bounded web attempt returned no results page (DDG HTML bot-block); no dimension, no photo measurements, no vendor sheet captured.
2. **CS1237 noise / effective resolution** — no CS1237 datasheet read; no claim made.
3. **ADS122C04 price** — chip-only, TI store JS-rendered, no distributor quote captured; no hobby module found in the bounded search.
4. **ALPS price, mounting hardware, springs, and whether its load cell is included** — not stated in any doc read; `ALPS-logger` explicitly says Mellow publishes neither sensor, gain nor sensitivity (`README.md:203`).
5. **Our cell's true sensitivity and excitation voltage** — the 243 nV/g figure is derived from our own `counts_per_gram` (`printer.cfg:532`) and is stated as arithmetic, not measurement.
6. **ADS122C04 register-field compatibility with the ADS1220** — same 4-register architecture (ADS122C04 p.41 Table 17) but I did not diff bit fields against `SBAS501 §8.6`.

### §0.26.9 What this changes in the migration plan

- **Nothing to the target map.** §0.24.5/§0.24.7's R2 row stands as written; §0.25's JP2 answer stands as written.
- The fallback ladder is now explicit (§0.26.7) and the JP2 continuity check is the only physics item on the critical path for it.
- **Schedule note:** no option here justifies delaying the EBB36 window. If the bench pass on R2 (noise, mount, JP2 continuity) is going to be run at all, it should be run *inside* the migration window on the real toolhead, not as a separate board-buying cycle.

---

## §0.27 ADS122C04 re-evaluation with the Adafruit 6432 STEMMA QT module (2026-12-08)

**Status:** docs-only research. Read-only on the box (three scripted `grep`/`awk`/`wc`/`ls` passes, no writes). No config edits, no flash, no restarts, no `DECISIONS.md` / `PROJECT_STATUS.md` touches. Team task `01a2596f`.
**Sources read:** `adafruit.com/product/6432` (product page, price/stock/dims/features — fetched 200, 89 KB); `learn.adafruit.com/adafruit-ads122c04-24-bit-adc` + `/pinouts` + `/downloads`; the board's own Eagle schematic `github.com/adafruit/Adafruit-ADS122C04-24-Bit-ADC-PCB` (`…ADC.sch`, parsed for parts + nets); `github.com/adafruit/Adafruit_CircuitPython_ADS122C04` (`adafruit_ads122c04/ads122c04.py`); TI **ADS122C04** datasheet (`ti.com/lit/ds/symlink/ads122c04.pdf`, §9.2.3 **Figure 79 / "Resistive Bridge Measurement"**, p.59-60); the box's Klipper tree (v0.14.0-7-ge6c3e65f) for `load_cell.py` / `sensor_lis2dw.c` / `bus.py`; BTT's EBB36 Gen2 schematic text for the I²C port circuit.

**One-line verdict: the "no hobby module" objection is now dead, and that was never the whole objection.** Adafruit 6432 is real, **$19.95**, in stock, **25.5 × 17.7 × 4.7 mm / 1.6 g**, with **four mounting holes**, keyed JST-SH, and it does break out the full analog front end. But it is a **bare ADC breakout**: no bridge excitation, no input/reference filtering, and there is still **no Klipper `[load_cell]` driver** — and §0.27.4 shows that driver is **bigger than §0.26 said**, because every native `[load_cell]` family streams from **MCU-side C**. **R2 still wins this migration. C moves up to "the credible future / tap-test path".**

### §0.27.1 The module, as documented

| Fact | Value | Source |
|---|---|---|
| Part / product | Adafruit **6432**, "ADS122C04 24-Bit ADC — STEMMA QT / Qwiic" | product page |
| Price / stock | **$19.95** (1-9), $17.96 (10-99), $15.96 (100+), **78 in stock**, USD | product page price block |
| Board size / mass | **25.5 × 17.7 × 4.7 mm** (1.0 × 0.7 × 0.2 in), **1.6 g** | product page "Product Dimensions/Weight" |
| Mounting | **four** mounting holes (schematic: `U$25/U$27/U$29/U$30` = MOUNTINGHOLE) | product page; board .sch |
| Connectors | **two STEMMA QT (JST-SH 4-pin, keyed)** on opposite ends, Qwiic-compatible (`CONN3`/`CONN4`), **plus two 0.1" 6-pin headers** (`JP1`, `JP2`); a loose 0.1" header strip is included | product page; board .sch |
| STEMMA pinout | **SCL / SDA / VIN / GND** — the power pin is **VIN (2.5-5 V), not a regulated 3V3** — the board has **no regulator and no level shifter** | learn:pinouts ("VIN"); board .sch (no VREG part) |
| Analog breakout (`JP1`) | **AIN0 / AIN1 / AIN2 / AIN3 / REF_P / REF_N** — nothing else | board .sch nets (`AIN0`→`JP1.5`, `AIN1`→`JP1.4`, `AIN2`→`JP1.3`, `AIN3`→`JP1.2`, `REF_P`→`JP1.6`, `REF_N`→`JP1.1`) |
| Digital breakout (`JP2`) | **VCC / GND / SCL / SDA / !DRDY / !RESET** | board .sch nets (`JP2.1..6`) |
| On-board pull-ups | **R1 = 10 kΩ resistor pack** on SCL and SDA **to VCC**; **R3 = 10 kΩ** VCC→**!DRDY**; **R4 = 10 kΩ** VCC→**!RESET**; same pack also serves the ADDR jumpers | board .sch (`R1`/`R3`/`R4`, `SDA`/`SCL`/`!DRDY`/`!RESET` nets) |
| Address | **default 0x40**; **two solder jumpers (SJ1/SJ2)** ⇒ **4 boards on one bus** (TI's silicon allows **16** — A0/A1 each to DGND/DVDD/SDA/SCL — the board exposes only 4) | learn:pinouts; TI p.1, p.35 |
| LED | green power LED `D1` + `R2` (10 kΩ) + **SJ3** (closed by default) — cut SJ3 to kill it; at 10 kΩ it draws only ~0.14 mA at 5 V | board .sch nets (`D1.A`→`R2.1`, `D1.C`→`SJ3.2`) |
| Supply filtering | `C1` 0.1 µF + `C3` 10 µF on VCC; `FB3`/`FB4` ferrites to AVDD/AGND with `C5` 0.1 µF | board .sch |
| Assembly | SMD-populated from the factory; the 0.1" header ships loose (solder it yourself) | product page ("comes with a bit of 0.1in header") |
| Chip (per Adafruit + TI) | 24-bit, ΔΣ, PGA 1-128, up to 2 kSPS, up to 20 bits effective, internal 2.048 V ref (5 ppm/°C), external ref inputs, **two matched programmable current sources 10 µA-1.5 mA**, 2.3-5.5 V supply, 315 µA typ, 3-5 V logic, I²C up to Fast-Plus | product page features; TI p.1 |

### §0.27.2 Does it fix the objection? — yes for the module, no for the work

§0.26 ranked C last for "**chip-only, no hobby module found**". That half is now **wrong and must be corrected**: Adafruit sells exactly such a module, cheap and in stock (table above). But the sentence that *decided* C's rank was the one next to it — "≈150-220-line new `[load_cell]` module" — and §0.27.4 shows that estimate was **too optimistic**. So the honest update is: **C's availability objection is closed; C's effort objection is larger than first stated.**

### §0.27.3 Can this board actually read a load cell for `[load_cell]` duty? — yes electrically, **not** out of the box

- **The chip has the full bridge front end**: buffered differential inputs, PGA to 128, buffered differential reference (VREF must be ≥0.75 V and ≤ AVDD, TI p.4), and TI documents the exact use case — **§9.2.3 "Resistive Bridge Measurement" (p.59-60, Figure 79)** with a 4-wire **1 kg, 3 mV/V** load cell at **5 V excitation**, **gain 128**, 20 SPS. TI's stated rationale: *"the bridge excitation voltage is simultaneously used as the reference voltage for the ADC to implement a ratiometric bridge measurement … any drift in excitation voltage also shows up on the reference voltage, consequently canceling out drift error"*, and *"either the dedicated reference inputs can be used, or the analog supply can be used as the reference if the supply is used to excite the bridge"* (p.59). Kelvin-connect the reference pins to the excitation (p.59 note 1).
- **On this board the front end ends at the bare pins.** `JP1` is AIN0-3 + REF_P/REF_N and **nothing else**: no excitation source, no bridge connector, no input/reference filters (all `AIN*`/`REF_*` nets run straight from `IC1` to `JP1`; the only passives are the VCC/AVDD decoupling and the I²C/DRDY/RESET pull-ups). So a cell lands on **4 header positions plus 2 flying wires**, not on a screw terminal.
- **What the wiring needs beyond the board:**
  1. **Excitation**: our toolhead has 5 V on the I²C port (§0.27.4) — wire E+ → 5 V, E− → GND, and either REF_P/REF_N → those same 5 V/GND (proper ratiometric, TI's route) **or** leave REF unwired and configure AVDD as the reference (TI explicitly allows it, p.59) — the latter is 2 fewer wires.
  2. **Input/reference filtering**: TI's Figure 79 shows the standard ring — series resistors **RF1/RF2** in each input leg, a differential cap **CDIF1** across AINP/AINN, common-mode caps **CCM1/CCM2** to AGND, and **CDIF2** across the reference pins (p.59). **The board has none of these**; the exact component values are in Figure 79 and were *not* captured by my text extraction, so they must be taken from the figure (or TI's reference design package) — **UNKNOWN here by choice, not by guess**.
  3. **No 3.3 V on board** ⇒ the supply decision is a wiring decision (§0.27.4).
- Verdict on the engineering question: **the board is electrically capable** (the silicon's bridge design is literally TI's documented example) but it is a **bare breakout**, so the cell + excitation + filter is a small hand-wired network on the toolhead, not a plug-in. That is still far less integration than the ALPS (which needs its own MCU) and roughly comparable to the Plimsoll (which is *already* a bridge-ready board).

### §0.27.4 Wiring math on the EBB36 Gen2 — and the corrected driver size

**The EBB's I²C port (P6), from BTT's schematic (not the wiki prose):** 4-pin header carrying **5 V / GND / SCL / SDA**; **R34/R35 = 10 kΩ pull-ups to 3.3 V**; **R40/R41 = 470 Ω series** in each line with **D13/D15 RB521S-30 Schottky clamps to 3.3 V** (that is the "protection" the wiki describes). There is **no 3.3 V pin on P6** — only 5 V.

**Consequence of powering the Adafruit board from P6's 5 V:** the board's own **10 kΩ pull-ups (R1) go to its VIN = 5 V**. Combined with the EBB's 10 kΩ to 3.3 V the idle high would sit at ≈4.15 V, which the EBB's Schottkys clamp to ≈3.6 V, sinking ≈**140 µA** continuously — and, more importantly, **the ADS122C04's own V_IH is 0.7·DVDD (TI p.7, logic-input-high spec for SCL/SDA/A0/A1/DRDY) = 3.5 V at DVDD = 5 V**, so a 3.6 V bus high is only ~0.1 V of margin. **Recommended wiring is VIN = 3.3 V**: then both pull-up sets sit on 3.3 V (≈5 kΩ combined, no clamp current, idle 3.3 V) and V_IH = 2.31 V. Where to *get* 3.3 V on the toolboard is **not documented on P6** and is a **bench check** (UNKNOWN) — if no 3.3 V tap is reachable, running VIN = 5 V works but with the 0.1 V threshold margin and 140 µA of clamp current; cutting `R1` alone is *not* a fix because it does not change DVDD.
- *(Rest of the EBB side is already proven:* soft I²C on `PA7`/`PA6` is what BTT's own EBB36 Gen2 sample config uses for the BME280 — `i2c_software_scl_pin: EBB:PA7`, `i2c_software_sda_pin: EBB:PA6`; and `bus.py:307` accepts any `i2c_speed` ≥ 100000 (no maxval).)*

**GPIO count — better than §0.26 said:**

| Signals | Pins | Why |
|---|---|---|
| STEMMA QT only (SCL, SDA) | **2** | `!DRDY` and `!RESET` are **not on the STEMMA connector**; and both are pulled up on the board (R3/R4), so the chip runs and DRDY idles high if unwired |
| - plus `!DRDY` on `JP2` | **3** | conventional `data_ready_pin` style (`ads1220.py:80` makes it mandatory for that family, but the family as a whole does not: `cs1237.py` needs only clock+data) |
| - plus `!RESET` on `JP2` | 4 | optional — the **RESET command** exists, so the pin is convenience only |

So C costs **2 free GPIOs** (`PA6`/`PA7`) against R2's **4** — it *frees* two pins. **Bus load:** an RDATA transaction is 1 byte out + 3 bytes in ≈ 40 bit-times; at 100 kHz that is ≈0.4 ms ⇒ 330 SPS ≈ 13 % duty, 2 kSPS impossible; at 400 kHz ≈0.1 ms ⇒ 330 SPS ≈ 3 %, 2 kSPS ≈ 20 %. (Whether the G0B1's I²C can run Fast-Plus/1 Mbps — Adafruit's note that "2 kSPS needs 1 MHz I²C" — is **UNKNOWN**; the practical target is 400 kHz.)

**Driver size — CORRECTED UP, this is the real finding.** §0.26 estimated "~150-220 lines copying `cs1237.py`/`ads1220.py`". That is wrong for a *working* `[load_cell]` sensor, because **all four native families stream from MCU-side C, not from Python**:
- `src/sensor_ads1220.c` **179 lines**, `src/sensor_cs1237.c` **322**, `src/sensor_ads131m0x.c` **258** — each queues timestamped samples on the MCU and pushes them as a bulk message; the Python side (`ads1220.py` 229 lines, `cs1237.py` 124) is only config + decoding.
- `[load_cell]`'s contract is small — `add_client(cb)` (`load_cell.py:43`), `get_mcu()` (`:282`), and status coming straight out of the message as `msg['errors']`/`msg['overflows']` (`:296-297`), delivering `{'data': [[time, counts], …]}` (`:381` comment "must implement BulkSensorAdc") — so a Python-only module is *conceivable*, but it would be paced by the host/reactor and would not match the timing quality of a bulk stream.
- **The good news: MCU-side I²C streaming already has a template** — `src/sensor_lis2dw.c` (281 lines) includes `i2ccmds.h`, takes the device by `i2cdev_s` oid and reads its FIFO with `i2c_dev_read` (same pattern in bmi160 / icm20948 / ldc1612 / mpu9250).
- **Realistic true cost to "it works like a native sensor":** new `src/sensor_ads122c04.c` ≈200-300 lines (copy `sensor_lis2dw.c`'s I²C plumbing + `sensor_ads1220.c`'s sample/queue shape) **+** `klippy/extras/ads122c04.py` ≈150-200 lines (port `ads1220.py` onto `bus.MCU_I2C_from_config`) **+** the one-line `load_cell.py` dict entry + `Kconfig`/`Makefile`/protocol-version glue **+ an EBB36 firmware rebuild and a new verify/burn cycle** (i.e. every MCU that loads `[load_cell]` needs the new binary). **≈400-500 lines across C and Python, plus firmware discipline.**
- **The register half is nearly free**: Adafruit's MIT CircuitPython driver (`adafruit_ads122c04/ads122c04.py`) is a complete register-level reference — RESET/START/RREG/WREG/RDATA commands, all four config registers, the mux/gain/rate enums **including `RATE_330SPS`** (so today's 330 SPS is a native rate on this chip), 24-bit sign-extended read, and a status-register `data_ready` (proving a **poll-only** design is possible ⇒ the 2-pin case is real).

### §0.27.5 Mounting on a moving toolhead

- **25.5 × 17.7 × 4.7 mm, 1.6 g, four mounting holes** — mechanically this is *easier* than the `mini_ads1220` (which offers a **single** hole the operator says is still usable) and it is a proper 4-hole pattern rather than one screw.
- **Harness: real advantage.** STEMMA QT is a **keyed 4-pin JST-SH** — it cannot be reversed, unlike the Plimsoll's **unkeyed 2×6 2 mm** stack (the same class of trap as the reversed FAN0/FAN2 jumper order, §0.24.9). Price: the keyed cable also means you **cannot** re-purpose pins, and `DRDY`/`RESET` are only reachable via the unkeyed 0.1" header (`JP2`).
- **Against it:** the cell + excitation + filter network is **not on the board**, so the "harness" is really a 4-hole PCB *plus* a hand-built analog cluster on a moving gantry, and the board is ~2× the area of the small ADS1220 board.
- Net: **mounting is a win over the `mini_ads1220`; total wiring is not**, because the analog work moves from "already done on the Plimsoll" to "do it yourself".

### §0.27.6 Updated verdict and ladder

**For THIS migration: unchanged — R2 is primary.** Board in hand, **zero code**, **zero firmware rebuild**, the CS strap is board-designed and datasheet-cleared (§0.25), and it costs 4 free pins we provably have. The Adafruit module cannot be substituted into the window without writing ~400-500 lines and re-flashing the toolboard MCU; that is a **project**, not a migration step.

**C's new position: the future / tap-test path, ranked #2 behind R1 for *this* window but clearly ahead of where §0.26 put it on capability.** It is now the option to pick if (a) tap-test (Order 6) ever needs more than 330-640 SPS, (b) we tire of the `mini_ads1220`'s single-hole mount, or (c) we want a keyed, connectorized analog front end. It is no longer "unobtainable".

**What switching would cost, stated plainly:**
- **Buy:** 1 × Adafruit 6432 (**$19.95**) + 1 × STEMMA QT JST-SH 4-pin cable + a few passives for TI Figure 79 (RF1/RF2, CDIF1, CDIF2, CCM1, CCM2) + 0.1" header.
- **Write:** `src/sensor_ads122c04.c` (~200-300 lines, template `sensor_lis2dw.c` + `sensor_ads1220.c`), `klippy/extras/ads122c04.py` (~150-200, template `ads1220.py` onto I²C; register map free from Adafruit's driver), `load_cell.py` dict line, build/Kconfig glue.
- **Flash:** EBB36 Gen2 firmware rebuild (new binary ⇒ new config hash ⇒ the usual verify/burn discipline). **Nothing else on the printer changes** — no extra MCU, no CAN, no USB port, and it *saves* 2 GPIOs versus R2.
- **Versus staying:** R2 = solder one blob, done, today, reversible in one `cs_pin` edit.

**Ladder after §0.27:** **1) R2** (this migration) · **2) R1** (same board, fallback) · **3) ADS122C04 + Adafruit 6432** (*future/tap-test path; module exists, driver is the only cost*) · **4) CS1237** (still 2 pins/native, but mount and noise are less known than C's now) · **5) ADS1115** · **6) ALPS**. Note this swaps C above B — justified by: C now has a real module, **four** holes, a keyed harness, a **330 SPS** rate identical to today, 2 kSPS headroom, and a complete MIT register reference; B has no citable dimensions and no known noise figure. B stays on the sheet because it is **zero code**.

### §0.27.7 Residual UNKNOWNs

1. **No 3.3 V tap on the EBB36 Gen2 I²C port** (P6 = 5 V/GND/SCL/SDA per BTT schematic) — whether one is reachable elsewhere on the toolboard is a bench check, not a docs fact.
2. **The 5 V-power consequences are analysis, not measurement**: idle bus ≈3.6 V clamped, ≈140 µA clamp current, V_IH margin ≈0.1 V. Needs a meter before anyone commits to 5 V power.
3. **TI Figure 79's filter component values** were not captured by the PDF text extraction — take them from the figure/reference-design package.
4. **Noise / effective resolution at 330 SPS on this board** — TI's 20 SPS figure (31 mg repeatability on a 1 kg cell) does not transfer to 330 SPS; the noise table at that rate was not extracted.
5. **Fast-Plus / 1 Mbps I²C support** on the G0B1 (needed for the 2 kSPS dream) — UNKNOWN.
6. **STEMMA cable type needed** (A-A vs A-B) depends on which end plugs where; not resolved here.
7. Everything §0.26 already listed for C (silicon price vs board price, register-field diff vs the ADS1220) stands.

### §0.27.8 Corrections this section makes to §0.26

- §0.26's **"chip-only, no hobby module found" is superseded**: Adafruit **6432**, $19.95, in stock, documented pinout, four mounting holes.
- §0.26's **"≈150-220-line new `[load_cell]` module" is understated**: the native families are MCU-side C streamers (`src/sensor_ads1220.c` 179 / `cs1237.c` 322 / `ads131m0x.c` 258), so a comparable module is **≈400-500 lines over C + Python plus a firmware rebuild**; the register map itself is free (Adafruit's MIT driver).
- §0.26's **"2 pins + DRDY = 3"** is refined to **2 pins** for a poll-only design (`!DRDY`/`!RESET` pulled up on the board; Adafruit's driver polls the status register), 3-4 only if those signals are wired via `JP2`.
- §0.26's **ranking of C below CS1237** no longer holds on capability; it holds only on schedule for this window.

---

## §0.28 The operator's own KiCad project — definitive `mini_ads1220` pinout, JP2 truth, and the final R2 harness

*Task `01a2598a`. Source: the operator's project at `C:\Users\udrdr\Downloads\mini_ads1220`, opened **read-only** — every file was parsed as text, no KiCad application was launched, nothing was modified, moved or re-saved.*

### §0.28.0 What was in the project, and what each file is authoritative for

| File / dir | Used for |
|---|---|
| `plimsoll.kicad_pcb` | **The authority for this section.** Pad↔net pairing, pad shapes/coords, silkscreen text, courtyards, Edge.Cuts outline, stackup, thickness. KiCad 7 syntax, nets stored as `(net N "name")`. |
| `plimsoll.kicad_sch` | The **symbol** pin names (which `U1` pad is `DIN`, which is `~{CS}`, …) and the net labels (`B3`/`B4`/`B5`/`B6`/`C13`/`D2`/`D3`). |
| `jlcpcb/production_files/BOM-plimsoll.csv` | The parts actually bought (LCSC codes, values, quantities). |
| `jlcpcb/production_files/CPL-plimsoll.csv` | Which **side** each SMD part is on (12 parts, all `top`). |
| `Gerber/` | `plimsoll.GTL` + `.G1` + `.G2` + `.GBL` ⇒ **four copper layers**; `plimsoll.GML` outline; `plimsoll-POS-Bottom.csv` + `plimsoll-BOM-Bottom.csv` ⇒ **zero bottom-side SMD parts**. |
| `plimsoll-Fab-Top.pdf`, `mini.jpg`, `installed.jpg`, `installed2.jpg` | Present, but **not used as evidence** — this agent cannot read raster/PDF page content. `installed.jpg`/`installed2.jpg` are the operator's own photos of the fitted module and are the best available ground truth on the *intended mounting*; a human should look at them. |
| `plimsoll-Library.pretty/`, `plimsoll-backups/`, `.history/` | Not needed, not touched. |

Because the folder also contains **the JLCPCB production package for these very gerbers**, the `.kicad_pcb` is not just "a design" — it is the revision that was fabricated. That is what lets §0.28.2 drop a caveat §0.25 had to keep.

### §0.28.1 Item 1 — `J1`, the 12-pin interface header, definitively

`J1` = `Connector_PinSocket_2x06_P2.00mm_Vertical` (**female socket**, THT), footprint layer **`B.Cu`**, placed at **(29.48, 47.48) mm, rotation −90°**; pad pitch 2.00 mm, drill 0.8 mm, pad 1.35 mm. Pad 1 is the **only non-round pad** (`roundrect`) ⇒ the pin-1 marker is the square pad, exactly as on the far side of the connector the silkscreen draws a step-notch at the same corner (`B.SilkS` segments 28.42,47.48 → 28.42,46.48 → 30.48,46.48 and 28.42,47.48 → 28.42,48.54).

**Definitive pinout** (pin → world mm → net → role → `U1` pad; every row is a pad→net binding read out of the PCB):

| Pin | World (x, y) | Net | Role | `U1` pad | Direction |
|---|---|---|---|---|---|
| **1** | 29.48, 47.48 | **`VBUS`** | **5 V in** → `U5` VIN + EN (`U5.1`, `U5.3`), `C6.1` | — | power in |
| **2** | 29.48, 45.48 | **`+3V3`** | **3.3 V logic in** → `U1.13` **DVDD**, `C9.1` | 13 `DVDD` | power in |
| **3** | 31.48, 47.48 | `/B6` | CS selector leg → **`JP2.1`**, nothing else | (via JP2 to 2) | I/O (unused in R2) |
| **4** | 31.48, 45.48 | **`GND`** | ground | — | power |
| **5** | 33.48, 47.48 | **`GND`** | ground | — | power |
| **6** | 33.48, 45.48 | `/B5` | **MOSI** → `U1.16` | 16 `DIN` | in (to ADC) |
| **7** | 35.48, 47.48 | `/D2` | **dead end** — 1 pad, 0 track segments, no `U1` connection | — | — |
| **8** | 35.48, 45.48 | `/B4` | **MISO** → `U1.15` | 15 `DOUT/~DRDY` | out (from ADC) |
| **9** | 37.48, 47.48 | `/D3` | **dead end** — 1 pad, 0 track segments, no `U1` connection | — | — |
| **10** | 37.48, 45.48 | `/B3` | **SCLK** → `U1.1` | 1 `SCLK` | in (to ADC) |
| **11** | 39.48, 47.48 | **`GND`** | ground | — | power |
| **12** | 39.48, 45.48 | `/C13` | **`~DRDY`** → `U1.14` | 14 `~{DRDY}` | out (from ADC) |

**Row/column layout.** Two rows, 2.00 mm apart, with the odd/even pairs sharing an x:

- **Row A — `y = 47.48`** (1.67 mm from the tongue's bottom board edge at `y = 49.15`): **1, 3, 5, 7, 9, 11** = 5 V, `/B6`, GND, dead, dead, GND.
- **Row B — `y = 45.48`**: **2, 4, 6, 8, 10, 12** = 3.3 V, GND, MOSI, MISO, SCLK, DRDY.
- Columns at `x = 29.48, 31.48, 33.48, 35.48, 37.48, 39.48` (2 mm); rightmost pad is 1.72 mm from the board's right edge (41.2).
- ⇒ **every SPI/DRDY signal is on one row (B)** and every supply/GND is on the other (A) except pin 2. A builder who "counts six pins along a row" gets row B and then wires 5 V to pin 2 by accident — see H-1 below.

**Pin-1 orientation rule, unambiguous:** with the **ADC chip (and the load-cell JST) facing you, JST at the top**, pin 1 is the **bottom-left** pad and it is **the only square pad**. Turn the board over to solder `JP2` (bottom face) and the same pad is **bottom-right**.

**Silkscreen cross-check (bottom face).** Board-level text at `(31.05, 43.05) rot 270` on `B.SilkS` reads, as six two-token rows:

```
GND C13
D3  B3
D2  B4
GND B5
B6  GND
5V  3v3
```

Set-wise that is exactly `{5V, B6, GND, D2, D3, GND}` for one row and `{3v3, GND, B5, B4, B3, C13}` for the other — i.e. **the legend matches the netlist pair-for-pair**, which is a second, independent confirmation of the table above. Do not rely on the legend's *reading direction* to decide which physical row is odd; use the square pad.

#### The mis-pin hazard map (12 contacts, 2 mm, female socket on the module, **unkeyed**)

| # | Mistake | What lands where | Severity |
|---|---|---|---|
| **H-1** | **Row swap** — harness wired/counted 2 mm off, so each wire mates the *other* row of the same column | 5 V → **pin 2 = `+3V3` = `U1.13 DVDD`** (ABS max ≈3.6 V) ⇒ **`U1` destroyed**; GND → pin 3 `/B6` (inert); MOSI → pin 5 GND; MISO → pin 7 dead end; SCLK → pin 9 dead end; DRDY → pin 11 GND | **FATAL — the most likely builder error** |
| **H-2** | **End-for-end flip** (harness rotated 180° in its plane) ⇒ pin `k` mates pad `13−k` | 5 V → **pin 12 `/C13` = `U1.14 ~DRDY` (an ADC output)** ⇒ **`U1` destroyed**; and the DRDY wire → **pin 1 = 5 V** ⇒ **EBB36 GPIO destroyed**; SCLK → pin 3 `/B6` (with the factory JP2 bridge this is clocking the ADC's CS line); MISO → pin 5 GND; MOSI → pin 7 dead end; GND → pin 9 dead end | **FATAL ×2** |
| **H-3** | **Column shift +1** (off by one contact along the row) | 5 V → pin 3 `/B6` (inert); GND → pin 6 MOSI; MOSI → pin 8 MISO; MISO → pin 10 SCLK; SCLK → pin 12 DRDY; DRDY → past the end, dangling | bus dead, **no rail damage** |
| **H-4** | **Column shift −1** | 5 V → off the end, dangling; GND → **pin 2 `+3V3`** ⇒ after MOD-1 that is **GND across the LDO output** ⇒ **`U5` destroyed**; MOSI/MISO/SCLK each one pin early | **FATAL (LDO)** |
| **H-5** | Wired from the **front** face's pin-1 convention | same as H-2 (mirror) | **FATAL ×2** |

**Mitigations (adopt all three):** (a) **build by continuity, not by counting** — each wire must ring to the `U1`/`U5` pin named in the table below; (b) fill/blank the six unused contacts in the housing or mark them with heat-shrink so an off-by-one cannot be seated; (c) **first power-up on a current-limited 5 V bench supply (100 mA)** with the module alone, never straight onto the toolboard.

### §0.28.2 Item 2 — `JP2` verified: §0.25's conclusion is correct and the caveat is **dropped**

`JP2` = `Jumper:SolderJumper-3_P1.3mm_Bridged12_RoundedPad1.0x1.5mm_NumberLabels`, footprint layer **`B.Cu`**, at **(29.33, 36.41) rot 90**, pads on a 1.3 mm pitch, pad 2 = the 1.0 × 1.5 mm **rectangle**, pads 1 and 3 = rounded ends (and, unlike the library part, **no printed `1`/`2`/`3` on the silkscreen** — the only shape cue is the rectangular middle pad).

| Pad | World (x, y) | Net | Connects to |
|---|---|---|---|
| **1** | 29.33, 37.71 | **`/B6`** | `J1.3` **only** |
| **2** | 29.33, 36.41 | `Net-(JP2-C)` | **`U1.2` = the ADS1220's `~{CS}` — only** |
| **3** | 29.33, 35.11 | **`GND`** | the ground network (`J1.4`, `J1.5`, `J1.11`, `J3.2`, `U1.4`…) |

⇒ **§0.25's geometry-derived conclusion is exactly right, pad for pad**: pad 1 = header `~{CS}` leg, pad 2 = ADC `~{CS}`, pad 3 = GND, and the footprint's own name `…_Bridged12` = the factory link is **1–2**. Three independent facts now agree (net names, the footprint library name, and the copper/silks in the manufactured gerber package), so:

> **The continuity-check caveat from §0.25 can be dropped as a design question.** It is no longer "we infer the pads; probe them before trusting". The pads are known. Keep a *single* 20-second continuity check purely as build-time assembly insurance (§0.28.2 below), not as research.

**R2 build procedure — definitive bench instruction (`JP2` re-bridge 1–2 → 2–3):**

1. **Landmark:** `JP2` is on the **bottom face, directly behind the ADC** — its pads sit between `U1`'s two pin rows (pads at `y = 35.1/36.4/37.7` vs `U1` rows at `y = 38.575` and `32.850`). Because `U1` is on the **other** side, **use an iron, not hot air**.
2. **Identify the pads before touching them** (meter, continuity/beep):
   | Probe | Should ring to | Meaning |
   |---|---|---|
   | **pad 1** | `J1` pin 3 (and, *with* the factory blob, also `U1.2`) | `/B6` end |
   | **pad 2** (the small **rectangle**) | `U1` pin 2 (`~CS`) | **the ADC's CS** |
   | **pad 3** | `GND` (`J1.4`/`5`/`11`, `J3.2`) | **GND end** — the target |
3. **Cut the factory 1–2 bridge**: flux + solder wick, or score the ~0.3 mm copper neck with a scalpel at low angle. Iron ≈330 °C, short dwell.
4. **Verify the cut:** pad 1 ↔ pad 2 must read **open** (>1 MΩ).
5. **Bridge 2–3**: a single small solder blob across the 1.3 mm pitch. Add nothing else.
6. **Acceptance:** pad 2 ↔ pad 3 (GND) = **0 Ω**; pad 2 ↔ pad 1 = **open**; pad 2 ↔ `U1.2` = **0 Ω** (it is the same net).
7. **It is forgiving:** if someone bridges 2–3 *and* leaves the factory 1–2 in place, `U1.2` is still `GND` — the ADC still works, only pad 1/`J1.3` is also grounded (which the harness leaves unconnected anyway). **There is no destructive failure mode in this rework**; the only bad outcome is "no change", i.e. `~CS` still floating from the harness's point of view.

### §0.28.3 Item 3 — the load-cell connector `J3` and the analog front end

`J3` = `Connector_JST:JST_PH_B4B-PH-K_1x04_P2.00mm_Vertical` (vertical, THT), footprint layer `F.Cu`, at **(36.75, 23.65) rot 180**; pad 1 is the **roundrect** pad (the pin-1 marker), pads 2–4 oval. Silkscreen `E+ / E− / S− / S+` on both `F.SilkS` and `B.SilkS`, in pin order.

| Pin | World (x, y) | Net | Silk | Role |
|---|---|---|---|---|
| **1** | 36.75, 23.65 | **`+3.3VADC`** | `E+` | **bridge excitation = 3.3 V** (the board's own LDO output) |
| **2** | 34.75, 23.65 | **`GND`** | `E−` | excitation return |
| **3** | 32.75, 23.65 | `/Signal−` | `S−` | → `R8` 100 Ω → **`U1.10` = `AIN1`** |
| **4** | 30.75, 23.65 | `/Signal+` | `S+` | → `R7` 100 Ω → **`U1.11` = `AIN0/REFP1`** |

*Note the order: `S−` is pin 3 and `S+` is pin 4 — signal polarity is reversed relative to a "S+ then S−" habit. Wire to the silk, not to muscle memory.*

**Is "everything is already on the board" (§0.27) true?** Yes for **signal conditioning**, with two qualifications that matter:

| Block | Parts on the board | Status |
|---|---|---|
| Series (differential) filter | `R7`, `R8` = 100 Ω 0603 (LCSC `C22775`) | fitted |
| Differential cap across `AIN0`/`AIN1` | **`C7` = 100 nF** 0603 (`C14663`) — it sits between `U1.10` and `U1.11`, so it is the **filter**, not a decoupler | fitted |
| Common-mode caps to GND | `C1`, `C2` = 100 nF — **DNP, absent from the JLCPCB BOM** | **not fitted** |
| Excitation | `+3.3VADC` fed from `U5` (RS3236-3.3) — a plain rail, **no switch, no current source** ⇒ the bridge is **continuously powered** | fitted (always on) |
| Reference | `REFP0` = `+3.3VADC` (= excitation), `REFN0` = `GND` ⇒ **hardware is wired ratiometric** | fitted, **not used** (`vref: internal`, see below) |
| Clock | `CLK` (`U1.3`) tied to GND ⇒ internal oscillator | fitted |
| **ESD / TVS** | **none — the board has zero diodes** | **absent** |

So: the *conditioning* is all there; what is **not** there is any ESD protection, and the cell leads are guarded only by 100 Ω series plus the ADS1220's own internal ESD diodes. Also note the front end is **3.3 V-excited, not 5 V** — §0.24.1 wrote "Excitation±" with no voltage.

**Gain/excitation sanity (arithmetic).** With `gain: 128` and `vref: internal` (2.048 V) the full-scale differential input is **±2.048/128 = ±16 mV**. A 3.3 V-excited cell at 1 mV/V full load puts **3.3 mV** across the bridge ⇒ comfortably inside ±16 mV, so the 3.3 V excitation does **not** force a gain change relative to the live tuning. (`vref: internal` is what the live block uses, `Live Printer/config/printer.cfg:531`; the hardware's external option is `vref: REF0` per `ads1220.py:63`, and `REF1` is the one that conflicts with an `AIN0_AIN1` mux — `ads1220.py:68-73` — so `REF0` would be the correct external experiment if drift ever shows up. **Nothing to change now.**)

**Cell reversal.** `JST PH` is a keyed series, so the plug cannot be reversed by accident. If it is force-fitted or re-pinned: `E+`↔`S+` and `GND`↔`S−` ⇒ the bridge is fed backwards through the 100 Ω signal path and the ADC sees ≈3.3 V differential. Since `AVDD` = 3.3 V, that is **at** the analog absolute-maximum, not above it ⇒ expect **garbage readings and no rail damage**, but the 100 Ω resistors then carry the bridge current (≈0.1 W). Do not test it; wire to the silk.

### §0.28.4 Item 4 — board physical

**Outline** (`Edge.Cuts`, closed loop; all coordinates mm):

| Feature | Extent |
|---|---|
| Overall bbox | **15.12 × 29.15** (`x` 26.08…41.20, `y` 20.00…49.15) |
| Main body | 15.12 × 20.36 (`y` 20.00…40.36) |
| **Tongue** (carries `J1` only) | 13.43 × 6.35 (`x` 27.77…41.20, `y` 42.80…49.15) |
| Left-edge relief | concave arc `(29.223, 40.360) → (30.457, 41.505) → (29.383, 42.800)`, **R ≈ 1.22 mm**, deepest point `x = 30.457` — i.e. a bite ≈2.2 mm into the tongue's left edge, purpose **undocumented** |
| Thickness / layers | **1.60 mm**, **4 copper layers**: `F.Cu / 0.1 prepreg / In1.Cu / 1.24 core / In2.Cu / 0.1 prepreg / B.Cu` (`setup.stackup`), corroborated by `Gerber/plimsoll.GTL + .G1 + .G2 + .GBL` |
| Vias | tented on both sides (`setup.tenting`) |

Four layers with 0.1 mm to the inner copper is good news for the analog front end: the filter has a solid reference immediately under it.

**Mounting — exactly one hole.** `H1` = `MountingHole_3.2mm_M3`, **NPTH 3.2 mm** (electrically isolated), at **(36.60, 31.84)**: right side of the main body, **4.60 mm** from the right edge, 8.5 mm up from the tongue step, **17.2 mm** from `J1.1`, **8.2 mm** from `J3.1`, and **5.1 mm** from the nearest part (`C8` at 33.33, 35.805). An M3 pan head (≈Ø5.5) clears every component. The nearest *board feature* is the relief arc's neighbourhood only in `y`; nothing else is within 4 mm of the hole.

**Faces and stacking (cable vs stacked).**

| Item | Face | Consequence |
|---|---|---|
| All 12 SMD parts (`POS-Top.csv` 12 rows, `POS-Bottom.csv` empty) | **top** | ADC, LDO, filter, caps all face away from the mating header |
| `J1` 2×6 2 mm **female socket** | **bottom** | the harness must be a **male** 2×6 2 mm header plugging in **from below**; the ADC faces up |
| `J3` JST PH | **top** | the load-cell plug enters from **above**, i.e. the **same** side as the ADC and the **opposite** side from the harness — route the cell cable around the board, not across `U1` if avoidable |
| `JP2` solder jumper | **bottom** | do the R2 rework **before** the module is mounted/plugged |
| Board-level silk (`CDS1220 Mini`, project URL, the `J1` pin legend) | **bottom** | the labelled face *is* the harness face — read it from below |

**Heights: UNKNOWN.** The project carries 3D-model *links* (`J1`, `J3`, `U1`, `U5`, passives) but no dimensions, so nothing here may be quoted as a clearance. Firm physical facts only: `J1` is a 2 mm-pitch **vertical THT pin socket**, `J3` a **vertical JST PH**, everything else ≤ 0805 / SOT-23-5 / TSSOP-16. **Measure with calipers** before designing a bracket.

**Mounting recommendation that falls out of the geometry** (answers §0.24.5's "free-hanging board" risk using the board's own hardware): a small bracket that carries a **2×6 2 mm male header** for the socket **plus** an **M3 standoff at `H1`** supports the module at both ends 17.2 mm apart — no pouch, no strain-relieved strap.

### §0.28.5 Item 5 — the **FINAL R2 HARNESS TABLE**

#### MOD-1 (new prerequisite): one wire, `+3.3VADC` → `+3V3`

The single most important finding of the whole parse: **this board needs *two* supply rails, and the EBB36 Gen2 can only supply one of them.**

| Rail | Pads on the board | Fed by |
|---|---|---|
| **`VBUS` = 5 V** | `J1.1`, `U5.1` (VIN), `U5.3` (EN), `C6.1` | the harness |
| **`+3.3VADC`** | `U5.5` (VOUT), `U1.12` AVDD, `U1.9` REFP0, `J3.1`, `C8.1`, `C10.1`, `C11.1`, `C12.2` | the on-board LDO |
| **`+3V3`** | **`J1.2`, `U1.13` DVDD, `C9.1` — and nothing else** | **the harness only** |

There is **no** resistor, jumper or net-tie between `+3V3` and `+3.3VADC` (the BOM contains exactly two resistors, both 100 Ω in the filter). `U1.13` is `DVDD` per `plimsoll.kicad_sch`, so 5 V alone powers the analog side and leaves the digital core dead. And the EBB36 Gen2 has **no 3.3 V connector pin** to bring it out (`sch36.txt`: the I²C port is 5 V/GND/SCL/SDA with `R34`/`R35` 10 k to 3.3 V and `R40`/`R41` 470 Ω + `RB521S-30` clamps; every other header is 5 V, 24 V or a GPIO — §0.27.7 UNKNOWN 1 stands).

⇒ **MOD-1:** solder **one 30 AWG wire from `U5` pin 5** (world **36.13, 40.615** — the LDO's VOUT pad, 1.325 × 0.6 mm) **to `J1` pin 2** (29.48, 45.48; 8.2 mm, the shortest run). Fallback if the SOT-23 pin is too fine: **`J3` pin 1** (36.75, 23.65) is the same net and is a through-hole.

- **Verify before power:** `J1.2` ↔ `U5.5` = 0 Ω.
- **Verify with power:** 5 V on `J1.1` ⇒ **3.3 V on `J1.2`** (and ~3.3 V on `J3.1`).
- **Consequence:** the module becomes **single-supply 5 V**; the LDO now carries AVDD + DVDD (≈0.5 mA — trivial), and `J1.2` is left **unconnected in the harness**.
- **Warning:** after MOD-1 the module must **not** be re-stacked on a Plimsoll host (which supplies its own 3 V3 on `J1.2`) without removing the strap — two sources on one node.

#### The harness (7 conductors, 4 EBB36 connectors, EBB36 side identical to §0.24.4/§0.26)

| # | EBB36 Gen2 pin | EBB36 landing point | `J1` pin | Board net | ADS1220 pin | Klipper option (MCU name `extruder_mcu`, §0.24.5) | Wire colour |
|---|---|---|---|---|---|---|---|
| 1 | **`5V`** | **I²C port** (`P6`) | **1** | `VBUS` | (→`U5` VIN/EN) | — (power) | **red** |
| 2 | **`GND`** | **I²C port** (`P6`) | **4** | `GND` | `DGND` (4/13) | — (power) | **black** |
| 3 | **`PA7`** (the port's `SCL`) | **I²C port** (`P6`) | **10** | `/B3` | **1 `SCLK`** | `spi_software_sclk_pin: extruder_mcu:PA7` | **yellow** |
| 4 | **`PA6`** (the port's `SDA`) | **I²C port** (`P6`) | **6** | `/B5` | **16 `DIN` (MOSI)** | `spi_software_mosi_pin: extruder_mcu:PA6` | **green** |
| 5 | **`PB5`** | **probe port**, servo/control pin (§0.24.4: the only "direct connection to the MCU") | **8** | `/B4` | **15 `DOUT` (MISO)** | `spi_software_miso_pin: extruder_mcu:PB5` | **white** |
| 6 | **`PD0`** | **filament port** | **12** | `/C13` | **14 `~{DRDY}`** | `data_ready_pin: extruder_mcu:PD0` | **blue** |
| 7 | — (software) | — | **— (none)** | — | — | `cs_pin: extruder_mcu:PA2` — **phantom**, onboard run LED (never wired) | — |
| 8 | optional 2nd `GND` | I²C port, 2nd ground wire | **11** | `GND` | `DGND` | — | **black** |
| M | **MOD-1** strap | on the module | (`J1.2` unused) | `+3.3VADC`→`+3V3` | 13 `DVDD` | — | (on-board wire) |

**Not wired, deliberately:** `J1.3` (`/B6` — supplied by the `JP2` 2–3 blob), `J1.2` (supplied by MOD-1), `J1.5`/`J1.11` (redundant GND; `J1.11` only if #8 is used), `J1.7`/`J1.9` (**dead ends** — nothing to connect).

**Config block this table maps to** (klipper `v0.14.0-7`; option names verified against the live block `Live Printer/config/printer.cfg:520-533` and `klippy/extras/ads1220.py`):

```
[load_cell plimsoll]
sensor_type: ads1220
cs_pin: extruder_mcu:PA2                 # phantom; see JP2 2-3
data_ready_pin: extruder_mcu:PD0         # J1.12  /C13  -> U1.14 ~DRDY
spi_software_sclk_pin: extruder_mcu:PA7  # J1.10  /B3   -> U1.1  SCLK
spi_software_mosi_pin: extruder_mcu:PA6  # J1.6   /B5   -> U1.16 DIN
spi_software_miso_pin: extruder_mcu:PB5  # J1.8   /B4   -> U1.15 DOUT
spi_speed: 256000
input_mux: AIN0_AIN1
gain: 128
sample_rate: 330
vref: internal
counts_per_gram: 127.5427
reference_tare_counts: -115000
```

(`bus.MCU_SPI_from_config(config, 1, …)`, `ads1220.py:76` ⇒ mode 1 is set in code, not in the config; `data_ready_pin` is required and must be on the same MCU, `ads1220.py:80-87`.)

**Build & first-power sequence.** 1) continuity-check every wire to the **`U1`/`U5` pin**, not to the pad number; 2) `JP2` 2–3 (§0.28.2) and **MOD-1** (§0.28.5) done and verified; 3) power the module alone from a **current-limited 5 V** (expect well under 1 mA before the ADC is talked to) and confirm 3.3 V on `J1.2`/`J3.1`; 4) then connect to the EBB36 and `FIRMWARE_RESTART`. Sleeve length ~10–15 cm, kept away from the heater and fan PWM (§0.24.5 unchanged; drop to `spi_speed: 128000` if reads look noisy).

**Cost of R2 as now specified:** one solder blob (`JP2` 2–3), one wire (**MOD-1**), 7 harness wires, and the I²C port + the filament input + the probe port's servo pin are consumed on the EBB36.

> **⚠ Cross-reference to `D-20261208s` (landed *after* this parse, `7ca8e03`): the `PD0` row above is a contested pin.** The operator now needs a **toolhead filament sensor on the EBB36** in the MMU era, `PA15` is **not** sacrificeable (the X endstop lives on the toolhead) and `PC7` is untouchable — so R2's four free GPIOs (`PA6`, `PA7`, `PB5`, `PD0`) leave **zero** MMU-era headroom. **⚠ CORRECTION (2026-12-08, §0.29.6): this "zero headroom" sentence is WRONG and is withdrawn.** `PB8` (the probe port's opto-isolated input, `P4` pin 1) is free in this build because the probe is the Cartographer — so R2 leaves exactly one protected, isolated input and the MMU toolhead sensor has a home at no hardware cost. Everything else in this blockquote stands. This does **not** change the R2 table for *this* window (no MMU today, per `D-20261208r`/`D-20261208s`), and it is **not** re-litigated here: the pin-budget consequences, the exhaustive EBB36 pad hunt and the `ADS122C04`/Adafruit-6432 escape hatch are **§0.29's** deliverable (task `01a25993`). What §0.28 owes that task is this precise fact: **`J1` needs exactly the four wires `PA6`/`PA7`/`PB5`/`PD0` and nothing about the *board* can shrink that number** — the only way to return a pin to the EBB36 is to change the *driver* (a native `[load_cell]` I²C family) or to strap CS low (already done) — i.e. the board is not the lever, the transport is.

### §0.28.6 Item 6 — surprises, and the corrections this section forces on earlier records

| # | Finding | Record that must be amended |
|---|---|---|
| **C-1 (blocking)** | The board needs **5 V *and* 3.3 V**. `DVDD` (`U1.13`) is on `+3V3`, which exists **only** on `J1.2`; nothing on the board links it to the LDO's `+3.3VADC`. 5 V alone leaves the ADC's digital core unpowered. | **§0.24.1** "the board expects **5 V** on the header, not 3.3 V" — half right; **§0.24.5** "Power: 5 V + GND from the I²C header" — **incomplete**; **§0.26** "power 5 V + GND from the I²C header" — **incomplete**. All three now need **MOD-1**. |
| **C-2** | **There are no ESD diodes or TVS on this board.** `D2`/`D3` are net labels for the host MCU's `PD2`/`PD3` (same family as `B3`/`B4`/`B5`/`B6`/`C13`), and they reach **`J1.7` and `J1.9` only**, with zero track segments and no `U1` pin. The BOM has two resistors and six capacitor values, no diodes; `U1.6`/`U1.7` are explicitly unconnected. | **§0.24.1**'s "`D2`/`D3` ESD diodes on the SPI/DRDY nets" ⇒ **wrong**; delete. (Good news: `J1.7`/`J1.9` are free dead ends.) |
| **C-3** | Decoupling is **not** what §0.24.1 described: `VBUS` has `C6` = **1 µF**; the 10 µF (`C11`) and 1 µF (`C10`) sit on the **`+3.3VADC`** analog rail; `C7` is the **differential filter across `AIN0`/`AIN1`**, not a supply cap. | **§0.24.1** "`C11 10u` on VBUS, `C7/C8/C9 100n`". |
| **C-4** | Excitation is **3.3 V** (`J3.1` = `+3.3VADC` = LDO output), not 5 V; the hardware is wired **ratiometric** but the driver runs `vref: internal`. | **§0.24.1 / §0.26** — worth stating explicitly; no config change. |
| **C-5 (new, mechanical)** | Single M3 **NPTH** hole at (36.6, 31.84); 4-layer 1.6 mm; tongue 13.43 × 6.35; `J1` is a **female socket on the bottom**, `J3` on the top, `JP2` on the bottom ⇒ the harness header must be **male**, the rework happens before mounting, and the board can be supported at **both** ends (header + hole). | **§0.24.5**'s mechanical risk bullet — the board's own hardware is the fix, no pouch needed. |
| **C-6 (cosmetic)** | Silk prints **`CDS1220 Mini`**; `J3`'s value field says **`Loadd Cell`**; the `J1` legend exists **only** on the bottom face and `JP2` has **no printed pin numbers**. | none — noted so nobody is surprised. |

**Thermal / 85 °C question:** every fitted part is **ceramic SMD** (0603/0805) plus two ICs; the only through-hole parts are `J1`/`J3` (hand-fit, absent from the JLCPCB BOM). **No electrolytic, no tantalum** anywhere ⇒ there is no wet-capacitor life/venting limit on the toolhead. Part-level dielectric/voltage ratings are **not** in the project (the BOM carries LCSC codes only) — see UNKNOWN 3.

### §0.28.7 Residual UNKNOWNs

1. **Component heights** — `J1` socket, `J3` JST PH, and the clearance under the tongue. The project has 3D-model links, not dimensions. Calipers.
2. **Purpose of the R≈1.2 mm left-edge relief** (y 40.36…42.80, deepest x 30.457). Not documented; do not design a bracket into that space until it is understood.
3. **Dielectric/voltage of the four passive BOM lines** (`C22775` 100 Ω, `C14663` 100 nF, `C15850` 10 µF, `C28323` 1 µF) — LCSC codes captured, datasheets **not** fetched in this task.
4. **Whether the operator's physical board matches this revision** — the folder holds the matching JLCPCB package, so *probably*; the §0.28.2 ring-out settles it in 20 seconds.
5. **`PB5` as an SPI MISO** — §0.24.4's "no protection, direct MCU connection" stays a **documentation** fact; no measurement taken.
6. **No EBB36 `[load_cell]` bring-up has happened yet**, so 256 kHz soft SPI over a harness next to a 120 W heater is still unproven on this hardware (unchanged from §0.24.5).
7. Alternatives ladder UNKNOWNs from §0.26/§0.27 are unchanged and unaffected by this parse.

### §0.28.8 Mounting consequence of the operator's decision (`D-20261208u`, `1cb7047`) — **M3 standoff only**

*The operator **declined** this section's "cheap mechanical win" (a 2×6 male-header bracket + a second M3 point, two-point support). Recorded here rather than re-litigating it: `D-20261208u` is a decision, and the consequence has to be stated honestly instead of quietly disappearing.*

The risk §0.24.5 raised — a free-hanging board on a moving toolhead — is **not retired by a single-hole M3 standoff**. One standoff fixes the board's *translation* at one point and its rotation about that point not at all: the module can still pivot on the screw axis, and the load path that actually matters is now the one the operator's choice creates — **the 12-pin socket's tongue carrying a plug that is retained only by friction**. The 15.12 mm tongue is the lever arm; every harness tug, every Y reversal and every toolhead bump is a bending moment into the socket solder joints and into the plug's friction fit, and the plug was designed as a *board-to-board-ish* pigtail plug, not as a strain-relieved connector.

**Mitigations that remain available without redesigning anything (operator picks later, none of them block the GO):**

1. **Strain-relieve the harness** — a zip tie or a small adhesive P-clip anchoring the 6/7-wire bundle to the toolhead body within ~3 cm of the plug, so the plug never sees cable tension. This is the single highest-value action and it is free.
2. **Keep plug retention** — do not rely on friction alone; a dab of neutral-cure RTV or a releasable gel on the plug body, or a small printed keeper that clamps the plug against the standoff, restores the retention the declined bracket would have provided.
3. **A twist-lock / friction-fit second point is still possible without a bracket** — one adhesive pad (3M VHB class) under the tongue, or a single shoulder washer at the M3 hole used as a *rotational* key against the toolhead face. Neither is a redesign; both are "one more part", which is exactly what the operator declined *in bracket form*.
4. **Mount the flat side down and keep the tongue's long axis parallel to the harness exit**, so the cable's natural bend does not peel the plug sideways.

**One non-negotiable that the standoff choice creates (BTT's own instruction, `bttwiki.txt:441-443`):** every mounting hole on this board is tied to the ground rail through a **100 kΩ** resistor, and BTT says explicitly — *"To take full advantage of this feature, ensure that you use conductive mounting between the toolboard and the motor chassis"* — because that path is what bleeds static charge off the motor/chassis before it becomes an ESD strike that resets the MCU. **So the M3 standoff must be metal (aluminium/brass), the screw must be metal, and the standoff must land on a chassis-grounded surface** — a nylon/plastic standoff silently disables the feature. If the chosen surface is not conductive, BTT's own fallback applies: **run a wire from a mounting hole to the chassis with ring terminals on both ends.** With a single standoff this matters *more*, not less, because there is exactly one bleed path.

**What must be watched at first power and on the first few prints:** socket/plug creep (a visible gap appearing at the socket edge), intermittent `load_cell` **`data_ready`** timeouts or garbage counts (the DRDY line is `PD0`, the longest unscreened run in the harness), and any change in the noise floor after a print (a loose plug shows up first as noise, not as an error). None of this changes R2, MOD-1, `JP2` or the pin budget.

---

## §0.29 MMU-ready toolhead pin budget — can the load cell be the filament sensor, and where does a future presence switch land?

*Task `01a25993`, read-only (docs + schematic + Klipper source; **no box access, no config, no flash**). Sources: `sch36.pdf` page 1 (the EBB36 Gen2 schematic, extracted with PyMuPDF word coordinates — pin↔net labels read by adjacency), the BTT wiki text (`.tmp/ebb36/bttwiki.txt`), the vendor sample `generic-bigtreetech-ebb36-2.cfg` (`.tmp/ebb36/s36.txt`), and Klipper `klippy/extras/load_cell.py` + `load_cell_probe.py` (fetched fresh this session, `load_cell_probe.py` = 30 984 B, master).*

**Headline, three lines.**

1. **Presence check: NO.** The load cell cannot answer "is filament present". It measures force on its own beam; at the moments you need the answer (idle, after a cut, before a load) there is no force, and during extrusion a runout is indistinguishable from air-printing / under-extrusion / a clog re-opening. **Nothing in Klipper binds a load cell to `filament_switch_sensor` or `filament_motion_sensor`.**
2. **Jam / extrusion-signature monitoring: yes-ish, and out-of-tree.** The raw stream and the MCU-side analog trigger both exist and work, but no shipped Klipper object does runout detection — you would write a client. **No in-tree pressure-advance auto-tune path tied to a load cell exists.**
3. **The pad hunt is EMPTY *for a bare pad* — but `PB8` is not a pad, it is a whole protected input, and it survives.** The EBB36 Gen2 exposes **zero spare switch-capable *bare* pads** (no test points, no SWD header, unspent MCU pins have no copper), **but the probe port is free in this build** (the probe is the Cartographer, its own MCU), so **`PB8` = `PROBE_OUT` = the opto-isolated, ESD/over-voltage-protected, hardware-pulled-up, RC-filtered input of `P4` pin 1 is available as the MMU toolhead filament sensor**. ⇒ **R2 stands unchanged for this window**, and the MMU era needs **no** `ADS122C04`/6432 migration: that path is demoted to an optional luxury.

> **⚠ §0.29.2's "EMPTY" verdict and §0.29.3's "C04/6432 is the only no-sacrifice route" line are WITHDRAWN.** `D-20261208s`'s "R2 leaves zero MMU-era headroom" is **wrong**, exactly as the lead suspected (`01a259a4`). The correction is **§0.29.6** (written after the headline above and after §0.29.2/§0.29.3, which are left standing as the record of what was searched — read them as *"no bare pad exists"*, not *"no input exists"*).

### §0.29.1 Question 1 — the load cell as a toolhead filament sensor, itemized

**What the software actually gives you.**

| Facility | Where | What it is |
|---|---|---|
| Force→counts streamer | `load_cell.py:43` `add_client(cb)`, `:395` `add_mux_endpoint("load_cell/dump_force", …)` | a callback firehose of `[time, counts]` samples; this is the only "sensor" API |
| Tare / calibrate / read / diagnostics | `load_cell.py:86` `LOAD_CELL_TARE`, `:94` `LOAD_CELL_CALIBRATE`, `:98` `LOAD_CELL_READ`, `:110` `LOAD_CELL_DIAGNOSTIC` | one-shot calibration & health, **not** a presence input |
| Probe-by-force | `load_cell_probe.py:357-358` `set_trigger("abs_ge", …)`, article in `trigger_analog` (imported `:15`) | an **MCU-side** comparator on the force stream that fires a probe move |
| Thresholds | `load_cell_probe.py:268-271` `trigger_force`, `force_safety_limit` (default 2000 g) | grams, used for Z-probing |
| Standard probe commands | `load_cell_probe.py:693` `probe.ProbeCommandHelper(config, self)` | `PROBE`, `QUERY_PROBE`, `PROBE_ACCURACY`, `Z_OFFSET_APPLY_PROBE` |
| Tap test | `load_cell_probe.py:632-637` `LOAD_CELL_TEST_TAP` | verifies the cell is alive |
| Pressure advance | **nothing** — neither file mentions `pressure` or `advance` | **there is no in-tree load-cell PA auto-tune** |

**Verdict table.**

| Question the MMU needs answered | Can the Plimsoll cell answer it? | Why |
|---|---|---|
| "Is filament present after the cutter / is the path loaded?" (binary, any time) | **NO** | the cell senses force on its beam; no filament, no force. There is no load-cell entry point in `filament_switch_sensor`/`filament_motion_sensor` |
| "Did the filament run out mid-print?" | **NO as a discrete event**, *maybe* as a force-collapse signature | a runout during extrusion looks like air-printing, under-extrusion or a partly-cleared clog; a 127.5 counts/g cell + 330 SPS cannot make that a **binary** you would trust to cut/retract an MMU |
| "Is there a jam / is the nozzle pushing too hard?" | **yes-ish** | the force stream + the MCU comparator are exactly this; a user client could threshold it. Out-of-tree, unvalidated, and no shipped runout object exists |
| "Tune pressure advance from force?" | **NO** | no in-tree path; `loading`/`probe` are the only consumers |

**Why the physical arrangement cannot rescue it.** The board sits on the toolhead (§0.28), but the cell measures whatever is bolted across *its* beam — and the live config's own comment calls it a "bed load cell" (§0.23.1). Either way the filament path is **not** routed over the sensing beam, so the MMU's question is not in the signal. A design that *did* route the path over the beam would be a different mechanical build, not a config change.

**Conclusion for the record: the lead's relayed claim ("the load cell can itself serve as a filament sensor") is wrong for the MMU sense** — it is true only in the weak sense of "a force stream exists that a bespoke script could watch during extrusion".

### §0.29.2 Question 2 — the exhaustive EBB36 Gen2 pad hunt (result: empty)

**Method.** Page 1 of `sch36.pdf` holds the MCU symbol with a net label on every connected pin. Pin names and their adjacent labels were read by word-coordinate adjacency (labels sit 2–4 pt left of the pin name on the same baseline), then **every candidate token was searched for a second occurrence anywhere on the page** — a second occurrence would be a net label / wire elsewhere. Result: `PC13`, `PC14`, `PC15`, `PA1`, `PA9`, `PA10`, `PB0`, `PB7`, `PB9`, `PB15` each occur **exactly once, as the symbol pin name** ⇒ **no net, no label, no connection**. `TP1`/`TP2`/`TEST`/`SWDIO`/`SWCLK` occur **zero** times ⇒ **no test pads and no SWD header exist on this board**.

**Every accessible (connector-borne) signal pin, and what eats it:**

| MCU pin | Schematic net | Function | Connector | State under the migration |
|---|---|---|---|---|
| PD3 | `FAN0_MOSFET` | part-cooling fan PWM | FAN0 | used |
| PA5 | `FAN1_MOSFET` | hotend fan PWM | FAN1 | used |
| PD2 / PA4 | `FAN2_MOSFET` / `FAN2-DET` | 3-wire fan PWM / **tach** | FAN2 | used (tach = the last-resort donor) |
| PA3 | `TH0` | hotend thermistor | TH | used |
| PC7 | `RGB` | neopixel (buffered) | RGB | used — **operator: untouchable** |
| PA11 / PA12 | `DM_MCU` / `DP_MCU` | USB D−/D+ | USB-C | used (locked transport) |
| PB12 / PB13 | `CAN_RX` / `CAN_TX` | CAN transceiver `U11` (SIT1042TK/3) | CAN | wired to the transceiver ⇒ contention, **NO** |
| PB8 / PB5 | `PROBE_OUT` / `SERVOS` | probe signal (**behind an EL357N opto**) / servo (**direct MCU connection**) | probe | PB8 unusable (opto); **PB5 = MISO in R2** |
| PB4 | `HE_PWM` | heater | heater | used |
| PB14 / PA8 / PB6 / PB3 / PD1 | `STEP` / `DIR` / `EN` / `MOT_UART` / `DIAG` | extruder motor + TMC2209 | motor | used |
| PD0 | `FIL_DET` | filament switch (native protected input) | switch | **DRDY in R2** ← the collision |
| PA15 | `EndStop` | endstop | switch | X endstop — **operator: untouchable** |
| PA6 / PA7 | `SDA` / `SCL` | I²C port | I²C | SDA/MOSI + SCL/SCLK in R2 |

**The candidates the lead named, one by one:**

| Candidate | Electrical verdict | Mechanical verdict | Call |
|---|---|---|---|
| **PA2** (`RLED`) — run/status LED | fine as GPIO; **already spent** as the load-cell phantom `cs_pin` | exposed only as an LED — no pad | **NO**, and see the note below |
| **`2DW_CS` PB1, `2DW_CLK` PB2, `2DW_MISO` PB11, `2DW_MOSI` PB10** (LIS2DW12 `U12`) | **no contention**: `2DW_CS` has a **10 kΩ pull-up `R59`**, and `R58`/`R60`/`R61` = 20.5 k on CLK/MISO/MOSI, so with no `[lis2dw]`/`[adxl345]` section the chip is **de-selected** (CS high) and `SDO/SA0` stays high-Z ⇒ these are ordinary MCU GPIOs and a slow opto input would work | **they terminate on `U12` (LGA) and the LQFP48 leads only** — no pad, no via, no header; using one means micro-soldering 0.5 mm leads on a moving toolhead | **NO** for a runbook (the *electrical* objection is dead, the *mechanical* one is decisive) |
| any free **test pad** | — | **none exist** (`TP*`/`TEST` absent from the schematic) | **NO** |
| **BOOT0 / PA14** | has the boot button `K1` + `R18` 10 k pull-down | pad exists — but **BOOT0 is sampled at reset**: a filament switch holding it high would boot the ROM bootloader instead of Klipper, on a toolboard you then cannot talk to | **HARD NO** (also the recovery entry point) |
| **/NRST (PF2)** | reset button `K2` | exposed | **NO** — a reset switch is not an input |
| **PA4** (FAN2 tach) | input, exposed on the FAN2 connector (`FAN2-DET`) | exposed on FAN2 | **last resort only** — you lose the tach you asked to keep |
| **PA0** (motor-driver NTC) | ADC input with a soldered divider (`3.3V → R57 2.2 k → NTC → R67 → GND`, `C56` 2.2 µF) | **not broken out** | **NO** |
| **PA13** (SWDIO) | — | no SWD header exists on the board | **NO** |
| unconnected set `PC13, PC14, PC15, PA1, PA9, PA10, PB0, PB7, PB9, PB15` | would work as GPIOs | **bare LQFP48 leads, nothing else** | **NO** |

> **Bonus finding for the §0.28 runbook:** `PA2` drives the red run LED through `R23` 1.5 k + `D11` **directly from the GPIO**. Klipper's soft-SPI really toggles the `cs_pin` around every transfer, so while the load cell streams, that LED will look **dim or off** (toggled far above flicker fusion). Cosmetic only — but worth one line in the runbook so nobody reads it as a fault.

**⇒ Pad hunt conclusion: EMPTY.** There is no overlooked *bare* pad. The only *protected, exposed* inputs on the board are the two switch ports (`PD0`, `PA15`) and the probe `PB5` — and R2 already spends all three. **⚠ SUPERSEDED IN PART by §0.29.6: the probe *port* is free in this build (the probe is the Cartographer, its own MCU), so `PB8` — the opto-isolated input of `P4` pin 1 — is available and is the MMU-era sensor home. "No bare pad" stands; "no input left" does not.**

### §0.29.3 Question 3 — the consequence table under the operator's three hard constraints

Constraints in force: (a) a **toolhead filament sensor is required** in the MMU era and **must land on the EBB36** (no second wire to the lowrider unit), (b) **`PA15` is untouchable** (X endstop on the toolhead), (c) **`PC7` is untouchable** (RGB), and the operator's earlier preference: keep a hotend **tach** if at all possible.

| Variant | Pins consumed by the load cell | Free for a filament switch afterwards | Re-tune cost | Code cost | Risk |
|---|---|---|---|---|---|
| **R2 as specified (locked for this window)** | `PA6`, `PA7`, `PB5`, `PD0` + phantom `PA2` | **none** — only `PA4`/tach left, which is last-resort | none | none | **MMU era is blocked** unless something gives |
| R2 + **CS1237** (self-demoted by the operator, `D-20261208r`) | `PA6` + `PB5` (2 pins: sclk + dout) | **`PD0` (native filament input!) + `PA7`** | **yes** — rates are 10/40/640/1280 SPS, no 330 ⇒ `counts_per_gram` re-tuning; accuracy UNKNOWN | none (native family) | operator already rejected on PA-tuning/throughput doubt |
| **C04 / Adafruit 6432 (I²C)** — §0.27 | `PA6` + `PA7` only | **`PD0` + `PB5`** (`PB5` = the direct, unprotected pin) | moderate (bridge excitation + I²C path) | **≈400-500 lines C+Python + firmware rebuild** | new driver; module cost; §0.27's own caveats |
| R1 (CS on `PA15`) | `PA15`, `PA6`, `PA7`, `PB5` (still needs MISO/MOSI/DRDY) | `PD0` | none | none | **forbidden** — `PA15` is the endstop |

**Single recommendation (documentation of consequences, not a reopening):** **R2 stands for this window.** If the MMU plan proceeds, the **`ADS122C04`/Adafruit-6432 I²C path is the only no-sacrifice route** — it is the only variant that returns `PD0` (the board's own protected filament input) *and* `PB5` without touching `PA15`, `PC7` or the tach. `PA4`/tach remains the sole fallback and it costs the fan supervision the operator asked to keep.

> **⚠ WITHDRAWN by §0.29.6.** This table scored the MMU era as if `PA4`/tach were the only survivor. It is not: **`PB8` (probe port, `P4` pin 1) is free, protected and isolated**, so R2's row is not "MMU era blocked" but **"MMU-ready, one protected input left"**, and the C04/6432 row drops from "only no-sacrifice route" to **optional luxury**. The table is kept as written because it is the honest record of the pre-`PB8` analysis; §0.29.6.4 is the operative table.

**Cost note the operator should see before he reads the window plan:** adopting R2 **now** means **re-wiring the ADC legs later** — two of the four signal wires (`PD0` DRDY and `PB5` MISO) become the filament switch and a spare, and the two remaining pins become I²C. That is a toolhead re-wire plus a driver, not a config edit. It is **not** a reason to change this window (§0.28's MOD-1 already means the module is not a pure plug-in anyway), but it belongs in the MMU-era budget.

**Does the runbook change before the operator's GO? — NO.** R2's harness is exactly §0.28.5; the only additions are (i) §0.28's **MOD-1** strap and (ii) the `PA2`-LED note above. Nothing in this section moves a wire.

### §0.29.4 Does MOD-1 change the §0.26/§0.27 framing?

**No ranking change, one factual amendment.**

- §0.26's comparison scored R2's "everything already on the board / no soldering" advantage. **MOD-1 adds one hand-soldered 30 AWG wire** (`U5` pin 5 → `J1` pin 2, §0.28.5), so R2 is no longer a *zero-rework* plug-in — it is a **one-wire** build. That narrows R2's advantage over nothing: the alternatives each still cost far more (C04: a module **plus** 400-500 lines **plus** a firmware rebuild; CS1237: re-tune plus UNKNOWN accuracy; ALPS: a fourth MCU).
- §0.27's Adafruit-6432 wiring analysis is unaffected — it was about that board's own pull-ups and 5 V rail, not about the Plimsoll's DVDD.
- The one line in §0.26 that must be read as amended: **"`mini_ads1220` needs no rework" ⇒ "needs one strap wire (MOD-1), because its `DVDD` is a separate 3.3 V input that the EBB36 cannot feed (§0.28.6 C-1)".**
- §0.26's rejection of the chip-only `ADS122C04` rested on "no hobby module" (§0.27 corrected that) and on the driver cost, which §0.28/§0.29 only reinforce: the **driver** is what buys back the two pins, so the driver cost *is* the price of an MMU-ready toolhead.

### §0.29.5 Residual UNKNOWNs

1. **Where the cell physically is** — nozzle/toolhead beam or under the bed. The live config's comment says "bed" (§0.23.1) while §0.26/§0.27 discuss it as a nozzle-force cell. It does not change any verdict here (no arrangement puts the filament path on the beam), but it should be settled so the runbook stops calling it two different things.
2. **`U12` CS pull-up** is confirmed (`R59` 10 k) but the *pin-level* repurposing plan is untested — irrelevant unless someone actually considers micro-soldering, which this section rules out.
3. **Lowrider firmware capability**: whether the lowrider/Pico-MMU stack can consume a *toolhead-MCU-hosted* sensor at all (i.e. a Klipper `filament_switch_sensor` on a second MCU and the MMU logic reading it). The operator's constraint makes the sensor physically land on the EBB36, but the **software** wiring of that sensor into lowrider's runout logic was not fetched in this task.
4. **`PA9`/`PA10`** show no label — if a UART pad exists under a connector it is not drawn; treated as NO.
5. R2's own bring-up risks (256 kHz soft SPI over a harness, MOD-1) remain from §0.28.7 and are unchanged here.

### §0.29.6 **CORRECTION — `PB8` survives: the MMU toolhead sensor has a home, and `D-20261208s` "zero headroom" is withdrawn**

*Written after the lead's pivot message `01a259a4` (the operator's own question: "what about the probe-port pins PB5 and PB8?"). `§0.29.2` remains the record of the exhaustive search for a **bare pad**; it is correct that none exists. It was wrong only in the last step — it treated the probe port as **occupied**, on the assumption that the probe port belongs to a probe. In this build it does not: the probe is the **Cartographer V4**, a separate USB MCU (`[mcu scanner]`). The EBB36's probe port is **unused**, and it is the best-protected input on the whole board.*

#### §0.29.6.1 The circuit, read off `sch36.pdf` page index 1 (A4 block "B"/"C" area, probe sub-circuit around x 530-730, y 130-215)

Method: vector **wire connectivity** (`page.get_drawings()`, union-find over segment endpoints, crossings not joined) plus **label anchoring** — every local label's text box `y1` lands exactly on its wire's `y` (verified on `P5`'s `24VIN`/`VPROBE`/`5V` = 2.72 pt above their wires, and on `P4`'s `SERVOS` = 217.90 and `PROBE` = 232.28, which are *exactly* two of `P4`'s pin-wire y values). Cross-checked against the BTT wiki text (`bttwiki.txt:419-435`).

**`P4` — the 5-pin probe port (reference `P4`, title text `PROBE` at (424.2, 149.6)), pin → net → function:**

| `P4` pin | Pin-marker text y | Wire y | Net | Function |
|---|---|---|---|---|
| **5** | 201.3 | 203.49 | **GND** | ground (proven: wire runs right and down into the GND fork at (528.77, 243.1)) |
| **4** | 208.3 | 210.69 | **`VPROBE`** | the jumper-selected probe rail — **this is where 5 V comes out** |
| **3** | 215.3 | 217.90 | **`SERVOS`** | `PB5`, **direct MCU connection, no protection** (`bttwiki.txt:429`) |
| **2** | 223.5 | 225.10 | **GND** | ground (proven: same fork as pin 5) |
| **1** | 230.3 | 232.30 | **`PROBE`** | the opto input — **this is the filament-sensor signal pin** |

*Pin numbers run top→bottom 5,4,3,2,1 on this symbol; pin-marker text sits ≈2.0-2.6 pt above its wire, and net-label text boxes end exactly on their wire, which is how pins 3 and 1 were separated.*

**The path, component by component (designators and values as printed; no inference):**

`P4.1` (`PROBE`) → **`R8` 4.7 kΩ** pull-up to `VPROBE` (pin 1 on the `VPROBE` rail, pin 2 on the `PROBE` node) → node → **`R10` 1 kΩ** (pin 1 node, pin 2 opto) → **`E2` pin 1**; `E2` = **`EL357N(B)(TA)-G`** optocoupler; `E2` pin 2 (LED cathode) → GND.
`E2` pin 4 (phototransistor **collector**) pulled to **3.3 V by `R9` 10 kΩ** → **`R11` 100 Ω** in series → net **`PROBE_OUT`** → **`PB8`**, with **`C57` 22 nF** from `PROBE_OUT` to GND. `E2` pin 3 (emitter) → GND.

So on the MCU side: **`PB8` is actively driven, has its own 10 kΩ pull-up, sees a 100 Ω + 22 nF RC (≈2.2 µs edge, ≈220 µs rise through `R9`), and is galvanically isolated from the port.** On the port side the signal pin is current-limited by 4.7 kΩ and protected by the opto itself — exactly BTT's claim, "the probe interface is protected against ESD and over-voltage by the opto-coupler" (`bttwiki.txt:428`), and the wiki's "the probe output is pulled up to the voltage rail selected by the jumper" (`:426`) is the `R8`→`VPROBE` leg.

#### §0.29.6.2 `P5` — the probe-voltage jumper (3-pin header)

`P5` labels, all three at wire-y − 2.72 pt: **pin 3 = `24VIN`** (272.8), **pin 2 = `VPROBE`** (280.0, the centre pin), **pin 1 = `5V`** (287.2). So:

| `P5` setting | `VPROBE` = | Effect on the toolhead sensor |
|---|---|---|
| **1–2 (recommended)** | **5 V** | sensor gets 5 V on `P4.4`; opto pull-up to 5 V; sinking output works, ~1 mA through `R8` |
| 2–3 | `VIN` (24 V) | **destroys a 5 V sensor** on `P4.4`; a bare mechanical switch would survive (4.7 kΩ limits it to ~5 mA) but there is no reason to do it |
| **OUT** | **floating** | **the opto LED never conducts ⇒ `PB8` is pinned HIGH by `R9` ⇒ permanent "filament present".** A silent failure mode, not a safe one — **must be a runbook pre-flight check** |

#### §0.29.6.3 Polarity — and why `^!` must **not** be copied from BTT's BLTouch recipe

Klipper plumbing (fetched fresh this session): `klippy/extras/buttons.py:76` `button ^= self.invert` — the debounced state handed to the sensor is the **pin's logical level after `!`**; `filament_switch_sensor.py` `SwitchSensor._button_handler` passes that state straight to `note_filament_present(state)`. So **"filament detected" = logical 1.**

Reading our circuit for **"sensor sinks `P4.1` to GND when filament is present"**:

| Sensor state | `P4.1` | Opto LED | `E2` collector | `PB8` (raw) | Meaning |
|---|---|---|---|---|---|
| filament present (output sinks to GND) | ≈0 V | **OFF** (node below V_f) | pulled up by `R9` | **1** | **detected** |
| no filament (output open / high-Z) | pulled to `VPROBE` | **ON** | LOW | **0** | runout |

⇒ **`switch_pin: <ebbs-mcu-name>:PB8` — no `!`; `^` optional and harmless.** This port is the *inverse* of a bare switch input (where closed reads 0), which is the trap: BTT's own sample config uses `#[bltouch] sensor_pin: ^!EBB:PB8` (`s36.txt`, the vendored `generic-bigtreetech-ebb36-2.cfg`) **because a BLTouch asserts HIGH on trigger**, not because the pin itself is inverted. Copying `^!` here would report **runout when filament is present**. If a *normally-closed* switch is used instead (open when filament is present), add the `!`.

**Sensor types:**

- **Plain NO mechanical switch to GND** — works. Closed (present) sinks the node, LED off, `PB8` = 1. `^`/`!` per the table.
- **3-pin NPN / open-collector sensor (BTT-style), VCC = `P4.4`, GND = `P4.2` or `P4.5`, OUT = `P4.1`** — works, and this is the intended shape of the port. **`P4.4` = `VPROBE` = 5 V with `P5` 1–2** ⇒ yes, the same connector powers it.
- **PNP / sourcing sensor** — **does not work**: holding the node high keeps the LED **ON**, so `PB8` = 0 = permanent "no filament". Needs an inverter or a different port.
- **`filament_motion_sensor` (encoder wheel)** — the ~220 µs rise through `R9`/`C57` makes this a **presence/switch** input only; do not use it for pulse counting. That is exactly what the lowrider needs (a toolhead presence switch after the cutter).
- **Physical connector:** 5 pins, through-hole, reference `P4`. **Pitch is not in the schematic** (symbol grid only, no footprint) — 2.54 mm is the convention and the board photo agrees, but **confirm with calipers before crimping**. Harness: one 5-pin housing can carry the sensor on **1/2/4** *and* the load cell's MISO on **3** (`PB5`), leaving **5** as a second GND — i.e. under R2 the probe port becomes a single 5-pin toolhead plug, not two.

#### §0.29.6.4 Superseding consequence table (replaces the table in §0.29.3)

| Route | Pins consumed on the EBB36 | What is left for the MMU toolhead sensor | `PC7` RGB | `PA4` tach | `PA15` X endstop | Verdict under the operator's three constraints |
|---|---|---|---|---|---|---|
| **R2 (this window)** — Plimsoll `mini_ads1220`, soft SPI | `PA6` MOSI, `PA7` SCLK, `PB5` MISO, `PD0` DRDY | **`PB8` via `P4.1`** — opto-isolated, ESD/over-voltage protected, filtered. Present = 1 with no `!` | **intact** | **intact** | **intact** | **MMU-ready. No migration needed.** Exactly one protected input remains, and that is enough |
| R2 + CS1237 | `PB5`, `PB7` | `PD0` **and** `PB8` (two inputs) | intact | intact | intact | Already demoted by `D-20261208r`; the second input is the only thing it would add |
| **C04 / Adafruit-6432 I²C** | `PA6`, `PA7` only | `PD0` **and** `PB8` | intact | intact | intact | **Optional future luxury, not the only route**: buys a second input (dedicated `PD0` "Filament" port *plus* the probe port) at the cost of the driver + a firmware rebuild |
| R1 (native `[load_cell]` on `PA15`/…) | — | — | intact | intact | **forbidden** | Not permitted: `PA15` is the X endstop on the toolhead |

**Cost note that survives the correction:** R2 adopted now still means **re-wiring the ADC legs later** *if and only if* someone wants the second input (C04/6432) — `PD0` and one other leg become I²C, and `PB5` returns. With `PB8` available, **that re-wire is optional**, which is exactly what changes: it is no longer a forced migration, it is an upgrade.

**Direct answer to the lead's framing question: `D-20261208p`/`D-20261208s` resolve at zero hardware cost.** The toolhead sensor lands on `PB8`, RGB stays on `PC7`, the tach stays on `PA4`, the X endstop stays on `PA15`, and the only new hardware is a 3-wire sensor cable into `P4`.

#### §0.29.6.5 Limits of this correction (what is still UNKNOWN)

1. **`P4` pitch** (above) — measure before crimping.
2. **`VPROBE` current budget** — the sensor is powered from the toolboard's own 5 V rail (with `P5` 1–2), shared with the opto pull-up (`R8` ≈ 1 mA) and, under R2, with the `mini_ads1220`'s 5 V feed. `bttwiki.txt:369-370` states the *mainboard's* 5 V peak at 1.5 A, but that is **not** the number to budget against a carriage USB feed; keep the sensor well under 100 mA. The chosen sensor's draw is **UNKNOWN** (no part selected).
3. **`P5`'s physical marking** — the schematic gives pin *numbers*, not a silk `5V/24V` arrow; the runbook must say "the pin nearest the `5V` silkscreen", and be verified with a meter at 5 V before the sensor is plugged in.
4. **Whether lowrider can consume a second-MCU `filament_switch_sensor`** — unchanged from §0.29.5 item 3.
5. **Nothing here is tested on hardware** — this is a schematic + driver-source verdict. The 30-second bench confirmation is: `P5` 1–2, meter `P4.4`→`P4.2` = 5.0 V, short `P4.1`→`P4.2` and watch `QUERY_FILAMENT_SENSOR` flip.

#### §0.29.6.6 Runbook deltas from this correction (**the gate answer changes from "NO" to "NO" + two checks**)

- **Does the R2 harness change?** **No** — `§0.28.5`'s 7 wires stand verbatim. `PB8` is not touched by R2.
- **New pre-flight checks** (both 30 s, both before the GO): (a) **`P5` jumper present in the 1–2 (5 V) position** — jumper out is a *silent* "filament present"; (b) **`P4.4` measures ~5 V** to `P4.2`/`P4.5`.
- **New runbook note:** the MMU-era toolhead sensor is a **3-wire NPN/open-collector sink-to-GND** device on `P4` pins **1 (signal), 2 or 5 (GND), 4 (5 V)**; `switch_pin: <mcu>:PB8`, no `!`; one shared 5-pin plug may also carry the load cell's MISO on `P4.3`.

---
**Runbook (DRAFT, `D-20261208x`):** [`.ai/runbooks/ebb36-gen2-migration-window.md`](runbooks/ebb36-gen2-migration-window.md) — phases 0-6 (pre-flight/snapshots → DFU+by-id → `JP2`/MOD-1 → harness → swap → config → gates 0-8) consolidating §0.23-§0.29 + `D-20261208e..w`, with abort criteria per phase, the H36-refit rollback and the 9 residual UNKNOWNs each paired with a bench action.
**Nothing in it has been executed**; it is docs-only, and its Phase 5 cites §0.28.5's `[load_cell plimsoll]` block verbatim rather than retyping it.

---

## §0.30 — CAN-mode pivot: read-only live pull + re-pin card + prepared config pack (order `01a272d5`)

**Scope:** operator pivot **`D-20261208z`** — the EBB36 Gen2 is live **on CAN** (`cd2e6e579199`), so the runbook's
USB-mode Phase 1 premise is superseded. Everything here is **local, doc-only, nothing uploaded or applied to the CB1,
nothing pushed**. The CB1 was touched **read-only** only. Standing rule restated in every artifact: **the EBB42
(`7e6b0e05d61f`, chamber heater + recirculating HEPA, reserved) is never configured, and its chamber code never leaves
this machine.**

### §0.30.1 The live pull — what the machine actually is (and two surprises)

Raw evidence: `runbooks/ebb36-can-config/pull-20261213-213529/` (`can-evidence.md` is the index; the four configs are
sha256-verified byte-exact copies). Host clock `2026-12-14T04:39Z` = operator local **2026-12-13**.

| Claim | Observed |
|---|---|
| `printer.cfg` / `cartographer.cfg` / `probe_pressure.cfg` shas | `6263e5de…` (18456 B) / `22b052eb…` (4282 B) / `fa8e0c47…` (3719 B) — **all three match the expectation, no drift**. `Macro.cfg` `d6f70567…` (8616 B), unchanged since 12-04. No `SAVE_CONFIG` since 2026-12-08, so nothing was silently rewritten. |
| `can0` driver | **`gs_usb`**, USB 12 Mbit/s (ohci), `parentdev 8-1:1.0`; **NOT** a CB1 built-in CAN and **NOT** an external dongle. |
| who provides it | **the printer's own STM32H743 mainboard in Klipper's USB-CAN-bridge build** (`1d50:606f`, `Product: stm32h743xx`, `Manufacturer: Klipper`, `SerialNumber 33003C001851333232373631`). `lsusb -d 1d50:` lists exactly one device. |
| bus params | 1 Mbit/s, sample-point **0.750**, `ERROR-ACTIVE`, `re-started/bus-errors/arbit-lost/error-warn/error-pass/bus-off` = **0/0/0/0/0/0**; rx/tx advancing quietly. |
| nodes | `canbus_query.py can0` → **`cd2e6e579199`** (EBB36) **and** **`7e6b0e05d61f`** (EBB42) — same bus, both `Application: Klipper`. |
| serial MCUs | `/dev/serial/by-id/`, `/dev/ttyACM*`, `/dev/ttyUSB*` **do not exist**. |

**Surprise 1 — the H743 is both the bridge *and* a live CAN node.** `[mcu]` carries `canbus_uuid: 570424c137dd`
(unchanged since 2026-07-24) and klippy logs `mcu 'mcu': Starting CAN connect` → **success**, with the config dict
`CANBUS_BRIDGE=1 … MCU=stm32h743xx … RESERVE_PINS_CAN=PB8,PB9 RESERVE_PINS_USB=PA11,PA12`. Resolved by source:
`CANBUS_BRIDGE` is declared by the bridge firmware (`src/generic/usb_canbus.c:21`,
`DECL_CONSTANT("CANBUS_BRIDGE", 1)`) and consumed in `klippy/mcu.py:724` (`_is_mcu_bridge` — it only changes *how
klippy restarts that MCU*). So one board = host's `can0` **plus** `[mcu]`. **Operational rule: never power-cycle or
re-flash the mainboard to "fix CAN" — it is the transport for everything else.** It also explains why the node scan
shows only two nodes: klippy owns `mcu`, and a claimed Klipper node stops answering `CMD_QUERY_UNASSIGNED`.

**Surprise 2 — klippy is in `error` today, and CAN is not the reason.** `state_message` = `mcu 'scanner': Unable to
connect` on the dead USB path `usb-Klipper_stm32g431xx_4F0028001850303655333520-if00` (18 × `Unable to open serial
port`, `process_id 510`, `klippy_connected true`). `[mcu]` had already loaded fine over CAN; `extruder_mcu` was never
attempted because its section comes after `scanner`. **So the machine cannot start today regardless of the toolhead** —
and that is what forces the two upload sequences in §0.30.3.

Version skew (recorded, not alarming): MCU `v0.13.0-579-g6416d3e2` vs host `v0.14.0-7-ge6c3e65f-dirty`; the handshake
succeeded (140 commands). `candump` is not installed (only `ip`); the node scan + klippy log stand in for the quiet-bus
sample. `canbus_stats mcu` (the historical no-ACK-partner storm) **could not be re-read**: it needs a live klippy, and
klippy is in `error`. Host counters are clean; **no claim of improvement on that counter is made.**

### §0.30.2 Re-pin card — `runbooks/ebb36-can-repin-map.md`

Operator-runnable, CAN-flavoured: six physical pre-power checks, the per-function table (old H36 pin → **new EBB36
pin**) with the exact config line each produces, the board's connector map (`P8` XT30 24 V mandatory / "CAN" 2-pin
JST-XH `PB12/PB13` / HE0 / TH0 / Endstop `PA15` / FAN0 `PD3` / FAN1 `PA5` / FAN2 `PD2`+tach `PA4` / RGB `PC7` / `P4`+`P5`
probe port / `P6` I²C / `P7` **now unused**), and the two rules that eat toolheads: **no `^` on the tach**, and the
**reversed FAN0-vs-FAN2 jumper order** (boxed). `P7` is explicitly unused now — the V4 goes to CAN later, so there is
**no USB hub anywhere on the toolhead path**. `PB8` stays the reserved MMU-sensor home (`P5` 1–2 = 5 V, no `!`).
The load cell is **not counted** (operator), and the card says the R2 harness is **transport-independent**: same
`PA6/PA7/PB5/PD0` + phantom `PA2` + `JP2` + MOD-1, namespace prefix `extruder_mcu:` unchanged by CAN.
**§1.1 lands the physical side of `D-20261209a`** (relayed via `PROJECT_STATUS.md` after the order was written): both
EBB boards go into the **mainboard's own CAN screw terminals** — there is no separate USB-CAN adapter box, the mainboard
*is* the bridge — so the chain is mainboard-terminal → EBB42 → EBB36; ferrules, H→H/L→L on both boards, and the
power-off **~60 Ω** H-to-L meter check for termination (**~40 Ω = a third terminator, ~120 Ω = only one**). **Ferrule
size is UNKNOWN**: the mainboard terminal's rated conductor range appears in no source fetched for this order, so the
card says measure the opening and use the smallest ferrule that seats without force (0.5 mm² / AWG-20 is the common
fit for 5 mm-class pluggable terminals) rather than quoting a spec we do not have.
Last section: "what just got better" — the USB-detach / shared-hub double-drop / identify-retry families and the
5 V rail-backfeed contest are **structurally gone**; the V4-on-USB risk, the 12 Mbit bridge port, the 2-wire X endstop
and the single-M3-metal-standoff mounting decision **are not**.

### §0.30.3 Prepared config pack — `runbooks/ebb36-can-config/`

`printer.cfg.proposed` is generated **mechanically** from the byte-exact live file by `.tmp/make_proposed.py`:
**12 anchored replacements, each asserted to match exactly once** (it refuses rather than guesses if the base drifts)
→ `21 277 B`, sha256 `4e3ec67d…`. `printer.cfg.proposed.diff` is the whole review surface. Summary:

1. `[mcu extruder_mcu]` → `canbus_uuid: cd2e6e579199`, old `serial:` kept **commented** as the USB fallback; H36 comment
   replaced with EBB36 facts incl. `0x08002000` = the 8 KiB Katapult offset (matches the operator's own build:
   `/home/rex/klipper/.config` 2026-12-13 19:08 = G0B1, `CANBUS=y`, `CANBUS_FREQUENCY=1000000`,
   `FLASH_APPLICATION_ADDRESS=0x8002000`).
2. `[board_pins]` **kept** (+ explanatory comment) — see §0.30.4.
3. `[stepper_x]` endstop `PB3` → **`PA15`**.
4. `[extruder]` step `PB9`→**PB14**, dir `PC15`→**PA8**, enable `!PC14`→**`!PB6`**.
5. heater `PB13`→**PB4**.
6. `[tmc2209 extruder]` uart `PB6`→**PB3**; **`sense_resistor: 0.110` left UNCHANGED with a ⚠ UNKNOWN comment —
   verify against the board before the first move.**
7. driver NTC `pullup_resistor: 4700`→**`2200`** (`sensor_type` flagged UNKNOWN).
8. hotend fan `PB12`→**PD2**, tach `PB14`→**PA4** (still **no `^`**).
9. blowers `PB2,PB0`→**`PD3,PA5`** (+ the reversed-FAN-jumper hazard boxed in a comment).
10. RGB `PB5`→**PC7**.
11. `[load_cell plimsoll]` **entirely commented out** — "attaches in a later window", with the transport-independent R2
    wiring documented inside the comment. Nothing in the live config consumes it (`probe_pressure.cfg` runs on the
    **mainboard's** own `PD9/PD10`, so nozzle-touch/Z-offset duty is unaffected), and left active it fails the boot on
    a pin of an MCU that no longer exists.
12. section header `H36 Combo V2` → `EBB36 Gen2`.

**Untouched on purpose:** `[mcu]` (mainboard, already CAN), every `#*# SAVE_CONFIG` line (the `[scanner model default]`
calibration travels there and stays **byte-identical**), `[adxl345]` (`scanner:PA0`), `[bed_mesh]`, display, `[printer]`,
`Macro.cfg`, `probe_pressure.cfg`, and **no reference to the EBB42 anywhere**.

`cartographer.cfg.proposed` carries the **single sanctioned edit** to that file: the `[mcu scanner]` transport line,
delivered **commented** with a `#canbus_uuid: <V4-UUID-UNKNOWN>   # DO-ENABLE-AFTER-V4-CAN-FLASH` placeholder plus the
exact 4-step enable procedure. This **amends** the old "no changes to `cartographer.cfg` at all" abort rule: one line,
and only once the V4 actually has a uuid.

**Upload order (`APPLY.md`)** — the V4 has no uuid yet, so there are two legal sequences and only one leaves the machine
usable today:

* **Sequence A (recommended):** toolhead on CAN, V4 stays on USB → upload `printer.cfg.proposed` only, leave
  `cartographer.cfg` untouched. Requires the V4's USB cable back in. **No V4 CAN flash needed for this window.**
* **Sequence B (later, separate window):** V4 flashed to CAN **first**, uuid read, then `printer.cfg.proposed` **and**
  the edited `cartographer.cfg` uploaded **together**. Uploading the cfg pack alone while `[mcu scanner]` still points
  at a removed USB path reproduces today's `Unable to connect`.

`cfg_check` story stated plainly: **there is no trustworthy checker on this host — klippy is the parser, it parses by
starting.** Parse-by-restart only, at window time, with a pre-apply snapshot (`printer.cfg.H36-fallback-<ts>`) as the
rollback; and the `SAVE_CONFIG` self-rewrite rule (snapshot **after** a save, never read a changed sha as drift).

### §0.30.4 ERRATUM — `[board_pins]` must **not** be deleted (the order said to delete it)

The order (and my own 2026-12-08 runbook §5.2) said "delete the H36 `board_pins` block". **That is wrong and the pack
does not do it.** `[board_pins]` carries **no `mcu:` key**, so it binds to the default MCU = the **mainboard**; its
aliases are the mainboard's `EXP1_*`/`EXP2_*` headers; `[display]` binds `EXP1_3/EXP1_4/EXP1_5/EXP2_1/EXP2_3/EXP2_5`
and `[neopixel Screen_Colour]` binds `EXP1_6`. Deleting it kills the screen at **parse** time. The misleading part was
an H36 comment that sat directly above the block in the live file. Fixed by a 5-line comment in the proposed file, an
inline errata in the runbook §5.2, and §10.2 of the amendment.

### §0.30.5 Runbook amendment — `runbooks/ebb36-gen2-migration-window.md` §10

A dated **"Phase 1 SUPERSEDED: operator ran CAN instead"** banner at the top of the document plus a full §10 at the end:

* **§10.1** what is superseded line by line (DFU/Katapult **not needed** — the node already answers as
  `Application: Klipper`; `serial:`→`canbus_uuid:`; `P7` passthrough **unused**; "one transport" still true, inverted).
  The USB recipe is **archived, not deleted** — it is the recovery path.
* **§10.2** the three inline errata (`[board_pins]`, the §5.1 transport line, §9's "No CAN" lock — all marked inline).
* **§10.3** the **V4-to-CAN flash card** for the later window: klipper disabled first; the vendor `fw_update.sh`
  detection is **broken for this probe** and it unattended-pip-installs `cartographer3d-plugin` over our git checkout
  (**decline**); the manual path is proven on this board (`1d50:6177` Katapult → CAN image → `canbus_query` → one-line
  swap → full klipper restart → `Loaded MCU 'scanner' 103 commands` = 6.3.0 / 102 = 6.2.0 → `CARTOGRAPHER_QUERY`);
  the **manufacturer-name rename trap** (6.3.0 renamed `Cartographer`→`Klipper` — **key by serial
  `4F0028001850303655333520`, never by manufacturer**); **never leave the V4's USB plugged while it runs CAN**; do not
  "tidy" `[adxl345] cs_pin: scanner:PA0` (that was the whole 3-day detach fault); the model is transport-independent;
  recovery after a CAN/bridge loss is a **full klipper restart**, not `FIRMWARE_RESTART`.
* **§10.4** gate changes: two new CAN gates (node present, and `ERROR-ACTIVE` with zero counters), gate 3
  (`LOAD_CELL_READ`) **void this window**, gate 1's failure meaning changed.
* **§10.5** artifact index + the standing rule.

### §0.30.6 Two pre-existing warts left alone (out of scope, named not fixed)

1. `[filament_switch_sensor filament_sensor]` is **defined twice** in `printer.cfg` (~line 259 and ~line 448). Klipper's
   parser merges duplicate sections, both `switch_pin: PB2` values are identical (and that `PB2` is the **mainboard**,
   not the old toolhead blower pin), so it is benign — but it is a trap for the next reader. Needs its own id.
2. Stale bisect comments around `[adxl345]` still mention `extruder_mcu:PA4/PA5/PA6/PA7`; commented out, harmless, but
   `PA4` is now the fan tach and `PA5` a blower. Left verbatim to keep the `printer.cfg.proposed` diff honest.

### §0.30.8 Addendum (operator follow-ups, same session) — topology wording + HE0 ferrules

Two follow-ups came back after the first report; both are folded into the existing artifacts, not a new pack.

1. **"the CB1 built-in adapter's `can0` bus" — reconciled, and there is no second interface.**
   `live-survey-8-canifaces.txt`: `ip -br link show type can` → **`can0` only**; no other `can*` netdev;
   the only CAN modules are `gs_usb`/`can_dev`/`can_raw`/`can` (no `sun4i_can`, no `m_can`); dmesg
   `gs_usb 8-1:1.0: Configuring for 1 interfaces`; sysfs
   `/sys/devices/platform/soc/5101400.usb/usb8/8-1/8-1:1.0`, `clock 48000000`, `bitrate 1 000 000`,
   sp 0.750, `tq 62 prop-seg 5 phase-seg1 6 phase-seg2 4 sjw 2 brp 3`. So "the CB1's `can0`" and "the
   bus the H743 lives on" are **the same single interface**, and the map card now says the **mainboard
   CAN pair is the connection point**. Three nodes on it: mainboard (`570424c137dd`, owned by klippy),
   EBB42 (`7e6b0e05d61f`), EBB36. **An unconfigured EBB42 is benign** — Klipper CAN is request/response,
   it is polled by nobody, it consumes no bandwidth; and `bus-errors 0 / error-warn 0 / error-pass 0 /
   bus-off 0` is positive evidence its bitrate matches (a wrong-speed node would be spraying error
   frames into error-passive). Termination is now a **three-node** question: 120 Ω at the two electrical
   ends (mainboard + far board), **OFF on the middle board**, stubs short, and the power-off ~60 Ω
   H-to-L meter check.
2. **HE0 screw terminals vs ferrules.** BTT's own note, `bttwiki.txt`: *"The heater output uses
   drop-down, pressure plate type screw terminals. Please do not use wires with soldered ends … if the
   solder creeps with time."* That is a **"no solder", not a "solid wire only"** statement ⇒ **crimped
   insulated ferrules are exactly right**, and **pre-tinning the lead is the actual hazard** he should be
   warned about. **Pitch, part marking and rated conductor range are UNKNOWN** — the wiki has no spec
   table and the schematic's text layer names only the XT30 (`AMASS__2+2PIN_5R0`), the JST-XH steppers
   and the jumpers — so the card tells him to **measure the pitch with calipers and never trust an
   invented part number**. Recommendation is given **by conductor**: 18 AWG (≈0.82–1.0 mm²) → **AI 1.0-6**
   (his expectation, and the right class; pin Ø ≈1.4 mm, sleeve OD ≈2.6 mm, approximate); 16 AWG
   (≈1.31 mm²) → **AI 1.5-6** (or -8 only if the cage is deeper), with an explicit "check the 3.0 mm
   sleeve still enters the cage before committing to 16 AWG". Plus the rules that beat the part number:
   proper ferrule die, pin length vs cage depth, insulated only, one wire per pole, tug-test and re-check
   after the first heat cycle. Map card **§1.2** (new), checklist item 5 updated, runbook §4 map row
   updated, UNKNOWN table extended.

### §0.30.9 Termination model — H-A, a mainboard-internal insertion-switched terminator (`D-20261209f`)

*(Supersedes the earlier "UNRECONCILED fourth reading" note in this section's prior revision, and refines the earlier
too-strong "the mainboard is unterminable" wording. Docs-only; config pack untouched.)*

The OBH432 exposes **no user-facing** termination jumper/switch/resistor, but the operator's model — **H-A: the
mainboard presents 120 Ω across the CAN net while the HEATER PLUG IS EMPTY, and removes it when the plug is
OCCUPIED** — passes **all four** of his readings, including the one that previously looked impossible:

| # | Configuration | Plug | Predicted | Measured |
|---|---|---|---|---|
| 1 | both EBBs, both jumper-120s fitted | occupied | internal OFF ⇒ 120‖120 = 60 | **60 Ω** ✓ |
| 2 | both EBBs, one jumper out | occupied | internal OFF ⇒ 120 | **120 Ω** ✓ (both nodes still enumerated ✓) |
| 3/4 | **only EBB36** wired, its jumper in | **empty** | internal ON ⇒ 120‖120 = 60 | **60 Ω** ✓ |

**No model other than a hidden third 120 Ω that toggles with plug state explains {60, 120, 60}**; the four older
"probe artefact" guesses (probe point, other harness still in the terminals, "disconnected" board still powered,
meter range) are **withdrawn as explanations**. Rationale from the operator: Sovol shipped OEM toolboard-on-CAN with
resistors at both ends *plus* a second CAN plug for the chamber-heater kit that "just worked" — a plug-state-aware
terminator is exactly what that design needs.

* **Falsifiable bench matrix kept in the card** (~10 s each, power off, no risk): **T1** both boards on the bus,
  **both** EBB jumpers **OUT**, heater plug **OCCUPIED** → meter the mainboard terminals: **∞ CONFIRMS H-A**
  (switched out by the occupied plug), **~120 FALSIFIES** it (then probe the heater plug jaws themselves — the
  resistor may live in the plug/harness). **T2** EBB42 cable **unplugged** (port empty), EBB36 jumper still OUT →
  **~120 CONFIRMS** the circuit engages, **∞ keeps it UNKNOWN**. T1 is run with both jumpers out on purpose: that is
  the only configuration where nothing else can contribute 120 Ω.
* **Practical consequences.** **As-built stays correct under either model** — the resting ~60 Ω is the target under
  H-A, under plain two-EBB termination, and any mixture, so **nothing changes on the machine**. The new, durable
  part is **future port usage**: the heater plug's termination behaviour is **load-bearing for the chamber-heater /
  MMU era** (`D-20261208z` put the EBB42 on exactly that role) — occupying that plug may remove the mainboard's
  terminator, harmless while EBB42 keeps its own 120 Ω fitted at that corner and **not** harmless if someone later
  pulls EBB42's jumper believing the mainboard carries it. **Rule: never treat the mainboard as a terminator; keep
  120 Ω fitted on every EBB at a bus end and re-meter after any plug-state change.** Corollary: **OEM-style
  single-board CAN gets correct termination for free** under H-A.
* **Residual UNKNOWN added to the card:** whether the internal circuit is **only on the heater jack** or on both
  jacks — **Sovol publishes no mainboard schematic**. If it is only the heater jack, our EBB36-in-the-toolhead-jack
  case relies on **EBB42 doing end-1 duty from beside the terminals**, which is what the card already states and
  what the resting 60 Ω shows. Either way the wiring does not change, only the explanation.

### §0.30.7 Residual risk

* Nothing in this pack has been executed: **no boot, no `cfg_check`** — klippy is in `error` on the scanner, so the pack's
  parse state is unproven until the operator's window.
* `sense_resistor` and driver-NTC `sensor_type` are carried over as **UNKNOWN** placeholders (§0.30.3 items 6–7).
* `canbus_stats mcu` unmeasured (see §0.30.1).
* The Cartographer's USB by-id path must still exist for Sequence A; if the operator has already unplugged it, only
  Sequence B applies.
* The **HE0 terminal's pitch and wire range are UNKNOWN** (§0.30.8 item 2): the ferrule advice is grounded in the
  conductor size and in BTT's "no soldered ends" note, **not** in a terminal datasheet, because none exists in the
  fetched sources. The operator must measure the pitch; the sleeve-diameter fit is his call at the bench.

---

## §0.31 — Load cell: Adafruit 6432 (`ADS122C04`, I²C) replaces the Plimsoll — **driver build plan** (spec only)

> **⚠ SUPERSEDED BY §0.33** (`D-20261209l`, 2026-12-17). The driver is no longer to be written from scratch: the
> operator-gated driver was completed by another team at `0dysseusRex/klipper-ADS122C04`, branch
> `feature/ads122c04-driver` @ `b277340`. Read **§0.33** for the adoption review; the build plan below is kept
> verbatim as history and its build-from-scratch steps are **VOID**.


> ### ⚠ CONDITIONAL ON §0.32 — this is the **BUILD** plan, not the adopted plan
> Everything below stands **only if** the search verdict is **`NOTHING-EXIST-CONFIRMED`**. §0.32 runs that search and
> its verdict is: **nothing exists** — so §0.31 stands, **as the plan for building the driver in a NEW fork of mainline
> Klipper** (`D-20261209i`), upstreamable quality, with the **operator submitting any upstream PR himself**.
> **If that verdict ever flips** (a driver turns up later, or someone publishes one before we start), §0.31 is
> **replaced** — not amended — by an **ADOPT / ADAPT** plan: the file names, the option names in the draft config and the
> §0.31.6 flash procedure all become *theirs*, and the only work left is integration + the §0.31.7 bench plan. That is a
> rewrite of §0.31.3/§0.31.5 and of `loadcell-c04.cfg.draft`, **not** of the `D-20261209h` decision.

**Order:** `01a2731c` (lead) · **Decision:** `D-20261209h` (board change) + `D-20261209i` (search first, separate fork)
· **Docs-only task:** no machine access, no CB1, no flash, no push. Pack `printer.cfg.proposed` verified unchanged at
sha `4e3ec67d…` after this work.

### §0.31.0 What this section is, and the gate chain

This is a **build plan for code that does not exist**, written so the next coding agent does not have to rediscover the
shape from four different upstream files. It is **not** the driver, and nothing in it has been compiled.

The chain that must complete before a C04 ever touches the toolhead:

| # | Gate | State |
|---|---|---|
| G1 | **Exhaustive search** for an existing `ads122c04` klipper driver (`D-20261209i`) | **DONE, NEGATIVE** — `NOTHING-EXIST-CONFIRMED`, see **§0.32** (21 surfaces, ledger in that section) |
| G2 | Driver implemented **in a separate fork** of mainline Klipper (`D-20261209i`) | blocked on G1 |
| G3 | EBB36 firmware built + flashed with the new command set | blocked on G2 |
| G4 | Bench acceptance §11.3 of the runbook | blocked on G3 |
| G5 | Board mounted, re-verified on the machine | blocked on G4 |

**If G1 finds a driver, this section degrades from "write it" to "adopt it"** — the file names and the option names
become theirs, and the draft config (`loadcell-c04.cfg.draft`) must be rewritten to match. That is the *expected good
outcome*, not a failure.

### §0.31.1 Why the migration is not just a config edit

`klippy/extras/load_cell.py` accepts exactly four sensor families — `hx71x`, `ads1220`, `cs1237`, `ads131m0x`
(`load_cell.py:534-541`, recorded §0.26.5) — and **not one of them speaks I²C**. `ads1x1x.py` covers the ADS1115 but
only as an **`adc` pin** for consumers like thermistors and analog buttons (`ads1x1x.py:206-212`), which is a different
contract entirely. So a C04 is not "a load cell that needs a pin renamed": it needs a **new family** on both sides of
the MCU boundary.

Cost already booked at §0.27.4 — **and this is the corrected number, revised UP from the early "150–220 lines"
estimate**: ≈**400–500 lines total** spread over a new `src/sensor_ads122c04.c`, a new `klippy/extras/ads122c04.py`
and the glue, **plus one firmware rebuild and flash** of a board that has already cost a week of bench time. That number
is the reason `D-20261209i` demands the search first.

### §0.31.2 Sources of truth for the register map — use them, do not improvise

| Fact class | Source | How to use it |
|---|---|---|
| Command set, register layout, conversion timing, power-up state | **TI SBAS780** (ADS122C04 datasheet) | the datasheet is the spec; its command/register table is what the C file implements |
| Init sequence and register defaults actually proven on *this module* | **Adafruit's MIT-licensed CircuitPython driver** for the ADS122C04 (the one shipped for the 6432 breakout) | MIT licence ⇒ transliteration into C is permitted **with attribution**; it is the fastest route to a known-good init |
| Analog front end | **SBAS780 §9.2.3 Fig 79** | `RF1/ RF2`, `CDIF1/CDIF2`, `CCM1/CCM2` — **values UNKNOWN in our notes; transcribe the figure's table** |

**Rule:** every register address, bit name and command byte in the new files must be traceable to one of those two
sources in a comment. No memory-transcribed constants. (This is exactly the failure mode that cost us two days on the
V4 `cs_pin`.)

### §0.31.3 File-by-file build plan

**1. `src/sensor_ads122c04.c` (MCU side, new)**

Model it on two existing files, each for one half:

* **I²C plumbing ← `src/sensor_lis2dw.c`.** That file is the in-tree template for an I²C sensor behind
  `i2c_transfer()`/the command queue: how a transfer is queued, how the completion callback re-arms, how a failed
  transfer is retried or reported. Reuse its structure rather than inventing a new concurrency pattern.
* **Sample queue ← `src/sensor_ads1220.c`.** That file already owns the *semantics* we need: start a conversion batch for
  `sample_rate`, `oversampling_count`, overflow accounting, and a `struct` that `load_cell.py` can drain through the
  standard `load_cell` stream. Copy its data shape, not its SPI transport.

What the new file must expose (names provisional until G1 resolves):

* `DECL_ENUMERATION` for the sensor type name so the host can negotiate it;
* `DECL_COMMAND(config_ads122c04, "config_ads122c04 oid=%c ...")`-style config that carries `gain`, `sample_rate`,
  `input_mux` and the address/bus already resolved by the host;
* a **start/stop** pair and a **query** command returning the same fields the other families return, so the host-side
  object can be modelled 1:1 on `ads1220.py`;
* the queue consumer registered exactly like the other load-cell sensors.

**2. `klippy/extras/ads122c04.py` (host side, new)**

* `bus.MCU_I2C_from_config(config, default_addr=0x40, default_speed=100000)` — this is why the draft config's keys are
  `i2c_mcu`, `i2c_software_scl_pin`, `i2c_software_sda_pin`, `i2c_address`, `i2c_speed` and **not** `spi_speed`.
* Mirror `ads1220.py`'s public surface: `sensor_type`, `gain`, `sample_rate`, `input_mux`, `vref`,
  `counts_per_gram`, `reference_tare_counts`, plus the same query/status reporting so that `load_cell.py`,
  `load_cell_probe` and any pressure macro keep working unchanged.
* **`spi_speed` has no analog.** It is an I²C bus now; `i2c_speed` replaces it and the retired value `256000` is
  meaningless here.

**3. `klippy/extras/load_cell.py` (existing, one dict line)**

Add `'ads122c04': ads122c04.ADS122C04` to the sensor-class table at `:534-541` and import it. This is the entire
"integration" cost on the host side; everything else in the file is family-agnostic by design.

**4. Glue — Kconfig / Makefile / protocol**

* Klipper's build compiles **every** `src/*.c`; a new file is normally picked up with **no Makefile edit**. **Verify**
  rather than assume: build once and confirm the symbol/command appears (the command count on the host is the proof —
  §0.31.6). If this tree lists sources explicitly, add the one line.
* **Kconfig:** no new option is expected — sensor streams are not menuconfig-gated. Verify with
  `grep -n ads1220 src/Kconfig` returning nothing; if it returns something, add the analogous line.
* **Protocol naming:** follow the vendored-klipper convention — the C file's `DECL_COMMAND`/`DECL_ENUMERATION` names
  are the wire protocol, and the Python side must use the identical strings. A mismatch shows up as
  `Unknown command`/`Not a valid command` at MCU config time, i.e. **before** any sample moves.

### §0.31.4 Data path: poll-only (2-wire) vs DRDY (3-wire)

| | **Poll-only — DEFAULT** | **DRDY — optional** |
|---|---|---|
| Pins | `SCL`/`SDA` only, `PB5`/`PD0`/`PA2` stay free | + one free pin (e.g. `PD0`) as MCU input |
| How | the MCU polls the conversion-ready bit/register on a timer matched to `sample_rate` | the ADC asserts, the MCU reads on the edge |
| Cost | fixed bus load ~`330 SPS × 3 bytes` ≈ **1 kB/s** plus overhead; jitter if the poll misses a ready window | one pin, one more interrupt path, and a **re-consumed** freed pin |
| Risk | duplicated or dropped samples if the poll cadence and the conversion time disagree | the IRQ must be debounced/filtered; a floating or noisy DRDY stalls the stream silently |

**Recommendation for G2: implement poll-only first.** It is the smaller code surface, it keeps three pins free, and the
bus budget is modest. Add the DRDY variant only if §11.3 step 3/4 fails on bus errors or sample-rate shortfall.
Either way the **option must be a compile-time/host-time choice**, not something the config can turn on against a
firmware that never implemented it.

### §0.31.5 Config contract

The draft (`ebb36-can-config/loadcell-c04.cfg.draft`) is the target. If the driver's real option names differ, **the
draft changes, the pack does not** — and `printer.cfg.proposed` stays frozen. `counts_per_gram` and
`reference_tare_counts` are **bench outputs**: the Plimsoll values (`127.5427`, `-115000`) are recorded in the live
config as history and must not be copied.

### §0.31.6 Build / flash / verify — G0B1 in CAN mode

1. **Baseline first.** Record, in the handoff, the current `Loaded MCU 'extruder_mcu' N commands` count and the sha256
   of the live config. Without a baseline the post-flash delta proves nothing.
2. **Build config = the operator's own:** `/home/rex/klipper/.config`, recorded 2026-12-13 19:08 — `G0B1`,
   `CANBUS=y`, `CANBUS_FREQUENCY=1000000`, `FLASH_APPLICATION_ADDRESS=0x8002000`. Copy it; never let
   `make menuconfig` regenerate over it.
3. `make` on the CB1 → `out/klipper.bin`. **Record its sha256 before flashing.**
4. Flash over CAN through Katapult, uuid **`cd2e6e579199`**:
   `~/klippy-env/bin/python ~/katapult/scripts/flash_can.py -u cd2e6e579199 -f ~/klipper/out/klipper.bin`.
5. **Restart klippy as a full service**, not `FIRMWARE_RESTART` (`D-20261208d`: post-transport-loss restarts hold dead
   fds). Then **the command count must rise by exactly the number of commands the new C file declares** — that delta is
   the only proof that the image actually carries the driver. An unchanged count = wrong binary or a file the build
   never compiled.
6. **Never** flash `1d50:606f` (H743 bridge) and never power-cycle the mainboard to "fix" the bus. One transport at a
   time: no USB and CAN on the EBB36 together.

### §0.31.7 Test plan — before the board ever rides the gantry

Bench, module alone, toolhead MCU, printer idle. This is the executable form of runbook §11.3:

1. Dictionary proof (command-count delta, §0.31.6 step 5).
2. klippy parses `[load_cell c04]`; MCU reports `configured`.
3. 60 s read with **zero** I²C errors (NAK/timeout/retry). This is the C04 replacement for Gate 3's
   `data_ready`-timeout count.
4. Measured sample rate ≈ **330 SPS** over 60 s. A large shortfall means the poll loop cannot keep up.
5. Rest stdev over 10 s; then a **known weight** (100 g) applied/removed three times, counts monotonic and returning.
6. Electrical noise: hotend heater on, both blowers 100 %, 24 V cycling — no count jumps.
7. Ten identical placements of the same weight; record the spread. **The acceptance number is set from step 5's noise
   floor, not chosen in advance.**
8. Only then: mount with conductive standoffs, re-run 3–7 inside the machine, then the normal `G28`/mesh battery.

### §0.31.8 Risk list

| # | Risk | Mitigation |
|---|---|---|
| 1 | **The driver is the project** (~200–300 C + ~150–200 Py, §0.27.4) | G1 search first (`D-20261209i`); adopt rather than write if anything exists |
| 2 | **Fork maintenance** — the driver lives in a separate fork, which we rebase forever | keep the patch minimal and file-scoped; upstream PR is the operator's call |
| 3 | **5 V/clamp margin** on `P6` — module pull-ups go to `VIN`, so at 5 V the bus idles ~3.6 V against the ADC's `V_IH` of 3.5 V (~0.1 V) and ~140 µA sinks through the EBB's clamps (§0.27.4) | meter check before commit (§11.2.1); prefer `VIN` = 3.3 V only if a real tap is found |
| 4 | **Soft-I²C timing** on a 64 MHz G0B1 that also streams steps | 100 kHz first; 400 kHz is a measurement; 1 MHz not planned |
| 5 | **Poll-loop cadence vs conversion time** ⇒ duplicate/dropped samples | DRDY variant available; §11.3 step 4 catches it |
| 6 | **Bare breakout**: excitation + filtering are ours; a bad layout mimics a driver bug | Fig 79 values from the datasheet; cluster at the module end; twisted pair |
| 7 | **New mechanics + new cell wiring** ⇒ every calibration constant is new | treat `counts_per_gram`/tare as outputs of §0.31.7 step 5 |
| 8 | **Config-shape drift**: the real driver may use different option names | the draft yields, the frozen pack does not |
| 9 | **Silent protocol mismatch** (`DECL_COMMAND` string ≠ Python) | fails at config time, before samples; assert the command count |
| 10 | **Multi-family regression**: touching `load_cell.py:534-541` can break `hx71x`/`ads1220`/`cs1237`/`ads131m0x` | additive dict line only; no refactor of the shared path |

### §0.31.9 What this section does **not** decide

* It does not assert the Fig 79 values, the 330 SPS noise floor, a 3.3 V tap, 400 kHz/1 MHz operation, the 6432's
  **mounting-hole pitch**, or **which excitation source** we will use — the runbook §8 rows 10–13 and map card §7 carry
  them. **UNKNOWN.**
  *(What is now known and therefore not on that list: the 6432 is **25.5 × 17.7 × 4.7 mm / 1.6 g, four holes, no
  regulator, `VIN` 2.5–5 V**, and `JP1` exposes `AIN0–AIN3` + `REF_P`/`REF_N` while `JP2` exposes `VCC`/`GND`/`SCL`/
  `SDA`/`!DRDY`/`!RESET` — §0.27.1, operator's photos + Adafruit page.)*
* It does not choose the object name beyond the draft's `c04` (rename with the docs if the driver's own examples
  suggest otherwise).
* It does not claim the C04 build is "cheaper": it is smaller *electrically* (4 wires, 3 pins freed) and **larger in
  software** than the Plimsoll path. That trade is what `D-20261209h` bought.

### §0.31.10 Artifacts (this task)

| Path | State |
|---|---|
| `.ai/runbooks/ebb36-gen2-migration-window.md` | Phases 2/3, §4.1 row, §5.2/§5.3, Gate 3, §7.1/§7.2, §8 rows 1/2 + 10-13, §9 bullet, Appendix A, §10.4/§10.5 amended; **new §11** (C04 amendment, 11.1-11.5) |
| `.ai/runbooks/ebb36-can-repin-map.md` | revision banner; §2 rows; §3 `P4`/`P6`/`PA2`/`PB5`/`PD0`; **§4 rewritten** (4.1 C04 wiring, 4.2 what is ours, 4.3 retired R2 verbatim, 4.4 power card); §5 three FREE rows; §6 freed-pin note; §7 six new UNKNOWNs |
| `.ai/runbooks/ebb36-can-config/loadcell-c04.cfg.draft` | **new**, 170 lines, DO-NOT-APPLY banner + contract + plimsoll→C04 mapping |
| `.ai/handoffs/030-coding-orchestrator.md` | this section |
| `printer.cfg.proposed` / `cartographer.cfg.proposed` / `tools/` | **untouched** — re-verified, sha `4e3ec67d…` |

**Commit:** `f6a3991` — `docs(loadcell): D-20261209h - Adafruit 6432 (ADS122C04, I2C) replaces the Plimsoll … pack
4e3ec67d unchanged` (5 files, +751/−16). **Not pushed.** `.tmp/` and `Live Printer/` deliberately not staged.
**`verify_proposed.py` re-run after every edit:** `live sections: 60 proposed: 59`, `only live: ['load_cell plimsoll']`,
`option-level changes: 13` (the 12 anchored edits producing 13 values), exit `0`; `printer.cfg.proposed` sha256
`4E3EC67DACDBCF50A8344C6553C8A22D3D1BA4B6C1E82CAEB077B14CC7C1B67F`.

### §0.31.11 Residual risk of this task

* **Nothing is verified against a real C04** — no module on the bench, no datasheet transcription, no compile. The whole
  section is a plan; the register-map and Fig-79 items are explicitly deferred to the build.
* **The G1 search may invalidate the file names and option names** in §0.31.3/§0.31.5. That is a rewrite of two
  documents, not of the decision.
* The pin-freeing claims (`PB5`, `PD0`, `PA2`) are true **only if** nothing else claims them in the meantime; the map
  card's §5 reserved list is the authority and it now says FREE.
* The agent that builds the driver must re-read `src/sensor_lis2dw.c`, `src/sensor_ads1220.c`,
  `klippy/extras/ads1220.py`, `klippy/extras/bus.py` and `klippy/extras/load_cell.py` **in the fork's tree**: the line
  numbers quoted in §0.26.5/§0.27 were read on this repo's reference copies and drift with upstream.

---

## §0.32 — Search-first gate (`D-20261209i`): does an ADS122C04 Klipper `load_cell` driver already exist?

**Order:** `01a27324` · **Method:** read-only GitHub REST (unauthenticated), Sourcegraph code search with `fork:yes`,
raw upstream file fetches, and Klipper Discourse search. **Zero writes to repo files except this section.**
**Verdict: `NOTHING-EXIST-CONFIRMED`.** No ADS122C04 (or any I²C ADC) sensor family exists in Klipper — not in mainline,
not in any indexed fork — so **§0.31 stands as the BUILD plan**.

### §0.32.1 Why this gate exists

`D-20261209i` (operator): *"Operator will not fund writing a driver that already exists."* The cost of being wrong is
asymmetric — an afternoon of searching versus the ≈400–500 lines + firmware rebuild booked in §0.27.4. A **false
negative** here would restart the Plimsoll-grade bench cost; a **false positive** would hand us a driver we would then
have to unlearn.

### §0.32.2 The ledger — every surface, every query, honest negatives included

| # | Surface | Query / URL | Result |
|---|---|---|---|
| 1 | Klipper issues **+ PRs** (search API is state-agnostic, so open **and** closed) | `repo:Klipper3d/klipper ads122c04` | **0** |
| 2 | same | `repo:Klipper3d/klipper 122c04` | **0** |
| 3 | Global issues + PRs, all repos | `ads122c04` | **34** hits, **none in any Klipper repo** — `sparkfun/OpenLog_Artemis #22` ("Added support for the ADS122C04 ADC (Qwiic PT100)"), `ctrmint/Caterham-Oil-Temperature-Gauge-ADS122C04`, `wmBaja/wolftrack-WAFT`, `KieND-18/PCB-Altium-…`, and the rest of the same non-3D-printing family |
| 4 | Klipper issues, I²C load-cell intent | `repo:Klipper3d/klipper i2c load cell` | **10** — #7369 (gd32), #6813 (ldc1612), **#6555 "Bulk ADC Sensors"**, **#5618 `ads1x1x` I²C ADC**, #5399 "Weight_scale", #4768 "External ADC via I²C Module", #3496 "load cell based probe", #2977 (HX711). None mentions a C04 family |
| 5 | Klipper issues, sibling chip + I²C | `repo:Klipper3d/klipper ads1220 i2c` | **3** — #6584 (`ads1x1x`), #6555, #3496. The ADS1220 work is the **SPI** driver |
| 6 | Commits, our repo | `ads122c04 repo:Klipper3d/klipper` | **0** |
| 7 | Commits, global | `ads122c04` | 116, none in a Klipper context (Arduino/CircuitPython/kernel work) |
| 8 | Repositories | `ads122c04 klipper` | **0** |
| 9 | Repositories | `ADS122C04` | **21**, all non-Klipper: `adafruit/Adafruit_CircuitPython_ADS122C04` (MIT), `adafruit/Adafruit_ADS122C04` (C++), `iKalyes/ADS122C04-Arduino` (RP2040), `alvictal/ads122c04-driver` (Linux), + hardware/PCB repos |
| 10 | Mainline tree, host side | `GET /repos/Klipper3d/klipper/contents/klippy/extras` (master) | **no `ads122c04.py`**. `ads1x1x.py` (398 lines) exists but is an **`adc`-pin** driver |
| 11 | Mainline tree, MCU side | `…/contents/src` (master) | **no `sensor_ads122c04.c`** |
| 12 | Mainline `load_cell.py` **on master today** | `raw.githubusercontent.com/Klipper3d/klipper/master/klippy/extras/load_cell.py` (544 lines) | registry is **still exactly four families**: imports at `:7-10` (`hx71x`, `ads1220`, `cs1237`, `ads131m0x`) and `sensors.update(...)` at `:536-539`. **No I²C path at all** |
| 13 | Mainline commit history for the registry | `GET /commits?path=klippy/extras/load_cell.py` | newest touch **2026-09-19 `8cdfdd98c0` "load_cell: add CS1237 support (#7370)"**; then 2026-05-24 ×2 (error accounting), 2026-05-23 ads131m0x (#7264), 2026-05-09 (float sample rates). **Nothing for a C04, and nothing newer than our `v0.14.0-7` snapshot adds any family we do not already have** |
| 14 | Code search, MCU file name | Sourcegraph `sensor_ads122c04 fork:yes count:200` | **0 matches** across all indexed repos **including forks** |
| 15 | Code search, host file name | Sourcegraph `ads122c04 file:\.py$` | **11** matches, **all** in `Averyy/pcbparts-mcp` (a component-database project) — no driver |
| 16 | Code search, C file name | Sourcegraph `ads122c04 file:\.c$` / `ads122c04.c` | **0** in a Klipper context |
| 17 | Code search, restricted to Klipper | Sourcegraph `ads122c04 repo:klipper count:100` | **0** |
| 18 | **Plimsoll author's own fork** | `mulcmu/klipper` → `klippy/extras` + `src` | `ads1220.py`, `ads1x1x.py`, `sensor_ads1220.c` — **no C04**, even here |
| 19 | **load_cell_probe community branch** | `garethky/klipper@load-cell-probe-community-testing` → `klippy/extras` + `src` | `ads1220.py`, `ads1x1x.py`, `load_cell.py`, `load_cell_probe.py` / `sensor_ads1220.c`, `i2c_software.c`, `i2ccmds.c` — **no C04** |
| 20 | Forks named in the order | `Artillure/klipper`, `Roguard/klipper`, `Pedrozc1993/klicky_and_more`, `diacakra/*`, `mindclaws/*` | **none resolvable**: `Artillure`, `Pedrozc1993`, `diacakra`, `mindclaws` → **404** (no such user); `Roguard` exists with **0 public repos** |
| 21 | Klipper community forum | `klipper.discourse.group/search.json?q=ads122c04` | **0 topics, 0 posts** |
| 22 | *(adjacent, for completeness)* | `garethky/ADS1220-Klipper-Board` | a **hardware** board for 4 load cells on an **ADS1220 (SPI)** — no driver code, and the wrong chip |

**Method limitation, stated honestly:** GitHub's code-search API requires authentication (`GET /search/code` →
**401** unauthenticated), so code search was done **through Sourcegraph with `fork:yes`** plus **direct repo-level tree
checks** on the forks that matter. Sourcegraph does not index every GitHub fork, and a **private or unindexed fork
could still exist** — but every *named* fork was checked at the file level, and the highest-probability homes
(`mulcmu/klipper`, the Plimsoll author's own fork; `garethky/klipper@load-cell-probe-community-testing`, the
load_cell_probe testing branch) are negative.

### §0.32.3 The adjacent-chip question (#3): can any existing driver apply **as-is**?

**No — but one is close enough to be the template, and that distinction is the whole finding.**

| Candidate | What it is | Why it is not drop-in | What it *does* give us |
|---|---|---|---|
| `klippy/extras/ads1220.py` (229 lines) + `src/sensor_ads1220.c` (179 lines) | the **SPI** sibling of the C04 — same analog core family, same `[load_cell]` contract | **transport**: binds `bus.MCU_SPI_from_config` (`ads1220.py:76`) and a `~CS` line; the C04 is I²C with an **address** and its own **command byte** set ⇒ the command/register layer cannot be reused, only the *data shape* | the **queue + sample + error-accounting semantics** that `load_cell.py` expects (§0.31.3 item 1) |
| `klippy/extras/ads1x1x.py` (398 lines, ADS1015/1115) | the only **I²C** ADC in tree; binds `bus.MCU_I2C_from_config` (`:195`) | it is an **`adc`-pin** provider for thermistors/buttons, **not** a `BulkSensorAdc` streamer; 16-bit and far slower than 330 SPS | the exact **I²C host-side plumbing** to copy (§0.31.3 item 2) |
| `src/i2c_software.c` / `i2ccmds.c` (in tree) | bit-banged I²C support | already present, needs no work | `i2c_software_scl_pin`/`sda_pin` work on any two GPIOs — which is exactly what `PA6`/`PA7` need |
| Adafruit **MIT** CircuitPython driver | a working driver for this exact chip | CircuitPython, not Klipper | **register map + init sequence** (§0.31.2) |
| `alvictal/ads122C04-driver` (Linux, C), `iKalyes/ADS122C04-Arduino`, `adafruit/Adafruit_ADS122C04` (C++) | working drivers for this exact chip | different platforms | cross-check for the command table |

**Licensing:** all of the above are permissive (**MIT** for the Adafruit works) ⇒ transliterating register constants into a
**GPLv3** Klipper fork is unproblematic **with attribution** (permissive → GPLv3 is the allowed direction).

**Classification of the *building blocks*** (not of a driver): **ADAPT-CLOSE-RELATIVE** — the closest relative is
`ads1220.py`+`sensor_ads1220.c`, and it is a *template*, not a substitute. That is consistent with the §0.27.4 estimate:
≈400–500 lines of new code, not a port of an existing driver.

### §0.32.4 Verdict and what it authorises

**`NOTHING-EXIST-CONFIRMED`.**

* **Nothing to adopt.** No `ads122c04` family in mainline (checked at the file and in the log, not just by keyword), no
  I²C family of any kind in `load_cell.py`, nothing in any indexed fork, nothing in the Plimsoll author's fork, nothing in
  the load_cell_probe community branch, no issue/PR/commit/repo, no forum thread.
* **Therefore §0.31 stands as the BUILD plan** and the operator's approved shape applies unchanged (`D-20261209i`):
  the driver lives in a **new fork of mainline Klipper**, written to **upstreamable quality**, with a **PR to mainline as
  the goal** — and **the operator opens and submits that PR himself with his own account**. Our never-push rule binds
  **this** team repo only; it is not a licence to touch his remotes.
* **What would reopen this verdict:** a `load_cell.py` registry line for an I²C ADC, a `src/sensor_ads*` file with an
  I²C transport, a Klipper PR mentioning `ads122c`, or a fork shipping `ads122c04.py`/`ads122c04.c`. Re-running §0.32.2
  rows 1–2, 6, 13, 14 and 17 is enough to re-open or re-close it — that is a ~10-minute check, and it is worth doing
  **immediately before** the driver work starts, not only now.
* **Do not** treat this negative as a licence to skip §0.31.2: the register map still comes from **TI SBAS780 + the
  Adafruit MIT driver**, never from memory.

### §0.32.5 Residual risk of *this* section

* The negative is **evidence-bounded**: 22 surfaces, one of them imperfect (Sourcegraph coverage). A private or
  unindexed fork remains possible; nothing found suggests one is likely.
* Three of the five forks named in the order **do not exist under those names** (404) — record them as unrunnable rows,
  not as negatives about their (unknown) content. If the operator meant different owners, those need one more pass.
* Search-index state is time-dependent (GitHub search lags; Sourcegraph indexes on its own schedule) ⇒ the
  "re-check before starting" rule above is not paranoia, it is the mitigation.

**Commit:** `2e155ad` — `docs(loadcell): D-20261209i search-first gate - NOTHING-EXIST-CONFIRMED (030 §0.32); §0.31
bannered conditional`. Local only, **not pushed**. Verified pack re-checked in the same pass: `verify_proposed.py`
exit `0`, `printer.cfg.proposed` sha256 `4E3EC67D…C7C1B67F` **unchanged**.

---

## §0.33 — ADS122C04 driver **ADOPTION REVIEW**: `0dysseusRex/klipper-ADS122C04` `feature/ads122c04-driver` @ `b277340` (supersedes §0.31)

**Order:** `01a2879d` · **Decision:** `D-20261209l` (operator: the gated driver was completed by another team) ·
**Scope:** read-only research on a scratch clone under `.tmp/` (never committed); no CB1/printer access, no flashes, no
pushes; **docs-only writes** (this paragraph, §0.31 banner, runbook §11, repin-map §4, `loadcell-c04.cfg.draft`, memory).
**Verified pack stays byte-frozen:** `tools/verify_proposed.py` exit `0`; `printer.cfg.proposed` sha256
`4E3EC67DACDBCF50A8344C6553C8A22D3D1BA4B6C1E82CAEB077B14CC7C1B67F` **unchanged**.

### §0.33.1 — What the "repo" actually is

* **A full Klipper fork, not a standalone patch repo.** `0dysseusRex/klipper-ADS122C04`, fork of `Klipper3d/klipper`;
  default branch `master` = `9ef7a5b` (upstream master snapshot, 17 commits past `v0.14.0`).
* Branch `feature/ads122c04-driver` head **`b277340`** is a **merge commit**: `78b0257` + upstream `9ef7a5b`. The driver
  work itself is **two commits**:
  * `ce07de4` "Add ADS122C04 24-bit ADC load cell driver" — 7 files: `klippy/extras/ads122c04.py` (new, 385 lines),
    `src/sensor_ads122c04.c` (new, 208 lines), `src/Kconfig`, `src/Makefile`, `klippy/extras/load_cell.py` (`+2`),
    `klippy/extras/load_cell_probe.py` (`+2`), `docs/Config_Reference.md`.
  * `78b0257` "Enhance … burnout reporting, temp sensor, continuous mode" — `ads122c04.py` + docs only.
* The merge `b277340` took the driver files **verbatim** from `78b0257` (`git diff 78b0257 b277340 -- <driver files>`
  empty) and took the rest of the tree from upstream master `9ef7a5b` (adds `probe_accuracy.py`, changes `probe.py`,
  docs, etc. — **unrelated**).
* **Base:** `c9559fa0` = the `v0.14.0` release commit. Our live CB1 klipper is `v0.14.0-7-ge6c3e65f` (7 commits after
  `v0.14.0`: chelper `stepcompress`/`itersolve`, `webhooks.py`, `scripts/motan`, `Config_Changes` — **none** touch
  load-cell/I²C/bulk-sensor code). Between `v0.14.0` and upstream master `9ef7a5b`, **none** of `load_cell.py`,
  `load_cell_probe.py`, `bulk_sensor.py`, `bus.py`, `ads1220.py`, `src/Kconfig`, `src/Makefile`, `src/i2ccmds.c`,
  `src/i2c_software.c` changed. ⇒ **host-API drift = zero**; the two driver commits cherry-pick cleanly onto our tree.
* **Install rule (unchanged, `D-20261209i`):** separate **full-clone** checkout of the branch; never the GitHub fork UI,
  never copied into our trees. Take only the two driver commits onto CB1 klipper — **do not merge `b277340`'s tree**
  (it drags 17 unrelated upstream commits).

### §0.33.2 — Config surface — the CODE is the contract

All options are read from the **`[load_cell]` section itself**: v0.14.0 `load_cell.py` passes the `[load_cell]` config
object straight to `sensor_class(config)` (same as `ads1220`). There is **no separate `[ads122c04]` section** — the
fork's `docs/Config_Reference.md` draws one, but a standalone `[ads122c04]` section is an *unused section* → klippy
config error, and the `[load_cell]` section would then be missing all its options.

`sensor_type: ads122c04` (`ADS122C04_SENSOR_TYPES = {'ads122c04': ADS122C04}`, the only accepted string).

| option (in `[load_cell]`) | type / accepted values | default | note |
|---|---|---|---|
| `gain` | choice `1,2,4,8,16,32,64,128` | `128` | maps to GAIN[2:0]=0..7 |
| `sample_rate` | choice normal `20,45,90,175,330,600,1000` + turbo `40,90,180,350,660,1200,2000` | `660` (turbo) | `get_samples_per_second()` returns the int; `90` is in both sets and `str(sps) in sps_turbo` ⇒ encoded as turbo |
| `input_mux` | choice `AIN0_AIN1, AIN0_AIN2, AIN0_AIN3, AIN1_AIN2, AIN1_AIN3, AIN2_AIN3, AIN1_AIN0, AIN3_AIN2, AIN0_AVSS, AIN1_AVSS, AIN2_AVSS, AIN3_AVSS, AVDD_AVSS_4, AVDD_AVSS_2, AVDD_AVSS` | `AIN0_AIN1` | |
| `pga_bypass` | bool | `False` | **forced `False` for gain ≥ 8** (`self.gain >= 0b011`) |
| `vref` | **choice** `internal`, `external`, `avdd`, `external_0` (= external alias) | `internal` | **not a float** — `vref: 3.300000` is invalid; ratiometric on REF_P/REF_N = `vref: external` |
| `burnout_current_sources` | bool | `False` | docs say True — code is `False` |
| `use_internal_temp` | bool | `False` | temp path unfinished (see §0.33.5) — leave off |
| `conversion_mode` | choice `sync`, `continuous` | `sync` | **inert**: `START_CMD == START_SYNC_CMD == 0x08` ("alias on ADS122C04"); reg1 CM bit hard-coded 1 ⇒ continuous |
| `idac_current` | choice `none,10,50,100,250,500,1000,1500` | `none` | docs list wrong values (`5,20,200,…`) |
| `idac_1_pin`, `idac_2_pin` | choice `none`, AIN0..AIN3, `REFP`/`REFP0`, `REFN`/`REFN0` | `none` | |
| `i2c_mcu` | MCU name | `mcu` | **must be `extruder_mcu`** here |
| `i2c_bus` | hardware I²C bus index | — | not used on EBB36 (no HW I²C for PA6/PA7) |
| `i2c_address` | int in **0x40–0x4F** | `0x40` (64) | module default 0x40 |
| `i2c_speed` | int, min **100000** | `100000` | |
| `i2c_software_scl_pin`, `i2c_software_sda_pin` | pins | — | **must be written `extruder_mcu:PA7` / `extruder_mcu:PA6`** (bare names resolve to `mcu` = mainboard H743 and are rejected by the same-MCU check) |
| **`data_ready_pin`** | pin | **NONE — REQUIRED** (`config.get`, no default) | the 2-pin-vs-3-pin question is settled to **3-pin**: DRDY must be wired; same-MCU check against `i2c_mcu` ⇒ `extruder_mcu:PD0` |

**I²C plumbing:** `bus.MCU_I2C_from_config(config, default_addr=0x40, default_speed=100000)`; software I²C works with
the C driver (`i2c_dev_read()` branches to `i2c_software_read` when the device is set as software; `WANT_SOFTWARE_I2C`
defaults `y` on G0B1; `WANT_I2C` defaults `y` under `HAVE_GPIO_I2C`).

### §0.33.3 — Architecture: **MCU-side C is REQUIRED** ⇒ EBB36 rebuild + flash before the load-cell window

* `src/sensor_ads122c04.c` (208 lines, GPLv3): a `DECL_TASK` + timer that polls `DRDY` via `gpio_in_read`, then sends
  `RDATA` and reads **4 bytes** (status + 24-bit) with `i2c_dev_read()`; shapes the sample exactly like
  `sensor_ads1220.c` (pending/overflow flags, missed-reporting, error byte in the top byte of a 32-bit word).
  `DECL_COMMAND`s: `config_ads122c04`, `query_ads122c04`, `query_ads122c04_status`,
  `ads122c04_attach_trigger_analog` (only under `CONFIG_WANT_TRIGGER_ANALOG`) + `DECL_ENUMERATION
  "ads122c04_error:" …` (`READ_TOOK_TOO_LONG = 1`).
* `klippy/extras/ads122c04.py` (385 lines, GPLv3): `FixedFreqReader(mcu, chip_smooth, "<i")`, `BatchBulkHelper`
  (`UPDATE_INTERVAL = 0.10`), `setup_query_command("query_ads122c04_status oid=%c", …)`, `query rest_ticks =
  1/(10*sps)`, `get_range() = -0x800000..0x7FFFFF`, `get_status()` → `errors`, `overflows`, `sample_rate` (+ optional
  `burnout_check`, `temperature`), `setup_trigger_analog()` / `get_mcu()`.
* **⇒ Our CURRENT stock EBB36 CAN image cannot host this driver.** Adding the host files alone is NOT enough: the firmware
  must advertise the new commands or klippy stops at command lookup. **Custom rebuild + reflash via
  `flash_can.py -u cd2e6e579199` is required before the loadcell window.**
* **Exact build steps for the G0B1-in-CAN target** (from the fork tree; runbook §11.2.6 has the full narrative):
  1. Clone the fork's branch **into its own checkout** (`git clone --branch feature/ads122c04-driver
     https://github.com/0dysseusRex/klipper-ADS122C04 ~/klipper-ads122c04`).
  2. **Fix `src/Kconfig` first** — three `\\` (double-backslash) continuation typos break kconfiglib parsing completely
     (proven by loading `src/Kconfig` with the fork's own `lib/kconfiglib`: `Kconfig error … unexpected '\\'`). They sit
     in the `WANT_ADC || … || WANT_ADS122C04` chain and the `comment "Other features"` block.
  3. Copy the recorded `/home/rex/klipper/.config` into the fork checkout, `make menuconfig` there, and enable
     **`Support for ADS122C04 24-bit ADC load cell` (`WANT_ADS122C04`, `depends on HAVE_GPIO_I2C`)**. Everything else
     stays as recorded: STM32 / **STM32G0B1** / **8 KiB bootloader (Katapult)** at `0x08002000` / **8 MHz crystal** /
     **CAN bus**, 1 Mbit. `WANT_I2C` and `WANT_SOFTWARE_I2C` default `y` on this target.
  4. `src/Makefile` already has `src-$(CONFIG_WANT_ADS122C04) += sensor_ads122c04.c` — no hand edit. `make` on the CB1.
  5. Katapult flash: `~/klippy-env/bin/python ~/katapult/scripts/flash_can.py -u cd2e6e579199 -f
     ~/klipper-ads122c04/out/klipper.bin` (after the host-side blockers below are fixed). Then a **full klipper service
     restart** (not `FIRMWARE_RESTART`, `D-20261208d`); record `Loaded MCU 'extruder_mcu' <N> commands` and the delta
     (+4 `DECL_COMMAND`s and their response formats; exact N recorded at flash time).

### §0.33.4 — Conformance against our code base and our plan

* **Registry diff is minimal and clean:** `load_cell.py` and `load_cell_probe.py` each get exactly two lines
  (`from . import ads122c04` + `sensors.update(ads122c04.ADS122C04_SENSOR_TYPES)`). No other change to either file.
  `load_cell_probe.py` therefore gets the `trigger_analog` wiring from the existing generic path.
* **330 SPS path exists and matches our tuning target.** `sample_rate: 330` is in the NORMAL set (data-rate index 4;
  `is_turbo` False). Our drafted block keeps `sample_rate: 330`. (`get_samples_per_second()` = 330; rest_ticks =
  1/(10·330).)
* **§0.31's "build from scratch" plan is VOID** — replaced by adoption (§11.2.0 + §11.2.6). The older draft's option
  names mostly already matched because it was written to the same contract; what changed: pins now **require the
  `extruder_mcu:` prefix**; `data_ready_pin` is **required, not optional** (`PD0` re-consumed, `PB5`/`PA2` stay free);
  `vref` ratiometric spelling is `vref: external` (not a float); the earlier "what the driver must provide" contract
  section is replaced by "what the driver actually is".
* **License / attribution chain:** both new files are GPLv3 with the **`ads1220` file header copied verbatim** —
  `Copyright (C) 2024 Gareth Farrington <gareth@waves.ky>` — on code that was substantially rewritten for the C04.
  No MIT/Adafruit/other-licensed code or notice is present anywhere in the branch ⇒ **no MIT→GPLv3 conflict**; the only
  attribution nit is the copied header naming the `ads1220` author on a new file (fine under GPLv3, worth a comment in
  the operator's PR). `docs/Config_Reference.md` is updated in-tree (GPLv3). The Klipper fork's `COPYING` is GPLv3.
* **Code-quality notes (for the operator's intended mainline PR):**
  1. **BLOCKER — `ads122c04.py:26`: `WREG_MASK = 0xE0`.** It is ANDed with `reg << 2` (`RREG_SHIFT = 2`) in both
     `_write_reg` and `_read_reg`: for registers 0–3 the result is always 0, so **every RREG/WREG addresses register 0**
     and `_setup_chip()`'s read-back verification fails on register 1 (`Failed to set ADS122C04 register …`). The mask
     must cover the register field (e.g. `0x0C`).
  2. **BLOCKER — `ads122c04.py:229`: `self._burnout_check_pending = self.bcs`.** `bcs` is never defined (the attribute is
     `self.burnout_current_sources`) ⇒ **`AttributeError` on every `_start_measurements()`** (first `LOAD_CELL` command,
     `CALIBRATE`, `TARE`, probe). Confirmed by an AST check: the only used-but-never-assigned `self` attribute in the
     class. As committed the driver cannot start a measurement at all.
  3. **Kconfig syntax break** (three `\\`) — see §0.33.3 step 2. `WANT_ADS122C04` also does not `select WANT_I2C` (it
     relies on the default-y, which holds on G0B1 but is fragile).
  4. **Internal temperature path is unfinished:** `_get_temp_mux_value()` returns `0x0D`, used as a *whole register-0
     value* (mux bits 0000 = AIN0–AIN1, gain 64, bypass 1 — not the temp mux); and `_read_internal_temp_sample()` runs
     a `time.sleep` loop (up to 0.5 s) **inside the batch-processing callback** while the MCU-side reader is still
     polling `RDATA` on the same bus. `use_internal_temp` is off by default — keep it off.
  5. `_convert_samples` counts an `errors` sample when the top byte is neither `0x00` nor `0xFF`; `SE_READ_TOO_LONG`
     is reported that way. Good — but `i2c_dev_read()`'s return value is **ignored** in the C task (a NACK/garbage read
     is captured as a sample, not raised). Worth a fix in the PR.
  6. `conversion_mode` option is dead (`START_CMD = START_SYNC_CMD = 0x08`); `DECL_ENUMERATION "ads122c04_error:"`
     has a stray trailing colon in the name (internally consistent, but odd for mainline).
  7. **Fork docs are wrong in several places** (the code wins): a standalone `[ads122c04]` section (options belong in
     `[load_cell]`); sample-rate tables (`40..4000`, `80..2400`) that do not match the code; IDAC values `5,20,200`
     that don't exist; `data_ready_pin` described "optional" while the code requires it; `burnout_current_sources`
     default True (code False); the new doc block is malformed (no heading, unbalanced code fence at
     `docs/Config_Reference.md:5414-5465`).

### §0.33.5 — What changes in OUR plan

* **Build-from-scratch (`§0.31` §4/§5/§6) → adoption:** separate full-clone checkout, cherry-pick the two driver
  commits onto CB1 klipper, install `ads122c04.py` + the 2-line registry edits, **fix the two blocking defects**,
  **rebuild + flash the EBB36** with `WANT_ADS122C04=y`, then config + §11.3.
* **Wiring map:** `DRDY` is no longer "optional / not planned" — it is the **required `data_ready_pin`** on **`PD0`**
  (jumper from the module's `JP2` `DRDY` pad; `!RESET` unused). Pin budget: **`PB5`, `PA2` FREE; `PD0` re-consumed as
  `DRDY`; `PA6`/`PA7` = soft I²C.** Every pin is written **`extruder_mcu:…`**.
* **Config draft** rewritten to the code's option names/defaults (`loadcell-c04.cfg.draft`), banner kept and expanded
  (host missing + firmware missing + two driver defects).
* **Risk profile:** the "write a driver" risk (`§0.27.4`) becomes "patch and adopt a driver" (two small fixes + one
  rebuild/flash + test); fork-maintenance risk stays.

### §0.33.6 — Remaining UNKNOWNs (incl. what cannot be resolved without the hardware)

* Whether the two blocking defects are the only runtime faults — nothing in the fork has been executed on an MCU or
  against a real ADS122C04; the register-level checks above are static. **Needs the hardware** (bench gate §11.3).
* Whether `i2c_dev_read()` from the timer-driven task sustains 330 SPS at `100 kHz` soft I²C on a 64 MHz G0B1 that also
  streams steps; and which `i2c_speed` (100k/400k) is stable. **Bench measurement.**
* Whether the C04's DRDY keeps up with the timer poll (`rest_ticks = 1/(10*sps)`) and how missed edges are counted.
  **Bench.**
* The module's actual DRDY pad/JP2 pinout and its level/pull-up behaviour on `VIN = 5 V` (the bus idle ~3.6 V vs
  ADC V_IH 3.5 V margin, §11.2.1/§4.4) — **meter on the bench**.
* Whether the operator wants the two fixes up-streamed; the attribution/header nit (§0.33.4).
* No `README`/adoption note exists in the fork; our handoff is the only written adoption record.
* The fork's Kconfig fix must be re-checked against the *fork's* tree (we only proved kconfiglib errors on the clone).

**Docs aligned in this pass (all under `.ai/`):** `handoffs/030-coding-orchestrator.md` (§0.31 banner, this §0.33);
`runbooks/ebb36-gen2-migration-window.md` (§11 intro/11.1/11.2.0/11.2.2/11.2.4/11.2.6/11.2.7/11.4/11.5 + header);
`runbooks/ebb36-can-repin-map.md` (§4 status/4.1/4.2/4.3/§6 freed-pin rows);
`runbooks/ebb36-can-config/loadcell-c04.cfg.draft` (rewritten to the driver's real options, DO-NOT-APPLY banner kept).

## §0.34 — EBB36 Gen2 official schematic check: TMC2209 sense resistor + driver NTC (order 01a287a7, 2026-12-17)

Source: `BIGTREETECH_EBB36_GEN2_SCH.pdf` fetched raw from `bigtreetech/EBB` master `EBB_GEN2/EBB36_GEN2/Hardware/` on 2026-12-17 — 1,080,317 bytes, SHA256 `0F9F027F354CC90F7D6C38D7E770B2164719245C130E5076A5D0C13F9C5AE4B3`, 5 pages. **This is the Gen2 sheet, not the v1.2 one.** Text layer was machine-readable (extracted with PyMuPDF `pymupdf`, quotes cross-checked against word coordinates; no rendering needed).

### §0.34.1 — TMC2209 sense resistors: ANSWERED — two resistors, fixed, `0R11` (0.11 Ω)

Quote, **page 3 of 5** (the TMC2209 section), on `U2` (the only TMC2209 on the sheet):
- `U2` pin 23 `BRA` → net `NLBRA` = `R3.1` + `U2.23`; `R3` printed value **`0R11`**; `R3.2` in the `GND` net → **R3 = 0R11 from BRA to GND**
- `U2` pin 27 `BRB` → net `NLBRB` = `R5.1` + `U2.27`; `R5` printed value **`0R11`**; `R5.2` in the `GND` net → **R5 = 0R11 from BRB to GND**

Exactly two `0R11` strings occur in the whole PDF. **No alternative value, no DNP/NC suffix on R3/R5** (the sheet's only `/NC` marking is `D7 RB521S-30/NC`), and **no package size (e.g. 2512) is printed** on the schematic.

Verdict: **ONE fixed population — two 0.11 Ω resistors, one per TMC2209 current-sense input (BRA/BRB).** `sense_resistor: 0.110` in `printer.cfg.proposed` is the value as printed. The operator's physical shunt read is **downgraded from a mandatory gate to an optional 30-second confirmation** (eye/meter on R3/R5 before the first extruder move). Pack stays frozen at sha `4e3ec67d…` (`tools/make_proposed.py` and `printer.cfg.proposed` untouched; `verify_proposed.py` re-run: exit 0, sha unchanged).

### §0.34.2 — Driver NTC (bonus): wiring confirmed, thermistor type still open

Quote, **page 1 of 5**, net `NTC` (members `C56.2`, `R57.2`, `R67.2`, `U4.11`):
- `U4` STM32G0B1CBT6 pin 11 = **`PA0`** → net `NTC` (matches the map card: `driver_temp` `sensor_pin: extruder_mcu:PA0`)
- `R57` = **`2.2k`** from `3.3V` to the NTC net → **2200 Ω pull-up confirmed** (the H36's 4700 → 2200 change stands)
- `R67` = **`NTC100K`** to GND; `C56` = **`2.2uF`** across it
- `U2` TMC2209 pin 25 = `NC` — the chip exposes no TEMP pin, so the onboard NTC is the only driver-temperature sensor, as assumed.

Open: the sheet prints only `NTC100K` — **no beta/B-value, no part number** — so `sensor_type` still needs BTT's Gen2 sample or a cold read; `Generic 3950` remains a placeholder. The pin and the 2.2 kΩ pull-up are no longer UNKNOWNs.

### §0.34.3 — Docs updated

- `runbooks/ebb36-can-repin-map.md`: the two UNKNOWN rows (sense resistor → CONFIRMED with page/designators; driver NTC → wiring/pull-up confirmed, type open); driver-NTC plan row annotation.
- `runbooks/ebb36-gen2-migration-window.md`: §4.1 Driver NTC row, §5.2 `[tmc2209 extruder]` + `[temperature_sensor driver_temp]` rows, §6 Gate 5 row, §8 UNKNOWN item 3 (marked closed/downgraded).
- This §0.34.

Not touched: the verified pack (`printer.cfg.proposed`, `tools/make_proposed.py`) — frozen at `4e3ec67d…` per the task.

