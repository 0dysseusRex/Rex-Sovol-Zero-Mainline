# H36 Combo V2 — TMUX136 / PA2 salvage (research note, no hardware touched)

Date: 2026-11-29 · Author: Coding (task `01a22913`) · Status: **research + instruction sheet only. Nothing was
flashed, soldered, probed or powered.** No firmware was built or run.

Operator context: `.ai/DECISIONS.md` `D-20261129` (salvage attempt authorised, CAN path currently marked
abandoned under `D-20261128b`, could be re-opened by this result). The operator's stated constraint: **no
soldering** — a 10 kΩ resistor is clipped between **PA2** and a **3.3 V** point with an IC hook / jumper, then the
board is driven into DFU with its buttons.

---

## 0. Verdict in one screen

| Question | Answer |
|---|---|
| Is PA2 really the CAN/USB mux select? | **Yes.** Net `CAN_USB_SW`, driven only by MCU PA2 (through a 470 Ω series resistor) into the `SEL` pins of **two** TMUX136s (U10 and U7). Vendor docs say so in words; the V2.0 schematic shows it as a net. |
| Polarity | **SEL low = CAN, SEL high = USB.** Stated three times: TI datasheet pin table, FYSETC's own schematic annotation, FYSETC wiki. |
| Is there any pull-up/pull-down on that net today? | **No fitted one.** `R56` (the only bias/link on the net, feeding the green "CAN" LED) is marked **NC** (not populated) on the V2.0 schematic. So when the MCU is **not** driving PA2 — i.e. in the STM32 ROM bootloader / DFU — the SEL node is **floating**, and the USB path is a coin-flip. |
| Does 10 kΩ to 3.3 V fix DFU? | **Electrically yes**: 3.3 V ≫ V<sub>IH</sub> 1.3 V, and it swamps the ±10 µA SEL input leakage by ~30×. It is the missing pull-up. |
| Does it break CAN? | **No.** The firmware drives PA2 push-pull LOW, sinking 3.3 V / 10 kΩ = **0.33 mA**; the GPIO wins easily, so SEL stays ≈0.1–0.3 V ≪ V<sub>IL</sub> 0.6 V = CAN. The pull-up is a *DFU-time* aid only. |
| Can this revive CAN? | **Probably not, and it should not be assumed.** The floating-SEL defect explains *USB/DFU* symptoms (Q6). During normal CAN operation the mux was already forced to CAN by the firmware, so it does not explain "no CAN UUIDs" or the odd CANH/CANL resistance. See Q6 verdict. |
| Biggest open risk for the operator | Identifying **PA2** physically. The V2.0 schematic symbol numbers it **pin 10** of the 48-pin package; I could not download ST's datasheet from this host to double-check. **Verify with a meter before trusting a pin count** (§4.2). |

---

## 1. What the circuit actually is (evidence, not guesswork)

Evidence base: `https://github.com/FYSETC/H36_Combo_V2` → `hardware/Schematic_H36 v2.0.pdf`
(text-layer extracted; vector netlist not available — every statement below is either a printed net label that the
extractor placed on the same schematic row as the pin, or a vendor-doc sentence).

### 1.1 The switch itself

* **U10 = TMUX136** (TI, 2× SPDT analogue switch, 3.3 V rail here, decoupled by `C7` 0.1 µF to `+3.3V`).
* Pin roles as wired on this sheet:

  | U10 pin | Net | Meaning |
  |---|---|---|
  | 9 `SEL` | `CAN_USB_SW` (through **R76 = 470 Ω**) | mode select |
  | 7 `COM1` / 8 `COM2` | `MCU_P` / `MCU_N` | the **two MCU pads** (PA11/PA12 — the STM32G431 USB *and* FDCAN1 pads) |
  | 1 `A1` / 2 `A2` | `MCU_CAN_N` / `MCU_CAN_P` → `CAN0_RX` / `CAN0_TX` | **CAN transceiver U1 logic side** |
  | 3 `B1` / 4 `B2` | `USB4_N` / `USB4_P` | **CH334P hub (U2) downstream port 4** |
  | 10 `VCC` | `+3.3V` | — |

* A second TMUX136, **U7**, has `SEL` on the **same `CAN_USB_SW` net** (also through its own 470 Ω, `R52`) and
  switches the external `EXT2` USB pair. So PA2 drives **two** SEL inputs; that is why the net is called
  `CAN_USB_SW` rather than "PA2".
* `CAN_USB_SW` appears on the schematic in exactly three places: (a) on the MCU symbol, on the same row as the
  pin name **`PA2`**; (b) at the `R76`→`U10.SEL` and `R52`→`U7.SEL` wires; (c) at the unpopulated **`R56`**
  land next to the green **`LD5` "CAN"** indicator (`+3.3V → R36 1 kΩ → LD5 → R56(NC) → CAN_USB_SW`).

### 1.2 Consequences that fall straight out of §1.1

1. **Canonical CAN pins on this board are PA11/PA12, not PB8/PB9.** The transceiver's TXD/RXD reach the MCU
   *only* through U10's A-side, and U10's COM side is the MCU's PA11/PA12 pad pair. A `PB8/PB9` CAN build has no
   physical path to the transceiver at all — and it leaves PA11/PA12 Hi-Z with the mux parked on the
   transceiver, i.e. it hands the transceiver a *floating* TXD. Every PB8/PB9 image flashed in the past was
   incapable of working. This retires the "which pin pair?" question for good (also matches FYSETC's own
   CAN menuconfig: `CAN bus (on PA11/PA12)`).
2. **The "CAN" indicator LED on this revision is dead**, because `R56` is NC. If the operator has never seen the
   green CAN LED light, the board matches this schematic.
3. **Nothing in the SEL path is fitted to hold SEL at any level**, so the DFU-mode USB path depends on the
   MCU pin's state — and in the ROM bootloader it is an input.
4. **The vendor's own precedent for the bias value is 10 kΩ**: `R7 = 10 K` is the pull-down on **U6**'s SEL
   (see §1.3). A 10 kΩ pull-*up* on PA2 is the same class of component the designers already used on the same
   mux family, and the vendor likewise uses `R55 = 10 K`, `R34 = 100 k` around the same nets.
5. **R76 = 470 Ω sits in series between the SEL net and U10.SEL**, so even a wiring mistake on PA2 cannot inject
   a hard short into the mux; it also means an external pull-up only has to charge the node through 470 Ω ∥ 470 Ω.

### 1.3 The second, independent mux (U6) — this one is auto-controlled

**U6** (third TMUX136) switches the **loom pair** `CAN/USB_P` / `CAN/USB_N` between:

* `A` = `CAN_P` / `CAN_N` — the **bus side of the SIT1044QTK/3 transceiver U1** (CANH/CANL side), and
* `B` = `USB_P` / `USB_N` — a hub pair,

with `SEL` held **low by `R7 = 10 K` to GND** (default = CAN) and pulled high by a small 2N7002 network
(`Q13`/`Q14`, `R55`/`R58`/`R69`/`R71`) that is driven from **`USB5V`**. `USB5V` is `VBUS` of the USB-C
connector (`USB1`, `KH-TYPE-C-16P`) through `D2 = SS14` + `C33` 22 µF.

That is the hardware behind the wiki sentence *"When the USB-C port is plugged in, it automatically switches to
USB communication."* **U6 is not controlled by PA2**; only U10 and U7 are.

The hub is **U2 = CH334P**. Vendor wiki: *"Onboard USB2.0 HUB, 3x USB2.0 interface (one of which is connected to
MCU)"* and *"Connected to the CH334P HUB chip, up to 4 USB2.0 devices (MCU/USB1/USB2/USB3)"*.

> Not fully resolved from a text-extracted PDF: which CH334P port is upstream (the USB-C or the loom pair). It
> does **not** change the PA2 fix, and nothing in this note depends on it. Treat the hub plumbing as "the USB-C is
> the flashing port" — proven empirically on 2026-11-26 (`.ai/handoffs/009`).

---

## 2. Q1 — mux position, SEL polarity, SEL source, existing bias

**Where the mux sits.** The premise in the task needs one correction: the TMUX136 is *not* between the USB-C
connector and the transceiver. It sits between the **MCU's shared PA11/PA12 pads** (`COM1/COM2`) and its two
possible partners: the **CAN transceiver's logic pins** (`A1/A2`) and the **CH334P hub's port 4** (`B1/B2`).
The USB-C reaches the MCU through that hub. The MCU pad pair is genuinely shared between USB and FDCAN1 — that
part of the premise is right.

**Polarity — three independent confirmations, all saying the same thing:**

1. TI TMUX136 datasheet, Pin Functions, pin 9: *"Switch select (logic Low = COM to A PORT, Logic High = COM to B
   PORT)"* — `https://www.ti.com/lit/ds/symlink/tmux136.pdf`
2. FYSETC schematic, annotation placed at U10: *"logic Low = COM to A PORT CAN / Logic High = COM to B PORT USB"*.
3. FYSETC wiki (`H36-Combo-V2` pin table) and FYSETC docs site: `CAN USB switch  PA2  # logic Low = COM to A PORT
   CANBUS  # Logic High = COM to B PORT USB`, plus *"Power and communication input, USB 2.0 and CANBUS are
   optional, Determined by the level of PA2."*

So: **SEL low ⇒ transceiver ⇒ CAN. SEL high ⇒ hub ⇒ USB.** And the vendor's own Klipper menuconfig tables say the
same operationally: USB build uses startup pin **`PA2`**, CAN build uses **`!PA2`**
(`https://github.com/FYSETC/H36_Combo_V2` README).

**SEL wired to PA2?** Yes — `CAN_USB_SW` is the net on the MCU pin row `PA2`, it fans out only to `U10.SEL` and
`U7.SEL` (each via 470 Ω), and to the unpopulated `R56`. Nothing else drives it. **No fitted pull-up/pull-down
exists**; the only bias element on the net (`R56`) is marked **NC**.

---

## 3. Q2 — physical access

**Package.** `IC1 = STM32G431CxT3` (LQFP-48; "T" = LQFP in ST's ordering code), 128 KiB flash — consistent with the
128 KiB full-chip dump in `firmware/backups/h36-dfu-flash-dump-20261126.bin` (valid vector table: SP
`0x20008000`, reset `0x08000195`).

**Schematic pin number.** FYSETC's V2.0 symbol numbers the MCU pins `PF0=5, PF1=6, PG10-NRST=7, PA0=8, PA1=9,
PA2=10, PA3=11, PA4=12`, with `VSSA=19, VREF+=20, VDDA=21, VSS=23, VDD=24`. On the left edge of a QFP-48 the
pins run 1→12 top-to-bottom, so **PA2 is the 10th pin down the left edge** counting from the pin-1 dot.

> ⚠️ **Verify, do not count blindly.** I could not fetch DS12589 (`st.com` blocked this host), and some
> published 48-pin G431 pinouts put PA0 at 10 (i.e. +2 offset, which would make PA2 = pin **12**). Use §4.2 to
> confirm the pin *electrically* before clipping anything on.

**Where the net goes on the board (landmarks).** All distances are schematic-sheet relationships; the vector
silkscreen (`SILK.pdf`) has **no text layer**, so I cannot give you a via coordinate. Landmarks in order of
usefulness:

| Landmark | Why it matters |
|---|---|
| **IC1** (48-pin MCU, only 48-pin QFP on the board) | `PA2` = 10th pin down the left edge (§3 warning) |
| **U10** (10-pin TMUX136) and **R76 = 470 Ω** immediately beside it | the other end of the PA2 net; `R76` is the series resistor into `U10.SEL` |
| **LD5** green LED with the `CAN` silk + **R56** (empty land) + `R36` 1 kΩ | that node **is** `CAN_USB_SW`; useful as a *confirmation* probe, not as a clip point |
| **U1** SIT1044QTK/3 CAN-FD transceiver | left side of the sheet, near the CAN screw terminal |
| **U2** CH334P hub, **USB1** Type-C (KH-TYPE-C-16P) | the flashing port |
| **SWD nets `SWDIO` / `SWCLK`** (+ `+3.3V`, `GND` on the same symbol area) | where to take **3.3 V** and **GND** |

**3.3 V tap — recommended order:**

1. **SWD / programming header 3V3 pin** (through-hole, no soldering). Confirm with a meter before clipping:
   3.3 V ±5 % between it and a GND pin.
2. Any other exposed 3.3 V point (a decoupling cap pad such as `C7` at U10, `C33`, or the `+3.3V` side of
   `R36`/`R7`). These are SMD lands — usable only with a fine probe, so they are a fallback.
3. **Never** use 24 V `VIN`, `USB5V` (5 V), `VDDA` after `L6`, or the `+3.3V` on the heater/fan connectors.

Ground reference: any GND pin on the same header. You need GND only for measuring, not for the pull-up.

---

## 4. Q3 — is the temporary 10 kΩ pull-up valid, and in what order?

### 4.1 The physics

| Item | Number | Source |
|---|---|---|
| TMUX136 `SEL` V<sub>IH</sub> min | **1.3 V** (V<sub>CC</sub> 2.3–4.8 V) | TI TMUX136 DS, Recommended Operating Conditions |
| TMUX136 `SEL` V<sub>IL</sub> max | **0.6 V** | same |
| TMUX136 `SEL` input leakage | **±10 µA** max | same, Electrical Characteristics |
| Pull-up current into the SEL node | 3.3 V / 10 kΩ = **0.33 mA** | Ohm's law |
| Node voltage with pull-up only | ≈3.3 V − (10 µA × 10 kΩ) = **3.2 V** ≫ 1.3 V ✔ | same |
| Current the GPIO must sink if it drives LOW | **0.33 mA** | same |
| STM32G431 per-I/O absolute max | ±25 mA; V<sub>OL</sub> ≲0.4 V at 8 mA sink | ST DS12589 (I/O characteristics; **not downloadable from this host** — treat as datasheet-typical, verify if you care) |
| Resulting SEL voltage with the GPIO driving LOW | ≈0.1–0.3 V ≪ 0.6 V ✔ | — |

So the 10 kΩ cannot "fight" the firmware: with the pull-up fitted, a running CAN firmware still holds SEL low.
The pull-up only decides the state in the window where **nobody** drives the node — reset and the ROM DFU
bootloader, exactly the window that is broken today.

**Sequence.** Fit the resistor **first**, then enter DFU. Both orders work, but "fit then reset" is
deterministic:

1. Power **off**. Build the harness: IC hook → 10 kΩ → jumper lead; meter-check 10 kΩ.
2. Hook **PA2** (verified per §4.2), keep the far end unconnected for now.
3. Clip the far end to the 3.3 V point, add the meter's black lead to GND.
4. Power up (24 V loom, or USB-C alone). Confirm the 3.3 V point still reads 3.3 V.
5. **BOOT0 held → tap RESET → count 5 s → release BOOT0.**
   (Vendor wording, identical in FYSETC wiki and Esoterical: *"hold the BOOT0 button, press and release the RESET
   button, then count to 5 and release the BOOT0 button"*. The board has **onboard RESET and BOOT0 buttons** —
   confirmed on the schematic as two 4-pin tactile keys, `K1` = RESET with 10 kΩ pull-up `R33`, and the second
   key for BOOT0; FYSETC wiki: *"Onboard RESET and BOOT0 buttons for easy firmware update"*.)
6. Measure PA2 again: it should now read **≈3.3 V**. That single measurement proves both the correct pin and the
   working pull-up. If it reads ~0 V, you are either on the wrong pin or the MCU is still running firmware.
7. `dfu-util -l` → expect `0483:df11`.

**If the board still does not enumerate:** the failure is *not* SEL. Then check (a) `USB5V` present on the
board's 5 V rail from the USB-C, (b) cable/port, (c) the hub — see §7 for what that means.

### 4.2 Identifying PA2 electrically (do this first)

With the board **unpowered**, in diode/resistance mode:

* PA2 ↔ one end of **R76** (470 Ω) — a stable ~470 Ω reading. This is the strongest confirmation.
* PA2 ↔ **LD5/R56** node — should read like the LED branch (1 kΩ + LED, asymmetric), not 0 Ω.
* PA2 ↔ GND and PA2 ↔ 3.3 V — should be high (>100 kΩ). If you read ~10 kΩ to GND, you found a *different*
  pin (or your board is not the V2.0 layout).
* Adjacent pins (PA1/PA3) will read differently — use them as negative controls.

An IC hook on a 0.5 mm QFP lead is fiddly; a fine J-hook or a needle probe held with tape is acceptable for a
30-second experiment. **Do not let the hook slip onto a neighbouring lead** — a 10 kΩ into a 24 V-adjacent node is
the only way this experiment can hurt the board.

---

## 5. Q4 — "does a permanently-high PA2 break CAN?"

You asked the right question, and the answer is a clean **no, because "permanently" is not what the pull-up is.**

* **The GPIO wins.** `PA2` is driven push-pull LOW by Klipper (`CONFIG_INITIAL_PINS="!PA2"`, present in every CAN
  build in this repo: `firmware/h36-combo-v2/unified-katapult/klipper-*.config`). Sinking 0.33 mA is a
  non-event: SEL sits at the GPIO's V<sub>OL</sub>, well under the 0.6 V V<sub>IL</sub> limit.
* **The 10 kΩ never sources energy into anything** — it only biases a high-impedance CMOS input. It dissipates
  1.1 mW.
* **What SEL high actually routes:** the MCU's PA11/PA12 pads to the hub (USB) instead of to the transceiver's
  TXD/RXD. So yes — if the MCU ever *stopped* driving PA2 while a CAN build was running, the transceiver's TXD/RXD
  would float, and CAN would be dead. That is a robustness gain, not a loss: the pull-up makes the DFU state
  deterministic and cannot change the CAN state while firmware runs.
* **Permanent fitting** (if you ever wanted it) is harmless for the same reason — but then you would also have to
  accept that an MCU that hangs before `gpio_init` comes up in USB mode. Keep it temporary per your constraint.

One real side effect worth knowing: at **every** power-on there is a few-millisecond window before Klipper's
`INITIAL_PINS` runs where SEL is high. The transceiver then sees floating TXD/RXD. On this transceiver family TXD
is normally internally pulled to the recessive level, so the bus stays quiet — but that is a datasheet claim I did
**not** verify for the SIT1044QTK/3, so treat the first power-on with the jumper fitted as "watch the CAN bus, do
not trust it blind". No damage is possible either way: the transceiver just sees no traffic.

---

## 6. Q5 — flashing after USB DFU works

**There is no USB-only Klipper `.bin` in this repo.** `firmware/h36-combo-v2/` contains only:

* `klipper-can-v0.14.0-gc9559fa.bin` — **CAN** build (startup `!PA2`), and
* `unified-katapult/` — CAN+Katapult reference images (do not flash, see `D-20261128b`),

and `firmware/backups/h36-dfu-flash-dump-20261126.bin` — a **128 KiB full-flash dump** taken in DFU *before* the
first CAN image was written on 2026-11-26. It has a valid Cortex-M4 vector table (SP `0x20008000`, reset
`0x08000195`) and is the closest thing to the factory firmware we hold. It is the fastest route back to a known-good
USB-capable board **without compiling anything**. (Provenance is the 2026-11-26 DFU read; I could not confirm from
the image itself whether it is a USB or CAN build — Klipper binaries carry no "--config" strings. If it turns out to
be a CAN build, the same procedure with a freshly built USB image applies.)

**Commands (Windows, from this repo; `dfu-util 0.11` win64 binaries are already in
`.tmp/dfu-util-0.11-binaries/win64/`):**

```powershell
cd .tmp\dfu-util-0.11-binaries\win64
.\dfu-util.exe -l                                   # expect  0483:df11  STM32  BOOTLOADER
.\dfu-util.exe -d 0483:df11 -a 0 -s 0x08000000:leave -D ..\..\..\firmware\backups\h36-dfu-flash-dump-20261126.bin
```

* Address **0x08000000** because both vendor builds are *bootloader-free* (FYSETC menuconfig: "Bootloader offset
  (No bootloader)"). `:leave` resets the chip afterwards. `-a 0` is the SPI-flash interface alias.
* `-d 0483:df11` is the STM32 ROM DFU VID:PID; `--dfuse-address`/`-s` is the right form for dfu-util 0.11.
  Canonical reference: `https://www.klipper3d.org/Bootloaders.html`.
* On Windows the device needs a WinUSB/libusb driver bound to `0483:df11` (Zadig → "WinUSB"). If `-l` prints
  nothing while the board is in DFU, that is the driver, not the board.
* On the CB1 instead: `sudo apt install dfu-util` then the same command.

**If a proper USB Klipper build is wanted (needs a Coding task — I did not build it):** menuconfig →
`STMicroelectronics STM32` / `STM32G431` / 12 MHz crystal / `Communication interface: USB (on PA11/PA12)` /
`Bootloader offset: No bootloader` (or `8KiB bootloader` if a Katapult image is ever installed) /
`GPIO pins to set at micro-controller startup: PA2` — **`PA2`, not `!PA2`**. Compare against
`firmware/h36-combo-v2/BUILD_AND_FLASH_G431_VARIANTS.md` (referenced, not modified).

---

## 7. Q6 — re-reading every earlier CAN failure through the SEL lens

**What the theory gets right (and I now consider established):**

| Observation from the record | Floating-SEL explains it? | Why |
|---|---|---|
| After the 2026-11-26 CAN flash, "USB chip is dead": no new device on any host, DFU no longer reachable, **ST-Link still fine** (`D-20261128b`, `.ai/handoffs/009`) | **Yes** | The CAN firmware holds PA2 low ⇒ U10 sits on the transceiver ⇒ the MCU's USB pads are physically not connected to the hub. In the ROM DFU bootloader PA2 is an input and `R56` is NC ⇒ SEL floats ⇒ USB only appears if the node happens to sit high. ST-Link is unaffected because SWD is a different path. |
| Same symptom reported in public (`https://github.com/FYSETC/H36_Combo_V2/issues/3`, "USB connection is no longer recognized by any device", ~15 h of life, DFU unreachable, "if the hub chip is faulty you can solder two resistors…", pads torn off in the attempt) | **Yes, and cheaply verified** | The community verdict was "faulty hub chip" and the fix attempted was a destructive rework. A 10 kΩ pull-up on PA2 tests the far more likely explanation first — which is exactly what this note enables. |

**What the theory does *not* explain — so do not over-claim:**

| Observation | Verdict |
|---|---|
| `Total 0 uuids found` on CAN variants | **Not explained.** Whenever a CAN build ran, `!PA2` drove SEL to ~0.2 V ⇒ U10 **was** on the transceiver. The mux was never the obstacle to CAN. |
| The PB8/PB9 variants specifically | **Explained by something else — and now settled:** those pins are not connected to the transceiver at all (§1.2). Those images could never have worked. Only PA11/PA12 images had a chance. |
| "~15 Ω instead of ~120 Ω across CANH/CANL" | **Nuanced — see below.** |

**Q6(a) — is the transceiver electrically cut off when SEL is high, making a CANH/CANL measurement deceptive?**

Two separate switches, and only one of them is PA2's:

* **U10 (PA2-controlled)** sits on the *logic* side. It cannot change what the screw terminal sees.
* **U6 (USB5V-controlled, R7 10 kΩ default to CAN)** sits on the *bus* side, between the loom pair and
  `CAN_P/CAN_N` (transceiver) on the A side vs `USB_P/USB_N` on the B side.

So: **if USB 5 V was present at measurement time (a PC plugged into the USB-C), the loom pair was routed to the
hub and the transceiver's CANH/CANL — and its termination — were disconnected from that pair.** A resistance
reading taken at the connector would then be measuring the hub/ESD side, *not* the bus, and would be both wrong
and unrepeatable across power states. That is precisely the "deceptive reading" the operator suspected, and it is
now a specific, testable claim.

**The discriminating test — do this before any further theory:** measure CANH↔CANL at the screw terminal

1. with **everything unplugged** (no USB-C, no loom) — a passive bus: expect the board's termination (~120 Ω;
   multiple boards in parallel give 120/n Ω). Anything near 10–20 Ω unpowered is a real hardware fault;
2. with **24 V loom only** (no USB-C) — U6 defaults to CAN (`R7` 10 kΩ to GND): expect the same ~120 Ω;
3. with **USB-C plugged into a host** — U6 switches to USB: the bus is disconnected and the reading is
   meaningless. If case 1 and 2 give ~120 Ω and case 3 gives ~15 Ω, the "15 Ω" measurement was an artefact and
   the CAN hardware may be fine.

If case 1 already reads ~15 Ω, the SEL theory is dead for that board: that is a real termination/bus defect
(consistent with the fabrication-defect conclusion in `D-20261128b`).

**Q6(b) — is PA2 push-pull LOW enough to hold SEL low?** Yes: ~0.1–0.3 V vs V<sub>IL</sub> 0.6 V, with 0.33 mA of
adversarial load if the pull-up is fitted (§4.1). No margin problem.

**Q6(c) — would a PA2→GND 10 kΩ pulldown be a valid "CAN rescue" jumper?** **No — wrong direction, and redundant.**

* Redundant: the firmware already drives PA2 low. If the pulldown changes anything, the firmware was not
  driving PA2 (wrong image, or the MCU was not running) — that is a useful *diagnostic*, not a fix.
* Wrong direction: a pulldown makes the DFU state *worse* (SEL guaranteed low = USB path guaranteed off), so you
  could never flash again without removing it.
* A pulldown cannot repair a disconnected bus or a dead transceiver.
  Use it only as a one-off experiment: "does adding a pulldown change the symptom?" If nothing changes, PA2 was
  already low and CAN's problem lies elsewhere.

**Q6 verdict — does this revive the two-node CAN plan?** **No, not on this evidence.** The floating SEL / TMUX136
defect is a *USB-side* bug: it explains why the board became un-flashable and why "USB is dead" was misdiagnosed,
and it is worth fixing because it is the only way back to a working transport without a soldering iron. It does
not restore CAN. CAN failed for two independent-looking reasons that this theory does not touch:
(a) mismatched pin pairs in earlier images (PB8/PB9 — physically impossible here, now conclusively),
(b) a bus/termination anomaly at the screw terminal that predates the mux discussion.
**Recommended order of operations: 10 kΩ pull-up → DFU → restore a known-good image → USB transport. Keep CAN
closed unless the powered/unpowered resistance test in Q6(a) comes back ~120 Ω on both boards.**

### 7.1 Fit matrix — does floating SEL explain *every* prior failure?

Legend: ✅ fits · ⚠️ fits only with a condition · ❌ does not fit.

| # | Recorded observation | Floating-SEL / U10 theory | Broken-trace (fabrication) theory |
|---|---|---|---|
| 1 | **USB vanished after the CAN image was flashed; DFU no longer reachable on any host; ST-Link still works** (`.ai/handoffs/009`, `D-20261128b`) | ✅ Directly. `!PA2` parks U10 on the transceiver, so the MCU's PA11/PA12 pads are physically not on the hub; in the ROM DFU bootloader PA2 is an input and `R56` is NC, so SEL floats and USB is a coin flip. SWD is a separate path — untouched. | ❌ Needs four broken traces (both D+/D− *and* both SWD-independent USB paths) to produce the same picture, and cannot explain why SWD survivors keep reporting it. |
| 2 | **"Total 0 uuids" with the PB8/PB9 images** | ❌ Not needed. Those pins never reach the transceiver at all (§1.2) — the images were dead on arrival. Blaming SEL here would be wrong. | ❌ Same — ordinary wrong-pin configuration explains it completely. |
| 3 | **"Total 0 uuids" with the PA11/PA12 + `!PA2` image** (the one flashed 2026-11-26) | ❌ **This is the observation that kills the theory for CAN.** That image drove PA2 low, so U10 was on the transceiver; the mux cannot be the reason no UUID came back. | ✅ Consistent — transceiver/bus/termination fault. This is the observation the broken-trace theory explains best. |
| 4 | **~15 Ω measured across CANH/CANL instead of ~120 Ω** | ⚠️ Only as an *artefact*: if a PC was plugged into the USB-C at measurement time, `USB5V` drove **U6** to the hub side and the bus + termination were disconnected — the meter was reading the hub/ESD side (§1.3, §7 Q6a). With no USB-C attached, U6 defaults to CAN (`R7` 10 kΩ) and the theory predicts a normal ~120 Ω — i.e. **it cannot explain a genuinely low reading**. | ✅ Consistent with a real termination/bus defect *if* the reading reproduces with no USB-C attached. |
| 5 | **"PA11/PA12 vendor-vs-silkscreen conflict"** (vendor docs/README say CAN on PA11/PA12; earlier tooling configs and some markings suggested PB8/PB9) | ❌ Not a mux matter at all — but the mux analysis *resolves* the conflict: the transceiver reaches the MCU only from the PA11/PA12 pads through U10, so PA11/PA12 is the only possible CAN pair and any marking to the contrary is not a signal route. | ❌ Also not a mux matter. This one is a documentation/configuration error, and it is the root of item 2. (I could not read the physical silkscreen: `SILK.pdf` has no text layer, §10.2.) |
| 6 | **Unit 1 "runs CAN firmware but USB does not enumerate"** | ✅ For the USB half. ⚠️ Does nothing for the CAN half. | ✅ For the CAN half, ❌ for the USB half. |

**Bottom line:** the two symptom families have **two different causes**, and picking one theory to explain both is
the trap. Floating SEL (an unpopulated bias resistor) explains the *USB/DFU* collapse exactly, and it is the only
one of the two that can be tested and fixed without a soldering iron. A bus-side fault explains *CAN* — and item 3
says the mux was demonstrably not in the way when the PA11/PA12 image ran. Item 4 is the only one that could go
either way, which is why the three-state resistance test is the deciding experiment.


---

## 8. Q7 — public reports

| Source | What it says | Bearing on the theory |
|---|---|---|
| `https://github.com/FYSETC/H36_Combo_V2/issues/3` — *"USB connection is no longer recognized by any device"* (opened 2026-09-30, replied 2026-10-08) | Board worked ~15 h, then no host saw it; **could no longer force DFU**; ST-Link still worked; the reporter's plan was *"if the hub chip is faulty, you can solder in two resistors to connect the USB-C port directly to the MCU"*; the attempt failed on pad damage ("no microscope… tore off the pads"). No mention of PA2 or the mux anywhere in the thread. | **Strong circumstantial support.** Same symptom cluster (USB gone, DFU unreachable, SWD alive) with a destructive "dead hub chip" workaround attempted. The PA2 pull-up is the non-destructive version of the same hypothesis, and it tests the cheap explanation first. |
| FYSETC wiki `H36-Combo-V2` | *"Since there is no 125 °C USB-HUB chip, the 125 °C operating environment is limited to CANBUS mode"*; *"Onboard RESET and BOOT0 buttons"*; *"When the USB-C port is plugged in, it automatically switches to USB communication"* | Confirms the hub is the weak link in the *vendor's own* risk model, and that USB-vs-CAN is a **firmware-set** mode, not a switch. |
| Esoterical guide `https://usb.esoterical.online/hardware_config/STM32/Fysetc_H36.html` | *"To put the H36 board into USB mode (instead of CAN mode) you simply need to make sure the Katapult and Klipper firmware settings … have the 'GPIO pins to set at micro-controller startup' set correctly"*; DFU = hold BOOT0, tap RESET, count 5, release BOOT0 | Independent confirmation that **the only thing selecting USB vs CAN is PA2's level** — i.e. exactly the pin that floats when the MCU is not running. |
| No forum/Discord hits found for "PA2 floating / SEL / TMUX136" on the H36 | — | The specific root cause does **not** appear to be publicly diagnosed; this note may well be the first. Treat the conclusion as *strongly supported*, not "known". |

**Could the same defect explain unit 2's burnout?** Only in one narrow way: a transceiver whose TXD floats can end
up driving the bus dominant indefinitely, which heats it. But "burnt" was a power-stage event (the unit is described
as dead/unrecoverable after electrical damage), and a 3.3 V, 0.33 mA signal-path problem cannot produce a burn.
**Verdict: unrelated.** Do not use unit 2's death as evidence for the mux theory.

---

## 9. Operator instruction card (print this)

```
GOAL     Get the H36 talking USB again so it can be reflashed. No soldering.

PARTS    1x 10 kΩ (1/4 W, any)   ·   1x IC hook / fine J-hook or needle probe
         1x jumper lead           ·   DMM   ·   PC with USB-C cable + Zadig (WinUSB)

STEP 1  Power OFF. Meter-check the resistor = 10 kΩ.
STEP 2  Find PA2 = IC1, 10th pin down the left edge from the pin-1 dot.
        CONFIRM: unpowered, DMM reads ~470 Ω from that pin to one end of R76 (beside U10).
        (If it reads ~0 Ω / ~10 Ω to GND, you are on the wrong pin. Stop and re-check.)
STEP 3  Hook the resistor to PA2. Clip the other end to a verified 3.3 V point
        (SWD header 3V3 pin preferred; NOT 5 V, NOT 24 V, NOT VDDA).
STEP 4  Power up. Measure: 3.3 V point = 3.3 V, PA2 ≈ 0 V (firmware still running = expected).
STEP 5  Enter DFU: HOLD BOOT0 -> press+release RESET -> count 5 s -> release BOOT0.
STEP 6  Measure PA2 again: should now be ≈3.3 V.  <- this proves the fix is in place.
STEP 7  On the PC:  .\dfu-util.exe -l      -> expect 0483:df11
STEP 8  Flash:      .\dfu-util.exe -d 0483:df11 -a 0 -s 0x08000000:leave -D <image.bin>
                    known-good fallback: firmware\backups\h36-dfu-flash-dump-20261126.bin
STEP 9  Remove the resistor. Power-cycle. Confirm the board enumerates as before.

IF 0483:df11 NEVER APPEARS:  SEL was not the problem. Do NOT try the "solder resistors onto the MCU pads"
route from GitHub issue #3. Report back with: lsusb/Device-Manager tree (is the hub visible?), USB5V present?,
and the three CANH/CANL readings from the Q6(a) test.
```

**Variant B — force CAN mode with no reflash (10 kΩ PA2 → GND instead of 3.3 V)**

This is the mirror experiment. It is worth 10 minutes because it answers "is the firmware actually driving PA2?"
with a hard yes/no, and it is the only jumper variant that could ever *enable* CAN without flashing anything.
Use it **only if you do not need DFU right now** — with SEL pinned low, the USB path is off and you cannot
reflash until the resistor is removed.

```
B1  Power OFF. Resistor 10 kΩ between PA2 and a GND point (SWD GND pin preferred).
B2  Power up on 24 V only, NO USB-C attached (U6 needs to stay in its default CAN state, §1.3).
B3  Measure SEL: you want ~0 V. It will be ~0 V whether or not the resistor is fitted,
    because the CAN firmware already drives PA2 low - that is the point.
B4  Watch the CAN bus from the host:  canbus_query.py -i can0 -f ~/klipper/klippy/extras/  (or
    the usual  ~/klippy-env/bin/python ~/klipper/scripts/canbus_query.py can0 ).
B5  Three outcomes, three meanings:
      - A UUID appears (!)  -> CAN hardware was fine all along, and PA2 was NOT being driven low by the
                                 image on the board. Reflash a correct PA11/PA12 +`!PA2` build.
      - Nothing changes       -> PA2 was already low; the fault is downstream (transceiver / bus / termination
                                 / cable). This is the expected result and it *closes* the mux theory for CAN.
      - Bus errors/timeouts   -> something is jamming the pair; run the Q6(a) resistance test next.
B6  Power OFF, remove the resistor. Never leave a pulldown fitted: it makes DFU unreachable.
```

Why a pulldown is still **not** the recommended CAN fix: it duplicates what `CONFIG_INITIAL_PINS="!PA2"` already
does, it cannot repair a disconnected bus or a dead transceiver, and it locks you out of DFU. Its value is purely
diagnostic (B5, first two outcomes).

**Safety notes for this procedure** (both variants)

* Everything on the PA2 net is 3.3 V logic; a 10 kΩ pull-up to 3.3 V cannot damage any pin on the board, even if
  clipped onto the wrong 3.3 V-logic pin. The only hazards are (i) clipping onto `VIN`/24 V or `USB5V`/5 V, and
  (ii) a hook slipping and shorting two MCU leads. Tape the hook down.
* Do not connect the resistor to the mux pin or to a TX/RX line — only PA2 (or `CAN_USB_SW`).
* Leaving the resistor fitted while the board runs a CAN image is electrically safe (§5) but not useful; remove it
  when done so the next person sees a stock board.

---

## 10. What I could not verify (be sceptical here)

1. **PA2's physical pin number** — ST's datasheet was unreachable from this host (`st.com` blocked / timed out).
   The V2.0 symbol says **10**; some 48-pin G431 pinouts suggest **12**. Verify electrically (§4.2) — this is the
   one step where a mistake costs time.
2. **No boardview / no text-layer silkscreen.** `hardware/SILK.pdf` and `H36_V2.0 PINOUT.pdf` contain no
   extractable text, so no via coordinates or silk labels could be read. All positions above are schematic-sheet
   relationships.
3. **No vector netlist.** The schematic was read via its text layer; net-to-pin pairings were taken from labels
   that sit on the same row as the pin, which is reliable for the block described in §1 but is not a netlist.
   The one inference I would most like confirmed on the bench is `R56(NC)` sitting in series between `LD5` and
   `CAN_USB_SW` (I read it from label geometry) — but the recommendation does not depend on it: the pull-up is
   correct whether the missing bias is `R56` or simply "nothing".
4. **Which CH334P port is upstream** (USB-C vs loom pair). Irrelevant to the fix; flagged because the vendor wiki
   and the schematic can be read two ways here.
5. **ST's I/O current ratings** are quoted from general STM32G4 datasheet knowledge, not from a fetched copy.

---

## 11. Sources

1. FYSETC `H36_Combo_V2` repo (schematic, silkscreen, pinout, vendor README with the two menuconfig tables) —
   `https://github.com/FYSETC/H36_Combo_V2` (files: `hardware/Schematic_H36 v2.0.pdf`,
   `hardware/SILK.pdf`, `hardware/H36_V2.0 PINOUT.pdf`, `README.md`)
2. FYSETC wiki, H36 Combo V2 page (PA2 switch table, CH334P hub, RESET/BOOT0 buttons, 125 °C note) —
   `https://wiki.fysetc.com/docs/H36-Combo-V2`
3. FYSETC docs site, English (same PA2 table, "Determined by the level of PA2") —
   `https://docs.fysetc.com/en/article/h36-combo-v2-uauwpc/`
4. Texas Instruments, TMUX136 datasheet (pin table "logic Low = COM to A PORT", V<sub>IH</sub> 1.3 V,
   V<sub>IL</sub> 0.6 V, ±10 µA SEL leakage, 2.3–4.8 V V<sub>CC</sub>) —
   `https://www.ti.com/lit/ds/symlink/tmux136.pdf`
5. Esoterical, "Fysetc H36" USB/CAN guide (mode is set by the startup-GPIO setting; DFU button sequence) —
   `https://usb.esoterical.online/hardware_config/STM32/Fysetc_H36.html`
6. Klipper docs, Bootloaders (STM32 DFU / dfu-util usage) — `https://www.klipper3d.org/Bootloaders.html`
7. FYSETC `H36_Combo_V2` issue #3, "USB connection is no longer recognized by any device" —
   `https://github.com/FYSETC/H36_Combo_V2/issues/3`
8. ST, STM32G431CB datasheet — `https://www.st.com/resource/en/datasheet/stm32g431cb.pdf`
   (**not retrievable from this host**; pin-number caveat in §3/§10)
9. Project evidence: `.ai/handoffs/009-coding-orchestrator.md` (2026-11-26 CAN flash, USB loss),
   `.ai/DECISIONS.md` (`D-20261128b`, `D-20261129`), `firmware/h36-combo-v2/BUILD_AND_FLASH_G431_VARIANTS.md`,
   `firmware/backups/h36-dfu-flash-dump-20261126.bin`
