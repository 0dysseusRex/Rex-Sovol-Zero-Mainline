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

---

## 13. Branch 3 executed: the same drop, and the board does not come back

The operator reported that after a replug and a power-cycle the problem persists, the cable looks fine, and both boards are alive as two `1d50:614e` devices. That sent me into branch 3. What the box shows is the same drop as before, but with one new and decisive detail: **after the disconnect the V4 does not re-enumerate at all.**

### 13.1 Preconditions — the drop line is unchanged

This boot is fresh (`journalctl -k -b`, all times MST 2026-12-06):

| time | event |
|---|---|
| 23:10:51 | `usb 6-1` = `1a86:8091` QinHeng hub enumerates (4 ports) |
| 23:10:51 | `usb 6-1.2` = `1d50:614e`, `Manufacturer: Cartographer`, `SerialNumber: 4F0028001850303655333520` |
| 23:10:51 | `usb 6-1.4` = `1d50:614e`, `Manufacturer: Klipper`, `SerialNumber: 470062000B50475531373820` |
| 23:10:52 | `systemd[1]: Started klipper.service` |
| 23:10:56 | klippy `Start printer at … (1796623856.7 14.1)` — first session of this boot |
| **23:11:12** | **`usb 6-1.2: USB disconnect, device number 3`** |

and the log's last lines are exactly the same handoff point as before:

```
Loaded MCU 'scanner' 102 commands (CARTOGRAPHER v4 6.2.0 / )
MCU 'scanner' config: ADC_MAX=4095 BUS_PINS_spi1=PA6,PA7,PA5 … MCU=stm32g431xx …
Sending MCU 'scanner' printer configuration...
b'Got EOF when reading from device'
```

So the drop line did **not** change; no reassessment was needed, branch 3 was the right branch. The disconnect lands 21 s after enumeration and 16 s after klippy starts, i.e. again at the scanner config send.

### 13.2 Attribution guard applied (two identical VID:PID)

Checked before and after, by serial, not by port:

| | before | after |
|---|---|---|
| `1d50:614e` count | 2 | **1** |
| `/dev/serial/by-id/` | `…_470062…` (H36) + `…_4F002800…` (V4) | **only** `…_470062…` |
| `lsusb` | `Bus 006 Device 003` + `Device 004` | only `Bus 006 Device 004` |
| hub port 2 | `configured` | **`not attached`** |
| hub port 4 | `configured` | `configured` |

Device number **3 = `6-1.2` = the Cartographer**. The H36 is device 4 on `6-1.4` and survived, which matches the operator's observation exactly — board-level detach, not a hub-wide event. Note the port is **2** on this boot; bus/port numbers shift across boots (the earlier session had it on `5-1.1`), so any future report must key on the serial, never on the path.

### 13.3 A real disconnect, not a silent vanish

The kernel logged `usb 6-1.2: USB disconnect, device number 3`. That is a genuine USB detach event, the same class as the H36 signature in 019b §8.5, not a device that keeps its port open and just goes quiet. **But it never came back**: no `new full-speed USB device` line after 23:11:12, port 2 stayed `not attached` for the following ten minutes, `over_current_count=0`. This is new information and it is worse than §12.2: previously the failure was "drops during config send"; now it is "drops during config send and stays dead until power is removed from the board".

### 13.4 Why the staged bisect could not be run

The bisect needs the scanner MCU reachable at restart time. It is not — there is no `by-id` node. With `[mcu scanner]` unable to open its port, klippy dies at `mcu 'scanner': Unable to open serial port` **before a single config byte is sent**, so `[adxl345]` is never exercised and the result would be meaningless; it would also read as "still drops", which would be a false attribution.

Therefore **I did not apply `bisect_on.sh`**. Nothing was switched, nothing was restarted, and the config is byte-identical to the snapshot:

```
a178fc220da772d90a2c341aa67a271710dadfac3c8e2bba120fc15e5d50f05e  printer.cfg     17979 B
28165f570f70ba12143fc286a43a7ea7b3bd7bf2c5157e566bb4dd8c51b30aba  cartographer.cfg 4021 B
```

No restore was needed, so `bisect_off.sh` was not run either. Gating held: no homing, no calibration, no motion, no heat, no Klipper update, no flash, no GitHub, nothing pushed.

### 13.5 Remote revive attempts — all failed

- sysfs, **port 2 only** (port 4/H36 never touched): `echo 1 > 6-1-port2/disable`, 3 s, `echo 0`, then polled every 2 s for 20 s. Port stayed `not attached`, `1d50:614e` stayed at 1, and the kernel logged **no event at all** for the enable.
- This repeats the earlier attempt from §12.2 (then on the previous boot's port 1).

Conclusion, measured not guessed: a logical port power-cycle cannot revive it. Only removing power from the board can.

### 13.6 Klipper stopped (item 4)

- Measured first: **no churn**. `1401405 B → 1401405 B` over 8 s, PID 514 in state `S`, 5 CPU ticks per 5 s (~1 %). The ~4 KB/3 s loop in §12.1 belonged to the previous boot's PID 1910; this box rebooted at 23:10:51 and that loop is gone.
- Stopped anyway, on the judgement clause and for a concrete reason: a hung startup process would grab `/dev/serial/by-id/usb-Cartographer_…` the moment the board reappears and immediately send the scanner config — consuming the only test window and re-killing the board before stage 1 is applied.
- `systemctl stop klipper` → `inactive` / `dead`, MainPID 0, log frozen at 1401405 B. Nothing in the box will touch the V4 until it is started deliberately.

### 13.7 One action for the operator, then tell me

1. Remove power from the V4 specifically if it has its own supply; otherwise power-cycle the printer. **A USB replug alone will not do it** — the firmware is dead to USB (§13.3).
2. Do **not** start klipper. It is stopped on purpose; that is what preserves the test window.
3. Say the word that the board is back.

Then I take over: confirm the `…_4F002800…` by-id node exists → apply stage 1 (H36 accelerometer) → `systemctl start klipper` → read the result. Branch from there per §12: survives ⇒ the scanner accelerometer config is the fault and I draft the rpcyan586 repro for you; still drops ⇒ base scanner config or the board, reported, not guessed.

### 13.8 The one question only the operator can answer — **ANSWERED, see 13.11**

I wrote this before D-20261206f landed; keeping it verbatim as the record of what I asked and why:

Is this V4 running **stock/genuine Cartographer firmware, or has it been reflashed** (self-built Klipper, Katapult, anything else)? It advertises `CARTOGRAPHER v4 6.2.0`, 102 commands, and `kconfig: None` — a genuine Cartographer build or a home-grown one look the same from here. That answer decides what "firmware fault" even means: an upstream bug to report, or a build we have to replace. I am not guessing at it.

**Answered by the operator (D-20261206f):** not stock. SHIPPED USB firmware → he flashed the CAN firmware → the CAN path failed → he reflashed *back* to USB firmware via DFU with the official Cartographer flashing software, and it now reports `CARTOGRAPHER v4 6.2.0`. Reflash remains **not authorised**.

### 13.9 The rpcyan586 repro is deliberately not drafted

The plan requires an isolation result before the author is involved, and there is none yet. So that nothing is lost, the two candidate questions are recorded:

- **if stage 1 is clean** — scanner-MCU accelerometer (`cs_pin: scanner:PA3`, `spi_bus: spi1`, exactly what `scripts/setup.py:480-498` writes) makes `CARTOGRAPHER v4 6.2.0` drop USB at `Sending MCU 'scanner' printer configuration…`; removing the scanner `[adxl345]` lines resolves it.
- **if it still drops** — does that firmware accept *any* scanner config on a Klipper host (host klippy `v0.14.0-7`, 102 commands, `BUS_PINS_spi1=PA6,PA7,PA5` admitted in its own config dump)?

Neither is posted; both wait for your routing and the operator's go.

### 13.10 State as this section closes

| Item | Value |
|---|---|
| `printer.cfg` | `a178fc22…`, 17979 B — unchanged, scanner accel active |
| `cartographer.cfg` | `28165f57…`, 4021 B — unchanged |
| klipper | **inactive**, stopped deliberately (§13.6) |
| V4 on USB | **absent**; `6-1-port2 state=not attached`; no `by-id` node |
| H36 on USB | present, `6-1-port4 configured`, `…_470062…` → `/dev/ttyACM1` |
| klippy.log | frozen at 1401405 B |
| `Live Printer/` | **not refreshed — no live file changed state.** The bisect never applied, so there is no second config variant to capture; the only change is hardware presence, which belongs in this section, not in the file snapshot |

### 13.11 Firmware lens (D-20261206f): what the on-box docs say, and what it does to the bisect

Provenance as recorded by the operator: shipped USB firmware → CAN firmware flashed → CAN path failed → **reflashed back to USB via DFU with the official Cartographer software**, now reporting `CARTOGRAPHER v4 6.2.0`. Reflash is not authorised and I have not touched firmware.

**What the on-box repo SAYS** (driver head `d8fbed7`, tag `v1.2.5` — quoted, no inference):

| Fact | Where |
|---|---|
| The tree ships **no v4 firmware at all**. `firmware/` holds only `v1/carto-rp2040.uf2` and `v2-v3/*`: `Cartographer_USB_4_0_0_8kib_offset.bin`, `Cartographer_CAN_{250000,500000,1000000}_8kib_offset.bin`, `Katapult_{250k,500k,1m,USB}.bin`, plus `archive/`, `combined-firmware/`, `katapult-deployer/`, `survey/` | `ls firmware/` |
| On v2-v3, USB and CAN are **separate images with separate filenames** — one transport per flash | `firmware/v2-v3/` |
| `firmware/v2-v3/README.md` is six lines: Klipper older than `v0.12.0-85` → use `archive/`; newer → the latest file in that folder; the upgrade/downgrade guide lives on **docs.cartographer3d.com**. It says **nothing** about v4, about USB-vs-CAN capability differences, or about DFU | `firmware/v2-v3/README.md` |
| DFU appears only as a flasher transport: `FlashMethod` = `CAN`, `USB`, `DFU` | `scripts/firmware.py:51` (`DFU = "DFU"`), `:473` (`dfu: "Dfu"`) |
| **No minimum-firmware-version gate anywhere in the drivers.** `scanner.py:1338` merely records `self.fw_version = self._mcu.get_status()["mcu_version"]`; `:1737` and `:2458`/`:2468` (`_CONFIG_FW_VERSION = "model_fw_version"`) use it only to key/invalidate a saved ScannerModel when the firmware changes; `cartographer.py` has no version check at all | `scanner.py`, `cartographer.py` |
| The repo adds **zero** MCU config commands of its own — `add_config_cmd` does not appear in any tracked `.py` | `git grep -c add_config_cmd` → 0 |

So: the docs tell us the **v4 flashing procedure is off-box** (docs.cartographer3d.com) and that the repo cannot verify what a v4 image should contain. They do not state a minimum version, and nothing on-box rejects 6.2.0.

**What the box proves, independent of the docs:** the board presented CDC-ACM and completed identify — `Loaded MCU 'scanner' 102 commands (CARTOGRAPHER v4 6.2.0 / )` — so it is a build with working USB *and* the Klipper protocol. A CAN-only build cannot do that. The round trip back to USB therefore produced a firmware that boots, enumerates, and speaks.

**A decisive detail about the crash point**, read out of the host source rather than guessed:

- `mcu.py:1069-1070` logs `Sending MCU 'scanner' printer configuration...` **only after** `_finalize_config()` has already serialized every command against the firmware's advertised command list. Reaching that line therefore *proves the firmware advertises every command the host is about to send*; a missing one would have raised a config error earlier (and `_send_cfg_init_commands`, `mcu.py:1035`, only surfaces pin-enumeration errors).
- What `[adxl345]` on the scanner actually contributes is exactly three commands: `config_spi oid=… pin=… cs_active_high=…` (`klippy/extras/bus.py:53`), `config_adxl345 oid=… spi_oid=…` (`adxl345.py:215`), `query_adxl345 oid=… rest_ticks=0` (`adxl345.py:217`). The `[scanner]` driver adds none (table above).
- The scanner's own config dump corroborates the capability: `BUS_PINS_spi1=PA6,PA7,PA5`, `BUS_PINS_spi1_PA6_PA7_PA5`, `BUS_PINS_spi2/3…`, `RESERVE_PINS_USB=PA11,PA12`, `CARTOGRAPHER_ADC_SMOOTH_COUNT=16`, `CARTOGRAPHER_SENSOR_FREQ_DIVISOR=8`, `CLOCK_FREQ=170000000`, `MCU=stm32g431xx` — a Cartographer-customised Klipper build with SPI compiled in.

Read together: this is **not** an "unsupported command" failure. The firmware is asked to process a config it has declared it supports, and the device leaves USB while doing it. That is consistent with a fault inside the firmware's handling of the scanner's SPI/accelerometer config — though I will not claim it is proven, because the same config block also carries the non-SPI scanner config, and the device could fault before reaching the SPI commands. The staged bisect separates exactly those two cases, which is why it is still the right next step and unchanged in design.

**The one thing the provenance changes:** each attempt costs a physical power-cycle (§13.3), so the bisect must be done in a single shot with the board freshly powered and klipper stopped — which is the state I have left the box in.

### 13.12 Third reproduction on the operator's 23:30 power-cycle

He did power-cycle. The box rebooted (journal boot 23:30:47) and the pattern repeated, with one new and better piece of evidence:

- 23:30:47 hub `5-1` enumerates again; V4 back on `5-1.2` (device 3, serial `4F002800…`), H36 on `5-1.4` (device 4). Bus numbers moved again (`6-1` → `5-1`) — third different numbering in three boots.
- klippy started at uptime 13.9 s; the scanner loaded (`102 commands (CARTOGRAPHER v4 6.2.0 / )`).
- disconnect at 23:31:07, and this time the log shows **what the host was doing when the device vanished**:
  ```
  48636: b'Got error -1 in write: (19)No such device'
  48637: b'Got EOF when reading from device'
  ```
  A failed **write with ENODEV**, not just an EOF. The device disappears *during* the config write, which is a stronger statement than "the stream ended".
- The V4 did not re-enumerate; `5-1-port2` is `not attached`, `5-1-port4` `configured`, and `/dev/serial/by-id/` again lists only `…_470062…`.

So: three boots, three enumerations, three detaches at the same point, none of them recovering. §13.3 stands and is now the expected behaviour, not a one-off.

### 13.13 Two things found while preparing the run

**a) `Restart=always` + `RestartSec=10`, `NRestarts=15`.** That is the engine behind every "log churning" episode (§12.1, §13.6): when klippy dies, systemd restarts it 10 s later, forever. It also means stopping the unit (not just letting it fail) is the only way to keep a window open — which is what §13.6 did and §13.14 now does deliberately.

**b) Two klippy processes ran concurrently at the 23:30 boot.** The log contains two `Start printer at` records 0.1 s apart in *uptime* (13.9 s and 14.0 s — uptime is monotonic, unlike the wall clock here), and a torn line where one process's config dump is fused with the other's banner:

```
45280: 	(printer.extruder.temperature >= priStarting Klippy...
```

while `systemd` logged **one** `Started klipper.service` at 23:30:48. Two processes writing one log is not my doing and not new, but it is a confound for a discriminating run: two hosts streaming config to the same MCU could corrupt the board's input by themselves. It is **not** the root cause — the crash also reproduced on the 23:10:56 boot, which had a single start — but I will not spend the operator's only window on a possibly-doubled host. Hence §13.14 disables auto-start and issues exactly one start, counting processes at the moment of connect.

Also recorded for anyone reading timestamps: this CB1 has no RTC, and `uptime -s` reports 23:34:12 against a journal boot at 23:30:47 — the wall clock steps by minutes after boot. **Order events by `uptime`, not by wall time.**

### 13.14 The discriminating run, armed (nothing running)

Stage 1 is **applied and verified**, and the box is in the one state where the next power-cycle cannot be wasted:

| Item | Value |
|---|---|
| `printer.cfg` | `6bc09714614cdab08b67d25f986448bec73cd7c618c2c8ac3a0b60bb9936de1f`, 18134 B — `[adxl345]` now `cs_pin: extruder_mcu:PA4` + `spi_software_{sclk,mosi,miso}_pin: extruder_mcu:PA5/PA7/PA6`; **4 active H36 lines, 0 active scanner lines** |
| backup | `printer.cfg.pre-bisect-20261206-233801` = the original `a178fc22…` / 17979 B |
| `cartographer.cfg` | untouched, `28165f57…` / 4021 B |
| klipper | **inactive and disabled** (`systemctl disable klipper`), 0 klippy processes — nothing can auto-start and either re-kill the board or double up |
| log | frozen at 1495659 B, delta 0 over 6 s |
| board | V4 absent (`5-1-port2 not attached`); a power-cycle is required |

Why this shape: on the last boot klippy auto-started 6 s after the CB1 came up and the board was dead 14 s after that — any human race loses. Pre-staging stage 1 and disabling auto-start removes both the race and the double-start, and the board is perfectly stable while no host talks to it.

**Run order when the operator says the board is back (I execute all of it):**

1. `ls /dev/serial/by-id/` must show `…_4F002800…`; if not, stop and report — no power, no guess.
2. `pgrep -c -f klippy.py` must be 0.
3. `systemctl start klipper`, then immediately `pgrep -c -f klippy.py` **must be 1** (if 2, the run is void and I stop it).
4. Read: `Loaded MCU 'scanner' 102 commands` then either `Ready` (stage 1 clean ⇒ the scanner SPI/accelerometer config is what kills the board) or the same `No such device`/`EOF` (⇒ the base config transfer kills it, firmware-build mismatch moves to #1).
5. `systemctl stop klipper`, restore with the backup, re-enable the service (`systemctl enable klipper`), refresh `Live Printer/`, record both hashes.

Both outcomes are recorded as text in the handoff before anything is restored, so the evidence survives a later mistake.

### 13.15 The official flasher and the docs (item 2, what they SAY)

| Fact | Where |
|---|---|
| The flasher in this repo is **hardwired to v2-v3**: `base_path = os.path.join(self.dir_path, "firmware/v2-v3/")` — it cannot address a v4 at all, so the software used for the V4 DFU flash was **not this tool** (or not this version of it) | `scripts/firmware.py:1144` |
| It sources firmware by **downloading a tarball** of `Cartographer3D/cartographer-klipper` at a branch — i.e. **prebuilt images**, never a build from source | `scripts/firmware.py:2114` |
| `scripts/README.md` documents "Firmware Flasher Script v0.0.1": `-b/--branch`, `-a/--all`, flash modes CAN/USB/DFU, Katapult. **No** word about building from source, crystal/clock requirements, or matching the host Klipper version | `scripts/README.md` (133 lines) |
| No v4 firmware on **any** fetched ref (`origin/master`, `develop`, `beta`, five feature branches); `6.2.0` and `cartographer-firmware` → 0 hits; `firmware/` holds only `v1` and `v2-v3` | `git ls-tree` across refs |
| Clone freshness: last fetched `origin/master` is `d8fbed7`, dated **2026-03-19** — nine months before today. I did **not** fetch; upstream may be newer | `git log -1` |

So, factually: the on-box material answers none of the questions about v4 — not USB-vs-CAN build differences, not whether a USB image must be built from matching source, not crystal/PLL requirements. It documents **prebuilt-image selection for v2-v3** and defers everything v4 to docs.cartographer3d.com. Combined with §13.11 (no minimum-version gate in the driver), the tree can neither confirm nor exclude a firmware/driver mismatch.

One observation that constrains the "wrong crystal/clock" branch of that hypothesis: the scanner **enumerates, completes identify and streams its config dump** (`BUS_PINS_spi1=PA6,PA7,PA5`, `BUS_PINS_spi1a`, `spi2`, `spi3`, `spi3a`, `ADC_MAX=4095`, `RESERVE_PINS_USB=PA11,PA12`), which requires a correctly clocked USB peripheral. A crystal/PLL error severe enough to matter would prevent enumeration. The SPI bus the host asks for is one the firmware itself advertises. That does not clear the firmware build — it narrows which part of it can be at fault.

**And the gate stays shut:** a V4 reflash is not authorised and not mine to call. If the run comes back "still drops", the conclusion "firmware-build mismatch → reflash the correct USB image" goes to the Orchestrator as a *board-flash gate* requiring the operator's explicit go. I will not touch `firmware/`, the DFSDM/DFU path, or `1d50:606f`.

---

## 14. BISECT RESULT: stage 1 is clean — the scanner's SPI/accelerometer config is what kills the V4

### 14.1 How the run was made valid

The operator power-cycled at **23:44:00** (new boot; V4 back on `5-1.2` device 3, H36 `5-1.4` device 4 — bus numbering changed for the fourth time, serial-only attribution again). Because klipper was **disabled** from §13.14, nothing auto-started: the log was still untouched from 23:31:07 when I looked, so the window was intact rather than consumed 14 s after power-on.

Gate before start (fail-closed, passed): `/dev/serial/by-id/` contained **both** `…_4F002800…` and `…_470062…`; `pgrep -c -f klippy.py` = 0; `printer.cfg` hash = `6bc0971…` (stage 1). Then **one** `systemctl start klipper`, and the process count was verified as 1 immediately after — not the doubled host of §13.13.

### 14.2 Result: SURVIVES

```
Loaded MCU 'scanner' 102 commands (CARTOGRAPHER v4 6.2.0 / )
Sending MCU 'scanner' printer configuration...
Configured MCU 'scanner' (1024 moves)
```

and then, from the scanner's own stats at ~122 s uptime:

```
scanner: mcu_awake=0.022 ... bytes_write=1185 bytes_read=15284
         send_seq=173 receive_seq=173 freq=169999512 ...
```

- Moonraker `/printer/info` → `"state":"ready"`; `Printer is ready`.
- **No** `No such device`, **no** `Got EOF`, **no** kernel USB event after the 23:44:09 enumeration; `5-1-port2` stayed `configured` for the whole run.
- `NRestarts=0` for the session — no crash, so no systemd restart.
- The session's own config dump proves stage 1 was in force while it ran: `[adxl345] cs_pin = extruder_mcu:PA4`, `spi_software_{sclk,mosi,miso}_pin = PA5/PA7/PA6`, `[resonance_tester] accel_chip = adxl345`.
- The H36 software-SPI path worked, so no unrelated failure crept in and the isolation is clean (precedent: `printer-20261202_231020.cfg` carries the same block active).
- **Stability re-checked ~8 min in (23:53:33, session from 23:45:45):** live Moonraker round-trip returns `webhooks: {"state":"ready","state_message":"Printer is ready"}` at `eventtime 544.8`, 1 process (PID 1546, state S, ~1.5 % CPU), `NRestarts=0`, and **zero** `No such device` / `Got EOF` / disconnect lines anywhere in the session. Both by-id nodes still present, `5-1-port2 configured`, both hashes unchanged. Note for anyone reading the log: `Stats` lines stop after startup because the printer is idle, but the log keeps growing on the driver's `network_status refresh` lines — that is idleness, not a hang.

### 14.3 What that means — and what it does not

**Facts.** With `cs_pin: scanner:PA3` + `spi_bus: spi1` present, the board left USB at the scanner config send in **3 of 3** boots, twice with `No such device` mid-write, and never re-enumerated. With those two lines absent — same board, same firmware, same host, same daemon, same everything else — it reached `ready` and stayed enumerated.

**Inference.** The trigger is the scanner-MCU SPI/accelerometer config, i.e. exactly the three commands `[adxl345]` contributes (`config_spi`, `config_adxl345`, `query_adxl345 … rest_ticks=0`). Two earlier hypotheses are now **excluded**: "the firmware cannot accept any config" (the base transfer is fine) and "wrong crystal/clock" (it enumerates, streams its dump, and clocks at `169999512`).

**Not claimed.** *Which* of the three commands faults, and why. That would need a second lever and another power-cycle, and §14.6 explains why I am not asking for one yet.

This is precisely the branch the plan called "bisect clean ⇒ the scanner onboard accelerometer config is the fault on this board/firmware combo".

### 14.4 Drafted rpcyan586 repro — ARCHIVED EVIDENCE, NOT FOR POSTING

> **STATUS: never to be posted.** The operator decided (recorded in §14.8) that this stays internal: the
> Cartographer setup is live-printer-only and other users of the repo run eddy or loadcell, so there is
> no upstream issue and no message to rpcyan586. It is kept as the record of what was found and how it
> was isolated. Do not "offer" it later unless the operator reopens the question. The DFU-disclosure
> paragraph below is moot and its directive is noted-and-void.

Original draft, for the record:

> **Cartographer v4 (firmware 6.2.0) drops off USB when the scanner's `[adxl345]` config is applied — reproduced 3/3**
>
> Environment: Sovol Zero, BTT CB1 host (Armbian), klippy `v0.14.0-7-ge6c3e65f`, cartographer-klipper `v1.2.5` (`d8fbed7`). Scanner MCU: `CARTOGRAPHER v4 6.2.0`, 102 commands, serial `4F0028001850303655333520`, on a USB hub port (no CAN involved). Second device on the same hub is the toolhead MCU, so identification is by `/dev/serial/by-id`, not by USB position.
>
> Config is the one `scripts/setup.py:481-486` generates, unmodified:
> ```
> [adxl345]
> cs_pin: scanner:PA3
> spi_bus: spi1
> [resonance_tester]
> accel_chip: adxl345
> ```
>
> Symptom, at every klippy start, immediately after the scanner has identified successfully:
> ```
> Loaded MCU 'scanner' 102 commands (CARTOGRAPHER v4 6.2.0 / )
> Sending MCU 'scanner' printer configuration...
> b'Got error -1 in write: (19)No such device'
> b'Got EOF when reading from device'
> ```
> The kernel logs `usb 5-1.2: USB disconnect, device number 3`, and the device **never re-enumerates** — a per-port power cycle does nothing; only removing power from the board brings it back. `over_current_count=0`. It is not a cable (the other board on the same hub is unaffected across the event).
>
> Isolation: with the two lines above removed and `[adxl345]` moved to the toolhead MCU instead (`cs_pin: extruder_mcu:PA4` + software SPI), the **same board on the same firmware** reaches `ready` — `Configured MCU 'scanner' (1024 moves)`, scanner counters advancing, zero disconnects. So the base scanner config transfer is fine and only the SPI/accelerometer part is fatal. Reaching `Sending MCU 'scanner' printer configuration...` also proves the firmware advertises `config_spi`, `config_adxl345` and `query_adxl345`, i.e. this is not an unsupported-command error.
>
> Note the scanner advertises `BUS_PINS_spi1=PA6,PA7,PA5` in its own config dump, so the bus the host requests is one the firmware claims to support.
>
> Questions: (1) is `[adxl345]` still the correct section for a v4, or should it be `[lis2dw]` (both appear in `setup.py`'s header list)? (2) is there a known-fatal interaction between `config_adxl345`/`query_adxl345` and v4 firmware 6.2.0? (3) what firmware version does `v1.2.5` expect on a v4 — is 6.2.0 matched, newer, or mismatched?
>
> Disclosure, possibly relevant to (2)/(3): this board's firmware is **not** stock as shipped — it was flashed to CAN and then reflashed back to USB via DFU with the official flashing tooling. Say the word and I will drop that paragraph before it goes anywhere.

### 14.5 State left on the box

| Item | Value |
|---|---|
| `printer.cfg` | `6bc09714614cdab08b67d25f986448bec73cd7c618c2c8ac3a0b60bb9936de1f`, 18134 B — **stage 1, live** |
| backup | `printer.cfg.pre-bisect-20261206-233801` = `a178fc22…` / 17979 B — the production, crashing variant |
| `cartographer.cfg` | untouched, `28165f57…` / 4021 B |
| klipper | re-enabled and running, `state: ready`, 1 process |
| V4 | enumerated, `5-1.2` `configured`, `…_4F002800…` present |
| `Live Printer/` | **kept as the pre-test truth, per D-20261206g.** I had refreshed it to the staged variant before that decision landed; it is now re-pointed to variant **A**: `config/printer.cfg` = `a178fc22…` / 17979 B, `manifest.tsv` updated to match (and de-duplicated back to 17 rows), README carries both variants and states that the staged variant is live on the box but deliberately not snapshotted |

Per your instruction the config stays in the working bisect state: it is the only configuration this V4 firmware will boot with, and restoring the production file would just reproduce three more crashes.

### 14.6 Why I am not asking for a second power-cycle yet

Remaining candidate levers, cheapest first, all needing a fresh cycle because the first one kills the board:

1. **`config_spi` alone** — keep `[adxl345]` on the scanner but change only `spi_bus: spi1` to a different advertised bus (e.g. `spi2`/`spi3`), or drop to software SPI on scanner pins. Separates "SPI bus init faults" from "accelerometer command faults". This is the single most informative next lever.
2. **`config_adxl345` + `query_adxl345` only** — an intentional host-side probe is not possible without a driver change, so this needs a throwaway `[adxl345]` on a *dummy* bus, which is more invasive than lever 1.

My recommendation: run lever 1 **only if** the author asks for the extra discrimination, because the repro is already actionable ("upstream's own config crashes the board, removing it fixes it"). Spending an operator cycle should buy information the author actually wants.

### 14.7 Residual risk

- The clean case is n=1 against n=3 for the failure. Everything else was held constant (same board, firmware, host, service), but it is one run.
- The scanner shows `bytes_retransmit=9`; mild, not investigated, and it did not correlate with a failure.
- `[adxl345]` now points at the H36, so `SHAPER_CALIBRATE` would measure the toolhead, **not** the cartographer the order asked for. Recorded, not worked around.
- The double-start anomaly (§13.13) did not recur here (1 process, `NRestarts=0`), but remains unexplained.
- Pre-existing and untouched: main MCU firmware `v0.13.0-579` against host `v0.14.0-7`.
- Still owed to the operator, unchanged: `CARTOGRAPHER_CALIBRATE` → `G28 Z` → fresh bed mesh → `SHAPER_CALIBRATE`. None run by me; the first cannot usefully happen while the accel config is the thing under suspicion.

### 14.8 Operator decisions — the thread is finalised, facts only

All four answered by the lead from the operator. Nothing here is my inference; where a statement came from the operator it is marked as his.

| # | Decision |
|---|---|
| 1 | **No post, anywhere.** §14.4 stays internal and is archived evidence, not a pending action. His rationale: the Cartographer setup is live-printer-only, while other users of the repo run eddy or loadcell, so an upstream issue or an rpcyan586 message has no audience. Not to be "offered" later either unless he reopens it. |
| 2 | **DFU-disclosure paragraph: moot, directive noted-and-void.** With no post there is nothing to include or strike. |
| 3 | **Q1 answered — which flasher, and the leading root cause is now a bad final flash.** He used the **official Cartographer firmware flasher**, following **docs.cartographer3d.com**, specifically the *v4-switching-from-usb-to-can* and *switching-protocols* pages (URLs as he gave them; I did not fetch them). In his words, "possible something went awry when flashing." So on the current evidence — the scanner runs, identifies, and accepts its base config, but faults on the SPI/accelerometer path only (§14.2) — an **incomplete or faulty final DFU flash** is the leading root cause of that specific fault. This is consistent with, not proof of, §14.3: an image that is one write away from complete would explain a device that is healthy everywhere the flash landed and fatal where it did not. |
| 4 | **Q2 closed — the double-start is explained.** He clicked **RESTART** in the UI mid-boot at 23:30, which is exactly the second process. No mystery starter exists, and §13.13's anomaly is retired. |

**Permanent bench rule (goes in IMPLEMENTATION_REPORT too):** *no UI RESTART — Mainsail/Fluidd/Moonraker — while the machine is booting, and none during a controlled test.* It bypasses `systemctl disable`, produces a second klippy racing the first for the same MCU, and it is what produced the 23:30 double-start. On this box that is not cosmetic: two hosts streaming config to one scanner MCU is the one condition we never want during a firmware investigation.

**What this leaves open:** exactly one question, held by the lead — re-flash the V4 USB firmware with the official tool as the candidate cure, go or no-go.

- **No-go** ⇒ stage 1 (§14.5) becomes the accepted permanent state; the `config_spi` lever (§14.6) is retired unspent, and this thread closes with the accel path documented as a known limitation of this board's current flash.
- **Go** ⇒ my role is **guide-and-verify only**. He performs the physical DFU entry and runs the official flasher from his Windows side; I verify on the CB1 before and after (by-id serial present, then the firmware version string at the next boot) and then re-run the staged scanner-accelerometer test in one guarded window. I flash nothing. The only permissible target is the V4's own DFU identity; nothing else on any bus, and `1d50:606f` is never in scope.

