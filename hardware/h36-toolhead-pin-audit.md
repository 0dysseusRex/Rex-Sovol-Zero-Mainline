# H36 Combo V2 — toolhead pin audit (task 01a22aa2)

Status: **implemented on the CB1** (`~/printer_data/config/printer.cfg`, backed up first),
statically validated, **not** runtime-validated (the toolhead MCU is not connected and
`serial:` is still commented — bring-up is task 01a229a5).

Follow-up 2026-11-29: the Plimsoll MOSI question (§6 Q1) was answered by the operator —
**PA13** — and `[load_cell plimsoll]` is now **active** in the live config (printer.cfg sha256
`0434d515…645ee2`).

Inputs (in `hardware/h36-operator-refs/`):

| file | what the operator used it for | trust in this audit |
|---|---|---|
| `H36 Pin Definitions.txt` | socket → MCU pin map | **superseded — it is the H36 Combo V1 pinout, see §1** |
| `H36_combo_template.cfg` | structure/reference | used for structure + V2 pins (it is FYSETC's V2 template) |
| `My hardware.txt` | physical wiring, by socket name | authoritative for *which socket* each device is on |

---

## 1. Headline finding: the definitions file is the **V1 (G0B1)** pinout, the board is **V2 (G431)**

The brief said "definitions file = authoritative". It cannot be, and the reason is not a
judgement call — it is mechanical:

1. **The board is a V2 / STM32G431CBT3 (LQFP48).** FYSETC's README: *"Based on STMG431CBT3"*,
   wiki V2 page: *"H36 Combo V2: Microcontroller STM32G431CBT3"*, wiki V1 page:
   *"H36 Combo V1: Microcontroller STM32G0B1T3"*. Project decision D-20261128 also records the
   surviving board's DFU as **STM32G431** (`firmware/backups/h36-dfu-flash-dump-20261126.bin`).
2. **`H36 Pin Definitions.txt` contains pins that do not exist on that package.**
   It lists `IO.1 - PC7`, `FAN0_TACH - PC6`, `CAN_RX - PD0`, `CAN_TX - PD1`.
   The H36 V2 schematic's own MCU symbol (`STM32G431CxTx`, pins 1…48) has **no PC6, no PC7,
   no PD0, no PD1** — those are LQFP64 pads. (Verified against the standard G431 LQFP48
   pinout: PA13=37, PA14=38, PA15=39, PB3=40, PB4=41, PB5=42, PB6=43, PB7=44, PB8=45, PB9=46,
   PB10=22, PB11=25, PB12=26, PB13=27, PB14=28, PB15=29, PA8=30, PA9=31, PA10=32.)
3. **The definitions file is byte-for-byte the V1 table.** Every line of
   `H36 Pin Definitions.txt` matches the wiki's **V1** "Signal input and output" table
   (IO.0 PA15, IO.1 PC7, IO.2 PA8, IO.3/RGB0 PA10, IO.4/RGB1 PB1, FAN0 PA9, FAN0_TACH PC6,
   FAN1 PB15, FAN1_TACH PB14, FAN2 PB13, FAN3 PA5, FAN3_TACH PB0, Heat PA7, Thermistor PA6,
   EN PB7, DIR PB8, STEP PB9, UART PC14, DIAG PC15, ADXL spi2 cs PB12/sclk PB10/mosi PB11/miso PB2,
   CAN PD0/PD1, 5V_Mon PA0, 24V_Mon PA4, TMC thermistor PA3, CAN/USB switch PA2).
   The V2 table differs on almost every line.
4. **FYSETC's own schematic revision log says so**: *"V2.0: 1. Change MCU to G431CxT3,
   2. Remap pin"* (plus V1.1–V1.3 silk-mark fixes).

**What this does and does not change.** The operator wired by *socket name*, so the physical
wiring decisions stand. Only the pin numbers behind those sockets change:

| socket the operator used | definitions file (V1) says | **H36 V2 actually uses** |
|---|---|---|
| `IO.0` (X endstop) | PA15 | **PB3** |
| `IO.1` | PC7 | PB4 |
| `IO.2` (WS2812B data) | PA8 | **PB5** |
| `IO.3/RGB0` | PA10 | PA10 (same) |
| `IO.4/RGB1` | PB1 | PA9 |
| `FAN0` (+ tach) | PA9 / PC6 | **PB12 / PB14** |
| `FAN1` (+ tach) | PB15 / PB14 | **PB2 / PB1** |
| `FAN2` | PB13 | **PB0** |
| `FAN3` (+ tach) | PA5 / PB0 | PB15 / PA8 |
| `HE0` (heater) | PA7 | **PB13** |
| `TE0` (thermistor, 2.2 k pull-up) | PA6 | **PA3** |
| TMC `Driver_*` | EN PB7 / DIR PB8 / STEP PB9 / UART PC14 / DIAG PC15 | **EN PC14 / DIR PC15 / STEP PB9 / UART PB6 / DIAG PA13** |
| ADXL345 (onboard) | spi2, cs PB12 / sclk PB10 / mosi PB11 / miso PB2 | **cs PA4 / sclk PA5 / mosi PA7 / miso PA6 (SPI1)** |
| TMC thermistor (4.7 k) | PA3 | **PA0** |
| 5 V / 24 V monitors | PA0 / PA4 | **not on V2** (PA0 is the TMC thermistor, PA4 is ADXL_CS) |
| P2/P3 expansion | (not listed) | PA13, PA14, PA15, PB7, PA1, PB10, PB11 + 3V3/5V/GND |

Even the vendor **template is internally mixed**: its *pins* are V2, but its I/O comment block
(`# IO.0: PA15 / IO.1: PC7 / IO.2: PA8 / IO.4/RGB1: PB1`) is V1 text carried over from the
V1 release. That comment block is the most likely origin of the operator's definitions file.

## 2. Evidence register

| # | Claim | Source (URL) |
|---|---|---|
| E1 | H36 Combo **V2 = STM32G431CBT3**; V1 = STM32G0B1T3; USB-C auto-switches to USB comm | `https://wiki.fysetc.com/docs/H36-Combo-V2` (and `.../H36-Combo` for V1) |
| E2 | **V2 pin table** (IO.0 PB3 … FAN3 PB15/PA8, Heat PB13, Thermistor PA3, EN PC14, DIR PC15, STEP PB9, UART PB6, DIAG PA13, ADXL spi1 PA4/PA5/PA6/PA7, CAN PA11/PA12, TMC thermistor PA0, CAN/USB switch PA2) | `https://wiki.fysetc.com/docs/H36-Combo-V2` — "Signal input and output" |
| E3 | **V1 pin table** (identical to `H36 Pin Definitions.txt`) | `https://wiki.fysetc.com/docs/H36-Combo` |
| E4 | Schematic: MCU symbol pins 1–48 (no PC6/PC7/PD0/PD1), net names on the symbol, P2/P3 = "Header 6" ×2, P2 carries PA13/SWDIO, PA15, PB7, PA1 + 3V3; P3 carries PA14/SWDCLK, PB11, PB10 + 5V; revision log "V2.0 Change MCU to G431CxT3, Remap pin"; "HE0 top silk +/- swapped" | `https://github.com/FYSETC/H36_Combo_V2/blob/main/hardware/Schematic_H36%20v2.0.pdf` |
| E5 | Vendor Klipper **template** for V2 (STEP PB9, DIR PC15, EN !PC14, UART PB6, Heater PB13, sensor PA3, pullup 2200, ADXL PA4/PA5/PA7/PA6, fan0 PB12+PB14, fan1 PB2+PB1, fan2 PB0, fan3 PB15+PA8) | `https://github.com/FYSETC/H36_Combo_V2/blob/main/firmware/Klipper/H36_combo_template.cfg` |
| E6 | Vendor **one-key test** config for V2 — independently the same pins; `h36io0=PB3, h36io1=PB4, h36io2=PB5, h36io3=PA10`; expansion pins PA14/PA15/PB7/PA1/PB10/PB11 as `output_pin`s | `https://github.com/FYSETC/H36_Combo_V2/blob/main/firmware/Klipper/H36_combo_onekeytest_usb.cfg` |
| E7 | Multi-pin fan example for Fan1+Fan2 published by the vendor: `pins: H36_combo:PB2, H36_combo:PB0` | wiki V2, "Connecting Fans" |
| E8 | Sherpa (Rev 1.5 / CNC Sherpa family): **8-tooth motor, reduction 6.25:1**, Marlin `E870` @16 microsteps | `https://github.com/FYSETC/FYSETC-Annex-Engineering-Sherpa` README + `https://wiki.fysetc.com/docs/Sherpaextruder` |
| E9 | Moons `CSE14HR` series is a 1.8° (200 full steps/rev) NEMA14 | `https://www.moonsindustries.com/series/cse14hr` |
| E10 | Plimsoll (mulcmu) mini-ADS1220 add-on sits on the H36's 2×6 2 mm expansion headers; documented H36_V2 SPI map: `cs PA14, data_ready PA1, sclk PB7, mosi PB13, miso PA15`; HX717 variant `sclk PB7, dout PA15` | `https://github.com/mulcmu/Plimsoll` README |
| E11 | Klipper `[load_cell]` supports `sensor_type: ads1220` (`klippy/extras/ads1220.py`, `bus.MCU_SPI_from_config` ⇒ `cs_pin` + SPI, or `spi_software_*`), plus `data_ready_pin`, `gain`, `sample_rate`, `input_mux`, `vref` | `~/klipper/klippy/extras/load_cell.py`, `docs/Config_Reference.md` §[load_cell] on the CB1 (`v0.13.x`) |
| E12 | A remote-MCU pin **is** valid in `[stepper_x] endstop_pin` — the live config already ships `endstop_pin: ^extruder_mcu:PA10`; Klipper resolves any pin spec with an `mcu:` prefix through the same `endstop` pin class | live `printer.cfg` line 109 + `klippy/mcu.py` (`_invert`, `setup_pin('endstop', …)`) |
| E13 | Duplicate sections are merged, not fatal (`configparser.RawConfigParser(strict=False)`) | `~/klipper/klippy/configfile.py:173` |

## 3. Per-device table (implemented config)

Line references are to the edited `printer.cfg` sections; "socket" is what the operator plugged
into, from `My hardware.txt`.

| # | Device (operator) | Socket | V2 pin | Evidence | Config (printer.cfg) |
|---|---|---|---|---|---|
| 1 | CNC Sherpa V3 + Moons `CSE14HRA1L410A-02` (8-tooth) | onboard TMC2209 `MOTOR` | STEP **PB9**, DIR **PC15**, EN **!PC14**, UART **PB6**, DIAG PA13 | E2,E5,E6 | `[extruder] step_pin/dir_pin/enable_pin`, `[tmc2209 extruder] uart_pin` |
| 1b | extruder mechanics | — | 200 full steps, 16 microsteps, `gear_ratio: 50:8` (6.25:1), `rotation_distance: 22.99` | E8,E9 | `[extruder]` |
| 1c | TMC2209 current | — | `run_current: 0.7`, `sense_resistor: 0.110` (board shunt), no `uart_address` (address pins hard-wired ⇒ 0), `stealthchop_threshold: 0` | E5,E6 | `[tmc2209 extruder]` |
| 2 | Creality K2 hotend + `k2p_thermistor` | `HE0` / `TEO` | heater **PB13**, thermistor **PA3**, 2.2 k pull-up | E2,E4,E5 | `[extruder] heater_pin/sensor_pin/pullup_resistor`, `[thermistor k2p_thermistor]` |
| 3 | Cartographer V4 (USB2 header, second MCU) | internal USB2 | USB only; no H36 GPIO | task brief; E1 (hub/auto-switch) | `[mcu cartographer]` + `[probe]` — **commented placeholder** (serial unknown until bring-up, and `[probe_eddy_current eddy]` still owns the probe) |
| 4 | 3× WS2812B, one LED per module, daisy-chained | `IO.2` | **PB5**, `chain_count: 3`, GRB | E2,E6 (io2=PB5) | `[neopixel toolhead_leds]` |
| 5 | 2× 4010 24 V blowers (2-wire, no tach) driven as one | `FAN1` + `FAN2` | **PB2** + **PB0** via `[multi_pin]` | E2,E7 | `[multi_pin part_cooling_pins]` + `[fan_generic part_cooling_fan]` |
| 6 | 1× 2510 24 V 3-wire heatsink fan | `FAN0` (+ `FAN0_TACH`) | **PB12**, tach **PB14** | E2,E5 | `[heater_fan hotend_fan]` |
| 7 | 2-wire NO microswitch X endstop | `IO.0` (centre pins of the IO.0/IO.1 connector) | **PB3**, pull-up, no inversion | E2,E6,E12 | `[stepper_x] endstop_pin: ^extruder_mcu:PB3` |
| 8 | Plimsoll Mini ADS1220 | `P2`+`P3` 2×6 expansion | cs **PA14**, drdy **PA1**, sclk **PB7**, mosi **PA13**, miso **PA15** (operator-confirmed 2026-11-29) | E10,E11 | `[load_cell plimsoll]` `sensor_type: ads1220` + `spi_software_*` — **active**, lines 469–477; note PA13 also = `Driver_DIAG`/`SWDIO`, see §4 C9 |
| 9 | voltage monitors (5 V / 24 V) | — | **not present on V2** | E2 | not configured (V1-only feature, E3) |
| 9b | TMC2209 heatsink thermistor | onboard | **PA0**, 4.7 k pull-up | E2,E5 | `[temperature_sensor driver_temp]` |
| 9c | onboard ADXL345 (replaces the old `lis2dw`) | onboard | cs **PA4**, sclk **PA5**, mosi **PA7**, miso **PA6** | E2,E5,E6 | `[adxl345]` |

### Endstop polarity rationale (device 7)

The switch is a plain 2-wire normally-open microswitch: one leg on the `IO.0` signal pin
(**PB3**), the other on the connector's common (GND).

* `^` internal pull-up ⇒ pin reads **high** when the switch is open (idle / not homed).
* Closing the switch pulls the pin to **GND** (low) — that is the trigger.
* Klipper's endstop trigger is "pin goes low" for an un-`!`-ed pin with a pull-up, which is
  exactly this wiring. So the value is **`endstop_pin: ^extruder_mcu:PB3`** — pull-up, **no**
  `!` inversion. Adding `!` here would make the machine believe X is permanently triggered
  (it would refuse to home away from the endstop) — this is the classic wrong-polarity symptom,
  and it is why the line is stated with its reasoning rather than copied.
* Same form as the working pre-existing line (`^extruder_mcu:PA10`), so no kinematics change:
  `[stepper_x]` keeps `position_endstop: -10`, `homing_speed: 90` etc. untouched.

## 4. Contradiction log (`hardware/h36-operator-refs/` vs reality)

| # | Contradiction | Resolution |
|---|---|---|
| C1 | `H36 Pin Definitions.txt` (V1) vs every V2 source (wiki, schematic, template, one-key test) | V2 sources win, §1. Socket-level wiring unchanged. |
| C2 | Template comment block `# IO.0: PA15 / IO.1: PC7 / IO.2: PA8 / IO.3/RGB0: PA10 / IO.4/RGB1: PB1` (V1) vs template's own `[neopixel]` pins PA10/PA9 (V2) | comments are stale V1 text; treated as non-authoritative. |
| C3 | Template `#diag_pin: H36_combo:PC15` | PC15 is `Driver_DIR`. Real DIAG = **PA13**. Left commented out in the config (not needed without sensorless homing; PA13 is also on the P2/P3 header). |
| C4 | Template `heater_pin: H36_combo: PB13` (stray space after `:`) | Klipper would reject that token. Written as `extruder_mcu:PB13`. |
| C5 | Template `min_extrude_temp: -273` and `max_extrude_cross_section: 5000` | **not copied** — these disable extrusion safety limits. Kept `150` / `60`. |
| C6 | Template `rotation_distance: 4.45` (⇒ 719 steps/mm at 16 µsteps) vs a 6.25:1 8-tooth extruder (~870) | Template value is for a different extruder. Used `gear_ratio: 50:8` + `rotation_distance: 22.99` (= 200·16·6.25/22.99 = 870.0 steps/mm, E8/E9). |
| C7 | Template `sense_resistor: 0.110` vs the previous live config `0.150` | 0.110 per the vendor (board shunt), E5/E6. |
| C8 | Template `[adxl345] axes_map: -y,z,-x` vs old `[lis2dw] axes_map: -x,-z,-y` | template value adopted, flagged "verify after bring-up". |
| C9 | Plimsoll README: `spi_software_mosi_pin: PB13` **but** PB13 is `HE0` (heater MOSFET gate) on V2 | **resolved by the operator, 2026-11-29: the correct MOSI pin is PA13.** The README line is wrong for the V2 expansion header (E2/E6 list PA13/PA14/PA15/PB7/PA1/PB10/PB11 only). Config now uses `extruder_mcu:PA13`, and **no SPI clock is driven anywhere near PB13**. Consequence: PA13 is also `Driver_DIAG` and `SWDIO` — DIAG stays unused (`diag_pin` commented) and SWD debugging requires the load cell section disabled. |
| C10 | Plimsoll README "I2C pair" framing vs ADS1220 being an SPI part (E11) | The P2/P3 headers expose PA13/PA14/PA15 (SWD pair + PB7/PB10/PB11 USART/I2C lines), but the ADS1220 backend is SPI — the load cell is configured as *software SPI* on the expansion pins, not I2C. Consuming PA13/PA14 as GPIO means the SWD port is shared with the load cell. |
| C11 | Wiki: the `+`/`−` silk on top of `HE0` is **swapped** (bottom silk is correct) | Operator note only; heater polarity must be checked against the *bottom* silk before first heat. |
| C12 | `[temperature_sensor Driver_Temp]` in template = `Generic 3950` on PA0 with a 4.7 k pull-up | correct as written (`pullup_resistor: 4700` is Klipper's default, made explicit here). |

## 5. Live CB1 config audit (what was wrong before the edit)

The pre-edit `[mcu extruder_mcu]` child sections were the **old Sovol/eddy toolhead** wiring and
collided with the H36 on almost every pin:

| old config | pin(s) | collision on H36 V2 |
|---|---|---|
| `[extruder] step/dir/enable` | PA8 / PA9 / !PA11 | PA8 = `FAN3_TACH`, PA9 = `IO.4/RGB1`, **PA11 = USB_DM** |
| `[extruder] heater_pin` | PB7 | PB7 = expansion header (USART/I2C); heater is PB13 |
| `[extruder] sensor_pin` | PA5 | PA5 = `ADXL_SCLK`; thermistor is PA3 |
| `[tmc2209 extruder] uart_pin` | PA12 (+ `uart_address: 3`) | **PA12 = USB_DP**; UART is PB6, address 0 |
| `[lis2dw] cs/sclk/mosi/miso` | PB12/PB13/PB15/PB14 | `FAN0`, `HE0`, `FAN3`, `FAN0_TACH` |
| `[fan_generic part_cooling_fan] pin` | PA7 | `ADXL_MOSI` |
| `[stepper_x] endstop_pin` | ^extruder_mcu:PA10 | PA10 = `IO.3/RGB0`; X switch is on IO.0 = PB3 |
| `[extruder] control` | *absent* | Klipper requires `control`/PID for a heater — added a PID **placeholder** + re-tune note |

## 6. Open items (the one question is closed)

**Q1 — RESOLVED by the operator, 2026-11-29, verbatim: "The correct MOSI pin is PA13."**
Context that produced the question: the Plimsoll author's documented H36_V2 SPI map (E10) puts
MOSI on **PB13**, but on the H36 V2 PB13 is the **heater MOSFET gate (HE0)** — vendor wiki,
schematic, template and one-key test all agree — and the expansion header carries only
PA13/PA14/PA15/PB7/PA1/PB10/PB11 (E2/E6). The load cell therefore ships **active** as:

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

(§4 C9.) Two consequences to carry forward: PA13 is shared with `Driver_DIAG`/`SWDIO` — DIAG is
left unused, and SWD debugging of the G431 needs the `[load_cell]` section disabled; and
`[load_cell]` alone does not create a probe.

Other open items (not blockers, not questions):

* **Probe path not configured.** Klipper's probing from a load cell lives in
  `[load_cell_probe]` (`klippy/extras/load_cell_probe.py`), a section that is *exclusive* with
  `[probe]`/`[probe_eddy_current]`. It was deliberately **not** added here: the live config still
  loads `sovol_eddy.cfg`, so adding it would be an immediate "section already exists" conflict —
  and per the brief this task does not create a probe. It is the natural next step once
  `sovol_eddy.cfg` is retired.
* `sovol_eddy.cfg` still owns `[probe_eddy_current eddy]` on `extruder_mcu` software I2C
  (**PB10/PB11**) — there is no eddy probe on this toolhead. It must be retired (include removed
  or commented by whoever owns that file) before Cartographer V4 or
  `[load_cell_probe]` can be enabled. Out of this task's scope (include file). Note PB10/PB11 are
  *not* the Plimsoll's pins under the corrected map — the eddy block is dead weight, not a pin
  collision with the load cell.
* `shaketune.cfg` had `[resonance_tester] accel_chip: lis2dw`; since the accelerometer is now
  `[adxl345]`, that single line was changed to `accel_chip: adxl345`. **Declared consequential
  edit** — without it the config cannot load once `[lis2dw]` is gone.
* `[filament_switch_sensor filament_sensor]` is declared **twice** in `printer.cfg` (lines 246
  and 403, both main-MCU `PB2`). Not fatal (E13: `strict=False`, the second block merges and
  overrides `pause_on_runout`), but it is a latent trap — left untouched (out of scope).
* `IO.1` (PB4) and `IO.3`/`IO.4` (PA10/PA9) are unconnected and unconfigured.
* `FAN3` (PB15) and its tach (PA8) are unused.
* Heater: `max_temp: 360` (template) rather than the old 390 — K2 hotend rating; raise
  deliberately, not by accident.

## 7. What could **not** be runtime-validated

Nothing here has been executed on hardware. Every line below is static only:

1. MCU connectivity — `[mcu extruder_mcu]` has **no `serial:`** (blocked on 01a229a5), so Klipper
   will not start; the config was validated by parsing and by the pin-usage matrix, not by
   `klippy`. (Real klippy *did* load the file and stopped at exactly one error —
   `Option 'serial' in section 'mcu extruder_mcu' must be specified` — but because sections are
   loaded in file order, everything declared after that section was never exercised.)
2. Pin *electrical* reality — pull-ups, tach levels, MOSFET polarity.
3. `[adxl345]` `axes_map` orientation (needs a real resonance measurement).
4. Extruder `rotation_distance`/`gear_ratio` (needs a 100 mm extrude-and-measure calibration) and
   PID (`PID_CALIBRATE`), `pressure_advance` (needs a PA tower).
5. X endstop polarity and `position_endstop: -10` (needs `QUERY_ENDSTOPS` + `G28 X`).
6. WS2812B `chain_count`/`color_order` (needs `SET_LED`).
7. `[heater_fan hotend_fan]` `heater_temp`/`fan_speed`, and the FAN1+FAN2 multi-pin fan (needs
   `M106` sweep).
8. The Plimsoll (now an active `[load_cell]`) and Cartographer — the load cell has never been
   read; `data_ready_pin` behaviour, `sample_rate: 660`/`gain: 128` for this cell, and taring all
   need `LOAD_CELL_DIAGNOSTIC`/`CALIBRATE_LOAD_CELL`. Cartographer is still commented, blocked on
   bring-up. The `[load_cell_probe]` section that would *use* the cell does not exist yet (§6).
9. `[temperature_sensor driver_temp]` (Generic 3950 + 4.7 k) — plausible but unverified value.

## 8. Pin-usage matrix (static, after the edit)

Static QA result: **24 pins claimed on `extruder_mcu`, 0 duplicates, 0 invalid pin names**
(all valid STM32G431CB LFP48 pads). Whole-config: 61 pins claimed overall, 4 "duplicate" reports —
all benign (the two TMC5160s share the software-SPI MOSI/MISO/SCLK lines, which is legal, and
`[filament_switch_sensor filament_sensor]` is declared twice).

Toolhead MCU `extruder_mcu` (G431CB) — no pin appears twice:

| pin | consumer |
|---|---|
| PA0 | `[temperature_sensor driver_temp]` sensor_pin |
| PA1 | `[load_cell plimsoll]` data_ready_pin (expansion) |
| PA3 | `[extruder] sensor_pin` (TE0, 2.2 k) |
| PA4 / PA5 / PA7 / PA6 | `[adxl345]` cs / sclk / mosi / miso |
| PA13 | `[load_cell plimsoll]` spi_software_mosi_pin — *also* `Driver_DIAG`/`SWDIO`, DIAG unused (§4 C9) |
| PA14 | `[load_cell plimsoll]` cs_pin (expansion) |
| PA15 | `[load_cell plimsoll]` spi_software_miso_pin (expansion) |
| PB0 | `[multi_pin part_cooling_pins]` (FAN2) |
| PB2 | `[multi_pin part_cooling_pins]` (FAN1) |
| PB3 | `[stepper_x] endstop_pin` (IO.0) |
| PB5 | `[neopixel toolhead_leds]` (IO.2) |
| PB6 | `[tmc2209 extruder] uart_pin` |
| PB7 | `[load_cell plimsoll]` spi_software_sclk_pin (expansion) |
| PB9 / PC15 / PC14 | `[extruder]` step / dir / enable |
| PB12 / PB14 | `[heater_fan hotend_fan]` pin / tachometer_pin (FAN0) |
| PB13 | `[extruder] heater_pin` (HE0) |
| PB10 / PB11 | `sovol_eddy.cfg` software I2C — **reserved/dead**, see §6 |

Free on the toolhead MCU: PA2 (CAN/USB switch), PA8 (FAN3_TACH), PA9 (IO.4), PA10 (IO.3),
PA11/PA12 (USB), PB1 (FAN1_TACH), PB4 (IO.1), PB8 unused, PB15 (FAN3), PC13. PA13/PA14/PA15/PA1/
PB7 are now claimed by the load cell; PA13 and PA14 are the SWD pair.

The full cross-file matrix (15 files, both MCUs) is reproduced in
`.ai/handoffs/017-coding-orchestrator.md` §QA. Machine-readable record of the applied change:
`hardware/h36-printer-cfg.diff` (117 added / 40 removed lines, `diff -u` against
`printer.cfg.bak-20261129-213912`).

Main MCU — untouched by this task (its CAN transport, X/Y/Z steppers, TMC5160s, bed, chamber,
display and `Screen_Colour` neopixel on `EXP1_6` are all unchanged); the full cross-file matrix
was re-run and is recorded in `handoff 017` §QA.
