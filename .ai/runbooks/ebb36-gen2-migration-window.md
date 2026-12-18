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

> ## ⚠ Phases 2 and 3 are RETIRED — read §11 first
>
> **2026-12-13, operator decision `D-20261209h`: the Adafruit 6432 (`ADS122C04`, I²C) REPLACES the Plimsoll
> `mini_ads1220` for the toolhead load cell.** Phase 2 (`JP2` re-bridge, MOD-1 3.3 V strap), Phase 3 (7-wire 2 mm
> harness + mis-pin hazard map) and the `[load_cell plimsoll]` block in §5.3 are **Plimsoll-specific and RETIRED**.
> They are kept **verbatim below** as history, each carrying a banner, because they are the record of a completed
> analysis and the rollback path for a board we still own — but **do not execute them**.
>
> The replacement plan is **§11**: STEMMA QT soft-I²C wiring, the power decision, the TI Fig 79 analog cluster,
> mount, rebuild/flash and config. Its config is `ebb36-can-config/loadcell-c04.cfg.draft` — **DO NOT APPLY**.
> **The C04 driver EXISTS externally now** (`D-20261209l`: `0dysseusRex/klipper-ADS122C04`, branch
> `feature/ads122c04-driver` @ `b277340`, re-verified 2026-12-18 at head `392a1ec` — **ISSUES FOUND, B1–B3 still
> unfixed**, handoff 036; adoption review `[§0.33]`) — §11.2.0 and §11.2.6 are rewritten to the
> adoption steps. **Still DO NOT APPLY / DO NOT WIRE** until the fork's host files are installed, its two blocking
> defects are fixed, the EBB36 is rebuilt+flashed, and §11.3 passes. Pins **`PB5`, `PA2` stay FREE**; **`PD0` is
> RE-CONSUMED as the driver's REQUIRED `data_ready_pin`** (`DRDY`); the `P4` port stays filament-sensor-reserved-only.

| | |
|---|---|
| Target | replace the retired FYSETC **H36 Combo V2** toolhead with a **BTT EBB36 Gen2** (original plan: USB mode; **now CAN, `D-20261208z`**) |
| Host | BTT CB1 / Armbian, `192.168.1.250`, user `rex`, password `trex` (Mainsail on the same address) |
| Board on the toolhead after the swap | **STM32G0B1CBT6**, **CAN transport** (`canbus_uuid cd2e6e579199`, `D-20261208z`), Cartographer V4 on its own transport until it joins CAN |
| Load cell | **Adafruit 6432** (`ADS122C04`, I²C / STEMMA QT) — **replaces** the Plimsoll `mini_ads1220` (`D-20261209h`): soft I²C `scl PA7` / `sda PA6` + REQUIRED `DRDY PD0`, TI **SBAS780 Fig 79** analog cluster, driver = **external fork** `0dysseusRex/klipper-ADS122C04` `feature/ads122c04-driver` (§11, `[§0.33]`, `D-20261209l`). Every Plimsoll/R2 row below is **RETIRED** |
| Decision basis | `D-20261208e … D-20261209i` (`.ai/DECISIONS.md`), research record `.ai/handoffs/030-coding-orchestrator.md` **§0.23 – §0.31** |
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

> ### ⚠ RETIRED BY `D-20261209h` — do not execute
> This whole phase (the `JP2` CS re-bridge, the MOD-1 3.3 V strap, and every `J1` net below) is **specific to the
> Plimsoll `mini_ads1220`, which is no longer the load-cell plan.** The replacement is the Adafruit 6432
> (`ADS122C04`, I²C) — **§11**. Nothing here is destroyed: the module is still the property of the bench and this is
> its only rework record, so the text is kept **verbatim** below as history. **Do not solder anything in this phase
> for the C04 build.** `[D-20261209h; §0.28.1-§0.28.5]`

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

> ### ⚠ RETIRED BY `D-20261209h` — do not build this harness
> The 7-wire table below is the **Plimsoll `mini_ads1220` soft-SPI harness**. The C04 build is **four conductors on
> one STEMMA QT cable** (power, ground, `SCL`, `SDA`) — see **§11.2.2**, and **`PB5` / `PA7`-as-SCLK / `PA6`-as-MOSI /
> `PD0`-as-DRDY all stop being load-cell pins**. `PB5` and `PD0` become **FREE**. Kept verbatim as history because it
> is the mis-pin hazard map for a module we still own. `[D-20261209h; §0.31]`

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
| Driver NTC | `PA0`, **4.7 kΩ** pull-up | `PA0`, **2.2 kΩ** pull-up **+ an onboard NTC** (`R67 NTC100K`, `R57 2.2k`, `C56 2.2uF`, `SCH.pdf` p1 `[§0.34.2]`) | **config change only** (Phase 5) |
| Hotend fan PWM **+ tach** | `PB12` + tach `PB14` | **`FAN2` = `PD2` + tach `PA4`** | **the hotend fan MUST go to FAN2** — it is the only tach-capable output `[§0.24.9 Q3]` |
| Part cooling ×2 blowers | `PB2` + `PB0` in parallel | **`FAN0 PD3` + `FAN1 PA5`**, separate | two fan plugs; keep one klipper pin via `[multi_pin]` |
| Toolhead LEDs ×3 | `PB5`, 3-pin | **`RGB PC7`**, 3-pin, 5 V-buffered | plug in; verify strip is 5 V and pin order `[§0.24.9 Q6]` |
| Cartographer V4 | USB on the camera-header hub | **the EBB's `P7` passthrough** (4-pin `5V/GND/OUT_DM/OUT_DP`) | V4's USB cable moves to `P7` `[§0.23.1, §0.23.5]` |
| Load cell | 5 wires on H36 pins | ~~the Phase 3 harness~~ → **one STEMMA QT cable** (`5 V`, `GND`, `SCL`=`PA7`, `SDA`=`PA6` on `P6`) **+ `DRDY` jumper → `PD0`**, **§11.2.2** | **RETIRED Plimsoll row.** The adopted ADS122C04 driver **requires** `data_ready_pin` (`DRDY` → `PD0`, from `JP2`): `PB5`/`PA2` are free, `PD0` is re-consumed; driver + EBB36 rebuild still pending (`§0.33`), not wired this window |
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
| `[tmc2209 extruder]` | `uart_pin: extruder_mcu:PB6`, `sense_resistor: 0.110` | `uart_pin: extruder_mcu:PB3`; **`sense_resistor: 0.110` CONFIRMED** by the official Gen2 schematic (`SCH.pdf` p3: `U2` pin 23 `BRA` → `R3 0R11` → GND, pin 27 `BRB` → `R5 0R11` → GND; fixed population, no alt/NC) `[§0.34.1]` — the physical shunt read is now an **optional 30-second confirmation**, not a gate |
| `[temperature_sensor driver_temp]` | `PA0`, `pullup_resistor: 4700` | `PA0`, **`pullup_resistor: 2200`** (confirmed: `R57 2.2k` to `3.3V`), and the **onboard NTC** (`R67 NTC100K`, `C56 2.2uF`; `SCH.pdf` p1) — the sheet prints `NTC100K` but **no beta**, so take the `sensor_type` from BTT's sample, do not invent a thermistor table `[§0.34.2]` |
| `[heater_fan hotend_fan]` | `pin: PB12`, `tachometer_pin: PB14` | `pin: extruder_mcu:PD2` (FAN2), `tachometer_pin: extruder_mcu:PA4` — **no `^` on PA4** `[§0.24.9 Q3]` |
| `[multi_pin part_cooling_pins]` | `PB2`, `PB0` | `extruder_mcu:PD3`, `extruder_mcu:PA5` |
| `[neopixel toolhead_leds]` | `pin: PB5`, `chain_count: 3` | `pin: extruder_mcu:PC7`, `chain_count: 3` unchanged |
| `[board_pins]` EXP1/EXP2 aliases | present (**MAINBOARD** alias set, not H36) | **KEEP the block.** ⚠ **ERRATA 2026-12-13:** the earlier "delete the block" instruction was wrong — `[board_pins]` has no `mcu:` key so it binds to `mcu`, and `[display]`/`[neopixel Screen_Colour]` bind `EXP1_3/EXP1_4/EXP1_5/EXP1_6/EXP2_1/EXP2_3/EXP2_5`; deleting it stops the config at parse time. See §10.2 |
| parked `[adxl345]` H36 accel block | `cs_pin: extruder_mcu:PA4` (bisect stage 1) | **delete/keep commented** — the live accel is `scanner:PA0` |
| `[load_cell plimsoll]` | H36 pins `PA14/PA1/PB7/PA13/PA15` | **comment the whole object out** (`D-20261208z`, operator: the load cell is **not counted in this window**) — leaving it active fails the boot on a pin of a MCU that no longer exists, and nothing in the live config consumes it. ⚠ **2026-12-13 (`D-20261209h`): the replacement is no longer "the R2 harness"** — it is the Adafruit 6432, whose block goes to `ebb36-can-config/loadcell-c04.cfg.draft` (**DO NOT APPLY**, §11). The "comment it out" instruction here is unchanged and still correct; the pinned values in `APPLY.md` edit #11 are now **history** |

> **Tach rule, learned the hard way:** `PA4` is configured **without `^`**, exactly as BTT's own sample does and exactly
> as `PB14` should have been. If rpm reads 0 with the fan spinning, that is a **signal-level question** — never "add a
> pull-up" `[§0.24.9 Q3, §0.23.1]`.

### 5.3 `[load_cell plimsoll]` — insert verbatim

> ### ⚠ RETIRED BY `D-20261209h` — do NOT insert this block
> `sensor_type: ads1220` is the **Plimsoll soft-SPI** object. With the Adafruit 6432 the future object is
> `[load_cell c04]` / `sensor_type: ads122c04` over **soft I²C** — and it **cannot be written into `printer.cfg` yet at
> all**, because Klipper has no `ads122c04` sensor family. The draft lives outside the config at
> **`ebb36-can-config/loadcell-c04.cfg.draft`**, carries its own DO-NOT-APPLY banner, and is **not** part of
> `printer.cfg.proposed` (sha `4e3ec67d…` stays frozen). The block below is kept **verbatim as history**: it is the
> record of the shipped pin mapping and the tuning constants we will re-derive on the C04 bench. `[D-20261209h; §0.31]`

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

> ### ⚠ REWRITTEN BY `D-20261209h` — this gate does not run in the EBB36 window any more
> Gate 3 as written is the **Plimsoll/ADS1220** acceptance: `data_ready` timeouts, the `JP2` re-strap and
> `spi_speed: 128000` are all soft-SPI concepts. With the Adafruit 6432 (`I²C`) there is **no DRDY timeout class to
> count** (the failure modes become bus NAKs, `i2c` errors and sample-rate overruns), and in any case **the driver does
> not exist yet**, so the gate cannot be run at all this window. Its C04 replacement is **§11.3**. The text below is
> kept **verbatim as history** — the "no timeouts / sane and quiet counts" *shape* of the acceptance survives and is
> what the C04 gate checks. `[D-20261209h; §0.31]`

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
| `driver_temp` / onboard NTC | room temperature (the **2.2 kΩ** pull-up is confirmed by the schematic `[§0.34.2]`; the BTT `sensor_type` is the remaining piece — a wrong beta shows as a biased but not crazy reading at room temperature) |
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

> **⚠ 2026-12-13 (`D-20261209h`):** the three **Phase 2 / Phase 3** rows above are **Plimsoll-only** (module rework and
> the soft-SPI harness) and cannot trigger on the C04 build. The C04 equivalents live in **§11.5**. Every other row in
> this table still applies unchanged.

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

> **⚠ 2026-12-13 (`D-20261209h`):** this paragraph is the **Plimsoll** rollback and stays valid for the module we still
> own. Under the C04 plan the toolhead load cell is a separate board on `P6` (power + a STEMMA QT cable), so an H36
> rollback simply **removes** it — no rework is left behind on the EBB36, and the Plimsoll/`JP2`/MOD-1 state is
> irrelevant to the C04 build. `[§11.1]`

---

## 8. Remaining UNKNOWNs — each with the bench action that closes it

| # | UNKNOWN | Bench action |
|---|---|---|
| 1 | **`P4` probe-port pitch** (not in the schematic; symbol grid only) | **calipers**, before crimping the 5-pin plug. Assume **2.54 mm** `[§0.29.6.5]` |
| 2 | **`mini_ads1220` component heights** (3D models only, no drawings) | **RETIRED by `D-20261209h`** for planning purposes — the toolhead load cell is now the Adafruit 6432, whose board is a flat breakout on **four** mount holes (`[§0.27.5]`). Still open if the Plimsoll is ever used: measure the tallest part on the bottom face before choosing standoff length `[§0.28.4]` |
| 3 | ~~**`sense_resistor` of the EBB36's TMC2209**~~ **CLOSED 2026-12-17 by the official Gen2 schematic** (`SCH.pdf` p3: `R3 0R11` on `BRA`, `R5 0R11` on `BRB`, fixed population): **`0.110`** | no longer a gate — **optional 30-second confirmation** by eye/meter on `R3`/`R5` before the first extruder move `[§0.34.1]`. Still open on the same sheet: the driver-NTC **beta** (only `NTC100K` printed) — cold read at Gate 5 `[§0.34.2]` |
| 4 | **`PA4` internal pull-up state** | inferred from the vendor sample (no `^`) and the `PB14` lesson; **closed by observation**: tach rpm at Gate 4 `[§0.24.9 Q3]` |
| 5 | **Blower current per fan at 24 V** | Gate 4's all-three-100 % supply watch `[§0.24.9 Q5]` |
| 6 | **Whether the lowrider/Pico-MMU stack can consume a toolhead-MCU-hosted `filament_switch_sensor`** | not needed for this window (no MMU today); it decides *only* whether the future sensor is wired at all `[§0.29.5]` |
| 7 | **`P5`'s silkscreen marking** | verify with a meter (5 V on `P4.4` with the jumper at 1–2) rather than trusting the print `[§0.29.6.5]` |
| 8 | The relief notch on the module's left edge (~R1.22 mm, `y 40.36–42.80`) | **cosmetic/mechanical only**; purpose **UNKNOWN**, no electrical consequence `[§0.28.4]` |
| 9 | `U12` (LIS2DW12) pin repurposing as an MMU switch input | **not attempted** — electrically deselectable, mechanically unreachable; irrelevant to this window `[§0.29.2]` |
| 10 | **A 3.3 V source on the EBB36 for the C04.** `P6` is **5 V-only** per BTT's schematic `[§0.27.4]`; whether any exposed pad can feed the module 3.3 V is **UNKNOWN** | meter `P6` and hunt for a 3.3 V pad **before** the power-decision card is finalised (§11.2.1) |
| 11 | **TI SBAS780 Fig 79 values** (`RF1`, `RF2`, `CDIF1`, `CDIF2`, `CCM1`, `CCM2`) — the topology is known, the numbers are in the figure/table we have not transcribed | open the datasheet at build time and copy the table; **do not** substitute plausible values (§11.2.3) |
| 12 | **C04 noise floor at 330 SPS** with our cell and this cluster | the bench run in §11.3 — "sane and quiet counts" is the same acceptance shape as Gate 3 |
| 13 | **I²C clock headroom**: does the pair work at 400 kHz (Fast mode), and is 1 MHz (Fast-Plus) even worth attempting? | `i2c_speed` ladder 100 k → 400 k on the bench; **1 MHz is UNKNOWN and not planned** (§11.2.2) |

---

## 9. What this window deliberately does **not** do

- No MMU work: no toolhead filament sensor is fitted, and `PB8` is **reserved, not used** `[D-20261208w, §0.29.6]`.
- ~~No `ADS122C04`/Adafruit-6432 migration — demoted to an optional future upgrade `[§0.29.6.4]`.~~ **REVERSED
  2026-12-13 by `D-20261209h`:** the Adafruit 6432 (`ADS122C04`, I²C) **replaces** the Plimsoll for the toolhead load
  cell. What is still true: it is **not built in this window** — it is gated on the external driver being adopted
  (host install + EBB36 rebuild/flash + §11.3). See §11 and `[§0.33]`.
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
| 3 | `LOAD_CELL_READ` 60 s: no timeouts, sane counts | **⚠ VOID in the EBB36 window** (`D-20261209h`): the module is now the Adafruit 6432, its driver is the external fork (§0.33) and not yet adopted/flashed; the C04 gate is §11.3 | stop — see §11.3 |
| 4 | fans 25/50/100 %, tach at 25 %+, no brownout | yes | stop — electrical budget |
| 5 | hotend + NTC temps plausible, 150 °C hold | yes | check `pullup_resistor`/`sensor_type` |
| 6 | `CARTOGRAPHER_QUERY` returns mm | yes | restore model from snapshot |
| 7 | physical nozzle/gantry check **by hand** | yes | fix mechanics first |
| 8 | `G28` → mesh (positive sample lines) → `SAVE_CONFIG` → post-mesh snapshot → `SHAPER_CALIBRATE` → restart stable | yes | full klipper restart, re-check position, retry once |

**Phase 0** = paper checks + snapshots; **Phase 1** = flash + by-id identity; **Phase 2** = `JP2`/MOD-1 + module
power-up; **Phase 3** = harness + hazard checks; **Phase 4** = the swap; **Phase 5** = config; **Phase 6** = gates 1–8.

**⚠ 2026-12-13:** Phases **2** and **3** are **RETIRED** (`D-20261209h`) — Plimsoll module rework + soft-SPI harness.
Their C04 replacement steps are §11.2; gate **3** is void here and its C04 form is §11.3.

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
| 3 | **VOID this window** — the load cell is parked (operator: not counted). **Retargeted 2026-12-13 (`D-20261209h`):** it returns as the **C04** gate (§11.3), and only after the external driver (§0.33) is adopted, patched, rebuilt+flashed. |
| 4–8 | unchanged |

## 10.5 Artifacts produced by this pivot (all local, nothing pushed)

| Path | Contents |
|---|---|
| `ebb36-can-repin-map.md` | operator wiring card, CAN-flavoured |
| `ebb36-can-config/APPLY.md` | apply instructions, two legal upload sequences, rollback, errata |
| `ebb36-can-config/printer.cfg.proposed` + `.diff` | the config pack, built mechanically from the byte-exact live file |
| `ebb36-can-config/cartographer.cfg.proposed` + `.diff` | the one-line scanner transport edit, marked *DO-ENABLE-AFTER-V4-CAN-FLASH* |
| `ebb36-can-config/pull-20261213-213529/` | raw read-only pulls, the four live configs (sha-verified), `can-evidence.md` |
| `ebb36-can-config/loadcell-c04.cfg.draft` | **added 2026-12-13 (`D-20261209h`), rewritten 2026-12-17 to the adopted driver's real option names (`[§0.33]`)**: the future `[load_cell c04]` block for the Adafruit 6432 — **DO NOT APPLY**, the EBB36 lacks the MCU C driver and the fork's two blocking defects are unfixed. See §11. |

**Standing rule, restated here as in every artifact of this pivot: nothing is pushed to any remote. Local commits
only. The EBB42 chamber code (chamber heater + recirculating HEPA) never leaves this machine.**

---

# 11. AMENDMENT — 2026-12-13: the load cell is an Adafruit 6432 (ADS122C04, I²C); Plimsoll RETIRED

**Decision:** `D-20261209h` (operator) — the **Adafruit 6432** (`ADS122C04`, I²C, STEMMA QT breakout) **replaces** the
`mulcmu/Plimsoll mini_ads1220` for the toolhead load cell. `D-20261209i` adds the standing condition: an **exhaustive
search** of existing implementations answers "does a driver already exist?" **before** any code is written, and any
driver would live in a **separate fork project** of mainline Klipper — never in this repo.

> **STATUS: DRIVER EXISTS EXTERNALLY — NOT YET ADOPTED.** `D-20261209l` (operator): the driver was **completed by
> another team** at `0dysseusRex/klipper-ADS122C04`, branch `feature/ads122c04-driver` @ `b277340` (a full Klipper
> fork, base `v0.14.0`). **2026-12-18 re-verification on the current head `392a1ec61a0bc3a96aa4c822571f30a96a98e332`
> (handoff 036): VERDICT ISSUES FOUND — B1–B3 are NOT fixed.** The fix-claiming commit `15d9d21` is line-ending-only
> (no content diff vs `b277340` after CRLF normalisation); `17ada6f` / `392a1ec` are docs-only. Report:
> `.ai/reports/2026-12-18-ads122c04-driver-reverify-for-authoring-team.md`. The adoption review (`§0.33`) **supersedes the `§0.31` build plan**: the driver is MCU-side C
> (the stock EBB36 image cannot host it) and carries **two blocking defects** as committed. Nothing in this section may
> be built, wired to a live MCU, or flashed until (a) the fork's host files are installed, (b) the two defects are
> fixed, (c) the EBB36 is rebuilt+flashed (§11.2.6), and (d) the §11.3 bench passes. The draft config
> (`ebb36-can-config/loadcell-c04.cfg.draft`, rewritten 2026-12-17 to the fork's real option names) carries the same banner.

Evidence base: handoff **§0.26.4** (chip vs board), **§0.27.1–§0.27.8** (module, wiring math, mount, driver size),
**`§0.31`** (build plan — **SUPERSEDED BY `§0.33`**), **`§0.33`** (adoption review of the external driver). Every
number below carries its source; anything without one is **UNKNOWN**.

## 11.1 What is retired, what survives

| Item | Was (Plimsoll, retired) | Now (C04) |
|---|---|---|
| Module rework | `JP2` re-bridge 1–2 → 2–3, MOD-1 `U5.5`→`J1.2` 3.3 V strap (Phase 2) | **none** — the module is a finished breakout |
| Harness | 7 conductors, 2 mm pitch, 5-case mis-pin hazard map (Phase 3) | **4 conductors on one keyed STEMMA QT cable + 1 `DRDY` jumper from `JP2`** = 5 wires (11.2.2) |
| Transport | soft SPI + phantom `cs_pin: EBB:PA2` + `data_ready_pin: PD0` | **soft I²C**: `i2c_mcu: extruder_mcu`, `i2c_software_scl_pin: extruder_mcu:PA7`, `i2c_software_sda_pin: extruder_mcu:PA6`; **DRDY REQUIRED**: `data_ready_pin: extruder_mcu:PD0` |
| Freed pins | — | **`PB5`, `PA2` → FREE**; **`PD0` is RE-CONSUMED** as the driver's required `data_ready_pin` (`DRDY`) — not free (see `ebb36-can-repin-map.md`). The `P4` probe port becomes **filament-sensor-reserved-only** — the one-plug MISO sharing is gone |
| Analog front end | on the Plimsoll board (R7/R8 100 Ω, C7 100 nF, J3 JST-PH) | **we build it**: TI **SBAS780 Fig 79** cluster, values **UNKNOWN** (11.2.3) |
| Mount | one M3 standoff, non-conductive refused | **four** holes — better, and the **metal-standoff-to-chassis-ground** rule survives (11.2.5) |
| Gate 3 | 60 s, `data_ready` timeout count | **§11.3** — I²C error count instead of timeout count |
| `[load_cell plimsoll]` block | §5.3 | `[load_cell c04]` → `loadcell-c04.cfg.draft`, **DO NOT APPLY** |

## 11.2 The new build — in this order

### 11.2.0 Step zero: adopt the external driver (supersedes the §0.31 build-from-scratch plan)

Klipper mainline's `klippy/extras/load_cell.py` still accepts only four sensor families (`hx71x`, `ads1220`, `cs1237`,
`ads131m0x`) and **none of them speaks I²C** `[§0.26.5, load_cell.py:534-541]`. The driver was **completed by another
team** (`D-20261209l`): `0dysseusRex/klipper-ADS122C04`, branch `feature/ads122c04-driver` @ `b277340` (driver commits
`ce07de4` + `78b0257`, base `c9559fa0` = the `v0.14.0` release commit; the branch head is that plus a merge of upstream
master `9ef7a5b`). Adoption review and verdict: **`§0.33`**.

> **2026-12-18 re-verification on the current head `392a1ec61a0bc3a96aa4c822571f30a96a98e332` (handoff 036):
> VERDICT ISSUES FOUND — none of B1–B3 is fixed.** The commit whose message claims the fixes (`15d9d21`) is
> line-ending-only (CRLF rewrite; `git diff --ignore-cr-at-eol b277340 15d9d21` is empty) and `17ada6f` /
> `392a1ec` are `docs/Config_Reference.md`-only. The report for the authoring team is
> `.ai/reports/2026-12-18-ads122c04-driver-reverify-for-authoring-team.md`; the loadcell window stays PARKED
> until a commit that actually changes the code lands (`D-20261218f`, `D-20261209n`).

**Adoption steps (the fork rule `D-20261209i` still holds: the driver lives in a separate project, never in this repo):**

1. **Separate full-clone checkout** of the fork's branch — *not* the GitHub fork UI, never copied into our trees:
   `git clone --branch feature/ads122c04-driver https://github.com/0dysseusRex/klipper-ADS122C04 ~/klipper-ads122c04`
   (or `git fetch` that branch into the existing separate clone). The fork is a **full Klipper tree**, not a patch repo.
2. **Host install** on the CB1 klipper: take only the driver's own changes onto our `v0.14.0-7` tree —
   `klippy/extras/ads122c04.py` (new) plus the **2-line registry** in `load_cell.py` and `load_cell_probe.py`
   (`from . import ads122c04` + `sensors.update(ads122c04.ADS122C04_SENSOR_TYPES)`; `ADS122C04_SENSOR_TYPES =
   {'ads122c04': ADS122C04}`). **Do not merge the fork's `b277340` tree**: its second parent is upstream master
   `9ef7a5b` — 17 upstream commits after `c9559fa0` (v0.14.0), 10 of them after our live `v0.14.0-7-ge6c3e65f`
   (`probe.py` / `probe_accuracy.py` etc.). A cherry-pick of `ce07de4` + `78b0257` or a 3-file copy is enough —
   upstream changed none of the driver's interface files between `v0.14.0` and `9ef7a5b` (`§0.33`). Re-derived on
   the 2026-12-18 head `392a1ec` (handoff 036): the content set is still exactly `ce07de4` + `78b0257`; `15d9d21`
   carries no content (CRLF rewrite) and `17ada6f` / `392a1ec` are `docs/Config_Reference.md`-only (skip all
   three; `392a1ec` also regresses a fence: `` ```[load_cell] `` at `docs/Config_Reference.md:5473`). Add the
   authoring team's real fix commit to the cherry-pick list when it lands.
3. **The authoring team fixes the two blocking defects first** (`§0.33`, `D-20261209n`): `ads122c04.py:25 WREG_MASK =
   0xE0` (must be `0x0C`-class register mask; as written every register command addresses register 0 and
   `_setup_chip`'s read-back fails on register 0) and `ads122c04.py:229 self._burnout_check_pending = self.bcs` (`bcs`
   is undefined → AttributeError on every measurement start). Also the three `\\` line-continuation typos in the
   fork's `src/Kconfig` (lines 195, 289, 293) or `make menuconfig` cannot parse it. **Still unfixed at head `392a1ec`
   (2026-12-18 re-verify, handoff 036 — ISSUES FOUND); the loadcell window stays PARKED until they are in a commit.**
4. **Firmware rebuild + flash** — the driver is **MCU-side C** (`src/sensor_ads122c04.c`): the current stock EBB36 CAN
   image does **not** contain `config_ads122c04` / `query_ads122c04` / `query_ads122c04_status` /
   `ads122c04_attach_trigger_analog`; follow §11.2.6.
5. Only then the config (§11.2.7) and the §11.3 gate.

What the fork really is (from `§0.33`): config surface is `[load_cell]` section options — `sensor_type: ads122c04`,
`i2c_mcu`, `i2c_bus`/`i2c_address`/`i2c_speed` or `i2c_software_scl_pin`/`i2c_software_sda_pin`, **`data_ready_pin`
(REQUIRED, no default)**, `input_mux` (default `AIN0_AIN1`), `gain` (`1..128`, default `128`), `sample_rate` (normal
20/45/90/175/330/600/1000 + turbo 40/90/180/350/660/1200/2000, default `660`), `vref` (**choice** `internal`/`external`/
`avdd`, default `internal` — not a float), `pga_bypass`, `burnout_current_sources`, `use_internal_temp`,
`conversion_mode` (inert: START and START_SYNC are both `0x08`), `idac_current`/`idac_1_pin`/`idac_2_pin`. There is
**no separate `[ads122c04]` section** even though the fork's `docs/Config_Reference.md` draws one; all options live in
the `[load_cell]` section, and every pin must be written **`extruder_mcu:…`** (bare names resolve to the mainboard
`mcu` and the driver's same-MCU check rejects them).

### 11.2.1 Power decision card (`P6` is 5 V-only)

The module has **no regulator**: its STEMMA power pin is `VIN` 2.5–5 V and the board's own **10 kΩ pull-ups (R1) go to
VIN**, so the supply choice *is* the bus-level choice `[§0.27.1]`.

| Option | What it means | Consequence | Verdict |
|---|---|---|---|
| **A. 5 V from `P6` pin 1** | `VIN` = 5 V ⇒ the module's pull-ups idle the bus near 5 V, clamped by the EBB's `RB521S-30` (`D13`/`D15`) to ~3.6 V through `470 Ω` (`R40`/`R41`) | the ADC's own `V_IH` is `0.7 × DVDD = 3.5 V` at `DVDD` = 5 V ⇒ **~0.1 V of margin**, and the clamp path sinks ~**140 µA** while a line is low — both read from the BTT schematic + TI's DC table, `[§0.27.4]` | **works, worst margin** — metre it before committing |
| **B. `VIN` = 3.3 V** | pull-ups idle at 3.3 V, clamp never conducts, ADC `V_IH` drops to ~2.31 V | **preferred** — but the EBB36 exposes **no 3.3 V connector pin**; the tap is a **bench hunt (UNKNOWN)**, never a guess soldered to a regulator pin | preferred **if** found |
| C. 5 V + a level shifter | — | a fifth part in the toolhead for no gain | rejected |

**Meter checks before either option is committed** (module unplugged first):
1. `P6` pin 1 → `GND` = **5.0 V ±5 %**; `P6` signal pins idle = **3.3 V** (proves the board's `R34/R35` pull to 3.3 V).
2. With the module on 5 V and the bus idle, measure the signal high level: near **3.6 V** (clamped) is the documented
   behaviour; anything below **3.5 V** means option A is marginal and B becomes mandatory.
3. Busy bus: high ≥ 3.5 V and low ≤ 0.4 V (`V_IL`) at the module end, and ≥ 2.31 V (`0.7 × 3.3 V`, G0B1) at the MCU.

### 11.2.2 The five wires (STEMMA QT → `P6`, plus mandatory `DRDY`)

| STEMMA QT / pad | `P6` | MCU pin | Config key (adopted driver, `§0.33`) |
|---|---|---|---|
| `V+` (red) | pin 1 (`5 V`) | — | — |
| `GND` (black) | pin 2 | — | — |
| `SDA` | the board's `SDA` pin | **`PA6`** | `i2c_software_sda_pin: extruder_mcu:PA6` |
| `SCL` | the board's `SCL` pin | **`PA7`** | `i2c_software_scl_pin: extruder_mcu:PA7` |
| **`DRDY`** (`JP2` pad / header pin) | — (jumper) | **`PD0`** | **`data_ready_pin: extruder_mcu:PD0` — REQUIRED** |

* The **STEMMA QT / JST-SH connector is keyed and cannot be reversed** — that retires the whole 5-case mis-pin map
  that Phase 3 needed for the 2 mm header `[§0.27.2]`.
* **Pin-number order on `P6` is not asserted here** — follow the connector silk, then confirm with the meter (the two
  signal pins are the ones that read 3.3 V to `GND` while the module is unplugged).
* **Soft I²C is required, not a preference:** `PA6`/`PA7` are not an I²C alternate function on the G0B1, so there is no
  hardware-I²C peripheral to bind. Klipper bit-bangs any two GPIOs (`bus.py:302-327`, `[§0.26.5]`).
* **Clock ladder:** start at `100000`. `400000` (Fast mode) is a bench measurement, not an assumption. **1 MHz
  (Fast-Plus) is UNKNOWN and is not planned.**
* **`DRDY` is mandatory with this driver** — the fork's `ads122c04.py` reads `config.get('data_ready_pin')` with **no
  default** (the 2-pin vs 3-pin question is settled to **3-pin** by the real implementation, `§0.33`), and its MCU C
  code polls that pin with a timer then reads `RDATA`. `JP2` breaks `!DRDY` and `!RESET` out (each with a 10 kΩ
  pull-up, `R3`/`R4`) `[§0.27.1]` — wire `!DRDY` → **`PD0`**, leave `!RESET` unconnected.
* **Pin namespace:** every pin is written **`extruder_mcu:…`** (with `i2c_mcu: extruder_mcu`). Bare names resolve to
  the mainboard `mcu` and the driver's same-MCU check rejects them (`§0.33`).
* **No `CS`, no `SPI`.** The C04 has a real address (`0x40` on this module) instead of a chip select; `i2c_address: 64`.

### 11.2.3 The analog cluster — TI **SBAS780 Fig 79**, hand-built

The Adafruit 6432 is a **bare breakout**: it has the ADC, the address straps, the pull-ups and the decoupling, and
**no excitation and no input filtering** — `JP1` carries only `AIN0`–`AIN3` plus `REF_P`/`REF_N` `[§0.27.1]`. **Where
TI's Fig 79 puts the filter ring, this board puts nothing.** The bridge front end is ours:

| Element | Role | Value |
|---|---|---|
| `RF1`, `RF2` | series input resistors, differential pair | **UNKNOWN — from SBAS780 Fig 79 / its table** |
| `CDIF1`, `CDIF2` | differential filter caps across the inputs | **UNKNOWN — same source** |
| `CCM1`, `CCM2` | common-mode caps to the reference/ground | **UNKNOWN — same source** |

**Do not invent these values.** The figure is the design; transcribe its table at build time. Layout rules that are not
negotiable: cluster at the **module end**, twisted pair to the cell, no long single-ended runs, and the excitation
return kept out of the sense pair.

### 11.2.4 Cell + excitation wiring (and the ratiometric option)

Four-wire bridge: `E+`/`E−` excitation, `AIN0`/`AIN1` differential sense. TI's Fig 79 runs **1 kg at 3 mV/V, 5 V
excitation, gain 128** with the reference taken ratiometrically — the Adafruit board can follow it because **`REF_P`/
`REF_N` are on `JP1`** `[§0.27.1]`.

**Ratiometric reference (preferred):** wire `REF_P`/`REF_N` **across the excitation** instead of relying on the internal
reference. The reading then scales with excitation and excitation drift cancels, and it needs **two fewer wires** than
bringing a separate reference out `[§0.27.7]`. Two cautions: `REF_P`/`REF_N` are **not** an excitation source (the
excitation is ours to provide), and the excitation must not exceed the ADC's reference range. If the module's `AVDD`
serves as the reference instead, the same ratiometric result holds — **decide with the meter, not from memory.**

Config spelling with the adopted driver (`§0.33`): `vref` is a **choice** (`internal` | `external` | `avdd`, default
`internal`), **not a millivolt float**. Ratiometric on `REF_P`/`REF_N` = `vref: external`; `AVDD` as reference =
`vref: avdd`; internal reference = `vref: internal`.

### 11.2.5 Mount

The 6432 has **four mounting holes** on a **25.5 × 17.7 × 4.7 mm / 1.6 g** board `[§0.27.1, §0.27.5]`, so the Plimsoll's
"single standoff or a two-point bracket" problem (dropped by the operator, `D-20261208u`) disappears. Rules that do
**not** change:

* **Metal / electrically conductive standoff(s) to chassis ground.** Every EBB36 mounting hole is tied to ground through
  **100 kΩ** and BTT requires conductive mounting for the motor-ESD bleed (`bttwiki.txt:441-443`).
* **The hole spacing / pitch is not recorded — UNKNOWN.** Measure before drawing a bracket.
* Keep the module **off** the load path: only the cell's mechanical path takes the force; the PCB must not be bent by
  the measuring load.

### 11.2.6 Firmware rebuild + Katapult CAN flash for the ADOPTED driver (G0B1, CAN mode)

The toolhead MCU is a **G0B1 running Klipper's CAN application at `0x08002000`**, uuid **`cd2e6e579199`**, behind
Katapult `[§0.30.1]`. **This rebuild is mandatory with the adopted driver** (`§0.33`): `src/sensor_ads122c04.c` is
MCU-side C, so the EBB36 image built from mainline `v0.14.0` cannot answer `config_ads122c04` and klippy stops at
command lookup even if the host side is installed.

1. **Build tree = the fork's branch in its own separate checkout** (`§11.2.0` step 1), *not* our trees. Fix the
   fork's three `\\` line-continuation typos in `src/Kconfig` first (`§0.33`) or `make menuconfig`/kconfiglib cannot
   parse the file: the `WANT_ADS122C04` block and the two lines it was folded into. **Still unfixed at head `392a1ec`
   (`src/Kconfig:195, 289, 293`; kconfiglib parse fails) — handoff 036.**
2. Start from the operator's **own** build config `/home/rex/klipper/.config` (recorded 2026-12-13 19:08: `G0B1`,
   `CANBUS=y`, `CANBUS_FREQUENCY=1000000`, `FLASH_APPLICATION_ADDRESS=0x8002000`). Copy it into the fork checkout,
   run `make menuconfig` there and enable **`[*] Support for ADS122C04 24-bit ADC load cell`** (`WANT_ADS122C04`,
   depends on `HAVE_GPIO_I2C`; `WANT_I2C` and `WANT_SOFTWARE_I2C` default `y` on the G0B1) — leave every other answer as
   the recorded `.config` had it: `Micro-controller Architecture = STMicroelectronics STM32`, `Processor model =
   STM32G0B1`, `Bootloader offset = 8KiB bootloader (Katapult)`, `Clock Reference = 8 MHz crystal`, `Communication
   interface = CAN bus` on the board's CAN pins, `CAN bus speed = 1000000`. Save; verify `.config` differs from the
   recorded one only by `CONFIG_WANT_ADS122C04=y` (and its `HAVE_*`/`WANT_*` selects).
3. The fork's `src/Makefile` already carries `src-$(CONFIG_WANT_ADS122C04) += sensor_ads122c04.c` — no hand edit.
   `make` on the CB1. Record the resulting `out/klipper.bin` **sha256** in the handoff before flashing.
4. Enter Katapult and flash over CAN:
   `~/klippy-env/bin/python ~/katapult/scripts/flash_can.py -u cd2e6e579199 -f ~/klipper-ads122c04/out/klipper.bin`
   (only after the two host-side blocking defects of `§0.33` are fixed — a firmware that advertises commands the host
   driver crashes on buys nothing).
5. **Config-hash / dictionary discipline:** the host must be restarted **as a full klipper service**, not
   `FIRMWARE_RESTART`, after a CAN reflash (dead-fd lesson, `D-20261208d`). Record the new
   `Loaded MCU 'extruder_mcu' <N> commands` line and the delta against the pre-flash count — that delta **is** the proof
   the new commands made it into the image. The module adds 4 `DECL_COMMAND`s (`config_ads122c04`, `query_ads122c04`,
   `query_ads122c04_status`, `ads122c04_attach_trigger_analog` under `CONFIG_WANT_TRIGGER_ANALOG`) plus their response
   formats — the message count rises; **exact N is recorded at flash time, not predicted here**. A silently unchanged
   count means the wrong binary was flashed.
6. **Never flash `1d50:606f`** (that is the H743 bridge, not a target). **Never power-cycle the mainboard** to "fix"
   the bus. One transport only: the EBB36 must not have USB and CAN connected at the same time.

### 11.2.7 Config

The object is **not** in `printer.cfg` and **must not** go into `printer.cfg.proposed` (frozen at sha `4e3ec67d…`).
The future block lives in `ebb36-can-config/loadcell-c04.cfg.draft` — **rewritten 2026-12-17** to the adopted driver's
REAL option names (`§0.33`): `[load_cell c04]` with `sensor_type: ads122c04`, `i2c_mcu: extruder_mcu`,
`i2c_software_scl_pin: extruder_mcu:PA7`, `i2c_software_sda_pin: extruder_mcu:PA6`, `i2c_address: 64`,
`i2c_speed: 100000`, `data_ready_pin: extruder_mcu:PD0`, `input_mux: AIN0_AIN1`, `gain: 128`,
`sample_rate: 330`, `vref: internal` (or `vref: external` for the ratiometric wiring, 11.2.4 — a **choice**, no float).
There is **no `[ads122c04]` section** and no `i2c_bus`/hardware-I²C key. When — and only when — the driver is adopted,
patched, built and flashed:

1. snapshot `printer.cfg` (its sha changes with every `SAVE_CONFIG` — always snapshot *before* the edit),
2. append the block (or `[include]` the file), fix the placeholders (`counts_per_gram`, `reference_tare_counts` are
   **bench numbers, not guesses**; the driver's own `counts_per_gram` is an option of `[load_cell]`, not of a chip),
3. restart, confirm the MCU configures, then run **§11.3**.

## 11.3 Gate 3 replacement — the C04 acceptance

Runs on the **bench** (module alone, on the toolhead MCU, printer idle). All seven, in order; stop at the first failure.

1. **Dictionary proof:** `Loaded MCU 'extruder_mcu' N commands` — `N` rose by the driver's commands (11.2.6 step 5).
2. **Parse + configure:** klippy starts, `[load_cell c04]` is accepted, the MCU reports `configured`.
3. **60 s read, zero bus errors.** The Plimsoll gate counted `data_ready` timeouts; here the equivalent is a count of
   **I²C errors** (NAK / timeout / retry) — must be **0**.
4. **Sample rate ≈ 330 SPS.** Count samples over 60 s; a large shortfall means the soft-I²C poll loop cannot keep up and
   the `sample_rate` claim is wrong.
5. **Quiet at rest, sane under load:** stdev over 10 s with nothing on the cell, then a **known weight** (100 g) applied
   and removed three times — counts must move monotonically and return.
6. **Electrical noise:** hotend heater on, then both blowers at 100 %, then 24 V heaters cycling — **no count jumps**.
   This is the same physical test Gate 3 ran, only the failure mode being watched has changed.
7. **Repeatability:** ten identical placements of the same weight; record the spread. The acceptance number is **UNKNOWN
   until step 5 produces the noise floor** — set it then, do not pick it now.

## 11.4 Risks (in the order they are likely to bite)

1. **The driver exists but is not runnable as committed.** `D-20261209l` turned the "write a driver" risk into an
   "adopt + patch a driver" risk: two blocking defects in `b277340` (`self.bcs` AttributeError; `WREG_MASK = 0xE0`
   register mask) and a broken `src/Kconfig` (`\\` continuations) must be fixed first (`§0.33`), then the EBB36 is
   rebuilt and flashed once (`§11.2.6`). **As of the 2026-12-18 re-verification on head `392a1ec` none of the three
   is fixed — the fix-claiming commit `15d9d21` is line-ending-only (handoff 036); the report went back to the
   authoring team and the loadcell window stays PARKED (`D-20261218f`).** The original ≈400–500-line estimate
   (`§0.27.4`) is now the size of the driver we received (385 py + 208 C lines), not a cost we still pay.
2. **Fork maintenance.** The driver lives in a separate full Klipper fork (`D-20261209i`); that fork is ours to rebase,
   and the merge commit `b277340` already drags 17 unrelated upstream commits (10 of them after our live
   `v0.14.0-7-ge6c3e65f`, via second parent `9ef7a5b`). Take only the two driver content commits (`ce07de4` +
   `78b0257`; re-derived unchanged on head `392a1ec`) onto our `v0.14.0-7` tree; skip `15d9d21` (CRLF-only) and the
   two docs-only commits (`17ada6f`, `392a1ec`, the latter regresses a fence at `docs/Config_Reference.md:5473`).
   Upstreaming it is a PR the operator would have to open.
3. **5 V / clamp margin** on `P6` (11.2.1): the only documented supply is the one with the worst margin.
4. **Soft-I²C timing.** 400 kHz bit-banged on a 64 MHz G0B1 that is simultaneously streaming step pulses is not free;
   330 SPS at 24 bits needs ~1 kB/s, which is modest, but the bus is shared with nothing else only if we keep it so.
   The driver's MCU C code bit-bangs from a task (`i2c_dev_read`) and relies on the timer poll keeping up.
5. **DRDY is now mandatory — and the data path is C-side.** The driver polls `data_ready_pin` from an MCU timer and
   reads `RDATA` on the edge (the 2-pin variant is not implemented); if the `JP2` jumper is missing or mis-pinned
   the poll never fires. A missed edge is counted as an error/overflow, not silently interpolated. `§0.33`.
6. **Bare breakout.** Excitation, filtering and layout are ours (11.2.3); a bad layout looks exactly like a driver bug.
7. **New mechanics.** New mount, new cell wiring ⇒ `counts_per_gram` and the tare reference are re-derived from zero.
8. **The fork's docs are wrong about the config section and several defaults.** It draws a separate `[ads122c04]`
   section (options actually belong in `[load_cell]`), lists wrong sample rates / IDAC values, calls
   `data_ready_pin` optional (it is required), and documents `burnout_current_sources` default True (code: False).
   The **code** is the contract; `§0.33` records each mismatch. The draft is written to the code.

## 11.5 What this section does not claim

* It does **not** claim the C04 build is ready, or that the pin budget is merely "easier" — it claims **two** pins
  stay free (`PB5`, `PA2`), `PD0` is re-consumed as the required `DRDY` wire, `PA6`/`PA7` are the I²C pair, and one
  connector (`P4`) becomes sensor-reserved-only.
* It does **not** assert the Fig 79 values, the 330 SPS noise floor, the 3.3 V availability, or 400 kHz/1 MHz operation.
  Those are §8 rows 10–13 and §11.3.
* It does **not** claim the external driver works: two blocking defects are open (`§0.33`), and nothing has been built,
  flashed or measured on hardware for it.
* It does **not** change any verified artifact: `printer.cfg.proposed` stays byte-identical at sha `4e3ec67d…`.

