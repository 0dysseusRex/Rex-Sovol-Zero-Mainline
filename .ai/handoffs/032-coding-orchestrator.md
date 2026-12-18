# 032 — Coding → Orchestrator: EBB36 Gen2 official schematic check (order 01a287a7)

Date: 2026-12-17
Order: `01a287a7-9d2c-73e3-a75c-adfd64f0f7b7`
State: DONE — docs updated, pack untouched.

## Verdict (first line)

**The official Gen2 schematic prints the TMC2209 sense resistors as `R3 0R11` (pin 23 `BRA` → GND) and
`R5 0R11` (pin 27 `BRB` → GND) on page 3 — a single fixed population of two 0.11 Ω resistors, no alternate
value and no DNP/NC — so `sense_resistor: 0.110` is confirmed as printed and the physical shunt read is now
only an optional 30-second confirmation.**

## Evidence

Source: `BIGTREETECH_EBB36_GEN2_SCH.pdf` fetched raw from `bigtreetech/EBB` master
`EBB_GEN2/EBB36_GEN2/Hardware/` on 2026-12-17 — 1,080,317 bytes, SHA256
`0F9F027F354CC90F7D6C38D7E770B2164719245C130E5076A5D0C13F9C5AE4B3`, 5 pages. This is the **Gen2** sheet
(not the v1.2 one). The PDF text layer was machine-readable (`pymupdf`), so no rendering was needed; the
quotes were cross-checked against word coordinates.

1. **Sense resistor — page 3 of 5, TMC2209 section, `U2`** (the only TMC2209 on the sheet):
   - `U2` pin 23 `BRA` → net `NLBRA` = `R3.1` + `U2.23`; `R3` = `0R11`; `R3.2` in the `GND` net.
   - `U2` pin 27 `BRB` → net `NLBRB` = `R5.1` + `U2.27`; `R5` = `0R11`; `R5.2` in the `GND` net.
   - `0R11` occurs exactly twice in the whole PDF; no alternative value and no `/NC`/DNP suffix on
     `R3`/`R5` (the sheet's only `/NC` part is `D7 RB521S-30/NC`). No package size (e.g. 2512) is printed.
   - **Two resistors, one per current-sense input, one fixed population.**
2. **Driver NTC (bonus) — page 1 of 5, net `NTC`**:
   - `U4` STM32G0B1CBT6 pin 11 = **`PA0`** → net `NTC` (matches our `driver_temp` `sensor_pin: extruder_mcu:PA0`).
   - `R57` = **`2.2k`** from `3.3V` to the NTC net; `R67` = **`NTC100K`** to GND; `C56` = **`2.2uF`**.
   - `U2` pin 25 = `NC` — the TMC2209 exposes no TEMP pin, so the onboard NTC is the only driver-temperature sensor.
   - The 2200 Ω pull-up and the PA0 pin are confirmed. Still open: the sheet prints only `NTC100K` —
     **no beta/B-value, no part number** — so `sensor_type` stays a placeholder (`Generic 3950`) until BTT's
     Gen2 sample or a cold read.

## Files changed

| File | Change |
|---|---|
| `.ai/runbooks/ebb36-can-repin-map.md` | UNKNOWN rows: sense resistor → CONFIRMED with page/designators; driver NTC → wiring/pull-up confirmed, type open; driver-NTC plan row annotated with the sheet's parts `[§0.34.2]` |
| `.ai/runbooks/ebb36-gen2-migration-window.md` | §4.1 Driver NTC row; §5.2 `[tmc2209 extruder]` + `[temperature_sensor driver_temp]` rows; §6 Gate 5 row; §8 UNKNOWN item 3 marked closed/downgraded (optional 30-second confirmation) |
| `.ai/handoffs/030-coding-orchestrator.md` | new **§0.34** (§0.34.1 sense resistors, §0.34.2 driver NTC, §0.34.3 docs updated) |
| `.ai/IMPLEMENTATION_REPORT.md` | task block with requirement coverage, tests, residual risk |

Not touched: `.ai/runbooks/ebb36-can-config/printer.cfg.proposed`, `tools/make_proposed.py` (pack byte-frozen
at sha `4e3ec67d…`), `.ai/DECISIONS.md`, `PROJECT_STATUS.md`, specs/reviews.

## Tests Run

- `py -3 .ai/runbooks/ebb36-can-config/tools/verify_proposed.py` → exit `0`; `printer.cfg.proposed` sha256
  `4E3EC67DACDBCF50A8344C6553C8A22D3D1BA4B6C1E82CAEB077B14CC7C1B67F` **unchanged**.
- PDF text extraction (`pymupdf`): 5 pages; `0R11` count = 2; word coordinates confirm `R3`/`0R11` and
  `R5`/`0R11` sit on the `BRA`/`BRB` nets next to `U2 TMC2209`.

## Residual Risk

- Package size of `R3`/`R5` is not printed (value and population are).
- The NTC beta/B-value is not printed, so `sensor_type` stays a placeholder.
- Evidence is from the PDF text layer (machine-readable), not a pixel-rendered read.

## Question for human

**None.**

Requested next agent: orchestrator.
