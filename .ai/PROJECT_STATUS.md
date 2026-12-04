---
owner: orchestrator
spec_gate: closed
state: APPROVED
---

# Project status

State: ACTIVE — five operator work orders queued (D-20261204a)

Now: Coding — ORDER 5 dispatched (eddy removal + Cartographer V4 software, task 01a242ae…be4c). ORDER 3b DONE (019 §8 revision-2026-12-04b, commit f184941): the push event at 13:22:57 = the H36 DETACHED AND RE-ATTACHED from the USB bus by itself (kernel 8-1.4 disconnect → new device, same firmware, never in bootloader); CB1 stayed up, main MCU seq-clean (5869/5869), and CRUCIALLY stepper_x/y did NOT latch uv_cp this time (only stepper_z's stale reset bit) → 019's "not USB" verdict is SUPERSEDED for this event. REVISED RANKING: AH1 toolhead USB-path intermittency (receptacle/cable/camera-header plug through drag chain) HIGH new #1; AH2 toolhead 24 V feed intermittency → MCU reset → identical USB signature HIGH (only fault unifying both events; logs can't distinguish AH1/AH2); AH3 Plimsoll harness / 3V3 short MEDIUM new (trigger is a push on the cell itself); AH4 rail sag med-low demoted; AH5 PB3 endstop low demoted; firmware very low. Recovery note: plain RESTART was NOT enough — needed FIRMWARE_RESTART. MITIGATION for operator regardless of root cause: give toolhead USB a dedicated strain-relieved run, not the camera-header port (never meant for a moving loom). Operator gates open: (Q-020§9) fan spinning? 2 or 3 wires? FAN0 header + 24 V jumper. (Q-019b§8) did 13:22:57 match the push moment? (Q-order5-premise) live config shows [probe] = probe_eddy_current and NO [load_cell_probe] exists on the box — operator's "bed-loadcell Z probing" premise must be reconciled before eddy removal can complete; stop-and-ask clause armed in the task.
DONE since last status: 01a22a9f (handoff 016, commit a0529d6) — roam flap root-caused (netplan had been rewritten to repeater SSID "CIA TRUCK" from operator side + guard v2.1 ordering bug), BSSID pin 14:21:03:35:e0:b0 deployed, guard v2.2, reboot reaches .250 in 23.5 s. LANDMINE: CB1 wired port is **end0**, netplan says eth0 → Ethernet migration DEFERRED until cable live (accepted, D-20261129j). 01a22aa2 (handoff 017, commits 4948398/9e6c015/fef0391) — pin audit DELIVERED + live config built (D-20261129k): definitions file proven to be the V1/G0B1 pinout; V2 pin numbers shipped (IO.2=PB5, IO.0=PB3, HE0=PB13, TE0=PA3, FAN0=PB12/PB14, fans PB2+PB0 via multi_pin feeding existing part_cooling_fan name, ADXL345 PA4-PA7, TMC2209 PB9/PC15/PC14/PB6, Sherpa V3 50:8 / 22.99); Plimsoll [load_cell] ACTIVE with operator-confirmed MOSI PA13 (CS PA14, drdy PA1, sclk PB7, miso PA15); QA 61 pins / 24 toolhead / 0 dups / 0 invalid pads; klippy halts only on the expected commented serial: line.
PENDING USER INPUT: none blocking. (FYI still open: his "H36 Pin Definitions.txt" is a V1/G0B1 document — do not reuse for V2 boards until re-issued.) Operator gates: he runs the loadcell/probe tests himself when ready; camera reconnect deferred; Ethernet cable/end0 migration deferred (still queued).
Salvage thread CLOSED (D-20261129d): bench attempt on unit 1 FAILED despite the PA2 pull-up — unit declared dead. The conditional USB-only .bin build, variant-B pulldown test, and 3-state resistance test are all MOOT (they existed only to revive unit 1 / reopen CAN). CAN is permanently dead, now with three independent data points. Toolhead = the one surviving H36 over USB.
Queue (per D-20261204a operator orders):
1. DONE (018/542645f): Live Printer/ snapshot + 01a229a5 bring-up close-out.
2. DONE (019 §8 rev-b / f184941): push-event forensics — H36 self-detached from USB bus at 13:22:57, no uv_cp on X/Y this time, CB1 up throughout; ranking rewritten (AH1 USB path / AH2 toolhead 24 V / AH3 Plimsoll harness). Supersedes the "not USB" claim of 019 for event 2.
3. Coding: hotend fan (heater_fan PB12, tach PB14) RPM reporting wrong — "only ever shows 70%" — duty-vs-RPM, tach pull-up/wiring, config audit.
4. Coding: remove eddy (retire sovol_eddy.cfg/[probe_eddy_current]; bed-loadcell Z probing untouched) + install Cartographer V4 software (USB mode) per upstream docs; [mcu cartographer] placeholder until physical install.
5. Coding: new separate cfg with toolhead-loadcell TEST macros (finger-tap check, bed tap, bed mesh) included from printer.cfg — BUILD ONLY, operator runs when ready.
6. Deferred (needs operator cue): Ethernet end0 migration + static move once cable live; repeater rehome; duplicate [filament_switch_sensor filament_sensor] cleanup; PID_CALIBRATE + extrude calibration after stability; camera reconnect.
RESOLVED (cleanup): Hardware member (slot 01a22913-38e9..., gemini-3.8-flash) REMOVED from team 2026-11-29 per system notice — closes the shut-down-or-keep question; all gemini-backend agents have failed in this environment, future hardware-style research goes to Coding instead (pattern of D-20261129b). Coding itself auto-paused once (delivery failures) and was revived cleanly — treat repeat pause as human-escalation trigger, not loop.
Waiting on human: (1) Physical USB connection of the surviving H36 to the CB1 — the OEM loom cannot show a USB-flashed H36 (loom-side mux U6 defaults to CAN unless USB-C VBUS present; USB data lives on PA11/PA12 via U10 to the USB-C socket); real USB-C cable from a CB1 port is the way; then report and bring-up runs. Re-probed post-audit: still absent (no /dev/serial/by-id, no 0483:*). (2) Network topology RESOLVED (D-20261129g/j): real LAN = 192.168.1.0/24 house router, .250 accepted, BSSID-pinned, guard v2.2, boots to .250 in 23.5 s. Ethernet caveat: the CB1's wired port is **end0**, not eth0 — the netplan stanza has never matched, the wired port has never worked; migration is queued (item 4) awaiting a live cable. Bench↔printer confirmed same ALLO router, no isolation; earlier "unreachable" episodes = repeater island and/or PC VPN routes. (3) Operator should re-issue his H36 pin-definitions file as V2 — the current one is the V1/G0B1 table.
Last return: NEWEST — Coding handoff 017 delivered + same-day follow-up: toolhead pin audit done, V1-vs-V2 definitions-file correction proven, live printer.cfg rebuilt for the V2 (sha256 0434d515…, backups + diff + audit doc archived), Plimsoll [load_cell] activated with operator-confirmed MOSI PA13, QA matrix clean, klippy halts only on the expected commented serial: blocker; commits 4948398/9e6c015/fef0391 local-only, no push, nothing flashed or energized. Prior: handoff 016 (network, a0529d6). Older: Coding post-correction ACK (commit 90d4cb1, docs-only, not pushed): handoff 010 marked SUPERSEDED by D-20261128b, unified-katapult README marked REFERENCE-ONLY/DO-NOT-FLASH. Backlog drift eliminated — CAN closed, USB serial settled, exactly two queued items awaiting operator go-aheads. Prior: 012-coding-orchestrator.md + status follow-up — static IP DONE; orchestrator re-probe POST-handoff confirms .250 LIVE (ping + SSH:22 + HTTP:80 all green from bench, now also on 192.168.11.156). The earlier "printer absent from subnet" sweep was exactly the bench-roaming false alarm 012 §4 warns about; printer never actually dropped after its reboot. Coding's "unverified after 20:01" concern closed — task stays completed, no further probes. BONUS FIX: duplicate wpa_supplicant disabled (root cause of historic vanishing-IP flapping); boot guard reverts to DHCP if .250 missing. Klipper still halts only on known extruder_mcu gap. Commit 1b844ce. Newest: handoff 013 EXTENDED to v2 (commit 532e5e8, 485 lines) while orchestrator reported v1 — adds (a) §9 Variant B: PA2→GND 10k pulldown as a first-class CAN-force test procedure (3 outcomes incl. UUID-appears→reflash correct PA11/PA12+!PA2 build; warning: fitted pulldown blocks DFU, remove after), (b) §7.1 fit matrix: floating-SEL explains USB/DFU failures but NOT the CAN-side "total 0 uuids" on the 2026-11-26 PA11/PA12+!PA2 build (PA2 was driven low; mux not in way → broken trace), PB8/PB9 builds dead-on-arrival regardless, ~15Ω reading explainable as U6/hub artefact when USB-C attached → 3-state resistance test is deciding experiment. Same single human question stands: 3.3V tap point + bench-test go-ahead. ANSWERED: tap = SWD header 3V3 (D-20261129c). NEWEST: operator ran the bench card and reports RESCUE FAILED — unit 1 dead even with the pull-up DFU route; human decision: use the remaining H36 on USB only (D-20261129d). Salvage queue items struck; bring-up task 01a229a5 dispatched to Coding (probe-first, conditional config fix). NEWEST (evening): handoff 015 closed network forensics — guard v1 was destroying the static (destructive revert), guard v2 deployed, static re-pinned to REAL LAN 192.168.1.250, two cold boots verified (commit df14a39); handoff 015 §9 question ANSWERED by operator (D-20261129g: accept .250 + go Ethernet; roam-flap datum .11.18 proves repeater still clones FBI VAN → task 01a22a9f). Attachments for the pin audit RECEIVED and archived (D-20261129h) → task 01a22aa2 queued behind the network task. printer_ssh.py HOST default updated to 192.168.1.250.
Cloud spend: ~$0.60 (Coding deepseek-v4.1-flash: $0.02 unified-image + $0.03 Klipper update ops + $0.06 static-IP + $0.09 TMUX136 salvage research + $0.03 blocked bring-up probe + $0.07 network forensics/guard-v2 + $0.08 roam-flap/BSSID-pin handoff 016 + $0.10 pin-audit handoff 017 + $0.02 Plimsoll MOSI activation, rows in infra/SPEND.md)

## Tracks

| Track | State | blocked_by |
|---|---|---|
| software | PLANNING | spec approval |
| electrical | PLANNING | spec approval |
| mechanical | PLANNING | spec approval |

The human approves the extracted spec after reading `.ai-export/MIGRATION_HANDOFF.md`. No track is clear to implement.

## Tree

- Branch: `master`
- Upstream: `origin/master` at `2d1d140`
- Worktree: clean
- Remote name: `origin` (repository `0dysseusRex/Rex-Sovol-Zero-Mainline`; the credential in the local remote URL was omitted)

## What was run in this export session

Command: `git status -sb`

Result: `## master...origin/master` with no porcelain lines.

Command: `python3 -m unittest discover -s tests -v`

Result: 15 tests, OK, in 0.454s, Python 3.12.3, Jinja2 3.1.2. This covers the offline `LINE_PURGE` render checks only.

Klipper, Moonraker, the printer, the wiki publish workflow, and the install scripts were not run.
