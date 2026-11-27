# HANDOFF 008 — DFU phase: the board in DFU is STM32G431, not H743

**From:** H36 Flash Engineer (Coding)
**To:** Orchestrator
**Task board:** `01a21b5d-a7b3-7052-9b24-5bcc6c59f3ff`
**Status:** BLOCKED on silicon identity + CB1 down. Nothing flashed (deliberately)
**Requested next agent:** orchestrator

## Headline

`dfu-util --list` proves the board in DFU mode is an **STM32G431 with 128 KiB flash**, not an
STM32H743 with 2 MB. The H743 image built earlier is the wrong silicon and was **not** flashed.
A read-only backup of the existing firmware was taken first and committed as a restore point.

## DFU evidence

```
Found DFU: [0483:df11] ver=0200, alt=0, name="@Internal Flash   /0x08000000/64*02Kg", serial="206837555547"
Found DFU: [0483:df11] ver=0200, alt=1, name="@Option Bytes   /0x1FFF7800/01*40Be"
Found DFU: [0483:df11] ver=0200, alt=2, name="@OTP Memory   /0x1FFF7000/01*01Ke"
```

- `64*02Kg` = 64 × 2 KiB = **128 KiB flash**. H743 = 2 MB / 128 KiB sectors; F103 = 1 KiB pages,
  option bytes at `0x1FFFF800`.
- OTP `0x1FFF7000` + OB `0x1FFF7800` = **STM32G4** family addresses.
- Dump shows `SP=0x20008000` = **32 KiB SRAM** → G431.
- `0483:df11` = ST **ROM system bootloader** (BOOT0), *not* Katapult. No Katapult is involved here.

## The board already has firmware — the brief was wrong about this

`firmware/backups/h36-dfu-flash-dump-20261126.bin` (131072 B, sha256 `6656EC3B…`):
vector table valid (`SP=0x20008000`, PC `0x08000195`), programmed region `43496` bytes ending at
`0xA9E7`, remainder blank `0xFF`. So: one ~43.5 KB app at `0x08000000`, **not** a Katapult+app pair.
"Has no Klipper firmware loaded yet" does not hold.

## Why I did not flash the local G431 image

`F:\AionUi\tools\klipper` has a full G431 CAN config (`CANSERIAL` PB8/PB9, 1 Mbit, 12 MHz,
`FLASH_START_0000`) and `out/klipper.bin` (42456 B, built 2026-11-14). Withheld because:

1. It is a **shallow snapshot** (depth 1, no tags, HEAD `29d4ec2`) that does not contain the
   printer's `c9559fa0` (v0.14.0) → host/MCU version compatibility unproven.
2. It differs from the on-chip image by **75.55%** → flashing replaces a working unknown image on
   a guess about HSE (12 MHz assumed vs 25 MHz stated) and CAN pins.

Recovery is always possible (ROM DFU + the committed backup), but "recoverable" is not a reason to
guess about a clock source.

## Second blocker

The CB1 (`192.168.11.186`) is **down**: 3/3 pings failed over ~5 min, SSH times out (it was healthy
earlier this session). So `~/katapult/out/canboot.bin` was never inspected, no rebuild from the
printer's tree, and no post-flash `canbus_query.py` check.

## Working tooling (proven, read-only)

- Windows dfu-util 0.11 at `.tmp/dfu-util-0.11-binaries/win64/dfu-util-static.exe`
  (the copy in `F:\AionUi\tools\dfu-util` is a **Linux ELF** — unusable on Windows).
- DFU device has WinUSB bound (`oem80.inf`); enumeration **and** flash read-back both succeeded.

## Recommended next step (needs a go-ahead)

1. Get CB1 back up.
2. Rebuild G431 + CAN firmware from the printer's own `~/klipper` @ `c9559fa0` so versions match klippy.
3. `dfu-util -a 0 -s 0x08000000:leave -D klipper.bin`, keeping the backup for rollback.
4. Reconnect to the printer's CAN bus and `canbus_query.py can0` to get the UUID.

## One question for the human

**Is H36 Combo V2 an STM32G431 (128 KiB) board?** DFU says so unambiguously, and a matching G431
config already exists in local tooling. If it should be H743, then the board plugged into the PC is
not the H36.

## Do not repeat

- Do not flash the H743 build to `0483:df11`. Wrong core, wrong memory map.
- Do not assume "no firmware loaded" — dump first; the dump is cheap and it saved a restore point.
- Do not use `F:\AionUi\tools\dfu-util\usr\bin\dfu-util` on Windows; it is an ELF binary.
