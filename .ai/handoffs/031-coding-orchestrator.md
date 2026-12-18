# Handoff 031 — Coding → Orchestrator

| | |
|---|---|
| **Task** | Order `01a2879d` — ADS122C04 driver **adoption review**: `0dysseusRex/klipper-ADS122C04` `feature/ads122c04-driver` (external team completed it per `D-20261209l`) + align our docs |
| **From / To** | Coding (`01a223bf-f44c-7ec0-a439-e27cea726bdc`) → Orchestrator (`01a1c1e6-9d22-7670-a593-2f861900ed53`) |
| **Result** | **DONE** — review written (030 `§0.33`), `§0.31` bannered SUPERSEDED, runbook §11 / repin-map §4 / `loadcell-c04.cfg.draft` aligned, memory updated |
| **Commit** | `8c8cd55` (local only, **not pushed**); this handoff is the follow-up docs commit |
| **Verified pack** | **byte-frozen**: `tools/verify_proposed.py` exit `0`; `printer.cfg.proposed` sha256 `4E3EC67DACDBCF50A8344C6553C8A22D3D1BA4B6C1E82CAEB077B14CC7C1B67F` unchanged |
| **Gate** | No CB1/printer access, no flash, no push; read-only scratch clone `.tmp/ads122c04-driver` (never staged) |

## Summary (what the operator needs to know)

**One summary line:** the externally built ADS122C04 driver is a full Klipper fork with a clean 2-line registry and zero
host drift from our `v0.14.0-7`, **but it is MCU-side C — the EBB36 must be rebuilt + flashed — and it cannot run as
committed: two blocking defects + a broken `src/Kconfig` must be fixed first**; the driver also makes the data-ready
wire **mandatory (`DRDY` → `PD0`)**.

### Findings (full detail in 030 `§0.33`)

1. **Repo shape** — full fork, not a patch repo. Branch `feature/ads122c04-driver` @ `b277340` = two driver commits
   (`ce07de4` "Add ADS122C04 24-bit ADC load cell driver", `78b0257` "Enhance … burnout/temp/continuous mode") merged
   with upstream master `9ef7a5b`. Base `c9559fa0` = `v0.14.0` release commit. Driver files: `klippy/extras/ads122c04.py`
   (new 385 L), `src/sensor_ads122c04.c` (new 208 L), `src/Kconfig`, `src/Makefile`, `load_cell.py` (+2),
   `load_cell_probe.py` (+2), `docs/Config_Reference.md`.
2. **Config surface (code is the contract)** — options live in the **`[load_cell]`** section (NOT a separate
   `[ads122c04]` section the fork's docs show); `sensor_type: ads122c04`; `i2c_mcu`, `i2c_address` (0x40–0x4F),
   `i2c_speed` (≥100000), `i2c_software_scl_pin`/`i2c_software_sda_pin` (or hardware `i2c_bus`); `input_mux`
   (default `AIN0_AIN1`), `gain` (1..128, default 128), `sample_rate` (normal 20/45/90/175/330/600/1000 + turbo
   40/90/180/350/660/1200/2000, default 660), `vref` **choice** internal/external/avdd (default internal — NOT a float),
   `pga_bypass`, `burnout_current_sources` (False), `use_internal_temp` (False), `conversion_mode` (inert),
   `idac_current`/`idac_1_pin`/`idac_2_pin`. **`data_ready_pin` is REQUIRED** (`config.get`, no default) — the 2-pin vs
   3-pin question is settled to **3-pin (DRDY)**. Pin namespace: bare names resolve to mainboard `mcu` → **every pin
   must be `extruder_mcu:…`** (`i2c_mcu: extruder_mcu`, `extruder_mcu:PA7`, `extruder_mcu:PA6`, `extruder_mcu:PD0`).
3. **MCU-C vs poll** — **MCU-side C is required** (`src/sensor_ads122c04.c`: timer polls DRDY, task reads 4-byte RDATA
   over I²C; commands `config_ads122c04`, `query_ads122c04`, `query_ads122c04_status`,
   `ads122c04_attach_trigger_analog` [under `CONFIG_WANT_TRIGGER_ANALOG`]). **Our current stock EBB36 CAN image cannot
   host it** → custom rebuild + reflash via `flash_can.py -u cd2e6e579199` **is required before the loadcell window**.
   Exact G0B1/CAN steps are in 030 `§0.33.3` / runbook §11.2.6: separate checkout of the fork branch → **fix 3 `\\`
   Kconfig continuation typos** → copy recorded `.config` (STM32G0B1 / 8 KiB Katapult @0x08020000 / 8 MHz crystal / CAN
   1 Mbit) → `make menuconfig`, enable `Support for ADS122C04 24-bit ADC load cell` (`WANT_ADS122C04`) → `make` →
   `flash_can.py -u cd2e6e579199 -f <fork>/out/klipper.bin` → **full klipper service restart** (not FIRMWARE_RESTART).
   Proof = `Loaded MCU 'extruder_mcu' N commands` delta.
4. **Conformance** — registry diff minimal and clean; **330 SPS path exists** (normal set) and matches our tuning
   block; GPLv3 on both files, no MIT/Adafruit code → no license conflict (copied `ads1220` copyright header on a
   rewritten file = nit only). **Blocking defects in `b277340`:** `ads122c04.py:26 WREG_MASK = 0xE0` (ANDed with
   `reg << 2` ⇒ every RREG/WREG hits register 0, `_setup_chip` read-back fails on reg 1) and `ads122c04.py:229
   self._burnout_check_pending = self.bcs` (`bcs` undefined ⇒ AttributeError on every measurement start; confirmed by
   AST check). Also: 3 `\\` Kconfig typos, unfinished internal-temp path (`0x0D` mux, `time.sleep` in batch callback),
   ignored `i2c_dev_read()` return, inert `conversion_mode`, stray colon in the enum name, and several wrong doc lines
   (documented in `§0.33.4`).
5. **Drift risks** — zero host-API drift: our live CB1 is `v0.14.0-7-ge6c3e65f` (7 commits, none driver-related) and
   upstream `v0.14.0..9ef7a5b` changed none of `load_cell.py`, `load_cell_probe.py`, `bulk_sensor.py`, `bus.py`,
   `ads1220.py`, `src/Kconfig`, `src/Makefile`, `src/i2ccmds.c`, `src/i2c_software.c`. Do **not** merge `b277340`'s
   tree (drags 17 unrelated upstream commits incl. `probe_accuracy.py`); cherry-pick the two driver commits + 2-file
   copy.

### Docs aligned (Part 2)

* `030-coding-orchestrator.md` — `§0.31` headed with a **SUPERSEDED BY §0.33** banner (body kept verbatim); new
  **`§0.33`** adoption report (repo shape, config table, architecture/rebuild, conformance/defects, plan changes,
  remaining UNKNOWNs).
* `runbooks/ebb36-gen2-migration-window.md` — header rows, §11 status, §11.1 table, **§11.2.0** (adoption steps replace
  the build-from-scratch plan), **§11.2.2** (5 wires: 4+DRDY; DRDY → `extruder_mcu:PD0` required; `extruder_mcu:`
  namespace), §11.2.4 (`vref: external` spelling), **§11.2.6** (rebuild+flash of the adopted driver), §11.2.7 (config
  spelling), §11.4 risks, §11.5 claims, Phase-4 wiring row.
* `runbooks/ebb36-can-repin-map.md` — §4 title/status, §4.1 table (`extruder_mcu:` prefix, DRDY → `PD0` required from
  `JP2`), §4.2 firmware bullet, §4.3 note, §5 freed-pin rows (`PD0` re-consumed; `PB5`/`PA2` stay free).
* `runbooks/ebb36-can-config/loadcell-c04.cfg.draft` — **rewritten** to the driver's real option names/defaults and the
  `extruder_mcu:` namespace; DO-NOT-APPLY banner kept and expanded (host missing + firmware missing + two defects);
  Plimsoll→C04 mapping table and "how this becomes live" updated.
* Memory (outside repo): new `klipper-ads122c04-driver.md` card, `MEMORY.md` index line, pointer added to
  `sovol-zero-loadcell-eeb36-migration.md`.

## Requirement Coverage

| id | what changed | files | test/result |
|---|---|---|---|
| `01a2879d` Part 1 (examine) | repo shape, config surface, MCU-C architecture, conformance, license, drift — written as `§0.33.1`–`§0.33.4` | `.ai/handoffs/030-coding-orchestrator.md`; memory cards | static review of `.tmp/ads122c04-driver` clone: `py -3 .tmp/ast_check.py …/ads122c04.py` → `bcs` used-not-assigned; `kconfiglib.Kconfig('src/Kconfig')` → fails on `\\`; `py_compile` passes |
| `01a2879d` Part 2 (align docs) | runbook §11 rewritten to adoption + required-DRDY; map §4/§5 rows; draft rewritten; `§0.33` added; `§0.31` bannered; memory + `MEMORY.md` index line | `.ai/runbooks/ebb36-gen2-migration-window.md`, `.ai/runbooks/ebb36-can-repin-map.md`, `.ai/runbooks/ebb36-can-config/loadcell-c04.cfg.draft`, `.ai/handoffs/030-coding-orchestrator.md`, memory | `py -3 .ai/runbooks/ebb36-can-config/tools/verify_proposed.py` → exit `0`, `printer.cfg.proposed` sha256 `4E3EC67D…C7C1B67F` unchanged; `git diff --stat` only the 5 docs |

## Tests Run

* `py -3 .ai/runbooks/ebb36-can-config/tools/verify_proposed.py` → exit `0`; `Get-FileHash … printer.cfg.proposed`
  `4E3EC67DACDBCF50A8344C6553C8A22D3D1BA4B6C1E82CAEB077B14CC7C1B67F` (unchanged, before and after edits).
* Kconfig parse proof on the fork clone: `kconfiglib.Kconfig('src/Kconfig')` → syntax error on `\\`.
* AST attribute check + `py_compile` on `klippy/extras/ads122c04.py` → `bcs` is the only used-but-never-assigned
  `self` attribute; syntax OK.
* `git log` / `git show --stat` on the fork clone for repo shape; API compare for base/version drift.

## Residual Risk

* Both driver defects are **static findings** — nothing from the fork has been compiled or run on hardware. They may not
  be the only runtime faults.
* Hardware-only unknowns: 330 SPS at 100 kHz soft I²C on a 64 MHz G0B1 also streaming steps; 100k vs 400k stability;
  DRDY poll cadence / missed-edge accounting; the module's JP2 `DRDY` pad pinout and the 5 V bus margin; whether the
  operator wants the two fixes upstreamed. Listed in `§0.33.6` / runbook §11.4.
* The fork's own `docs/Config_Reference.md` remains wrong (not our file); our adopters must use the code/our docs.

## Question for human

None — the ids are implemented and the tests are recorded.

**Requested next agent:** orchestrator (review + operator gate for the adoption/fix window: no hardware touched).
