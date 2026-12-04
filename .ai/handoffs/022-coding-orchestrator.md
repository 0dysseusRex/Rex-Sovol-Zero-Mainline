# Handoff 022 — Coding → Orchestrator

**Task:** `01a242ae-a532-7762-86ae-d5f6d0f4be4c` (Order 5) — remove eddy + install Cartographer V4 (USB mode).
**Date:** 2026-12-04 21:1xZ / 14:1x MST · host `192.168.1.250` · Klipper `v0.14.0-7-ge6c3e65f`
**State:** **Part B DONE · Part C DONE · Part A still STOPPED**, exactly as handoff 021 left it.
The `printer.cfg` include tree was **not** edited (sha unchanged, see §4). `moonraker.conf` was edited
(one appended block, backed up). No config file is committed; this handoff and the report are docs-only.
**Question for the human:** **no new one.** The question in **021 §5** (options a/b/c) is unanswered and
unchanged — it is the only thing blocking Part A. Nothing in this pass makes it easier or harder to answer.
**Orchestrator review:** Part B/C **accepted**, and the one judgement call (skipping the upstream
`requirements.txt` pip step) **APPROVED on the record** — see the block quote in §3 item 2, and the
conditions under which that approval continues to hold.

---

## 1. Bottom line

The order had three parts and only one of them was contested.

* **Part A (remove the eddy) — not started.** Its own premise clause fired in 021:
  `printer.probe.name == "probe_eddy_current eddy"`, so the eddy *is* the live Z probe and removing it
  today kills Z homing and `[bed_mesh]` with no Cartographer fitted. That is a fact question, not a
  preference, and the operator's premise ("Z probing uses the bed load cell") is contradicted by the
  running machine. 021 §5 asked; still waiting.
* **Part B (install the Cartographer V4 software, USB mode) — done**, inertly. Upstream is cloned and
  Moonraker-tracked at tag **v1.2.5**, the three driver modules are symlinked into
  `~/klipper/klippy/extras/`, and a **fully-commented, not-`{include}`d** `cartographer.cfg` template
  exists in the config dir. Zero active sections, so klippy cannot see any of it.
* **Part C (restart and verify) — done.** Klipper restarted, reached `ready`, and the machine came back
  **bit-for-bit equivalent**: 205 config sections, 152 Moonraker objects, the same object names before
  and after, `probe` still the eddy, `[load_cell plimsoll]` still `sample_rate 660 / errors 0`.

**Part B and Part C are independent of the eddy decision.** Whichever way 021 §5 is answered, the
Cartographer software now installed is what will be needed; and because nothing is enabled, it cannot
have influenced the outcome either way.

## 2. What was installed (and exactly where)

| item | value |
|---|---|
| upstream | `https://github.com/Cartographer3D/cartographer-klipper` — **the order's `esoterical/Cartographer3D` does not exist**; `Cartographer3D/cartographer-klipper` is the only reachable candidate (verified with `git ls-remote` before cloning) |
| clone | `/home/rex/cartographer-klipper` (full clone so Moonraker can track it), `master`, HEAD `d8fbed7` = **tag `v1.2.5`**, 2026-03-19, *"Fix Klipper v0.13 API change: register_response → register_serial_response"* |
| driver modules | `~/klipper/klippy/extras/{cartographer.py, scanner.py, idm.py}` → **symlinks** into the clone (the same mechanism upstream `install.sh` uses) |
| klipper git hygiene | the three symlinks are registered in `~/klipper/.git/info/exclude`; `git -C ~/klipper status --porcelain` does **not** list them |
| import smoke test | `cd ~/klipper/klippy && ~/klippy-env/bin/python -c "import extras.<mod>"` → **OK for all three** (run before the restart, so a broken module could never reach the live klippy) |
| Moonraker | `[update_manager cartographer]` appended to `moonraker.conf`; after a Moonraker restart it reports `version v1.2.5-0`, `branch master`, `is_valid`, **no warnings, no anomalies** |
| config template | `~/printer_data/config/cartographer.cfg`, 4158 B — **not `{include}`d by `printer.cfg`**, every line commented, zero active `[...]` sections (grep-verified) |
| hardware present? | **no.** `lsusb` still shows only `1d50:606f`, `040a:2814`, `1a86:8091`, `1d50:614e`. The modules are therefore never imported; `[scanner]`/`[cartographer]`/`[mcu cartographer]` appear nowhere in the 205 active sections. |

`cartographer.cfg` is a *template*, not a decision: it carries the activation checklist and the **three**
candidate blocks that exist in the wild for this board — generic `[probe] pin: cartographer:PA3` (the
shape already drafted in `printer.cfg:476-489`), current `[scanner]` (`sensor: cartographer`; scanner.py
does `register_chip("probe")` and `add_object("probe")` itself), and legacy `[cartographer]`. It says in
the file that the definitive block must be taken from the V4 docs for the firmware actually flashed, and
that **activating it while the eddy is live makes klippy refuse to start**.

## 3. Deliberate deviations from the literal order (all safe-side)

1. **Repo name.** Order said `esoterical/Cartographer3D - verify repo name/docs`. That path does not
   exist on GitHub; `Cartographer3D/cartographer-klipper` does and was used.
2. **Did not run `install.sh` end-to-end — specifically its `pip install -r requirements.txt`.**
   `requirements.txt` pins `numpy~=1.16`, i.e. `>=1.16,<2.0`. The klippy-env already has
   **numpy 2.2.2 / scipy 1.18.0 / matplotlib 3.9.4** (installed by
   `[update_manager Klippain-ShakeTune]`, which also owns a `virtualenv: /home/rex/klippy-env` +
   `requirements:` pair). Running the upstream pip step would **downgrade numpy to a 1.x build** under
   scipy 1.18 — a ShakeTune/ABI regression that has nothing to do with this order. I replicated only the
   part of `install.sh` that installs the code (symlinks + `.git/info/exclude`) and verified the modules
   import against the numpy that is already there. **This is the one place a reviewer should push back if
   they disagree**; the alternative command is
   `~/klippy-env/bin/pip install -r ~/cartographer-klipper/requirements.txt` and it is *not* needed for
   readiness today because the device is absent.

   > **APPROVED — orchestrator, 2026-12-04.** Reviewed and accepted, explicitly and on the record, so
   > this deviation is deliberate and not silent. The approval is conditional on exactly two facts, both
   > of which hold and are recorded in §2: **(1)** the three modules import smoke-test clean under the
   > existing `klippy-env` (3/3 OK), and **(2)** no Cartographer device is physically present (`lsusb`
   > shows none, so the code is never imported by klippy). Standing rationale: pinning `numpy~=1.16`
   > under python 3.13 + scipy 1.18.0 + matplotlib 3.9.4 — a virtualenv owned by
   > `[update_manager Klippain-ShakeTune]` — would be an ABI/downgrade regression bought for zero
   > benefit. **If upstream ever demands its pins at real bring-up, that is resolved then as its own
   > task, with a ShakeTune compatibility check first** — it is not to be slipped in as part of a
   > bring-up edit. The same approval covers item 4 below (`install_script:` omitted), which is the same
   > decision applied to the update path.

3. **No `[include cartographer.cfg]` line was added to `printer.cfg`.** The order allowed "COMMENTED or
   inert"; the lively alternative would have put a line into the very file Part A is about, while Part A
   is stopped. The file is instead inert by not being in the include tree, and the activation step
   ("add `[include cartographer.cfg]`") is written in its header.
4. **`install_script:` is omitted from `[update_manager cartographer]`**, for the same numpy reason; a
   comment inside the block says so. Consequence: a future Moonraker *update* will refresh the clone
   (and therefore the symlinked modules) but will not re-run requirements.

## 4. Verification after the restart (Part C)

| check | result |
|---|---|
| state | `ready` — restart issued through `machine.services/restart?service=klipper`, polled until ready |
| klipper version | `v0.14.0-7` (registry: `v0.14.0-7-ge6c3e65f`, branch `master`, **not dirty**) |
| config sections | **205** before and after |
| Moonraker objects | **152** before and after; `ADDED: NONE`, `REMOVED: NONE` (line-wise set diff of `printer.objects.list`) |
| any cartographer object? | none (`[o for o in objects if 'carto' in o or 'scan' in o]` → empty) |
| `probe` | still **`probe_eddy_current eddy`** — Part A's subject untouched |
| `[load_cell plimsoll]` | still live: `sample_rate 660.0`, `errors 0`, `overflows 0` — identical to the pre-pass reading |
| MCUs | both re-attached: main H743 `v0.13.0-579`, extruder G431 `v0.14.0-7` (the H36 did not get lost in the restart) |
| pin regression check | `klippy.log` has **no** `Config error` / `Unknown config` / `Section ... not found` / `pin ... used multiple` line; klippy reached `ready`, which is only possible after every pin of every MCU resolves |
| `printer.cfg` | sha256 **`3e43061e240058c6e2b50f78379edcca998b2948bf59d6a3de12c2cb6384d214`**, 18196 B — byte-identical to the 13:42 snapshot |
| `moonraker.conf` | `a8a3d4a7…b913c5` (2436 B, was 1830 B), backup `moonraker.conf.bak-20261204-140942` |
| CB1 | no reboot (`uptime` ~1 h), no `1d50:606f` involved, nothing flashed |

## 5. Rollback (all reversible in one step each)

```sh
# 1. remove the Moonraker block
cp -p ~/printer_data/config/moonraker.conf.bak-20261204-140942 ~/printer_data/config/moonraker.conf
# 2. disable the driver modules (klippy does not load them while the config is inert,
#    so this is cosmetic unless/until a config section is enabled)
rm -f ~/klipper/klippy/extras/{cartographer.py,scanner.py,idm.py}
# 3. remove the template
rm -f ~/printer_data/config/cartographer.cfg
# 4. optional: remove the clone
rm -rf ~/cartographer-klipper
# printer.cfg needs no rollback: it was never written.
```

`printer.cfg.bak-20261204-140942` was taken as a safety copy even though `printer.cfg` was not edited;
it is byte-identical to the live file.

## 6. Residual risk

* **A repo-level update can activate nothing by accident, but a *config* edit can.** The modules are
  present; the moment anyone adds an active `[scanner]`/`[cartographer]`/`[probe]` section without
  retiring the eddy, klippy stops at "probe" registration and the printer is dead to Z homing until it is
  commented back out. The template's header says this in the first screen.
* **`~/klipper` now carries three untracked-by-git symlinks and three `.git/info/exclude` lines.** A
  `git clean -xdf` in `~/klipper`, or a reflog-hard-reset, removes the links (not the clone). They are
  re-creatable with the same three `ln -s` commands and there is no `printer.cfg` reference to break.
* **The requirements deviation (§3.2) was the one judgement call in this pass — and it is now APPROVED
  by the orchestrator on the record.** Its two conditions are the ones to keep true: the modules must keep
  import-smoke-testing clean under the existing `klippy-env`, and no device may be treated as present
  until the pip question is settled as its own task with a ShakeTune compatibility check first. If either
  condition stops holding, the deviation is no longer covered by that approval.
* **Moonraker now watches a repo whose `install_script` is not wired.** A future update of that repo will
  show as an update and will restart klipper (managed service) without reinstalling requirements.
* **The 021 question is now slightly more urgent, not less**: the software half of the operator's plan is
  in place, so the only remaining blocker for the swap is the choice of which object owns `[probe]`.
* The pre-existing conditions from 019/020 (H36 USB detach signature, hotend-fan tach PWM-only, the
  13:22:57 shutdown, H743 v0.13 vs host v0.14 skew, duplicate `[filament_switch_sensor]`) are untouched
  by this pass and unchanged.

## 7. Next

Nothing executable remains in Order 5 without the answer to **021 §5**.

* If **(a) swap-in-place** is chosen: comment `[include sovol_eddy.cfg]` + `[probe_eddy_current]`, enable
  one Cartographer block with the real by-id serial, `RESTART`, then `CARTOGRAPHER_CALIBRATE` +
  `BED_MESH_CALIBRATE` before a print. That needs the hardware physically fitted — the board is absent
  today, so (a) can only be *prepared*, not finished.
* If **(b) eddyless-with-a-gap** is chosen: the printer deliberately loses Z homing until the board
  arrives; every mesh/G28 call must be guarded or the machine must be parked.
* If **(c) promote the bed load cell** is chosen: `probe_pressure.py` registers `probe_pressure`, not
  `probe`, so `[bed_mesh]` cannot use it as-is — that option is a code change, not a config edit, and it
  is outside this order.

Order 6 (toolhead-loadcell test macros) stays parked until 3b's ranking says the toolhead wiring is
trustworthy; this pass gives it nothing new to worry about, and the restart did not disturb the H36.
