# Handoff 036 — ADS122C04 driver re-verification (B1–B3) + cherry-pick re-derivation

## From

Coding

## To

Orchestrator

## Requirement ids

`D-20261209m` (adoption review verdict), `D-20261209n` (fix ownership = authoring team; we write no driver
code), `D-20261218f` (outcome protocol: ISSUES FOUND → paste-ready report for the authoring team, else
`VERDICT: CLEAN`), operator order 2026-12-18 (re-check `0dysseusRex/klipper-ADS122C04` branch
`feature/ads122c04-driver`).

## Summary

**VERDICT: ISSUES FOUND — none of B1, B2 or B3 is fixed at the current branch head
`392a1ec61a0bc3a96aa4c822571f30a96a98e332`** (remote head fetched 2026-12-18; previous review head
`b277340`). The loadcell driver still cannot be built (Kconfig does not parse), configured (every
register access hits reg 0) or run (AttributeError on first measurement), so the loadcell window
stays PARKED and no build/flash was done.

What changed on the branch since 2026-12-17 (all three commits dated 2026-12-18):

| Commit | Claim / change | Reality checked at the tree |
|---|---|---|
| `15d9d21` "Fix ADS122C04 driver: B1/WREG_MASK,C/i2c_err,E1/temp_sensor,E2/single_shot" | claims all four fixes | **line-ending-only**: all three files rewritten LF→CRLF (6477+/6477-); `git diff --ignore-cr-at-eol --stat b277340 15d9d21` is EMPTY — no content change |
| `17ada6f` | `docs/Config_Reference.md` only (ADS122C04 block rewrite) | docs-only |
| `392a1ec` | `docs/Config_Reference.md` only (fence closure) | docs-only; leaves merged fence ` ```[load_cell] ` at `docs/Config_Reference.md:5473` (ADS131M0x block loses its section line) |

Blocking defects at `392a1ec` (file:line cites, all verified on the checked-out head blob):

- **B1 NOT FIXED.** `ads122c04.py:24-25` still `RREG_SHIFT = 2`, `WREG_MASK = 0xE0`; `_read_reg`
  `:265` and `_write_reg` `:273` still `... | ((reg << RREG_SHIFT) & WREG_MASK)` → for regs 0–3 the
  register field is `0x00/0x04/0x08/0x0C`, AND `0xE0` = 0 → every access addresses reg 0; `_setup_chip`
  read-back fails on reg 0 (first compare). No `RREG_MASK` exists; the commit message's "0xFC" is absent.
  Minimum fix: mask `0x0C` (bits 3:2; opcode bits 5:4 already in `RREG_CMD_START=0x20`/`WREG_CMD_START=0x40`).
- **B2 NOT FIXED.** `ads122c04.py:229` still `self._burnout_check_pending = self.bcs` in
  `_start_measurements` (`:226`); `bcs` occurs once in the file and is never assigned (AST used-minus-assigned
  walk flags `bcs` only); the existing attribute is `self.burnout_current_sources` (`:83-84`).
- **B3 NOT FIXED.** `src/Kconfig:195`, `:289`, `:293` still end in `\\`; `kconfiglib.Kconfig("src/Kconfig")`
  from the repo root (with `<repo>/lib/kconfiglib`) still fails before reaching `WANT_ADS122C04` (`:283`);
  the symbol still has no `select WANT_I2C` and its `select WANT_TRIGGER_ANALOG if WANT_SOS_FILTER` (`:286`)
  is a no-op for a top-level `WANT_ADS122C04=y`.

Non-blocking defects from the 2026-12-17 review are also unchanged in content: `i2c_dev_read()` return still
ignored (`src/sensor_ads122c04.c:99-100`); internal-temp path still writes `0x0D` as the whole reg-0 value
(`ads122c04.py:308-316`) and `time.sleep`s in the batch callback (`:321-322`); `conversion_mode` still inert
(`START_CMD == START_SYNC_CMD == 0x08`, `:18-19`); `sample_rate: 90` still ambiguous (`:60`); stray colon in
the `ads122c04_error:` enum name (harmless, host matches at `:174`). Registry conformance (2-line additions in
`load_cell.py` / `load_cell_probe.py`), MCU-side C streamer architecture, GPLv3 headers, `data_ready_pin`
REQUIRED at `:117` (same-MCU check `:122-125`), PB5/PA2 still free — all unchanged.

Docs status at `392a1ec` (commit `17ada6f`/`392a1ec`): `#### ADS122C04` heading, `[load_cell]` section,
balanced fence and `burnout_current_sources` default False are now right — but docs still say
`data_ready_pin` "Optional but recommended" (`:5459-5460`) vs required in code (`:117`); sample-rate and IDAC
lists still differ from code (`:5434-5437`, `:5452-5454` vs `:52-60`, `:90-96`); `input_mux` doc list
incomplete (`:5441-5444` vs `:62-69`); `use_internal_temp`/`conversion_mode` were removed from the docs while
still accepted by the code (`:85-88`).

**Re-derived cherry-pick set on head `392a1ec`** (do NOT merge `b277340`; its second parent is upstream
master `9ef7a5b` = 17 upstream commits after `c9559fa0`/v0.14.0, 10 of them after our live
`v0.14.0-7-ge6c3e65f`): the content set is unchanged — **`ce07de4` + `78b0257`** only. `15d9d21` carries
no content (CRLF rewrite) → skip; `17ada6f`/`392a1ec` are `docs/Config_Reference.md`-only (and the latter
regresses a fence) → skip. When the authoring team lands a real fix commit, add **that** commit.

**Search gate re-check (§0.32.4, paid 2026-12-18, network OK):** GitHub issue/PR search
`repo:Klipper3d/klipper ads122c04` and `122c04` → 0; commit search `ads122c04 repo:Klipper3d/klipper` → 0;
mainline tree `klippy/extras/ads122c04.py` and `src/sensor_ads122c04.c` → HTTP 404; mainline
`klippy/extras/load_cell.py` has no `ads122c04` registry line; Sourcegraph `sensor_ads122c04 fork:yes` and
`ads122c04 repo:klipper` → 0 matches. **NOTHING-EXIST-CONFIRMED still holds** — the external fork branch
remains the only source of the driver.

**Outcome per `D-20261218f` = ISSUES FOUND.** Paste-ready report written for the authoring team:
`.ai/reports/2026-12-18-ads122c04-driver-reverify-for-authoring-team.md` (self-contained; no task numbers,
no `.ai/` paths, no D-ids, no handoff numbers; exact head sha, file:line cites, expected vs actual, severity,
minimum change, two questions: whether `15d9d21` was meant to carry the edits, and whether the fix goes to
the same branch). The report asks for one commit with (1) `WREG_MASK = 0x0C`, (2) `burnout_current_sources`
instead of `bcs`, (3) single `\` in `src/Kconfig:195/289/293`, (4) their own smoke test after commit
(`git show --stat`), (5) the docs table.

**Exact install sequence — NOT EXECUTABLE YET** (unchanged from §11.2.6 except that it is blocked on the
missing fix commit; recorded here so nothing drifts):

1. Separate full-clone checkout of the fork branch; do NOT copy into our tree; do NOT merge `b277340`.
2. Cherry-pick **`ce07de4` + `78b0257`** (plus the authoring team's real fix commit when it lands) onto the
   CB1's klipper `v0.14.0-7-ge6c3e65f`; do not take `15d9d21` (CRLF) or the two docs commits.
   (Equivalently a 3-file copy: `klippy/extras/ads122c04.py`, `src/sensor_ads122c04.c`, plus the Kconfig/
   Makefile/registry edits.)
3. EBB36 rebuild from the operator's recorded `.config` (`G0B1`, `CANBUS=y`, `CANBUS_FREQUENCY=1000000`,
   `FLASH_APPLICATION_ADDRESS=0x8002000`), enabling `CONFIG_WANT_ADS122C04=y` (`WANT_I2C` /
   `WANT_SOFTWARE_I2C` default y); `make`; record `out/klipper.bin` sha256.
4. Katapult CAN flash: `~/klippy-env/bin/python ~/katapult/scripts/flash_can.py -u cd2e6e579199 -f
   ~/klipper-ads122c04/out/klipper.bin` (EBB36 uuid, CAN mode; never flash `1d50:606f`, never power-cycle the
   H743 bridge, never USB+CAN together).
5. **Full klipper service restart** (not `FIRMWARE_RESTART`) after the CAN reflash; record
   `Loaded MCU 'extruder_mcu' <N> commands` and the delta; then §11.3 bench.
6. Only then: append `loadcell-c04.cfg.draft` block to a snapshotted `printer.cfg` (snapshot BEFORE the edit;
   `printer.cfg.proposed` stays frozen sha `4E3EC67D…`).

**Doc re-alignment committed:** runbook `ebb36-gen2-migration-window.md` (header status, §11.2.0 head +
reverify box, §11.2.0 step 2/3, §11.2.6 step 1, §11.4 risks 1–2), `ebb36-can-repin-map.md` (§4 status block +
firmware bullet), `loadcell-c04.cfg.draft` (header, (c) defect block, docs-block note, cherry-pick note,
Kconfig note). `printer.cfg.proposed` was not touched — sha256 re-checked before commit:
`4E3EC67DACDBCF50A8344C6553C8A22D3D1BA4B6C1E82CAEB077B14CC7C1B67F`.

## Files read

- `.tmp/ads122c04-driver` (scratch clone of `0dysseusRex/klipper-ADS122C04`; `git fetch origin` run; read-only):
  `klippy/extras/ads122c04.py` @ `b277340` / `15d9d21` / `392a1ec`; `src/sensor_ads122c04.c`;
  `src/Kconfig`; `src/Makefile`; `klippy/extras/load_cell.py`; `klippy/extras/load_cell_probe.py`;
  `docs/Config_Reference.md`; commits `ce07de4`, `78b0257`, `b277340`, `15d9d21`, `17ada6f`, `392a1ec`.
- `.ai/reports/2026-12-17-ads122c04-driver-review-for-authoring-team.md` (style template + prior findings).
- `.ai/DECISIONS.md` (`D-20261209m`, `D-20261209n`, `D-20261218f`).
- `.ai/handoffs/030-coding-orchestrator.md` §0.32.2/§0.32.4 (search gate + ledger) and §0.33 (adoption review).
- `.ai/handoffs/035-coding-orchestrator.md`.
- `.ai/runbooks/ebb36-gen2-migration-window.md`; `.ai/runbooks/ebb36-can-repin-map.md`;
  `.ai/runbooks/ebb36-can-config/loadcell-c04.cfg.draft`; `printer.cfg.proposed` (hash only).
- `.ai/IMPLEMENTATION_REPORT.md` (tail).

## Files written

- `.ai/reports/2026-12-18-ads122c04-driver-reverify-for-authoring-team.md` (new — the paste-ready report)
- `.ai/handoffs/036-coding-orchestrator.md` (new — this file)
- `.ai/runbooks/ebb36-gen2-migration-window.md` (updated: reverify status/verdict)
- `.ai/runbooks/ebb36-can-repin-map.md` (updated: §4 status + firmware bullet)
- `.ai/runbooks/ebb36-can-config/loadcell-c04.cfg.draft` (updated: head/verdict, defect cites, cherry-pick note)
- `.ai/IMPLEMENTATION_REPORT.md` (appended block)
- scratch only under `.tmp/` (`ev1.py`…`ev10.py`, `gate20261218.py`; `.tmp/ads122c04-driver` fetch)

## Commands run and results

- `git fetch origin; git rev-parse origin/feature/ads122c04-driver; git ls-remote --heads origin
  feature/ads122c04-driver` (in `.tmp/ads122c04-driver`) → head `392a1ec61a0bc3a96aa4c822571f30a96a98e332`
  on both; single branch.
- `git log --format=... b277340..origin/feature/ads122c04-driver` → `15d9d21`, `17ada6f`, `392a1ec`
  (2026-12-18).
- `git diff --ignore-cr-at-eol --stat b277340 15d9d21` → **empty**; `git diff --stat b277340 15d9d21` →
  3 files, 6477 insertions / 6477 deletions (CR only); `git show --stat 15d9d21` same; Python CR-strip
  comparison of `ads122c04.py`, `sensor_ads122c04.c`, `src/Kconfig`, `Makefile`, `load_cell.py`,
  `load_cell_probe.py` blobs at `b277340` vs `15d9d21` vs `392a1ec` → equal after CR-strip.
- `git show 392a1ec:...` greps + numbered prints → `ads122c04.py:25 WREG_MASK=0xE0`, `:229 self.bcs`,
  `:265`/`:273` mask use, `:117` data_ready_pin required, `:52-60`/`:62-69`/`:85-96` option sets;
  `src/Kconfig:195/289/293` `\\`; `docs/Config_Reference.md:5473` merged fence.
- `git diff --ignore-cr-at-eol 9ef7a5b 392a1ec -- src/Kconfig src/Makefile klippy/extras/load_cell.py
  klippy/extras/load_cell_probe.py` → registry 2-line diffs, Kconfig block + the three `\\` lines.
- `git diff --ignore-cr-at-eol --stat c9559fa0 392a1ec` → 11 files (driver + registry + docs).
- `git rev-list --count e6c3e65..9ef7a5b` → 10; `git rev-list --count c9559fa0..9ef7a5b` → 17;
  `git merge-base --is-ancestor e6c3e65 9ef7a5b` → 0 (true).
- `git log origin/feature/ads122c04-driver --not c9559fa0 9ef7a5b` → `ce07de4`, `78b0257`, `15d9d21`,
  `17ada6f`, `392a1ec`; `b277340` shown as merge with parents `(78b0257, 9ef7a5b)`.
- kconfiglib parse (WSL python3, `sys.path.insert(<repo>/lib/kconfiglib)`, `os.chdir(repo)`,
  `srctree=repo`): `Kconfig("src/Kconfig")` → **KconfigError** at the `\\` line; `WANT_ADS122C04` unreachable.
- AST walk on `392a1ec:ads122c04.py` → used-but-never-assigned `self` attribute: `bcs` only.
- `.tmp/gate20261218.py` (WSL python3, GitHub API + raw + Sourcegraph): all searches 0 results, mainline
  files 404, master `load_cell.py` no ads122c04 line → NOTHING-EXIST-CONFIRMED holds.
- `(Get-FileHash .ai/runbooks/ebb36-can-config/printer.cfg.proposed -Algorithm SHA256).Hash` →
  `4E3EC67DACDBCF50A8344C6553C8A22D3D1BA4B6C1E82CAEB077B14CC7C1B67F` (matches frozen value).
- `git diff --stat -- .ai/runbooks/...` → 3 files changed, 80 insertions(+), 31 deletions(-).
- No build, no flash, no board/CB1 contact, no driver-code edit, no `.env`/keys read.
- Commit: local only on `master`, **not pushed**; ahead of `origin/master` = 224, behind = 19 (see commit log).

## Cloud used

None.

## Blockers

The loadcell window stays parked until the authoring team pushes a commit whose tree actually contains
the B1/B2/B3 fixes (per `D-20261218f` / `D-20261209n`, we write no driver code). Then: re-verify the new
head, cherry-pick `ce07de4` + `78b0257` + fix commit, rebuild EBB36, flash, full klipper restart, §11.3 bench.

## Requested next agent

orchestrator

## Question for human

none
