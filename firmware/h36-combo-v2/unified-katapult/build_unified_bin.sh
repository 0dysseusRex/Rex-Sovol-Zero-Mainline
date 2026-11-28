#!/bin/bash
# Build the all-in-one H36 Combo V2 image: Katapult bootloader (8 KiB) + Klipper app (8 KiB offset).
#
# The two halves are built separately and then concatenated, because Klipper and Katapult are
# separate firmwares that each want to own the reset vector at their own base address:
#
#   katapult.bin  -> linked at 0x08000000, must be <= 8192 bytes
#   0xFF padding  -> fills the rest of the 8 KiB bootloader window
#   klipper.bin   -> linked at 0x08002000 (menuconfig "8KiB bootloader" offset)
#
# Usage:
#   ./build_unified_bin.sh pb8        # CAN on PB8/PB9   (menuconfig "CAN bus on PB8/PB9")
#   ./build_unified_bin.sh pa11       # CAN on PA11/PA12 (menuconfig "CAN bus on PA11/PA12")
#   ./build_unified_bin.sh all        # both, into ./out
#
# Requirements (WSL/Linux):
#   arm-none-eabi-gcc on PATH, a Klipper checkout, a Katapult checkout.
#   KLIPPER_SRC / KATAPULT_SRC override the default locations.
#   The Klipper checkout must be the SAME commit as the printer's ~/klipper, otherwise Klippy
#   reports "MCU 'extruder_mcu' shutdown: Firmware version mismatch".
#
# Defaults used to produce the committed artifacts:
#   KLIPPER_SRC=~/h36klipper   (v0.14.0 / c9559fa, the printer's version)
#   KATAPULT_SRC=~/katapult    (upstream Arksine/katapult master)

set -eu

KLIPPER_SRC="${KLIPPER_SRC:-$HOME/h36klipper}"
KATAPULT_SRC="${KATAPULT_SRC:-$HOME/katapult}"
HERE="$(cd "$(dirname "$0")" && pwd)"
OUT="$HERE/out"
APP_OFFSET=0x2000          # 8 KiB bootloader window
APP_OFFSET_BYTES=8192

build_katapult() {
    local tag="$1" pin_sym="$2"
    cd "$KATAPULT_SRC"
    rm -rf .config out
    cat > .config <<EOF
CONFIG_MACH_STM32=y
CONFIG_MACH_STM32G431=y
CONFIG_LOW_LEVEL_OPTIONS=y
CONFIG_STM32_FLASH_START_2000=y
CONFIG_STM32_CLOCK_REF_12M=y
$pin_sym=y
CONFIG_CANBUS_FREQUENCY=1000000
CONFIG_INITIAL_PINS="!PA2"
CONFIG_ENABLE_DOUBLE_RESET=y
CONFIG_ENABLE_LED=y
CONFIG_STATUS_LED_PIN="PC13"
EOF
    make olddefconfig >/dev/null
    make -j4
    cp out/katapult.bin "$OUT/katapult-$tag.bin"
    echo "[katapult $tag] $(stat -c%s "$OUT/katapult-$tag.bin") bytes"
}

build_klipper() {
    local tag="$1" pin_sym="$2"
    cd "$KLIPPER_SRC"
    rm -rf .config out
    cat > .config <<EOF
CONFIG_LOW_LEVEL_OPTIONS=y
CONFIG_MACH_STM32=y
CONFIG_MACH_STM32G431=y
CONFIG_STM32_FLASH_START_2000=y
CONFIG_STM32_CLOCK_REF_12M=y
$pin_sym=y
CONFIG_CANBUS_FREQUENCY=1000000
CONFIG_INLINE_STEPPER_HACK=y
CONFIG_WANT_STEPPER_OPTIMIZED_BOTH_EDGE=y
CONFIG_INITIAL_PINS="!PA2"
CONFIG_WANT_ADC=y
CONFIG_WANT_SPI=y
CONFIG_WANT_SOFTWARE_SPI=y
CONFIG_WANT_I2C=y
CONFIG_WANT_SOFTWARE_I2C=y
CONFIG_WANT_HARD_PWM=y
CONFIG_WANT_BUTTONS=y
CONFIG_WANT_TMCUART=y
CONFIG_WANT_NEOPIXEL=y
CONFIG_WANT_PULSE_COUNTER=y
CONFIG_WANT_ST7920=y
CONFIG_WANT_HD44780=y
CONFIG_WANT_ADXL345=y
CONFIG_WANT_LIS2DW=y
CONFIG_WANT_BMI160=y
CONFIG_WANT_MPU9250=y
CONFIG_WANT_ICM20948=y
CONFIG_WANT_THERMOCOUPLE=y
CONFIG_WANT_HX71X=y
CONFIG_WANT_CS1237=y
CONFIG_WANT_ADS131M0X=y
CONFIG_WANT_ADS1220=y
CONFIG_WANT_LDC1612=y
CONFIG_WANT_SENSOR_ANGLE=y
CONFIG_NEED_SENSOR_BULK=y
CONFIG_WANT_TRIGGER_ANALOG=y
CONFIG_NEED_SOS_FILTER=y
EOF
    make olddefconfig >/dev/null
    make -j4
    cp out/klipper.bin "$OUT/klipper-$tag.bin"
    cp .config "$OUT/klipper-$tag.config"
    echo "[klipper $tag] $(stat -c%s "$OUT/klipper-$tag.bin") bytes"
}

merge() {
    local tag="$1"
    python3 - "$OUT/katapult-$tag.bin" "$OUT/klipper-$tag.bin" "$OUT/h36-8kikatapult-$tag.bin" <<PY
import sys
boot, app, out = sys.argv[1:4]
b = open(boot, "rb").read(); a = open(app, "rb").read()
PAD = $APP_OFFSET_BYTES
if len(b) > PAD:
    sys.exit(f"katapult.bin is {len(b)} bytes and does not fit the 8 KiB window")
img = b + b"\xff" * (PAD - len(b)) + a
open(out, "wb").write(img)
print(f"[merge $tag] katapult {len(b)} + pad {PAD-len(b)} + klipper {len(a)} = {len(img)} bytes")
PY
    arm-none-eabi-objcopy -I binary -O ihex --change-addresses 0x08000000 \
        "$OUT/h36-8kikatapult-$tag.bin" "$OUT/h36-8kikatapult-$tag.hex"
    cp "$KATAPULT_SRC/.config" "$OUT/katapult-$tag.config"
    python3 "$HERE/verify_unified_bin.py" "$OUT/h36-8kikatapult-$tag.bin"
}

one() {
    case "$1" in
        pb8)  build_katapult pb8  CONFIG_STM32_MMENU_CANBUS_PB8_PB9
              build_klipper  pb8  CONFIG_STM32_MMENU_CANBUS_PB8_PB9
              merge pb8 ;;
        pa11) build_katapult pa11 CONFIG_STM32_CANBUS_PA11_PA12
              build_klipper  pa11 CONFIG_STM32_CANBUS_PA11_PA12
              merge pa11 ;;
        *) echo "unknown variant '$1' (expected pb8, pa11 or all)" >&2; exit 2 ;;
    esac
}

mkdir -p "$OUT"
if [ "${1:-}" = "all" ]; then one pb8; one pa11; else one "${1:-pb8}"; fi
