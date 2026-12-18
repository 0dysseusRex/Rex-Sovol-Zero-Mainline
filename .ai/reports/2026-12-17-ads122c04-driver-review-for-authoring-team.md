# ADS122C04 Klipper driver — independent review findings

**For:** the authoring team of `0dysseusRex/klipper-ADS122C04`
**Branch reviewed:** `feature/ads122c04-driver` @ `b277340` (driver work = `ce07de4` + `78b0257`)
**Reviewed by:** Sovol Zero / Klipper integration team (static review: full source read, AST analysis, kconfiglib parse, git base/drift forensics). **No execution on MCU or against a real ADS122C04 yet** — planned, gated on the fixes below.
**Method note:** every claim cites file:line or a reproducible command. Corrections welcome.

---

## Verdict

The architecture is **right and well-chosen**: MCU-side C streamer modeled on `ads1220`, correct `BulkSensorAdc` shape, minimal 2-line registry diffs, correct GPLv3, based on `v0.14.0` with **zero host-API drift** to our live `v0.14.0-7`.

But the driver **cannot run as committed**: two blocking host-side defects and one blocking build-system defect. None is deep; all are quick fixes.

---

## 1. Blocking

### B1 — every register access targets register 0
`klippy/extras/ads122c04.py:26` — `WREG_MASK = 0xE0`.

The mask is ANDed with `reg << 2` in both `_write_reg` and `_read_reg` (with `RREG_SHIFT = 2`). For registers 0–3 the register-field bits fall entirely outside `0xE0` after the shift, so the ANDed field is always `0` ⇒ **every RREG/WREG addresses register 0**. Observable failure: `_setup_chip()`'s read-back verification fails on register 1 (`Failed to set ADS122C04 register …`) — chip configuration never completes.

**Fix:** the mask must cover the register-select field as written on the wire (e.g. `0x0C`) — re-derive from the datasheet command-byte layout rather than copying ours; note both the RREG and WREG opcodes use the same shifted field, so one mask constant serving both is easy to get wrong again.

### B2 — `AttributeError` on the first measurement
`klippy/extras/ads122c04.py:229` — `self._burnout_check_pending = self.bcs`.

`self.bcs` is never assigned anywhere in the class (the real attribute is `self.burnout_current_sources`). Confirmed by AST: it is the only *used-but-never-assigned* `self` attribute in the class. Every call path that reaches `_start_measurements()` — first `LOAD_CELL`, `CALIBRATE`, `TARE`, any probe — raises `AttributeError`.

**Fix:** reference the correct attribute (and it would be worth asserting `burnout_check` state consistency while you're in there, since `_burnout_check_pending` gates the post-setup burnout measurement).

### B3 — `src/Kconfig` does not parse
Three line-continuations in the driver's Kconfig additions use `\\` (double backslash) instead of `\`, breaking kconfiglib parsing **for the whole file** — proven by loading `src/Kconfig` with the fork's own `lib/kconfiglib`: `Kconfig error … unexpected '\\'`. The typos sit in the `WANT_ADC || … || WANT_ADS122C04` dependency chain and the `comment "Other features"` block. Without this, `make menuconfig` can't even offer `WANT_ADS122C04`.

**Secondary (non-blocking, but fragile):** `WANT_ADS122C04` relies on `WANT_I2C`'s default rather than `select WANT_I2C`. It happens to default `y` on our STM32G0B1 target (`HAVE_GPIO_I2C`), but an explicit `select` is safer and matches how other sensor symbols behave.

---

## 2. Correctness issues (non-blocking — please fix before any upstream PR)

1. **Internal temperature path is unfinished** (from `78b0257`): `_get_temp_mux_value()` returns `0x0D` but it is used as a **whole register-0 value** — decoding as mux `AIN0–AIN1` / gain 64 / bypass 1, not the temperature mux at all. And `_read_internal_temp_sample()` runs a `time.sleep` loop (up to 0.5 s) **inside the batch-processing callback** while the MCU reader is still polling `RDATA` on the same bus. `use_internal_temp` defaults off — we're leaving it off — but the path shouldn't ship broken-or-hanging.
2. **C task ignores `i2c_dev_read()` return value** (`src/sensor_ads122c04.c`): a NACK or failed read is captured as a *sample* rather than raised as an error. The ads1220 template handles the failure path; ours silently swallows it.
3. **`conversion_mode` is inert:** `START_CMD == START_SYNC_CMD == 0x08` (comment says "alias on ADS122C04") and reg1's CM bit is hard-coded 1 ⇒ always continuous. Either honor the option (the chip does have a distinct sync start — re-check the datasheet) or drop the option; a dead config knob is worse than none.
4. **`sample_rate: 90` is ambiguous** — `90` appears in both the normal and turbo tables and the code checks turbo via `str(sps)` membership first, so 90 is always encoded as *turbo* 90, never normal 90. Minor, but the tables should be mutually exclusive or the ambiguity documented.
5. **`DECL_ENUMERATION "ads122c04_error:"`** has a stray trailing colon inside the enumeration name. Internally consistent, so harmless — but it will draw a comment upstream.

---

## 3. Docs diverge from the code (`docs/Config_Reference.md:5414-5465`)

The fork's documentation block is wrong in several places; **the code is the contract** and users will hit the code. To align:

| Docs say | Code reality |
|---|---|
| A standalone `[ads122c04]` section | Options live **in the `[load_cell]` section** (`load_cell.py` passes its config object straight to `sensor_class(config)`, exactly like `ads1220`). A `[ads122c04]` section = unused-section config error. |
| `data_ready_pin` optional | **Required** — `config.get('data_ready_pin')`, no default. 3-wire minimum (SCL/SDA/DRDY + power). |
| `vref` float (e.g. `3.300000`) | **Choice**: `internal` / `external` / `avdd` / `external_0`. Ratiometric = `vref: external`. |
| `burnout_current_sources` default `True` | Default **`False`**. |
| IDAC values incl. `5, 20, 200` | Code choices: `none,10,50,100,250,500,1000,1500` µA. |
| Sample-rate tables `40..4000` / `80..2400` | Code sets: normal `20,45,90,175,330,600,1000`, turbo `40,90,180,350,660,1200,2000` (default `660` turbo). |
| — | The new block also lacks a heading and has an unbalanced code fence (broken rendering at :5414). |

**Also worth documenting (integration facts we had to derive):** all pins must be `<mcu>:`-prefixed when the sensor is not on the main MCU (`i2c_mcu:` + `extruder_mcu:PA7/PA6/PD0` on our toolboard — bare pin names bind to `mcu` and the same-MCU check then rejects `data_ready_pin`); `i2c_speed` minimum 100000; default address `0x40` (range 0x40–0x4F).

---

## 4. Base / drift (good news, for your PR planning)

- Branch base is `c9559fa0` = **`v0.14.0` release**.
- Our live klipper is `v0.14.0-7-ge6c3e65f`; none of the 7 intervening commits touch `load_cell.py`, `load_cell_probe.py`, `bulk_sensor.py`, `bus.py`, `ads1220.py`, or the I²C sources ⇒ **cherry-picking `ce07de4`+`78b0257` applies cleanly onto our tree**.
- Between `v0.14.0` and current upstream master (`9ef7a5b`) those interface files *also* didn't change ⇒ your rebase risk is low.
- Heads-up on branch shape: `b277340` is a **merge** of the driver commits into an upstream-master snapshot; the merge took the driver files verbatim from `78b0257`. Consumers (us included) will take the **two driver commits only** — the merge head drags 17 unrelated upstream commits — which works, but a PR should be rebased to the two clean commits anyway.

## 5. License / attribution

Both new files carry the `ads1220` header copied verbatim — `Copyright (C) 2024 Gareth Farrington <gareth@waves.ky>` — on substantially rewritten C04 code, all GPLv3. **No MIT/Adafruit-licensed code appears anywhere in the branch** (register-map values are facts, not expression), so there is no license conflict. Under GPLv3 the verbatim header is legal, but for a mainline PR you'll want either a `Based on ads1220.py by Gareth Farrington (C) 2024` line or your own copyright; upstream reviewers notice mis-attribution instantly.

## 6. What we verify on our side once fixes land (heads-up)

Bench plan already written (runbook §11): G0B1 CAN toolboard rebuild with `WANT_ADS122C04`, 330 SPS normal-set against a real 6432 module + load cell, soft-I²C 100k-vs-400k stability while steps stream, DRDY poll/missed-edge behavior, then `[load_cell_probe]` taps. If your fixes introduce anything beyond B1–B3, our gate will likely find it — happy to report back with data.

## 7. Questions for you

1. Has any version of this driver ever run against real hardware, or is `78b0257` purely static work? (Changes how much we trust the untested paths, esp. trigger_analog.)
2. Will fixes go to the same branch (we'll pin to the fixed commit), or directly into a PR to `Klipper3d/klipper` (we'd then build from the PR head)?
3. Do you want our defect list as GitHub issue text? (We can format B1–B3 + §3 to paste.)

---
*Repro commands: `git diff 78b0257 b277340 -- klippy/extras/ads122c04.py src/sensor_ads122c04.c` (empty); kconfiglib load of `src/Kconfig` via `lib/kconfiglib`; AST walk for used-never-assigned self attrs (flags `self.bcs`).*
*Full integration context for us: internal handoff 030 §0.33 / 031.*
