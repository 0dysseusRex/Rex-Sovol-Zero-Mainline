# EBB36 Gen2 migration window — operator runbook (DRAFT)

**Status: DRAFT. Nothing in this document has been executed. It is a plan, and every step below is written to be
runnable by one person at the machine.**

> ## ⚠ Phase 1 is SUPERSEDED — read §10 first
>
> **2026-12-13, operator decision `D-20261208z`: the EBB36 Gen2 is on CAN, not USB.** It answers on `can0` as
> `canbus_uuid cd2e6e579199` while its USB-C is unplugged, so **Phase 1 (DFU → Katapult → USB by-id) is no longer the
> path** — Katapult is already on the board and the application already speaks CAN. The USB recipe is **archived, not
> deleted**, because it is the recovery path if the board ever has to be re-flashed.
>
> **§10 (appended) carries the CAN reality**: what is superseded, what replaces it, the config-pack pointer, and the
> Cartographer-V4-to-CAN flash card for the later window. The wiring sheet for the bench is now
> `ebb36-can-repin-map.md`, and the config changes are `ebb36-can-config/APPLY.md`.
>
> Two claims in the body below are **wrong** and are marked inline where they appear: §5.2's "delete the `[board_pins]`
> block" row (that block is the **mainboard** alias set — deleting it kills the display) and §9's "No CAN: USB is
> locked for this window".

| | |
|---|---|
| Target | replace the retired FYSETC **H36 Combo V2** toolhead with a **BTT EBB36 Gen2** (original plan: USB mode; **now CAN, `D-20261208z`**) |
| Host | BTT CB1 / Armbian, `192.168.1.250`, user `rex`, password `trex` (Mainsail on the same address) |
| Board on the toolhead after the swap | **STM32G0B1CBT6**, **CAN transport** (`canbus_uuid cd2e6e579199`, `D-20261208z`), Cartographer V4 on its own transport until it joins CAN |
| Load cell | `mulcmu/Plimsoll` **`mini_ads1220`** (ADS1220, no MCU) wired by soft-SPI, `~CS` strapped low, **R2** build |
| Decision basis | `D-20261208e … D-20261208x` (`.ai/DECISIONS.md`), research record `.ai/handoffs/030-coding-orchestrator.md` **§0.23 – §0.29** |
| Why the swap | the H36 was **retired by decision, not repaired** — shutdowns persisted through a new loom, hub power from
another source, and config changes (`D-20261208e`); the robustness battery against it was **cancelled** |
| Scope | **docs only.** This runbook changes no config by itself. Every config edit below is performed by the operator,
inside the window, with the snapshots this document tells you to take first |

**Citation convention.** `[§0.28.5]` means *section 0.28.5 of handoff 030*. `.ai/DECISIONS.md` rows are cited as
`[D-20261208u]`. The schematic is `sch36.pdf` (EBB36 Gen2, 5 sheets) and the relevant pages are named where they matter.
Anything I could not verify from a source is written **UNKNOWN** in bold, with a bench action next to it — do not fill
those in from memory at the machine.

---

## 0. Safety rules that apply to the whole window

> ### ⚠ BOXED — read these four before you touch anything
>
> 1. **Never have USB and CAN connected at the same time on the EBB36.** BTT's wiki states the combination can damage
>    the host side `[§0.23.1, §0.23.5]`. This window is **USB only**; the CAN jumper stays **out** for the whole job.
> 2. **Never flash a USB device showing `1d50:606f`.** That is the bootloader/bridge class we have burned days on. The
>    only two flash targets in this window are **`0483:df11`** (STM32 ROM DFU, first flash) and **Katapult's own CDC
>    device** after that `[§0.23.1]`.
> 3. **The EBB36's adapter board is mandatory and its Type-C cannot power the board** — 24 V must come in on the
>    **XT30** (`P8`). USB alone powers the MCU, not the heaters/fans `[§0.23.1]`.
> 4. **FAN0 and FAN2 voltage jumpers are in REVERSED pin order.** Set every fan jumper against the **silkscreen**, never
>    by assuming FAN2 mirrors FAN0. A wrong jumper is a **burn hazard**, not a performance issue `[§0.23.1, §0.24.9 Q5]`.

Two more that are not boxed but are absolute for this window:

- **The load cell must never be powered from the probe port.** `P4` pin 4 is `VPROBE`, which can be **24 V** depending
  on the `P5` jumper; feeding `U5` (the module's LDO) from there destroys it `[§0.24.4, §0.29.6.2]`. The module's 5 V comes
  from the **I²C port (`P6`)**.
- **Two sources on one node is forbidden.** After **MOD-1** the `mini_ads1220` is single-supply 5 V; it must **never** be
  plugged back into a Plimsoll host (which drives its own 3.3 V onto `J1.2`) without removing the strap `[§0.28.5]`.

---

## Phase 0 — pre-flight, paper and files (no hardware touched)

**Purpose:** know exactly what the live machine is, have a clean return path, and have the parts on the bench before
anything is unplugged.

### 0.1 Connect and record the live state

1. Reach the box: `ping 192.168.1.250`, then Mainsail in a browser. If the box is unreachable, **stop** — this window
   cannot be done blind.
2. Record, in your own notes, the **uptime** and the **klippy PID** before you start. (`uptime`; `pgrep -f klippy.py`.)
3. Record the **live config identity**: `sha256sum ~/printer_data/config/printer.cfg` and its byte size.

**Expected:** the accepted reference is **`6263e5de…`** with the 72 `#*#` lines written by the Cartographer model
`SAVE_CONFIG` `[D-20261208c]`.

### 0.2 Drift handling — the rule that keeps this honest

The sha **will not be** `6263e5de…` if anything was saved after that point, and *that is normal*:

- **A successful `BED_MESH_CALIBRATE` calls `save_profile("default")`, and klippy's `SAVE_CONFIG` then rewrites
  `printer.cfg` by itself** `[§0.18.5, §0.19.2 step 6]`. Any post-mesh sha change is **not** drift.
- `CARTOGRAPHER_CALIBRATE` does the same when its model block is saved `[§0.19.2 step 2]`.

So: **do not compare only the hash.** Compare *intent*:

| Check | How | Pass looks like |
|---|---|---|
| file exists and parses | `grep -c '^\[scanner model default\]' printer.cfg` | `1` |
| the mesh bounds fix survived | Moonraker `printer.configfile.settings` → `bed_mesh.mesh_min` | `[12.0, 20.0]` `[§0.18.5]` |
| the scanner pin fix survived | same object → the `[adxl345]` `cs_pin` | ends in `:PA0` `[§0.16]` |
| axis twist stays disabled | `grep -n axis_twist_compensation probe_pressure.cfg` | the line is **commented** `[D-20261208c]` |

If a check fails, **stop and record it** — do not "fix" it inside this window; the window is already large.

### 0.3 Snapshots (do this before any edit)

Take timestamped copies on the box, and keep the H36's config as a **named fallback file** — it is your rollback:

```bash
ts=$(date +%Y%m%d-%H%M%S)
cd ~/printer_data/config
cp printer.cfg              printer.cfg.pre-ebb36-$ts
cp cartographer.cfg         cartographer.cfg.pre-ebb36-$ts      # must NOT be edited this window
cp probe_pressure.cfg       probe_pressure.cfg.pre-ebb36-$ts    # must NOT be edited this window
cp moonraker.conf           moonraker.conf.pre-ebb36-$ts
cp -r Macro.cfg macros      macros.pre-ebb36-$ts 2>/dev/null
cp printer.cfg              printer.cfg.H36-fallback           # <-- rollback target, keep it
sha256sum printer.cfg cartographer.cfg probe_pressure.cfg > ebb36-window-shas-$ts.txt
```

**Acceptance for Phase 0:** all four pre-flight checks pass *or* are recorded as known drift, the snapshots exist, and
the H36 fallback file exists.

### 0.4 Tools and parts checklist (lay it out before you start)

- [ ] **EBB36 Gen2** board + its **mandatory 24 V adapter breakout** (XT30 in, heater screw terminals, fused)
- [ ] **USB-C cable** for the board (the adapter's Type-C **cannot** power the board — that port is for the *host* link)
- [ ] **30 AWG wire**, ~2 cm, for **MOD-1** (fine enough for a SOT-23 lead)
- [ ] **7-wire harness stock** (~10–15 cm finished length) + one **2×6, 2.00 mm** female-pitch plug kit for `J1`
      (2.00 mm pitch is **certain** — `J1`'s footprint is `Connector_PinSocket_2x06_P2.00mm` `[§0.28.1]`)
- [ ] **One 5-pin plug** for the probe port `P4` (see Phase 3 — the sensor and the MISO share it)
- [ ] Soldering **iron** — **not hot air** (both reworks are on the *bottom* face behind the ADC) `[§0.28.2 step 1]`
- [ ] Solder wick / flux / scalpel for cutting the factory `JP2` bridge
- [ ] **Multimeter** with continuity + DC volts, fine probes
- [ ] **Current-limited bench supply** (5 V, 100 mA limit) for the module's first power-up
- [ ] **Calipers** — for the **`P4` probe-port pitch**, which is **UNKNOWN** in the schematic (symbol grid only).
      Assume **2.54 mm** and confirm on the board `[§0.29.6.5 item 1]`
- [ ] Camera/phone: **photograph `JP2` and `J1` before you touch them** `[D-20261208o]`
- [ ] Wire labels or coloured tape (the harness is colour-coded in Phase 3 — use it)
- [ ] All **old H36 parts retained** (board, loom, the H36-specific adapters) — the rollback in §7 needs them

**Not needed / not in scope:** no external 3.3 V LDO (`MOD-1` is approved and the alternative was explicitly not
priced, `[D-20261208u]`), no second wire from the MMU unit (MMU is a future project), no CAN adapter.

---

## Phase 1 — board preparation, off the toolhead

**Do this on the bench with the board in hand, not on the machine.**

### 1.1 Decide and record the factory state

The EBB36 Gen2's factory firmware state is **UNKNOWN** — no source says whether it ships blank, with BTT's bootloader,
or with Katapult `[§0.23.1]`. So: **treat first bring-up as a DFU job** and prove the state by enumeration instead of
assuming it.

Plug the board's USB into the PC/bench (USB mode jumper **out**, no 24 V), then read it:

```bash
# Linux
lsusb; ls -l /dev/serial/by-id/
# Windows
#   Device Manager → Ports, or `usbipd list` / Zadig's list
```

| What appears | Meaning | Next |
|---|---|---|
| `0483:df11` | STM32 ROM DFU — blank or bootloader-less | §1.2 (DFU) |
| `1d50:6177` | **Katapult** CDC — bootloader already on | §1.3 (flash app only) |
| `1d50:614e`-class, name contains `stm32g0b1` | Klipper app already running | §1.4 (verify, don't flash) |
| nothing / `1d50:606f` | **stop** — wrong device or the forbidden class | re-check the cable and the jumper; do not flash |

### 1.2 First flash — DFU (`0483:df11`)

Per the esoterical guide as summarised in `[§0.23.1]`:

1. **Power off.** **Remove the USB/CAN jumper** (this selects USB mode — with it fitted you are in CAN and nothing
   enumerates over USB).
2. USB cable from the host to the **adapter board's Type-C**.
3. **Hold BOOT**, tap **RST**, count **5 s**, release BOOT → the board is in the ROM DFU.
4. Confirm `0483:df11` is present, then flash:

```bash
make flash FLASH_DEVICE=0483:df11        # from the built firmware tree
```

5. Re-plug; the device should come back on **Katapult's CDC** (§1.3).

### 1.3 Flash the application — Katapult, 8 KiB offset

The board's own menuconfig rows say `No bootloader` ⇒ app at `0x08000000`, and **`8KiB bootloader` (Katapult) ⇒ app at
`0x08002000`** `[§0.23.1]`. Our plan is the Katapult path (it is what every other MCU on this machine uses).

```bash
# build
cd ~/klipper
make menuconfig
```

In `menuconfig`:

| Setting | Value | Why |
|---|---|---|
| Micro-controller | **STM32** | |
| Processor model | **STM32G0B1** | the board's part, `STM32G0B1CBT6` `[§0.23.1]` |
| Bootloader offset | **8 KiB bootloader** | ⇒ app linked at `0x08002000` |
| Clock reference | **8 MHz crystal** (per BTT's sample/board) — **verify against the sample config's build hints** | wrong clock = no USB |
| Communication interface | **USB (on PA11/PA12)** | this window is USB only `[D-20261208h]` |

> **G0B1 difference to flag, not to guess.** The *shape* of the recipe is the G431/H36 family one we already use
> (Katapult first, then the app at `+0x2000`), and the `+0x2000` offset is confirmed by the EBB wiki's own menuconfig
> table. What I have **not** verified is the **exact Katapult board/profile name for G0B1 in our Katapult revision**, and
> the exact Klipper clock setting for this board revision — both are **UNKNOWN** until you open `menuconfig` and read
> the choices. Do not copy the H36's `.config` across; re-derive it from the choices above.

Flash Katapult first (same DFU target as §1.2 if the board is still blank), then flash the **application** through
Katapult over its CDC device. Keep the built `.bin`/`.elf` and note the git describe of the Klipper tree you built from
in your notes — the MCU version string must match the host later, and a mismatch is a support nightmare to reconstruct.

### 1.4 Verify the transport — by **serial**, never by port position

```bash
lsusb
ls -l /dev/serial/by-id/
udevadm info -q property -n /dev/ttyACM0 | grep -E 'ID_SERIAL|ID_VENDOR|ID_MODEL'
```

**Expected:** a `/dev/serial/by-id/usb-Klipper_stm32g0b1_<serial>-if00` node `[§0.23.5]`.

Record the **serial**. Key everything by serial: on this machine the hub's bus letter moves between boots (we have seen
`usb 6`, and earlier `1`, `4`, `5`), so a path like `/dev/ttyACM0` or `usb 6-1.2` is **never** stable — the by-id serial
is.

**Acceptance for Phase 1:** the board enumerates over USB as a **Klipper** `stm32g0b1` CDC device, the serial is written
down, and `lsusb` shows no `0483:df11` left behind (i.e. it is running the app, not sitting in DFU).

**Abort Phase 1 if:** it only ever appears as `0483:df11` after a normal power-up (bootloader not taking), it enumerates
as `1d50:606f`, or the by-id name does not contain `stm32g0b1` (wrong build). Do not proceed with a board you cannot
identify — nothing downstream can be debugged if the MCU identity is wrong.

---

## Phase 2 — `mini_ads1220` modifications (off the machine, module alone on the bench)

Two reworks, both already analysed from the operator's own KiCad project `[§0.28.1-§0.28.2, §0.28.5]`.

### 2.1 `JP2` — re-bridge 1–2 → 2–3 (the CS strap)

`JP2` is a 3-pad solder jumper on the **bottom** face, directly **behind** the ADC. Its pads are **known** (this is no
longer an inference — net names, the footprint name `…_Bridged12`, and the manufactured gerber all agree) `[§0.28.2]`:

| Pad | Net | Rings to |
|---|---|---|
| 1 | `/B6` | `J1` pin 3 **only** |
| **2** (the small **rectangle**) | `Net-(JP2-C)` | **`U1` pin 2 = the ADS1220's `~CS`** |
| 3 | `GND` | `J1.4` / `J1.5` / `J1.11` / `J3.2` / `U1.4` |

**Procedure** `[§0.28.2, definitive bench instruction]`:

1. **Photograph it first**, then identify the pads **with the meter** using the table above (beep test). Never work from
   the silkscreen: this part has **no printed pad numbers**, only the rectangular middle pad.
2. **Cut the factory 1–2 bridge** — flux + wick, or score the ~0.3 mm copper neck with a scalpel at a low angle.
   Iron ≈ **330 °C**, short dwell. **Iron, not hot air** (the ADC is on the other face).
3. **Verify the cut:** pad 1 ↔ pad 2 = **open** (> 1 MΩ).
4. **Bridge 2–3** with a single small solder blob across the 1.3 mm pitch. Add nothing else.
5. **Acceptance:**
   - pad 2 ↔ pad 3 (GND) = **0 Ω**
   - pad 2 ↔ pad 1 = **open**
   - pad 2 ↔ `U1` pin 2 = **0 Ω** (same net — this is the belt-and-braces check)
6. **It is forgiving:** if 2–3 is bridged *and* the factory 1–2 is still there, `U1.2` is still `GND` — the ADC still
   works, only `J1.3` is additionally grounded (the harness leaves it unconnected anyway). **There is no destructive
   failure mode in this rework**; the only bad outcome is "no change" `[§0.28.2 step 7]`.

*Why this is allowed at all:* TI **SBAS501** explicitly permits `~CS` tied permanently low for a single slave, frames
command/data by clock count, and self-resynchronises via an SPI timeout of **≈54.7 ms** `[§0.25.1-§0.25.4]`.

### 2.2 MOD-1 — the 3.3 V strap (`U5` pin 5 → `J1` pin 2)

**This is the blocking finding of the whole parse:** the board needs **two** supply rails, and the EBB36 can supply only
one of them `[§0.28.5]`.

| Rail | Pads | Fed by |
|---|---|---|
| `VBUS` = **5 V** | `J1.1`, `U5.1`/`U5.3`, `C6.1` | the harness |
| `+3.3VADC` (analog) | `U5.5`, `U1.12` AVDD, `U1.9` REFP0, `J3.1`, `C8/C10/C11/C12` | the on-board LDO |
| **`+3V3` (digital)** | **`J1.2`, `U1.13` DVDD, `C9.1` — and nothing else** | **the harness only** |

There is **no** resistor, jumper or net-tie between them, and the EBB36 has **no 3.3 V connector pin**. 5 V alone powers
the analog side and leaves the ADC's digital core dead.

**Do:** solder **one 30 AWG wire from `U5` pin 5** (the LDO's VOUT pad, ~1.3 × 0.6 mm) **to `J1` pin 2** (8.2 mm, the
shortest run). If the SOT-23 lead is too fine, **`J3` pin 1** is the same net and is a through-hole.

- **Verify before power:** `J1.2` ↔ `U5.5` = **0 Ω**.
- **Verify with power:** 5 V on `J1.1` ⇒ **3.3 V on `J1.2`** (and ~3.3 V on `J3.1`).
- **After MOD-1 the module is single-supply 5 V** and `J1.2` is **not used in the harness**.
- **Warning, repeat:** never re-stack this module on a Plimsoll host without removing the strap — two sources on one node.

### 2.3 Optional second ground

`J1` pin 11 is a second `GND` and can be used as a redundant ground wire. It is optional; if you add it, use it for
nothing else. Pin 5 is also `GND` (do not use both 4 and 5 *and* 11 as a substitute for a proper loom — one ground is the
return, the others are redundancy).

### 2.4 Post-mod continuity table (`J1` truth table — check every pin, both faces)

All twelve `J1` contacts, from the operator's PCB `[§0.28.1]`. In the right-hand column, "after mods" is what this build
expects:

| `J1` | Net | Role | Rings to | After Phase 2 |
|---|---|---|---|---|
| 1 | `VBUS` | 5 V in | `U5` VIN + EN, `C6.1` | harness **5 V** (red) |
| 2 | `+3V3` | 3.3 V logic in | `U1.13` DVDD, `C9.1` | **MOD-1 wire**, else **0 Ω to `U5.5`** |
| 3 | `/B6` | CS selector leg | `JP2.1` only | **isolated** (JP2 1–2 cut) — leave unwired |
| 4 | `GND` | ground | ground net | harness **GND** (black) |
| 5 | `GND` | ground | ground net | optional |
| 6 | `/B5` | **MOSI** → `U1.16` | `U1` pin 16 | harness MOSI (green) |
| 7 | `/D2` | **dead end** | nothing, 0 track segments | **do not wire** |
| 8 | `/B4` | **MISO** → `U1.15` | `U1` pin 15 | harness MISO (white) |
| 9 | `/D3` | **dead end** | nothing, 0 track segments | **do not wire** |
| 10 | `/B3` | **SCLK** → `U1.1` | `U1` pin 1 | harness SCLK (yellow) |
| 11 | `GND` | ground | ground net | optional 2nd GND |
| 12 | `/C13` | **`~DRDY`** → `U1.14` | `U1` pin 14 | harness DRDY (blue) |

**Orientation rule (unambiguous):** with the **ADC chip and the load-cell JST facing you, JST at the top**, pin 1 is the
**bottom-left** pad and it is **the only square (`roundrect`) pad** — the silkscreen also has a step-notch at that corner.
Turn the board over to solder `JP2` and the same pad is **bottom-right** `[§0.28.1]`.

**Row layout (the trap):** row A (`y = 47.48`) = **1, 3, 5, 7, 9, 11** = 5 V, `/B6`, GND, dead, dead, GND. Row B
(`y = 45.48`) = **2, 4, 6, 8, 10, 12** = 3.3 V, GND, MOSI, MISO, SCLK, DRDY. **Every SPI/DRDY signal is on one row and
every supply/GND on the other** — so a builder who "counts six pins along a row" lands on row B and wires 5 V to pin 2.

### 2.5 First power-up of the modded board, standalone

Bench supply, **5 V, current limit 100 mA**, into `J1.1` (5 V) and `J1.4` (GND), **nothing else connected**:

| Check | Expected |
|---|---|
| supply current, ADC not yet addressed | **well under 1 mA** |
| `J1.2` (and `J3.1`) | **≈3.3 V** `[§0.28.5]` |
| board temperature after 1 minute | cold |
| onboard run LED behaviour | **may look dim or off once the ADC is being talked to** — see note below |

> **Expected cosmetic, not a fault:** the phantom `cs_pin: extruder_mcu:PA2` in the config drives the **onboard red run
> LED** directly (`PA2` → `R23` 1.5 k → `D11`). Soft-SPI toggles CS far above flicker fusion, so **the LED will look dim or
> off while the load cell is streaming** `[§0.29.2, D-20261208w]`. Do not chase it.

**Acceptance for Phase 2:** the `J1` continuity table matches in every row that matters (1, 2, 4, 6, 8, 10, 11, 12),
`JP2` acceptance is met, and the standalone power-up gives 3.3 V on `J1.2` with a cold board.

**Abort Phase 2 if:** any rail-to-rail short appears (`J1.1`↔`J1.4` below ~100 Ω), `J1.2` reads **5 V** (MOD-1 not
isolating — that would mean the strap went to the wrong pad), or `U1` gets warm on the bench supply. Stop, photograph,
and do not connect it to the toolboard.

---

## Phase 3 — harness build

Seven conductors, four EBB36 landings. The table below is the **final** R2 table, unchanged by §0.29 `[§0.28.5]`.

| # | EBB36 pin | EBB36 landing | `J1` pin | Board net | ADS1220 pin | Klipper option | Colour |
|---|---|---|---|---|---|---|---|
| 1 | **5 V** | **I²C port (`P6`)** | **1** | `VBUS` | → `U5` VIN/EN | — (power) | **red** |
| 2 | **GND** | **I²C port (`P6`)** | **4** | `GND` | DGND | — (power) | **black** |
| 3 | **`PA7`** (port's `SCL`) | **I²C port (`P6`)** | **10** | `/B3` | 1 `SCLK` | `spi_software_sclk_pin` | **yellow** |
| 4 | **`PA6`** (port's `SDA`) | **I²C port (`P6`)** | **6** | `/B5` | 16 `DIN` (MOSI) | `spi_software_mosi_pin` | **green** |
| 5 | **`PB5`** | **probe port (`P4`) pin 3 = SERVOS** | **8** | `/B4` | 15 `DOUT` (MISO) | `spi_software_miso_pin` | **white** |
| 6 | **`PD0`** | **filament port** | **12** | `/C13` | 14 `~DRDY` | `data_ready_pin` | **blue** |
| 7 | — (software) | — | — | — | — | `cs_pin: extruder_mcu:PA2` — **phantom**, never wired | — |
| 8 | optional 2nd GND | I²C port | 11 | `GND` | DGND | — | black |

### 3.1 The `P4` sharing rule (new, from §0.29.6 — build ONE plug, not two)

`PB5` is the probe port's **SERVOS** pin, i.e. `P4` **pin 3** `[§0.29.6.1]`. The probe port's five pins are:

| `P4` pin | Net | This window | Future MMU sensor |
|---|---|---|---|
| **1** | `PROBE` (opto input) | **unused — reserve it** | **the toolhead filament sensor lands here** |
| **2** | `GND` | — | sensor GND |
| **3** | `SERVOS` = **`PB5`** | **load-cell MISO (white)** | leave free |
| **4** | `VPROBE` (jumper-selected 5 V / 24 V) | **do not use** (would be the sensor's 5 V later) | sensor 5 V, **`P5` in 1–2** |
| **5** | `GND` | — | sensor GND (alternative) |

**So build one 5-pin plug for `P4`:** pin 3 carries MISO now; pins 1/2/4/5 are populated-but-unused (or left as bare
contacts) so that the MMU-era sensor is a plug-in later, not a rebuild. `P4` pitch is **UNKNOWN** in the schematic —
**assume 2.54 mm, confirm with calipers** `[§0.29.6.5]`.

> **`P5` jumper, record this now:** `P5` pin 1 = **5 V**, pin 2 = `VPROBE`, pin 3 = **24 VIN** `[§0.29.6.2]`. Leave it
> **OUT** for this window (nothing on `P4.4`), and note that **jumper OUT is the *safe* state now but a silent
> stuck-"present" state for the future filament sensor** (§6 gate 0 covers it when the sensor arrives).

### 3.2 Harness construction

1. Cut seven wires ~10–15 cm finished; sleeve them and **label both ends with the colour code above**.
2. Crimp the `J1` contacts, then **fill or heat-shrink the six unused contacts** so that an off-by-one cannot seat.
3. **Check each wire to the `U1`/`U5` pin named in the table — not to the pad number.** This is mitigation (a) of the
   hazard map and it is the only check that catches a systematic row error `[§0.28.1]`.
4. Keep the bundle **away from the heater and the fan PWM** wires; if reads are noisy later, drop `spi_speed` to
   `128000` before changing anything else `[§0.28.5]`.

### 3.3 Continuity acceptance (per wire, both ends unplugged)

| Wire | From | To | Expected |
|---|---|---|---|
| red | `P6` 5 V contact | `J1.1` | **0 Ω** |
| black | `P6` GND contact | `J1.4` | **0 Ω** |
| yellow | `P6` SCL | `J1.10` | **0 Ω** |
| green | `P6` SDA | `J1.6` | **0 Ω** |
| white | `P4` pin 3 | `J1.8` | **0 Ω** |
| blue | filament-port contact | `J1.12` | **0 Ω** |
| all | 5 V ↔ GND, any pair | — | **open** |

> ### ⚠ BOXED — the mis-pin hazard map. Two of these destroy hardware.
> `J1` is a **2.00 mm, 2×6, unkeyed female socket**. The six ways this goes wrong, from the copper `[§0.28.1]`:
>
> | Case | What lands where | Result |
> |---|---|---|
> | **H-1 row swap** (harness 2 mm off, mating the other row) | 5 V → **`J1.2` = `+3V3` = `U1.13` DVDD** (abs max ≈3.6 V) | **`U1` destroyed — the most likely builder error** |
> | **H-2 end-for-end flip** (plug rotated 180°) | 5 V → `J1.12` = `U1.14 ~DRDY` **and** DRDY → `J1.1` = 5 V | **`U1` destroyed *and* an EBB36 GPIO destroyed** |
> | **H-3 column shift +1** | 5 V → `/B6` (inert); bus signals shifted | bus dead, **no rail damage** |
> | **H-4 column shift −1** | GND → **`J1.2` `+3V3`** | **after MOD-1 that is GND across the LDO output ⇒ `U5` destroyed** |
> | **H-5 wired from the front face's pin-1 convention** | mirror of H-2 | **fatal ×2** |
>
> **Mitigations (all three):** (a) build **by continuity to `U1`/`U5`**, never by counting; (b) fill the unused
> contacts; (c) **first power-up on the current-limited bench supply, module alone** — never straight onto the
> toolboard `[§0.28.1]`.

**Acceptance for Phase 3:** every wire in §3.3 is 0 Ω to its named `U1`/`U5` pin, no 5 V-to-GND path exists, the unused
contacts cannot be seated, and the `P4` plug has exactly one live contact (pin 3).

**Abort Phase 3 if:** any wire rings to two `U1` pins, any 5 V↔GND path is under 1 kΩ, or you cannot confirm the row.
Rebuild the plug — a harness is cheap, an ADC is not.

---

## Phase 4 — physical swap on the toolhead

**Do this with the machine powered off and the 24 V supply unplugged.**

### 4.1 The wiring map, H36 → EBB36

| Function | H36 today | EBB36 Gen2 | Change at the connector |
|---|---|---|---|
| X endstop | `PB3` (IO.0) | **`PA15`** (Endstop port) | **re-terminate** the 2/3-pin plug |
| Extruder step / dir / en | `PB9` / `PC15` / `!PC14` | **`PB14` / `PA8` / `!PB6`** | re-pin the 4-wire stepper lead |
| Extruder TMC2209 UART | `PB6` | **`PB3`** | one wire |
| Heater HE0 | `PB13` | **`PB4`** (HE0, screw terminals, fused on the adapter) | screw terminals, not a plug. **Crimp an insulated ferrule; never a tinned/soldered end** — BTT's own note warns solder creeps under the pressure plate. Pitch/part/wire range are **UNKNOWN** (not published); see `ebb36-can-repin-map.md` §1.2 |
| Hotend thermistor TH0 | `PA3`, 2 kΩ | **`PA3`, 2 kΩ** | **no electrical change** |
| Driver NTC | `PA0`, **4.7 kΩ** pull-up | `PA0`, **2.2 kΩ** pull-up **+ an onboard NTC** | **config change only** (Phase 5) |
| Hotend fan PWM **+ tach** | `PB12` + tach `PB14` | **`FAN2` = `PD2` + tach `PA4`** | **the hotend fan MUST go to FAN2** — it is the only tach-capable output `[§0.24.9 Q3]` |
| Part cooling ×2 blowers | `PB2` + `PB0` in parallel | **`FAN0 PD3` + `FAN1 PA5`**, separate | two fan plugs; keep one klipper pin via `[multi_pin]` |
| Toolhead LEDs ×3 | `PB5`, 3-pin | **`RGB PC7`**, 3-pin, 5 V-buffered | plug in; verify strip is 5 V and pin order `[§0.24.9 Q6]` |
| Cartographer V4 | USB on the camera-header hub | **the EBB's `P7` passthrough** (4-pin `5V/GND/OUT_DM/OUT_DP`) | V4's USB cable moves to `P7` `[§0.23.1, §0.23.5]` |
| Load cell (Plimsoll) | 5 wires on H36 pins | **the Phase 3 harness** | new build |
| Accelerometer | Cartographer (`scanner:PA0`) | **unchanged** | EBB's onboard LIS2DW12 (`PB1/PB2/PB10/PB11`) is **not used** |
| MCU temp | internal | internal | none |

### 4.2 Fan jumpers — set them against the silkscreen, one at a time

- All three fans are **24 V** `[§0.24.9 Q5]`. Set each fan's **5 V/24 V jumper to 24 V**.
- > ### ⚠ BOXED — FAN0 and FAN2 jumpers are **reversed in pin order**
  > Do **not** assume FAN2's jumper mirrors FAN0's. Read each silkscreen separately and photograph both before moving
  > either. A jumper in the wrong position is a **burn hazard** `[§0.23.1, §0.24.9 Q5]`.

### 4.3 Power, ground and mechanical

1. **24 V** in on the adapter's **XT30** (`P8`). The adapter is **mandatory**; its Type-C **cannot** power the board.
2. **USB** from the EBB36 to the **CB1's host port** — this is the toolhead's only cable now (one USB carries the MCU *and*
   the Cartographer behind `P7`, which is the topological win of the whole migration `[§0.23.5]`).
3. **Mounting: metal standoff only.** Every mounting hole is tied to the ground rail through **100 kΩ**, and BTT requires
   **conductive mounting** for that path to bleed motor static. With one M3 standoff (the operator's choice,
   `[D-20261208u]`) there is exactly **one** bleed path — a **nylon/plastic standoff silently disables it**. Use a metal
   standoff + metal screw onto a chassis-grounded surface, or run a **ring-terminal wire from a mounting hole to the
   chassis** `[§0.28.8, bttwiki.txt:441-443]`.
4. **Mechanical consequence of a single standoff** (recorded, not re-litigated): one standoff fixes translation, not
   rotation, and the 12-pin socket tongue is now carrying a plug held by **friction**. Do these three, they are free:
   - **strain-relieve the harness** within ~3 cm of the plug (zip tie / P-clip to the toolhead body);
   - **keep plug retention** — a dab of neutral-cure RTV or a small keeper clamp;
   - **mount flat-side down with the tongue's long axis parallel to the harness exit** `[§0.28.8]`.
5. Keep the **H36, its loom and the old hub** in the drawer. They are the rollback (§7).

**Acceptance for Phase 4:** every function in §4.1 has a home, fan jumpers are set **and photographed**, USB and 24 V are
the only connections to the EBB36 (CAN jumper **out**, no CAN cable anywhere), the standoff is **metal**, and the harness
is strain-relieved.

**Abort Phase 4 if:** any lead is too short to reach its new port **without tension** (do not "make it reach" — that is how
the socket tongue gets loaded), the LED strip turns out not to be 5 V, or the blowers will not physically fit the FAN0/1
plugs. All three are stop-and-report, not improvise.

---

## Phase 5 — config swap

**Edit on the box, on the snapshot, one block at a time. `cartographer.cfg` and `probe_pressure.cfg` are NOT edited in
this window** `[§0.18.5, D-20261208c]`.

### 5.1 `[mcu extruder_mcu]`

**Keep the section name `extruder_mcu`** so every existing `extruder_mcu:` reference stays valid `[§0.23.5]`. Replace only
the transport line:

```ini
[mcu extruder_mcu]
serial: /dev/serial/by-id/usb-Klipper_stm32g0b1_<serial>-if00
# canbus_uuid:  ... keep commented, as today
```

> **⚠ SUPERSEDED ON THE TRANSPORT LINE ONLY (2026-12-13, `D-20261208z`).** The board is on CAN: the active line is
> `canbus_uuid: cd2e6e579199` and the old USB path is kept **commented** as a fallback. Everything else in §5.1 — keep
> the section name `extruder_mcu` — still holds. See §10.2 and `ebb36-can-config/APPLY.md` edit #1.

Use the serial captured in Phase 1.4. Do not keep the old `stm32g431` path in any active line.

### 5.2 Pin-by-pin diff (toolhead block only)

| Section | Old (H36) | New (EBB36) |
|---|---|---|
| `[stepper_x]` | `endstop_pin: ^extruder_mcu:PB3` | `endstop_pin: ^extruder_mcu:PA15` |
| `[extruder]` | step/dir/en `PB9` / `PC15` / `!PC14` | `PB14` / `PA8` / `!PB6` |
| `[extruder]` | `heater_pin: extruder_mcu:PB13` | `heater_pin: extruder_mcu:PB4` |
| `[extruder]` | `sensor_pin: extruder_mcu:PA3` (2 kΩ) | **unchanged** |
| `[tmc2209 extruder]` | `uart_pin: extruder_mcu:PB6`, `sense_resistor: 0.110` | `uart_pin: extruder_mcu:PB3`; **`sense_resistor` must be verified against the board revision** — **UNKNOWN**, bench action: check the board's shunt marking / BTT sample before the first move |
| `[temperature_sensor driver_temp]` | `PA0`, `pullup_resistor: 4700` | `PA0`, **`pullup_resistor: 2200`**, and the **onboard NTC** — take the `sensor_type` from BTT's sample, do not invent a thermistor table |
| `[heater_fan hotend_fan]` | `pin: PB12`, `tachometer_pin: PB14` | `pin: extruder_mcu:PD2` (FAN2), `tachometer_pin: extruder_mcu:PA4` — **no `^` on PA4** `[§0.24.9 Q3]` |
| `[multi_pin part_cooling_pins]` | `PB2`, `PB0` | `extruder_mcu:PD3`, `extruder_mcu:PA5` |
| `[neopixel toolhead_leds]` | `pin: PB5`, `chain_count: 3` | `pin: extruder_mcu:PC7`, `chain_count: 3` unchanged |
| `[board_pins]` EXP1/EXP2 aliases | present (**MAINBOARD** alias set, not H36) | **KEEP the block.** ⚠ **ERRATA 2026-12-13:** the earlier "delete the block" instruction was wrong — `[board_pins]` has no `mcu:` key so it binds to `mcu`, and `[display]`/`[neopixel Screen_Colour]` bind `EXP1_3/EXP1_4/EXP1_5/EXP1_6/EXP2_1/EXP2_3/EXP2_5`; deleting it stops the config at parse time. See §10.2 |
| parked `[adxl345]` H36 accel block | `cs_pin: extruder_mcu:PA4` (bisect stage 1) | **delete/keep commented** — the live accel is `scanner:PA0` |
| `[load_cell plimsoll]` | H36 pins `PA14/PA1/PB7/PA13/PA15` | **comment the whole object out** (`D-20261208z`, operator: the load cell is **not counted in this window**) — leaving it active fails the boot on a pin of a MCU that no longer exists, and nothing in the live config consumes it. The R2 harness itself is **transport-independent**; pin values and the "later window" text are in `ebb36-can-config/APPLY.md` edit #11 |

> **Tach rule, learned the hard way:** `PA4` is configured **without `^`**, exactly as BTT's own sample does and exactly
> as `PB14` should have been. If rpm reads 0 with the fan spinning, that is a **signal-level question** — never "add a
> pull-up" `[§0.24.9 Q3, §0.23.1]`.

### 5.3 `[load_cell plimsoll]` — insert verbatim

```ini
[load_cell plimsoll]
sensor_type: ads1220
cs_pin: extruder_mcu:PA2                 # phantom; see JP2 2-3
data_ready_pin: extruder_mcu:PD0         # J1.12  /C13  -> U1.14 ~DRDY
spi_software_sclk_pin: extruder_mcu:PA7  # J1.10  /B3   -> U1.1  SCLK
spi_software_mosi_pin: extruder_mcu:PA6  # J1.6   /B5   -> U1.16 DIN
spi_software_miso_pin: extruder_mcu:PB5  # J1.8   /B4   -> U1.15 DOUT
spi_speed: 256000
input_mux: AIN0_AIN1
gain: 128
sample_rate: 330
vref: internal
counts_per_gram: 127.5427
reference_tare_counts: -115000
```

**Every tuning constant above carries over verbatim** — this is a pin rename, not a re-tune; the numbers are the live
block's `[§0.28.5, §0.24.3]`. Mode 1 is set in code, `data_ready_pin` is required and must be on the **same MCU**
(`ads1220.py:76, :80-87`). Do not add `^` to any soft-SPI pin.

### 5.4 Config check without a config checker

There is no `check_config` on the box. The method we use instead is the **parse-by-restart** trick: start klippy and read
the log. A pin conflict, an unknown option or a missing required pin is reported at parse time — *before* any MCU
handshake — so a clean parse plus three `Loaded MCU` lines is the real acceptance. Do **not** claim "config valid" from a
`grep` alone:

```bash
grep -nE 'Config error|Option .* is not valid|Section .* not found' ~/printer_data/logs/klippy.log | tail
```

**Acceptance for Phase 5:** the parse errors out only for things you have already fixed, the `[load_cell plimsoll]` block
is character-for-character the table above, `cartographer.cfg`/`probe_pressure.cfg` shas are **unchanged** from the Phase 0
snapshot, and the file is saved (you will do the first start in Phase 6).

**Abort Phase 5 if:** you find yourself editing `cartographer.cfg`, `probe_pressure.cfg`, or un-commenting
`[axis_twist_compensation]`. None of those belong in this window; the twist module stays **commented** until it has a real
calibration and a fixed plugin `[D-20261208c]`.

---

## Phase 6 — guarded first boot and gates

**Rules for the whole phase:** one change at a time, one restart at a time. **Do not hit Mainsail's "Restart" while the
box is mid-boot** — we have paid for that twice. Watch `~/printer_data/logs/klippy.log` (tail) for every gate.

### Gate 0 — the two 30-second pre-flight checks (D-20261208w)

1. **`P5` jumper.** Confirm it is in the position you intend. For **this** window nothing is on `P4.4`, so **OUT** is
   correct and safe. (Note for later: jumper **OUT** = `PB8` stuck HIGH = permanent "filament present"; **1–2 = 5 V**;
   **2–3 = 24 V**, which destroys a 5 V sensor `[§0.29.6.2]`.)
2. **Meter `P4.4` → `P4.2`/`P4.5`.** With the jumper out you should read **0 V**. If you later move the jumper to **1–2**,
   this same measurement must read **≈5 V** before any sensor is plugged in.
3. **Meter the 24 V input** at the adapter (XT30) with the supply on and the board unplugged from nothing else: ~24 V.

**Pass:** as described. **Fail:** do not power the toolhead. Fix the jumper or the supply first.

### Gate 1 — three MCUs load *and* configure

Start klippy (`sudo systemctl restart klipper`), then read the log.

| Look for | Expected |
|---|---|
| `Loaded MCU 'mcu'` | present |
| `Loaded MCU 'scanner'` | present, **103 commands** and a `CARTOGRAPHER 6.3.0` stamp `[§0.16]` |
| `Loaded MCU 'extruder_mcu'` | present, **a command count that is NOT the H36's 143** — a different board means a different count, and that is **not** a failure |
| `Configured MCU 'scanner'` **and** `Configured MCU 'extruder_mcu'` | **both** — a Loaded-without-Configured is the failure we have seen before, and it is fatal to this window |
| `Klipper state: Ready` | present |
| `Timeout on connect` | **absent** |

**Pass:** all three Loaded **and** Configured in the same boot, state Ready.
**Fail:** `Loaded` but not `Configured` on `extruder_mcu` ⇒ serial/UUID wrong or the app crashed at config send; stop,
capture the log, do not retry blindly. `Unable to connect` / identify timeouts ⇒ Phase 1/3 problem (transport or wiring) —
re-check the by-id and the harness before anything else.

### Gate 2 — endstops sane

`QUERY_ENDSTOPS`

| Endstop | Expected |
|---|---|
| `x` | **`open`** with the carriage off the switch; it must flip to `TRIGGERED` when you press it **by hand** (`PA15`) |
| `y` | `open` (mainboard `^PD1`, untouched) |
| `z` | `open` — virtual (`probe:z_virtual_endstop`, Cartographer) |

**Pass:** all three sane and the X switch actually flips. **Fail:** X inverted or stuck ⇒ wrong pin/polarity; stop before
homing.

### Gate 3 — the load cell, 60 seconds of streaming (`LOAD_CELL_READ`)

Run a **60 s** read and watch for *three* things at once:

| Check | Pass |
|---|---|
| **No `data_ready` timeouts** in the log for the whole 60 s | required |
| Counts are **sane and quiet** — drift is fine, jumps of hundreds of counts are not | required |
| Absolute value is in the same neighbourhood as the live `reference_tare_counts: -115000` | expected, not exact (the cell is in a different mechanical situation) |

Notes that stop you chasing ghosts:

- **The ADS1220 self-resynchronises after an aborted transfer in ≈54.7 ms** (SPI timeout). A single glitch that recovers is
  the strap's designed behaviour, not a fault `[§0.25.1]`.
- **A dim/off run LED is expected** while streaming `[§0.29.2]`.
- If reads look noisy: **route the harness away from the heater/fan PWM first**, and only then try
  `spi_speed: 128000` `[§0.28.5]`.

**Pass:** 60 s clean. **Fail:** repeated timeouts ⇒ `PD0`/DRDY wiring or the `JP2` strap (re-ring `J1.12` and
`pad2↔U1.2`); noise ⇒ electrical, not software.

### Gate 4 — fans, with the brownout watch

For **each** of FAN0, FAN1, FAN2: run **25 %, 50 %, 100 %** for ~20 s, one fan at a time, then **all three at 100 %**
together while watching the supply.

| Check | Pass |
|---|---|
| each fan spins at each step, speeds differ audibly | yes |
| **hotend fan tach reads a plausible rpm at 25 % and above** (`PA4`, no `^`) | yes `[§0.24.9 Q3]` |
| no `MCU shutdown`, no `Lost communication`, no `Klipper state: Shutdown` | yes |
| **24 V rail does not sag** during all-three-100 % (scope/meter on the adapter input) | ≥ ~23 V |
| board and connectors not hot after 2 minutes | warm at most |

**Pass:** all of the above. **Fail:** a brownout ⇒ **stop and report**: the 1 A/output budget is unmeasured for these
blowers and the fix is electrical, not config `[§0.24.9 Q5]`. Tach stuck at 0 ⇒ verify the fan is on **FAN2** and that
`PA4` has no `^`; do not add a pull-up.

### Gate 5 — temperatures read plausibly

| Check | Pass |
|---|---|
| hotend temperature at rest | room temperature ± a few °C, **not** 0, not `-100` |
| `driver_temp` / onboard NTC | room temperature (this is where the **2.2 kΩ** pull-up and the BTT `sensor_type` matter) |
| heat to 150 °C and hold | tracks, no `Heater extruder not heating at expected rate` |
| optional: `PID_CALIBRATE HEATER=extruder TARGET=200` | if overshoot is visible on the first heat-up, re-run PID; the element is unchanged so the old PID may well be fine |

**Pass:** both sensors sane. **Fail:** `0 °C` or `-100 °C` on a sensor ⇒ wrong `pullup_resistor`/`sensor_type` (Phase 5
row for `driver_temp`).

### Gate 6 — Cartographer alive

`CARTOGRAPHER_QUERY`

**Expect** a real distance in mm (the model is on disk from the 00:06:51 `SAVE_CONFIG`) `[§0.19.2 step 3]`. The command is
`CARTOGRAPHER_*` — the prefix comes from the `sensor:` option, **not** from `[scanner]`; `SCANNER_QUERY` does not exist
`[§0.21.1]`.

**Pass:** a plausible mm reading. **Fail:** `no model` ⇒ the model block did not survive the config swap; restore it from
the Phase 0 snapshot rather than recalibrating tonight.

### Gate 7 — physical position check, **by hand, before any home**

**Turn the machine off (or at least keep it from moving) and check with your hands:** nozzle clear of the bed, gantry
square, nothing fouled in the toolhead, the plug seated, the harness not snagged. This is not a formality — after the
shared-hub shutdown we adopted a rule that the head position is only *approximately* known until it has been looked at
`[§0.22.3]`.

**Pass:** no interference and you are confident about the Z clearance. **Fail:** fix the mechanical state first.

### Gate 8 — the calibration chain, in order

Run these **one at a time**, reading the log between each. Order is forced: a missing model blocks Z-home, and the mesh
profile is only valid once the probe chain is trusted `[§0.19.2, D-20261208c]`.

1. **`G28`** — full home. X/Y to the endstops, then the Cartographer probes at `(76.2, 95.42)`.
   *Pass:* completes, `Homing completed`-class lines, **and no MCU disconnect in `dmesg`**.
   *Fail:* any MCU drops ⇒ **do not `FIRMWARE_RESTART`** (klippy holds dead fds); do a **full klipper service restart**,
   confirm the physical position by hand, and retry once `[§0.22.3]`.
2. **`BED_MESH_CALIBRATE`** — bounds are already correct (`mesh_min: 12, 20`), first path point is probe-frame
   `(12.000, 20.000)` → nozzle `(12.000, 0.780)` `[§0.18.5]`.
   *Acceptance is the **positive** lines* — `Sampled N total points over N runs` and `Samples binned in N clusters`. The
   **absence** of `!! Encountered N invalid samples!` proves nothing (known driver typo) `[§0.18.3]`.
   *Then:* **`SAVE_CONFIG`**, because a successful scan calls `save_profile("default")` and the mesh lives in dirty config
   otherwise `[§0.19.2 step 6]`.
3. **Snapshot immediately after the mesh** — `printer.cfg` has now been rewritten by klippy itself. Take the new sha and
   note it; **a changed sha here is expected, and must never be read as drift** `[§0.18.5, D-20261208c]`.
4. **`SHAPER_CALIBRATE`** — measures the **Cartographer** now (the live `[adxl345]` is `scanner:PA0`; the old H36 stage-1 accel on `PA4` and the EBB's onboard LIS2DW12 are both unused this window). Run it **after** the mesh, as its own job `[§0.19.2 step 7, §0.16.3]`.
5. **`SAVE_CONFIG`** again if shaper results want persisting, then a final **`FIRMWARE_RESTART`** and confirm the printer
   returns to **Ready** and stays there for ~5 minutes of idle.

**Acceptance for Phase 6:** all nine gates pass in order, the post-mesh sha and the new `[bed_mesh default]` are recorded,
and the machine is Ready and stable at idle.

---

## 7. Abort criteria and rollback

### 7.1 Stop the window (do not improvise) if any of these happen

| Trigger | Where it shows | Why it is a stop |
|---|---|---|
| board never leaves `0483:df11`, or enumerates as `1d50:606f` | Phase 1 | MCU identity/bootloader unknown — nothing downstream is debuggable |
| any rail short, or `< 100 Ω` between `J1.1` and `J1.4` | Phase 2 | rework damaged the module |
| `J1.2` reads 5 V instead of 3.3 V | Phase 2 | MOD-1 went to the wrong pad |
| a wire rings to two `U1` pins, or a 5 V↔GND path exists | Phase 3 | hazard map H-1/2/4 territory |
| any lead will not reach without tension | Phase 4 | loads the socket tongue; a later failure is guaranteed |
| `extruder_mcu` Loads but never Configures | Gate 1 | transport or app problem, not a config typo |
| any MCU disconnect during `G28` or the mesh | Gate 8 | the failure class this migration exists to escape |
| 24 V sags or an MCU shuts down at all-fans-100 % | Gate 4 | electrical budget, needs a decision above this runbook |

### 7.2 H36 rollback (all old parts are retained by the operator's decision, `D-20261208e`)

The return path is deliberately boring:

1. **Power off, unplug 24 V.**
2. Refit the **H36** and its **USB cable** to the CB1 camera-header port, re-pin the tools back to the H36 sockets.
3. **Restore the config**: `cp ~/printer_data/config/printer.cfg.H36-fallback ~/printer_data/config/printer.cfg`
   (the Phase 0 copy — it is the *named* fallback so it cannot be confused with a pre-edit snapshot).
4. `sudo systemctl restart klipper`, confirm `Loaded`/`Configured` for `mcu`, `scanner`, `extruder_mcu`, then
   `CARTOGRAPHER_QUERY` and a single `G28`.
5. **Record honestly** that a rollback **re-opens the hub-reset failure class** (`D-20261208d`, §0.22): the H36 is the
   platform that was retired *because* it kept shutting down. A rollback is a repair, not a fix.

**What the rollback does not undo:** the `mini_ads1220` remains modified (`JP2` 2–3 + MOD-1). That is fine — the H36's
`[load_cell plimsoll]` will need its **old pin lines** restored from the fallback file, and the module must be re-wired to
`PB7/PB13/PA15/PA14/PA1`. **Do not** leave MOD-1 and the H36's own 3.3 V on `J1.2` connected at the same time.

---

## 8. Remaining UNKNOWNs — each with the bench action that closes it

| # | UNKNOWN | Bench action |
|---|---|---|
| 1 | **`P4` probe-port pitch** (not in the schematic; symbol grid only) | **calipers**, before crimping the 5-pin plug. Assume **2.54 mm** `[§0.29.6.5]` |
| 2 | **`mini_ads1220` component heights** (3D models only, no drawings) | measure the tallest part on the bottom face before choosing standoff length; needed for the single-standoff mount `[§0.28.4]` |
| 3 | **`sense_resistor` of the EBB36's TMC2209** (H36 was 0.110) | read the board's shunt/silk or BTT's sample **before the first extruder move**; a wrong value is a current error, not a crash `[§0.23.5]` |
| 4 | **`PA4` internal pull-up state** | inferred from the vendor sample (no `^`) and the `PB14` lesson; **closed by observation**: tach rpm at Gate 4 `[§0.24.9 Q3]` |
| 5 | **Blower current per fan at 24 V** | Gate 4's all-three-100 % supply watch `[§0.24.9 Q5]` |
| 6 | **Whether the lowrider/Pico-MMU stack can consume a toolhead-MCU-hosted `filament_switch_sensor`** | not needed for this window (no MMU today); it decides *only* whether the future sensor is wired at all `[§0.29.5]` |
| 7 | **`P5`'s silkscreen marking** | verify with a meter (5 V on `P4.4` with the jumper at 1–2) rather than trusting the print `[§0.29.6.5]` |
| 8 | The relief notch on the module's left edge (~R1.22 mm, `y 40.36–42.80`) | **cosmetic/mechanical only**; purpose **UNKNOWN**, no electrical consequence `[§0.28.4]` |
| 9 | `U12` (LIS2DW12) pin repurposing as an MMU switch input | **not attempted** — electrically deselectable, mechanically unreachable; irrelevant to this window `[§0.29.2]` |

---

## 9. What this window deliberately does **not** do

- No MMU work: no toolhead filament sensor is fitted, and `PB8` is **reserved, not used** `[D-20261208w, §0.29.6]`.
- No `ADS122C04`/Adafruit-6432 migration — demoted to an optional future upgrade `[§0.29.6.4]`.
- ~~No CAN: USB is locked for this window `[D-20261208h]`.~~ **REVERSED 2026-12-13 by `D-20261208z`: the board IS
  on CAN** (`canbus_uuid cd2e6e579199`, observed live). See §10.1. The `D-20261208h` USB lock is history.
- No `[axis_twist_compensation]` re-enable `[D-20261208c]`.
- No changes to `probe_pressure.cfg` (still true), and **`cartographer.cfg` gets exactly one sanctioned edit** — the
  `[mcu scanner]` transport line, and only when the V4 actually has a CAN uuid (§10.3). The old "no changes to
  `cartographer.cfg` at all" rule was written before the V4-to-CAN decision: amended, not dropped.
- No flashing of anything except the EBB36, and never of `1d50:606f`. **Amended:** under CAN the EBB36 needs **no**
  flashing in this window (the operator flashed it; it answers on the bus). The only flash left in the plan is the
  V4's, in a later window (§10.3).

---

## Appendix A — gate summary (tape this to the bench)

| Gate | Check | Pass | Fail action |
|---|---|---|---|
| 1 | 3 MCUs **Loaded and Configured**, Ready | yes | stop, capture log |
| 2 | `QUERY_ENDSTOPS` sane, `PA15` flips by hand | yes | stop before homing |
| 3 | `LOAD_CELL_READ` 60 s: no timeouts, sane counts | yes | ring `J1.12` / `JP2`; noise = electrical |
| 4 | fans 25/50/100 %, tach at 25 %+, no brownout | yes | stop — electrical budget |
| 5 | hotend + NTC temps plausible, 150 °C hold | yes | check `pullup_resistor`/`sensor_type` |
| 6 | `CARTOGRAPHER_QUERY` returns mm | yes | restore model from snapshot |
| 7 | physical nozzle/gantry check **by hand** | yes | fix mechanics first |
| 8 | `G28` → mesh (positive sample lines) → `SAVE_CONFIG` → post-mesh snapshot → `SHAPER_CALIBRATE` → restart stable | yes | full klipper restart, re-check position, retry once |

**Phase 0** = paper checks + snapshots; **Phase 1** = flash + by-id identity; **Phase 2** = `JP2`/MOD-1 + module
power-up; **Phase 3** = harness + hazard checks; **Phase 4** = the swap; **Phase 5** = config; **Phase 6** = gates 1–8.

---

# 10. AMENDMENT — 2026-12-13: Phase 1 SUPERSEDED, the operator ran CAN instead

**Decision:** `D-20261208z` (operator). **Observed on the machine the same day** (read-only pull,
`ebb36-can-config/pull-20261213-213529/`): the EBB36 Gen2 answers on `can0` as
`canbus_uuid cd2e6e579199, Application: Klipper`, **with its USB-C unplugged**, on a bus that is
`ERROR-ACTIVE` at 1 Mbit/s / sample-point 0.750 with all six error counters at **0**. A second node,
`7e6b0e05d61f` (an EBB42), shares the bus and is **reserved — do not touch, do not configure**.

## 10.1 What is superseded, line by line

| Phase 1 step (as written above) | Status under CAN |
|---|---|
| "Enter DFU `0483:df11`, flash Katapult, flash the app at `0x08002000`" | **NOT NEEDED.** Katapult is already on the board **and** the application is already the CAN build: the node answers with `Application: Klipper`. The operator's own build backs this up — `/home/rex/klipper/.config` (2026-12-13 19:08) is **G0B1, `CANBUS=y`, `CANBUS_FREQUENCY=1000000`, `FLASH_APPLICATION_ADDRESS=0x8002000`** (the 8 KiB Katapult offset, preserved). |
| "take the new `/dev/serial/by-id/…` path and put it in `[mcu extruder_mcu] serial:`" | **REPLACED.** The line is `canbus_uuid: cd2e6e579199`. The old USB path stays **commented** in the file as a fallback. |
| "Cartographer rides the board's `P7` USB passthrough" | **SUPERSEDED.** `P7` is **unused**. In the final topology the V4 joins **CAN** (later window, §10.3); until then it stays on its own CB1 USB cable. No USB hub anywhere on the toolhead path. |
| "USB-C is the only transport; never USB and CAN together" | **Still true, inverted:** it is CAN now, and the **USB-C stays physically unplugged**. One transport, always. |
| Gates 1–8 | Still the shape of the acceptance; gate 3 is void and two CAN gates are added — §10.4. |

**The USB recipe above (DFU → Katapult → app → by-id) is ARCHIVED, not deleted.** It is the recovery path if the
board ever has to be re-flashed, and it is still the correct recipe for a *USB-mode* rollback.

## 10.2 Three errata in the body of this document

1. **§5.2, `[board_pins]` row — the "delete the block" instruction was WRONG.** `[board_pins]` carries **no `mcu:`
   key**, so it binds to the default MCU = the **mainboard**, not `extruder_mcu`. `[display]` (UC1701) binds
   `cs_pin: EXP1_3`, `dc_pin: EXP1_4`, `reset_pin: EXP1_5`, `encoder_pins: ^EXP2_5, ^EXP2_3`,
   `click_pin: ^!EXP2_1`, and `[neopixel Screen_Colour]` binds `pin: EXP1_6`. **Deleting the block kills the screen
   at parse time.** The block is kept, and `ebb36-can-config/printer.cfg.proposed` now carries a comment saying what
   it is. (The misleading part was the H36 comment that sat directly above it in the live file.)
2. **§5.1 transport snippet** — now `canbus_uuid: cd2e6e579199` with the USB line commented (marked inline above).
3. **§9, "No CAN: USB is locked"** — reversed by `D-20261208z` (marked inline above). `probe_pressure.cfg` is still
   untouched, and `cartographer.cfg` now has **exactly one** sanctioned edit (§10.3) instead of "no edits at all".

## 10.3 Flash card — Cartographer V4 to CAN (a LATER, separate window)

The V4 is **not** part of the toolhead window. The printer runs fine with the EBB36 on CAN and the V4 on USB
(`ebb36-can-config/APPLY.md` → Sequence A), and the V4 currently has **no CAN uuid at all**. When you decide to move
it, this is the card — every line below has been proven on this exact board before.

**Before you start**

* klipper must be **stopped/disabled** for the bootloader to be reachable — the updater needs to own the USB device.
* **Do not rely on the vendor's `fw_update.sh` detection.** It is broken for this probe: it looks for a registry entry
  and never matches our `[mcu scanner]` reality. It also **pip-installs `cartographer3d-plugin` unattended**, and our
  plugin is a git checkout — **decline/undo that**, or it replaces a working install.
* Snapshot first: `cp cartographer.cfg cartographer.cfg.pre-v4can-$(date +%Y%m%d-%H%M%S)` (the SAVE_CONFIG drift rule
  applies — snapshot **after** any save).

**The proven manual path (this board, 2026-12-07)**

1. Put the V4 in its bootloader with the vendor tool (`flash_usb.py` / the documented `enter_bootloader` path).
2. It re-enumerates as **`1d50:6177`** (Katapult bootloader).
3. Flash the **CAN** image over Katapult, then reboot the board.
4. Read the uuid: `~/klippy-env/bin/python ~/klipper/scripts/canbus_query.py can0`
   (expect it next to `cd2e6e579199` and `7e6b0e05d61f`).
5. Edit `cartographer.cfg` — **one line swap only**: comment `serial:`, set
   `canbus_uuid: <that uuid>` (the prepared file is `ebb36-can-config/cartographer.cfg.proposed`).
6. **Full klipper service restart** (not `FIRMWARE_RESTART`).
7. Version proof: the log line `Loaded MCU 'scanner' 103 commands` — **103 = 6.3.0, 102 = 6.2.0**. Then
   `CARTOGRAPHER_QUERY` (there is **no** `SCANNER_QUERY`; the command prefix is the `sensor:` name).

**Traps that have already bitten us**

* **Manufacturer-name rename:** the 6.3.0 full image changed the USB descriptor's Manufacturer from `Cartographer` to
  `Klipper`, so the by-id path became `usb-Klipper_stm32g431xx_4F0028001850303655333520-if00`. **Key by the unchanged
  serial `4F0028001850303655333520`, never by manufacturer name.** After the CAN move the by-id path is gone
  altogether — this matters only if you roll back to USB.
* **NEVER leave the V4's USB plugged while it runs CAN.** One transport.
* **Do not "tidy" the scanner's `[adxl345]`** (`cs_pin: scanner:PA0`, `spi_bus: spi1`). `PA0` was the entire cause of
  a three-day detach hunt (the board is a V4.0/V4.1; `PA3` is the *V3* pin that the plugin's `setup.py` still
  hard-codes). The pin namespace stays `scanner:`.
* **The calibration model is not affected by the transport.** `[scanner model default]` lives in **`printer.cfg`'s
  `#*# SAVE_CONFIG` block** and `printer.cfg.proposed` keeps it **byte-identical** — do **not** re-calibrate just
  because the transport changed.
* If the bus goes quiet and the scanner "was there a second ago", the recovery is a **full klipper restart**; a
  `FIRMWARE_RESTART` after a CAN/bridge loss holds dead file descriptors (2026-12-08 lesson).

## 10.4 Gate changes under CAN

| Gate | Change |
|---|---|
| **NEW 0** | `canbus_query.py can0` lists `cd2e6e579199` — **and you leave `7e6b0e05d61f` (EBB42) alone** |
| **NEW 0b** | `ip -d link show can0` → `ERROR-ACTIVE`, `re-started/bus-errors/arbit-lost/error-warn/error-pass/bus-off` all `0` |
| 1 | still "3 MCUs Loaded **and** Configured" (`mcu`, `extruder_mcu`, `scanner`) — but a missing `extruder_mcu` now means **the CAN pair / wiring**, and recovery is a **full klipper restart** |
| 2 | unchanged: `QUERY_ENDSTOPS`, `PA15` flips by hand |
| 3 | **VOID this window** — the load cell is parked (operator: not counted). It returns with R2. |
| 4–8 | unchanged |

## 10.5 Artifacts produced by this pivot (all local, nothing pushed)

| Path | Contents |
|---|---|
| `ebb36-can-repin-map.md` | operator wiring card, CAN-flavoured |
| `ebb36-can-config/APPLY.md` | apply instructions, two legal upload sequences, rollback, errata |
| `ebb36-can-config/printer.cfg.proposed` + `.diff` | the config pack, built mechanically from the byte-exact live file |
| `ebb36-can-config/cartographer.cfg.proposed` + `.diff` | the one-line scanner transport edit, marked *DO-ENABLE-AFTER-V4-CAN-FLASH* |
| `ebb36-can-config/pull-20261213-213529/` | raw read-only pulls, the four live configs (sha-verified), `can-evidence.md` |

**Standing rule, restated here as in every artifact of this pivot: nothing is pushed to any remote. Local commits
only. The EBB42 chamber code (chamber heater + recirculating HEPA) never leaves this machine.**

