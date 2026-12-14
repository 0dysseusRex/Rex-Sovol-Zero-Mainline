# CAN-mode config pack — apply instructions

**Order:** `01a272d5` (lead), pivot **D-20261208z**. **Nothing here has been uploaded.**
The CB1 was read only. The operator applies this after the re-pin
(`../ebb36-can-repin-map.md`).

**Standing rule, restated in every artifact of this pack: nothing is pushed to any remote.
Local commits only. The EBB42 chamber code never leaves this machine.**

| File | What it is |
|---|---|
| `printer.cfg.proposed` | drop-in for `/home/rex/printer_data/config/printer.cfg`, built **mechanically** from the byte-exact live pull (sha256 `6263e5de…`, 18456 B). 12 anchored replacements, each asserted to match exactly once → **21 277 B, sha256 `4e3ec67d…`** |
| `printer.cfg.proposed.diff` | unified diff vs the live file — **this is the whole review surface** |
| `cartographer.cfg.proposed` | the **one-line** `[mcu scanner]` transport edit, prepared and clearly marked *DO-ENABLE-AFTER-V4-CAN-FLASH* |
| `cartographer.cfg.proposed.diff` | its unified diff |
| `pull-20261213-213529/` | the evidence: raw pulls, the four live configs (sha-verified), and `can-evidence.md` |
| `tools/` | the three scripts that produced and checked this pack: `make_proposed.py` (builder, fails closed), `make_carto_proposed.py`, `verify_proposed.py` (independent `configparser` diff), `split_cfg.py` (sha-verified config extraction) |
| `../ebb36-can-repin-map.md` | the wiring card |

Base state this pack was built on, verified on the box:

```
6263e5de…  printer.cfg        18456 B  2026-12-08 00:06:51
22b052eb…  cartographer.cfg    4282 B  2026-12-07 23:25:09
fa8e0c47…  probe_pressure.cfg  3719 B  2026-12-08 00:03:15
d6f70567…  Macro.cfg           8616 B  2026-12-04 18:53:55
```

**If any of those four shas has changed when you apply this, stop and re-generate** — the
mechanical builder is `.tmp/make_proposed.py`, and it will refuse rather than guess.

---

## 1. What the diff changes (12 anchored edits → 13 option values, nothing else)

| # | Section | Change |
|---|---|---|
| 1 | `[mcu extruder_mcu]` | `serial:` **replaced by** `canbus_uuid: cd2e6e579199`; the old serial line kept **commented** as a USB fallback; H36 comment block replaced with EBB36 facts (incl. app base `0x08002000` = the 8 KiB Katapult offset, which matches the operator's own build) |
| 2 | `[board_pins]` | **kept, not deleted** — see §5 errata. A 5-line comment now says what it really is |
| 3 | `[stepper_x]` | `endstop_pin: ^extruder_mcu:PB3` → `^extruder_mcu:PA15` |
| 4 | `[extruder]` | `step_pin` PB9 → **PB14**, `dir_pin` PC15 → **PA8**, `enable_pin` `!PC14` → **`!PB6`** |
| 5 | `[extruder]` | `heater_pin` PB13 → **PB4** (+ comment `HE0 (PB13)` → `HE0 (PB4)`) |
| 6 | `[tmc2209 extruder]` | `uart_pin` PB6 → **PB3**; **`sense_resistor: 0.110` left UNCHANGED with a ⚠ UNKNOWN comment** — verify against the board before the first move |
| 7 | `[temperature_sensor driver_temp]` | `pullup_resistor: 4700` → **`2200`** (+ UNKNOWN comment on `sensor_type`) |
| 8 | `[heater_fan hotend_fan]` | `pin` PB12 → **PD2**, `tachometer_pin` PB14 → **PA4** (still **no `^`**), comment rewritten to the FAN2 rule |
| 9 | `[multi_pin part_cooling_pins]` | `PB2, PB0` → **`PD3, PA5`** (FAN0 + FAN1) + the reversed-FAN-jumper hazard boxed in a comment |
| 10 | `[neopixel toolhead_leds]` | `pin` PB5 → **PC7** |
| 11 | `[load_cell plimsoll]` | **entire object commented out** — "attaches in a later window", with the transport-independent R2 harness documented in the comment block |
| 12 | section header | `H36 Combo V2 toolhead extras` → `EBB36 Gen2 toolhead extras` |

A machine check (`.tmp/verify_proposed.py`, `configparser` with Klipper's leniency, `#*#` block stripped) confirms the
result: **60 live sections → 59** (`load_cell plimsoll` gone, nothing else added or removed) and **exactly the 13 option
values above changed**, `serial` disappearing and `canbus_uuid` appearing counting as two of them. Nothing else in the
file differs.

**Deliberately untouched:** `[mcu]` (`canbus_uuid: 570424c137dd` — the mainboard, already on
CAN), every `#*# SAVE_CONFIG` line (the `[scanner model default]` calibration travels
there and stays byte-identical), `[adxl345]` (`scanner:PA0`), `[bed_mesh]`,
`[display]`/screen, `probe_pressure.cfg`, `Macro.cfg`, `[printer]`, `[stepper_y/z]`,
`[probe]`, `[scanner]` — and **the EBB42 is not referenced anywhere at all**.

---

## 2. Upload order — two legal sequences

The Cartographer V4 has **no CAN uuid yet**, so its `[mcu scanner]` line stays on USB for
now. That gives two sequences; only one of them leaves the machine usable today.

### Sequence A — **recommended**: toolhead on CAN, V4 stays on USB

The probe's USB path is not in the way of the toolhead migration, and the V4 is currently
*absent from USB* anyway, which is why klippy sits in `error` right now
(`mcu 'scanner': Unable to connect` — see `pull-…/can-evidence.md` §2).

1. Operator re-pins the toolhead per `../ebb36-can-repin-map.md`, then powers 24 V.
2. `~/klippy-env/bin/python ~/klipper/scripts/canbus_query.py can0`
   → expect `cd2e6e579199` **and** `7e6b0e05d61f` (leave the second alone).
3. With the V4 plugged back into its own CB1 USB cable:
   `ls /dev/serial/by-id/` → confirm the V4's path is exactly
   `usb-Klipper_stm32g431xx_4F0028001850303655333520-if00`.
4. Snapshot the live config, **then** upload:
   ```
   cp printer.cfg printer.cfg.H36-fallback-$(date +%Y%m%d-%H%M%S)
   cp printer.cfg.proposed printer.cfg
   ```
5. **Full klipper service restart** (not `FIRMWARE_RESTART`).
6. Acceptance: the log shows `Loaded MCU 'extruder_mcu'` **and**
   `Configured MCU 'extruder_mcu'`, plus `mcu` and `scanner` — three MCUs, in one
   session, no detach.

In sequence A, `cartographer.cfg` is **not touched at all**.

### Sequence B — the V4 also goes to CAN first (later, separate window)

Only if you want the whole toolhead off USB in one go. The order is forced by klippy's
connect order, not by preference:

1. Flash the V4 to CAN **first** (see the flash card appended to
   `../ebb36-gen2-migration-window.md`), read its uuid from `canbus_query.py can0`.
2. Put that real uuid into `cartographer.cfg.proposed` in place of `<V4-UUID-UNKNOWN>`,
   uncomment that line, comment the `serial:` line — **exactly one transport active**.
3. Upload `printer.cfg.proposed` **and** the edited `cartographer.cfg` **together**.
   *Uploading `printer.cfg.proposed` alone while `[mcu scanner]` still points at a USB path
   that no longer exists simply reproduces today's `Unable to connect`.*
4. Full klipper service restart.

**What does not work:** uploading the pack with `canbus_uuid: <V4-UUID-UNKNOWN>` left
uncommented, or with both `serial:` and `canbus_uuid:` active. Klippy refuses to start in
both cases — by design, loudly.

---

## 3. The `cfg_check` story

There is **no config checker on this host that can be trusted as a pre-flight**: klippy is
the only parser, and it parses by starting. So:

* **Parse-by-restart only, at window time.** Do not "test" a candidate file by copying it
  over `printer.cfg` and hoping; keep the pre-apply snapshot (`printer.cfg.H36-fallback-…`)
  and restart.
* A parse error costs one restart and shows up in the first 40 lines of `klippy.log`; the
  snapshot is the rollback.
* `SAVE_CONFIG` rewrites `printer.cfg` on its own (it appends the `#*#` block). **Never
  read a changed sha after a save as drift.** Snapshot **after** any save, not before.

---

## 4. Rollback

| Symptom | Do |
|---|---|
| klippy halts at `mcu 'extruder_mcu': Unable to connect` | `canbus_query.py can0` — if `cd2e6e579199` is missing, the wiring/CAN pair is at fault, not the config. If it is present but claimed-then-dropped, do a **full klipper service restart** (`FIRMWARE_RESTART` is useless after a CAN/bridge loss — dead fds, the 2026-12-08 lesson) |
| a pin error names a pin that does not exist on the G0B1 | you are on a stale copy of the config; re-apply `printer.cfg.proposed` |
| you need to go back to the H36 | restore `printer.cfg.H36-fallback-…`, physically refit the H36, and keep the EBB36 unpowered. The H36 path is `serial:` again, and the commented line in the new file is there to be un-commented |
| you need to go back to USB on the **EBB36** | comment `canbus_uuid:`, uncomment the kept `#serial:` line **with the EBB36's own by-id path** (not the H36's), plug the board's USB-C in, and **remove the CAN pair**. One transport only |

**Never** both transports at once, and never `M112` as a first response to a config error.

---

## 5. Errata — `[board_pins]` is NOT deleted (the order said to delete it)

The 2026-12-08 runbook (`../ebb36-gen2-migration-window.md` §5.2) told the operator to
delete the "H36 `board_pins` block". **That instruction is wrong and this pack does not
carry it out.** Evidence, from the live file:

* the block has **no `mcu:` key**, so it binds to the default MCU = **the mainboard**, not
  `extruder_mcu`;
* its aliases are `EXP1_1…EXP1_10` / `EXP2_1…EXP2_6` — the **mainboard's EXP headers**;
* `[display]` (UC1701) binds `cs_pin: EXP1_3`, `dc_pin: EXP1_4`, `reset_pin: EXP1_5`,
  `encoder_pins: ^EXP2_5, ^EXP2_3`, `click_pin: ^!EXP2_1`; `[neopixel Screen_Colour]`
  binds `pin: EXP1_6`.

Deleting it therefore breaks the screen and the screen backlight at **parse** time. The
block stays, with a comment that says what it is so the mistake cannot repeat. The wiring
card and the runbook amendment carry the same errata.

---

## 6. Two pre-existing warts this pack deliberately does **not** fix

Both are out of scope for `01a272d5` (no requirement id covers them), both are harmless
today, and both should get their own id if you want them cleaned:

1. **`[filament_switch_sensor filament_sensor]` appears twice** in `printer.cfg`
   (around line 259 and around line 448). Klipper's parser is lenient about duplicate
   sections, the two `switch_pin: PB2` values are identical, and the second copy lacks the
   runout gcode — so the merge is benign, but it is a trap for the next reader. The mainboard
   `PB2` here is *not* the toolhead's old `PB2` blower pin.
2. **Stale bisect comments** around `[adxl345]` still mention `extruder_mcu:PA4/PA5/PA6/PA7`.
   They are commented out, so they cannot break anything, but `PA4` is now the hotend-fan
   tach and `PA5` a blower — un-commenting them unchanged would collide. Left verbatim to
   keep the diff honest.
