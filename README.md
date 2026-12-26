# Rex-Sovol-Zero-Mainline

**New to mainline Klipper?** See the full migration wiki: **[OEM → Mainline Klipper on the Sovol Zero](https://github.com/0dysseusRex/Rex-Sovol-Zero-Mainline/wiki)** — SSH, ST-LINK, Armbian, MCU flashing, and calibration.

**Probing paths:** The default Rex config uses **eddy + bed load cell** for fine Z offset. Printers **without** a load cell should follow the wiki’s **[Eddy-Only Configuration](https://github.com/0dysseusRex/Rex-Sovol-Zero-Mainline/wiki/Eddy-Only-Configuration)** page.

If your **Sovol Zero** is already on mainline Klipper, this repo provides the config and Python modules to use the stock probing hardware properly.

## Support

If this config helped you, consider buying me a coffee:

**[ko-fi.com/0dysseusrex](https://ko-fi.com/0dysseusrex)**

---

Working Klipper configuration and addons for the **Sovol Zero** on **mainline Klipper** (~v0.13.0), using:

- **`probe_eddy_current`** — toolhead eddy probe for Z homing, mesh, and scanning
- **`probe_pressure`** — bed load cell (PD9 tare / PD10 trigger) for nozzle-touch Z offset
- **`axis_twist_pressure`** — axis twist calibration using eddy probe + load cell (replaces paper test)

This replaces Sovol stock `[z_offset_calibration]` with mainline `probe_eddy_current` + `probe_pressure`.

## Architecture

```
G28 X Y  →  G28 Z (eddy, non-contact)  →  … print start …  →  load cell touch  →  G28 Z  →  mesh
```

**G28 never uses the load cell.** With `[stepper_z] endstop_pin: probe:z_virtual_endstop`, all `G28 Z` moves stop on the eddy probe (same idea as Cartographer scan homing). The nozzle only touches the bed during:

- `BED_LOADCELL_Z_OFFSET` in `PRINT_START` (fine Z0 at 150°C after nozzle wipe, plus the nozzle's growth to the first-layer temperature)
- `EDDY_CALIBRATE_PREP` (first-time eddy bootstrap)
- `AXIS_TWIST_COMPENSATION_CALIBRATE` (calibration)

| Role | Hardware | Klipper module |
|---|---|---|
| Coarse Z homing | LDC1612 eddy on toolhead | `[probe_eddy_current eddy]` → `stepper_z` virtual endstop |
| Fine Z offset | Bed strain gauge via external HX711 board | `[probe_pressure]` on PD10, tare on PD9 |
| Mesh / scan | Eddy probe | `BED_MESH_CALIBRATE`, `PROBE METHOD=scan` |
| Axis twist compensation | Eddy at probe offset + load cell nozzle touch | `[axis_twist_compensation]` + `[axis_twist_pressure]` |

### Axis twist compensation

Axis twist corrects the Z difference between where the **eddy probe** reads the bed and where the **nozzle** actually touches, as you move in X and Y.

| Calibration step | Sensor |
|---|---|
| Probe-side height (at eddy offset) | Eddy (`probe.run_single_probe`) |
| Nozzle-side height (at bed point) | Load cell (`RUN_PROBE_PRESSURE`) |

Both **X** and **Y** axes are supported. Calibrate each axis separately; results are stored as `z_compensations` (X) and `zy_compensations` (Y) in `SAVE_CONFIG`. After calibration, compensation is applied automatically to eddy probe results and load cell touches.

```
G28
AXIS_TWIST_COMPENSATION_CALIBRATE          ; X axis — 4 points (12, ~25, ~37, 50 at Y=20)
SAVE_CONFIG

G28
AXIS_TWIST_COMPENSATION_CALIBRATE AXIS=Y   ; Y axis — 4 points (12, 24, 36, 48 at X=25)
SAVE_CONFIG
```

Default is **4 evenly-spaced points** per axis (macro wrapper). Override with `SAMPLE_COUNT=5` if needed. Points stay within the load-cell zone; extending the range to keep the old 3-point spacing would put the extra point too far from the sensor.

Cal sweep ranges are in `probe_pressure.cfg`. They are **limited to the bed load cell location (~X25 Y20)** — nozzle touches must stay near the sensor. Eddy probe steps still run at the full probe-offset positions along each sweep; twist values extrapolate outside the cal range during mesh and print.

Default sweeps: X 12–50 mm at Y=20; Y 12–48 mm at X=25.

## Repository layout

```
config/
  printer.cfg          Merge template — NOT a full config (see below)
  Macro.cfg            Merge template — G28, PRINT_START (pause/cancel in pause_cancel_macros.cfg)
  Rex_Macros.cfg       Chamber preheat + maintenance macros
  display_macros.cfg   UC1701 shutdown, calibration, network, chamber LED menus (see [wiki: Display and Menus](docs/wiki/UC1701-Display-and-Menus.md))
  sovol_eddy.cfg       Eddy probe, bed mesh, eddy helper macros
  probe_pressure.cfg   Load cell probe, axis twist, BED_LOADCELL_Z_OFFSET
  line_purge.cfg       Adaptive line purge (optional; see Extras)

klipper/extras/
  probe_pressure.py         Sovol bed load cell module (required)
  axis_twist_pressure.py    Load cell nozzle touch for axis twist cal (required)
  chamber_preheat.py        M191 waits on the nozzle (optional; see Extras)

slicer/
  Sovol-OrcaSlicer-start.gcode
  Sovol-OrcaSlicer-end.gcode

docs/
  INSTALL.md
  CALIBRATION.md

scripts/
  install-probe-pressure.sh
  install-chamber-preheat.sh
```

## Config files you must merge yourself

`config/printer.cfg` and `config/Macro.cfg` are **not** complete drop-in configs. They are annotated templates showing only the eddy + load cell changes. Merge them into your existing mainline setup:

- **Keep** your CAN UUIDs, stepper/heater/fan sections, display, Moonraker includes, and `SAVE_CONFIG` block
- **Add** the includes and Z-homing changes from `printer.cfg`
- **Merge** the macros from `Macro.cfg` (or include the file and resolve duplicates)

See [docs/INSTALL.md](docs/INSTALL.md) for step-by-step merge instructions.

## Quick install

```bash
git clone https://github.com/0dysseusRex/Rex-Sovol-Zero-Mainline.git
cd Rex-Sovol-Zero-Mainline
```

1. Install Klipper extras into your Klipper tree (copies `probe_pressure.py` and `axis_twist_pressure.py`):
   ```bash
   ./scripts/install-probe-pressure.sh ~/klipper
   ```

2. Copy the **required** config snippets into `~/printer_data/config/`:
   ```bash
   cp config/sovol_eddy.cfg config/probe_pressure.cfg ~/printer_data/config/
   ```

3. **Merge** `config/printer.cfg` into your existing `printer.cfg` (includes, `[stepper_z]` endstop, `[safe_z_home]`, `[force_move]`). Do not overwrite your whole file.

4. **Merge** `config/Macro.cfg` into your macros (`G28`, `PRINT_START` at minimum) and add `[include pause_cancel_macros.cfg]` after it.

5. Restart Klipper and follow [docs/CALIBRATION.md](docs/CALIBRATION.md).

See also [docs/KLIPPER_UPDATES.md](docs/KLIPPER_UPDATES.md) for keeping Klipper update-safe.

## Klipper shows "dirty" — that's OK

After installing `probe_pressure.py` and `axis_twist_pressure.py`, Moonraker and Klipper may report the repo as **dirty** (e.g. `v0.13.0-708-g7046bd00-dirty`) because those files are **untracked** in the upstream Klipper tree.

This is **normal and expected**. It does **not** block `git pull` or cause update problems, as long as you have **no modified tracked files** (don't patch `bed_mesh.py`, `src/Makefile`, etc.).

Untracked extras = fine. Modified upstream files = update headaches.

## Machine-specific values

These **must be calibrated per printer** and live in the `SAVE_CONFIG` block of `printer.cfg`:

- `[probe_eddy_current eddy]` → `reg_drive_current`, `calibrate`
- `[axis_twist_compensation]` → `z_compensations`, `zy_compensations` (after axis twist cal)
- `[bed_mesh]` mesh points
- `[input_shaper]`, PID, skew, etc.

**Do not copy another machine's `SAVE_CONFIG` block verbatim.**

Also update CAN UUIDs in `printer.cfg` for your MCUs:

```ini
[mcu]
canbus_uuid: <your main mcu>

[mcu extruder_mcu]
canbus_uuid: <your toolhead mcu>
```

## Tested environment

- Host: BigTreeTech CB1 (aarch64)
- Klipper: `v0.13.0-708-g7046bd00`
- MCUs: CAN (`mcu` + `extruder_mcu`)
- Eddy I2C: software I2C on `extruder_mcu:PB10/PB11`

## UC1701 display menus

[`config/display_macros.cfg`](config/display_macros.cfg) extends the stock UC1701 knob screen so the printer can be driven from the panel: the macros this repo adds get menu entries, and the status screen reports the chamber and filament. Include it after `Rex_Macros.cfg`:

```ini
[include Rex_Macros.cfg]
[include display_macros.cfg]
```

| Menu | What it adds |
|---|---|
| Status | Filament spool icon with `Yes`/`No` at the right of row 0, in place of the stock fan percentage, and chamber icon + temperature at the right of row 1, in place of the speed factor |
| Bottom line | The `M117` message when one is set, X/Y/Z while printing, the printer's IP address when `Show IP` is on, otherwise `Ready` |
| **Control** | `Front And Center` (`FRONT_AND_CENTER`) and `Clean Nozzle` (`CLEAN_NOZZLE`) |
| **Temperature** | `Chamber Preheat` (`START_CHAMBER_PREHEAT CHAMBER=50`) and `Stop Preheat` (`STOP_CHAMBER_PREHEAT`) |
| **Filament** | Load and unload, fast or slow, in 60 mm steps instead of the stock 50 mm |
| **Prepare → Calibration** | `Load Cell Z Touch` (`BED_LOADCELL_Z_OFFSET`), `Test Load Cell` (`PROBE_LOAD_CELL`), `Eddy Cal Prep` (`EDDY_CALIBRATE_PREP`), `Eddy Cal (Load Cell)` (`EDDY_CALIBRATE_LOADCELL`) and `Axis Twist Cal` (`AXIS_TWIST_COMPENSATION_CALIBRATE`) |
| **Tune** | `Current Z=` move field; `Save & Exit?` submenu with `Save Z Offset Now` (applies and saves the live Z offset) and `End Print + Save Z` (ends the print from the screen, saving the Z offset if flagged); `End-Save Z-offs` sets the flag |
| **Setup** | `Shutdown` (cools the hotend, then powers off the host), `Chamber LED` (`LED On`, `LED Off`, brightness) and `Network` |
| **Setup → Network** | `Show IP` toggle, ethernet and Wi-Fi addresses, SSID, Wi-Fi signal in dBm with a bar graph, and mDNS name |

- **`Show IP` is off by default.** The choice is stored in `~/variables.cfg` (`[save_variables]` in `printer.cfg`); the bottom line then shows the ethernet address, or the Wi-Fi address when ethernet is `N/A`.
- **Network and Wi-Fi entries need the `network_status` extra**: [`klipper/extras/network_status.py`](klipper/extras/network_status.py), installed by [`scripts/install-network-status.sh`](scripts/install-network-status.sh). It queries the host every 30 s; the `Network` menu and the IP line are hidden when the extra is absent and the rest of the menus work as before.
- **Screen colour** picked in Mainsail does not survive a restart. Set `initial_RED`, `initial_GREEN` and `initial_BLUE` (0.0–1.0) on `[neopixel Screen_Colour]` in `printer.cfg` to keep it.
- **Knob direction**: `menu_reverse_navigation: True` under `[display]` (swapping the encoder pins alone is not enough on the Zero).
- The stock **OctoPrint** submenu is hidden because Mainsail/Moonraker use `PAUSE`, `RESUME` and `CANCEL_PRINT`. A commented block at the end of the file restores the OctoPrint entries if you need them.

The full menu map, glyphs and troubleshooting are on the wiki: **[Display and Menus](docs/wiki/UC1701-Display-and-Menus.md)**.

## Extras

Optional quality-of-life additions included in this repo. Not required for eddy + load cell probing.

<details>
<summary>Nozzle cleaning: brass + silicone or silicone only</summary>

The active `CLEAN_NOZZLE` in [`config/Macro.cfg`](config/Macro.cfg) uses **both a
brass brush and the stock silicone wiper**. It assumes the brass brush hardware
is installed:

**[Sovol Zero brass brush — MakerWorld](https://makerworld.com/en/models/2225406-sovol-zero-brass-brush)**

This sequence heats to 250°C, brushes at `X-9.5` while cooling toward 160°C,
then waits for 130°C and finishes on the silicone wiper. Silicone cleaning
remains part of the active routine.

For a printer with **only the stock silicone wiper**, select the bundled
silicone-only alternative:

1. Open `config/Macro.cfg`.
2. Comment out the entire active `[gcode_macro CLEAN_NOZZLE]` block.
3. Uncomment the entire `[gcode_macro CLEAN_NOZZLE_OEM]` block, preserving its
   indentation, and rename its header to `[gcode_macro CLEAN_NOZZLE]`.
4. Keep exactly one active `CLEAN_NOZZLE` definition when merging into your
   configuration. `PRINT_START` and the display menu can keep calling that name.

The active sequence ends at 130°C over the wiper, and `PRINT_START` heats it to
150°C for the touch. The silicone-only alternative wipes at 200°C, so it still
ends with `NOZZLE_BED_COOLDOWN TEMP=100` (in `config/probe_pressure.cfg`) to come
down below 150°C before the touch.

</details>

<details>
<summary>Line purge &amp; slicer start g-code</summary>

### Line purge

Adaptive first-layer purge inspired by [pellcorp/creality](https://github.com/pellcorp/creality) (SimpleAF) and KAMP. Places a purge line near the print when the slicer emits `EXCLUDE_OBJECT` bounds.

1. Add to `printer.cfg`:
   ```ini
   [include line_purge.cfg]
   ```
2. Uncomment `LINE_PURGE` in your merged `PRINT_START` macro.
3. Enable **Exclude Objects** in Orca Slicer so Moonraker injects object bounds.

Runtime tuning:
```gcode
SETUP_LINE_PURGE PURGE_AMOUNT=40 FLOW_RATE=6 PURGE_MARGIN=25
LINE_PURGE PURGE=0    ; skip once
```

Defaults (`line_purge.cfg`): 25 mm margin from object bounds, 48 mm purge length, 6 mm³/s flow (the rate the earlier 12 actually delivered), fallback corner X15 Y15 when no object data.

Placement reserves the full purge length plus the 10 mm wipe within XY travel
limits, excluding negative machine coordinates used for nozzle cleaning. It
tries in front of the objects, then to their left, preserving the requested
margin. If neither fits, the macro reports an error before moving; reposition
the objects or reduce `PURGE_AMOUNT` / `PURGE_MARGIN`. With no usable object
polygons, the fixed fallback is clamped to fit the complete path, or rejected if
the X travel is too short. These checks do not account for skirts or brims that
are absent from object polygons. `PURGE_MARGIN=0` runs the line along the edge
of the object bounds; with a brim or skirt, keep the margin wider than both.

Offline regression checks (requires Jinja2):
`python -m unittest discover -s tests -v`.

### Slicer start / end g-code

Replace the long OEM Sovol block (M140/M190, double G28, manual purge lines, M104/M109) with:

**Start** — copy from `slicer/Sovol-OrcaSlicer-start.gcode`:
```gcode
M117
START_PRINT BED=[bed_temperature_initial_layer_single] HOTEND=[nozzle_temperature_initial_layer] CHAMBER=[chamber_temperature]
SET_PRINT_STATS_INFO TOTAL_LAYER=[total_layer_count]
G90
```

**End**:
```gcode
END_PRINT
```

`START_PRINT` is an alias for `PRINT_START`. The macro handles homing, bed/chamber heat, load-cell Z offset, eddy mesh, skew profile, and `LINE_PURGE`. Do not duplicate heat, home, or purge commands in the slicer.

If your slicer profile has no chamber variable, use `CHAMBER=0`.

**Upgrade notice: `CHAMBER` alone no longer waits.** Since
[PR #12](https://github.com/0dysseusRex/Rex-Sovol-Zero-Mainline/pull/12), `CHAMBER`
only sets the target and nothing else. A start script that passes `CHAMBER` on its
own used to wait for the chamber, target less the old `ch_wtol` tolerance. It now
goes straight on to probing and purging, without waiting and without a console
message. To wait again, pass `CHAMBER_MIN` with the minimum temperature to reach;
it needs the slicer variable described next, and therefore OrcaSlicer 2.4.1 or
later.

If your slicer has a minimal chamber temperature (`chamber_minimal_temperature`;
OrcaSlicer 2.4.1 and later, not Sovol's OrcaSlicer fork), add
`CHAMBER_MIN=[chamber_minimal_temperature]` to the `START_PRINT` line so the
print waits for it. A slicer without it stops on the unknown placeholder.
The filament's "Activate temperature control" can stay either way: ticked,
OrcaSlicer puts its own `M191` for the full chamber temperature ahead of
`START_PRINT`, and that one only sets the target (below).

#### Chamber target and wait temperature

`PRINT_START` maps `CHAMBER` to `M141` and `CHAMBER_MIN` to `M191`, from
[`config/chamber_macros.cfg`](config/chamber_macros.cfg). A positive
`CHAMBER_MIN` waits until the chamber reaches it, then a positive `CHAMBER`
becomes the controller's target without a wait. `CHAMBER=60 CHAMBER_MIN=45`
starts the print at 45°C and keeps controlling to 60°C; `CHAMBER=60` alone
sets the target and doesn't wait. The wait uses the rear chamber sensor and
has no timeout. Without a chamber heater only the bed warms the chamber, so
wait for a temperature your bed reaches.

In a print, `M191` waits only once `PRINT_START` has begun. `PRINT_START`
sets a latch held in RAM, and `END_PRINT` and `CANCEL_PRINT` clear it (an
error that stops a print runs `CANCEL_PRINT` through Mainsail's
`on_error_gcode`, and a restart clears it too). An `M191` before the latch,
which is where OrcaSlicer puts its own, sets the target like `M141` and says
so on the console. If the bed has no target yet, that runs `M141`'s
calculated bed-target fallback until `PRINT_START` sets the bed.

The direct commands distinguish control from waiting:

| Command | Behavior |
|---|---|
| `M141 S40` | Set the chamber control target to 40°C without waiting for it. |
| `M191 S40` | Set the target and wait for the chamber to reach 40°C. The exhaust is off for the wait, and control restarts when it ends. |
| `M191 R40` | Set the target and wait for 39-41°C, from above or below. |
| `M191 S40 TOL2` | Set the target and wait for at least 38°C, for this call only. |
| `M141 S0` | Turn chamber control off without a wait. |

`M191` uses traditional G-code parameter syntax: write `TOL2`, not `TOL=2`.
Earlier versions waited on `CHAMBER` less a saved tolerance (`ch_wtol`,
default 10°C), so `CHAMBER=40` waited for 30°C. `CHAMBER` no longer waits,
and `ch_wtol` is no longer read. These temperatures illustrate command
semantics, not material presets.

`PRINT_START … CHAMBER=0` issues `M141 S0`, so control left running by an
earlier job stops. Omitting `CHAMBER` skips the chamber commands and leaves
control as it was. `M141 S0` stops the chamber
controller/exhaust and an optional chamber heater; it does not turn off the bed
or hotend.

The exhaust controller runs every 60 s while chamber control is on. Once
nothing heats the chamber - the bed target is 0 and any chamber heater is
off, as after `END_PRINT` - it stops itself when the chamber falls 3°C below
its target. While the bed or chamber heater is on, it keeps running through
a dip such as an opened door. The fan and sensor sections it needs are listed
at the top of [`config/chamber_macros.cfg`](config/chamber_macros.cfg).

`M191` stirs while it waits. It runs the part fan at full if it was off, and
raises the hotend to 46°C if it was lower, so the heat-break fan runs. The part
fan goes back off after the wait. The hotend stays at 46°C until `PRINT_START`
heats it for cleaning. A bare `M141` doesn't stir. `M141`'s calculated
bed-target fallback runs only when the bed target is zero. Normal `PRINT_START` with a
positive `BED` value has already set and waited for that bed target before the
chamber commands, so this fallback does not boost the bed in that sequence.

#### Waiting on the nozzle (optional)

The rear chamber sensor sits beside `stepper_b` and reads high during a soak,
by more the longer it runs. With the `chamber_preheat.py` extra and
[`config/chamber_preheat.cfg`](config/chamber_preheat.cfg), `M191 S` waits on
the hotend thermistor instead. The hotend is off, the nozzle parks
mid-chamber at `park_z` (15 mm, in `_CH_SETTINGS`), homing first if needed,
and the part fan stirs, then goes back to its speed after the wait. The
heat-break fan stays off: it runs only while the hotend has a target or reads
above its `heater_temp` (45°C), and a heated nozzle can't read the air. The
nozzle counts as the chamber once its own trend has flattened, so a nozzle
still warm from a previous job is waited out rather than read on the way down.
If it hasn't flattened in 15 minutes the wait goes ahead on the nozzle's
reading. `M191 R` keeps the rear-sensor wait.

While it waits, the bed runs above its print target to warm the chamber,
by up to `max_bed_boost` (25°C) and no higher than `max_bed_temp` (120°C),
so a bed already printing at 120°C or more isn't boosted. The bed goes back
to its print target when the nozzle reaches the minimum, and `M191` returns
only once the bed is within 2°C of that target, since `PRINT_START` cleans
the nozzle and probes Z next with no `M190` in between.
`M191 S40 BOOST0` leaves the bed alone. With `[save_variables]` the extra
learns from each release how fast the bed falls once let go and how fast the
chamber still climbs while it does: with the bed back on target it climbs at
its unboosted rate, much slower than with the bed hot. Once it has both it
lets the bed go when that climb covers the rest of the way, so the bed and
the chamber arrive together. Until then, or if the chamber stopped climbing
once let go, the bed stays up until the minimum. It also learns how long the
chamber takes, for the estimate on the console.

```bash
./scripts/install-chamber-preheat.sh ~/klipper
cp config/chamber_preheat.cfg ~/printer_data/config/
```

Then add `[include chamber_preheat.cfg]` after `chamber_macros.cfg` and
restart Klipper.

</details>

## rpcyan586's chamber-heating macros

[`config/chamber_macros.cfg`](config/chamber_macros.cfg), and the optional nozzle wait built on top of it, are [rpcyan586](https://github.com/rpcyan586)'s work. The exhaust-fan PI loop and the `M141`/`M191` commands started in his [PID Controlled Exhaust Fan](https://forum.sovol3d.com/t/9025) forum thread; what the commands do is in [Chamber target and wait temperature](#chamber-target-and-wait-temperature) above.

| Contribution | What it does | Where it lives | Pull request |
|---|---|---|---|
| Stop the chamber loop after a print and keep its state in RAM | The loop ends with the print instead of running on; control state is kept in RAM, not written to the config | `config/chamber_macros.cfg` | [#6](https://github.com/0dysseusRex/Rex-Sovol-Zero-Mainline/pull/6) |
| Wait on the nozzle: `M191 S` waits on the hotend thermistor | Lets a cold printer heat up before the chamber loop starts | `klipper/extras/chamber_preheat.py`, `config/chamber_preheat.cfg` | [#11](https://github.com/0dysseusRex/Rex-Sovol-Zero-Mainline/pull/11) |
| Boost the bed while the chamber is waiting | Bed target rises up to `max_bed_boost` (25 °C) above its print target, capped at `max_bed_temp` (120 °C), then returns to target | `klipper/extras/chamber_preheat.py`, `config/chamber_preheat.cfg` | [#13](https://github.com/0dysseusRex/Rex-Sovol-Zero-Mainline/pull/13) |
| `M191` waits for the temperature it is given; `CHAMBER` only sets, `CHAMBER_MIN` waits | `PRINT_START` can set a chamber target and a separate minimum to wait for | `config/chamber_macros.cfg`, `config/Macro.cfg` | [#12](https://github.com/0dysseusRex/Rex-Sovol-Zero-Mainline/pull/12) |
| Mesh with the heaters held and the camera running | `PRINT_START` no longer turns the hotend/bed off or pauses the camera around `BED_MESH_CALIBRATE`: the scan comes out the same either way, and holding the bed keeps it where the touch was taken | `config/Macro.cfg`, `config/camera_macros.cfg` | [#14](https://github.com/0dysseusRex/Rex-Sovol-Zero-Mainline/pull/14) |
| Rear auxiliary fan floor and tach from measurement | `off_below: 0.15` turns requests below the measured start point off and a 30 ms PWM period holds at 14%; adds the `^PE13` tach (2 ppr, 0.0012 s poll) that stock configs leave out | `config/printer.cfg` | [#15](https://github.com/0dysseusRex/Rex-Sovol-Zero-Mainline/pull/15) |
| `BED_LOADCELL_Z_OFFSET` this print's touch, plus nozzle growth | Takes the first-layer temperature (`TEMP`) with the 150 °C touch and adds the nozzle's growth from the touch to that layer (0.0011 mm/°C default, change it in `nozzle_growth_mm_per_c`) | `config/probe_pressure.cfg`, `config/Macro.cfg`, `tests/test_nozzle_growth.py` | [#16](https://github.com/0dysseusRex/Rex-Sovol-Zero-Mainline/pull/16) |
| `CLEAN_NOZZLE` ends at 130 °C: no bed-touch cooldown to 100 °C | The active sequence drops `NOZZLE_BED_COOLDOWN TEMP=100` (about 70 s a print; `PRINT_START` heats 130 → 150 °C for the touch); the silicone-only alternative keeps the cooldown | `config/Macro.cfg` | [#17](https://github.com/0dysseusRex/Rex-Sovol-Zero-Mainline/pull/17) |
| `max_sensor_hz: 6500000` for the Zero coils | Zero coils read about 6.03-6.07 MHz at the plate; above 6 MHz mainline sets the LDC1612 input divider to 3, keeping 4 × f under the 12 MHz reference | `config/sovol_eddy.cfg` | [#18](https://github.com/0dysseusRex/Rex-Sovol-Zero-Mainline/pull/18) |

**Why the `M191` / `CHAMBER_MIN` split exists.** The original `M191` derived its wait temperature from the target and a saved tolerance, so the temperature a slicer asked for was not necessarily the temperature the printer waited for, and the wait moved whenever that saved tolerance was edited. PR #12 made `M191` wait for the temperature it is given, and gave `PRINT_START` two separate inputs: `CHAMBER` for the target the loop holds (passed to `M141`) and `CHAMBER_MIN` for the temperature it waits for (passed to `M191`). The transition and its slicer side, including the OrcaSlicer 2.4.1 variable that supplies `CHAMBER_MIN`, are in the upgrade notice under the start/end g-code block above.

The maintenance macros stay outside this controller. `CANCEL_PRINT` in [`config/pause_cancel_macros.cfg`](config/pause_cancel_macros.cfg) stops the loop (`M141 S0`, `CHAMBER_OFF`) and `END_PRINT` clears the print latch; both call into the chamber macros rather than duplicating the loop. `FRONT_AND_CENTER`, `CLEAN_NOZZLE` and the `Chamber Preheat` entry on the screen do not touch the loop.

## Credits

- `probe_pressure.py` — derived from Sovol OEM Klipper (GPLv3), based on upstream Klipper probe code
- `axis_twist_pressure.py` — GPLv3; patches mainline axis twist cal to use load cell nozzle touch
- `line_purge.cfg` — adapted from [pellcorp/creality](https://github.com/pellcorp/creality) (SimpleAF) `_LINE_PURGE` and KAMP
- `chamber_macros.cfg` — exhaust PI loop and `M141`/`M191` from rpcyan's [PID Controlled Exhaust Fan](https://forum.sovol3d.com/t/9025) forum thread

## License

Klipper-derived Python files are GPLv3. Config files are provided as-is for community use.
