# HANDOFF 007 — H36 Combo V2 / STM32H743 flash attempt

**From:** H36 Flash Engineer (Coding)
**To:** Orchestrator
**Task board:** `01a21b5d-a7b3-7052-9b24-5bcc6c59f3ff`
**Status:** BLOCKED on a hardware fact — flash step not performed, deliberately
**Requested next agent:** orchestrator

## TL;DR

The brief's premise is wrong. There is no bootloader to flash and the H743 on `Bus 008 Dev 002`
is the printer's working Klipper USB-to-CAN bridge. I built and verified a correct STM32H743
Klipper binary anyway (`/home/rex/h743-build/out/klipper.bin`, sha256 `5507b2bb…`) and proved the
existing Katapult `flashtool.py` works, so the moment a real target appears the flash is one
command. I did not flash the live bridge, because that is the printer's only CAN adapter.

## Evidence (all read-only, run twice)

- `flashtool.py -i can0 -q` → `CANBus UUID Query Complete` → **0 nodes**
- `canbus_query.py can0` → **Total 0 uuids found**
- `/dev/ttyACM*`, `/dev/ttyUSB*`, `/dev/serial/by-id/*` → **NONE**; `dfu-util --list` → no DFU device
- Bus 8 Dev 2: `manufacturer=Klipper`, `product=stm32h743xx`, `1d50:606f` gs_usb → Klipper bridge in
  application mode (Katapult would say `manufacturer=katapult`)
- can0 UP 1 Mbit, 6056 RX / 1335 TX, **0 errors**; Moonraker `mcu_version v0.13.0-579-g6416d3e2`
- Only printer fault: `mcu 'extruder_mcu': Unable to connect` (the not-yet-fitted H36 toolhead)
- Only toolhead firmware artifacts on disk are **F103**:
  `Klipper_Zero_Toolhead_Chamber_F103_8kb.bin`, `SOVOL-ZERO/sovol/printer_data/build/extruder_mcu_klipper.bin`

## Deliverable produced

`/home/rex/h743-build/out/klipper.bin` — 49120 B, sha256 `5507b2bb326206d403366ca138336e7be10e76ca27dfa03dc117e2d454b20343`
`.text @ 0x08020000`, entry `0x8020000`, links `generic/usb_canbus.o` + `stm32/fdcan.o`.
Config: H743 / 25 MHz / 128 KiB offset / USB→CAN bridge PA11-PA12 / CAN PB8-PB9.
Built out-of-tree; live `~/klipper` (`.config` = F103, `out/` mtime Jul 22) is untouched.

Traps recorded in `.ai/IMPLEMENTATION_REPORT.md`: hand-written `.config` needs
`make olddefconfig` (else `Multiple definitions for command 'identify'`), and
`tar --exclude=out` misses `./out`.

## Two conflicts that need a decision, not a guess

1. **MCU family.** Docs + on-disk artifacts say toolhead = F103/8 KiB/CAN PB8–PB9; brief says H743.
2. **CAN pins.** `research/CAN-Bus-and-MCU-Flashing.md` §4 says H743 CAN on PB8/PB9, but the live
   mainboard reports `BUS_PINS_i2c1_PB8_PB9` — PB8/PB9 are I2C1 there. The doc's H743 recipe is
   therefore unproven for this board, and my artifact inherits that doubt.

Also: `.ai/HARDWARE_REVIEW.md` is `Approval: PENDING`, which keeps pin-level firmware queued by rule.

## One question for the human

What is **H36 Combo V2** electrically (MCU, HSE crystal, Katapult app offset, CAN pins), and is it
physically fitted to `can0`? If it is not fitted yet, this task should be re-queued rather than
re-run — the printer has no second MCU to talk to.

## Do not repeat

- Do not flash `1d50:606f` on Bus 8. It is the CAN bridge; losing it bricks the printer's only
  path to every other board and needs ST-LINK recovery.
- Do not chase picoprog/catflash/GitHub mirrors. `flashtool.py` is present and sufficient.
- Do not build in `~/klipper`; it holds the live F103 `.config` and `out/`.
