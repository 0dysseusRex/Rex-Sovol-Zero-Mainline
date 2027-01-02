# Calibration

> **Path A (this page):** printers **with** a bed load cell — fine Z offset via nozzle touch.  
> **Path B (no load cell):** → **[Eddy-Only Configuration](Eddy-Only-Configuration)** — eddy tap cal and mesh only.

Mainline eddy probing has a **bootstrap problem**: `G28 Z` needs calibration data, but calibration needs Z moves. The Rex **load cell path** uses the bed sensor for one-time bootstrap and per-print fine Z; eddy handles everyday homing and mesh.

Full reference: [Rex CALIBRATION.md](https://github.com/0dysseusRex/Rex-Sovol-Zero-Mainline/blob/master/docs/CALIBRATION.md)

Official eddy docs: [klipper3d.org — Eddy Probe](https://www.klipper3d.org/Eddy_Probe.html)

---

## Calibration order — Path A with load cell (do not skip steps)

```
1. EDDY_CALIBRATE_PREP              (load cell bootstrap — once)
2. LDC_CALIBRATE_DRIVE_CURRENT      (once per machine)
3. Eddy height map                  (Option A: paper test, or Option B: load cell — see Step 3)
4. G28 verify                       (eddy homing works)
5. AXIS_TWIST_COMPENSATION_CALIBRATE (X then Y)
6. Load cell z_offset tune          (first print baby-step)
7. PID / input shaper               (normal Klipper tuning)
```

Run from **Mainsail console** unless using display menus (Prepare → Calibration).

---

## Step 1 — Bootstrap Z with load cell

Requires bed load cell hardware (PD9/PD10). **No load cell?** Use `SET_KINEMATIC_POSITION` bootstrap on the [Eddy-Only](Eddy-Only-Configuration#step-1--bootstrap-z-no-load-cell) page instead of this step.

```
EDDY_CALIBRATE_PREP
```

**What it does:**
1. Homes XY  
2. Moves to the **load cell location (X25 Y20)** — not bed center  
3. Sets virtual Z with `SET_KINEMATIC_POSITION Z=25` so the load cell has enough downward travel (override with `SYNC_Z=30` if the nozzle starts very high)  
4. `GET_PRESSURE_TARE` + `RUN_PROBE_PRESSURE` — nozzle touches bed gently  
5. Aborts if touch Z > 1 mm (no real contact)  
6. Sets kinematic Z from touch result  
7. Lifts to Z=5 for eddy calibration  

**Why:** Mainline Klipper won't Z-move until it believes Z is valid — load cell touch establishes that without eddy cal data. The load cell only triggers near **X25 Y20**; probing at bed center (76.2, 76.2) will fail or crash.

**Display menu:** Prepare → Calibration → **Eddy Cal Prep**

---

## Step 2 — LDC drive current (once)

Heat bed to your typical print temperature first (eddy readings drift with temperature).

```
G0 X76.2 Y76.2 Z20
LDC_CALIBRATE_DRIVE_CURRENT CHIP=eddy
SAVE_CONFIG
```

**Why:** The LDC1612 eddy chip needs correct drive current for reliable triggering.

**Important:** Do **not** hardcode `reg_drive_current` in `sovol_eddy.cfg` — let `SAVE_CONFIG` own it.

If `reg_drive_current: 15` causes `RAW_RANGE` errors during homing, recalibrate at **16** ([zero-config note](https://github.com/asnajder/zero-config#finishing-up)):

```
G28 X Y
G90
G0 X96 Y76.2 F6000
SET_KINEMATIC_POSITION Z=20
PROBE_EDDY_CURRENT_CALIBRATE CHIP=eddy
```

Do **not** home Z between changing drive current and recalibrating — crash risk. `G28 X Y` is fine.

---

## Step 3 — Eddy height calibration

Choose **one** method. Both write the same `[probe_eddy_current eddy]` `calibrate` table to `SAVE_CONFIG`.

### Option A — Paper test (stock mainline)

```
PROBE_EDDY_CURRENT_CALIBRATE CHIP=eddy
```

Follow prompts — use **small** steps:

```
TESTZ Z=-0.1
TESTZ Z=-0.1
...
ACCEPT
SAVE_CONFIG
```

**Why small steps?** `-1` mm jumps can drive nozzle into bed.

Calibrate at the **bed temperature you print at** (e.g. 90°C for ASA).

### Option B — Load cell reference (experimental, no paper)

Requires `eddy_loadcell_calibrate.py` from `install-probe-pressure.sh` (installed automatically with the Rex load cell extras).

After Step 1 and Step 2:

```
EDDY_CALIBRATE_LOADCELL
SAVE_CONFIG
```

Or with explicit options:

```
PROBE_EDDY_CURRENT_CALIBRATE_LOADCELL BED_TEMP=80 NOZZLE_TEMP=150 LC_SAMPLES=7
SAVE_CONFIG
```

**What it does:**
- Heats bed to 80°C and nozzle to **150°C** (same as print-start load cell touch)  
- Takes **5–9** load cell touches at **X25 Y20** (spread must stay within tolerance)  
- Builds the eddy frequency map (~100 samples across 40 µm Z steps)  
- Prompts `SAVE_CONFIG` when done  

**Tips:** Clean the nozzle first — filament residue affects touch height. Tighten `LC_TOLERANCE=0.03` if spread is high.

**Display menu:** Prepare → Calibration → **Eddy Cal (Load Cell)**

**After calibration:** If Klipper warns `Should set 'max_sensor_hz' to at least …`, raise `max_sensor_hz` in `sovol_eddy.cfg` above the peak frequency in your saved `calibrate` table (Rex default: **6500000**), then `FIRMWARE_RESTART`.

---

## Step 4 — Verify homing

```
G28
```

Expected:
- XY home to endstops  
- Z homes **without nozzle touching bed** (eddy senses bed inductively)  

If Z only homes XY:
- Eddy not calibrated — repeat Step 3 + `SAVE_CONFIG`  
- Check `G28` macro blocks Z until `calibrate` exists in SAVE_CONFIG  

```
G28 X Y
G28 Z
```

---

## Step 5 — Axis twist compensation

Corrects height difference between **eddy probe position** and **nozzle position** as head moves in X/Y.

**Constraint:** Load cell is under **~X25 Y20** — nozzle touches during cal must stay near that point.

```
G28
AXIS_TWIST_COMPENSATION_CALIBRATE
SAVE_CONFIG

G28
AXIS_TWIST_COMPENSATION_CALIBRATE AXIS=Y
SAVE_CONFIG
```

**Display menu:** Prepare → Calibration → **Axis Twist Cal**

Default: **4 points** per axis (Rex wrapper). Override: `SAMPLE_COUNT=5`

---

## Step 6 — Load cell Z offset (first layer)

Every print, `PRINT_START` runs, with the slicer's first-layer temperature:

```
SET_GCODE_OFFSET Z=0
BED_LOADCELL_Z_OFFSET TEMP={hotend}
G28 Z
```

Manual test:
```
G28 X Y
BED_LOADCELL_Z_OFFSET
G28 Z
```

**Nozzle growth:** the touch is at 150°C and the first layer prints hotter, with a longer nozzle. The offset adds that growth for the first-layer temperature: about +0.08 mm at 223°C, +0.14 at 271°C (280 on Sovol's table), farther from the bed. `z_offset` is your squish for a first layer at `z_offset_tuned_at`, and the console line after the touch shows every part. See [CALIBRATION.md](https://github.com/0dysseusRex/Rex-Sovol-Zero-Mainline/blob/master/docs/CALIBRATION.md#load-cell-z-offset-tuning) for the rate and how to change it.

**Tuning squish:** After a test print at any first-layer temperature, if the first layer is too close, note the baby-step correction (e.g. +0.020 mm) and add it to `z_offset` in `probe_pressure.cfg`:

```ini
[probe_pressure]
z_offset: 0.020
```

**Updating from a fixed squish:** nothing to re-tune. The first print after the update saves its first-layer temperature as `z_offset_tuned_at` (once, never rewritten), so it prints as before and other temperatures are corrected from it. Tuned for another material? `SAVE_VARIABLE VARIABLE=z_offset_tuned_at VALUE=<its first-layer temperature>`.

Or save via display: **Tune → Save Z Offset Now** (`Z_OFFSET_APPLY_PROBE1` + `SAVE_CONFIG`).

**Display menu:** Prepare → Calibration → **Load Cell Z Touch**

---

## Step 7 — Load cell sanity check

```
GET_PRESSURE_TARE
QUERY_PROBE1
```

At rest, empty bed: should show **`open`**

If **`TRIGGERED`** at rest: wiring issue, bed loaded, or bad tare — fix before printing.

**Display menu:** Prepare → Calibration → **Test Load Cell**

---

## Step 8 — Standard Klipper tuning

After probing works:

```
PID_CALIBRATE HEATER=extruder TARGET=240
PID_CALIBRATE HEATER=heater_bed TARGET=60
SAVE_CONFIG

SHAPER_CALIBRATE
SAVE_CONFIG
```

Optional: skew correction, chamber PID (if using Rex chamber macros).

---

## Nozzle clean before probing

`PRINT_START` calls `CLEAN_NOZZLE`. Reduces false load cell triggers from plastic blobs. The active macro in `Macro.cfg` uses the **brass brush and the stock silicone wiper**: heat to 250°C, brush at `X-9.5` while cooling toward 160°C, wipe on the silicone at 130°C; `PRINT_START` then heats to 150°C for the touch. It assumes the [Sovol Zero brass brush](https://makerworld.com/en/models/2225406-sovol-zero-brass-brush) is installed on the left side of the bed.

**Silicone wiper only (no brass brush):** use the commented `CLEAN_NOZZLE_OEM` block instead (200°C wipe, then `NOZZLE_BED_COOLDOWN TEMP=100` to come down below the 150°C touch). Comment out the active `CLEAN_NOZZLE`, uncomment `CLEAN_NOZZLE_OEM` and rename it to `CLEAN_NOZZLE` (see repo README).

**Display menu:** Prepare → Calibration → **Clean Nozzle**

---

## First print checklist

- [ ] `G28` works (eddy Z, no crash)  
- [ ] `BED_MESH_CALIBRATE` completes in `PRINT_START`  
- [ ] Load cell touch repeatability ±0.02–0.05 mm at X25 Y20  
- [ ] Slicer uses short `START_PRINT` g-code only  
- [ ] `z_offset` tuned from first print baby-steps  

---

## Next step

Use the knob screen for day-to-day tasks → **[UC1701 Display and Menus](UC1701-Display-and-Menus)**

Problems? → **[Troubleshooting](Troubleshooting)**

Happy printing? Star [Rex-Sovol-Zero-Mainline](https://github.com/0dysseusRex/Rex-Sovol-Zero-Mainline) and consider [ko-fi.com/0dysseusrex](https://ko-fi.com/0dysseusrex)
