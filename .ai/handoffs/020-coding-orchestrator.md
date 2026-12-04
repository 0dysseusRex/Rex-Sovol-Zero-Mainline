# Handoff 020 — Coding → Orchestrator

**Task:** `01a242ae-a531-7f32-ae86-84ccb146640d` (Order 4) — hotend fan RPM reporting stuck at "70 %".
**Date:** 2026-12-04 (MST) · host `192.168.1.250` (`bigtreetech-cb1`) · Klipper `v0.14.0-7-ge6c3e65f-dirty`
**State allowed:** CB1 config edit as an operation (timestamped backup + snapshot refresh, **not** committed). Nothing pushed. No flashing. No motion.
**Question for the human:** **YES — one, in §9.** It is a physical check of the fan; no further config fix exists.

---

## 1. Bottom line

1. **The "70 %" is not an RPM reading and not a fault.** It is `fan_speed: 0.7` — a constant duty in the
   `[heater_fan]` block — displayed by Mainsail as a percentage. A `[heater_fan]` is either **off** or at
   exactly `fan_speed`, so that number can never change. "Stuck at 70 %" is the design.
2. **Klipper does receive real tach data — just not from this fan.** `heater_fan hotend_fan` *does* expose an
   `rpm` field in this build, and on the same host the main-board `exhaust_fan` tach reads **2139–2161 rpm**
   at `speed 0.5`. The host-side tach pipeline is therefore proven working end to end.
3. **`hotend_fan` rpm is exactly `0.0`, always.** Not "wrong scale" — zero edges. I measured it fan-off, at
   0.7 duty, and again after adding the vendor-recommended internal pull-up (`^`) on `PB14`: still `0.0`.
4. **PPR is not the problem.** `tachometer_ppr` (default 2) and `tachometer_poll_interval` (default 0.0015 s)
   can only *scale* a non-zero count; they cannot create pulses. A 1-vs-2 PPR error would read half the true
   rpm, not zero.
5. **So the cause is physical, upstream of the MCU pin:** either the fan is not turning (FAN0 supply/jumper/
   dead fan) or it has no tach wire reaching `PB14` (2-wire fan fitted, or the tach lead is not landed in the
   FAN0 connector / loom). `PB14` is claimed exactly once and the counter is a plain polled GPIO input that
   Klipper accepted at config load, so nothing in software is blocking it.
6. **One config change was made and kept** (vendor-sample pull-up). It is correct, harmless and inert, and it
   is what FYSETC ships; it did **not** restore RPM. Revert command in §5.

---

## 2. What the operator is actually looking at

Live block, `Live Printer/config/printer.cfg:445-455` (post-change):

```ini
# FAN0: 2510 24 V 3-wire hotend heatsink fan, tach on FAN0_TACH
[heater_fan hotend_fan]
pin: extruder_mcu:PB12
tachometer_pin: ^extruder_mcu:PB14    # FAN0_TACH (PB14). ^ = STM32 internal pull-up: the fan tach is
                                     # open-collector and H36 V2 has no pull-up on this net
                                     # (FYSETC V2 sample: "^H36_combo:PB14").
heater: extruder
heater_temp: 50.0
fan_speed: 0.7
kick_start_time: 0.5
max_power: 1.0
```

* `fan_speed: 0.7` → when the extruder is above `heater_temp: 50`, Klipper commands the fan to 0.7 and
  reports `speed = 0.7`. Mainsail renders that field as **"70.0 %"**.
* `heater_fan.py` `get_status()` returns `{'speed': last_req_value, 'rpm': <tach>}`. There is no other
  varying quantity, so a `[heater_fan]` tile shows a constant duty number. This is not a Mainsail bug and
  not a Klipper bug.
* `hotend_fan` object keys, queried live: **`['rpm', 'speed']`** — so this build *can* show RPM, it simply
  has nothing to show.
* Side note (not the request): because the fan runs at a fixed `0.7`, the operator has no way to see whether
  the fan is actually turning. That is exactly the gap the tach is supposed to fill.

---

## 3. Measurements (this session, live, read-only queries)

All values from `GET /printer/objects/query`, so they are Klipper's own numbers, not UI text.

| # | Condition | `speed` | `rpm` | Note |
|---|---|---|---|---|
| 1 | extruder 27 °C (below 50), fan off | `0.0` | `0.0` | baseline |
| 2 | extruder > 50 °C, fan commanded | `0.7` | `0.0` | constant 0.7 in every sample |
| 3 | after 20+ samples while hot | `0.7` | `0.0` | never one non-zero sample |
| 4 | **after adding `^` pull-up**, > 50 °C | `0.7` | `0.0` | no change at all |
| 5 | **control:** `exhaust_fan` (main MCU `PB0`, tach `PB1`) at `0.5` | `0.5` | **2139 … 2161** | tach path works on this host |
| 6 | `exhaust_fan` back to `0` | `0.0` | `0.0` | returns to zero, i.e. real counts |

Ancillary observations:

* Cooldown with the fan commanded to `0.7` ran at roughly **0.1 °C/s** (65 → 50 °C took about two minutes, in
  three separate cooldowns). That is *consistent with weak or no airflow*, but it is **not proof** — at those
  temperatures ΔT over ambient is only ~25 K, so a big block cools slowly anyway.
* A heater-power airflow test was attempted (hold 49 °C fan-off vs 52 °C fan-on, compare `extruder.power`).
  At those setpoints the heater is off ~99 % of the time (`power ≈ 0.005` in both arms, identical means), so
  the test has no resolution and is **inconclusive**. It would need ≥150 °C to discriminate, which is outside
  the "no heat beyond fan spin-up" limit for this task.
* Heater overshoots ~10 °C on small steps (target 55 reached 65); nobody was harmed, all runs ended with
  `M104 S0` and the extruder cooled to ambient. Nozzle never exceeded ~74 °C.

---

## 4. Why this is a hardware/wiring problem and not a config problem

Proven from the installed sources on the CB1 (this exact build, not from documentation):

1. **The `rpm` field exists for `[heater_fan]`.** `klippy/extras/heater_fan.py` `get_status()` → `rpm`.
2. **`rpm` = 0 means zero transitions, not a parsing failure.** `klippy/extras/fan.py` `FanTachometer`:
   `rpm = self._freq_counter.get_frequency() * 30. / self.ppr`, `ppr` default `2`, sample time 1.0 s. A dead
   counter reads a flat 0; a *scaled-wrong* counter reads a wrong non-zero number.
3. **`^` is honoured on this pin and build.** `klippy/extras/pulse_counter.py` `MCU_counter` calls
   `pins.lookup_pin(pin, can_pullup=True)`, so the `^` prefix really does enable the MCU pull-up — and we
   measured that it changes nothing. So the pull-up is *not* the missing piece.
4. **The counter is a polled GPIO input, not a hardware timer channel.** `src/pulse_counter.c` polls
   `gpio_in_read()` every `poll_ticks` with `pull_up` honoured. There is no pin/timer-mapping trap that could
   silently swallow pulses for `PB14`, and at the default 1.5 ms poll it resolves up to ~330 Hz — far above a
   2510 fan (≈100 Hz even at 2 PPR / 3000 rpm).
5. **`PB14` is claimed once and is a legal G431CB pin.** Pin matrix: `PB14  printer.cfg:448
   [heater_fan hotend_fan] tachometer_pin` — one claim, `PB12` one claim at `:447`, no `PB14` alias collision.
6. **The config loads clean.** Klipper `RESTART` → `state = ready`, no `Unable to`/`Config error` for
   `heater_fan` in `klippy.log`; `cfg_check` reports `[heater_fan hotend_fan] ok`.

FYSETC H36 Combo **V2** wiki (`https://wiki.fysetc.com/docs/H36-Combo-V2/`, the G431 page — *not* the `H36-Combo`
page, which is the older G0B1 board):

* Fan0 header: `24V > V`, `GND > PB12`, `TACH > PB14`. Our `pin: PB12` is therefore correct (PB12 is the
  low-side mosfet, i.e. the PWM), and `PB14` is the right tach input.
* "3 wire fans can be connected by following the Pin Out above."
* The 4-wire example that uses `[output_pin fan0_power]` on `PB12` **does not apply here** — that pattern is
  only for a 4-wire fan with PWM moved to `IO.3/PA10`. Our 3-wire fan must stay a single `[heater_fan]` on
  `PB12`, and it does.
* Vendor sample config line: `tachometer_pin: ^H36_combo:PB14` — with `^`. Our config was missing the `^`,
  which is what motivated the one-line change in §5. FYSETC therefore does **not** fit a pull-up on this net.
* The wiki also states the **fan headers have a voltage-selector jumper** ("Fan0, Fan1 can select the power
  supply voltage through the jumper cap", 24 V on one side / 5 V on the other). A 24 V fan jumpered to 5 V
  would not turn — and would produce exactly the zero-tach signature we measure.

---

## 5. The one config change that was made (kept, inert, reversible)

| item | value |
| --- | --- |
| File | `/home/rex/printer_data/config/printer.cfg` |
| Backup | `printer.cfg.bak-20261204-134229` (17958 B, `cp -p`); **verified byte-identical to the previous sha** `91257d0b…d057` |
| Diff | `tachometer_pin: extruder_mcu:PB14` → `tachometer_pin: ^extruder_mcu:PB14` + 3 comment lines. One functional token. Nothing else touched. |
| New sha256 | `3e43061e240058c6e2b50f78379edcca998b2948bf59d6a3de12c2cb6384d214` (18196 B) |
| Applied with | `RESTART` (config reload via Moonraker `/printer/restart`), **not** a service restart. Klipper returned to `ready` with no errors. |
| Effect | **none measurable** — rpm stayed `0.0` (§3 row 4). |
| Kept because | it is the vendor's own sample value, it is correct for an open-collector tach, it costs nothing, and it means RPM will work immediately once the wiring side is fixed. |
| Revert | `cp printer.cfg.bak-20261204-134229 printer.cfg && RESTART` (on the CB1) |

Snapshot refreshed afterwards: all 16 files re-copied and sha256-verified; **only `printer.cfg` differs** from
the 20:13Z snapshot, `Live Printer/README.txt` documents the delta, `manifest.tsv` regenerated.
`Live Printer/` is still git-ignored (`.gitignore:17`) and still contains zero tracked files. **Config was not
committed** — per the branch policy.

---

## 6. Why I did not change `tachometer_ppr` or `tachometer_poll_interval`

Zero pulses is zero pulses: `rpm = frequency × 30 / ppr`. Changing `ppr` from 2 to 1 would turn `0` into `0`.
Once pulses exist, `ppr` will need calibrating (a 2510 fan is often 1 pulse/rev, so `ppr: 2` would read half
the true rpm) — but that is a **measurement to do after the tach works**, not a fix now. Same for
`tachometer_poll_interval`. Touching either today would be a change with no test behind it, which the branch
policy forbids.

I also did **not** add `[output_pin fan0_power]`: that is only required for 4-wire fans (§4), and adding it
would fight `[heater_fan]` for `PB12`.

---

## 7. Ruled out / still open

**Ruled out by measurement or source reading**

| candidate | why ruled out |
| --- | --- |
| Mainsail showing duty instead of RPM | *This is true and it explains the "70 %"*, but it is not a defect; see §2 |
| Klipper not exposing RPM for `heater_fan` | `rpm` is in the object; keys `['rpm','speed']` |
| Missing internal pull-up on `PB14` | added it; rpm still 0.0 |
| Wrong PPR / poll interval | cannot produce a flat zero |
| `PB14` double-claimed / wrong pin | pin matrix: one claim, legal G431 pin; vendor V2 map agrees |
| Config syntax / section error | `RESTART` clean, `state=ready`, `cfg_check` ok |
| Host tach pipeline broken | `exhaust_fan` = 2140 rpm on the same host |
| Fan header voltage jumper pinned to 5 V | cannot be checked from software — **operator item** |

**Open (needs hands on the machine)**

1. Does the hotend heatsink fan physically **spin** when the extruder is above 50 °C? (It should kick for 0.5 s
   at 100 % first, then run at 70 %.)
2. Is the fan **2-wire or 3-wire**? The `# 2510 24 V 3-wire` comment at `printer.cfg:445` is **our own
   annotation from a previous handoff, not a vendor statement** — if a 2-wire fan is fitted, `rpm` can never
   work and the `tachometer_pin` should be deleted rather than chased.
3. If 3-wire: is the **yellow tach wire** actually landed in the FAN0 `TACH` position, and continuous back to
   the `PB14` pad?
4. **FAN0 voltage jumper** — set to 24 V, not 5 V.
5. Is the fan plugged into **FAN0** (the header next to the `24V/GND/TACH` silkscreen), not FAN1/FAN2?

A dead heatsink fan is a heat-creep / clog risk, so this is worth closing before the next long print — but the
rpm field itself is cosmetic. Do not treat "no rpm" as a printer-down condition.

---

## 8. What must not be done

* Do **not** set `tachometer_ppr: 1` (or anything else) hoping for RPM — with zero edges it changes nothing and
  it hides the real cause.
* Do **not** drive `PB14` as an output (`[output_pin]`, `SET_PIN`) to "test" the wire: the fan tach is an
  open-collector output and a push-pull MCU high against a saturated transistor is a short.
* Do **not** add `[output_pin fan0_power]` while `PB12` is the `[heater_fan]` PWM pin.
* Do **not** commit `printer.cfg` or `Live Printer/`, and do not merge the live config back into git.
* Do **not** raise the hotend above ~150 °C for airflow experiments on this task; the 49/52 °C power test has
  already shown it cannot discriminate at low ΔT.

---

## 9. Question for the human (one)

**Is the hotend heatsink fan physically turning, and how many wires does it have?**

To answer, with the printer idle:

1. Heat the hotend above 50 °C (e.g. `M104 S80`), let it settle, and look at / listen to the FAN0 fan on the
   toolhead. Is it spinning? (First 0.5 s it runs at 100 %, then 70 %.)
2. Count the wires on its connector: **2** (24 V + GND) or **3** (24 V + GND + tach/yellow)?
3. Confirm the FAN0 **voltage jumper** on the H36 is on the **24 V** side, and that the fan is in the **FAN0**
   header (not FAN1/FAN2).

Then the branch is:

* **Fan does not spin** → supply/fan/jumper fault; `rpm` is a symptom, fix the fan. (Also the likely cause of
  any heat-creep or clog the operator has seen.)
* **Fan spins, 2-wire** → there is no tach to read. I should delete `tachometer_pin` from `[heater_fan
  hotend_fan]` so the UI stops implying an RPM exists, and correct the "3-wire" comment. Then "70 %" is simply
  the duty and there is nothing more to report.
* **Fan spins, 3-wire** → tach wire/loom fault; check the yellow wire continuity to the `PB14` pad. Once
  pulses arrive I will calibrate `tachometer_ppr` against a known duty and re-measure.

No Coding-Hard spawn is needed for any of these branches; the only remaining uncertainty is physical.

---

## 10. Residual risk

* **The `^` change is unproven in effect** — it has no measurable benefit today. Its risk is essentially zero
  (an input pull-up on a pin the vendor pulls up itself), but it is a live-config delta that differs from the
  20:13Z snapshot; the delta is documented and one command reverts it.
* The `RESTART` used to load it re-initialised the extruder MCU over USB. It came back cleanly this time, but
  the toolhead link is the subject of handoff 019 and has dropped before under load. If it ever fails to
  re-attach, the printer is down until the operator power-cycles.
* I ran **no** motion and **no** homing. The X-homing fault of handoff 019 is untouched and still open.
* Temperature evidence for "fan not moving air" is weak (§3); I am deliberately not claiming it as a result.
* Nothing was flashed; the H743 firmware/v0.13.0 vs host v0.14.0-7 skew is untouched and still operator-owned.

---

## 11. Next

1. Operator answers §9 (fan spin / wire count / jumper).
2. If 3-wire + spinning: tach continuity to `PB14`, then `tachometer_ppr` calibration (expect 1 PPR for a
   typical 2510) with the rpm verified against a known fan.
3. If 2-wire + spinning: remove `tachometer_pin` and fix the `3-wire` comment — then close this thread for good.
4. If not spinning: this becomes a cooling/fan fault, not a reporting fault — and it overlaps with the heat
   behaviour seen around handoff 019, so it should be sequenced before any long print.

Docs committed with this handoff: `.ai/handoffs/020-coding-orchestrator.md`, this block in
`.ai/IMPLEMENTATION_REPORT.md`, and the `F:\AionUi\infra\SPEND.md` row. **No config, no `Live Printer/`, no
specs, no reviews touched in git.** Local commit only; nothing pushed.
