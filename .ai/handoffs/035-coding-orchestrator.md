# Handoff 035 — Coding -> Orchestrator

## From

Coding (`01a223bf-f44c-7ec0-a439-e27cea726bdc`), team "Sovol Zero Git".

## To

Orchestrator (`01a1c1e6-9d22-7670-a593-2f861900ed53`).

## Requirement ids

- **D-20261218d** (README ORDER, operator order 2026-12-18): (a) note the screen-functionality work in the repo
  README; (b) add a section explaining rpcyan586's contribution to the chamber-heating macros.
- Task/order id: `01a28ad7-c2c0-7c61-b7e1-2600ebc6b563`.

## Summary

`README.md` only (plus this handoff and the implementation report). Two new H2 sections added:

1. **`## UC1701 display menus`** — inserted between `## Tested environment` and `## Extras`. Table of what
   `config/display_macros.cfg` adds to the stock UC1701 screen (status icons, bottom line, Control /
   Temperature / Filament / Prepare -> Calibration / Tune / Setup / Setup -> Network), how to include it after
   `Rex_Macros.cfg`, the `network_status` extra and install script, `Show IP` persistence, `Screen_Colour`
   persistence, knob direction, hidden OctoPrint submenu, and the wiki link
   (`docs/wiki/UC1701-Display-and-Menus.md`).
2. **`## rpcyan586's chamber-heating macros`** — inserted between the end of `## Extras` and `## Credits`.
   Credits rpcyan586 and the forum thread, a table of the four merged contributions (#6, #11, #13, #12) with
   where each lives, the reason for the `M191`-waits / `CHAMBER_MIN` split (without restating the existing
   `#### Chamber target and wait temperature` subsection; it points to it and to the upgrade notice in
   `### Slicer start / end g-code`), and how `CANCEL_PRINT` / `END_PRINT` interact with the chamber macros.

**Important base finding (review this).** The local `master` working tree's `README.md` was **stale**: `HEAD`
is `e25a307`, merge-base with `origin/master` is `b7afbff` (2026-11-09), and local `master` is 19 commits
behind / 222 ahead of `origin/master`. `git log --oneline HEAD..origin/master -- README.md` lists **12 README
commits** not in local `HEAD` (including PR #12's `CHAMBER` sets / `CHAMBER_MIN` waits semantics `2677732` and
the nozzle-wait / bed-boost sections from #11/#13). `HEAD:README.md` is 14,401 B; `origin/master:README.md` is
18,486 B. The brief's description of "the existing Chamber target and wait temperature subsection" and the
"Orca >= 2.4.1 note" only match the `origin/master` README — local `HEAD`'s README has neither the PR #12
semantics nor the nozzle-wait section, and still tells readers `CHAMBER` waits. So the edit was made on top of
**the current GitHub README text**: `README.md` was restored from `origin/master` first
(`git restore --source=origin/master --worktree --staged README.md`), then the two sections were added.
Result: `git diff origin/master -- README.md` = 2 new H2 sections only (~10 KB added); `git diff HEAD --
README.md` = the 12 origin README commits plus those two sections. Nothing else in the repo was touched; the
missing local copies of `config/chamber_preheat.cfg` / `klipper/extras/chamber_preheat.py` (present on
`origin/master`, absent from local `HEAD`'s tree) were left as they are.

No `.ai/` paths, no handoff numbers, no decision ids, and no internal task ids appear in the shipped README
text (checked with `Select-String`).

### README.md heading list — BEFORE (`git show HEAD:README.md`, `e25a307`)

```
# Rex-Sovol-Zero-Mainline
## Support
## Architecture
### Axis twist compensation
## Repository layout
## Config files you must merge yourself
## Quick install
## Klipper shows "dirty" — that's OK
## Machine-specific values
## Tested environment
## Extras
### Line purge
### Slicer start / end g-code
## Credits
## License
```

### README.md heading list — AFTER (this commit)

```
  1: # Rex-Sovol-Zero-Mainline
  9: ## Support
 25: ## Architecture
 44: ### Axis twist compensation
 71: ## Repository layout
101: ## Config files you must merge yourself
111: ## Quick install
136: ## Klipper shows "dirty" — that's OK
144: ## Machine-specific values
165: ## Tested environment
172: ## UC1701 display menus          <- NEW
201: ## Extras
238: ### Line purge
270: ### Slicer start / end g-code
308: #### Chamber target and wait temperature   (already on origin/master; untouched)
364: #### Waiting on the nozzle (optional)      (already on origin/master; untouched)
404: ## rpcyan586's chamber-heating macros    <- NEW
419: ## Credits
426: ## License
```

(HEAD-list shows the same 15 headings as before; the extras between 201 and 404 — including both `####`
subsections — come from `origin/master:README.md`, not from this change's new text.)

### Evidence table (claim -> file or commit)

| Claim in README | Evidence |
|---|---|
| `config/display_macros.cfg` extends the stock UC1701 screen; include after `Rex_Macros.cfg` | `config/display_macros.cfg` header (include order) + `[include Rex_Macros.cfg]`; `config/Rex_Macros.cfg` |
| status row icons replace fan % and speed factor; bottom line precedence (M117 -> X/Y/Z -> IP -> Ready) | `config/display_macros.cfg` `[display_data _default_16x4 fan]`, `[display_data _default_16x4 speed_factor]`, `_print_status` template; commit `818b78f` |
| Control = `Front And Center` -> `FRONT_AND_CENTER`, `Clean Nozzle` -> `CLEAN_NOZZLE` | `config/display_macros.cfg` `[menu __main __control ...]`; `config/Rex_Macros.cfg`; `config/Macro.cfg`; commit `56cc50d` |
| Temperature = `Chamber Preheat` -> `START_CHAMBER_PREHEAT CHAMBER=50`, `Stop Preheat` -> `STOP_CHAMBER_PREHEAT` | `config/display_macros.cfg` Temperature submenu; those macros in `config/Rex_Macros.cfg` |
| Filament load/unload fast/slow, 60 mm per step | `config/display_macros.cfg` Filament submenu (`E60`), header note vs stock 50 mm; commit `56cc50d` |
| Prepare -> Calibration entries and gcodes | `config/display_macros.cfg` Calibration submenu (`BED_LOADCELL_Z_OFFSET`, `PROBE_LOAD_CELL`, `EDDY_CALIBRATE_PREP`, `EDDY_CALIBRATE_LOADCELL`, `AXIS_TWIST_COMPENSATION_CALIBRATE`) |
| Tune entries (`Current Z=`, `Save & Exit?`, `Save Z Offset Now`, `End Print + Save Z`, `End-Save Z-offs`) | `config/display_macros.cfg` Tune submenu and `[gcode_macro _SAVE_Z_LATER]`, `END_PRINT_G` |
| Setup = `Shutdown`, `Chamber LED` (`LED On`, `LED Off`, brightness), `Network` | `config/display_macros.cfg` Setup submenu; `[gcode_macro SHUTDOWN]`, `CHAMBER_LED_ON`, `CHAMBER_LED_OFF` (see `Rex_Macros.cfg`) |
| Setup -> Network entries (Show IP, eth/Wi-Fi IP, SSID, dBm + bar, mDNS) | `config/display_macros.cfg` Network submenu; `11c5b77` (Wi-Fi signal menu) and `818b78f` (network IP plugin) |
| `Show IP` off by default, stored in `~/variables.cfg`; ethernet address else Wi-Fi when `N/A` | `config/display_macros.cfg` `[save_variables] filename: ~/variables.cfg` and `_print_status` template (`'N/A'` check) |
| `network_status` extra, 30 s poll, installed by `scripts/install-network-status.sh`; menu hidden without it | `klipper/extras/network_status.py` (`[network_status] interval: 30`), `scripts/install-network-status.sh`, `enable: {'network_status' in printer}` on the Network menu and IP line |
| `Screen_Colour` does not persist unless `initial_RED/GREEN/BLUE` are set | `docs/wiki/UC1701-Display-and-Menus.md` screen-colour section; commit `11c5b77` |
| `menu_reverse_navigation: True` under `[display]` | `config/display_macros.cfg` `[display]` block (comment: pin swap alone is not enough on Zero) |
| OctoPrint submenu hidden; restore block at end of file | `config/display_macros.cfg` `[menu __main __octoprint] enable: False` and commented block at EOF |
| Wiki page link | `docs/wiki/UC1701-Display-and-Menus.md` (added `818b78f`, wiki navigation `0d00371`) |
| `chamber_macros.cfg` + nozzle wait are rpcyan586's; forum thread | `README.md` Credits line (existing), commit `735a032`; `config/chamber_macros.cfg`; `https://forum.sovol3d.com/t/9025` |
| PR #6: stop loop after print, state in RAM | commit `40188ec` (author rpcyan586), merge `d8ff452` |
| PR #11: nozzle wait (`chamber_preheat.py` + `chamber_preheat.cfg`) | commits `bda2f29`, `0e2dd03` (rpcyan586), merge `26e7519`; README `#### Waiting on the nozzle (optional)` |
| PR #13: bed boost (`max_bed_boost` 25 °C, `max_bed_temp` 120 °C) | commits `2832da9`...`84f1617` (rpcyan586, 2026-12-03), merge `0475cca`; README nozzle-wait subsection |
| PR #12: `M191` waits for given temperature; `CHAMBER` sets, `CHAMBER_MIN` waits; `PRINT_START` passes `CHAMBER_MIN` to `M191` and `CHAMBER` to `M141` | commit `8d550d3` (author rpcyan586, 2026-12-06); `config/Macro.cfg` lines 258-261 on `origin/master`; README `#### Chamber target and wait temperature` |
| OrcaSlicer 2.4.1 note is IN README (not outside) | `README.md` lines 291-306 (`Upgrade notice: CHAMBER alone no longer waits`, `chamber_minimal_temperature`, "OrcaSlicer 2.4.1 and later"), commit `2677732`; also `docs/wiki/Configuration-and-Rex-Repo.md` |
| `CANCEL_PRINT` stops loop (`M141 S0`, `CHAMBER_OFF`); `END_PRINT` clears the print latch | `config/pause_cancel_macros.cfg` lines 156-158 (`CANCEL_PRINT`) and 199 (`END_PRINT`: `SET_GCODE_VARIABLE MACRO=_CH_PRINT VARIABLE=latched VALUE=0`) on `origin/master` |
| `FRONT_AND_CENTER`, `CLEAN_NOZZLE`, screen `Chamber Preheat` do not touch the chamber loop | `config/Rex_Macros.cfg` (`FRONT_AND_CENTER`, `START_CHAMBER_PREHEAT` uses `SET_HEATER_TEMPERATURE`/`TEMPERATURE_WAIT`/fans, no `M141`/`M191`); `config/Macro.cfg` (`CLEAN_NOZZLE`) |

## Files read

- `README.md` (local `HEAD` `e25a307` version, `origin/master` version, and after edit)
- `config/display_macros.cfg` (full), `config/Rex_Macros.cfg` (origin/master), `config/Macro.cfg`
  (origin/master CHAMBER/CHAMBER_MIN lines), `config/pause_cancel_macros.cfg` (origin/master),
  `config/chamber_macros.cfg` (working tree and origin/master)
- `docs/wiki/UC1701-Display-and-Menus.md` (full), `docs/wiki/Configuration-and-Rex-Repo.md` (grep)
- `klipper/extras/network_status.py` (head/config), `scripts/install-network-status.sh` (origin/master)
- `.ai/DECISIONS.md` (lines around D-20261206a..f, D-20261218d), `.ai/IMPLEMENTATION_REPORT.md` (tail),
  `.ai/handoffs/034-coding-orchestrator.md` (format)
- Git history: display commits `56cc50d`, `818b78f`, `11c5b77`, `0d00371`; rpcyan586 commits; merges
  `d8ff452`, `26e7519`, `0475cca`, `8d550d3`, `b7afbff`; README commits `2677732`; merge-base `b7afbff`.

## Files written

- `README.md` (only shipped file; 2 new H2 sections, 44 inserted lines over `origin/master:README.md`)
- `.ai/handoffs/035-coding-orchestrator.md` (this file, new)
- `.ai/IMPLEMENTATION_REPORT.md` (appended block)

## Commands run and results

| Command | Result |
|---|---|
| `git merge-base HEAD origin/master` / `git rev-list --left-right --count origin/master...HEAD` | `b7afbff`; before edit `19 222` (19 behind, 222 ahead) |
| `git log --oneline HEAD..origin/master -- README.md` | 12 README commits not in local `HEAD` (incl. `2677732`, `8d550d3`) |
| `git restore --source=origin/master --worktree --staged README.md` | README at current GitHub text (`18,486 B`) |
| Edit `README.md` x4 (insert display section; insert rpcyan section; refine Tune row; tighten split+maintenance paragraphs) | applied |
| `Select-String README.md '^#{1,4} '` | heading list BEFORE/AFTER recorded above |
| `Select-String README.md '\\.ai/|D-2026|handoff|01a2'` | no matches (shipped text clean) |
| `git diff --stat origin/master -- README.md` | `README.md | 42 ++++++++++...` (added lines only, no origin lines removed) |
| `Select-String README.md '2\\.4\\.1'` | lines 297, 301 — OrcaSlicer note confirmed in README itself |
| `git show origin/master:config/Macro.cfg | Select-String 'CHAMBER|M141|M191'` | `M191 S{chamber_min}` then `M141 S{chamber}` (lines 258-261) |
| `git show origin/master:config/pause_cancel_macros.cfg | Select-String 'M141|M191|CHAMBER'` | `M141 S0`/`CHAMBER_OFF` (CANCEL_PRINT 156-157), latch=0 (158, 199) |
| `git show origin/master:config/Rex_Macros.cfg` | `FRONT_AND_CENTER`, `START_CHAMBER_PREHEAT` (no `M141`/`M191`), `CHAMBER_LED_ON/OFF` |
| commit + `git rev-list --left-right --count origin/master...HEAD` | single local commit on `master`; after commit `223 19` (223 ahead, 19 behind); **not pushed** |

No test suite applies to a README-only change. Verification was evidence-against-repo and a diff/sanity check
(see table above). No printer, probe, WSL, CB1, `can0` or usbipd interaction. No edits to `docs/wiki/*`,
`config/*`, `Live Printer/*`, `printer.cfg.proposed` (sha256 still
`4E3EC67DACDBCF50A8344C6553C8A22D3D1BA4B6C1E82CAEB077B14CC7C1B67F`), or to any other repo area; `e25a307` and
`f0ae739` were not amended.

## Cloud used

None.

## Blockers

None. One review item: the local `master` README was 12 README commits behind `origin/master`, so the edit was
built on `origin/master:README.md` (see Summary). If a local-HEAD-only base was intended instead, say so and
the two sections can be re-based onto the old text in minutes.

## Requested next agent

Orchestrator (review the README change and the base-README decision; publish the commit at your discretion).

## Question for human

None.
