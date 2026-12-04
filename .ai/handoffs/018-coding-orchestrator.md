# 018 — Coding → Orchestrator

**Orders:** part A of 01a242ae (live config snapshot into `Live Printer/`) and the close-out of
**01a229a5** (USB bring-up of the surviving H36) with evidence.
**State:** both done. **Read-only pass on the printer** — no config edits, no restarts, no motion,
no heating, no flashing. Commit local only (**not pushed**).
**Question for the human:** none.

Operator context given for this order (D-20261204a): the surviving H36 is connected over USB to
the CB1's camera-header port (hub removed, camera disconnected), Klipper runs, and somebody has
already set `[mcu extruder_mcu] serial` on the live box. **Confirmed, and refined, below.**

---

## 1. Part A — snapshot of the live config

Snapshot time **2026-12-04T20:13:18Z** (13:13:18 MST), host `bigtreetech-cb1`, taken through
paramiko SFTP (binary, no line-ending conversion) and verified against `sha256sum` on the printer —
**16/16 files matched, no mismatches**.

Live `printer.cfg` sha256 **`91257d0bbc9ca2055fd01de871b166d987163073cbff74a1fdf24e37e345d057`**
(17 958 bytes).

Target (repo, **untracked**): `Live Printer/config/` + `Live Printer/manifest.tsv` +
`Live Printer/README.txt`.

Include tree walked from `printer.cfg` (recursively; no included file contains a further
`[include]`, so the tree is flat, 16 files, no subfolders):

```
printer.cfg (17958)
mainsail.cfg, timelapse.cfg, Macro.cfg, pause_cancel_macros.cfg, GP3D_Macro.cfg,
shaketune.cfg, Rex_Macros.cfg, camera_macros.cfg, display_macros.cfg, sovol_eddy.cfg,
probe_pressure.cfg, line_purge.cfg, Buzzer.cfg, chamber_macros.cfg, pid_macros.cfg
```
Per-file sizes and hashes are in `Live Printer/manifest.tsv`.

Not in the include tree, therefore deliberately **not** snapshotted: `moonraker.conf`,
`crowsnest.conf`, `KAMP/`, mesh data, `.bak` files and the `printer-YYYYMMDD_HHMMSS.cfg` autosave
copies.

**Git policy proof:**
```
$ git check-ignore -v "Live Printer/README.txt"
.gitignore:17:Live Printer/   "Live Printer/README.txt"
$ git ls-files "Live Printer"   ->  0 entries
$ git status --short            ->  nothing under "Live Printer/"
```
So the folder is ignored, **not** untracked-listed, and nothing under it can be committed by
accident. `Live Printer/README.txt` states the branch policy (live config has branched from the
zero repo — never merge, never `git add`).

## 2. Part B — bring-up evidence (01a229a5)

### 2.1 `/dev/serial/by-id/` — the device is there
```
$ ls -l /dev/serial/by-id/
lrwxrwxrwx 1 root root 13 Dec  4 12:56
  usb-Klipper_stm32g431xx_470062000B50475531373820-if00 -> ../../ttyACM0
```
Serial number in the name: **`470062000B50475531373820`** — *not* the dead unit's
`240030000C50475531373820`, i.e. this is the surviving board.

### 2.2 `lsusb` / `lsusb -t` — it is a Klipper CDC device, behind the camera-header hub
```
Bus 008 Device 002: ID 1a86:8091 QinHeng Electronics USB HUB
Bus 008 Device 007: ID 1d50:614e OpenMoko, Inc. stm32g431xx
/:  Bus 008.Port 001: Dev 001, Class=root_hub, Driver=ohci-platform/1p, 12M
    |__ Port 001: Dev 002, If 0, Class=Hub, Driver=hub/4p, 12M
        |__ Port 004: Dev 007, If 0, Class=Communications, Driver=cdc_acm, 12M
        |__ Port 004: Dev 007, If 1, Class=CDC Data, Driver=cdc_acm, 12M
```
* VID:PID is **`1d50:614e` = Klipper CDC**, not `1d50:606f` (Katapult). Nothing to flash here.
* Physically it goes through one 4-port hub (`1a86:8091`) that is soldered/wired on the
  camera-header path — so "plugged directly into the camera header" is right at the connector, and
  the electrical path has exactly one hub hop. No external hub is in play.
* Other USB devices present: `1d50:606f gs_usb` on bus 5 (the CB1's own CAN adapter — **do not
  flash**, per standing rule), `040a:2814` HID composite on bus 7 (touchscreen/HID, not the
  camera), and **no UVC/video device at all** → camera really is disconnected.

### 2.3 The live `[mcu extruder_mcu]` section
`~/printer_data/config/printer.cfg` lines 34-40:
```
[mcu extruder_mcu]
#canbus_uuid: #6122dd58c7b9 #orig c3fae49bb209
serial: /dev/serial/by-id/usb-Klipper_stm32g431xx_470062000B50475531373820-if00
...
# serial: stays commented until 01a229a5 identifies the by-id path.   <-- STALE
```
Parsed live value (Moonraker `configfile`): `{"serial": "/dev/serial/by-id/usb-Klipper_stm32g431xx_470062000B50475531373820-if00"}`, `canbus_uuid` absent.

### 2.4 Klipper / klippy.log — handshake, version, and **ready**
```
$ systemctl is-active klipper            -> active
$ systemctl show klipper -p NRestarts …  -> NRestarts=0
```
```
MCU 'extruder_mcu' config: CLOCK_FREQ=170000000 INITIAL_PINS=PA2 MCU=stm32g431xx
    RESERVE_PINS_USB=PA11,PA12 RESERVE_PINS_crystal=PF0,PF1 …
MCU 'extruder_mcu' kconfig: CONFIG_LOW_LEVEL_OPTIONS=y CONFIG_MACH_STM32=y
    CONFIG_MACH_STM32G431=y CONFIG_STM32_FLASH_START_0000=y CONFIG_STM32_CLOCK_REF_12M=y
    CONFIG_INITIAL_PINS="PA2"
Loaded MCU 'extruder_mcu' 143 commands (v0.14.0-7-ge6c3e65f / gcc …)
Configured MCU 'extruder_mcu' (1024 moves)
Extruder max_extrude_ratio=24.945101
```
* `CONFIG_STM32_FLASH_START_0000` ⇒ **direct USB Klipper firmware, no bootloader offset**
  (matches what was flashed on 2026-11-28; bootloader builds would say `_2000`).
* Host and toolhead MCU are the **same build** (`v0.14.0-7-ge6c3e65f`).
* `INITIAL_PINS=PA2` is expected: PA2 is the CAN/USB mux strap on the H36 V2.
* Moonraker: `state: "ready"`, `state_message: "Printer is ready"`,
  `software_version: v0.14.0-7-ge6c3e65f-dirty`, `process_id 515`.
* The two failed attempts in the same log (`12:50:59`, `12:51:05`) are the pre-connection state;
  the successful session starts `12:56:11` — the same minute the `/dev/serial/by-id` link was
  created, i.e. the box was rebooted with the cable attached and Klipper picked the MCU up on its
  own. **Uptime at check time: 12 min, 1 user** (CB1 has no RTC, so boot-time wall stamps and the
  post-NTP clock disagree by ~15 min; the *ordering* is what matters and it is consistent).

### 2.5 Moonraker query (no motion, no heating, no homing)
```
toolhead:  homed_axes "", position [0,0,5,0], max_velocity 1200, max_accel 7310
extruder:  temperature 27.33, target 0.0, power 0.0, can_extrude false, pressure_advance 0.025
load_cell plimsoll: sample_rate 660, errors 0, overflows 0, is_calibrated false
neopixel toolhead_leds: 3 colour entries -> chain_count 3 confirmed on hardware
```
`webhooks`/`printer.info` answered, so the MCU link is genuinely up (a dead MCU would leave
Klipper in `error`/`startup` with a `MCU 'extruder_mcu' shutdown` state message).

**01a229a5 acceptance is met:** the surviving H36 is enumerated as
`usb-Klipper_stm32g431xx_470062000B50475531373820-if00`, `serial:` is set to that exact path,
Klipper handshakes and reaches **ready**, and a live object query answers. Nothing was edited,
restarted or reflashed in this pass.

## 3. Who set the serial — what the evidence says

| when | artefact | fact |
|---|---|---|
| 2026-11-29 21:49 | `printer.cfg.bak-20261129-214940` (my backup, 16 953 B) | `serial:` **commented**, and it pointed at the *dead* unit `240030000C50475531373820` |
| 2026-12-02 22:32 | `printer-20261202_231020.cfg` (17 955 B, Klipper's pre-`SAVE_CONFIG` copy) | `serial: …470062000B50475531373820-if00` **already uncommented and correct** |
| 2026-12-02 23:10 | `printer.cfg` mtime, 17 958 B | `SAVE_CONFIG` rewrote the file (hotend PID moved into the autosave block) |
| 2026-12-03 13:24 | `Buzzer.cfg` (20 564 B) created | new include, `[include Buzzer.cfg]` added to `printer.cfg`, plus LED macros |

So the serial was hand-set **between 2026-11-29 21:52 and 2026-12-02 22:32**, i.e. by the operator
(or by whatever session the operator was driving) — not by any Coding task in this repo, and not by
the 11-29 H36 audit (which left the whole `[mcu extruder_mcu]` block without an active `serial:`).
The file itself records no author. **By whom: operator side, not determinable beyond that.**

## 4. What is actually live (for the record)

* 205 live config sections (Moonraker `configfile`), two MCUs both connected:
  * `[mcu]` = CB1 mainboard STM32H743, `CANBUS_BRIDGE=1`, `canbus_uuid 570424c137dd`, over the
    internal can0 (`gs_usb`). Its firmware is **v0.13.0-579-g6416d3e2** — older than the host's
    v0.14.0-7; it works today because the protocol still matches, but a future host update can
    break it (see §5).
  * `[mcu extruder_mcu]` = the H36 V2 G431 over USB, v0.14.0-7 (see §2).
* `[load_cell plimsoll]` is **live** at `printer.cfg:497-505` (cs PA14, drdy PA1, sclk PB7,
  mosi PA13, miso PA15, gain 128, sample_rate 660) — the PA13 answer from 01a22aa2 is in production
  and reports `errors 0 / overflows 0`; not calibrated yet.
* `[probe_eddy_current eddy]` (from `sovol_eddy.cfg`) is **still the active probe**, and `bed_mesh`
  was generated with its offsets — so G28 works only as long as the eddy model fits. `[probe]` is
  not the load cell; `[load_cell_probe]` does not exist on the box.
* Hotend PID was calibrated on this machine (`printer.cfg` autosave block); `[extruder] control`
  in the main body is commented out because `SAVE_CONFIG` owns it. Do not "helpfully" restore it.
* `[neopixel toolhead_leds]` shows **3** pixels — the operator's "3 LEDs" is confirmed.

## 5. Facts worth knowing (observed, not changed)

1. **Stale comment** at `printer.cfg:40`: `# serial: stays commented until 01a229a5 identifies the
   by-id path.` It sits directly under a working `serial:` line and will mislead the next reader.
   Left as found (read-only pass).
2. **Mainboard MCU firmware is a version behind** the host (v0.13.0-579 vs v0.14.0-7). Harmless
   now; if `klipper` is ever updated, the H743 will refuse to connect until it is re-flashed over
   CAN — which is exactly the path this project keeps off-limits. Flag before updating Klipper.
3. **CAN bus is error-passive with a growing `tx_error`** on `canstat_mcu` (no CAN nodes exist;
   CAN was abandoned by D-20261128b). Cosmetic noise, pre-existing, not touched.
4. The camera is genuinely absent (no UVC device); the `040a:2814` HID composite is the
   touchscreen. Crowsnest errors are therefore expected — no action.
5. `[filament_switch_sensor filament_sensor]` is still declared twice in `printer.cfg` (pre-existing
   trap from 01a22aa2 §5; harmless, merges).

## 6. Residual risk

* The snapshot is a point-in-time copy; the live box keeps being edited by hand (Buzzer.cfg and the
  LED macros appeared on 12-03, i.e. after the previous audit). Re-snapshot when the config moves
  and treat `Live Printer/` as evidence, never as a source of truth to merge.
* Bring-up was validated as "Klipper is ready and objects answer" — **no motion was commanded and
  no heater was energized** in this pass, so `G28`/extrusion/heat are still unproven by me (the
  operator reports Y homing works).
* `[probe]` = eddy while the toolhead carries no eddy probe is an unresolved hardware/config
  mismatch from the previous task; it did not bite today because nothing probed.
* If the camera header hub ever gets flaky again, the by-id path is stable (serial-number based),
  so a re-enumeration on a different bus still resolves.

## 7. Next candidates (not started, not mine to choose)

1. Re-point the probe at the load cell (`[load_cell_probe]`, needs `sovol_eddy.cfg` retired) — the
   natural successor to 01a22aa2 §9.
2. Clean the stale `[mcu extruder_mcu]` comment and decide about the mainboard firmware/host
   version skew before any Klipper update.
3. Re-snapshot `Live Printer/` after any config change.
