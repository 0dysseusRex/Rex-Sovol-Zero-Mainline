# CAN topology — observed truth (read-only pull, 2026-12-13/14)

Order `01a272d5` (lead), operator pivot **D-20261208z**. Everything below is observed on
`192.168.1.250` over SSH, the same day. **Read-only: nothing was uploaded, applied,
restarted, or flashed.** Raw dumps live next to this file:

| raw file | what it is |
|---|---|
| `live-survey.txt`, `live-survey-2.txt` | first two batches: shas, klippy pid, CAN driver/state/counters, node scan, USB tree, Moonraker state |
| `live-survey-3.txt` | last session's MCU connect order, session count, `can0` bootstrap files |
| `live-survey-4.txt` | USB identity, `can0` counters, `canbus_query`, `Loaded MCU` history |
| `live-survey-5.txt` | klipper source: where `CANBUS_BRIDGE` comes from; G0B1 build config |
| `live-survey-6.txt` | `mcu.py` / `usb_canbus.c` context, `can0` TX counters |
| `live-survey-7-crossrefs.txt` | cross-file impact check (`extruder_mcu:`, `load_cell`, `scanner`) |
| `live-survey-8-canifaces.txt` | **addendum:** is `can0` the only CAN interface? all CAN netdevs, drivers, sysfs paths, timing, kernel messages, modules |
| `live-capture-raw.txt` | the full ENV section + the four configs verbatim |
| `printer.cfg`, `cartographer.cfg`, `probe_pressure.cfg`, `Macro.cfg` | byte-exact copies, sha256-verified against the live files |

Host clock reads `2026-12-14T04:39:42Z`; the operator's local date is **2026-12-13** (MST).

---

## 1. Config surface — no drift

| file | bytes | mtime (host local) | live sha256 | expected | verdict |
|---|---|---|---|---|---|
| `printer.cfg` | 18456 | 2026-12-08 00:06:51 | `6263e5de…` | `6263e5de…` | **match, no drift** |
| `cartographer.cfg` | 4282 | 2026-12-07 23:25:09 | `22b052eb…` | `22b052eb…` | **match, no drift** |
| `probe_pressure.cfg` | 3719 | 2026-12-08 00:03:15 | `fa8e0c47…` | `fa8e0c47…` | **match, no drift** |
| `Macro.cfg` | 8616 | 2026-12-04 18:53:55 | `d6f70567…` | (not pinned) | unchanged since 12-04 |

No `SAVE_CONFIG` has fired since 2026-12-08, so nothing was silently rewritten: the four
copy-outs are byte-identical to the live files (sha256 re-verified after extraction, see
the `sha256sum` line at the top of `live-capture-raw.txt`).

`[mcu]` carries `canbus_uuid: 570424c137dd` and has done since **2026-07-24** — the
mainboard was already on CAN long before this pivot; it is not part of the migration.

## 2. Why klippy is in `error` right now (this is NOT the CAN work)

```
{"result":{"state":"error",
 "state_message":"mcu 'scanner': Unable to connect\n… Error configuring printer\n",
 "process_id":510, …,
 "software_version":"v0.14.0-7-ge6c3e65f-dirty"}}
```

Last session (`Start printer at Sun Dec 13 19:48:07 2026`), connect order:

```
mcu 'mcu': Starting CAN connect
Loaded MCU 'mcu' 140 commands (v0.13.0-579-g6416d3e2 …)
mcu 'scanner': Starting serial connect
mcu 'scanner': Unable to open serial port: … /dev/serial/by-id/usb-Klipper_stm32g431xx_4F0028001850303655333520-if00: No such file or directory   (×18)
                             →  mcu 'scanner': Unable to connect
```

So: **`[mcu]` connected fine over CAN. `[mcu scanner]` is on a dead USB by-id path** —
the Cartographer V4 is currently not on USB at all (`/dev/serial/by-id/`, `/dev/ttyACM*`,
`/dev/ttyUSB*` do not exist). `extruder_mcu` never got attempted because its section comes
after `scanner` in the merged config.

Consequence for the window: **the printer cannot start today regardless of the toolhead**,
and the reason is the probe's transport, not the EBB36. See `APPLY.md` for the two legal
upload sequences.

## 3. What `can0` actually is — the observed truth

`ip -d link show can0`:

```
can0: <NOARP,UP,LOWER_UP,ECHO> mtu 16 qdisc pfifo_fast state UP mode DEFAULT group default qlen 128
    can state ERROR-ACTIVE restart-ms 0
    bitrate 1000000  sample-point 0.750
    re-started bus-errors arbit-lost error-warn error-pass bus-off
      0          0          0          0          0         0
```

* driver **`gs_usb`**, `parentbus usb`, USB link **12 Mbit/s (ohci)**, `parentdev 8-1:1.0`
  / `platform-5101400.usb-usb-0:1:1.0`
* `networkctl` model string: `Geschwister Schneider CAN adapter` (that is just gs_usb's
  generic name for the USB id, **not** a Schneider product)
* USB identity: **`1d50:606f`**, `Product: stm32h743xx`, `Manufacturer: Klipper`,
  `SerialNumber: 33003C001851333232373631`

**Verdict: the CAN interface is provided by the printer's own STM32H743 mainboard running
Klipper's USB-CAN-bridge build. It is neither a CB1 built-in CAN controller nor an external
USB-CAN dongle.** `lsusb -d 1d50:` on the box lists exactly one device, so there is no
second adapter hiding anywhere.

### The H743 is simultaneously the bridge *and* a live CAN node

The two facts look contradictory until you read the source. klippy's own log for `[mcu]`:

```
mcu 'mcu': Starting CAN connect
MCU 'mcu' config: … CANBUS_BRIDGE=1 … MCU=stm32h743xx …
                   RESERVE_PINS_CAN=PB8,PB9  RESERVE_PINS_USB=PA11,PA12
                   INITIAL_PINS=!PE11,!PB0
```

* `CANBUS_BRIDGE` is declared by the bridge firmware itself —
  `src/generic/usb_canbus.c:21` → `DECL_CONSTANT("CANBUS_BRIDGE", 1);`
* klippy consumes it at `klippy/mcu.py:724` → `_is_mcu_bridge = True`, which only changes
  *how klippy restarts that MCU* (it must not pull the USB link out from under its own
  `can0`), not whether it is an MCU.

So the H743 answers `[mcu]` **at `canbus_uuid: 570424c137dd` over CAN**, while also acting as
the host's `can0` interface over USB (`RESERVE_PINS_CAN=PB8,PB9` = its FD-CAN pins). One
board, two roles, no second device. **Do not power-cycle or re-flash it to "fix CAN" — that
MCU is the transport for everything else.**

Version skew (record, don't alarm): MCU `v0.13.0-579-g6416d3e2`, host
`v0.14.0-7-ge6c3e65f-dirty`. The handshake succeeded and printed 140 commands, so the
command set matches; this is the pre-existing state, unchanged by the pivot.

## 4. Nodes on the bus

```
Found canbus_uuid=7e6b0e05d61f, Application: Klipper
Found canbus_uuid=cd2e6e579199, Application: Klipper
Total 2 uuids found
```

* **`cd2e6e579199` = BTT EBB36 Gen2, the new toolhead board** (`[mcu extruder_mcu]` target).
* **`7e6b0e05d61f` = EBB42 — DO NOT TOUCH, DO NOT CONFIGURE.** Reserved role (operator,
  D-20261208z): chamber heater control + recirculating HEPA filter. It shares this bus, so
  it will appear in every scan; it is not licence to address it.
* `mcu` (`570424c137dd`) is absent from the scan **by design**: klippy holds it, and a
  claimed Klipper node stops answering `CMD_QUERY_UNASSIGNED`. The list is "nodes nobody
  owns yet", not "nodes on the wire".

Both EBB nodes report `Application: Klipper` (not Katapult), so both are in their
application, not sitting in the bootloader.

## 5. USB side of the toolhead — empty, as expected

`/dev/serial/by-id/`, `/dev/ttyACM*`, `/dev/ttyUSB*`: none exist. The H36 is off, the
Cartographer V4 is off, and no toolhead USB hub is in play. This is exactly the topology
the pivot creates: **there is no CB1→toolhead USB cable left to detach.**

## 6. Bus health / counters

* host `can0`: **ERROR-ACTIVE**, `re-started / bus-errors / arbit-lost / error-warn /
  error-pass / bus-off` all **0**; rx/tx frames advancing quietly (+17 rx / +5 tx over the
  sampling window).
* The historical `tx_error` / error-passive storm was read from klippy's
  `canbus_stats mcu`, i.e. the **H743's own peripheral**, not host `can0`. It could not be
  re-read this session: `canbus_stats` needs a live klippy, and klippy is in `error` on the
  scanner (see §2). **So: no claim of improvement on that counter — it is simply unmeasured
  today.** Host-level counters are clean, which is the part a real ACK partner *would* show.
* `candump` is **not installed**, and only `ip` is available; the node scan plus the klippy
  log stand in for the quiet-bus sample (both were allowed by the order text).

## 7. How `can0` comes up

The only CAN bootstrap artifact on the box is
`/etc/systemd/network/25-can.network` (65 B, root, dated 2026-07-19) with a `[CAN]` section
at line 4. The interface is up at 1 000 000/0.750 this boot, so the file is being applied.
**Which manager applies it was not proven by this pull (UNKNOWN, harmless)** — the effective
link parameters are what the migration depends on, and those are pinned above.

## 8. What this means for the window

1. Nothing about the CAN topology needs changing. It is up, error-free, and already carries
   the mainboard plus both EBB boards. **Physically (`D-20261209a`):** both EBB boards land in
   the **mainboard's own CAN screw terminals** — there is no separate USB-CAN adapter box, the
   mainboard *is* the bridge — so the chain is mainboard-terminal → EBB42 → EBB36. Ferrules,
   H→H/L→L on both boards, and the 120 Ω end-of-chain meter check are in
   `../ebb36-can-repin-map.md` §1.1 (ferrule **size is UNKNOWN** — not documented in any
   source fetched for this order, so it is measured, not guessed).
2. `[mcu extruder_mcu]` is the only section that has to move: `serial:` → `canbus_uuid:
   cd2e6e579199`, plus the pin renames (`ebb36-can-repin-map.md`), plus parking
   `[load_cell plimsoll]` (its pins died with the H36).
3. The Cartographer's CAN move is **optional and later**. Its `[mcu scanner]` line is
   prepared in `cartographer.cfg.proposed` but must stay commented until the V4 actually
   has a CAN uuid — which does not exist yet.
4. Standing rule restated: **nothing in this pack is pushed anywhere, and the chamber
   (EBB42) code never leaves this machine.** Local commits only.

---

## 9. Addendum — operator follow-ups (same session, `live-survey-8-canifaces.txt`)

Two operator points came back after the first report; both are now folded into
`../../ebb36-can-repin-map.md` §1.1/§1.2. The evidence for the first one is this section.

### 9.1 `can0` is the only CAN interface on the box

`ip -br link show type can` → **`can0` alone**. `/sys/class/net` holds no other `can*` device, the only
CAN-related modules are `gs_usb` / `can_dev` / `can_raw` / `can` (no `sun4i_can`, no `m_can`), and
`dmesg` shows `gs_usb 8-1:1.0: Configuring for 1 interfaces` at boot. Its sysfs path is
`/sys/devices/platform/soc/5101400.usb/usb8/8-1/8-1:1.0` — the CB1's USB2 host controller, port 1.

So the wording "the CB1 built-in adapter's `can0` bus" and "the same bus the H743 main MCU lives on"
describe **one and the same interface**: there is no second, built-in CAN controller to distinguish.
The observed truth stands — the driver is `gs_usb`, and the device on the other end of that USB link is
the H743 mainboard in bridge mode. `can0` clock 48 MHz, `bitrate 1 000 000`, sample-point 0.750,
`tq 62 prop-seg 5 phase-seg1 6 phase-seg2 4 sjw 2 brp 3`.

### 9.2 Three nodes, and the unconfigured one is harmless

Mainboard (`570424c137dd`, owned by klippy) + EBB42 (`7e6b0e05d61f`, present, **no `[mcu]` entry**) +
EBB36 (`cd2e6e579199`, the target). An unconfigured Klipper CAN node **idles**: the protocol is
request/response, it has nobody polling it, so it consumes no bandwidth and answers only bus queries.

The useful part is what it proves: **`bus-errors 0`, `error-warn 0`, `error-pass 0`, `bus-off 0`.** A
node at the wrong bitrate would be flooding error frames and pushing the bus into error-passive — it is
not, so the EBB42 is on the right speed and is not disturbing anything. Leave it alone.

Termination is now worth a glance rather than an assumption, because three nodes sit on one wire. **Settled by
operator measurement + model H-A (2026-12-13, `D-20261209f`):** the **OBH432 mainboard exposes no user-facing
termination jumper/switch/resistor**, and the operator's readings are explained by a **mainboard-internal 120 Ω that
is switched IN while the heater plug is EMPTY and OUT while it is OCCUPIED** (insertion-switched). All four readings
pass: (1) both EBBs, both jumpers, plug occupied ⇒ 120‖120 = **60 Ω**; (2) one jumper out, plug occupied ⇒
**120 Ω** (both nodes still enumerated); (3)/(4) only EBB36 wired, plug empty ⇒ internal ON, 120‖120 = **60 Ω**.
**No model other than a hidden, plug-toggled third 120 Ω explains {60, 120, 60}**; the earlier "unreconciled / probe
artefact" guesses are withdrawn. As-built state (**both EBB jumper-120s fitted → ~60 Ω**) is correct **under either
model**, so nothing changes on the machine. The card carries a falsifiable two-test matrix (~10 s each, power off)
and flags one residual UNKNOWN: whether the internal circuit lives **only on the heater jack** — if so, our
EBB36-in-the-toolhead-jack case relies on **EBB42 terminating end-1 from beside the terminals**, which is what the
card already says. Full text: map card §1.1/§1.1.1.

### 9.3 HE0 screw terminals and ferrules

BTT's own note (`bttwiki.txt`, hotend section): *"The heater output uses drop-down, pressure plate type
screw terminals. Please do not use wires with soldered ends for this connection as it could cause a
poor connection if the solder creeps with time."* → **crimped ferrules are exactly right; tinned/soldered
ends are explicitly wrong.** Pitch, part marking and rated conductor range are **not published** in the
wiki (no spec table) and not in the schematic's text layer, so the map card gives the ferrule
recommendation by **conductor size** (18 AWG ≈ 0.82–1.0 mm² → **AI 1.0-6**; 16 AWG ≈ 1.31 mm² →
**AI 1.5-6**) and tells the operator to measure the pitch rather than trust a guessed part number.
Full text: map card §1.2.

