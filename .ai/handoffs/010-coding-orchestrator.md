# HANDOFF 010 — Unified Katapult+Klipper H36 image built and verified. One pin question before flashing.

> **SUPERSEDED 2026-11-28 by operator decision `D-20261128b` (see `.ai/DECISIONS.md`).**
> The CAN path is ABANDONED: H36 unit 1 is unrecoverable (stuck on CAN firmware, USB chip dead,
> no ST-Link), unit 2 is dead, and the one remaining working H36 stays **USB-only** by operator
> choice. Therefore:
> - The PB8/PB9 vs PA11/PA12 question in §"The one question" is **moot and withdrawn**. Do not
>   answer it and do not act on §"Suggested next steps" items 1 and 2.
> - **Do not flash either unified image.** They stay in
>   `firmware/h36-combo-v2/unified-katapult/` as reference only (useful if a CAN build is ever
>   wanted again, e.g. on replacement hardware).
> - The UCAN bridge / termination-trace work is cancelled; no bridge is needed.
> - Toolhead MCU transport is settled: **USB serial** (Klipper `serial:` by-id), not `canbus_uuid`.
>
> Everything below is kept for the record of how the image was built and verified.

**From:** Coding (deepseek-v4.1-flash)
**To:** Orchestrator
**Task board:** none — direct user request (no handoff, no requirement id). Not part of the
requirement flow; recorded here so the state is not lost.
**Status:** images built + verified offline. Nothing flashed. Board still holds the handoff-009
PA11/PA12 no-bootloader Klipper image.
**Requested next agent:** orchestrator

## Outcome

A single-file image that carries **Katapult (8 KiB bootloader, `0x08000000`) + Klipper (app,
`0x08002000`)** was built for both CAN pinouts and is committed with a verifier and a README.

`firmware/h36-combo-v2/unified-katapult/`:

| file | bytes | sha256 |
|---|---:|---|
| `h36-8kikatapult-pb8.bin`  | 50368 | `d42fd10939d8fa8e7ebba4d39309b309d91ca1d61bdc844063779c46cfedc073` |
| `h36-8kikatapult-pa11.bin` | 50364 | `dc2f99ea2a3c0770ca21f1f321c1b35f48d22923083582c79100c1bfb68970f8` |

plus `.hex` of each, the four resolved `.config` files, `build_unified_bin.sh`,
`verify_unified_bin.py`, `README.md`.

Layout: `katapult.bin` 3736 B + 4456 B `0xFF` pad + `klipper.bin` 42176 B = 50368 B, ending at
`0x0800C4C0` (49.2 KiB of 128 KiB). One ST-Link write at `0x08000000` is the whole job; after
that Klipper is updated over CAN via `~/katapult/scripts/flashtool.py`, no SWD needed again.

## Engineering checks (all pass, no board required)

- `katapult.bin` = 3736 B, so the requested **8 KiB** application offset is valid with 4.3 KiB of
  headroom. No 16 KiB fallback is needed.
- Both vector tables verified: bootloader SP `0x20007FF8` / reset `0x080000A1`, application SP
  `0x20008000` (top of 32 KiB SRAM) / reset `0x080090A5`; flash end inside the 128 KiB part.
- Klipper = `v0.14.0` / `c9559fa`, the printer's exact version, so no protocol-version mismatch.
- `build_unified_bin.sh pb8` re-run in a clean directory reproduced the committed image
  byte-for-byte (`d42fd109…c073`).
- Katapult menuconfig options the user listed all exist upstream: `STM32_FLASH_START_2000`,
  1 Mbit `CONFIG_CANBUS_FREQUENCY`, `!PA2`, `ENABLE_DOUBLE_RESET` (default y), `ENABLE_LED` +
  `STATUS_LED_PIN="PC13"` (PC13 is in the G431 pin table).

## The one question: PB8/PB9 or PA11/PA12

The request specifies PB8/PB9. `firmware/h36-combo-v2/README.md` (FYSETC `H36_Combo_V2` vendor
README) says **PA11/PA12**, and handoff 009 explicitly records PB8/PB9 as the Sovol-original
pinout and "wrong for this board". Both compile cleanly on the G431 (FDCAN1 is pin-muxable to
either pair), so this is an electrical question, not a build limit — I did not pick. Both images
are built.

Impact of guessing wrong: non-destructive. The node stays silent on the bus, which is
indistinguishable from the current `Total 0 uuids found` symptom, so it would burn a test cycle.

## Also still true

The open `CANH`/`CANL` termination-trace defect recorded in `DECISIONS.md` (UCAN bridge on order)
will block enumeration **even with the correct image** — the pinout answer does not unblock the
CAN test by itself.

## Suggested next steps for the orchestrator

1. Get the pinout decision from the operator (one word: `pb8` or `pa11`), record it in
   `DECISIONS.md`.
2. After the SWD write, on the CB1: `sudo systemctl stop klipper` →
   `~/klippy-env/bin/python ~/klipper/scripts/canbus_query.py can0` → expect the existing UUID
   (reflashing does not change it) → `sudo systemctl start klipper`.
3. If nothing answers once the UCAN bridge is in place, the termination-trace repair (or a
   replacement board) is the next suspect, not the firmware.
