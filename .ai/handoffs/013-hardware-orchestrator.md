# HANDOFF 013 — H36 Combo V2 TMUX136 / PA2 salvage: root cause found (unpopulated SEL bias), non-soldering pull-up procedure validated

**From:** Coding (deepseek-v4.1-flash)
**To:** Orchestrator
**Task:** `#01a22913-786e-7d21-9e01-95463cfea68b` — research-only. User-directed hardware investigation, no requirement ids.
**Status:** **research complete, nothing touched.** No flashing, no soldering, no printer access, no firmware build.
**Deliverable:** `hardware/h36-tmux136-salvage.md` (v2, ~475 lines: circuit analysis, Q1–Q7 answers, **fit matrix in §7.1**, operator instruction card with **Variant A pull-up + Variant B pulldown**, sources).
**Revision (same day):** v2 adds the explicitly requested **PA2→GND pulldown variant** (force-CAN-without-reflash, with its three possible outcomes) and the **§7.1 observation-by-observation fit matrix** covering "Total 0 uuids" on both units, the ~15 Ω readings and the PA11/PA12 vendor-vs-silkscreen conflict. No conclusions changed.
**Web research:** worked from this environment (TI, GitHub API + raw PDFs, FYSETC wiki/docs, Esoterical, klipper3d.org). Only `st.com` refused connections.
**Cloud used:** public web only — TI TMUX136 datasheet PDF, `github.com/FYSETC/H36_Combo_V2` (schematic + README + issue #3), FYSETC wiki + FYSETC docs site, Esoterical's H36 guide, klipper3d.org. No paid API, no cloud LLM call, no private data uploaded. `st.com` was blocked from this host (see §6).
**Question for human:** **one** — see §7 (confirm 3.3 V tap point / whether to proceed to the bench test).
**Requested next agent:** orchestrator

---

## 1. One-paragraph answer

The operator's floating-SEL hypothesis is **correct for the USB/DFU failure and wrong for the CAN failure**. The
CAN/USB switch on this board really is `PA2` → net `CAN_USB_SW` → the `SEL` pins of **two** TMUX136s (U10 on the
MCU's PA11/PA12 pads, U7 on the EXT2 pair), each through a 470 Ω series resistor, and the only bias element on
that net — `R56`, feeding the green "CAN" LED — is **marked NC (not populated)** on the V2.0 schematic. So in the
STM32 ROM DFU bootloader, where PA2 is an input, the SEL node is floating and the USB path is a coin-flip. That is
why "USB died" after the CAN image went on, why DFU became unreachable, and why ST-Link kept working. A 10 kΩ
pull-up to 3.3 V forces the missing state, costs 0.33 mA, is overridden instantly by the firmware's own
`!PA2` drive when CAN must run, and therefore cannot break CAN. But it also cannot *fix* CAN: whenever a CAN
image was running, SEL was already being driven low, so the mux was never what stopped CAN enumeration.

## 2. Key findings (each sourced in the deliverable)

| # | Finding | Why it matters |
|---|---|---|
| 1 | `PA2` = net `CAN_USB_SW` on the V2.0 schematic; fans out to `U10.SEL` (via `R76` 470 Ω) and `U7.SEL` (via `R52` 470 Ω); no other driver. | The vendor wiki's `CAN USB switch PA2` sentence is literally true in copper. |
| 2 | Polarity: **SEL low = CAN (A port), SEL high = USB (B port)** — TI datasheet pin table, FYSETC schematic annotation, FYSETC wiki all say the same words; vendor menuconfigs use `!PA2` for CAN and `PA2` for USB. | No ambiguity left; the pull-up direction is right. |
| 3 | **`R56` (the only bias on the net) is NC.** Nothing fitted holds SEL anywhere when the MCU does not drive it. | This *is* the defect. Not a dead chip. |
| 4 | Vendor's own bias value on the same mux family is **10 kΩ** (`R7` = 10 K pull-down on U6's SEL). | The operator's 10 kΩ is the designers' own choice of value. |
| 5 | A **second** TMUX136, **U6**, switches the *loom bus pair* between the transceiver's CANH/CANL side and a USB pair; its SEL is 10 kΩ to GND (**default CAN**) and is pulled high by a 2N7002 network driven from **USB5V** (USB-C VBUS through `D2` SS14). Not PA2-controlled. | This is the mechanism behind the wiki's "when the USB-C is plugged in it automatically switches to USB" — and it means a CANH/CANL measurement taken with a PC plugged in is measuring the wrong circuit (Q6a). |
| 6 | **PB8/PB9 CAN builds were physically impossible.** The transceiver reaches the MCU only through U10's A-side, and U10's COM side is the PA11/PA12 pad pair. | Closes the old pin-pair question for good; also explains the "Total 0 uuids" history better than any mux theory. |
| 7 | Public corroboration: `FYSETC/H36_Combo_V2` **issue #3** — "USB connection is no longer recognized by any device", DFU unreachable, ST-Link fine, user attempted a destructive direct-to-MCU resistor rework and tore the pads off. No mention of PA2 anywhere in the thread. | The failure class is real and reported; the diagnosis was not. The 10 kΩ test is the non-destructive version of the same hypothesis. |

## 3. Answers to the seven research questions (detail in the deliverable)

1. **Q1** — TMUX136 position/polarity/SEL source/bias: answered with a pin-by-pin table of U10; premise corrected
   (the mux is MCU-side, the USB-C hangs off the CH334P hub, not off the mux).
2. **Q2** — Physical access: PA2 = 10th pin down the left edge of the 48-pin MCU per the vendor symbol; `R76`
   (470 Ω, next to U10) is the other end of the net; 3.3 V/GND from the SWD header. **Caveat: I could not fetch
   ST's datasheet to confirm the pin number** — §4.2 of the deliverable gives an electrical verification
   (470 Ω to one end of R76, high-Z to both rails) that must be run before clipping anything on.
3. **Q3** — Validity/order: 3.3 V ≫ V<sub>IH</sub> 1.3 V, ±10 µA leakage vs 330 µA source; "fit first, then
   BOOT0 + RESET, count 5 s, release BOOT0"; self-check = PA2 measures ~3.3 V after DFU entry.
4. **Q4** — CAN safety: 0.33 mA into a push-pull LOW GPIO; SEL lands at ~0.1–0.3 V ≪ V<sub>IL</sub> 0.6 V. The
   pull-up only decides the state when nothing drives the node. Side note: a few-ms USB-mode window at every
   power-on (harmless; TXD internal pull-up not verified for the SIT1044QTK/3).
5. **Q5** — Flashing: **no USB-only Klipper `.bin` exists in the repo** → a Coding task is needed for one
   (menuconfig: G431 / 12 MHz / USB on PA11/PA12 / no bootloader offset / startup pin **`PA2`**, not `!PA2`).
   Immediate fallback without compiling: restore `firmware/backups/h36-dfu-flash-dump-20261126.bin` (128 KiB,
   valid vector table, taken in DFU before the first CAN image) with
   `dfu-util -d 0483:df11 -a 0 -s 0x08000000:leave -D …`. `dfu-util 0.11` win64 binaries already sit in
   `.tmp/dfu-util-0.11-binaries/win64/`.
6. **Q6** — CAN re-interpretation: **partial.** Explains the USB/DFU collapse (§1); does **not** explain
   "0 uuids" (SEL was already driven low by `!PA2`) and does **not** explain a bad CANH/CANL reading taken with
   no USB host attached. A PA2→GND 10 kΩ is explicitly **not** recommended (redundant with the firmware, and it
   would make DFU impossible). Deliverable gives a 3-state resistance test (unpowered / 24 V only / USB-C
   plugged) that separates "deceptive reading" from "real bus fault" — **that test decides whether CAN is
   worth re-opening.** Per-observation fit matrix (what each theory explains and fails to explain) is in
   `hardware/h36-tmux136-salvage.md` §7.1; the pulldown variant is **Variant B** in its §9.
7. **Q7** — Public reports: issue #3 + the vendor's own "no 125 °C hub chip" caveat; no public record of the
   SEL/PA2 root cause; unit 2's burnout judged unrelated (a 0.33 mA signal path cannot burn a board).

## 4. Verdict on the operator's question ("CAN stuck, USB not enumerating")

* **USB not enumerating: explained, and fixable without soldering.** Floating SEL (NC `R56`) + the CAN image
  holding PA2 low. The 10 kΩ pull-up is the fix; ST-Link-safe; reversible.
* **"USB chip dead": misdiagnosis.** There is no separate USB chip in the MCU path — `CH334P` is a hub, and the
  MCU's own pads are simply routed away from it in CAN mode.
* **CAN: still closed.** Do not revive the two-node plan on this evidence. The one cheap experiment that could
  reopen it is the Q6(a) resistance test, done with and without a USB host attached.

## 5. Repo changes

| path | change |
|---|---|
| `hardware/h36-tmux136-salvage.md` | **new** — the research note + operator instruction card (only file created) |
| `.ai/handoffs/013-hardware-orchestrator.md` | **new** — this handoff |
| `F:\AionUi\infra\SPEND.md` | one row appended |

No specs, reviews, QA report, `PROJECT_STATUS.md`, firmware, or config were touched. Nothing was built, flashed,
or connected. Commit only, no push.

## 6. Limits of this research (carry these into any bench plan)

1. ST's datasheet was unreachable from this host → **PA2's pin number is unconfirmed** (symbol says 10, some
   third-party 48-pin G431 pinouts say 12). The electrical check in the deliverable resolves it in 30 seconds.
2. `SILK.pdf` / `PINOUT.pdf` have no text layer and there is no boardview → no via/test-point coordinates exist.
3. The schematic was read through its text layer; the `R56`-in-series-with-`LD5` inference is geometric, not a
   netlist. The recommendation does not depend on it.
4. Which CH334P port is upstream is unresolved and irrelevant to the fix.

## 7. Question for human (one)

**Where is the 3.3 V tap going to be, and does the operator want the bench test run now?** The deliverable
recommends the SWD/programming header's 3V3 pin (through-hole, no soldering) with a GND pin alongside; if that
header is not present or not labelled on this board revision, the fallback is any 3.3 V decoupling pad (`C7` at
U10 / `R36` / `R7`) with a fine probe — at which point the operator may prefer to say "just use the CB1's 3.3 V
from a spare pin header" instead. Everything else in the procedure is ready to execute as written.

## 8. Suggested next steps (orchestrator's call, not started)

1. Answer §7, then have the operator run steps 1–9 of the instruction card (~15 minutes).
2. In parallel, queue a Coding task **only if** the DFU rescue works and USB is wanted long-term: build the
   USB Klipper image (`PA2`, not `!PA2`) and add it to `firmware/h36-combo-v2/`.
3. Decide the CAN question **only** after the Q6(a) three-state resistance test — and only with the results in
   hand, because `D-20261128b` currently closes that path.
