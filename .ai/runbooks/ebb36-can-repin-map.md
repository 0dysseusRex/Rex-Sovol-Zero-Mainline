# EBB36 Gen2 — re-pin map card (CAN mode)

**For:** the operator's bench session, 2026-12-13. **Order:** `01a272d5` (lead), pivot
**D-20261208z** (EBB36 Gen2 is live on CAN, uuid `cd2e6e579199`, second node EBB42
`7e6b0e05d61f` present and **not to be touched**).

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
| Driver NTC | `PA0`, pull-up **4700** | `PA0`, pull-up **2200** | onboard NTC under the driver | `pullup_resistor: 2200` **(changed)** | [0.23.1] |
| Hotend fan (3-wire, tach) | `PB12` + tach `PB14` | **`PD2` + tach `PA4`** | **FAN2** (the only 3-pin / tach-capable output) | `pin: extruder_mcu:PD2`, `tachometer_pin: extruder_mcu:PA4` | [0.24.9 Q3] |
| Part-cooling blowers ×2 | `PB2` + `PB0` | **`PD3` + `PA5`** | **FAN0** and **FAN1** (2-pin each) | `pins: extruder_mcu:PD3, extruder_mcu:PA5` | [0.23.1] |
| Toolhead RGB | `PB5` | **`PC7`** | 3-pin RGB, buffered to full 5 V swing, ESD + Schottky clamp | `pin: extruder_mcu:PC7` | [0.23.1] |
| Load cell | `PA14/PA1/PB7/PA13/PA15` | **not wired this window** | — (see §4) | `[load_cell plimsoll]` commented out | [0.28.5, 0.29] |
| MMU filament sensor | — | **`PB8` reserved, not wired** | probe port `P4` pin 1 | (later) `switch_pin: extruder_mcu:PB8`, no `!` | [0.29.6] |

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
| **`P4`** 5-pin probe port | 1 PROBE (`PB8`), 2 GND, 3 SERVOS (`PB5`), 4 VPROBE, 5 GND | empty this window; `PB8` is the reserved MMU sensor home |
| **`P5`** 3-pin probe-voltage jumper | 1 = 5 V, 2 = VPROBE, 3 = 24 V | irrelevant while `P4` is empty. **Never** select 24 V for a 5 V sensor |
| **`P6`** I²C | 5 V, GND, SCL (`PA7`), SDA (`PA6`) | empty this window; these two pins are borrowed by the load cell later |
| `PA2` "Output" | single pin | empty — becomes the load cell's phantom `cs_pin` later |

The Cartographer V4 is **not** on this board any more in the final topology (it moves to CAN
in a later window), so `P7` stays empty and there is no USB hub anywhere on the toolhead
path.

---

## 4. Load cell — not counted yet (operator's words)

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
`PB8` (§5).

---

## 5. Reserved, do not wire, do not configure

| Thing | Fact |
|---|---|
| **EBB42, uuid `7e6b0e05d61f`** | second node on this bus. **Reserved** for chamber heater + recirculating HEPA filter. **Do not touch, do not configure.** It will show up in every `canbus_query`; that is not an invitation. Its chamber code stays **local only**. |
| **`PB8`** | probe port `P4` pin 1. Opto-isolated (`EL357N`), `R8` 4.7 kΩ → `R10` 1 kΩ → opto, collector pulled to 3.3 V by `R9` 10 kΩ, `R11` 100 Ω + `C57` 22 nF into `PB8`. Jumper `P5` **1-2 = 5 V**. Sink-to-GND = present ⇒ `switch_pin: extruder_mcu:PB8` with **no `!`**; never copy BLTouch's `^!`. Jumper OUT reads "always present"; `P5` 2-3 (24 V) destroys a 5 V sensor. That is the MMU-era filament switch home. [0.29.6] |
| **`PA2`** | "Output" connector — the load cell's phantom CS later. |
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

---

## 7. Still UNKNOWN (do not guess these)

| Item | Status |
|---|---|
| TMC2209 **sense resistor** on this board | **UNKNOWN.** `sense_resistor: 0.110` is carried over **unchanged** from the H36. A wrong value biases run-current. Verify from the physical shunt marking or BTT's Gen2 sample **before the first move** |
| Driver-NTC **sensor type** on this board | **UNKNOWN.** `Generic 3950` is a placeholder; take the real type from BTT's Gen2 sample, verify with a cold read |
| Exact USB/CAN jumper silk/orientation | **not needed** — the CAN link already works; leave the jumper alone |
| Which manager applies `/etc/systemd/network/25-can.network` | UNKNOWN, harmless: the link is up at 1 Mbit/s / 0.750 and error-free |
| **"one board wired, its jumper in → ~60 Ω"** | **Now explained by H-A (§1.1.1, `D-20261209f`)** — a mainboard-internal 120 Ω that is switched **in while the heater plug is EMPTY**. The reading is no longer unreconciled; the former four "probe artefact" guesses are withdrawn. **Confirm with the T1/T2 bench matrix** (§1.1.1, ~10 s each, power off): both jumpers out + plug occupied → **∞ confirms / ~120 falsifies**; EBB42 unplugged + EBB36 jumper out → **~120 confirms / ∞ leaves it unknown** |
| **Whether the internal terminator sits only on the heater jack or on both jacks** | **UNKNOWN — Sovol publishes no mainboard schematic.** H-A as stated ties it to the **heater plug**. If it is in fact **only** on the heater jack, then our arrangement (EBB36 in the toolhead jack, heater plug occupied) relies on **EBB42 doing end-1 duty from beside the terminals** — which is exactly what §1.1 says and what the resting **~60 Ω** shows. If it is on both jacks, the as-built reading is the same. **Either way the wiring does not change; only the explanation does** |
| **Mainboard termination provision** | **no user-facing jumper/switch/resistor** (operator, 2026-12-13). An **internal, plug-state-switched** 120 Ω is the H-A hypothesis (§1.1.1) — not a documented fact |
| `canbus_stats mcu` (the old tx_error storm) | **unmeasured** this session: klippy is in `error` on the scanner, so no commands run. Host counters are clean |
| **HE0 screw-terminal pitch / part marking / rated conductor range** | **UNKNOWN** — not in the wiki (no spec table) and not in the schematic's text layer (it names the XT30 `AMASS__2+2PIN_5R0`, the JST-XH steppers and the jumpers, but not the heater terminal). Measure the pitch with calipers; pick the ferrule by **conductor** (§1.2). **Do not invent a part number** |
| **Board-side CAN connector's exact designator** | only "2-pin JST-XH, `PB12/PB13`, jumper-selected" is documented (§0.23.1). Exact pin-1 marking is UNKNOWN; the board is already wired and working, so leave it |

---

## 8. After wiring: the config side

Apply `ebb36-can-config/printer.cfg.proposed` (see `APPLY.md` for the order and the diff).
Then the acceptance is:

1. `canbus_query.py can0` still lists `cd2e6e579199` (and `7e6b0e05d61f` — leave it).
2. klipper log shows `Loaded MCU 'extruder_mcu' …` and then `Configured MCU 'extruder_mcu'`.
3. `M112`-free cold check: `M105`, then `QUERY_ENDSTOPS` with X manually pressed, then
   `SET_HEATER_TEMPERATURE` on the extruder only after the thermistor reads sane.
4. Only then a jog, and only then a move.
