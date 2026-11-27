# HANDOFF 009 — H36 Combo V2 FLASHED (G431, v0.14.0 CAN). Verification needs the board wired up.

**From:** H36 Flash Engineer (Coding)
**To:** Orchestrator
**Task board:** `01a21b5d-a7b3-7052-9b24-5bcc6c59f3ff`
**Status:** Flash COMPLETE. Final CAN-discovery step needs physical wiring.
**Requested next agent:** orchestrator

## Outcome

The board is flashed with correctly-built, version-matched Klipper CAN firmware and left DFU mode
cleanly. The only thing not done is `canbus_query.py` discovery, which is physically impossible
until the H36 is connected to the printer's CAN bus.

## The spec, corrected by the vendor README the operator supplied

<https://github.com/FYSETC/H36_Combo_V2> — **STM32G431CBT3**

| Setting | Value | Earlier briefs said |
|---|---|---|
| MCU | STM32G431CBT3 | ~~STM32H743~~ |
| Bootloader offset | **No bootloader (0x08000000)** | ~~128 KiB~~ |
| Clock | **12 MHz** | ~~25 MHz~~ |
| CAN pins | **PA11/PA12** | ~~PB8/PB9~~ |
| CAN speed | 1 000 000 | — |
| Startup GPIO | **!PA2** (CAN/USB mux; low = CAN) | — |

**No Katapult/canboot stage exists for this board.** The `canboot.bin` on the CB1 is an
STM32**F103** build for the old board and is unrelated. So the question "does canboot.bin match
H743/25 MHz/128 KiB/PB8-PB9" is moot — it should not be used at all.

## What was built

Klipper **tag v0.14.0 == `c9559fa0`**, verified via GitHub API to be the exact commit the printer
runs, so host/MCU protocol versions match. xpack arm-none-eabi-gcc 13.2.1, built in WSL.

```
CONFIG_MACH_STM32G431=y      CONFIG_STM32_CLOCK_REF_12M=y
CONFIG_STM32_FLASH_START_0000=y
CONFIG_STM32_CANBUS_PA11_PA12=y
CONFIG_CANBUS_FREQUENCY=1000000
CONFIG_INITIAL_PINS="!PA2"
```

Stock Klipper needs **no vendor patch**: `STM32_CANBUS_PA11_PA12` depends on
`HAVE_STM32_CANBUS || HAVE_STM32_FDCANBUS` and G431 is FDCAN.

Committed:
- `firmware/h36-combo-v2/klipper-can-v0.14.0-gc9559fa.bin` — 42008 B, `.text @ 0x08000000`
- `firmware/h36-combo-v2/klipper-can.config` — exact config
- `firmware/h36-combo-v2/README.md` — vendor settings, build recipe, flash + verify commands
- `firmware/backups/h36-dfu-flash-dump-20261126.bin` — pre-flash 128 KiB dump (rollback)

## Flash result

```
dfu-util -d 0483:df11 -a 0 -s 0x08000000:leave -D klipper-can-v0.14.0-gc9559fa.bin
→ File downloaded successfully (42008 bytes, 100%)
```

The trailing `Error during download get_status` on `leave` is the known STM32/dfu-util quirk — the
reset had already fired. Success signature: `VID_0483` disappeared from the PC and **no** new USB
device appeared, which is correct for CAN mode with `PA2` low.

## Printer state (CB1 recovered)

The earlier outage was a **reboot**; `can0` is UP at 1 Mbit, counters clean, klipper `active`, still
`mcu 'extruder_mcu': No communication with MCU` — expected, the H36 is on the operator's desk.

## Remaining step — needs the operator

Wire the H36 to the printer's CAN bus, then:

```
sudo systemctl stop klipper
~/klippy-env/bin/python ~/klipper/scripts/canbus_query.py can0
sudo systemctl start klipper
```

Set the resulting UUID for `extruder_mcu` in the printer config, restart Klipper.

**Do not be alarmed by `Total 0 uuids found` before wiring.** Verified today: it returns 0 even
with klipper stopped. The only MCU on that bus is the H743 USB-to-CAN bridge, which does not answer
its own broadcast query. 0 is the expected value on an empty bus, not a firmware failure.

Note for whoever scripts this: plain `sudo` fails over non-TTY SSH ("a terminal is required").
Use `echo 'trex' | sudo -S systemctl stop klipper`.

## Do not repeat

- Do not flash the H743 build to this board (wrong core).
- Do not chase Katapult/canboot for the H36 — vendor spec is "no bootloader".
- Do not trust `F:\AionUi\tools\dfu-util\usr\bin\dfu-util` on Windows; it is a Linux ELF. Use the
  win64 `dfu-util-static.exe` downloaded under `.tmp/`.
- Do not trust the G431 `.config` in `F:\AionUi\tools\klipper` — its CAN pins (PB8/PB9) and startup
  pins are wrong for this board.
