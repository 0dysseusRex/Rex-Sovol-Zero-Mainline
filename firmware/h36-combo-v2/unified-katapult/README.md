# H36 Combo V2 — all-in-one image (Katapult bootloader + Klipper), 8 KiB bootloader offset

> **REFERENCE ONLY — DO NOT FLASH (2026-11-28).**
> Operator decision `D-20261128b` (`.ai/DECISIONS.md`) abandons the CAN path: the leftover working
> H36 stays **USB-only**, the other units are dead. So this image is **not** to be written to any
> board, and the PB8/PB9 vs PA11/PA12 question below is withdrawn. Kept as a build recipe in case a
> CAN toolhead is ever wanted again on replacement hardware.

One `.bin` (or `.hex`) that contains **both** firmwares, in the order the MCU expects them, so a
single SWD write with an ST-Link v2 puts a working toolhead MCU on the board — no DFU step, no
CAN-bootloader step, no "flash Klipper through Katapult" round trip.

```
0x08000000 +----------------------+  <- reset vector the CPU boots from
           | katapult.bin  3736 B |     Katapult bootloader, linked at 0x08000000
0x08000E98 +----------------------+
           | 0xFF padding 4456 B  |     rest of the 8 KiB bootloader window
0x08002000 +----------------------+  <- Katapult application slot (8 KiB offset)
           | klipper.bin  42176 B |     Klipper, linked at 0x08002000
0x0800C4C0 +----------------------+     end (49.2 KiB of 128 KiB used)
```

`katapult.bin` is only 3.6 KiB, so the 8 KiB window has 4.3 KiB of headroom — the 8 KiB
application offset is comfortably valid for this configuration.

## Artifacts

| file | bytes | sha256 |
|---|---:|---|
| `h36-8kikatapult-pb8.bin`  | 50368 | `d42fd10939d8fa8e7ebba4d39309b309d91ca1d61bdc844063779c46cfedc073` |
| `h36-8kikatapult-pb8.hex`  | 141711 | `9f2683f1302936233bf1584c5b4bbf311ee8207b0e84088b49d11f0d9c4d646f` |
| `h36-8kikatapult-pa11.bin` | 50364 | `dc2f99ea2a3c0770ca21f1f321c1b35f48d22923083582c79100c1bfb68970f8` |
| `h36-8kikatapult-pa11.hex` | 141703 | `e1d3b5d7d589373f835da6b0c68723949547fa3ee2304813c2f4d7f1ac62b8cc` |

- **`-pb8`** — CAN on **PB8/PB9** (what the request asked for).
- **`-pa11`** — CAN on **PA11/PA12**, which is what the FYSETC `H36_Combo_V2` README says this board
  uses and what every earlier build in this repo used (`.ai/handoffs/009`, `DECISIONS.md`
  D-20261007/D-20261128). See "Pinout" below before choosing.

Both are otherwise identical: STM32G431, 12 MHz crystal, 1 Mbit CAN, `!PA2` at startup, Klipper
`v0.14.0` (`c9559fa`) — the version the printer is running.

## Menuconfig settings that were used

Katapult (`Arksine/katapult` @ `3b973a4`):

| option | value |
|---|---|
| Micro-controller Architecture | STMicroelectronics STM32 |
| Processor model | STM32G431 |
| Build Katapult deployment application | **8 KiB bootloader** (`CONFIG_STM32_FLASH_START_2000`) |
| Clock Reference | 12 MHz crystal |
| Communication interface | CAN bus (on PB8/PB9) — or PA11/PA12 for `-pa11` |
| CAN bus speed | 1000000 |
| Application start offset | 8 KiB (`FLASH_APPLICATION_ADDRESS=0x08002000`) |
| GPIO pins at startup | `!PA2` |
| Support bootloader entry on double click | On (`CONFIG_ENABLE_DOUBLE_RESET=y`, default) |
| Enable status LED | On, `CONFIG_STATUS_LED_PIN="PC13"` (`CONFIG_ENABLE_LED=y`) |

Klipper (`~/h36klipper` @ `c9559fa`, v0.14.0):

| option | value |
|---|---|
| Micro-controller Architecture | STMicroelectronics STM32 |
| Processor model | STM32G431 |
| Bootloader offset | **8 KiB bootloader** (`CONFIG_STM32_FLASH_START_2000`) |
| Clock Reference | 12 MHz crystal |
| Communication interface | CAN bus (on PB8/PB9) — or PA11/PA12 for `-pa11` |
| CAN bus speed | 1000000 |
| Optimize stepper code for "step on edges" | on (`CONFIG_WANT_STEPPER_OPTIMIZED_BOTH_EDGE`) |
| GPIO pins at startup | `!PA2` |

The exact resolved `.config` for every variant is committed next to this file
(`katapult-pb8.config`, `katapult-pa11.config`, `klipper-pb8.config`, `klipper-pa11.config`).

## Flashing with an ST-Link v2

The image is a plain binary for address `0x08000000`. The board must be powered and connected
over SWD (3V3, GND, SWDIO, SWCLK; NRST if the probe asks for it).

`st-flash` (stlink-tools):

```
st-flash --reset write h36-8kikatapult-pb8.bin 0x08000000
```

`STM32CubeProgrammer` CLI:

```
STM32_Programmer_CLI -c port=SWD -w h36-8kikatapult-pb8.bin 0x08000000 -v -rst
```

`STM32CubeProgrammer` GUI: *Erasing & Programming* → file `h36-8kikatapult-pb8.bin`,
start address `0x08000000`, tick *Verify*, *Run after programming*.

`OpenOCD`:

```
openocd -f interface/stlink.cfg -f target/stm32g4x.cfg \
        -c "program h36-8kikatapult-pb8.bin 0x08000000 verify reset exit"
```

The `.hex` files carry the same start address in-band and can be used instead of the `.bin`
wherever a hex is accepted.

After the write the toolhead boots Katapult first, which immediately jumps into the Klipper
application at `0x08002000` — the board behaves like a normal Klipper CAN node straight away.
Double-clicking reset re-enters Katapult, and `~/katapult/scripts/flashtool.py` can then update
Klipper over CAN forever after; **SWD is only needed for this first write**.

## First boot / host side

1. Bring the node up on the printer's CAN interface (host side, unchanged):
   ```
   ~/katapult/scripts/flashtool.py -i can0 -q          # sees the node if it stays in Katapult
   ~/klippy-env/bin/python ~/klipper/scripts/canbus_query.py can0
   ```
2. The UUID does **not** change when an MCU is reflashed; the existing
   `[mcu extruder_mcu] canbus_uuid:` in `printer.cfg` stays valid.
3. `Klipper` must be restarted on the host after the toolhead starts answering:
   `sudo systemctl restart klipper`.

## Reproduce / rebuild

```
./build_unified_bin.sh pb8     # or: pa11, all
```

Script assumptions (override with `KLIPPER_SRC=` / `KATAPULT_SRC=`):

- `arm-none-eabi-gcc` on `PATH` (built here with 13.2.1; 10.3 also works).
- `~/h36klipper` — Klipper checkout at the printer's version.
- `~/katapult` — Katapult checkout.

Output lands in `./out/`. Klipper version drift is the usual reason "a build that used to work
suddenly reports a firmware mismatch": the MCU binary and the host `~/klipper` must be the same
commit.

## Verify an image without hardware

```
python3 verify_unified_bin.py h36-8kikatapult-pb8.bin \
        --boot out/katapult-pb8.bin --app out/klipper-pb8.bin
```

Checks both vector tables (SP inside the 32 KiB SRAM window, reset vector a Thumb address inside
the right flash range), that the padding before `0x2000` is erased, that the bootloader is not
larger than 8 KiB, that the application really starts at `0x2000`, and that the image fits the
128 KiB part. Current committed images pass:

```
bootloader SP    : 0x20007FF8      application SP   : 0x20008000
bootloader reset : 0x080000A1      application reset: 0x080090A5
padding          : 0xFF up to 0x2000 (no bootloader overrun)
bootloader match : OK (3736 bytes) application match: OK (42176 bytes @ 0x08002000)
PASS - image layout is consistent
```

## Pinout — pick one before flashing

The request specifies **CAN bus on PB8/PB9**. Two facts in this repo disagree with that:

- `firmware/h36-combo-v2/README.md` (FYSETC `H36_Combo_V2` vendor README): CAN on **PA11/PA12**.
- `.ai/handoffs/009-coding-orchestrator.md` and `DECISIONS.md`: the H36 was built and flashed with
  **PA11/PA12**, and PB8/PB9 was recorded as the *Sovol original toolhead* pinout that was
  explicitly called out as wrong for this board.

Both pinouts compile cleanly on the G431 (FDCAN1 can be routed to either pin pair, `AF9`), so the
choice is electrical, not a build limit:

- If the board really is `H36 Combo V2` per the FYSETC README → flash **`-pa11`**.
- If the board has been re-wired / is a different revision that brings FDCAN1 out on PB8/PB9 →
  flash **`-pb8`**.

Flashing the wrong pinout is not destructive — the node simply never answers on the bus (the same
"Total 0 uuids found" symptom) and the other image can be written over it.

The unrelated defect recorded in `DECISIONS.md` (open `CANH`/`CANL` trace to the termination
resistors on both tested boards, UCAN bridge on order) will still prevent enumeration **even with
the correct image**, so expect to test with the UCAN bridge in place.
