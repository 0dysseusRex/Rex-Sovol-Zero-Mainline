# ADS122C04 Klipper driver — re-verification of the fixes

**For:** the authoring team of `0dysseusRex/klipper-ADS122C04`
**Branch reviewed:** `feature/ads122c04-driver` @ `392a1ec61a0bc3a96aa4c822571f30a96a98e332` (remote head fetched 2026-12-18)
**Previous review:** `b277340` (2026-12-17)
**Reviewed by:** Sovol Zero / Klipper integration team (static review: source read, content comparison with line endings normalised, `kconfiglib` parse, git forensics at the exact commit). **No execution on MCU or against a real ADS122C04 yet.**
**Method note:** every claim cites file:line at `392a1ec` or a reproducible command. Corrections welcome.

---

## Verdict

**ISSUES FOUND — none of B1, B2 or B3 is fixed at `392a1ec`.** The branch head is the old code plus line-ending changes and documentation edits. The commit whose message claims all four fixes (`15d9d21`) contains **no content change**: against `b277340` with CR-at-EOL ignored its diff is empty for every driver file (it only rewrites the files to CRLF). Every failure in the 2026-12-17 review therefore still exists on the head.

| Commit | What it actually changes vs `b277340` |
|---|---|
| `15d9d21` "Fix ADS122C04 driver: B1/WREG_MASK,C/i2c_err,E1/temp_sensor,E2/single_shot" | **line endings only** — the three files rewritten LF→CRLF (6477+/6477-), zero content diff |
| `17ada6f` | `docs/Config_Reference.md` only — rewrites the ADS122C04 block |
| `392a1ec` | `docs/Config_Reference.md` only — closes a fence; leaves a merged fence at `:5473` |

```text
git rev-parse origin/feature/ads122c04-driver       # 392a1ec61a0bc3a96aa4c822571f30a96a98e332
git diff --ignore-cr-at-eol --stat b277340 15d9d21  # (empty)
git diff --stat b277340 15d9d21                     # 3 files, 6477 insertions / 6477 deletions (CR only)
```

---

## 1. Blocking defects — status at `392a1ec`

### B1 — every register access still targets register 0: **NOT FIXED**

`klippy/extras/ads122c04.py:24-25`

```python
RREG_SHIFT = 2
WREG_MASK = 0xE0
```

unchanged in `_read_reg` (`:265`) and `_write_reg` (`:273`):

```python
cmd = [RREG_CMD_START | ((reg << RREG_SHIFT) & WREG_MASK)]          # :265
cmd = [WREG_CMD_START | ((reg << RREG_SHIFT) & WREG_MASK), value]   # :273
```

With `RREG_SHIFT = 2`, register numbers 0–3 produce `0x00, 0x04, 0x08, 0x0C`; ANDing with `0xE0` is `0` in every case, so every RREG/WREG addresses register 0. Observable at `_setup_chip()` (`:276-292`): the write loop writes regs 0–3 into register 0 (the last write wins), then the read-back loop compares `written = reg_values[0]` against the value read from register 0 (the last register's value) and raises `command_error("Failed to set ADS122C04 register [0x0] …")` before any measurement is taken. There is no `RREG_MASK` in the file; the commit message's claimed "WREG_MASK 0xE0 -> 0xFC + RREG_MASK = 0xFC" is not in the tree (`WREG_MASK` is still `0xE0`, `RREG_SHIFT` is still `2`).

**Expected:** the mask covers only the register-select field as it sits in the command byte. In the ADS122C04 RREG/WREG command byte the register field is bits 3:2 (`rrh` / `wwh`) while the opcode bits 5:4 are already carried by `RREG_CMD_START = 0x20` / `WREG_CMD_START = 0x40`; the mask is therefore `0x0C` (one constant serving both is fine, but it must be `0x0C`, with `RREG_SHIFT = 2`). One-line check: `_read_reg(2)` must put `0x28` on the wire, `_write_reg(3, v)` must put `0x4C`.

### B2 — `AttributeError` on the first measurement: **NOT FIXED**

`klippy/extras/ads122c04.py:229` (inside `_start_measurements`, `:226`)

```python
self._burnout_check_pending = self.bcs
```

`self.bcs` occurs exactly once in the file (this line) and is never assigned; the attribute that exists is `self.burnout_current_sources` (`:83-84`). Re-running the used-but-never-assigned `self` attribute AST walk at `392a1ec` still flags `bcs` and nothing else. Every first-measurement path (`LOAD_CELL`, `CALIBRATE`, `TARE`, probe) raises `AttributeError` before `reset()`/`_setup_chip()` are reached.

**Expected:** `self._burnout_check_pending = self.burnout_current_sources` (or remove the flag if the post-setup check at `:294-297` is meant to be gated elsewhere) — plus a smoke path that reaches `_start_measurements()` without an exception.

### B3 — `src/Kconfig` still does not parse: **NOT FIXED**

`src/Kconfig:195`, `:289`, `:293` still end in `\\` instead of `\`:

```text
195:    depends on WANT_ADC || WANT_HX71X || WANT_CS1237 || WANT_ADS1220 || WANT_ADS122C04 \\
289:    depends on WANT_ADC || WANT_HX71X || WANT_CS1237 || WANT_ADS1220 || WANT_ADS122C04 \\
293:    depends on WANT_ADC || WANT_HX71X || WANT_CS1237 || WANT_ADS1220 || WANT_ADS122C04 \\
```

Loading `src/Kconfig` from `392a1ec` with the fork's own `lib/kconfiglib` (`kconfiglib.Kconfig("src/Kconfig")`, cwd/srctree at the repo root) still fails at the first one — the continuation at line 196 is not joined and the parser reports an unexpected `\` — so `make menuconfig`/kconfiglib cannot reach the `WANT_ADS122C04` symbol at `:283` at all. The new symbol also still lacks `select WANT_I2C` (it relies on `WANT_I2C`'s default `y` on our G0B1 target), and `select WANT_TRIGGER_ANALOG if WANT_SOS_FILTER` at `:286` is not the form the other bulk sensors use (the `WANT_TRIGGER_ANALOG` dependency chain at `:193-197` already defaults `y` once `WANT_ADS122C04` is in `NEED_SENSOR_BULK`).

**Expected:** single backslashes on the three continuation lines and a `kconfiglib.Kconfig("src/Kconfig")` parse in your pre-push check.

### Summary table

| Id | Defect | Fixed at `392a1ec`? |
|---|---|---|
| B1 | `WREG_MASK = 0xE0` → every register access hits reg 0 | **No** — `ads122c04.py:24-25`, `:265`, `:273` unchanged |
| B2 | `self.bcs` AttributeError in `_start_measurements` | **No** — `ads122c04.py:229` unchanged |
| B3 | three `\\` in `src/Kconfig` break Kconfig parse | **No** — `src/Kconfig:195`, `:289`, `:293` unchanged |

---

## 2. Other defects from the 2026-12-17 review — status at `392a1ec`

All still present in code (line numbers in the Python/C files are unchanged apart from line endings):

1. **Internal temperature path unfinished** — `_get_temp_mux_value()` (`ads122c04.py:308-310`) returns `0x0D` and `_write_reg(0x00, self._get_temp_mux_value())` (`:316`) writes it as the **whole register-0 value** (MUX = `AIN0–AIN1`, gain 64, PGA bypass on — not the temperature mux). `_read_internal_temp_sample()` (`:312-332`) still `time.sleep`s (`:321-322`) inside the batch callback (`_process_batch` → `_poll_temperature`, `:251-252`). `use_internal_temp` is still read at `:85-86`, while the docs edits removed the option from `docs/Config_Reference.md`.
2. **C task still ignores the `i2c_dev_read()` return value** — `src/sensor_ads122c04.c:99-100`; the buffer is consumed as sample data without checking the read status (the commit message claims "C/i2c_err" fixed — not in the tree; the C file is content-identical to `b277340` after CRLF normalisation).
3. **`conversion_mode` still inert** — `START_CMD = 0x08` and `START_SYNC_CMD = 0x08` (`ads122c04.py:18-19`) are the same command, so `start_conversions()` (`:299-303`) sends the same byte either way; reg 1's CM bit is hard-coded in `reg_values`, so the chip always runs continuous.
4. **`sample_rate: 90` ambiguity** — `ads122c04.py:60` `is_turbo = str(self.sps) in self.sps_turbo` is True for 90 because 90 is in both `sps_normal` (`:52-53`) and `sps_turbo` (`:54-55`), so normal 90 can never be selected.
5. **Stray colon in the enum name** — `DECL_ENUMERATION "ads122c04_error:"`; the host lookup at `ads122c04.py:174` uses the same string, so it is internally consistent and harmless.

---

## 3. Documentation changes at `17ada6f` / `392a1ec` (`docs/Config_Reference.md`)

Fixed: the ADS122C04 block now has a `#### ADS122C04` heading, uses `[load_cell]` as its section, has a balanced code fence, and documents `burnout_current_sources` with default `False`.

New regression: the opening fence of the next block at `docs/Config_Reference.md:5473` is ` ```[load_cell] ` (fence merged with the section header) — the ADS131M0x example now renders without its `[load_cell]` line.

Still wrong or missing against the code:

| Docs say (at `392a1ec`) | Code reality |
|---|---|
| `data_ready_pin` "Optional but recommended" (`:5459-5460`) | **Required** — `config.get('data_ready_pin')` (`:117`), then same-MCU check (`:122-125`) |
| `sample_rate` normal `40,90,180,350,660,1200,2000,4000`; turbo `80,180,360,700,1320,2400`; "Default is 660 (normal mode)" (`:5434-5437`) | normal `20,45,90,175,330,600,1000`; turbo `40,90,180,350,660,1200,2000`; default 660 is **turbo** (`:52-60`) |
| IDAC `none, 5, 10, 20, 50, 100, 200, 500, 1000, 1500` (`:5452-5454`) | `none, 10, 50, 100, 250, 500, 1000, 1500` (`:90-96`) |
| `input_mux` lists only the differential pairs and `AINx_AVSS` (`:5441-5444`) | also `AIN1_AIN0`, `AIN3_AIN2`, `AVDD_AVSS_4`, `AVDD_AVSS_2`, `AVDD_AVSS` (`:62-69`) |
| `use_internal_temp`, `conversion_mode` not documented (removed in `17ada6f`) | still accepted as options (`:85-88`) |
| `[load_cell]` + `sensor_type: ads122c04`; `i2c_speed` default 100000; `i2c_address` default 0x40, range 0x40–0x4F; `burnout_current_sources: False` | correct (`:107-113`, `:83-84`) |

---

## 4. Base / cherry-pick picture

- Branch base (`merge-base` with the base) is still `c9559fa0` (**v0.14.0**). Head is `392a1ec`.
- `b277340` is a **merge** whose second parent is upstream master `9ef7a5b`; that is 17 upstream commits after `c9559fa0`, 10 of them after our live `v0.14.0-7-ge6c3e65f`. Do **not** merge `b277340`; take the driver content commits only.
- Re-derived content set on head `392a1ec`: `ce07de4` + `78b0257` (the same two commits as the 2026-12-17 review — driver py/C, the 2-line registry additions in `load_cell.py` / `load_cell_probe.py`, `src/Makefile`, `src/Kconfig`, `docs/Config_Reference.md`). `15d9d21` contributes no content and should be skipped; `17ada6f` / `392a1ec` touch only `docs/Config_Reference.md` and can be skipped (and carry the fence regression). Once a real fix commit lands, add **that** commit to the list.
- From `15d9d21` on the repo stores the three files with CRLF; if your fix commit keeps CRLF, say so so we can normalise on cherry-pick.

---

## 5. What we need to close this

**Minimum change we would accept** (one commit on the same branch is enough):

1. `WREG_MASK = 0x0C` (or an equivalent correct register-field mask) used by both `_read_reg` and `_write_reg`; `_read_reg(2)` must emit `0x28`, `_write_reg(2, v)` must emit `0x48`.
2. `self._burnout_check_pending = self.burnout_current_sources` (or the line removed); `_start_measurements()` reachable without `AttributeError`.
3. Single `\` on `src/Kconfig:195, 289, 293`; `kconfiglib.Kconfig("src/Kconfig")` parses with `WANT_ADS122C04` present.
4. Please re-run your own smoke test after committing and check `git show --stat <commit>`: the `15d9d21` message claims all of the above but the tree is unchanged modulo line endings, so the edits look like they were lost before `git commit`.
5. Docs: the table in §3 (`data_ready_pin` required; sample-rate and IDAC lists; restore `use_internal_temp`/`conversion_mode` or delete the code; fix the ` ```[load_cell] ` fence at `:5473`).

The non-blocking items in §2 can ride with the same commit or follow later; we are not blocking on them. But we cannot build, flash or bench-test until 1–3 are actually present in a commit — our next step is blocked on a commit that changes the code.

---

## 6. Questions

1. Did you intend `15d9d21` to contain the code edits? The tree at `15d9d21` and at `392a1ec` is content-identical to `b277340` after normalising line endings. If you have a local commit with the edits, please push it.
2. Will the fix go to the same branch? We will pin to the new head once it changes code.

---
*Repro: `git fetch origin && git rev-parse origin/feature/ads122c04-driver`; `git diff --ignore-cr-at-eol --stat b277340 15d9d21` (empty); `git show 392a1ec:klippy/extras/ads122c04.py` lines 24-25, 229, 265, 273; `git show 392a1ec:src/Kconfig` lines 195, 289, 293; kconfiglib load of `src/Kconfig` from the repo root; AST walk for used-but-never-assigned `self` attributes (flags `bcs`).*
