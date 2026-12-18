# EBB36 Gen2 — re-pin map card (CAN mode)

**For:** the operator's bench session, 2026-12-13. **Order:** `01a272d5` (lead), pivot
**D-20261208z** (EBB36 Gen2 is live on CAN, uuid `cd2e6e579199`, second node EBB42
`7e6b0e05d61f` present and **not to be touched**).

**Revision 2026-12-13 (`01a2731c`, `D-20261209h`):** the **load cell is now an Adafruit 6432
(`ADS122C04`, I²C)** — the Plimsoll/`mini_ads1220` and its **R2** harness are **retired**. §4 is
rewritten; **`PB5`, `PD0` and `PA2` return to FREE** (§2, §3, §5). Everything else on this card is
unchanged.

**This card is a wiring sheet, not a config.** The matching config changes are in
`ebb36-can-config/printer.cfg.proposed` (+ `APPLY.md`); the observed CAN topology is in
`ebb36-can-config/pull-20261213-213529/can-evidence.md`.

**Standing rule, restated: nothing here is uploaded or pushed. Local commits only. The
EBB42 chamber code never leaves the local machine.**

**Status of the CAN link: already proven.** The board answers on `can0` as
`canbus_uuid=cd2e6e579199, Application: Klipper` while its USB-C is unplugged. Do **not**
re-flash, do **not** change the USB/CAN jumper, do **not** touch its Katapult state — it
works. Everything below is the *wiring of the toolhead*, not the firmware.

---

## 0. Before you power 24 V — six physical checks

| # | Check | Why |
|---|---|---|
| 1 | 24 V goes in through the **adapter board's XT30 (`P8`)**, V+ and GND correct. The adapter is **mandatory**; the adapter's own Type-C **cannot** power the board. | bttwiki + schematic sheets 4-5 [0.23.1] |
| 2 | **The EBB36's USB-C port is left EMPTY.** Never USB + CAN together. | one transport only — a live USB link next to a live CAN node is the classic way to brick a session [0.23.4, 0.24] |
| 3 | **CAN is the 2-pin JST-XH connector on the board, not the Type-C.** `PB12/PB13`, jumper-selected. The other end goes into the **mainboard's CAN screw terminals** — ferrules, H→H / L→L, same way on both EBB boards. **Leave the 120 Ω jumper FITTED on BOTH EBB boards** → **~60 Ω at rest is correct as built** (the mainboard has no user-facing terminator; H-A/`D-20261209f` says its internal one switches out while the heater plug is occupied). | wiki [0.23.1 row "CAN"], `D-20261209a`, §1.1 + §1.1.1 |
| 4 | **All three fan outputs must be jumpered to 24 V** (FAN0, FAN1, FAN2). The FAN0 and FAN2 jumpers are in **REVERSED pin order** — read each silkscreen separately, do not copy one to the other. | boxed hazard, §0.23.1 / §0.24.9 Q5 |
| 5 | Heater on **HE0** screw terminals, thermistor on **TH0**, X endstop on the **Endstop** input. **Heater lead gets a crimped insulated ferrule — never a tinned/soldered end, never bare stranded wire.** No wire is left on an old H36 header. | this card, §1.2 and §2 |
| 6 | The old **H36 is physically out** and its USB cable is gone. The toolhead USB hub is gone from this path (`P7` passthrough left empty). | this card, §5 |

A wrong 5 V jumper on a 24 V fan is a **silent** failure (fan does not spin → heat creep →
jammed hotend), and a 24 V jumper on a 5 V fan **destroys the fan**. Check 4 is the one that
eats toolheads.

---

## 1. Power and CAN — the transport

| Function | Where on the EBB36 Gen2 | Notes |
|---|---|---|
| 24 V in | adapter board XT30 / AMASS `P8` | adapter mandatory; `LN5016` → 5 V, `RT9020-33` → 3.3 V [0.23.1] |
| Ground | adapter + CAN GND | the CAN pair carries its own reference; keep the pair twisted |
| **CAN H/L** | **2-pin JST-XH "CAN"** on the board edge, `PB12/PB13`, jumper-selected | bus speed **1 Mbit/s**, `sample-point 0.750` — matches the live `can0` [evidence §3] |
| CAN termination | optional 120 Ω jumper on the board | **only if this board is a physical end of the bus.** Leave it as the operator already has it — the bus is ERROR-ACTIVE with zero error counters right now |
| USB-C | **do not connect** | never USB + CAN |
| `P7` USB passthrough | **leave empty — now UNUSED** | it was a downstream port of the on-board `FE1.1S` hub for the Cartographer. The V4 is going to CAN in a *later* window; until then it is back on its own CB1 USB cable |
| USB/CAN jumper | **do not move it** | the working CAN node was brought up with it as it is. Changing it is how a working link stops working |

**The bus you are joining** (measured): `can0` = `gs_usb`, provided by the **printer's own
STM32H743 mainboard** in Klipper's USB-CAN-bridge build — *not* a CB1 built-in CAN and *not*
an external dongle. The same H743 is also a CAN node (`[mcu]`, uuid `570424c137dd`). 1 Mbit/s,
`ERROR-ACTIVE`, all six error counters `0`. Do not power-cycle or re-flash the mainboard:
it is the transport for every other node.

### 1.1 Where the two EBB boards physically land (`D-20261209a`)

Both EBB boards (**EBB36 `cd2e6e579199`** and the reserved **EBB42 `7e6b0e05d61f`**) hang off the
**mainboard's own CAN terminals** — the same two screw terminals. There is **no separate
USB-CAN adapter box**: the mainboard *is* the bridge (see above), so the CAN chain is
mainboard-terminal → EBB42 → EBB36, and the host reaches all of it through the mainboard's USB
link. That is why `canbus_query` shows exactly the two EBB nodes: the third node on the wire is
the mainboard itself, which klippy already owns.

**The connection point is the mainboard's CAN pair, and it is the same `can0` the H743 lives on.**
Measured again for this addendum (`pull-20261213-213529/live-survey-8-canifaces.txt`):

* `ip -br link show type can` → **`can0` only**. There is **no second, built-in CAN interface** on
  the CB1: the only CAN-related modules are `gs_usb`, `can_dev`, `can_raw`, `can`; no
  `sun4i_can`/`m_can`, and `dmesg` shows `gs_usb 8-1:1.0: Configuring for 1 interfaces` at boot.
  So "the CB1's can0" and "the bus the H743 lives on" are the **same single interface**, whose
  driver is `gs_usb` on the mainboard's USB link (`/sys/devices/platform/soc/5101400.usb/usb8/8-1/8-1:1.0`,
  `clock 48000000`).
* Three nodes on that one wire: **mainboard (`570424c137dd`, claimed by klippy)**, **EBB42**, **EBB36**.
* **The EBB42 sitting on the bus unconfigured is benign.** It just idles: Klipper CAN nodes are
  request/response, it has no `[mcu]` entry, so it answers nothing but the occasional bus query and
  consumes no bandwidth. It **is** a real argument for one thing though — evidence that its bitrate
  matches: the host counters show **`bus-errors 0`, `error-warn 0`, `error-pass 0`, `bus-off 0`**. A
  node at the wrong speed would be spraying error frames and driving `error-passive`/`bus-off`.
  Leave it alone.

| Item | Value |
|---|---|
| Wire | twisted pair, CAN-H / CAN-L, 1 Mbit/s at this length |
| **Ferrule size** | **UNKNOWN — not documented in anything fetched for this order.** The mainboard terminal's rated conductor range was never published in the sources in hand, and this household's rule is to say so rather than guess. Practical: measure the terminal opening, use the **smallest ferrule that seats without force** (a 0.5 mm² / AWG-20 ferrule is the common fit for 5 mm-class pluggable terminals), and **never ream a terminal to make a bigger one go in** |
| Termination (**settled — 60 Ω at rest is CORRECT AS BUILT**) | **The mainboard has no USER-FACING terminator**: the OBH432 exposes no jumper, switch or resistor (operator, 2026-12-13) — though it may carry an internal, **plug-state-switched** one (**H-A, §1.1.1**, `D-20261209f`). Either way the two electrical **ends** of this bus are **(mainboard + EBB42) corner** and **(EBB36 toolhead)**, and EBB42 sits at the mainboard's CAN connector so **its 120 Ω terminates that end from beside the terminals**. Correct state = **EBB42 jumper FITTED + EBB36 jumper FITTED** = two terminators = **~60 Ω at rest**. Leave both fitted. Meter check with power **off**: ~**60 Ω** = right; ~**120 Ω** = one terminator missing (it will still enumerate — see below, not a licence); ~**40 Ω** = a third one somewhere. Keep the run and the stubs short (at 1 Mbit/s a stub over ~0.3 m starts to matter) |
| Single-ended is *tolerated*, not *correct* | Operator bench fact: with **one EBB jumper removed → ~120 Ω**, **both nodes still enumerated on `can0`**. That is the expected forgiveness of a short 1 Mbit/s run with one terminator — record it as tolerance, **not** as an acceptable target. A 120 Ω single-ended bus reflects and is the classic source of "works cold, fails warm / fails on a specific message" faults. **Keep both jumpers fitted and the meter at ~60 Ω.** |
| Polarity | H→H, L→L, **the same way on both EBB boards**. One swapped pair takes the whole bus down and it looks like a dead board |

### 1.1.1 Termination model — H-A: a mainboard-internal, insertion-switched terminator (`D-20261209f`)

**Status: HYPOTHESIZED-CONSISTENT.** The operator's model (lead-endorsed as the likeliest) explains **all
four** readings; an earlier revision of this card called the fourth one unreconciled, and that is now
retracted. Refinement of the "mainboard is unterminable" statement: the mainboard has **no user-facing
termination jumper, switch or resistor** — but it can still carry an **internal** terminator that switches
itself in and out of the CAN net.

**H-A.** *The mainboard presents 120 Ω across the CAN net while the **heater plug is EMPTY**, and removes it
when that plug is **occupied** (insertion-switched, or equivalent).* Rationale, from the operator: Sovol
shipped this machine OEM with a toolboard on CAN and resistors at both ends, plus a second CAN plug for the
chamber-heater kit that "just worked" — so a plug-state-aware terminator is exactly what their design would
need to make both configurations correct automatically.

```
 [mainboard CAN terminals] ──┬── EBB42  ← sits AT this corner, terminates this end from beside the terminals
   (no user-facing           │            while its plug is OCCUPIED  → internal terminator OFF
    terminator; possible     │
    INTERNAL switched one)   └──── twisted pair ──── EBB36  ← its 120 Ω terminates the far end
```

| # | Configuration | Plug state | Terminators in circuit | Predicted | Operator measured |
|---|---|---|---|---|---|
| 1 | both EBBs wired, **both** jumpers fitted | heater plug **occupied** | internal OFF ⇒ 120 ‖ 120 | **60 Ω** | **60 Ω** ✓ |
| 2 | both EBBs wired, **one** jumper out | heater plug **occupied** | internal OFF ⇒ 120 | **120 Ω** | **120 Ω** ✓ (both nodes still enumerated ✓) |
| 3 | **only EBB36** wired, its jumper fitted | heater plug **EMPTY** | internal ON ⇒ 120 ‖ 120 | **60 Ω** | **60 Ω** ✓ |
| 4 | same as 3 (the reading that used to look impossible) | heater plug **EMPTY** | as above | **60 Ω** | **60 Ω** ✓ |

**No model other than a hidden third 120 Ω that toggles with plug state explains the triple
{60, 120, 60}.** The four older guesses (probe point, other harness still in the terminals, "disconnected"
board still powered, meter range) are **withdrawn as explanations** — H-A covers the data without them.

#### Falsifiable bench matrix (~10 s per test, **power off**, no risk)

| Test | Setup | Reading | Conclusion |
|---|---|---|---|
| **T1 — does the occupied plug switch it OFF?** | **Both** boards on the bus, **both** EBB jumpers **OUT**, heater plug **OCCUPIED**; meter the mainboard CAN terminals | **open / ∞** | **CONFIRMS H-A** (the internal terminator is switched out by the occupied plug) |
| | | **~120 Ω** | **FALSIFIES H-A** — something else is terminating; then probe the **heater plug jaws themselves** with the plug out to see whether the resistor lives in the plug/harness rather than the header |
| **T2 — does the empty port switch it IN?** | **Unplug the EBB42 cable** from the mainboard (heater port **EMPTY**), EBB36 jumper still **OUT**; meter the mainboard terminals | **~120 Ω** | **CONFIRMS** the circuit engages on the empty port |
| | | **∞ / open** | **keeps it UNKNOWN** — H-A is then neither confirmed nor falsified; the terminator sits somewhere else (or only on the other jack — see the UNKNOWNs) |

Run T1 **with both EBB jumpers out** on purpose: that is the only configuration where nothing else can
contribute 120 Ω, so the reading belongs to the mainboard alone.

#### Practical consequences

* **As-built stays correct under either model.** The resting **~60 Ω** the operator measures is the target
  under H-A, under the plain "two EBB terminators" model, and under any mixture of the two. **Nothing about
  today's wiring changes** — both EBB jumper-120s fitted, leave them.
* **The heater port's termination behaviour is now load-bearing knowledge for the chamber-heater / MMU
  era** (`D-20261208z` reserved the EBB42 for exactly that port's role). Putting the heater kit on that plug
  **may remove the mainboard's terminator** — which is harmless while EBB42 keeps its own 120 Ω fitted at
  that corner, and *not* harmless if someone later removes EBB42's jumper believing the mainboard carries it.
  **Rule for the future: never treat the mainboard as a terminator. Keep 120 Ω fitted on every EBB at a bus
  end, and re-meter after any plug-state change.**
* **OEM-style single-board CAN gets correct termination for free** under H-A — that is presumably why the
  design exists: plug in the OEM toolboard (EBB-side 120 at the far end) with the heater plug empty
  (mainboard-side 120) and the bus is correctly terminated with no user action.

### 1.2 HE0 screw terminals — ferrules (operator: no bare stranded wire)

**What BTT actually says** (`bttwiki.txt`, the "hotend" note):

> "The heater output uses **drop-down, pressure plate type screw terminals**. **Please do not use
> wires with soldered ends** for this connection as it could cause a poor connection if the solder
> creeps with time."

That sentence answers the tolerant-vs-not question directly, and it is **the opposite of a "solid wire
only" note**:

* **Crimped ferrules: fine.** A pressure-plate (clamp) terminal is exactly what a ferrule is designed
  for, and the cage never sees the strands.
* **Tinned / soldered wire ends: do NOT.** This is BTT's own warning; solder creeps under a
  pressure plate, the joint loosens, and on a 5 A heater that is a hot-spot. **Never pre-tin the heater
  lead** — that is the failure this note is about.
* Bare stranded wire: electrically acceptable, mechanically mediocre — the operator's instinct to
  refuse it is right, not over-cautious.

**What BTT does *not* publish, and therefore is UNKNOWN here:** the terminal's **pitch**, its
**part number/marking**, and its **rated conductor range (mm² / AWG)**. The wiki page has no spec
table, and the schematic PDF's extracted text names only the XT30 (`AMASS__2+2PIN_5R0`), the
JST-XH stepper connectors and the on-board jumpers — the heater terminal's manufacturer marking is not
in the text layer. **Do not let anyone invent a part number for it.** Measure the pitch with calipers
(centre-to-centre of the two poles) and match the ferrule **sleeve** to what the cage will actually
swallow.

**Recommended ferrule for the likely heater lead** — choose by **conductor**, not by pitch, because
the conductor is the known quantity:

| Lead | Cross-section | Ferrule class | Notes |
|---|---|---|---|
| 18 AWG silicone (expected, ~120 W @ 24 V ≈ 5 A) | ≈ **0.82–1.0 mm²** | **AI 1.0-6** (insulated pin, 1.0 mm² class, ~6 mm pin) — the operator's expectation, and it is the right class | typical pin tube Ø ≈ 1.4 mm, insulated sleeve OD ≈ 2.6 mm (approximate, brand-dependent) |
| 16 AWG alternative | ≈ **1.31 mm²** | **AI 1.5-6** (or AI 1.5-8 if the cage is deeper than ~6 mm) | pin tube Ø ≈ 1.7 mm, sleeve OD ≈ 3.0 mm — **check it still enters the cage** before committing to 16 AWG |
| Anything thinner than 18 AWG | < 0.75 mm² | AI 0.75-6 | not recommended for a 5 A heater |

Rules that matter more than the part number:

1. **Crimp with the right die** (ferrule/double-crimp, not a plier) — a bad crimp is worse than bare wire.
2. **Check the pin length against the cage depth.** "‑6" (≈6 mm pin) is the safe default for these
   drop-down terminals; if the pin bottoms out before the clamp bites, go shorter, not longer.
3. **Insulated (sleeved) ferrules only**, so no bare tube can bridge to the neighbour pole.
4. **One wire per pole**, no doubling-up.
5. **Torque by feel on a pressure plate, then tug-test the wire** — and re-check after the first heat
   cycle, because that is when a marginal joint shows itself.

The **stepper motor port is not a screw terminal** — it is a right-angle JST-XH per BTT, so ferrules
do not apply there. The fan outputs are 2-/3-pin pluggable connectors per the connector table in §3;
same "no tinned ends" logic applies if they are screw-clamp type, and the **24 V jumper** rule (check 4
in §0) still outranks any wire question.

---

## 2. Per-function re-pin table

"Old" = the H36 Combo V2 pin in the live `printer.cfg` (sha `6263e5de…`). "New" = the
EBB36 Gen2 pin, and the exact line `printer.cfg.proposed` now carries.

| Function | Old (H36) | **New (EBB36 Gen2)** | Connector on the EBB36 | Config line after the pack | Cite |
|---|---|---|---|---|---|
| X endstop | `extruder_mcu:PB3` | **`PA15`** | "Endstop" switch input, 2-wire NO to GND, pulled to 3.3 V, ESD/Zener protected | `endstop_pin: ^extruder_mcu:PA15` | [0.23.1 switches] |
| Extruder step | `PB9` | **`PB14`** | onboard TMC2209 (motor A1/A2/B1/B2) | `step_pin: extruder_mcu:PB14` | [0.23.1] |
| Extruder dir | `PC15` | **`PA8`** | onboard TMC2209 | `dir_pin: extruder_mcu:PA8` | [0.23.1] |
| Extruder enable | `!PC14` | **`!PB6`** | onboard TMC2209 | `enable_pin: !extruder_mcu:PB6` | [0.23.1] |
| TMC2209 UART | `PB6` | **`PB3`** | onboard TMC2209 | `uart_pin: extruder_mcu:PB3` | [0.23.1] |
| Hotend heater | `PB13` | **`PB4`** | **HE0** screw terminals, 120 W (24 V / 5 A), fused on the adapter | `heater_pin: extruder_mcu:PB4` | [0.23.1] |
| Hotend thermistor (TH0) | `PA3` | **`PA3` — unchanged** | TH0, 2 kΩ pull-up | `sensor_pin: extruder_mcu:PA3`, `pullup_resistor: 2200` | [0.23.1] |
| Driver NTC | `PA0`, pull-up **4700** | `PA0`, pull-up **2200** | onboard NTC under the driver (`R67 NTC100K`, `R57 2.2k`, `C56 2.2uF`, `SCH.pdf` p1) | `pullup_resistor: 2200` **(changed)** | [0.23.1, §0.34.2] |
| Hotend fan (3-wire, tach) | `PB12` + tach `PB14` | **`PD2` + tach `PA4`** | **FAN2** (the only 3-pin / tach-capable output) | `pin: extruder_mcu:PD2`, `tachometer_pin: extruder_mcu:PA4` | [0.24.9 Q3] |
| Part-cooling blowers ×2 | `PB2` + `PB0` | **`PD3` + `PA5`** | **FAN0** and **FAN1** (2-pin each) | `pins: extruder_mcu:PD3, extruder_mcu:PA5` | [0.23.1] |
| Toolhead RGB | `PB5` | **`PC7`** | 3-pin RGB, buffered to full 5 V swing, ESD + Schottky clamp | `pin: extruder_mcu:PC7` | [0.23.1] |
| Load cell | `PA14/PA1/PB7/PA13/PA15` | **not wired this window** | — (see §4) | `[load_cell plimsoll]` commented out; the C04 block is the separate draft `loadcell-c04.cfg.draft` (**DO NOT APPLY**) | [0.28.5, 0.29, 0.31] |
| MMU filament sensor | — | **`PB8` reserved, not wired** | probe port `P4` pin 1 — **`P4` is now sensor-reserved-only**, its pin 3 (`PB5`) is no longer a load-cell MISO | (later) `switch_pin: extruder_mcu:PB8`, no `!` | [0.29.6, D-20261209h] |

### Two rules that are easy to get wrong

* **`tachometer_pin` has no `^`.** On the H36 a `^` (internal pull-up) flattened the tach to
  a constant **0.0 rpm**; removing it made the tach read (operator, 2026-12-04). Keep that
  rule on `PA4`: `tachometer_pin: extruder_mcu:PA4`, `tachometer_ppr: 2`,
  `tachometer_poll_interval: 0.0005`.
* **`^` on the X endstop is correct** (`^extruder_mcu:PA15`) — that input is a plain
  switch-to-GND, unlike the fan tach.

---

## 3. Connectors on the board (where to actually put the wire)

| Board connector | Pins | What goes there in this build |
|---|---|---|
| `P8` (XT30, on the **adapter**) | 24 V +, GND | main power — **mandatory** |
| Type-C (on the **adapter**) | USB | **empty** in CAN mode (cannot power the board anyway) |
| "CAN" 2-pin JST-XH | H, L | to the mainboard CAN bus, 1 Mbit/s |
| **HE0** screw terminal | +, − | hotend heater |
| **TH0** 2-pin | 2 | hotend thermistor (the 2 kΩ one) |
| **Endstop** 2/3-pin | signal, GND (+V) | X endstop, NO to GND |
| **FAN0** 2-pin | +, − | blower #1 (**24 V jumper**) |
| **FAN1** 2-pin | +, − | blower #2 (**24 V jumper**) |
| **FAN2** 3-pin | +, −, tach | hotend heatsink fan (**24 V jumper**, reversed order vs FAN0) |
| **RGB** 3-pin | 5 V, data, GND | 3× WS2812B daisy chain (one LED each) |
| Motor 4-pin | A1 A2 B1 B2 | extruder motor (CNC Sherpa V3, Moons CSE14HRA1L410A-02) |
| **`P7`** 4-pin USB passthrough | 5V / GND / OUT_DM / OUT_DP | **leave empty — unused now** |
| **`P4`** 5-pin probe port | 1 PROBE (`PB8`), 2 GND, 3 SERVOS (`PB5` → **now FREE**), 4 VPROBE, 5 GND | **empty, and reserved for the filament sensor only.** `PB8` is its signal; `PB5` used to be shared as the Plimsoll MISO — **that sharing is retired** (`D-20261209h`), so the whole 5-pin plug belongs to the MMU sensor |
| **`P5`** 3-pin probe-voltage jumper | 1 = 5 V, 2 = VPROBE, 3 = 24 V | irrelevant while `P4` is empty. **Never** select 24 V for a 5 V sensor |
| **`P6`** I²C | 5 V, GND, SCL (`PA7`), SDA (`PA6`) | **empty this window; this is the load cell's connector** — 4-wire STEMMA QT, soft I²C (`i2c_software_scl_pin: PA7`, `i2c_software_sda_pin: PA6`), **5 V only**, 10 kΩ pull-ups to 3.3 V and `470 Ω` + `RB521S-30` clamps. See §4 |
| `PA2` "Output" | single pin | **empty and FREE** — it was the Plimsoll phantom `cs_pin`; the C04 has an I²C address, not a chip select |

The Cartographer V4 is **not** on this board any more in the final topology (it moves to CAN
in a later window), so `P7` stays empty and there is no USB hub anywhere on the toolhead
path.

---

## 4. Load cell — Adafruit 6432 (ADS122C04, I²C) — **driver EXISTS externally (adoption review §0.33), not wired this window**

**2026-12-13, `D-20261209h`: the Plimsoll `mini_ads1220` is replaced by an Adafruit 6432
(`ADS122C04`, I²C, STEMMA QT breakout).** Reasons the pin story changes completely: the C04 is an
**I²C** part with a **real address** (`0x40` on this module), so there is **no chip select, no
phantom `cs_pin`, no strap, and no `JP2` rework**; and the module is a **finished breakout** with
its own pull-ups, so there is no MOD-1 3.3 V strap either.

> **STATUS: DO NOT WIRE YET.** Klipper mainline has **no `ads122c04` sensor family** (`load_cell.py`
> knows only `hx71x` / `ads1220` / `cs1237` / `ads131m0x`), but the operator-gated driver was
> **completed by another team** (`D-20261209l`): full fork `0dysseusRex/klipper-ADS122C04`, branch
> `feature/ads122c04-driver` @ `b277340` (base `v0.14.0`). Adoption review written in handoff
> `§0.33`; the draft config (`loadcell-c04.cfg.draft`) is rewritten to that driver's real options.
> **2026-12-18 re-verification on the current head `392a1ec61a0bc3a96aa4c822571f30a96a98e332`
> (handoff 036): ISSUES FOUND — B1–B3 NOT fixed.** `15d9d21` (the "fix" commit) is line-ending-only
> (`git diff --ignore-cr-at-eol b277340 15d9d21` empty); `17ada6f`/`392a1ec` are docs-only.
> **Still nothing to wire until** (1) the fork's host files are installed on the CB1 (never in this
> tree), (2) the **two blocking driver defects** (`ads122c04.py:229 self.bcs`; `WREG_MASK = 0xE0`
> at `:25`, used at `:265`/`:273`) and the `src/Kconfig` `\\` typos (`:195`, `:289`, `:293`) are
> fixed in a commit that changes the code, (3) the EBB36 is **rebuilt + flashed** (the driver is
> MCU-side C — stock image lacks `config_ads122c04`), and (4) the §11.3 bench passes. The driver's
> `data_ready_pin` is **REQUIRED** (`config.get`, no default) — the 3-pin variant is not optional
> any more.

### 4.1 The C04 connection (5 wires: one keyed cable + DRDY)

> **PIN NAMESPACE (adoption review §0.33):** the driver resolves pins with
> `pins.lookup_pin(pin)` and rejects anything whose chip ≠ `i2c_mcu`. A bare `PA7` resolves to the
> mainboard `mcu` (`H743`) and is rejected — **every pin row below is written `extruder_mcu:…`.**

| C04 signal | EBB36 pin/connector | Config / note |
|---|---|---|
| `V+` | `P6` pin 1 = **5 V** | `P6` is **5 V-only** (BTT schematic). `VIN` = 3.3 V is better — the module's pull-ups go to `VIN` — but **no exposed 3.3 V is documented: UNKNOWN** (§7, §4.4) |
| `GND` | `P6` GND | keep it short; it is the bus reference |
| `SCL` | `P6` SCL → **`PA7`** | `i2c_software_scl_pin: extruder_mcu:PA7` (with `i2c_mcu: extruder_mcu`) — **soft I²C**, `PA6/PA7` are not an I²C alternate function on the G0B1 |
| `SDA` | `P6` SDA → **`PA6`** | `i2c_software_sda_pin: extruder_mcu:PA6` |
| **`DRDY`** (REQUIRED) | **`PD0`** — borrowed filament-switch input | `data_ready_pin: extruder_mcu:PD0` — the driver **requires** it (`config.get('data_ready_pin')`, no default; same-MCU check against `i2c_mcu`). Active-low, module pull-up; comes out on `JP2` (`!DRDY`/`!RESET`, 10 kΩ pull-ups each). The MCU C code polls it with a timer and reads `RDATA` on the edge. `!RESET` is **not** wired |
| 3.3 V to the module | — | not needed for function, but **preferred**: `VIN` sets the pull-up level (§4.4) |

The **STEMMA QT / JST-SH connector is keyed and cannot be reversed** — that alone retires the
5-case mis-pin map the Plimsoll harness needed `[§0.27.2]`. `DRDY` is the one wire **outside** the
keyed cable (a jumper from the module's `JP2` `DRDY` pad to `PD0`).
**Pins freed by this change: `PB5`, `PA2`; `PD0` is re-consumed as `DRDY`; `PA6`/`PA7` are the
I²C pair.** `P4` pin 3 (`PB5`) is no longer a shared MISO, so the probe port is
**filament-sensor-reserved-only**.

### 4.2 What is still ours to build

* **Excitation + input filter:** the 6432 is a bare breakout — no bridge excitation, no filtering.
  Build TI **SBAS780 Fig 79** (`RF1`/`RF2`, `CDIF1`/`CDIF2`, `CCM1`/`CCM2`) at the module end.
  **Values are UNKNOWN** and must be transcribed from the datasheet's table, never guessed.
* **Ratiometric reference (preferred):** `JP1` carries only `AIN0`–`AIN3` + **`REF_P`/`REF_N`** (no
  excitation, no filters), so the ratiometric wiring *is* available: put `REF_P`/`REF_N` across the
  excitation and the reading scales with it, drift cancels, and it needs **2 fewer wires** than a
  separate reference `[§0.27.1, §0.27.7]`. The excitation itself is still ours to provide.
* **Mount:** the 6432 has **four** mounting holes on a **25.5 × 17.7 × 4.7 mm, 1.6 g** board, so the
  Plimsoll "single standoff / no bracket" argument (`D-20261208u`) is moot. The
  **metal/conductive standoff rule does not change**: every mounting hole ties to ground through
  100 kΩ and BTT requires conductive mounting for the motor-ESD bleed. **Hole pitch is not
  recorded — measure it.**
* **Firmware (adoption §0.33):** the external driver is **MCU-side C** (`src/sensor_ads122c04.c`),
  so the **stock EBB36 image cannot host it**: one rebuild from the fork's branch (fix the 3 `\\`
  Kconfig continuation typos first — still unfixed at head `392a1ec`, handoff 036) with
  `WANT_ADS122C04` enabled for STM32G0B1 / 8 KiB bootloader /
  8 MHz crystal / CAN, then Katapult CAN flash (`flash_can.py -u cd2e6e579199`), with the command-count
  delta as the proof of a correct image (`ebb36-gen2-migration-window.md` §11.2.6). Host side is
  `klippy/extras/ads122c04.py` + two registry lines in `load_cell.py`/`load_cell_probe.py`.

### 4.3 The retired Plimsoll/R2 story — history, do not wire

> **⚠ RETIRED BY `D-20261209h`.** Kept verbatim below: it is the analysis of a module we still own,
> and the reason `PB5`/`PD0`/`PA2` were ever spoken for. **None of it applies to the C04 build.**

The Plimsoll Mini ADS1220 needs **five** signals and the board leaves **four** wireable
GPIOs, which is why §0.28 produced the "R2" harness (a permanently-low `~CS` + a phantom
`cs_pin`). **None of that is wired in this window**, and `[load_cell plimsoll]` is
commented out in the proposed config (its pins died with the H36; left active it fails the
boot and nothing in the live config consumes it).

**R2 is transport-independent.** Moving the toolhead from USB to CAN changes *nothing*
about the harness — the MCU prefix stays `extruder_mcu:` because the object name is kept.
When it does attach:

| R2 signal | EBB36 pin | Note |
|---|---|---|
| SCLK | `PA7` | I²C-header pin, reused |
| MOSI | `PA6` | I²C-header pin, reused |
| MISO | `PB5` | probe port `P4` pin 3 — **the one unprotected pin by design** |
| DRDY | `PD0` | the board's own filament-switch input, deliberately borrowed |
| `cs_pin` (phantom) | `PA2` | `JP2` re-bridged 1-2 → 2-3 = `~CS` strapped low (TI-documented, self-resyncing) |
| 3.3 V for the module | — | **MOD-1**: one wire strap `U5.5` → `J1.2` (nothing on the board derives DVDD) |
| 5 V + GND | `P6` I²C header | `P6` is **5 V only** (10 k → 3.3 V, 470 Ω + RB521S-30 clamps) |

Because `PD0` is borrowed, the *filament* sensor does not use it — the MMU sensor belongs on
`PB8` (§5). *(Under the C04 plan `PD0` is **re-consumed as the REQUIRED `data_ready_pin`**; `PB8`
remains the MMU sensor home; `PB5` and `PA2` stay free.)*

### 4.4 Power decision: 5 V from `P6`, or hunt for 3.3 V?

The module has **no regulator**: the STEMMA power pin is `VIN` (2.5–5 V) and the board's own **10 kΩ pull-ups go to
`VIN`** — so the supply choice *is* the bus-level choice `[§0.27.1]`.

| Option | Consequence | Verdict |
|---|---|---|
| **5 V from `P6` pin 1** | pull-ups idle the bus near 5 V, clamped by the EBB's `RB521S-30` (`D13`/`D15`) through `470 Ω` (`R40`/`R41`) to ~3.6 V. The ADC's own `V_IH` = `0.7 × DVDD` = **3.5 V** at `DVDD` = 5 V ⇒ **~0.1 V margin**, and ~**140 µA** sinks through the clamps while a line is low `[§0.27.4]` | **works, worst margin** — metre it before committing |
| **`VIN` = 3.3 V** (any tap) | pull-ups idle at 3.3 V, the clamp never conducts, the ADC's `V_IH` falls to ~2.31 V | **preferred** — but the EBB36 exposes **no 3.3 V connector pin**; the tap is a bench hunt, **UNKNOWN** |
| 5 V + level shifter | a fifth part inside the toolhead | rejected |

**Meter checks (module unplugged first):** `P6` pin 1 → `GND` = **5.0 V ±5 %**; `P6` signal pins idle = **3.3 V**
(proves the board's `R34/R35` pull to 3.3 V); with the module on 5 V and the bus idle, the signal high level is
**~3.6 V** — if it measures **below 3.5 V**, option A is marginal and a 3.3 V tap becomes mandatory.

---

## 5. Reserved, do not wire, do not configure

| Thing | Fact |
|---|---|
| **EBB42, uuid `7e6b0e05d61f`** | second node on this bus. **Reserved** for chamber heater + recirculating HEPA filter. **Do not touch, do not configure.** It will show up in every `canbus_query`; that is not an invitation. Its chamber code stays **local only**. |
| **`PB8`** | probe port `P4` pin 1. Opto-isolated (`EL357N`), `R8` 4.7 kΩ → `R10` 1 kΩ → opto, collector pulled to 3.3 V by `R9` 10 kΩ, `R11` 100 Ω + `C57` 22 nF into `PB8`. Jumper `P5` **1-2 = 5 V**. Sink-to-GND = present ⇒ `switch_pin: extruder_mcu:PB8` with **no `!`**; never copy BLTouch's `^!`. Jumper OUT reads "always present"; `P5` 2-3 (24 V) destroys a 5 V sensor. That is the MMU-era filament switch home. [0.29.6] |
| **`PA2`** | "Output" connector — **FREE** since `D-20261209h`, still FREE under the adopted driver (no chip select on I²C). It was the Plimsoll phantom `cs_pin`. |
| **`PB5`** (`P4` pin 3, "SERVOS") | **FREE** since `D-20261209h`, still FREE under the adopted driver (no MISO on I²C). It was the Plimsoll MISO. Leave `P4` empty until the MMU filament sensor arrives. |
| **`PD0`** (filament-switch input) | **RE-CONSUMED by the C04** (adoption review §0.33): the external driver's `data_ready_pin` is **REQUIRED** (`config.get`, no default), so `PD0` is the `DRDY` wire — not free, not the filament sensor's. |
| **`PD9` / `PD10`** | **mainboard** probe_pressure pins. Untouched by this migration; `probe_pressure.cfg` needs no edit at all. |

---

## 6. What this topology just made better (and what did not change)

**Structurally gone, because there is no CB1→toolhead USB cable left:**

* the **toolhead USB detach family** — the H36's silent bus detach at `usb 8-1.4`, the
  `stepper_z reset=1` noise, the `error -62` storms, and the "recovery needs
  `FIRMWARE_RESTART`" ritual [memory, 2026-12-07/08];
* the **shared-hub double-drop** — on 2026-12-08 the `6-1` hub reset and took *both* the V4
  and the H36 down 16 ms apart. The two boards no longer share a hub;
* the **chronic identify-retry bursts** at cold start, which were a property of the USB
  enumeration path;
* the 5 V/GND rail-backfeed contest across the CB1↔toolboard cable (the 2026-12-07 lesson).

**Not better, still true:**

* the **Cartographer V4 is still on USB** in this window, on its own CB1 cable. Its old
  hub-level risk is not retired until it joins CAN;
* **CAN on a 12 Mbit/s USB 1.1 port**: the bridge's own USB link is full-speed, so bus
  throughput is not improved by CAN, only the *failure modes* are;
* the **X endstop / `PA15`** is a plain 2-wire switch — an intermittent switch is still an
  intermittent switch;
* the **single M3 standoff** mounting decision (`D-20261208u`) is unchanged: the board is
  still a cantilever on a moving toolhead, and the mounting **must be metal/conductive**
  because every mounting hole ties to ground through 100 kΩ and BTT requires conductive
  mounting for the motor-ESD bleed.

**Freed by the load-cell change (`D-20261209h`):** **`PB5`, `PD0` and `PA2` are back in the pin
budget**, and the "one `P4` plug carries the filament sensor *and* the load-cell MISO" rule is
**gone** — `P4` is a clean 5-pin port for the MMU filament sensor alone.

---

## 7. Still UNKNOWN (do not guess these)

| Item | Status |
|---|---|
| TMC2209 **sense resistor** on this board | **CONFIRMED by the official Gen2 schematic** (`BIGTREETECH_EBB36_GEN2_SCH.pdf`, page 3, fetched raw 2026-12-17, sha `0F9F027F…`): `U2` TMC2209 pin 23 `BRA` → **`R3 0R11`** → GND and pin 27 `BRB` → **`R5 0R11`** → GND — **two** resistors, **one fixed population**, no alternative value, no DNP/NC printed (the sheet's only `/NC` is `D7`), no package marking. **`sense_resistor: 0.110` is correct as printed.** The physical shunt read is downgraded from mandatory to an optional 30-second confirmation `[§0.34.1]` |
| Driver-NTC **wiring / pull-up / type** on this board | **WIRING CONFIRMED, TYPE STILL OPEN** (`SCH.pdf` page 1, net `NTC`): `U4` pin 11 = **`PA0`**, `R57` = **`2.2k`** to `3.3V`, `R67` = **`NTC100K`** to GND, `C56` = `2.2uF`; `U2` pin 25 is NC (no chip TEMP pin). The **2.2 kΩ** pull-up and the `PA0` pin are confirmed; the sheet prints only `NTC100K` (**no beta/B-value, no part number**), so `sensor_type` still needs BTT's Gen2 sample or a cold read — `Generic 3950` remains a placeholder `[§0.34.2]` |
| Exact USB/CAN jumper silk/orientation | **not needed** — the CAN link already works; leave the jumper alone |
| Which manager applies `/etc/systemd/network/25-can.network` | UNKNOWN, harmless: the link is up at 1 Mbit/s / 0.750 and error-free |
| **"one board wired, its jumper in → ~60 Ω"** | **Now explained by H-A (§1.1.1, `D-20261209f`)** — a mainboard-internal 120 Ω that is switched **in while the heater plug is EMPTY**. The reading is no longer unreconciled; the former four "probe artefact" guesses are withdrawn. **Confirm with the T1/T2 bench matrix** (§1.1.1, ~10 s each, power off): both jumpers out + plug occupied → **∞ confirms / ~120 falsifies**; EBB42 unplugged + EBB36 jumper out → **~120 confirms / ∞ leaves it unknown** |
| **Whether the internal terminator sits only on the heater jack or on both jacks** | **UNKNOWN — Sovol publishes no mainboard schematic.** H-A as stated ties it to the **heater plug**. If it is in fact **only** on the heater jack, then our arrangement (EBB36 in the toolhead jack, heater plug occupied) relies on **EBB42 doing end-1 duty from beside the terminals** — which is exactly what §1.1 says and what the resting **~60 Ω** shows. If it is on both jacks, the as-built reading is the same. **Either way the wiring does not change; only the explanation does** |
| **Mainboard termination provision** | **no user-facing jumper/switch/resistor** (operator, 2026-12-13). An **internal, plug-state-switched** 120 Ω is the H-A hypothesis (§1.1.1) — not a documented fact |
| `canbus_stats mcu` (the old tx_error storm) | **unmeasured** this session: klippy is in `error` on the scanner, so no commands run. Host counters are clean |
| **HE0 screw-terminal pitch / part marking / rated conductor range** | **UNKNOWN** — not in the wiki (no spec table) and not in the schematic's text layer (it names the XT30 `AMASS__2+2PIN_5R0`, the JST-XH steppers and the jumpers, but not the heater terminal). Measure the pitch with calipers; pick the ferrule by **conductor** (§1.2). **Do not invent a part number** |
| **Board-side CAN connector's exact designator** | only "2-pin JST-XH, `PB12/PB13`, jumper-selected" is documented (§0.23.1). Exact pin-1 marking is UNKNOWN; the board is already wired and working, so leave it |
| **Is there a 3.3 V tap on the EBB36 for the C04?** | **UNKNOWN — no documented exposed 3.3 V.** `P6` is 5 V-only, and because the module's pull-ups go to `VIN`, running it at 5 V leaves ~**0.1 V** of ADC `V_IH` margin plus ~**140 µA** of clamp current `[§0.27.4]`. Meter `P6` and hunt for a pad **before** the power decision is finalised (§4.4) |
| **TI SBAS780 Fig 79 component values** (`RF1`, `RF2`, `CDIF1`, `CDIF2`, `CCM1`, `CCM2`) | **UNKNOWN in our notes.** The topology is documented, the values are in the figure/table we have not transcribed. Copy them at build time; **do not substitute plausible values** (§4.2) |
| **C04 noise floor at 330 SPS** (our cell, our cluster, our layout) | **UNVERIFIED.** Needs the 60 s bench read; the acceptance limit for repeatability cannot be set before this number exists (§11.3 of the runbook) |
| **I²C clock headroom** — 400 kHz (Fast mode), and is Fast-Plus 1 MHz worth attempting? | **UNKNOWN.** Start at `100000`; 400 k is a bench measurement; **1 MHz is not planned**. Soft I²C is bit-banged on a 64 MHz G0B1 that is also streaming steps |
| **Adafruit 6432 mounting-hole pitch** | **UNKNOWN** — the board is **25.5 × 17.7 × 4.7 mm, 1.6 g** with **four** holes `[§0.27.1]`, but the pitch was never recorded. Measure before drawing a mount |
| **What provides the bridge excitation** (the module has none) | **UNKNOWN** — it is ours to choose and wire, together with the Fig 79 filter. Ratiometric reference is *available* (`REF_P`/`REF_N` on `JP1`) but the excitation source is not yet chosen (§4.2) |

---

## 8. After wiring: the config side

Apply `ebb36-can-config/printer.cfg.proposed` (see `APPLY.md` for the order and the diff).
Then the acceptance is:

1. `canbus_query.py can0` still lists `cd2e6e579199` (and `7e6b0e05d61f` — leave it).
2. klipper log shows `Loaded MCU 'extruder_mcu' …` and then `Configured MCU 'extruder_mcu'`.
3. `M112`-free cold check: `M105`, then `QUERY_ENDSTOPS` with X manually pressed, then
   `SET_HEATER_TEMPERATURE` on the extruder only after the thermistor reads sane.
4. Only then a jog, and only then a move.
