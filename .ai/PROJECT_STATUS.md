---
owner: orchestrator
spec_gate: closed
state: APPROVED
---

# Project status

State: PLANNING

Now: Coding (01a223bf) — task 01a22a9f: CB1 .11↔.1 ROAM FLAP forensics (operator saw it at 192.168.11.18 — on the repeater's clone — then .1.250 after reconnect), pin to real FBI VAN BSSID 14:21:03:35:e0:b0 (BSSID pin now justified, was optional), and migrate static .250 to eth0 (operator's decision: printer goes ETHERNET; cable may not be connected yet — skip C if no carrier, report). Also diagnose why operator's PC can't reach the printer from ethernet/other SSIDs (cross-router vs isolation; router admin changes are operator-side). Address decision RESOLVED: 192.168.1.250 accepted (D-20261129g). Task 01a229bb completed.
PENDING USER INPUT: pin-audit operator questions now embedded in task 01a22aa2 deliverables (LEDs per module; IO.2 vs IO.3/RGB0 socket for the WS2812 line; meaning of "IO.0+1" for the X endstop; Plimsoll Mini ADS1220 wiring intent) — operator can answer any now to speed the audit.
Salvage thread CLOSED (D-20261129d): bench attempt on unit 1 FAILED despite the PA2 pull-up — unit declared dead. The conditional USB-only .bin build, variant-B pulldown test, and 3-state resistance test are all MOOT (they existed only to revive unit 1 / reopen CAN). CAN is permanently dead, now with three independent data points. Toolhead = the one surviving H36 over USB.
Queue:
0. (Human answers, above) → then Coding closes 01a229bb (final re-verify + physical-power-cycle check on .1.250) and I update printer_ssh.py HOST default 192.168.11.250 → 192.168.1.250.
1. Coding: task 01a22a9f — roam-flap forensics + BSSID pin to real AP 14:21:03:35:e0:b0 + static .250 migration to eth0 (repeater STILL clones FBI VAN — CB1 seen roaming to .11.18).
2. Coding: task 01a22aa2 — H36 toolhead pin audit + [mcu extruder_mcu] config build + final pin-conflict QA (blocked by 1; D-20261129h ground rules; attachments archived in hardware/h36-operator-refs/).
3. Then Coding: resume task 01a229a5 — USB bring-up (serial: uncomment, restart, verify) once H36 physically connected (probe 015 §6 says NOT yet).
4. (Human, optional) Operator answers to speed the audit: LEDs per WS2812 module; is the RGB line on the IO.3/RGB0 (PA10) socket?; what does "IO.0+1" mean for the X endstop (one switch, two sockets?)
5. (Human) repeater: leave off / rehome to CIA TRUCK — not on critical path anymore (Ethernet decision supersedes).
RESOLVED (cleanup): Hardware member (slot 01a22913-38e9..., gemini-3.8-flash) REMOVED from team 2026-11-29 per system notice — closes the shut-down-or-keep question; all gemini-backend agents have failed in this environment, future hardware-style research goes to Coding instead (pattern of D-20261129b). Coding itself auto-paused once (delivery failures) and was revived cleanly — treat repeat pause as human-escalation trigger, not loop.
Waiting on human: (1) Physical USB connection of the surviving H36 to the CB1 — the OEM loom cannot show a USB-flashed H36 (loom-side mux U6 defaults to CAN unless USB-C VBUS present; USB data lives on PA11/PA12 via U10 to the USB-C socket); real USB-C cable from a CB1 port is the way; then report and bring-up runs. (2) Network topology RESOLVED 2026-11-29 (D-20261129g): .11.x was the repeater's NAT island; real LAN = 192.168.1.0/24 house router; .250 accepted; printer moving to ETHERNET (task 01a22a9f migrates the static to eth0). If the PC still can't reach the printer when wired, the open suspects are the PC's own router membership or AP isolation on the house router — Coding's part-D test will say which; router admin page = operator-side.
Last return: Coding post-correction ACK (commit 90d4cb1, docs-only, not pushed): handoff 010 marked SUPERSEDED by D-20261128b, unified-katapult README marked REFERENCE-ONLY/DO-NOT-FLASH. Backlog drift eliminated — CAN closed, USB serial settled, exactly two queued items awaiting operator go-aheads. Prior: 012-coding-orchestrator.md + status follow-up — static IP DONE; orchestrator re-probe POST-handoff confirms .250 LIVE (ping + SSH:22 + HTTP:80 all green from bench, now also on 192.168.11.156). The earlier "printer absent from subnet" sweep was exactly the bench-roaming false alarm 012 §4 warns about; printer never actually dropped after its reboot. Coding's "unverified after 20:01" concern closed — task stays completed, no further probes. BONUS FIX: duplicate wpa_supplicant disabled (root cause of historic vanishing-IP flapping); boot guard reverts to DHCP if .250 missing. Klipper still halts only on known extruder_mcu gap. Commit 1b844ce. Newest: handoff 013 EXTENDED to v2 (commit 532e5e8, 485 lines) while orchestrator reported v1 — adds (a) §9 Variant B: PA2→GND 10k pulldown as a first-class CAN-force test procedure (3 outcomes incl. UUID-appears→reflash correct PA11/PA12+!PA2 build; warning: fitted pulldown blocks DFU, remove after), (b) §7.1 fit matrix: floating-SEL explains USB/DFU failures but NOT the CAN-side "total 0 uuids" on the 2026-11-26 PA11/PA12+!PA2 build (PA2 was driven low; mux not in way → broken trace), PB8/PB9 builds dead-on-arrival regardless, ~15Ω reading explainable as U6/hub artefact when USB-C attached → 3-state resistance test is deciding experiment. Same single human question stands: 3.3V tap point + bench-test go-ahead. ANSWERED: tap = SWD header 3V3 (D-20261129c). NEWEST: operator ran the bench card and reports RESCUE FAILED — unit 1 dead even with the pull-up DFU route; human decision: use the remaining H36 on USB only (D-20261129d). Salvage queue items struck; bring-up task 01a229a5 dispatched to Coding (probe-first, conditional config fix). NEWEST (evening): handoff 015 closed network forensics — guard v1 was destroying the static (destructive revert), guard v2 deployed, static re-pinned to REAL LAN 192.168.1.250, two cold boots verified (commit df14a39); handoff 015 §9 question ANSWERED by operator (D-20261129g: accept .250 + go Ethernet; roam-flap datum .11.18 proves repeater still clones FBI VAN → task 01a22a9f). Attachments for the pin audit RECEIVED and archived (D-20261129h) → task 01a22aa2 queued behind the network task. printer_ssh.py HOST default updated to 192.168.1.250.
Cloud spend: ~$0.30 (Coding deepseek-v4.1-flash: $0.02 unified-image + $0.03 Klipper update ops + $0.06 static-IP + $0.09 TMUX136 salvage research + $0.03 blocked bring-up probe + $0.07 network forensics/guard-v2, rows in infra/SPEND.md)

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
