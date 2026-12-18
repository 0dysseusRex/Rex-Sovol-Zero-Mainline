# Handoff 037 — Order 6: ADS122C04 toolhead load-cell TEST macros (build + static validation only)

## From

Coding

## To

Orchestrator

## Requirement ids

Order 6 (task `01a242ae`), re-based 2026-12-18 by operator order ("Re-base order 6"); `D-20261209h` (Adafruit
6432 / ADS122C04 sensor, toolhead-mounted), `D-20261209l` (Sequence B, context only), `D-20261209n` (fix
ownership = authoring team, we write no driver code), `D-20261218c` (Cartographer V4 CAN firmware, uuid
still unconfirmed), `D-20261218f` (re-verify report handed to authoring team), `D-20261218j` (push gate
reopened — NOT used: no push in this task).

## Summary

Wrote ONE new separate config, `config/toolhead_loadcell_c04_test.cfg` (345 lines, 19,684 B, CRLF), holding
the `[load_cell c04]` section and THREE test macros, built against the driver option surface at
`0dysseusRex/klipper-ADS122C04` branch `feature/ads122c04-driver` head
`392a1ec61a0bc3a96aa4c822571f30a96a98e332`:

| Macro | What it wraps | Shape |
|---|---|---|
| `TOOLHEAD_LC_TAP` | finger-tap: `COUNT` x `LOAD_CELL_READ LOAD_CELL=c04` (~1 s each, prints `x.xg (yy.y%)`, `---.-g` before calibration; percent still moves) | `[COUNT=5] [INTERVAL_MS=0]`, no motion, no homing; header prints `is_calibrated`, `counts_per_gram`, `reference_tare_counts`, `tare_counts`, `sample_rate`, `errors`, `overflows`, plus the buffered `force_g/min/max` when the status has them. Raises a clear error when no `[load_cell]` object is loaded. |
| `TOOLHEAD_LC_BED_TAP` | bed-tap consistency check over the EXISTING probe path: Cartographer scanner `PROBE_ACCURACY` (scanner.py:2214) at the current XY | `[SAMPLES=10] [SKIP=0] [HOME=0] [PROBE_SPEED=] [LIFT_SPEED=] [SAMPLE_RETRACT_DIST=] [ALLOW_FAULTY_COORDINATE=]`; forwards only the options passed; `HOME=0` requires `xyz` homed (clear error naming `homed_axes`), `HOME=1` emits `G28` first. Changes no probe/mesh option. |
| `TOOLHEAD_LC_BED_MESH` | bed-mesh: the existing PRINT_START flow (`Macro.cfg:266-269` in the 2026-12-13 live pull: `STOP_CAMERA`, `BED_MESH_CLEAR`, `BED_MESH_CALIBRATE`, `START_CAMERA`) | `[HOME=0] [CAMERA=1] [CLEAR=1] [PROFILE=] [MESH_MIN=] [MESH_MAX=] [PROBE_COUNT=] [ADAPTIVE=] [ADAPTIVE_MARGIN=] [PROBE_SPEED=] [SPEED=] [RUNS=] [CLUSTER_SIZE=]`; bare call is `BED_MESH_CALIBRATE` exactly as PRINT_START calls it; camera lines only when `'gcode_macro STOP_CAMERA'`/`'gcode_macro START_CAMERA'` exist; same homing guard / `HOME=1` -> `G28` first. |

**Parked, not enabled anywhere.** The include line was added to the repo-side `config/printer.cfg` as a
COMMENTED line (after `[include line_purge.cfg]`, line 26):

```
# [include toolhead_loadcell_c04_test.cfg]  # ADS122C04 toolhead load-cell test macros - PARKED, see file header
```

Nothing was uploaded to the CB1, nothing was enabled on any printer, no driver code was written, no motion or
probing was run. Reason: the driver at `392a1ec` is still broken (B1 `WREG_MASK = 0xE0`
`ads122c04.py:25`; B2 `self.bcs` `ads122c04.py:229`; B3 `src/Kconfig:195, 289, 293`) and the CB1's stock
Klipper (v0.14.0-7-ge6c3e65f) has no `ads122c04` sensor class / the EBB36 has no `WANT_ADS122C04` firmware,
so an active include halts klippy at parse (`Option 'sensor_type' in section 'load_cell c04' ...`).

**Ground truth used (verified, not assumed):**
- Driver option surface re-read at `392a1ec` (blob: `klippy/extras/ads122c04.py`, `klippy/extras/load_cell.py`,
  `klippy/extras/bus.py`, `src/Kconfig`; docs in `docs/Config_Reference.md`, not used as truth).
- `[load_cell c04]` block = **verbatim copy** of `.ai/runbooks/ebb36-can-config/loadcell-c04.cfg.draft`
  lines 66-157 (checked byte-for-byte by the validator); pin surface unchanged: sensor `ads122c04`,
  `i2c_mcu: extruder_mcu`, soft I2C `PA7`/`PA6`, `i2c_address: 64` (0x40), `i2c_speed: 100000`,
  `data_ready_pin: extruder_mcu:PD0`, `input_mux: AIN0_AIN1`, `gain: 128`, `sample_rate: 330`,
  `vref: internal`; all optional/renamed options commented as in the draft. No third variant.
- Probe reality re-derived from the live config pull `.ai/runbooks/ebb36-can-config/pull-20261213-213529/`:
  `[mcu scanner]` + `[scanner]` in `cartographer.cfg`, `[bed_mesh]` in `cartographer.cfg`; the Cartographer
  plugin registers the `probe` object itself (`scanner.py:3883 add_object("probe")`) and REPLACES
  `BED_MESH_CALIBRATE` (`scanner.py:3231 register_command`), regenerated from the `scanner.py` v1.2.5 copy
  (`.tmp/carto_src/scanner.py`). The toolhead load cell is NOT a Z probe (`[load_cell_probe]` not configured,
  must not be).

**Reconciliation with the old docs:** the `[load_cell c04]` section carries the same option names/values as the
draft (validated), so the old Plimsoll block's shape (`[load_cell plimsoll]` + `probe_pressure.cfg`'s
`BED_LOADCELL_Z_OFFSET`) is not reused.

**UPSTREAM CHANGE SEEN DURING VALIDATION (needs lead attention, not acted on):** while validating, the clone
`.tmp/ads122c04-driver` and `git ls-remote origin refs/heads/feature/ads122c04-driver` show the branch head
has moved past `392a1ec` to **`48a349175e66078d1711e5f22d101f5fecfca63c`** ("Fix ADS122C04 driver:
B1/WREG_MASK, B2/burnout, C/i2c_err, E1/temp_sensor, E2/single_shot, B3/Kconfig", 2026-12-18 15:50:09
-0700), touching `klippy/extras/ads122c04.py` (803 lines), `src/sensor_ads122c04.c` (435),
`src/Kconfig` (9), `docs/Config_Reference.md` (11836). I did NOT review it (out of scope: this task is
build-only against 392a1ec). The ACTIVE options in the new cfg are unchanged at `48a3491`, but
`use_internal_temp` was renamed to `temperature_sensor` with two new options (`temperature_sample_rate`,
`temperature_conversions`). The cfg header now records this note. A re-verify of `48a3491` is the natural
next step before any uncomment/build/flash; do NOT assume B1-B3 are fixed.

**`Live Printer/` snapshot:** NOT modified. It is a read-only snapshot of the LIVE CB1 config (last refresh
2026-12-07, already pre-CAN) and the live config was not touched by this task (no CB1 contact allowed).
The "backup" half of the convention was done: `config/printer.cfg.bak` (gitignored by `*.bak`) equals
`HEAD:config/printer.cfg` (eol-normalised). Refreshing `Live Printer/` is due after the Sequence-B upload,
not now.

## Files read

- `.ai/AGENT_CONTRACT.md`, `.ai/DECISIONS.md` (D-20261209h/l/n, D-20261218c/f/j), `.ai/PROJECT_SPEC.md`,
  `.ai/TEST_PLAN.md`, `.ai/handoffs/036-coding-orchestrator.md`, `.ai/IMPLEMENTATION_REPORT.md` tail.
- `.ai/runbooks/ebb36-can-config/loadcell-c04.cfg.draft` (full, 264 lines),
  `.ai/runbooks/ebb36-can-repin-map.md` (§4), `.ai/runbooks/ebb36-can-config/printer.cfg.proposed` (read-only;
  sections/includes), `.ai/runbooks/ebb36-can-config/cartographer.cfg.proposed`.
- Live pull `.ai/runbooks/ebb36-can-config/pull-20261213-213529/`: `printer.cfg` (section list, includes),
  `cartographer.cfg` (full: `[mcu scanner]`, `[scanner]`, `[bed_mesh]`), `Macro.cfg` (PRINT_START/G28/mesh
  lines 196-300, CALL/PROBE calls), `probe_pressure.cfg` (old Plimsoll-era bed load cell, not reused).
- `config/printer.cfg` (repo-side merge template), `config/chamber_macros.cfg` (style), `config/camera_macros.cfg`
  (existence of `STOP_CAMERA`/`START_CAMERA`), `Live Printer/README.txt`, `Live Printer/manifest.tsv`,
  `Live Printer/config/camera_macros.cfg`, `.gitignore`.
- `.tmp/load_cell_snip.txt` (392a1ec `load_cell.py`: command helper `LOAD_CELL_READ`/`_DIAGNOSTIC`/`_TARE`,
  `LoadCell.get_status`, `_force_g`, `load_config` sensor registry, options `counts_per_gram`,
  `reference_tare_counts`, `sensor_orientation`), `.tmp/ads122c04_snip.txt` (392a1ec `ads122c04.py`
  `get_status` keys `errors/overflows/sample_rate` + optional `burnout_check`/`temperature`, option sets).
- `.tmp/ads122c04-driver` (at `392a1ec` via `git show`; now local HEAD `48a3491`): `klippy/extras/gcode_macro.py`
  (GetStatusWrapper `__contains__`/`__getitem__` deepcopy; `create_template_context`; `ast.literal_eval`
  variables; `_action_respond_info` returns `""`; `_action_raise_error`), `klippy/gcode.py`
  (`register_mux_command` fails without `LOAD_CELL=` when only `[load_cell c04]` is registered),
  `klippy/extras/load_cell.py`, `klippy/extras/ads122c04.py`, `klippy/extras/bus.py`, `src/Kconfig`,
  `klippy/klippy.py`/`klippy.py` `load_object`.
- `.tmp/carto_src/scanner.py` (Cartographer v1.2.5: `register_command` list 330-380, `add_object("probe")`
  3883 `ScannerWrapper`/`_ProbeStatus` at 2887-2975 giving `name` + `last_z_result`, scanner `get_status`
  2024-2060, `PROBE_ACCURACY` 2214-2295 params, `BED_MESH_CALIBRATE` 3231 + `_sample_mesh` + `calibrate`
  3360-3520, `_apply_mesh` 3760-3835).
- `tests/test_chamber_macros.py`, `tests/test_line_purge.py` (existing test layout), `config/*.cfg` naming.

## Files written

- `config/toolhead_loadcell_c04_test.cfg` — NEW (345 CRLF lines, 19,684 B, sha256
  `c414d21a70b7212fc411abcc81d03138c7a029c8decea2cd700a79c1d72d4177`): header + parked/include-gate block +
  `[load_cell c04]` (verbatim draft lines 66-157) + `TOOLHEAD_LC_TAP` + `TOOLHEAD_LC_BED_TAP` +
  `TOOLHEAD_LC_BED_MESH`.
- `config/printer.cfg` — +1 commented include line only (after `[include line_purge.cfg]`); diff vs HEAD
  `1 insertion / 0 deletions` (eol-normalised, `core.autocrlf=true` stores LF).
- `config/printer.cfg.bak` — pre-edit backup (gitignored by `*.bak`), sha256
  `d1213d81b62d0734e465c28d29c195ae7b523fa5fe884a776ef2784ea3d7725b` = HEAD blob eol-normalised.
- `.tmp/validate_037_lc_cfg.py`, `.tmp/add_upstream_note.py`, `.tmp/head_printer.cfg` (scratch, untracked).
- `.ai/handoffs/037-coding-orchestrator.md` (this file).
- `.ai/IMPLEMENTATION_REPORT.md` — appended Order 6 block.

Not touched: `.ai/runbooks/ebb36-can-config/printer.cfg.proposed` (sha verified), `loadcell-c04.cfg.draft`,
runbook/map, `Live Printer/`, `tests/`, any driver source, any other `.ai/` file (note: `.ai/DECISIONS.md`
and `.ai/PROJECT_STATUS.md` show as modified in `git status` from another writer — not staged by me).

## Commands run and results

**Validations that RAN (all local, WSL Ubuntu-25.10 python3 + PowerShell; no hardware):**

1. `wsl -d Ubuntu-25.10 -e python3 .tmp/validate_037_lc_cfg.py` → **TOTAL 61 checks, 0 failed**. Checks:
   - klipper-like config parse of the new cfg (own-line comments only, `:`/`=` separator, indentation =
     continuation, duplicate option/section = error): 4 sections exactly (`load_cell c04`,
     `gcode_macro TOOLHEAD_LC_TAP`, `BED_TAP`, `BED_MESH`); no `[ads122c04]`, no unsuffixed `[load_cell]`,
     no `[respond]`; no inline comments in option values.
   - `[load_cell c04]` active option map AND order identical to `loadcell-c04.cfg.draft`; block text is
     verbatim draft lines 66-157 (normalised line endings).
   - option names all consumed by driver head `392a1ec` (`git show` of `ads122c04.py`, `load_cell.py`,
     `bus.py` -> `config.get*` keys, 11 options checked against 25 source keys; `data_ready_pin` required and
     present).
   - parked-premise sanity: `392a1ec` still has `WREG_MASK = 0xE0`, `self.bcs`, 3 `\\` in `src/Kconfig`;
     `load_cell.py` registers `LOAD_CELL_READ` via `register_mux_command("LOAD_CELL_READ", "LOAD_CELL", ...)`.
   - jinja2 render of each macro with the real Klipper delimiters `{% %}` / `{ }`, `printer` as a
     GetStatusWrapper-equivalent (dict `__contains__`/`__getitem__` deepcopy, no `__getattr__`), variables
     via `ast.literal_eval`, `action_respond_info` returning `""`, `action_raise_error` raising:
     * TAP: no `load_cell` -> error "no [load_cell] object loaded..."; uncalibrated default -> exactly 5 x
       `LOAD_CELL_READ LOAD_CELL=c04`, header `calibrated=False`, no buffered-force line; calibrated +
       `COUNT=3 INTERVAL_MS=200` -> `[LOAD_CELL_READ LOAD_CELL=c04, G4 P200] * 3` and `force_g=12.5`;
       `COUNT=0` -> error.
     * BED_TAP: no `probe` -> error naming Cartographer; homed default -> exactly
       `PROBE_ACCURACY SAMPLES=10 SKIP=0`; header `probe=scanner last_z_result=None`; all six optional params
       -> `PROBE_ACCURACY SAMPLES=5 SKIP=1 PROBE_SPEED=5 LIFT_SPEED=10 SAMPLE_RETRACT_DIST=3
       ALLOW_FAULTY_COORDINATE=1`; `homed_axes='xy'` + `HOME=0` -> error naming `homed_axes='xy'` and
       `HOME=1`; `HOME=1` -> `G28` then `PROBE_ACCURACY`.
     * BED_MESH: no `bed_mesh` -> error; homed + camera macros present -> exactly `STOP_CAMERA`,
       `BED_MESH_CLEAR`, `BED_MESH_CALIBRATE`, `START_CAMERA`; camera macros absent -> camera lines skipped;
       `CAMERA=0 CLEAR=0` -> only `BED_MESH_CALIBRATE`; `HOME=1` + all 10 params -> `G28` first then
       `BED_MESH_CALIBRATE PROFILE=bench MESH_MIN=12,20 MESH_MAX=132,140 PROBE_COUNT=7 ADAPTIVE=1
       ADAPTIVE_MARGIN=2 PROBE_SPEED=100 SPEED=120 RUNS=1 CLUSTER_SIZE=5`; not homed -> error.
     * commands emitted by all three macros = {`LOAD_CELL_READ`, `PROBE_ACCURACY`, `BED_MESH_CALIBRATE`,
       `BED_MESH_CLEAR`, `STOP_CAMERA`, `START_CAMERA`, + `G28`/`G4` in HOME/G4 paths} — all existing live
       (repo/pull) or driver commands.
     * `printer.*` references inside templates = {`load_cell`, `probe`, `toolhead`} only, each guarded by
       the matching `'x' not in printer` membership test (`bed_mesh` is tested as a string key, not an
       attribute) or `gcode_macro STOP_CAMERA`/`START_CAMERA`,
       both existing macros); the `home == 0 and 'xyz' not in printer.toolhead.homed_axes` check is skipped
       when `HOME=1`.
   - include line: exactly one line in `config/printer.cfg` names the new cfg and it is commented
     (`# [include toolhead_loadcell_c04_test.cfg]`); no active include of it in any `config/*.cfg`;
     `config/printer.cfg.bak` == HEAD eol-normalised; `git diff --ignore-cr-at-eol --numstat` of
     `config/printer.cfg` = `1 0`.
   - `printer.cfg.proposed` sha256 = `4e3ec67dacdbcf50a8344c6553c8a22d3d1ba4b6c1e82caeb077b14cc7c1b67f`
     (matches frozen `4E3EC67D…`).
   - new cfg is CRLF and has no BOM.
2. `wsl -d Ubuntu-25.10 -e python3 -m unittest discover -s tests -v` → **Ran 36 tests, OK** (no regression in
   the existing macro tests; no existing test references the new cfg).
3. `(Get-FileHash .ai/runbooks/ebb36-can-config/printer.cfg.proposed -Algorithm SHA256)` →
   `4E3EC67DACDBCF50A8344C6553C8A22D3D1BA4B6C1E82CAEB077B14CC7C1B67F` (unchanged).
4. `git -C .tmp/ads122c04-driver ls-remote origin refs/heads/feature/ads122c04-driver` →
   `48a349175e66078d1711e5f22d101f5fecfca63c` (head moved; see Summary).
5. `git rev-list --left-right --count HEAD...origin/master` before commit: `224 19`.

**Checks that could NOT be run, and why (do not read the list above as a klipper parse):**
- **No live klippy/klippy config parse of the new cfg or of `config/printer.cfg`** — the CB1 is off-limits in
  this task (local only, no upload, no restart) and the driver is not installed on the CB1 anyway: stock
  Klipper has no `ads122c04` sensor class (`Option 'sensor_type' in section 'load_cell c04' ...`) and the
  EBB36 firmware has no `WANT_ADS122C04`. Running klippy locally is also impossible: the repo has no
  `klippy/` package (only `klipper/extras/probe_pressure.py`), the fork clone is not a runnable klippy
  environment, and `392a1ec` cannot reach `_start_measurements` (B1/B2/B3) even if it were.
- **No `[load_cell]` runtime check** (`LOAD_CELL_READ`, `LOAD_CELL_DIAGNOSTIC`, `LOAD_CELL_TARE`,
  `LOAD_CELL_CALIBRATE`, status keys `force_g`/`is_calibrated`/`errors`/`overflows`/`sample_rate`) — no
  hardware, no motion/probing allowed.
- **No hardware check of `PROBE_ACCURACY`/`BED_MESH_CALIBRATE`/`G28`/camera macros** — none may run; the
  parameter names come from the downloaded Cartographer `scanner.py` v1.2.5, not from the copy actually
  running on the CB1 (version unverified), and `STOP_CAMERA`/`START_CAMERA` existence is inferred from
  `config/camera_macros.cfg` + the `Live Printer` snapshot + `Macro.cfg` calls (the 2026-12-13 pull did not
  include `camera_macros.cfg`). Both are guarded/marked in the macros and listed as residual risk.
- **No check of klippy's exact `GetStatusWrapper`/jinja behavior on the device** — the validator
  re-implements the contract from `392a1ec:gcode_macro.py` (it is a faithful copy of that code's semantics,
  but it is not klippy itself).
- **No check that the driver at the new head `48a3491` still accepts the active option set** — it was only
  diffed by `git log`/`config.get*` grep (active keys identical; `use_internal_temp` renamed as noted).

## Cloud used

None.

## Blockers

1. `[load_cell c04]` stays parked until the authoring team's fix is re-verified and the driver is installed:
   B1/B2/B3 at `392a1ec`, and the branch head has since moved to `48a3491` (unreviewed; fixes claimed by
   commit subject). Do NOT uncomment the include or build/flash `48a3491` until a re-verify confirms B1-B3
   and the cherry-pick set on that head.
2. After a clean re-verify: install driver host files (runbook §11.2.6), rebuild + flash EBB36 with
   `WANT_ADS122C04`, full klipper restart, §11.3 bench gate; then (and only then) uncomment the include,
   reload klippy, and run `TOOLHEAD_LC_TAP` for the first live finger-tap test.
3. The `[load_cell c04]` block in the new cfg is a copy of `loadcell-c04.cfg.draft` lines 66-157; if the
   draft is edited later, re-copy (the validator asserts they are byte-identical).

## Requested next agent

Orchestrator (to decide whether to dispatch a re-verify of the new upstream head `48a3491` before any
driver build/flash; the Order 6 build itself is complete).

## Question for human

None.
