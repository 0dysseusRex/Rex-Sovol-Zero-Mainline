# Builds .ai/runbooks/ebb36-can-config/printer.cfg.proposed from the byte-exact
# live pull. Every replacement is asserted to apply EXACTLY ONCE.
import io, os, sys, difflib, hashlib

PULL = r"F:\AionUi\projects\sovol-zero-mainline-klipper\.ai\runbooks\ebb36-can-config\pull-20261213-213529"
OUT = r"F:\AionUi\projects\sovol-zero-mainline-klipper\.ai\runbooks\ebb36-can-config"
src = io.open(os.path.join(PULL, "printer.cfg"), encoding="utf-8", newline="").read()

EDITS = []

def edit(old, new, label):
    EDITS.append((old, new, label))

# ---- 1. [mcu extruder_mcu] transport -------------------------------------
edit(
"""[mcu extruder_mcu]
#canbus_uuid: #6122dd58c7b9 #orig c3fae49bb209
serial: /dev/serial/by-id/usb-Klipper_stm32g431xx_470062000B50475531373820-if00

# FYSETC H36 Combo V2 (STM32G431CBT3). USB-C only; CAN path abandoned
# (D-20261128b). PA2 is the CAN/USB mux select, V2 auto-switches on cable.
# serial: stays commented until 01a229a5 identifies the by-id path.
""",
"""[mcu extruder_mcu]
canbus_uuid: cd2e6e579199
# Transport changed 2026-12-13 (D-20261208z): the toolhead is on CAN now.
# NEVER enable canbus_uuid and serial at the same time -- one transport only.
# The old USB path is kept, commented, so a USB-mode rollback is a two-line edit.
#serial: /dev/serial/by-id/usb-Klipper_stm32g431xx_470062000B50475531373820-if00

# BTT EBB36 Gen2 (STM32G0B1CBT6), CAN node cd2e6e579199 (observed on can0,
# 2026-12-13, application "Klipper"). App base 0x08002000 = the 8 KiB Katapult
# offset, which matches the operator's own build (klipper/.config
# FLASH_APPLICATION_ADDRESS=0x8002000, built 2026-12-13 19:08).
# Supersedes the FYSETC H36 Combo V2 (STM32G431CBT3, D-20261128b); that board's
# PA2 CAN/USB mux note does not apply here.
""", "mcu transport")

# ---- 2. board_pins must survive (it is the MAINBOARD alias set) ----------
edit(
"""
[board_pins]
aliases:
""",
"""

# KEEP THIS BLOCK. It is the MAINBOARD (mcu) EXP1/EXP2 alias set -- [display] and
# [neopixel Screen_Colour] bind to EXP1_2/EXP1_3/EXP1_4/EXP1_5/EXP1_6 and
# EXP2_1/EXP2_2/EXP2_3/EXP2_5/EXP2_6, and [board_pins] with no "mcu:" key
# defaults to the mainboard. It is NOT an H36 toolhead alias list: deleting it
# stops the config with "Unknown pin chip name 'EXP1_3'". Errata against the
# 2026-12-08 runbook, which said to delete the "H36 board_pins block".
[board_pins]
aliases:
""", "board_pins keep")

# ---- 3. X endstop -------------------------------------------------------
edit(
"endstop_pin: ^extruder_mcu:PB3     # IO.0 (H36 V2), 2-wire NO switch to GND, pull-up, no invert",
"endstop_pin: ^extruder_mcu:PA15    # EBB36 'Endstop' input (PA15), 2-wire NO switch to GND, pull-up, no invert",
"x endstop")

# ---- 4-8. stepper / heater / thermistor / UART --------------------------
edit("""# CNC Sherpa V3 (8-tooth Moons CSE14HRA1L410A-02) on the H36 V2 onboard TMC2209
step_pin: extruder_mcu:PB9
dir_pin: extruder_mcu:PC15
enable_pin: !extruder_mcu:PC14""",
"""# CNC Sherpa V3 (8-tooth Moons CSE14HRA1L410A-02) on the EBB36 Gen2 onboard TMC2209
step_pin: extruder_mcu:PB14
dir_pin: extruder_mcu:PA8
enable_pin: !extruder_mcu:PB6""", "stepper pins")

edit("""# Creality K2 hotend on HE0 (PB13) / TE0 (PA3, 2.2 k pull-up)
heater_pin: extruder_mcu:PB13""",
"""# Creality K2 hotend on HE0 (PB4) / TE0 (PA3, 2.2 k pull-up)
heater_pin: extruder_mcu:PB4""", "heater pin")

edit("""[tmc2209 extruder]
uart_pin: extruder_mcu:PB6
interpolate: false
run_current: 0.7
sense_resistor: 0.110""",
"""[tmc2209 extruder]
uart_pin: extruder_mcu:PB3
interpolate: false
run_current: 0.7
# UNKNOWN on this board -- verify before the first move (do not trust this number):
# 0.110 is the H36 / EBB36-v1.2 class value. Neither the BTT wiki page nor the
# sample config for the EBB36 Gen2 states the shunt, so this stands UNCHANGED
# from the H36 config. A wrong sense_resistor biases run-current and can overdrive
# the motor. Check the physical shunt (R050 vs R110 marking) or BTT's Gen2 sample.
sense_resistor: 0.110""", "tmc2209 uart + sense flag")

# ---- 9. driver NTC pull-up ----------------------------------------------
edit("""# TMC2209 heatsink thermistor (PA0, 4.7 k pull-up)
[temperature_sensor driver_temp]
sensor_type: Generic 3950
sensor_pin: extruder_mcu:PA0
pullup_resistor: 4700""",
"""# TMC2209 heatsink thermistor (PA0). EBB36 Gen2 = 2 kOhm pull-up [D-20261208h Q?/0.23.1],
# changed from the H36's 4.7 k -- leaving 4700 reads several tens of degrees cold.
# sensor_type stays "Generic 3950" as an UNKNOWN placeholder: take the real type from
# BTT's Gen2 sample config rather than inventing one. Verify with a cold-read check.
[temperature_sensor driver_temp]
sensor_type: Generic 3950
sensor_pin: extruder_mcu:PA0
pullup_resistor: 2200""", "driver ntc pullup")

# ---- 10. fan section title + hotend fan --------------------------------
edit("""# -------------------------
#  H36 Combo V2 toolhead extras
# -------------------------""",
"""# -------------------------
#  EBB36 Gen2 toolhead extras
# -------------------------""", "extras title")

edit("""# FAN0: 2510 24 V 3-wire hotend heatsink fan, tach on FAN0_TACH
[heater_fan hotend_fan]
pin: extruder_mcu:PB12
tachometer_pin: extruder_mcu:PB14        # FAN0_TACH (PB14). NO '^' on purpose: the STM32 internal
                                         # pull-up flattened the reading to 0.0 rpm. Removing it
                                         # made rpm read (operator, 2026-12-04) -- so the FYSETC
                                         # sample's "^H36_combo:PB14" does not apply to this fan.""",
"""# FAN2: 2510 24 V 3-wire hotend heatsink fan, tach on PA4.
# THE HOTEND FAN MUST GO TO FAN2 -- it is the only tach-capable output on this
# board [0.24.9 Q3]. FAN0/FAN1 are the two blowers.
[heater_fan hotend_fan]
pin: extruder_mcu:PD2
tachometer_pin: extruder_mcu:PA4         # NO '^' on purpose: on the H36 the STM32 internal pull-up
                                         # flattened the tach to 0.0 rpm and removing it made rpm read
                                         # (operator, 2026-12-04). Keep the same rule here: no '^'.""",
"hotend fan")

# ---- 11. blowers --------------------------------------------------------
edit("""# FAN1 + FAN2 driven as one: two 4010 24 V blowers, 2-wire, no tach
[multi_pin part_cooling_pins]
pins: extruder_mcu:PB2, extruder_mcu:PB0""",
"""# FAN0 + FAN1 driven as one: two 4010 24 V blowers, 2-wire, no tach.
# A wrong 5V/24V jumper on ANY of FAN0/FAN1/FAN2 is a burn hazard -- and on this
# board the FAN0 and FAN2 jumpers are in REVERSED pin order. Read each silkscreen
# separately [0.23.1, 0.24.9 Q5].
[multi_pin part_cooling_pins]
pins: extruder_mcu:PD3, extruder_mcu:PA5""", "blowers")

# ---- 12. RGB ------------------------------------------------------------
edit("""# IO.2 = PB5: 3x WS2812B modules, one LED each, daisy-chained (GRB)
[neopixel toolhead_leds]
pin: extruder_mcu:PB5""",
"""# PC7 = the EBB36's buffered 3-pin RGB output (full 5 V swing, ESD + Schottky
# clamp). 3x WS2812B modules, one LED each, daisy-chained (GRB).
[neopixel toolhead_leds]
pin: extruder_mcu:PC7""", "rgb")

# ---- 13. load cell parked ----------------------------------------------
edit("""# Plimsoll Mini ADS1220 on the P2/P3 2x6 expansion header (software SPI).
# Operator-confirmed wiring: cs PA14, drdy PA1, sclk PB7, miso PA15, MOSI PA13.
# NOTE: PA13 is Driver_DIAG on the H36 V2 and is SWDIO on the SWD header - the
# DIAG net stays unused (diag_pin commented) and SWD debugging needs the load
# cell section disabled. spi_speed is left to Klipper (256 kHz, 512 kHz in
# turbo) per klippy/extras/ads1220.py.
# Probes: [load_cell_probe] is NOT used. The Z probe is the Cartographer V4
# (cartographer.cfg); this block stays active for the bed load cell / force
# reads and for the probe_pressure.cfg Z-offset path only.

[load_cell plimsoll]
sensor_type: ads1220
cs_pin: extruder_mcu:PA14
data_ready_pin: extruder_mcu:PA1
spi_software_sclk_pin: extruder_mcu:PB7
spi_software_mosi_pin: extruder_mcu:PA13
spi_software_miso_pin: extruder_mcu:PA15
spi_speed: 256000
input_mux: AIN0_AIN1
gain: 128
sample_rate: 330
vref: internal
counts_per_gram: 127.5427
reference_tare_counts: -115000""",
"""# ============================================================================
# LOAD CELL -- PARKED, ATTACHES IN A LATER WINDOW (not counted in this one).
# The whole object is commented out because its pins lived on the H36 (PA14/PA1/
# PB7/PA13/PA15) and that MCU is physically gone: leaving it active fails the
# boot with a pin error on a missing MCU, and nothing in the live config consumes
# it. probe_pressure.cfg does NOT use it -- that path runs on the mainboard's own
# PD9/PD10 hardware, so the Z-offset / nozzle-touch duty is unaffected.
#
# When it is attached, the 0.28.5 "R2" harness is TRANSPORT-INDEPENDENT: the same
# four signals + a phantom CS, only the pin values change. Under CAN the MCU
# prefix is still extruder_mcu: (the object name is unchanged), so R2 lands as:
#   cs_pin (phantom)          PA2   (JP2 re-bridged 1-2 -> 2-3 = CS strapped low)
#   data_ready_pin            PD0   (the board's own filament-switch input, borrowed)
#   spi_software_sclk_pin     PA7
#   spi_software_mosi_pin     PA6
#   spi_software_miso_pin     PB5   (probe port P4 pin 3, unprotected servo pin)
#   plus MOD-1: one wire strap U5.5 -> J1.2 for the module's 3.3 V DVDD rail.
# The MMU-era toolhead filament sensor then belongs on PB8 (probe port P4 pin 1,
# opto-isolated, P5 jumper 1-2 = 5 V) -- see 0.29.6.
# ============================================================================
#
# [load_cell plimsoll]  (was: Plimsoll Mini ADS1220, H36 software SPI,
#                        cs PA14 / drdy PA1 / sclk PB7 / mosi PA13 / miso PA15)
#[load_cell plimsoll]
#sensor_type: ads1220
#cs_pin: extruder_mcu:PA14
#data_ready_pin: extruder_mcu:PA1
#spi_software_sclk_pin: extruder_mcu:PB7
#spi_software_mosi_pin: extruder_mcu:PA13
#spi_software_miso_pin: extruder_mcu:PA15
#spi_speed: 256000
#input_mux: AIN0_AIN1
#gain: 128
#sample_rate: 330
#vref: internal
#counts_per_gram: 127.5427
#reference_tare_counts: -115000""", "load cell parked")

# ---- apply ----
text = src
for old, new, label in EDITS:
    n = text.count(old)
    if n != 1:
        sys.exit("REFUSING: edit %r matched %d times (must be 1)" % (label, n))
    text = text.replace(old, new)

io.makedirs if False else None
os.makedirs(OUT, exist_ok=True)
dest = os.path.join(OUT, "printer.cfg.proposed")
with io.open(dest, "w", encoding="utf-8", newline="\n") as fh:
    fh.write(text)

# diff
live_lines = src.splitlines(True)
prop_lines = text.splitlines(True)
diff = difflib.unified_diff(live_lines, prop_lines,
                            fromfile="printer.cfg (live, sha256 6263e5de..., 18456 B)",
                            tofile="printer.cfg.proposed", n=3)
with io.open(os.path.join(OUT, "printer.cfg.proposed.diff"), "w",
             encoding="utf-8", newline="\n") as fh:
    fh.writelines(diff)

# guard: no stray extruder_mcu pin from the H36 map may survive on an ACTIVE line
import re
BANNED = ["PB9", "PC15", "PC14", "PB13", "PB12", "PB0", "PB2", "PB7",
          "PA13", "PA14", "PA1", "PB5"]
bad = []
for i, ln in enumerate(text.splitlines(), 1):
    s = ln.strip()
    if s.startswith("#"):
        continue
    sym = re.search(r"extruder_mcu:(!?\^?[A-Z]+\d+)", ln)
    if sym and sym.group(1).lstrip("!^") in BANNED:
        bad.append((i, ln))
print("active-line H36-pin residue:", bad if bad else "none")
print("proposed bytes:", len(text.encode("utf-8")))
print("sha256:", hashlib.sha256(text.encode("utf-8")).hexdigest())
print("edits applied:", len(EDITS))
