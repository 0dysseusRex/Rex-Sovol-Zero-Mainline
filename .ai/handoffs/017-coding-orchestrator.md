# 017 — Coding → Orchestrator

**Task:** `01a22aa2-ac78-7661-974a-8ae5a327589f` — H36 toolhead pin audit + `[mcu extruder_mcu]`
config build + final pin-conflict QA.
**State:** implemented, statically validated, committed locally (**not pushed**), **no flashing,
no Klipper restart, nothing energized** (the toolhead MCU has no `serial:`, so klippy still
cannot start — unchanged from before).
**Question for the human: none.** The single open question from the first version of this
handoff (§6, Plimsoll MOSI) was answered by the operator — *"The correct MOSI pin is PA13"* — and
the `[load_cell plimsoll]` block is now **active** in the live config with that pin.

---

## 1. Headline: the definitions file is the **V1** pinout; the board is **V2**

The brief made `H36 Pin Definitions.txt` authoritative over the vendor template. That premise is
wrong, and it is provable rather than arguable:

1. The board is a **V2 / STM32G431CBT3 (LFP48)** — FYSETC README ("Based on STMG431CBT3"), the
   wiki V2 page, *and* project decision D-20261128 (the surviving board's DFU identified as
   STM32G431; `firmware/backups/h36-dfu-flash-dump-20261126.bin`).
2. The definitions file lists **`IO.1 - PC7`, `FAN0_TACH - PC6`, `CAN_RX - PD0`, `CAN_TX - PD1`**.
   Those pads **do not exist on the 48-pin G431** — the V2 schematic's own MCU symbol
   (`STM32G431CxTx`, pins 1…48) has no PC6/PC7/PD0/PD1.
3. The definitions file is **line-for-line the wiki's *V1* table** (V1 = STM32**G0B1T3**, a
   64-pin part that *does* have PC6/PC7/PD0/PD1) —
   `https://wiki.fysetc.com/docs/H36-Combo` vs `https://wiki.fysetc.com/docs/H36-Combo-V2`.
4. FYSETC's schematic revision log says it outright: *"V2.0: 1. Change MCU to G431CxT3,
   2. Remap pin"*.
5. The operator's **template is also internally mixed**: its pins are V2, but its
   `# IO.0: PA15 / IO.1: PC7 / IO.2: PA8 / IO.4/RGB1: PB1` comment block is stale V1 text — that
   comment block is the most likely origin of the definitions file.

**So the authority chain used for this build is:** V2 schematic + V2 wiki table > FYSETC's V2
template and V2 one-key-test config (they agree with each other) > the V1 definitions file.
Full evidence register (E1–E13, with URLs) is in `hardware/h36-toolhead-pin-audit.md` §2.

**The operator's decisions stand — only the pin numbers moved.** He wired by *socket name*, so
nothing he physically did changes; what changes is what the MCU must be told:

| operator's answer (D-20261129i) | said | actually |
|---|---|---|
| (b) LED data in `IO.2` | PA8 | **PB5** |
| (c) X endstop on `IO.0` | PA15 | **PB3** |
| fans `FAN1`+`FAN2` | PB15+PB13 | **PB2+PB0** |
| `FAN0` heatsink fan | PA9 / tach PC6 | **PB12 / tach PB14** |
| `HE0` / `TE0` | PA7 / PA6 | **PB13 / PA3** |
| TMC driver pins | EN PB7 DIR PB8 STEP PB9 UART PC14 DIAG PC15 | **EN PC14 DIR PC15 STEP PB9 UART PB6 DIAG PA13** |

This is a material finding for the *next* board/revision: the operator's `H36 Pin Definitions.txt`
is a V1 document and should be re-issued as V2 before it is used again.

## 2. What changed on the CB1

| item | value |
|---|---|
| file | `~/printer_data/config/printer.cfg` |
| backup (config dir) | `printer.cfg.bak-20261129-213912` (13 981 B, sha256 `4f4b2dac…6d14f2f8`); `printer.cfg.bak-20261129-214940` = state after the H36 rewrite, before the Plimsoll block was enabled |
| backup (root) | `/var/backups/printer.cfg.pre-h36v2-20261129-213912` (same sha256) |
| new file | sha256 `0434d5156734b3e98e37b7cd1feb95753789234950973a8d11c1fd3092645ee2` (after the `[load_cell plimsoll]` activation; was `96090506…` right after the H36 rewrite) |
| diff | 117 added / 40 removed lines — archived at `hardware/h36-printer-cfg.diff` in the repo and `/var/backups/h36-qa/h36diff.txt` on the CB1 (that diff predates the Plimsoll activation; the activation is the 17-line `[load_cell plimsoll]` block at `printer.cfg:469-477`) |
| scripts | `/var/backups/h36-qa/{h36cfg_edit.py,pin_matrix.py,cfg_check.py,plimsoll_enable.py,matrix_before.txt,matrix_after.txt}` |

Sections rewritten / added (nothing else in the file was touched):

| section | change |
|---|---|
| `[mcu extruder_mcu]` | name kept; `serial:`/`canbus_uuid:` **still commented**; 3 comment lines added (USB-only, PA2 = CAN/USB mux, serial pending 01a229a5) |
| `[lis2dw]` → `[adxl345]` | onboard ADXL345: cs `PA4`, sclk `PA5`, mosi `PA7`, miso `PA6`, `axes_map: -y,z,-x` |
| `[stepper_x] endstop_pin` | `^extruder_mcu:PA10` → **`^extruder_mcu:PB3`** (IO.0), pull-up, no inversion (rationale below) |
| `[thermistor my_thermistor_e]` → `[thermistor k2p_thermistor]` | renamed only — the existing table was already byte-identical to the operator's (25 °C/260 k, 220/738, 350/98) |
| `[extruder]` | Sherpa V3 + K2: step `PB9`, dir `PC15`, enable `!PC14`, `gear_ratio: 50:8`, `rotation_distance: 22.99`, 16 µsteps, 200 full steps; heater `PB13`, `sensor_type: k2p_thermistor`, sensor `PA3`, `pullup_resistor: 2200`, `max_temp: 360`, **PID placeholder** + re-tune note |
| `[tmc2209 extruder]` | `uart_pin: PB6`, `run_current: 0.7`, `sense_resistor: 0.110`, `stealthchop_threshold: 0`; `uart_address: 3` removed (address pins are hard-wired ⇒ 0); `#diag_pin: PA13` left commented |
| `[multi_pin part_cooling_pins]` + `[fan_generic part_cooling_fan]` | new bundle `PB2, PB0`; the *existing* fan object name is preserved (its pin became `multi_pin:part_cooling_pins`) so the 8 macro references in `GP3D_Macro.cfg`, `Macro.cfg`, `chamber_macros.cfg`, `display_macros.cfg`, `Rex_Macros.cfg`, `pause_cancel_macros.cfg` keep working |
| `[heater_fan hotend_fan]` | FAN0: pin `PB12`, tach `PB14`, `heater_temp: 50`, `fan_speed: 0.7` |
| `[neopixel toolhead_leds]` | IO.2: pin `PB5`, `chain_count: 3`, `color_order: GRB` |
| `[temperature_sensor toolhead_mcu_temp]` | `temperature_mcu` on `extruder_mcu` |
| `[temperature_sensor driver_temp]` | `Generic 3950` on `PA0`, `pullup_resistor: 4700` |
| Cartographer V4 | **commented placeholder** `[mcu cartographer]` + `[probe]` (serial unknown; one probe at a time — `[probe_eddy_current eddy]` still active) |
| Plimsoll ADS1220 | **active** `[load_cell plimsoll]` (`sensor_type: ads1220`), `printer.cfg:469-477`: cs `PA14`, drdy `PA1`, sclk `PB7`, **mosi `PA13`** (operator-confirmed), miso `PA15`, `gain: 128`, `sample_rate: 660` — see §6 |

**Declared out-of-scope consequential edit (one line, other file):**
`shaketune.cfg` `[resonance_tester] accel_chip: lis2dw` → `accel_chip: adxl345`. Without it the
config cannot load once the accelerometer is a real `[adxl345]`. Nothing else in that file changed.

**Endstop polarity rationale** (brief item 7): plain 2-wire NO switch between `IO.0` signal
(PB3) and GND ⇒ `^` pull-up, pin idles high, switch closes to GND ⇒ **no `!`**. With `!` the
machine would read "triggered" at rest and refuse to home. Also confirmed that a **remote-MCU
endstop pin is supported** in `[stepper_x]` (the file already shipped
`^extruder_mcu:PA10`, and Klipper resolves `mcu:pin` endstop specs through the same pin class) —
so **no kinematics/macro restructuring was needed**; `position_endstop: -10` etc. untouched.

## 3. QA — pin-usage matrix, both MCUs, all 15 cfg files

Tool: `/var/backups/h36-qa/pin_matrix.py` (follows `[include]` transitively, joins multiline
values, resolves `[board_pins]` aliases, splits pin lists, strips `!^~`, ignores `<GND>`/numeric/
virtual and `SAVE_CONFIG`).

**Before the edit** (`PMC_START=printer.cfg.bak-20261129-213912`): 51 pins / 4 duplicated /
14 claimed on `extruder_mcu` — and **every one of those 14 was wrong for an H36 V2**
(PA8 step, PA9 dir, **PA11 enable = USB_DM**, **PA12 uart = USB_DP**, PB7 heater, PA5 sensor,
PB12–PB15 `[lis2dw]` = FAN0/HE0/FAN3/FAN0_TACH, PA7 part-cooling = ADXL MOSI,
PA10 X endstop = IO.3/RGB0, PB10/PB11 eddy software I2C).

**After the edit (final, with `[load_cell plimsoll]` active):** 61 pins across 2 MCUs,
**0 invalid pin names, 0 malformed values, 0 problems**, 4 duplicate reports (all benign, see
below), and on `extruder_mcu` **24 pins with zero duplicates**:

```
PA0  [temperature_sensor driver_temp] sensor_pin        PB0  [multi_pin part_cooling_pins] pins
PA1  [load_cell plimsoll] data_ready_pin (P2/P3)        PB2  [multi_pin part_cooling_pins] pins
PA3  [extruder] sensor_pin (TE0)                        PB3  [stepper_x] endstop_pin (IO.0)
PA4  [adxl345] cs_pin                                   PB5  [neopixel toolhead_leds] pin (IO.2)
PA5  [adxl345] spi_software_sclk_pin                    PB6  [tmc2209 extruder] uart_pin
PA6  [adxl345] spi_software_miso_pin                    PB7  [load_cell plimsoll] spi_software_sclk_pin (P2/P3)
PA7  [adxl345] spi_software_mosi_pin                    PB9  [extruder] step_pin
PA13 [load_cell plimsoll] spi_software_mosi_pin (P2/P3) PC14 [extruder] enable_pin
PA14 [load_cell plimsoll] cs_pin (P2/P3)                PC15 [extruder] dir_pin
PA15 [load_cell plimsoll] spi_software_miso_pin (P2/P3)
PB12 [heater_fan hotend_fan] pin (FAN0)                 PB13 [extruder] heater_pin (HE0)
PB14 [heater_fan hotend_fan] tachometer_pin             PB10/ PB11 sovol_eddy.cfg software I2C <- reserved/dead, see §5
```

`PA13` appears **exactly once** — the `[tmc2209 extruder] diag_pin` stayed commented, so the
`Driver_DIAG`/`SWDIO` pad is owned by the load cell's MOSI alone (consequence in §5 and §6).

Free on the toolhead MCU: PA2 (CAN/USB mux), PA8 (FAN3_TACH), PA9 (IO.4), PA10 (IO.3),
PA11/PA12 (USB), PB1 (FAN1_TACH), PB4 (IO.1), PB8, PB15 (FAN3), PC13. (PA1/PB7/PA13/PA14/PA15 are
now consumed by the Plimsoll; PA13+PA14 are the SWD pair.)

Main MCU: unchanged by this task. The 4 "duplicate" reports are all benign and pre-existing:
`mcu:PB2` = the **duplicated** `[filament_switch_sensor filament_sensor]` section (same pin, same
object — see §5), and `mcu:PB4/PB5/PB6` = the two TMC5160s sharing software-SPI
SCLK/MISO/MOSI (legal: shared bus, separate CS on PE0/PD4). Its CAN transport
(`[mcu] canbus_uuid`), X/Y/Z steppers, bed, chamber sensor, exhaust/aux fans, display on
PC4–PC11 and the `Screen_Colour` neopixel on `EXP1_6` are untouched.

Static hygiene (`cfg_check.py`, re-run after the Plimsoll activation): 56 sections parse with
`configparser(strict=False)`; all 11 expected toolhead sections present; `[lis2dw]` and
`[thermistor my_thermistor_e]` gone; no pin value contains a stray space (the vendor template's
`H36_combo: PB13` trap does not recur); `[mcu extruder_mcu]` has neither `serial` nor
`canbus_uuid` active; `[probe_eddy_current eddy]` still present (expected — retiring it is not
this task).

**Could NOT be runtime-validated** (toolhead MCU absent, klippy cannot start): MCU link,
pull-up/tach/MOSFET electrical reality, endstop polarity on the wire, `axes_map` orientation,
`rotation_distance`/`gear_ratio` (needs a 100 mm extrude calibration), PID (`PID_CALIBRATE`),
`pressure_advance`, WS2812 `chain_count`/`color_order`, `heater_fan` thresholds, `driver_temp`
plausibility, the **load cell** (no reading, no tare, PA13/MOSI unconfirmed on the wire), and the
Cartographer placeholder. Full list: audit doc §7.

**Real-Klipper confirmation of the new file** (checked after the edit): `klipper` is `active`
(`NRestarts=0`), Moonraker is connected, and `klippy.log` ends with exactly one config error —
`configparser.Error: Option 'serial' in section 'mcu extruder_mcu' must be specified`. So the
edited file is accepted by klippy up to `[mcu extruder_mcu]` and the halt is the expected
commented-`serial:` blocker, not a regression and not a syntax defect. Caveat: Klipper loads
sections in file order and aborts at that section, so the toolhead sections *after* it
(`[extruder]`, `[adxl345]`, fans, neopixel, sensors) were **not** exercised by klippy — they are
covered only by the static checks above.

## 4. Extruder numbers (device 1) — derivation

* Motor: Moons `CSE14HR…` = 1.8° ⇒ `full_steps_per_rotation: 200`.
* Extruder: CNC Sherpa V3 (Sherpa-family, 8-tooth pinion + 50 T gear) ⇒ `gear_ratio: 50:8`
  = 6.25:1 (FYSETC Sherpa material: "8 teeth motor, reduction 6.25:1", Marlin `E870` @16 µsteps).
* `rotation_distance: 22.99` = 200 × 16 × 6.25 / 870 ⇒ 870.0 steps/mm, i.e. exactly the vendor's
  own number, expressed the Klipper way.
* `run_current: 0.7`, `sense_resistor: 0.110` from the vendor V2 config; `stealthchop_threshold: 0`
  (spreadCycle). **All of this is a starting point — calibrate before trusting it.**

## 5. Findings that need a decision later (not blockers)

1. **`sovol_eddy.cfg` is dead weight.** It still runs `[probe_eddy_current eddy]` on
   `extruder_mcu` software I2C **PB10/PB11** — there is no eddy probe on this toolhead. Under the
   corrected Plimsoll map those are *not* the load cell's pins (the cell is on
   PA13/PA14/PA15/PB7/PA1), so the block is now pure dead weight. It still has to be retired
   before any other probe exists: `[probe_eddy_current]` cannot coexist with `[probe]`
   (Cartographer) or `[load_cell_probe]` (Plimsoll-as-probe). It lives in an include file, so I did
   not touch it. **Owner: whoever takes the Cartographer/load-cell-probe task.**
2. **`[filament_switch_sensor filament_sensor]` is declared twice** in `printer.cfg` (lines 246
   and 403, both main-MCU `PB2`). Not fatal — `configparser(strict=False)` merges the two blocks
   and the later keys win — but it silently overrides `pause_on_runout`. Out of scope here; worth
   a small cleanup task.
3. `max_temp` for the K2 hotend is now **360** (vendor template) instead of the previous 390.
   Raise deliberately if the hotend is rated higher.
4. The vendor V2 wiki notes the **`+`/`−` silk on top of `HE0` is swapped** (bottom silk is
   correct) — check heater polarity against the bottom silk before the first heat.

## 6. The question — ANSWERED

> **Asked (first version of this handoff): Plimsoll Mini ADS1220 — which expansion pin carries
> MOSI?** The upstream Plimsoll docs give, for "H36 V2": `cs PA14, drdy PA1, sclk PB7,
> mosi PB13, miso PA15`. But on the H36 **V2** PB13 is the **`HE0` heater MOSFET gate** (V2 wiki
> + schematic + template + one-key test all agree) and the 2×6 expansion header carries only
> PA13/PA14/PA15/PB7/PA1/PB10/PB11 — so driving PB13 with SPI clocks would toggle the heater gate.

**Operator answer, 2026-11-29, verbatim: "The correct MOSI pin is PA13."**

Applied. The live block is:

```
[load_cell plimsoll]
sensor_type: ads1220
cs_pin: extruder_mcu:PA14
data_ready_pin: extruder_mcu:PA1
spi_software_sclk_pin: extruder_mcu:PB7
spi_software_mosi_pin: extruder_mcu:PA13
spi_software_miso_pin: extruder_mcu:PA15
gain: 128
sample_rate: 660
```

Two consequences the operator should know:

* **PA13 is `Driver_DIAG` and `SWDIO`.** `diag_pin` stays commented (no collision, verified by the
  matrix), but the load cell's MOSI now owns the pad: **SWD debugging of the G431 requires the
  `[load_cell]` section disabled**, and if a later task enables `diag_pin:` that will be a real
  conflict. PA14 (`cs`) is `SWCLK`.
* **`[load_cell]` does not probe by itself.** Probing from a load cell is `[load_cell_probe]`
  (`klippy/extras/load_cell_probe.py`), which is exclusive with `[probe]`/`[probe_eddy_current]`.
  It was not added (this task builds a sensor, not a probe, and `sovol_eddy.cfg` still provides the
  eddy probe). That is the natural next task — see §9.

No question is outstanding.

## 7. Rollback

```
cp ~/printer_data/config/printer.cfg.bak-20261129-213912 ~/printer_data/config/printer.cfg
cp /var/backups/printer.cfg.pre-h36v2-20261129-213912 ~/printer_data/config/printer.cfg   # identical
sed -i 's/accel_chip: adxl345/accel_chip: lis2dw/' ~/printer_data/config/shaketune.cfg
```
(No service restart is needed or possible: klippy is already stopped/failing on the missing
toolhead MCU.)

## 8. Residual risk

* The whole V2 pin map rests on vendor documentation, not on a continuity test. If the operator's
  board has been reworked, or if it is actually a V1 (G0B1), **every** toolhead config line in
  this handoff is wrong. The V1/V2 discriminator is cheap: `lsusb`/DFU reported STM32G431 on this
  board on 2026-11-28, which is V2.
* `rotation_distance`/`gear_ratio` are derived, not measured: a 100 mm calibration will move them
  a few percent.
* PID values are a **placeholder** from the vendor's different hotend; do not print before
  `PID_CALIBRATE`.
* The controller-side fan/macro behaviour was preserved by keeping the `part_cooling_fan` object
  name, but the physical split (two blowers on FAN1+FAN2 as one, heatsink fan on FAN0) means the
  M106 mapping changes meaning from today's single-blower setup — verify with `M106 S128`.
* Nothing here has been exercised on hardware; the first real test is bring-up 01a229a5.
* The `[load_cell plimsoll]` pin set is the **only** part of this config that came from a human
  statement rather than a published table (operator: MOSI = PA13). Everything else is
  vendor-documented; this one line is verified only by the operator's wiring. If the cell returns
  nothing at bring-up, re-check PA13 first (`LOAD_CELL_DIAGNOSTIC`).

## 9. Next

1. 01a229a5 (USB bring-up) — when `/dev/serial/by-id` shows the G431, uncomment one `serial:`
   line, restart klippy, then work through audit doc §7 in that order. The load cell can be tared
   and calibrated (`CALIBRATE_LOAD_CELL`) as soon as the MCU links.
2. Load-cell **probe** (new task): retire `sovol_eddy.cfg`, then add `[load_cell_probe]` (exact
   section name; exclusive with `[probe]`/eddy) and remove `[probe]`'s `pin:`/`z_offset` duties from
   it. Until then the Plimsoll is a sensor only.
3. Cartographer V4 + probe swap (after 2, or instead of 2 — one probe at a time), then a normal
   `G28`/`QUERY_ENDSTOPS` polarity check.
