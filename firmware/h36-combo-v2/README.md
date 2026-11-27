# H36 Combo V2 — firmware build & flash record

Board: **FYSETC H36 Combo V2**, `STM32G431CBT3`
Source of truth: <https://github.com/FYSETC/H36_Combo_V2/blob/main/README.md>

## Vendor Klipper settings (from the README)

| Setting | CAN mode (this build) | USB mode (not used) |
|---|---|---|
| Processor | STM32G431 | STM32G431 |
| Bootloader offset | **No bootloader (0x08000000)** | No bootloader |
| Clock reference | **12 MHz crystal** | 12 MHz crystal |
| Communication | **CAN bus on PA11/PA12** | USB on PA11/PA12 |
| CAN speed | **1000000** | — |
| GPIO at startup | **!PA2** | PA2 |

Hardware mux note (from `H36_combo_template.cfg`): the board has a **CAN/USB switch on PA2** —
driving it low enables the CAN transceiver. A CAN-mode build must therefore set `PA2` low at
startup, which is what `CONFIG_INITIAL_PINS="!PA2"` does. In CAN mode the board does **not**
enumerate on USB at all.

**No Katapult/canboot is involved.** The vendor's setting is "No bootloader": Klipper runs
directly at `0x08000000`. Updating later means re-entering ST ROM DFU (BOOT0), not `flashtool.py`.
(The `canboot.bin` on the CB1 is an STM32**F103** build, unrelated to this board.)

## Build recipe (reproducible)

Source: Klipper tag **v0.14.0** (= commit `c9559fa0`), which is exactly what the printer runs, so
host/MCU protocol versions match. Toolchain: xpack `arm-none-eabi-gcc` 13.2.1 (Linux).

`.config` (also stored here as `klipper-can.config`):

```
CONFIG_LOW_LEVEL_OPTIONS=y
CONFIG_MACH_STM32=y
CONFIG_MACH_STM32G431=y
CONFIG_STM32_CLOCK_REF_12M=y
CONFIG_STM32_FLASH_START_0000=y
CONFIG_STM32_CANBUS_PA11_PA12=y
CONFIG_CANBUS_FREQUENCY=1000000
CONFIG_INITIAL_PINS="!PA2"
```

```
git clone --depth 1 --branch v0.14.0 https://github.com/Klipper3d/klipper
make olddefconfig && make
```

Why `olddefconfig` is mandatory: `Makefile` does `-include .config`, and `src/Makefile` keys off
invisible symbols (`CONFIG_HAVE_GPIO`, `CONFIG_HAVE_STM32_FDCANBUS`, …). A hand-written minimal
`.config` without expansion compiles ~4 objects and then fails with
`Multiple definitions for command 'identify'`.

Notes: `STM32_CANBUS_PA11_PA12` depends on `HAVE_STM32_CANBUS || HAVE_STM32_FDCANBUS`; G431 has
FDCAN, so stock Klipper v0.14.0 builds this with **no FYSETC patch**.

## Result

```
klipper-can-v0.14.0-gc9559fa.bin   42008 bytes
sha256                            8F1372B9... (see commit / .ai/IMPLEMENTATION_REPORT.md)
.text                             0x08000000   entry 0x8000000
```

## Flash

```
dfu-util -d 0483:df11 -a 0 -s 0x08000000:leave -D klipper-can-v0.14.0-gc9559fa.bin
```

Preceded by a read-only backup of the previous content:
`firmware/backups/h36-dfu-flash-dump-20261126.bin` (sha256 `6656EC3B…`).

The `leave` step commonly reports `Error during download get_status` — harmless; the download has
already reported `File downloaded successfully`. The device disappearing from USB afterwards is
the expected success signal for CAN mode.

## Verification status

Flash: **done, 100% transfer, device left DFU.**
CAN discovery: **pending** — the board must be wired to the printer's CAN bus and the printer's
`can0` must be up (CB1 `192.168.11.186`, 1 Mbit).

```
sudo systemctl stop klipper
~/klippy-env/bin/python ~/klipper/scripts/canbus_query.py can0
sudo systemctl start klipper
```

Then put the UUID in the printer config for `extruder_mcu` and restart Klipper.

Observed on 2026-11-26 with the H36 *not* wired: `canbus_query.py can0` returns `Total 0 uuids
found`, and it returns 0 even with Klipper stopped. The only MCU on that bus is the H743
USB-to-CAN bridge itself, which does not answer its own broadcast query — so 0 is expected until a
real node is attached. Do not read that 0 as a firmware failure.
