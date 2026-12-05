# Handoff 024 — Coding → Orchestrator

**Task:** `01a243e0` — Order 5 Part A, executed in full: retire the LDC1612 eddy, make the Cartographer V4
the Z-homing probe, keep `probe_pressure.cfg` for Z-offset, keep `[load_cell plimsoll]` active, fix all ten
eddy dependencies, and land on a klippy halt that is *exclusively* the cartographer one.
**Date:** 2026-12-04 18:5x MST / 2026-12-05T02:0xZ · host `192.168.1.250` · Klipper `v0.14.0-7`
**State:** done. Live config edited (ops-only, timestamped backup, snapshot refreshed, **not committed**);
docs commit local only, not pushed.
**Orchestrator review:** Part A **accepted** and parent task `01a242ae` **closed** (A+B+C complete). The §2.3
driver-shape deviation is **REVIEWED and APPROVED** — the approval is quoted in full in §2.3. The
`CARTOGRAPHER_CALIBRATE`-before-first-`G28 Z` safety note is being relayed to the operator by the
Orchestrator.
**Question for the human:** **none.** The one judgement call I had to make (driver shape) is settled by the
installed driver's own installer and is written up in §2.3.

---

## 1. Bottom line

The eddy is gone end to end. The Cartographer V4 is now the `[probe]` for Z homing and for `[bed_mesh]`,
`probe_pressure.cfg` is untouched and still owns Z-offset, and `[load_cell plimsoll]` is still active.

**The machine is now in exactly the state you specified, and it is the *only* error in the log:**

```
klippy state = error
  Option 'serial' in section 'mcu scanner' must be specified
```

That is the accepted trade while the V4 is not fitted. Nothing else in the 16-file include tree fails to
load. Section count went **205 → 195** and the arithmetic closes exactly (§4.4).

Two things you should know before reading further:

* **The H36 (`[mcu extruder_mcu]`) was already offline when I started.** klippy sat in `error` with
  `mcu 'extruder_mcu': Unable to connect` from ≈18:39Z, i.e. before my first edit. My change did not cause
  it and cannot be blamed for it, but it does mean **no runtime test of anything is possible right now** —
  not with the eddy, not with the cartographer.
* **The operator edited `printer.cfg` between my 18:17 backup and this pass** — load-cell SPI/calibration
  keys appeared (see §6). I preserved them verbatim; they are not mine.

---

## 2. What changed, file by file

All edits are on the CB1 only. Nothing in `printer_data/config` is under git and nothing was committed to
the machine. Backup: **`/home/rex/printer_data/config-backup-20261204-185355/`**
(`printer.cfg`, `sovol_eddy.cfg.retired`, `Macro.cfg`, `display_macros.cfg`, `probe_pressure.cfg`,
`cartographer.cfg`, `cartographer.cfg.runA-wrong-shape`).

### 2.1 The ten eddy dependencies from 021 §3, and where each one went

| # | Dependency | Disposition |
|---|---|---|
| 1 | `[include sovol_eddy.cfg]` (printer.cfg:22) | → `[include cartographer.cfg]` (same slot) |
| 2 | `[stepper_z] endstop_pin: probe:z_virtual_endstop` (:168) | **KEPT unchanged** — `[scanner]` registers the `probe` chip |
| 3 | `[bed_mesh]` living inside sovol_eddy.cfg:26-42 | **moved VERBATIM** into cartographer.cfg (only the provenance comment is new) |
| 4 | `[gcode_macro G28]` override, `rename_existing: M9928` (Macro.cfg:52) | **DELETED**, stock G28 restored (reason below) |
| 5 | `EDDY_CALIBRATE_PREP`, `EDDY_CALIBRATE_LOADCELL` macros | **DELETED** |
| 6 | TAP/scan helpers `SET_Z_FROM_PROBE`, `SET_SCAN_FROM_TAP`, `_ADJ_SCAN_FROM_TAP`, `_RELOAD_Z_OFFSET_FROM_PROBE` | **DELETED** (all four read `printer.probe.last_probe_position` + `METHOD=tap|scan`, eddy-only semantics) |
| 7 | `[gcode_macro BED_MESH_CALIBRATE]` forcing `METHOD=rapid_scan` | **DELETED** — `rapid_scan` is eddy-only in this Klipper, and the v1.2.5 driver *replaces* `BED_MESH_CALIBRATE` with its own scanning routine (`scanner.py:3231`), so keeping the wrapper would shadow the driver |
| 8 | Two display menu entries (`__eddy_prep`, `__eddy_lc_cal`) | **DELETED** from display_macros.cfg |
| 9 | `[eddy_loadcell_calibrate]` section | **DELETED** with the file |
| 10 | Orphaned SAVE_CONFIG `[probe_eddy_current eddy]` block | **DELETED** from printer.cfg; `[bed_mesh default]` and `[axis_twist_compensation]` untouched |

The `[probe] pin: cartographer:PA3` placeholder and its `[mcu cartographer]` sibling in printer.cfg were
replaced by a pointer comment — see §2.3, they are the wrong shape for this driver.

### 2.2 `cartographer.cfg` — inert template → live config

Was a 4 158 B fully-commented template; is now 4 100 B and **live**:

```ini
[mcu scanner]
#serial: /dev/serial/by-id/usb-Cartographer_<serial>-if00
#canbus_uuid:

[scanner]
mcu: scanner
sensor: cartographer
x_offset: -19.8
y_offset: -0.75

[bed_mesh]        # verbatim copy of sovol_eddy.cfg:26-42
speed: 150 ... zero_reference_position: 77.50, 76.25
```

The whole `[bed_mesh]` body is byte-identical to the retired file (including
`scan_overshoot: 2`, `adaptive_margin: 3`, `split_delta_z`, `zero_reference_position`). The offsets are
carried from the eddy *on purpose* so the mesh frame does not silently move — and they are flagged in the
file as needing re-measurement for the V4's actual mount point.

### 2.3 The judgement call: `[scanner]` + `[mcu scanner]`, not `[mcu cartographer]` + `[probe]`

> **Orchestrator review — REVIEWED and APPROVED (2026-12-04, after handoff):** "v1.2.5's
> `[mcu scanner]`+`[scanner]`/`sensor: cartographer` shape beats the stale placeholder snippet in
> `printer.cfg:476-488` — you reproduced both failure traps instead of guessing, proved the config loads
> fully (195 sections, probe object present, bed_mesh resolves), and the `serial=/dev/null` trick is
> exactly the right way to separate 'config correct' from 'hardware absent'." The deviation below is
> therefore **signed off**, not silent.

You told me to follow the installed v1.2.5 docs. I did one better: I read the driver's own installer,
`~/cartographer-klipper/scripts/setup.py`, which *writes the config for you*. It emits

```
[mcu scanner]   serial:|canbus_uuid:
[scanner]       mcu: scanner / sensor: cartographer / x_offset / y_offset / mesh_runs
```

and `scanner.py` confirms two traps that I then reproduced, not guessed:

* **`[scanner]` without `mcu:` makes the driver instantiate the `[scanner]` section itself as an MCU**
  (`scanner.py:294-302`), so it then demands a `serial:` *in the scanner section*. My Run B reproduced this
  as `Option 'serial' in section 'scanner' must be specified`.
* **The generic `[probe] pin: cartographer:PA3` is the legacy `[cartographer]` driver's shape.** With
  `[scanner]` there is no plain `cartographer` pin chip, and `[scanner]` registers the `probe` object
  itself, so a second `[probe]` would collide.

Net: shape = installer-canonical. `[scanner]` registers **both** the `probe` chip (so
`probe:z_virtual_endstop` keeps working) and the `probe` object (so `[bed_mesh]` resolves). Verified by the
object list, not by reading code (§4.3).

### 2.4 `sovol_eddy.cfg` — retired, not deleted

Moved **out of the config tree** to `config-backup-20261204-185355/sovol_eddy.cfg.retired` so the tree
itself carries zero eddy references. Contents are recoverable byte-for-byte (it is a `cp -a` + `mv`).

---

## 3. EXPECTED END STATE — this is what you will see, and it is correct

# ⚠ klippy HALTS AT STARTUP. THAT IS THE ACCEPTED TRADE.

```
state   = error
message = Option 'serial' in section 'mcu scanner' must be specified
```

* The V4 is **not attached**: no Cartographer in `lsusb`, no `/dev/ttyACM*` or `/dev/ttyUSB*`, and
  `/dev/serial/by-id` has no cartographer entry. Per your step 3, `serial:` is therefore **left commented**.
* Do **not** "fix" this by deleting `[mcu scanner]`/`[scanner]`/`[bed_mesh]`. Without them `[stepper_z]`
  has no probe chip and `[bed_mesh]` has no probe object, and klippy then fails with a *worse*, more
  confusing error.
* Nothing else is queued behind it: when the board is fitted and `serial:` is uncommented, the config is
  already known to load (§4.3).

---

## 4. Verification — five klippy starts, all recorded

No motion, no heat, no probing was possible or attempted (H36 offline, no V4).

### 4.1 Run A — first attempt, wrong shape (kept in the record on purpose)

`[mcu cartographer]` + bare `[scanner]`:
`Option 'serial' in section 'mcu cartographer' must be specified`.
Worth knowing *why* that "looked right": Klipper builds every `[mcu …]` object in one pass
(`klippy.py:120-121`) **before** loading ordinary sections, so a bogus `[mcu …]` with no transport masks
whatever is wrong further down. That is exactly the mask I then removed.

### 4.2 Run B — proof that the mask was real

Same file with `serial: /dev/null` injected into `[mcu cartographer]`:
`Option 'serial' in section 'scanner' must be specified` → the bare-`[scanner]`-as-MCU trap. This is what
sent me to `setup.py`, and it is why the final shape is the canonical one.

### 4.3 Runs B′ and B″ — proof that **nothing else** in the tree is broken

Canonical shape, with `serial: /dev/null` temporarily injected into `[mcu scanner]` (reverted twice from a
saved copy; sha compared after each restore):

| Check | Result |
|---|---|
| config load | **completes**, 195 sections |
| `[mcu scanner]`, `[scanner]`, `[bed_mesh]`, `[bed_mesh default]`, `[axis_twist_compensation]` | **all PRESENT** |
| `[load_cell plimsoll]`, `[probe_pressure]` | **both PRESENT** |
| `[probe_eddy_current eddy]` | **absent** |
| `probe` **object** (`/printer/objects/list`) | **present** (146 objects; also `scanner`, `mcu scanner`, `bed_mesh`, `load_cell plimsoll`, `probe_pressure`, `manual_probe`) |
| config-time errors of any kind | **none** |
| only failure | `mcu 'scanner': Unable to open serial port` on the dummy path — a transport error, not a config error |

That is the honest definition of "cfg_check" on this box: there is no standalone checker in this Klipper
tree, so the whole config was made to load for real, then reverted.

### 4.4 Section arithmetic (205 → 195), so the drop is not hand-waving

`−9` eddy sections (`[probe_eddy_current eddy]`, `[gcode_macro BED_MESH_CALIBRATE]`,
`_RELOAD_Z_OFFSET_FROM_PROBE`, `SET_Z_FROM_PROBE`, `_ADJ_SCAN_FROM_TAP`, `SET_SCAN_FROM_TAP`,
`EDDY_CALIBRATE_PREP`, `[eddy_loadcell_calibrate]`, `EDDY_CALIBRATE_LOADCELL`) — note `[bed_mesh]` is not
in that list, it **moved** — `−2` display menus `+1` `[mcu scanner]` = **195**. Exactly right.

### 4.5 Final state and the greps

| Check | Result |
|---|---|
| final `printer/info` | `state=error`, message = the `mcu scanner` serial line, nothing else |
| `grep -rni eddy` over live `.cfg` files | **zero non-comment hits**; every remaining hit is a `#` note explaining the retirement |
| `grep -rn PB10\|PB11` (the eddy's software-I2C pins on extruder_mcu) | **free** — no remaining user |
| pin matrix of the changed areas | `[load_cell plimsoll]` cs PA14 / drdy PA1 / sclk PB7 / mosi PA13 / miso PA15 untouched; `probe_pressure` main-MCU `PD9` / `!PD10` untouched; FAN0 `PB12`/`PB14` untouched. The Cartographer adds **no host pins** (own USB MCU). |
| `probe_pressure.cfg` | byte-identical, `8635572a…`, 3 808 B, still pure CRLF |
| `~/klipper`, `~/cartographer-klipper` | clean (driver symlinks still covered by `.git/info/exclude`) |

---

## 5. The two side-checks your order demanded

**5.1 `[load_cell plimsoll]` must not block startup without the board.** It does not. Run B″ loaded the
full config with it active and the Plimsoll absent — `[load_cell plimsoll]` PRESENT, no config error, no
"not a valid section". It is left **active**, as instructed, and its pins are all on `extruder_mcu`.
*Honest caveat:* a *runtime* connect test is impossible while the H36 itself is offline; the operator's own
report (printer started, then X homing crashed, with the Plimsoll unplugged) is the runtime evidence, and it
agrees.

**5.2 The §8.6 revision note for 019.** Written as **§8.9** (next free number — §8.6 was already "What I
did not do"). It records the new operator evidence, demotes **AH3 to Low** for the homing event, keeps
**AH1/AH2 High** with the reasoning (the crash survives removal of the whole sensor sub-system, so the fault
is upstream), adds the constraint that any future theory must explain a crash with the Plimsoll
*disconnected*, and states plainly that "unplugged" has not been pinned to connector level.

---

## 6. Watch list (§watch) — things I saw but did not own

* **Operator edit, not mine:** between the 18:17 backup and this pass, `printer.cfg` gained load-cell
  SPI/calibration keys — `spi_speed: 256000`, `input_mux: AIN0_AIN1`, `vref: internal`,
  `counts_per_gram: 127.5427`, `reference_tare_counts: -115000` — and `[load_cell plimsoll]` reports
  `sample_rate: 330`. Preserved verbatim. If those came from a calibration run, the tare reference is now
  on the record.
* **H36 is off the bus right now** (`mcu 'extruder_mcu': Unable to connect` since ≈18:39Z, before my first
  edit). Nothing downstream of `extruder_mcu` can be exercised until it is back.
* **Historical `printer-YYYYMMDD_HHMMSS.cfg` copies in the config dir still say `[include sovol_eddy.cfg]`.**
  Nothing includes them, so the dangling include is inert. Left untouched (operator's files).
* **The saved `[bed_mesh default]` is the eddy-era mesh** (15×15, 12.0–131.98 × 12.0–139.96). It survives
  the retirement by design, but it must be re-run once the V4 is calibrated.
* Still open from earlier handoffs and untouched here: main-MCU fan `cycle_time` values, the stale
  `printer.cfg:40` comment, duplicate `[filament_switch_sensor]`, H743/host version skew, the stray
  `[axis_twist_pressure]` line at the end of `probe_pressure.cfg`.

---

## 7. Residual risk

1. **Zero runtime testing.** Nothing — not homing, not meshing, not the load cell — could be executed. The
   claims in this handoff are config-load and object-graph claims, nothing more.
2. **The calibration guard on G28 is gone.** The eddy-era override refused Z homing until the eddy had
   calibration data. Stock G28 is now back, so the first `G28 Z` after the V4 is fitted will home against
   whatever state the driver is in. **Run `CARTOGRAPHER_CALIBRATE` before the first Z home.** This is the
   one real safety item in this handoff.
3. **`x_offset`/`y_offset` are the eddy's** (−19.8 / −0.75), inherited so the mesh frame does not move. The
   V4's mount point is a different physical location; re-measure before trusting any mesh.
4. **Rapid-scan meshing is gone.** `PRINT_START` still calls `BED_MESH_CALIBRATE`, which the v1.2.5 driver
   now owns; its scanning path is untested here.
5. `scan_overshoot` / `adaptive_margin` in `[bed_mesh]` are unknown to this Klipper and are silently ignored
   (they were ignored before too — Klipper does not validate unknown options). Preserved as tuning intent.

---

## 8. Rollback (one command block, no git)

```sh
cd /home/rex/printer_data/config
BK=/home/rex/printer_data/config-backup-20261204-185355
cp -a $BK/printer.cfg $BK/Macro.cfg $BK/display_macros.cfg $BK/cartographer.cfg .
mv $BK/sovol_eddy.cfg.retired ./sovol_eddy.cfg
sudo systemctl restart klipper
```

That restores the exact pre-pass state (`printer.cfg` back to `80fe1525…`, 19 314 B).

---

## 9. Next

Order 5 Part A is complete on this side. The printer now correctly refuses to start until the V4 is fitted.
When the operator physically installs it, the sequence is: uncomment `serial:` in `cartographer.cfg` →
`CARTOGRAPHER_QUERY` → `CARTOGRAPHER_CALIBRATE` → measure `x_offset`/`y_offset` → `BED_MESH_CALIBRATE` →
`safe_z_home` sanity. Order 6 (toolhead load-cell test macros) stays parked on the operator's wiring check;
nothing here unblocks it.
