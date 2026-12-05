# Handoff 023 — Coding → Orchestrator

**Task:** `01a243c5-9708-7851-8bb8-d6732783db08` — reconcile the operator's manual fan edits, apply the
datasheet tach settings, sanity-check the scale, refresh the snapshot.
**Date:** 2026-12-04 18:2x MST / 2026-12-05T01:2xZ · host `192.168.1.250` · Klipper `v0.14.0-7`
**State:** done. Live config edited (ops-only, backed up, snapshot refreshed, **not committed**); docs commit
local only, not pushed.
**Question for the human:** **none new.** Order 5 part A (021 §5, options a/b/c) and Order 6 are still with
the operator and this task does not unblock either.

---

## 1. Bottom line

The operator's three hand edits are real, are already **live in klippy**, and are all correct in intent. I
reconciled them, added the two tach options his datasheet specifies, and then **measured** the result
instead of assuming it:

> **At full duty the fan now reports a median of 20 066 rpm against a 20 000 ±5 % (19 000–21 000) spec.
> The scale is correct. The 0 % case reads 0.0, so "fan off" is distinguishable from "dead tach".**

The poll interval was not cosmetic. With Klipper's default `tachometer_poll_interval: 0.0015` the *same*
fan, hot, at full duty, reads **120 rpm** (median of 6 samples, range 69–151). With the datasheet's
`0.0005` it reads **20 066**. A factor of ~170. That A/B was run as a controlled single-variable test.

And a correction to my own Order-4 conclusion, stated plainly: **the `^` pull-up was not inert — it was the
blocker.** Removing it made the tach produce pulses. The vendor sample value `^H36_combo:PB14` does not
apply to this fan, and my 020 §1 statement that the pull-up had been "ruled out by experiment" was wrong as
a generalisation: what my experiment showed was only that *adding* a pull-up does not help, and I read that
as "the pull-up question is closed" when it should have read "adding one is not the fix, try removing it if
one is present". The empirical result wins.

## 2. What the operator changed (from the 21:09Z snapshot → his state, net −3 bytes)

`printer.cfg` `3e43061e…d214` (18 196 B) → `7984aa47…` (18 193 B), mtime 18:12:13.

| file | change | verdict |
|---|---|---|
| `[heater_fan hotend_fan]` | `tachometer_pin: ^extruder_mcu:PB14` → `extruder_mcu:PB14` | correct, see §1 |
| `[heater_fan hotend_fan]` | `fan_speed: 0.7` → `1` | correct; it also removes the misleading "70 %" |
| `[fan_generic part_cooling_fan]` | `cycle_time: 0.015` → `0.05` | plausible (lower PWM frequency, more torque at low duty); not measured here |

Nothing else in the 18-file include tree moved.

Two forensic details worth having on the record:

* **The log contains a failed first attempt.** Just before the good start there is
  `Option 'ramp_time' is not valid in section 'fan_generic part_cooling_fan'` — `ramp_time` is not a
  `[fan_generic]` option in this build. He dropped it and kept `cycle_time`. No action needed; it is
  explained, not mysterious.
* **`systemctl show klipper` is misleading about when he restarted.** `ExecMainStartTimestamp` still reads
  `14:10:57` (my order-5 restart), because Klipper's own `RESTART` re-execs klippy **inside** the unit. The
  authoritative marker is `Start printer at Fri Dec 4 18:12:15 2026` in `klippy.log`. Use that, not systemd,
  when dating a config reload on this host. I confirmed the edits are loaded by reading
  `configfile.settings`, not by trusting either timestamp alone.

## 3. What I added (ops edit, 18:22, backed up)

Block as it now stands (`printer.cfg:447`), comments abridged here but full in the file:

```ini
[heater_fan hotend_fan]
pin: extruder_mcu:PB12
tachometer_pin: extruder_mcu:PB14        # FAN0_TACH (PB14). NO '^' on purpose: the STM32 internal
                                         # pull-up flattened the reading to 0.0 rpm. Removing it
                                         # made rpm read (operator, 2026-12-04) -- so the FYSETC
                                         # sample's "^H36_combo:PB14" does not apply to this fan.
tachometer_ppr: 2                        # fan datasheet: 2 pulses/rev. pulse_counter.c counts
                                         # BOTH edges, so 2 ppr = 4 edges/rev and rpm=freq*30/2
                                         # is exact.
tachometer_poll_interval: 0.0005         # fan datasheet. MEASURED A/B at duty 1.0, hotend 55 C:
                                         #   0.0015 s (Klipper default) -> 69-151 rpm, median 120
                                         #      (garbage: 20000 rpm x 2 ppr = 667 pulses/s = 1333
                                         #      edges/s, but a 0.0015 s poll only reads the pin at
                                         #      667 Hz -> aliasing);
                                         #   0.0005 s (this value) -> 19836-20311 rpm, median 20066
                                         #      = inside the fan's 20000 +/-5% spec.
heater: extruder
heater_temp: 50.0
fan_speed: 1
kick_start_time: 0.5
max_power: 1.0
```

**Why `ppr: 2` is right and not off by 2×** — this is the part that would otherwise be a coin flip:

* `src/pulse_counter.c` increments on **every transition** (`if (last_value != value) c->count++`), so it
  counts **both edges**: edges/s = 2 × pulses/s = 2 · ppr · rpm/60.
* `klippy/extras/fan.py` computes `rpm = freq * 30. / ppr`.
* With `ppr = 2`: freq = 4·rpm/60 = rpm/15, so reported rpm = (rpm/15)·30/2 = **rpm**. Exact.
* With `ppr = 1` it would read double; with `ppr = 4`, half. The default of 2 happens to be right for this
  fan, and the datasheet agrees.

**Why the default poll interval breaks the scale** — 20 000 rpm × 2 ppr = 667 pulses/s = **1333 edges/s**,
i.e. one edge every 0.75 ms. The polling counter samples the pin only every `poll_interval`, so at the
default 1.5 ms it reads the line at 667 Hz against a 1333 Hz signal — aliasing. `0.0005 s` samples at
2 000 Hz, 1.5× the edge rate, and the output is dead-on the spec.

**One thing I deleted on purpose:** the three-line comment that documented the `^` as "STM32 internal
pull-up … the fan tach is open-collector and H36 V2 has no pull-up on this net". It documented a token that
no longer exists in the file, and its claim is now known to be wrong for this fan. Leaving it would have
been worse than the edit. I also swept away the "# Toolhead MCU temperature" comment by accident during the
rewrite and **restored it** in a follow-up pass — the final diff against the operator's state is exactly the
tach block and nothing else (verified with `git diff --no-index` against a saved copy of his state).

## 4. Measurement (the acceptance for (d))

Fan spec per the operator: 24 V DC, 3-wire, dual ball, **20 000 rpm ±5 %**, 5.86 CFM. Hotend brought to
~55 °C with `M104 S55` (no motion, no filament, no extruder motion), then `M104 S0` and cooled.

| condition | samples | min | median | max | mean | vs 20 000 |
|---|---|---|---|---|---|---|
| `poll 0.0005`, ppr 2, duty 1.0 | 10 (1 s each) | 19 836 | **20 066** | 20 311 | 20 062 | **1.003 × — inside spec** |
| `poll 0.0015` (default), same fan and duty | 6 (1 s each) | 69 | 120 | 151 | — | 0.006 × — aliased garbage |
| fan off (`extruder < 50 °C`), duty 0 | 6 (2 s apart) | 0.0 | 0.0 | 0.0 | 0.0 | correct |
| `speed` field (a duty, not a measurement) | — | 1.0 hot | 1.0 | 1.0 | 0.0 cold | as configured |

The A/B was genuinely single-variable: only `tachometer_poll_interval` was changed between the two runs, the
file was restored from a saved copy afterwards, and the pass ended with a restart so that **loaded config
== file**.

## 5. Verification after the final restart

| check | result |
|---|---|
| state | `ready` (4 restarts total this pass, all clean, ~4 s each) |
| loaded `[heater_fan hotend_fan]` | `pin extruder_mcu:PB12`, `tachometer_pin extruder_mcu:PB14` (no `^`), `tachometer_ppr 2`, `tachometer_poll_interval 0.0005`, `heater_temp 50.0`, `fan_speed 1.0` |
| loaded `[fan_generic part_cooling_fan]` | `cycle_time 0.05` (operator's value, preserved) |
| config sections / objects | 205 / 152, i.e. unchanged — nothing appeared or vanished |
| `[load_cell plimsoll]` | `sample_rate 660.0`, `errors 0`, `overflows 0` — untouched by four restarts |
| `probe` | still `probe_eddy_current eddy` |
| MCUs | main H743 `v0.13.0-579`, extruder G431 `v0.14.0-7` — the H36 survived all four restarts |
| `klippy.log` | no `Config error` / `Unable to infer` / `pin … used multiple` / `Traceback` after the final start |
| thermals | extruder cooled 55 → 42.8 °C after `M104 S0`; bed 24.0, toolhead MCU 31.1, drivers 31.7 — normal |
| final file | `printer.cfg` `04634e26…8fbb`, **19 203 B**, mtime 18:23 |
| snapshot | `Live Printer/` refreshed (18 files + `moonraker.conf` + `cartographer.cfg`), `manifest.tsv` regenerated, `VERIFY ALL OK`; still git-ignored, still 0 tracked files |

Backups on the CB1: `printer.cfg.bak-20261204-181756` (= the operator's own `7984aa47…` state, 18 193 B) and
`printer.cfg.bak-20261204-140942` from the order-5 pass. Restore with
`cp printer.cfg.bak-20261204-181756 printer.cfg && RESTART` — though that copy has no `ppr`/`poll` and the
tach would go back to a garbage scale.

## 6. §watch — things deliberately NOT touched

* **The main-MCU fan family's `cycle_time` values** — `[fan_generic rear_auxiliary_fan] 0.015`,
  `[fan_generic _fan3] 0.015`, `[fan_generic exhaust_fan] 0.01`, and the `0.010` at line 373 — are **not
  mine** and are unchanged. They live on the H743 through the CAN bridge, where PWM frequency interacts with
  that bus's already-noisy `canstat` (`tx_error` in the millions, pre-existing, documented in earlier
  handoffs). If anyone retunes them, do it as its own task.
* **The stale comment at `printer.cfg:40`** — `# serial: stays commented until 01a229a5 identifies the by-id
  path` — still contradicts the working `serial:` line three lines above it. Not mine to touch; recorded
  again so it does not get silently fixed by an unrelated pass.
* **`SAVE_CONFIG` did not reformat anything.** The auto-generated block still starts at line 521
  (`#*# DO NOT EDIT THIS BLOCK OR BELOW`) and holds bed PID, `axis_twist_compensation` and the bed mesh; no
  fan-related entry, no reordering, no drift. My edits were all above it and outside it.
* **The failed `ramp_time` attempt** in the log is the operator's, already resolved by him; do not "fix" it.

## 7. Residual risk

* **The `^` reversal rests on the operator's empirical result plus a strong but not fully controlled
  attribution.** His edit window changed three things; only the pull-up touches PB14's input, and nothing
  else plausibly affects a tach input, so the attribution is sound — but it was not a single-variable test
  on my side, and I did not re-add `^` to prove the mechanism. I chose not to run that experiment: it would
  have needed two more restarts and a heat cycle to re-establish a fact that is already settled by the
  reading being correct. What is *not* established is the electrical mechanism (a 40 kΩ internal pull-up
  should not normally flatten a tach; the net may already be tied or clamped on the H36). Leave it alone
  while it works.
* **`tachometer_ppr: 2` is correct for this fan and this firmware.** If the fan is ever replaced with a
  1-pulse-per-rev unit the reading will be exactly double, and the fix is to change `ppr` to 1 — not to
  distrust the tach. Worth a glance at the fan label before any replacement.
* **The 0.0005 s poll is close to the counter's edge, not far from it** (2 000 Hz sampling vs 1 333 Hz
  edges). It measures dead-on today, but a *faster* fan would need a smaller interval again. If a future fan
  ever reads low at full duty, check the edge rate against `1/poll_interval` before touching anything else.
* **`cycle_time: 0.05` on the part fans was accepted, not measured.** Lower PWM frequency is right in
  principle for two blowers on a `[multi_pin]`, but nothing here verifies that 0.05 beats 0.015 on this
  hardware. If cooling quality is still judged poor, that is the number to sweep — not the tach.
* **Four klipper restarts in one pass** is more than an idle machine usually takes, and the H36 USB link is
  the known flaky element (handoffs 019 §8 / 021). It survived all four, including two under thermal load,
  which is mild positive evidence for the revised AH1/AH2 ranking — not proof.
* Nothing in this pass shortens the exposed cable run or touches the Plimsoll harness, so the Order-3b
  hazards are exactly as they were.

## 8. Next

* **Order 5 part A** stays parked on **021 §5** (a/b/c). This task changes nothing about it: the eddy is
  still `probe`, the Cartographer software is still inert.
* **Order 6** (toolhead load-cell test macros) stays parked behind that.
* If the operator wants the part-fan `cycle_time` or the main-MCU fan family tuned, that is a new task.
