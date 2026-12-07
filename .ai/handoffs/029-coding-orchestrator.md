# 029 — Cartographer V4 bring-up: config fixed, startup blocked by the board leaving USB

| | |
|---|---|
| **Task** | `01a24f0f` (operator **D-20261206d**: live-config edits authorised for this scope) |
| **Owner** | Coding |
| **Host** | CB1 `192.168.1.250`, `rex` — SSH, no reboot, no flash, no software update |
| **Repo state** | `origin/master` untouched; **no git changes to `firmware/` or `software/`** |
| **Outcome** | Config **fixed and proven valid**; klippy **still cannot start** because the V4 **dropped off USB** during its first MCU config transfer and has not come back |
| **Needs** | **One physical action from the operator** (§8): unplug/replug the V4's USB, or power-cycle the toolhead |

---

## 1. Bottom line

The `Unknown config object 'mcu cartographer'` halt is **gone**. The shape is now the canonical v1.2.5 one, the offsets are `0.0 / 19.22`, the accelerometer points at the scanner, and Z travel is `161.5` (+6.5). klippy built **every** object and dumped a complete, correct config — and then the scanner MCU **disappeared from the USB bus** 11 s later, precisely at `Sending MCU 'scanner' printer configuration...`. It has not re-enumerated: `port1 state=not attached`, `over_current_count=0`, and a sysfs port power-cycle did not revive it.

So: **the config work is done and proven; the startup proof is blocked by the board, not by the config.** Per the task's own instruction I stopped at that line instead of shaping config around a board that is not answering.

---

## 2. Diagnosis — what the operator did, and why it halted

He fitted the V4, added the by-id path himself, and klippy halted on:

```
Unknown config object 'mcu cartographer'
```

The tree he left behind:

| File | Traffic | What was wrong |
|---|---|---|
| `cartographer.cfg` | 4132 B before my edit | `[mcu scanner]` had his `serial:` line (good), but `[scanner]` said **`mcu: cartographer`** |
| `printer.cfg` | 17397 B | a 2-byte change (line count unchanged) — see §4 |

`[scanner]`'s `mcu:` names a **transport section**, and there is no `[mcu cartographer]` anywhere in the tree — nor should there be. That name belongs to the **legacy `[cartographer]` driver**, whose shape was `[mcu cartographer]` + `[probe] pin: cartographer:PA3`. With the v1.2.5 scanner driver the transport is `[mcu scanner]`, so `mcu:` must say `scanner`. The error is exactly the symptom of pointing at a section that only ever exists in the old driver — the same trap reproduced in handoff 022 and written into memory.

A bare `[scanner]` is the other half of that trap (it instantiates itself as an MCU and demands its own `serial:`); it is not what happened here, but the section header is why the message reads the way it does.

**His serial value was preserved byte-for-byte** — I did not retype it.

---

## 3. Device verification

```
$ ls /dev/serial/by-id/
usb-Cartographer_stm32g431xx_4F0028001850303655333520-if00
usb-Klipper_stm32g431xx_470062000B50475531373820-if00
```

- `Cartographer_stm32g431xx_4F002800...` → the V4, `ttyACM0`, hub `5-1.1`. This is a **different MCU** from the H36, whose serial is `470062000B50...` (`ttyACM1`, `5-1.4`) — no chance of a mix-up.
- The path in the config matches the by-id link exactly, so no edit was needed there.
- When it was alive, klippy reported it as `MCU 'scanner' … CARTOGRAPHER v4 6.2.0`, 102 commands — i.e. the driver recognised the board and its version.

---

## 4. The edits (5 hunks, 2 files)

Backups, on the CB1:

```
~/printer_data/config-backup-20261206-225325/          whole tree, pre-edit
~/printer_data/config/cartographer.cfg.pre-01a24f0f
~/printer_data/config/printer.cfg.pre-01a24f0f
```

Diffs are against the 22:53:25 pre-edit snapshot, so they are **exactly** my changes, with the operator's own edits already inside the "before" side.

### 4.1 `cartographer.cfg` — `mcu:` (§2)

```diff
 [scanner]
-mcu: cartographer
+mcu: scanner
 sensor: cartographer
```

### 4.2 `cartographer.cfg` — offsets (§2 of the order)

```diff
-# x_offset / y_offset carried over from the retired eddy
-# ([probe_eddy_current eddy] x_offset: -19.8 / y_offset: -0.75) so the mesh
-# frame does not silently move. These describe the EDDY's mount point, not
-# necessarily the V4's: re-measure them at bring-up before trusting a mesh.
-x_offset: -19.8
-y_offset: -0.75
+# Offsets are the V4 mount, measured by the operator at bring-up (2026-12-06),
+# replacing the eddy values (-19.8 / -0.75) that were carried over only to keep
+# the mesh frame from moving silently. Units: mm.
+x_offset: 0.0
+y_offset: 19.22
```

### 4.3 `cartographer.cfg` — status header (§2, documentation debt)

The header still said *"the V4 is NOT attached … KLIPPY HALTS AT STARTUP … that halt is the operator's accepted trade"*. Replaced with the fitted state and the trap named, so the next reader does not re-introduce `mcu: cartographer`. (Unified diff is long; see `cartographer.cfg.pre-01a24f0f` for the exact before-text.)

### 4.4 `printer.cfg` — accelerometer (§3)

```diff
-# -------------------------
-#  Accelerometer (Toolhead)
-# -------------------------
-
 [adxl345]
-# H36 Combo V2 onboard ADXL345 (SPI1). Replaces the old [lis2dw] (PB12-PB15 =
-# FAN0/HE0/FAN3/FAN0_TACH on this board).
-cs_pin: extruder_mcu:PA4
-spi_software_sclk_pin: extruder_mcu:PA5
-spi_software_mosi_pin: extruder_mcu:PA7
-spi_software_miso_pin: extruder_mcu:PA6
-axes_map: -y,z,-x   # vendor template value; verify after bring-up
+# Cartographer V4 onboard LIS2DW ... cs_pin: scanner:PA3 + spi_bus: spi1 ...
+cs_pin: scanner:PA3
+spi_bus: spi1
+# The H36 toolhead's ADXL345 stays one comment-swap away ...
+#cs_pin: extruder_mcu:PA4 / #spi_software_* / #axes_map: -y,z,-x
```

(Comments elided here; the live file and the snapshot carry them in full.)

### 4.5 `printer.cfg` — Z travel (§4)

```diff
 [stepper_z]
 endstop_pin: probe:z_virtual_endstop
-position_max: 155
+position_max: 161.5   # was 155; +6.5 mm for the V4 toolhead (order 01a24f0f)
 position_min: -5
```

**The 2-byte delta the operator left in `printer.cfg`** (17395 → 17397 B) is **not attributable**: no 17395-byte copy of that file survived on the box (the only other backup, `config-backup-20261204-185355`, is the 19314-byte pre-order-5A file), so I could not diff his edit. What I can say is that it is 596 lines / 205 comment lines and that klippy built every object from it, so nothing in it is malformed. It was not touched by me beyond §4.4 and §4.5.

---

## 5. Input shaper — the documented mechanism, not an invention

The installed driver is `~/cartographer-klipper` at **v1.2.5** (`d8fbed7`), with `extras` symlinked into klippy. Its own setup script writes the accelerometer sections; `scripts/setup.py:480-498` is the reference:

```python
[adxl345]
cs_pin: scanner:PA3
spi_bus: spi1

[resonance_tester]
accel_chip: adxl345
```

I verified that shape against the installed klippy (`v0.14.0-7-ge6c3e65f`, `klippy/extras/bus.py:124` `MCU_SPI_from_config`): the bus is resolved **on the MCU that owns `cs_pin`**, so `cs_pin: scanner:PA3` + `spi_bus: spi1` binds SPI1 on the scanner MCU — exactly the `BUS_PINS_spi1=PA6,PA7,PA5` the scanner firmware advertises. `adxl345` also provides `load_config_prefix`, so named instances are available, but the upstream shape needs none.

What I changed: the single `[adxl345]` section now points at the scanner (`cs_pin: scanner:PA3`, `spi_bus: spi1`). **`shaketune.cfg:40` already says `accel_chip: adxl345`**, so `SHAPER_CALIBRATE` picks the scanner chip with **no other change** — the name was left alone on purpose, because the section name is what the resonance tester references.

Deliberate choices:

- **No `axes_map`.** Upstream writes none, so the chip's own x/y/z is assumed. The old `-y,z,-x` belongs to the H36 mount and would be wrong here. If the first `SHAPER_CALIBRATE` reports a mirrored/segregated pair, add `axes_map` **after** checking with `AXES_MAP` — not before.
- **The H36 chip is kept, commented, in place.** One comment swap restores it, which is also the bisect lever in §7/§8.
- **Nothing was run.** No `SHAPER_CALIBRATE`, no `MEASURE_AXES_NOISE`, no movement.

---

## 6. Z travel — every coupled limit

| Location | Old | New | Note |
|---|---|---|---|
| `printer.cfg` `[stepper_z] position_max` | `155` | `161.5` | +6.5 exactly; the only hard Z clamp in the tree |
| `printer.cfg` `[printer] max_z` | — | **not added** | **Klipper has no `max_z` key in `[printer]`** (its Z options are `max_z_velocity` / `max_z_accel`). Adding one would be rejected as an unknown option, so the order's "[printer] max_z" has no counterpart here — the Z travel limit *is* `position_max` |
| `pause_cancel_macros.cfg:70` | reads `printer.configfile.settings['stepper_z']['position_max']` at runtime | follows automatically | the only consumer of the limit in macros; nothing to edit |
| `[safe_z_home] z_hop` | `5` | unchanged | a hop height, not a clamp |
| `cartographer.cfg` `[bed_mesh]`, probe fields | — | unchanged | no Z clamp; `horizontal_move_z`, `mesh_min/max` are XY/height-of-mesh, untouched |
| `probe_pressure.cfg`, `[load_cell plimsoll]` | — | **untouched** | per the order: only limit values were in scope, and none of its values are Z travel |

The eddy-era `[bed_mesh default]` profile still describes the old 12..131.98 x 12..139.96 scan and will be replaced by the first mesh after calibration — unchanged by this task, as ordered.

---

## 7. Startup — what happened, in order

**Config: accepted.** The last session dumped the full object list before touching a port:

```
[scanner] mcu = scanner   sensor = cartographer   x_offset = 0.0   y_offset = 19.22
[resonance_tester] accel_chip = adxl345
[mcu scanner] serial = /dev/serial/by-id/usb-Cartographer_stm32g431xx_4F0028001850303655333520-if00
[stepper_z] position_max = 161.5
[bed_mesh] … [load_cell plimsoll] … [probe_pressure] …
```

That dump only exists once **every** section has been constructed, so `[adxl345]`, `[scanner]`, `[bed_mesh]` and `[resonance_tester]` are all valid. `Unknown config object` is gone. This is the acceptance line for order item 1's *config* half.

**Transport: failed.**

```
[22:55:58] usb 5-1.1: new full-speed USB device number 37     <- V4 enumerated
[22:57:26] (klipper service restarted by me)
[22:57:27] Start printer at …
            mcu 'scanner': Starting connect / Loaded MCU 'scanner' 102 commands
            mcu 'scanner': Sending MCU 'scanner' printer configuration…
[22:57:38] usb 5-1.1: USB disconnect, device number 37         <- gone
            b'Got EOF when reading from device'
```

After that: `/dev/serial/by-id/` lists only the H36; `5-1-port1 state=not attached`; `over_current_count=0`; `connect_type` unknown; `dmesg` shows no new enumeration. I tried a **targeted** port power-cycle via sysfs (`5-1-port1/disable = 1`, 3 s, `= 0`) — this touches **only** the V4's port, never `5-1.4` — and it did **not** bring the board back. klippy is left alive but stuck in `startup` (it never exited, so there is no restart loop and no log spam).

**Two hypotheses, not yet separated:**

- **A — the V4 firmware faulted applying the scanner MCU config.** This was its **first ever** config transfer: while the config still said `mcu: cartographer`, klippy never reached the scanner at all. The disconnect is timed to the config send, which points at a hard fault while the firmware applied pin/SPI configuration (PA3 as CS, SPI1 on PA5/PA6/PA7).
- **B — marginal USB on hub port 1.** The same port logged, earlier in this boot, `usb 5-1-port1: cannot reset (err = -62)`, `attempt power cycle`, `device descriptor read/64, error -62`, and the kernel's own `Maybe the USB cable is bad?` — before it ever enumerated at 22:55:58.

I did **not** pick one. The task says not to shape config around a board that will not connect, and both hypotheses are cheap to separate once the board answers (§8).

One adjacent, unexplained entry: `can: raw protocol` registered at 22:57:36, 2 s before the disconnect. The H36 is on USB here and the CAN path is retired, so I have no reason to connect it to the fault — recorded only so nobody rediscovers it cold.

---

## 8. What the operator must do (in order)

1. **Unplug and replug the V4's USB cable** at the toolhead (or power-cycle the printer). The board is not powering its USB anymore; nothing on the host can reach it.
2. `sudo systemctl restart klipper` (or `FIRMWARE_RESTART` in Mainsail/Fluidd once it is reachable), then watch `~/printer_data/logs/klippy.log`.
3. **If it starts clean** → the board is fine and hypothesis B (cable/port) is the answer; keep an eye on it and prefer a different hub port if `-62` errors come back.
4. **If it drops again at `Sending MCU 'scanner' printer configuration…`** → hypothesis A. Isolate in one move:

   ```bash
   cd ~/printer_data/config
   # comment out the 5 live lines of [adxl345] (cs_pin: scanner:PA3 + spi_bus: spi1)
   # and uncomment the H36 block (extruder_mcu PA4/PA5/PA7/PA6 + axes_map)
   sudo systemctl restart klipper
   ```

   - survives → the accelerometer is the fault; report back to the driver and we hold the shaper line until upstream answers (the H36 ADXL works meanwhile, and `accel_chip: adxl345` still resolves).
   - still drops → the fault is in the base scanner config, not the accelerometer, and the board/cable is the suspect.
5. Only after a clean start: **`CARTOGRAPHER_CALIBRATE`** (touch), **then** `G28 Z`, then a fresh bed mesh, then `SHAPER_CALIBRATE` when ready. **None of this was run here** — no homing, no mesh, no shaper, no movement of any kind.

---

## 9. Housekeeping

- `Live Printer/` refreshed by `snap_live.py` (fetched from the CB1 and sha-verified): `printer.cfg` **17979 B / `a178fc22…`**, `cartographer.cfg` **4021 B / `28165f57…`**, everything else unchanged and re-verified.
- `Live Printer/manifest.tsv` de-duplicated (18 → 17 rows; `snap_live.py` listed `cartographer.cfg` both in the include tree and in `EXTRA`).
- `Live Printer/README.txt`: new `REFRESHED` line, new printer.cfg sha with the old one marked SUPERSEDED, new cartographer.cfg sha, and a closing **STATE AT THE 2026-12-06T23:15Z SNAPSHOT** block carrying the timeline, both hypotheses and the operator steps — so the next reader does not have to reconstruct this from a handoff.
- **Gates honoured:** no homing, no mesh/shaper/test runs, no Klipper update, no CAN flashing, no reboot, no changes to `firmware/` or `software/`, nothing pushed. `origin/master` is still `3f81f53`.

---

## 10. Residual risk

- **The printer is not ready.** klippy is in `startup`; the printer cannot home or print until the board is back and klippy is restarted. That is the honest state, not an accident.
- **The accelerometer change is unproven on hardware.** It is the documented shape and it configures cleanly, but it has never streamed a sample. If hypothesis A is right, it is also the thing that took the board down — the §8 bisect settles it in one restart.
- **`[adxl345]` and `[scanner]` now share an MCU.** If the scanner MCU resets mid-print, the accelerometer goes with it; only `SHAPER_CALIBRATE` uses it, so the exposure is calibration-time only.
- **`axes_map` is an assumption.** Upstream's silence means "chip axes == printer axes". A wrong orientation shows up as a mirrored shaper result, not as an error.
- **The V4's trigger height is not calibrated.** `CARTOGRAPHER_CALIBRATE` has never run, so `G28 Z` would home to an unverified zero. It must run **first** (same rule as handoff 028's note).
- **`-62` on port 1 is a pre-existing smell.** If the board returns only intermittently, the cable/port is a real suspect and the printer is one bump away from this again.

---

## 11. Next

Order items 1–5 are complete **except the startup proof**, which is blocked on hardware and needs §8 step 1. Nothing else in this task can progress without the board.

Once it is back: `CARTOGRAPHER_CALIBRATE` → `G28 Z` → a fresh mesh → `SHAPER_CALIBRATE` (which will also confirm or refute the `axes_map` assumption). Order 6 stays parked.

---

## 12. Conditional plan agreed with the Orchestrator, and one self-inflicted incident

The question in §11 was answered with a three-branch plan. Recorded here so the next session does not have to re-derive it:

1. **Operator replugs and restarts.** Wait for his report. Nothing else happens until then.
2. **Clean start** → hypothesis B (cable/port). **Do not bisect.** Confirm the startup proof, keep the `-62` history on record, close the task recommending a dedicated strain-relieved USB run or a different hub port for the V4 (same shape as 019b §8.5 for the H36).
3. **Drops again at `Sending MCU 'scanner' printer configuration…`** → run the staged adxl bisect **myself first**, before involving rpcyan586:
   - **bisect clean** (H36 accel, scanner config otherwise unchanged) → the scanner's onboard accelerometer is the fault → draft a tight repro for rpcyan586 (board `CARTOGRAPHER v4 6.2.0`, host klippy, exact config-send disconnect, dropping the scanner `[adxl345]` lines resolves it) and **hand the text to the Orchestrator — do not post it**: author outreach needs the operator's go.
   - **still drops** → the base scanner config or the board is the suspect, not the accelerometer. Report, do not guess.

### 12.1 The incident: I applied bisect stage 1 by accident

While staging the bisect I ran both scripts with a `check` argument to prove their needles match the live file:

```
py -3 .tmp/pssh2.py run .tmp/bisect_on.sh check
```

**The argument was silently dropped.** `pssh2.py run` only forwarded `argv[2]` (the script path) and ignored the rest, so the script saw no argument, defaulted to `apply`, and did what it was written to do:

- switched `[adxl345]` to the H36 chip in the live `printer.cfg` (17976 B), saving `printer.cfg.pre-bisect`;
- **restarted klipper** (23:08:26).

`bisect_off.sh check` then ran the same way and restored the scanner block, saving `printer.cfg.pre-restore-adxl`. No second restart.

**Why no harm came of it:**

- klippy never reached any MCU pin configuration: the scanner was absent, and the session died at `mcu 'scanner': Unable to open serial port: … No such file or directory`. The restarted config was therefore **never applied to any board**.
- Nothing homes on startup, and no macro, move, mesh or shaper was requested. No motion, no heat, no flash.
- The restore is **byte-exact**: `printer.cfg` is now `a178fc220da772d90a2c341aa67a271710dadfac3c8e2bba120fc15e5d50f05e`, **17979 B** — identical to the value written into the snapshot in §9, so the live file is exactly what this handoff documents. Only the scanner block is active (`cs_pin: scanner:PA3`, `spi_bus: spi1`), H36 lines commented.

**What it did change:** klippy is now a **fresh process (PID 1910, since 23:08:26)** stuck in `startup` after the explicit serial-open error, instead of the older process hung at `Got EOF`. Consequence: the log now grows continuously (~4 KB / 3 s) with load-cell `analog_in_state` traffic from the main MCU, which the previous hung session was not producing. Nothing else differs, and a clean start ends it.

**Guard added so it cannot recur:** `pssh2.py run <script> [args…]` now forwards the extra arguments (`shlex.quote`d into the exec string), and both bisect scripts are built around an asserted `check` mode. Re-verified after the fix:

```
$ py -3 .tmp/pssh2.py run .tmp/bisect_on.sh check
check ok: needles match, would switch to the H36 chip
$ py -3 .tmp/pssh2.py run .tmp/bisect_off.sh check
state: already on the scanner chip (nothing to do)
```

Neither run wrote anything, which is the proof that the guard holds.

### 12.2 State of the box as this handoff closes

| Item | Value |
|---|---|
| `printer.cfg` | `a178fc22…`, 17979 B — matches snapshot, scanner accel active |
| `cartographer.cfg` | `28165f57…`, 4021 B |
| V4 on USB | **absent** (`/dev/serial/by-id/` lists only the H36) |
| klippy | active, `state=startup`, PID 1910, stuck at the scanner serial-open error, log churning |
| Extraneous files | `printer.cfg.pre-01a24f0f` (his pre-edit), `printer.cfg.pre-bisect` (the H36 variant, kept as the bisect artefact), `printer.cfg.pre-restore-adxl` (current state) |

Nothing in the tree is in an intermediate state; the only "in progress" thing is the hardware wait.

