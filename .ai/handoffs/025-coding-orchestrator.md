# Handoff 025 — Coding → Orchestrator

**Task:** `01a24cf1` — summarize every GitHub PR on `0dysseusRex/Rex-Sovol-Zero-Mainline` and conflict-check
them against `master` and against each other. **Read-only**: fetch only, no checkout in the main worktree,
no merges, no push.
**Date:** 2026-12-06 · bench clone `F:\AionUi\projects\sovol-zero-mainline-klipper` · base **`origin/master`
= `0475cca`** (the #13 merge, 2026-12-04)
**State:** done. Docs commit local only, not pushed.
**Question for the human:** **none.**

---

## 1. Bottom line

**Six open PRs, all authored by `rpcyan586`, all zero commits behind the current master tip, and every one
of them merges cleanly — 6/6 vs master and 15/15 against each other.** There is no blocking conflict, no
stale PR, and no two PRs fighting over the same lines.

The real risk is **not textual**. Four of the six rewrite parts of `PRINT_START`'s Z0/chamber sequence
(#12, #14, #16, #17) in *different* line ranges, so git will happily merge all of them while nobody has ever
measured the combination. §5 says what to do about that.

Note the framing that matters for us: **`config/` in this repo is a merge template / distribution, not a
mirror of the live printer.** #15 literally says "merge into YOUR existing section". So merging a PR fixes
the repo for other users; it does **not** put anything on our CB1. Each merge still needs a separate port
decision against the live config — and our live config has diverged hard (Order 5A retired the eddy; the
operator hand-calibrated the load cell; `z_offset: 0.16`).

---

## 2. Method (reproducible, no worktree disturbance)

```sh
git -C <clone> fetch origin --prune
git -C <clone> fetch origin 'refs/pull/*/head:refs/remotes/pr/*'
gh pr list --repo 0dysseusRex/Rex-Sovol-Zero-Mainline --state all --limit 40 \
   --json number,title,author,state,createdAt,additions,deletions,changedFiles,mergeable
git -C <clone> merge-tree --write-tree --name-only origin/master pr/N     # per PR
git -C <clone> merge-tree --write-tree --name-only pr/A pr/B              # pairwise
```

`git 2.51`, `gh` authenticated as the repo owner (full metadata incl. bodies, files, comments).
`merge-tree --write-tree` is a real 3-way merge that writes only tree objects — it never touches the index,
the worktree or any branch. All six PR branches share the merge base `0475cca`, so the pairwise runs simulate
exactly "merge A, then B".

**Positive control, because "all clean" is the answer you should distrust:** the same command on the
closed PR branch `pr/9` **does** report a conflict (`tests/test_chamber_macros.py`, exit 1). So the checker
can fail, and the six clean results are real.

---

## 3. Table

`master` = `origin/master` = `0475cca`. "vs master" / "vs others" are `git merge-tree` results.

| PR | title (short) | author | files | one-line intent | vs master | vs others |
|---|---|---|---|---|---|---|
| **#18** | Raise `max_sensor_hz` to 6 500 000 for Zero coils | rpcyan586 | `config/sovol_eddy.cfg`, `docs/wiki/Calibration.md`, `docs/wiki/Troubleshooting.md` (3f, +5 −3) | stop the LDC1612 divider flipping to 3 and the raw-range abort on Zero coils | **CLEAN** | **CLEAN** vs all 5 |
| **#17** | `CLEAN_NOZZLE`: drop the bed-touch cooldown to 100 °C | rpcyan586 | `README.md`, `config/Macro.cfg`, `docs/wiki/Calibration.md`, `docs/wiki/Eddy-Only-Configuration.md`, `tests/test_clean_nozzle.py` (5f, +57 −11) | end cleaning at 130 °C instead of cooling to 100, so the 150 °C touch comes sooner | **CLEAN** | **CLEAN** vs all 5 |
| **#16** | `BED_LOADCELL_Z_OFFSET`: this print's touch + nozzle growth to the first layer | rpcyan586 | `README.md`, `config/Macro.cfg`, `config/probe_pressure.cfg`, `docs/CALIBRATION.md`, `docs/wiki/Calibration.md`, `tests/test_nozzle_growth.py` (6f, +252 −20) | temperature-dependent Z offset: touch + µm/°C growth to the first-layer temp | **CLEAN** | **CLEAN** vs all 5 |
| **#15** | `printer.cfg`: rear auxiliary fan floor and tach from measurement | rpcyan586 | `config/printer.cfg` (1f, +15 −0) | a *commented* merge-in block: cycle_time 0.030, off_below 0.15, tach `^PE13` | **CLEAN** | **CLEAN** vs all 5 |
| **#14** | `PRINT_START`: mesh with the heaters held and the camera running | rpcyan586 | `config/Macro.cfg`, `config/camera_macros.cfg`, `config/sovol_eddy.cfg`, `tests/test_print_start.py` (4f, +48 −9) | stop dropping M104/M140 to 0 and stopping the camera for the mesh | **CLEAN** | **CLEAN** vs all 5 |
| **#12** | `M191`: wait for the temperature given; `CHAMBER` sets, `CHAMBER_MIN` waits | rpcyan586 | `README.md`, `config/Macro.cfg`, `config/chamber_macros.cfg`, `config/pause_cancel_macros.cfg`, `config/printer.cfg`, `docs/wiki/Configuration-and-Rex-Repo.md`, `slicer/Sovol-OrcaSlicer-start.gcode`, `tests/test_chamber_macros.py` (8f, +191 −27) | make `M191 S` an actual wait and clear the per-print latch in END/CANCEL | **CLEAN** | **CLEAN** vs all 5 |

Recently **merged** (context, not under review): #13 chamber_preheat bed boost (2026-12-04), #11 M191 nozzle
wait (12-03), #8 wiki/README nozzle cleaning (10-24), #7 `PURGE_MARGIN=0` (10-24), #6 chamber loop stop
(10-24), #5 chamber docs (10-02), #4 nozzle-clean defaults (09-29), #3 purge XY bounds (09-29).
Recently **closed unmerged**: **#9** M141/M191 exhaust-off (closed 2026-11-10) — it built on #6 and was
superseded; it now also **conflicts** with master on `tests/test_chamber_macros.py` (verified above).
**#2** Cam 2 FPS bench script (closed 2026-10-15) — the camera was never fitted, which matches our own
`crowsnest` CAM2 removal.

**Staleness:** none. All six were opened 12-04…12-06 from `0475cca`; `git rev-list --count pr/N..origin/master`
= **0** for every one. #12 was explicitly rebased after #11/#13 (its author comment says 94 tests pass).

**Review/CI state:** no PR has a review decision and there are no CI checks — the repo's only workflow is
`publish-wiki.yml` (docs). Tests are the repo's own `tests/` suite and are only ever run by hand.

---

## 4. Per-PR notes

**#18 — `max_sensor_hz` 5 930 000 → 6 500 000.** The whole PR is one value plus two comment lines and two
wiki touches. Rationale, from the author's own follow-up comment (which corrects his first explanation): Zero
coils measure ~6.03–6.07 MHz at the plate; above 6 000 000 mainline sets the LDC1612 input divider to 3 to
keep 4×f under the 12 MHz reference, **and** `probe_eddy_current.py` caps homing at
`MAX_VALID_RAW_VALUE = 0x03ffffff` (6.0 MHz at divider 2), so a reading above the cap aborts the move with
`Trigger analog error: RAW_RANGE`. Eddy-only. **For us this is repo-only: our live box retired the eddy in
Order 5A**, so nothing here ever reaches `192.168.1.250`. It matters only if the repo is meant to keep
serving eddy users — which it is.

**#17 — `CLEAN_NOZZLE` endpoint.** Drops the deliberate cool-down to 100 °C before the touch; the macro now
ends at 130 °C, and `CLEAN_NOZZLE_OEM` becomes a commented reference. Behaviour effect: the nozzle reaches the
load-cell touch temperature sooner and with a smaller thermal swing, so the touch is taken on a nozzle whose
history is closer to the previous one. It also **changes `PRINT_START`'s thermal sequence indirectly** — that
is the one thing to keep in view when reading #14 and #16.

**#16 — the Z-offset model (the most consequential PR of the six).** `BED_LOADCELL_Z_OFFSET` gains `TEMP=`;
a new `_BED_LOADCELL_APPLY` runs *after* `RUN_PROBE_PRESSURE` (the PR explains the Jinja rendering-order
trap: the whole macro renders before it runs, so a `last_z_result` read inside the same macro would be the
*previous* touch). `z_offset` is **redefined** as "the squish for a first layer at `z_offset_tuned_at`", a
saved variable written once on the first print that passes a `TEMP` and never rewritten; growth is
1.1 µm/°C (Sovol hotend table) / 1.15 (PT1000) — ~0.08 mm at a 223 °C first layer from a 150 °C touch.
`PRINT_START` passes `TEMP={hotend}`.
**Direct hit on our live box:** our `probe_pressure.cfg` has `z_offset: 0.16` and no growth term. Adopting
this means the first print after the port freezes `z_offset_tuned_at` at that print's first-layer
temperature and corrects everything else from it — exactly the documented migration, but it *is* a
persisted-state change, so the first print after adoption should be an ordinary one at a known temperature.

**#15 — rear auxiliary fan, comments only.** One commented block in `config/printer.cfg` for Sovol's fan2
(PE11, `M106 P2`): `cycle_time: 0.030`, `kick_start_time: 0.100`, `off_below: 0.15`, tach on `^PE13`,
`tachometer_ppr: 2`, `tachometer_poll_interval: 0.0012` (~9 400 rpm top). Measurements quoted: it holds 14 %
at a 30 ms PWM period and 15 % at the stock 15 ms; below that it sits powered and stopped, hence `off_below`.
Zero runtime effect until a user merges it into their own `[fan_generic]`.
**Two cross-notes from our own recent work (handoff 023, task 01a243c5):**
* the `^` pull-up here is on the **main board's PE13**, and on that fan it may well be right — but on the
  **H36 toolhead fan's FAN0_TACH (PB14)** we measured that the `^` pull-up **flattened the reading to
  0.0 rpm** and had to be removed. Anyone copying this block onto a toolhead fan should expect the opposite.
* the poll interval is the trap we measured: at 2 ppr Klipper counts both edges, so the edge period at
  9 400 rpm is ~1.6 ms and `0.0012` samples at 0.75× that — the same family as our *working* ratio (0.0005 s
  against a 0.75 ms edge period = 0.67×), and well away from the default 1.5 ms interval that aliased our
  toolhead fan to 120 rpm. Plausible, but it has never been A/B'd the way we A/B'd ours.

**#14 — mesh with the heaters held and the camera running.** `PRINT_START` no longer drops `M104`/`M140` to 0
and stops the camera for the mesh; it restores them afterwards today, so the change removes a cool-down /
re-heat cycle and a camera pause in the middle of the start sequence. It also deletes the now-false
"hotend off + camera pause in PRINT_START" comment from `[bed_mesh]` in `config/sovol_eddy.cfg`. Behaviour
effect: the mesh is taken with the bed hot, i.e. the same thermal state as the print, which matters for a
bed that bows; the mesh itself is geometry, so no accuracy claim changes. Adds `tests/test_print_start.py`.

**#12 — chamber semantics.** `M191 S` becomes a real wait; `CHAMBER` only sets the target and `CHAMBER_MIN`
waits for a floor. It also clears the `_CH_PRINT` latch in END/CANCEL so the next print's `M191` waits again
instead of inheriting the previous print's soak. This is the only PR of the six that **changes what a slicer
profile must call** — that is why it also edits `slicer/Sovol-OrcaSlicer-start.gcode`. Anyone shipping their
own start gcode gets a behaviour change on merge; the README and the Rex-repo wiki page are updated with it.

---

## 5. File overlap and the "clean but interacting" set

| file | PRs | verdict |
|---|---|---|
| `config/Macro.cfg` | #12, #14, #16, #17 | merge-clean: **disjoint line ranges** — #12 @@219–239 (chamber block), #16 @255 (the `BED_LOADCELL_Z_OFFSET` call, one line), #14 @@258–267 (the mesh block right after it), #17 @@84,150,197 (`CLEAN_NOZZLE` / `_OEM`) |
| `config/printer.cfg` | #12, #15 | merge-clean: #12 is a **comment** (`ch_target, ch_wtol` → `ch_kp`), #15 is a new **commented block** at a different offset |
| `config/sovol_eddy.cfg` | #14, #18 | merge-clean: #14 edits the `[bed_mesh]` comment line, #18 edits `max_sensor_hz` — different sections |
| `README.md` | #12, #16, #17 | merge-clean, different sections |
| `docs/wiki/Calibration.md` | #16, #17, #18 | merge-clean, different sections |
| `tests/` | #12 edits `test_chamber_macros.py`; #14/#16/#17 add `test_print_start.py` / `test_nozzle_growth.py` / `test_clean_nozzle.py` | no PR adds the same test file |

**Nothing is textually in conflict.** The interaction that git cannot see: #12, #14, #16 and #17 all move the
**thermal history of `PRINT_START`'s Z0 sequence** — chamber wait, nozzle-cleaning endpoint, touch
temperature, and whether the heaters stay on for the mesh. Individually each was measured against master;
**the four together have never been measured**. They do not contradict each other (all four are consistent
with "the touch is taken at 150 °C"), but a single combined smoke test after all six are in is worth more
than six separate per-PR test runs, because that is the configuration that will actually ship.

---

## 6. Recommended merge order

Any order is textually safe — this order is chosen so that **a regression is attributable**, ascending
user-visible risk:

1. **#18** — one value, eddy-only, no runtime relevance to us; smallest possible blast radius.
2. **#15** — comments only; zero runtime change, so it cannot regress anything.
3. **#14** — self-contained in `PRINT_START`'s mesh block; easy to revert alone.
4. **#17** — `CLEAN_NOZZLE` endpoint only; pairs naturally with #16.
5. **#16** — the Z-offset model. Do this **before** #12 so the persisted `z_offset_tuned_at` exists and can be
   set on an ordinary print, with no chamber/slicer change in flight at the same time.
6. **#12** — last: it is the only PR that changes the contract a user's own start gcode must follow and the
   only one that rewrites the shipped OrcaSlicer start file. If it needs a follow-up rebase, doing it with
   nothing else in flight is cheapest.

Then: one combined `tests/` run (the PRs claim 94 / 85+ passing separately — that is a **claim, unverified by
me**, see §7) and one end-to-end `PRINT_START` on hardware.

---

## 7. Residual risk / what I did not do

* **I did not execute any PR's tests.** That needs a checkout of the PR branch, which the order forbids
  ("fetch only, no checkout"). The claims (94 tests on #12, "all 85 pass" on #17) are the authors', not
  verified here. The command to run per PR, on a scratch worktree, is the repo's own suite.
* **`merge-tree` is textual only.** Clean merges say nothing about rendering: these are Jinja macros, and a
  clean merge of two macros that each render correctly can still produce a start sequence nobody intended.
  That is the whole point of §5's combined smoke test.
* **`config/` is a distribution template, not our live config.** Nothing in this analysis says what should
  change on `192.168.1.250`. In particular #14/#18 touch `sovol_eddy.cfg`, a file our live box no longer
  uses at all (Order 5A), and #16 redefines `z_offset`, which the operator has hand-tuned to `0.16` on the
  live file. Porting is a separate, per-PR decision.
* I did not touch `config/`, `docs/`, `slicer/` or `tests/` in the repo, did not create or move any branch,
  and did not merge or push anything. The only tracked change from this task is this handoff.
