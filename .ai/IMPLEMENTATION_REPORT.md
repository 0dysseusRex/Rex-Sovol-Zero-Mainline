# IMPLEMENTATION_REPORT — H36 Combo V2 / STM32H743 flash task

**Agent:** H36 Flash Engineer (Coding, deepseek-v4.1-flash)
**Task board id:** `01a21b5d-a7b3-7052-9b24-5bcc6c59f3ff`
**Target:** Sovol Zero, `192.168.11.186` (rex/trex, CB1 / Armbian)
**Date:** 2026-11-26
**Requirement ids touched:** none (infrastructure task, no `.ai/SOFTWARE_SPEC.md` id assigned)

## Summary

The requested flash could not be executed, and the evidence says it should not be executed as
briefed. Nothing on that machine is in Katapult/bootloader mode, there is no second MCU on the
bus, and the H743 device on `Bus 008 Dev 002` is the printer's **already-running Klipper
USB-to-CAN bridge**, not a board waiting to be flashed. Flashing it would remove the printer's
only CAN adapter.

The constructive half of the task was completed: a correct STM32H743 Klipper binary was built
out-of-tree, verified for geometry and config, and left on the printer at
`/home/rex/h743-build/out/klipper.bin`. The flash tooling question was also resolved — nothing
needs installing, because Katapult's own `flashtool.py` is already present and working.

## What was verified (read-only)

| Check | Command | Result |
|---|---|---|
| Bootloader present? | `~/katapult/scripts/flashtool.py -i can0 -q` | `Checking for Katapult nodes... CANBus UUID Query Complete` → **0 nodes** |
| Klipper CAN nodes | `klippy-env/bin/python klipper/scripts/canbus_query.py can0` | **Total 0 uuids found** |
| USB bootloader | `ls /dev/ttyACM* /dev/ttyUSB* /dev/serial/by-id/*` | **NONE** |
| DFU | `dfu-util --list` | dfu-util 0.11 installed, **no DFU device** |
| Identity of Bus 8 Dev 2 | `/sys/bus/usb/devices/8-1/{manufacturer,product}` | `manufacturer=Klipper`, `product=stm32h743xx`, `1d50:606f` (gs_usb) |
| Second H743? | `lsusb` (full list) | `1d50:606f` is the only Klipper/Katapult-class device; rest are hubs, a camera, `364d:6366` |
| CAN link health | `ip -s link show can0` | UP, 1 Mbit, ERROR-ACTIVE, 6056 RX / 1335 TX, **0 errors, 0 dropped** |
| Mainboard MCU alive | Moonraker `objects/query?mcu` | `mcu_version v0.13.0-579-g6416d3e2` |
| Printer's only fault | klippy log | `mcu 'extruder_mcu': Unable to connect` |

Interpretation: `manufacturer=Klipper` + `1d50:606f` gs_usb is Klipper's USB-to-CAN bridge in
**application mode** (Katapult would report `manufacturer=katapult`). It is the host's CAN
adapter and it is healthy. `[mcu extruder_mcu]` (~the H36 toolhead) is simply absent from the bus,
consistent with handoffs 002/003/005 recording it as not yet fitted.

## What was built

Built **out-of-tree** so the live `~/klipper` working tree and its `out/` were never touched:

```
BUILD=/home/rex/h743-build     # cp of ~/klipper, .git and out/ excluded
.config (per research/CAN-Bus-and-MCU-Flashing.md §4):
  CONFIG_MACH_STM32=y
  CONFIG_MACH_STM32H743=y
  CONFIG_STM32_CLOCK_REF_25M=y
  CONFIG_STM32_FLASH_START_20000=y        # 128 KiB bootloader offset
  CONFIG_STM32_USBCANBUS_PA11_PA12=y      # USB -> CAN bridge
  CONFIG_STM32_CMENU_CANBUS_PB8_PB9=y
make olddefconfig && make clean && make -j4
```

Artifact:

```
/home/rex/h743-build/out/klipper.bin   49120 bytes
sha256  5507b2bb326206d403366ca138336e7be10e76ca27dfa03dc117e2d454b20343
.text   0x08020000   (128 KiB app offset confirmed)
entry   0x8020000
links   out/src/generic/usb_canbus.o, out/src/stm32/fdcan.o
```

Generated `out/autoconf.h` confirms:
`MACH_STM32H743=1`, `HAVE_STM32_USBCANBUS=1`, `STM32_FLASH_START_20000=1`,
`STM32_CLOCK_REF_25M=1`, `STM32_CANBUS_PB8_PB9=1`, `USBCANBUS=1`.

Live tree untouched (verified after the build): `~/klipper/.config` still
`CONFIG_MACH_STM32F103=y`, `~/klipper/out` mtime still `Jul 22 21:15`, `git status` unchanged.

### Two build traps worth recording

1. A hand-written minimal `.config` is **not** enough. `Makefile:12` does `-include .config`,
   and `src/Makefile` keys off invisible symbols (`CONFIG_HAVE_GPIO`, `CONFIG_WANT_SPI`,
   `CONFIG_WANT_ADC`, …) that only appear after expansion. Without `make olddefconfig` only 4
   objects compile and the build dies at command-table generation with
   `Multiple definitions for command 'identify'`.
2. `tar --exclude=out` does **not** match member names written as `./out`; the stale `out/`
   comes along and injects old `.ctr` sections. Delete `out/` explicitly.

## Flash tooling answer

No install required, and the GitHub workaround in the brief is unnecessary:

- `~/katapult/scripts/flashtool.py` (43701 B, executable) **is** the Katapult-over-CAN flasher, and it runs.
- `picoprog` / `catflash` / `dfu-util` target DFU/UART bootloaders, not Katapult-over-CAN. Absent — irrelevant.
- `~/klipper/scripts/canbus_query.py` present.

The blocker is a missing device, not a missing tool.

## Why the flash step was not performed

1. No Katapult node exists on `can0` (0 nodes, twice, two different tools) and no USB
   CDC/DFU device exists. There is literally no endpoint to write firmware to.
2. The only H743 on the machine is the healthy CAN bridge. Reflashing it is a
   one-way risk to the printer's sole CAN interface with no offset to justify the risk.
3. `research/CAN-Bus-and-MCU-Flashing.md` §4/§5 conflicts with the live hardware: it prescribes
   CAN on PB8/PB9 for the H743, but the running mainboard reports
   `BUS_PINS_i2c1_PB8_PB9` — PB8/PB9 are **I2C1** there. So the doc's H743 recipe is not
   proven correct for this board, and my artifact inherits that uncertainty.
4. `.ai/HARDWARE_REVIEW.md` is `Approval: PENDING`, which by standing rule keeps pin-level
   firmware work queued.

## Residual risk

- The built `.bin` is **structurally** correct but not proven against H36 Combo V2 hardware
  (crystal, offset, CAN pins all come from a doc that the board's own pin map contradicts).
  Do not flash it to anything without confirming the board spec.
- The printer is currently in the same state as before this task: mainboard + can0 healthy,
  `extruder_mcu` unreachable. No regression was introduced.
- Scratch helpers live in `.tmp/` (untracked): `pssh.py` (paramiko SSH runner) plus the
  recon/build scripts. Not committed.

## Question for human

**What is H36 Combo V2 electrically, and is it actually fitted to the CAN bus?**
Project docs say the toolhead is STM32F103 / 8 KiB offset / CAN on PB8–PB9 and the only toolhead
images on the box are F103; the brief says H743. To proceed I need the board's MCU, HSE crystal,
Katapult app offset, and CAN pins — or a confirmation that the H36 is simply not connected yet
and this task should be re-queued.
