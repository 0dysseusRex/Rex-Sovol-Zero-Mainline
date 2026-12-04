# Handoff 021 — Coding → Orchestrator

**Task:** `01a242ae-a532-7762-86ae-d5f6d0f4be4c` (Order 5) — remove eddy + install Cartographer V4 (USB mode).
**Date:** 2026-12-04 (MST) · host `192.168.1.250` · Klipper `v0.14.0-7-ge6c3e65f` (`Klipper3d/klipper` HEAD `e6c3e65f` 2026-11-14 + local rapid_scan patches)
**State:** **STOPPED before any edit.** Nothing on the CB1 was changed: no config edit, no backup taken
(nothing to back up), no clone into position, no `RESTART`, no flashing. Task left `in_progress`.
**Question for the human:** **YES — one, in §5.** This is the stop condition the order itself defines.

---

## 1. Bottom line

**The eddy IS the Z probe today, so the order's constraint is contradicted by the machine.**
`printer.probe` is named **`probe_eddy_current eddy`**, and `[stepper_z] endstop_pin` is
`probe:z_virtual_endstop` — i.e. G28 Z, the bed mesh, the G28 macro and four other macros all run on the
eddy. The bed load cell is **not** a `probe`: it is a separate object (`[probe_pressure]`, chip
`probe_pressure`) that only the dedicated macros call, and it cannot satisfy `[bed_mesh]` at all.

So "remove the eddy, keep Z probing intact" cannot both be done. Removing the eddy **today**, with the
Cartographer hardware absent, leaves the printer with **no `probe` object → klippy will not reach `ready`**
and Z homing/meshing are gone until the Cartographer is physically installed.

I stopped per the order's own instruction ("if eddy is what provides Z probing today, STOP and ask").

## 2. The decisive evidence (read-only)

| fact | evidence |
|---|---|
| `probe` object today = the eddy | Moonraker `printer.objects.query?probe` → `"name": "probe_eddy_current eddy"` |
| Z homing depends on it | `printer.cfg:168` → `endstop_pin: probe:z_virtual_endstop` (inside `[stepper_z]`) |
| the mechanism | `probe_eddy_current.py:732` calls `probe.HomingViaProbeHelper(config, self._descend_z)`; `probe.py:209-215` registers chip **`probe`** and implements only `z_virtual_endstop` (probe.py:238-243) |
| nothing else can supply `probe` | there is **no `[probe]` section anywhere** in the 16-file include tree; `probe_pressure.py` registers chip **`probe_pressure`** (`register_chip`), not `probe` |
| `[bed_mesh]` hard-requires `probe` | `bed_mesh.py` calls `lookup_object("probe")` at **three** sites (grep it), with no fallback path |
| no Cartographer present | `lsusb` = `1d50:606f` H743 CAN bridge, `040a:2814` Kodak device, `1a86:8091` hub, `1d50:614e` H36. Nothing else. |
| the mesh is a *scan* today | `[bed_mesh]` lives in `sovol_eddy.cfg` and `BED_MESH_CALIBRATE` is overridden with `METHOD=rapid_scan`; this fork's `bed_mesh.py` carries a `RapidScanHelper` and only takes the scan path when the probe *can* scan |

**The config itself already says this** (`printer.cfg:476-478`, the commented Cartographer block):

> `# Requires (a) its by-id serial and (b) retiring [probe_eddy_current eddy] in`
> `# sovol_eddy.cfg - Klipper allows only one probe. Enable by uncommenting.`

and `printer.cfg:496-497`:

> `# Probes: [load_cell_probe] (exact name) is the next step and is exclusive with`
> `# [probe_eddy_current eddy] / [probe].`

So the intended end state was always **eddy out, Cartographer in** — a *swap*, not a removal with a gap.

## 3. Blast radius if the eddy is removed as written

| # | what breaks | where |
|---|---|---|
| 1 | `probe:z_virtual_endstop` unresolvable → **klippy errors at MCU setup, never reaches `ready`** | `printer.cfg:168` |
| 2 | `[bed_mesh]` cannot load (`lookup_object("probe")`) | `sovol_eddy.cfg` (the whole `[bed_mesh]` block lives there) |
| 3 | **every `G28` throws** — the override indexes the eddy's settings: `{% set eddy = printer.configfile.settings['probe_eddy_current eddy'] %}` → KeyError | `Macro.cfg:61` (macro at :52-74) |
| 4 | print-start flow dies at its first step (eddy homing + eddy mesh) | `Macro.cfg:204-260` |
| 5 | TAP/scan helpers, `SET_Z_FROM_PROBE`, `_RELOAD_Z_OFFSET_FROM_PROBE`, `_ADJ_SCAN_FROM_TAP` | `sovol_eddy.cfg` (the whole file) |
| 6 | `EDDY_CALIBRATE_PREP`, `EDDY_CALIBRATE_LOADCELL`, `[eddy_loadcell_calibrate]` (a custom extra that needs `chip: eddy`) | `sovol_eddy.cfg:83-…` |
| 7 | display menu entries "Eddy Cal Prep", "Eddy Cal (Load Cell)" | `display_macros.cfg:230-242` |
| 8 | `[axis_twist]` — uses both the eddy and the load cell | `probe_pressure.cfg:80-99` |
| 9 | the saved `#*# [probe_eddy_current eddy]` autosave block (calibration data) becomes orphaned | `printer.cfg:558` |
| 10 | `[force_move] enable_force_move: True` exists only for `EDDY_CALIBRATE_PREP` | `printer.cfg:96-98` |

**Why "point stepper_z at the bed load cell instead" does not rescue it either:**

* `probe_pressure.py` *does* implement a `z_virtual_endstop` endstop chip (it has its own
  `setup_pin(..., 'z_virtual_endstop')`), so `endstop_pin: probe_pressure:z_virtual_endstop` would home Z.
  **But**
* `[bed_mesh]` still needs an object registered as `probe`, and `probe_pressure` registers
  `probe_pressure`. Mesh would have to be dropped or a shim written — that is module work, not config.
* **Safety:** `[safe_z_home] home_xy_position: 76.2,76.2` (printer.cfg:91), while `probe_pressure.cfg`
  states the cell sits under **~X25 Y20** and warns of "hard crash at extremes". Homing Z on the load cell
  without moving `home_xy_position` to the cell would drive the nozzle into the bed at the centre.

## 4. What is already verified for part (B), so the answer can be acted on immediately

* **Upstream repo is `https://github.com/Cartographer3D/cartographer-klipper`** (the name in the order,
  `esoterical/Cartographer3D`, does not exist). Reachable from the CB1 over **git** (wget-style access was
  the flaky one, as suspected). Default branch `master`, HEAD `d8fbed7` 2026-03-19, *"Fix Klipper v0.13
  API change: register_response → register_serial_response"*. Top level has `install.sh`,
  `cartographer.py`, `scanner.py`, `idm.py`, `tempcalib.py`, `requirements.txt`.
* **Python deps for USB mode are already satisfied**: `klippy-env` has **pyusb 1.3.1** and
  **pyserial 3.4**.
* **Nothing Cartographer-related is installed**: no `cartographer.py` / `scanner.py` in
  `klippy/extras/`.
* `moonraker.conf` already carries three `[update_manager ...]` blocks (Klippain-ShakeTune,
  klipper_tmc_autotune, led_effect) — a fourth is the established pattern on this box.
* The config placeholder for the hardware is already written and commented at `printer.cfg:476-488`
  (`[mcu cartographer]` with a by-id serial + `[probe] pin: cartographer:PA3`).
* A throwaway metadata-only clone sits at `/tmp/cg_probe` (132 KB, `--no-checkout`) from the reachability
  test; /tmp is cleared on reboot and it is not referenced by anything.
* **Permission gap:** the install writes `cartographer.py` + `scanner.py` into
  `~/klipper/klippy/extras/` and touches `moonraker.conf` + `klippy-env`. Earlier handoffs put
  `~/klipper/extras/` off-limits without explicit permission, so I did not do it.

## 5. Question for the human (one)

> **The eddy is the Z probe (G28 Z + bed mesh + 10 other things). With no Cartographer fitted, removing it
> strands the printer. Which do you want?**
>
> **(a) Swap-in-place (recommended).** Install the Cartographer *software* now, but **keep the eddy as the
> live probe**; remove the eddy in the same edit that enables `[mcu cartographer]` + `[probe]` once the
> hardware is in. Nothing is ever probe-less. *(This also needs your permission to write
> `cartographer.py`/`scanner.py` into `~/klipper/klippy/extras/` and add a `[update_manager]` block to
> `moonraker.conf` — both were off-limits without your say-so.)*
>
> **(b) Eddyless now, accept the gap.** Remove the eddy today exactly as ordered and accept that klippy
> cannot start / Z cannot home / no mesh until the Cartographer arrives. I would then have to comment out
> `[stepper_z] endstop_pin`, `[bed_mesh]`, the `G28` macro and 6+ macros — a much bigger edit than "remove
> the eddy", and it must not be left that way across a power cycle without you knowing.
>
> **(c) Promote the bed load cell instead.** `endstop_pin: probe_pressure:z_virtual_endstop` **plus**
> `home_xy_position` moved to ~X25 Y20 **plus** dropping (or shimming) `[bed_mesh]` — because
> `probe_pressure` registers chip `probe_pressure`, not `probe`. Real functional change to Z homing, and it
> touches the load-cell code the order says to keep "intact and unmodified".

My recommendation is **(a)**: it is the only option that delivers the operator's actual goal (Cartographer
Z probing) without a window in which the printer cannot home.

## 6. What I did not do

No `{include}` removal, no file retirement, no `printer.cfg` / `Macro.cfg` / `sovol_eddy.cfg` edits, no
`moonraker.conf` edit, no clone into place, no `klippy/extras` additions, no venv changes, no `RESTART`,
no `SAVE_CONFIG`, no motion, no probing, no flashing, no `git push`. The only files I created on the CB1
are the throwaway `/tmp/*.sh` probes and `/tmp/cg_probe` (metadata-only clone).

## 7. Residual risk / notes

* The live config is unchanged and consistent with `Live Printer/` (printer.cfg sha256
  `3e43061e240058c6e2b50f78379edcca998b2948bf59d6a3de12c2cb6384d214` from handoff 020) — **no snapshot
  refresh is needed for this handoff**.
* If the answer is (a), the Cartographer install is a *module* change, not a config change: after it,
  `RESTART` must still reach `ready` **with the eddy still live** — that is the checkpoint that proves the
  new code is inert before any config swap happens.
* The `[load_cell_probe]` route mentioned at `printer.cfg:496-497` is a *toolhead Plimsoll* probe, not the
  bed load cell, and that cell has never been calibrated (see the 01a22aa2 audit) — it is not a drop-in
  substitute for a Z endstop today.
* `[axis_twist]` and the `probe_pressure` macros are the operator's custom layer; anything that removes
  the eddy touches them and should be re-reviewed with him, not patched blind.

Docs committed with this handoff: this file, the `.ai/IMPLEMENTATION_REPORT.md` block, the
`F:\AionUi\infra\SPEND.md` row. **No config, no `Live Printer/`, no specs, no reviews.** Local commit
only; nothing pushed.
