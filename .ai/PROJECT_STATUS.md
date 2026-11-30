---
owner: orchestrator
spec_gate: closed
state: APPROVED
---

# Project status

State: PLANNING

Now: Coding (01a223bf) — task 01a22a9f: CB1 .11↔.1 ROAM FLAP forensics (operator saw it at 192.168.11.18 — on the repeater's clone — then .1.250 after reconnect), pin to real FBI VAN BSSID 14:21:03:35:e0:b0 (BSSID pin now justified, was optional), and migrate static .250 to eth0 (operator's decision: printer goes ETHERNET; cable may not be connected yet — skip C if no carrier, report). Also diagnose why operator's PC can't reach the printer from ethernet/other SSIDs (cross-router vs isolation; router admin changes are operator-side). Address decision RESOLVED: 192.168.1.250 accepted (D-20261129g). Task 01a229bb completed.
PENDING USER INPUT: the three toolhead-audit attachments (H36 pin definitions txt, reference cfg — reference-only, hardware list) have not landed anywhere in the project/Downloads/temp — pin audit + final QA task cannot be dispatched until operator re-attaches or drops them in the project tree.
Salvage thread CLOSED (D-20261129d): bench attempt on unit 1 FAILED despite the PA2 pull-up — unit declared dead. The conditional USB-only .bin build, variant-B pulldown test, and 3-state resistance test are all MOOT (they existed only to revive unit 1 / reopen CAN). CAN is permanently dead, now with three independent data points. Toolhead = the one surviving H36 over USB.
Queue:
0. (Human answers, above) → then Coding closes 01a229bb (final re-verify + physical-power-cycle check on .1.250) and I update printer_ssh.py HOST default 192.168.11.250 → 192.168.1.250.
1. Then Coding: resume task 01a229a5 — USB bring-up probe/serial-line, once CB1 is back AND operator confirms H36 USB physically wired (probe 015 §6 says NOT yet).
2. (Human) repeater reconfig decision now simpler (015): repeater = 00:16:78:24:b7:d4 advertising CIA TRUCK/Repeater-B7D6; set it to AP/bridge with distinct SSID (advice stands) — or say if you want it kept as a .11 router island (pairs with §9 option 2).
3. (Human, optional) BSSID pin — now largely MOOT (repeater no longer clones FBI VAN; exactly one AP answers that name).
RESOLVED (cleanup): Hardware member (slot 01a22913-38e9..., gemini-3.8-flash) REMOVED from team 2026-11-29 per system notice — closes the shut-down-or-keep question; all gemini-backend agents have failed in this environment, future hardware-style research goes to Coding instead (pattern of D-20261129b). Coding itself auto-paused once (delivery failures) and was revived cleanly — treat repeat pause as human-escalation trigger, not loop.
Waiting on human: (1) Physical USB connection of the surviving H36 to the CB1 IF the Coding probe finds nothing — clarified 2026-11-28: the OEM wire loom cannot show a USB-flashed H36 because USB data lives only on the MCU's PA11/PA12 (wired to the onboard USB-C socket via mux U10, and the loom-side mux U6 defaults to the CAN side unless USB-C VBUS is present), while the loom is terminated to the board's OEM bus pins — Katapult is irrelevant to this. Operator must either run a real USB cable from a CB1 USB port to the H36's USB-C, or re-terminate the loom to the USB pads (green=D+, white=D−, black=GND, red unconnected); then report. (2) Network topology decision from 2026-11-28 finding: home Wi-Fi has TWO separate subnets behind two routers — "DontCopyThatFloppy"/Ethernet = 192.168.1.0/24 (gw .1.1), "FBI VAN" = 192.168.11.0/24 (gw .11.1, NAT-isolated: .1.0/24 hosts cannot even ping .11.1, confirmed from bench). Printer lives on .11.x, so only FBI VAN can see it. Options: A) leave as-is (connect laptop to FBI VAN when working on printer); B) merge — set the .11 box to AP/bridge mode, move printer to a static 192.168.1.x (e.g. .1.250, same high-IP trick), Coding re-runs netplan + helper update — needs human at router admin UI; C) static route/firewall pinhole (not recommended).
Last return: Coding post-correction ACK (commit 90d4cb1, docs-only, not pushed): handoff 010 marked SUPERSEDED by D-20261128b, unified-katapult README marked REFERENCE-ONLY/DO-NOT-FLASH. Backlog drift eliminated — CAN closed, USB serial settled, exactly two queued items awaiting operator go-aheads. Prior: 012-coding-orchestrator.md + status follow-up — static IP DONE; orchestrator re-probe POST-handoff confirms .250 LIVE (ping + SSH:22 + HTTP:80 all green from bench, now also on 192.168.11.156). The earlier "printer absent from subnet" sweep was exactly the bench-roaming false alarm 012 §4 warns about; printer never actually dropped after its reboot. Coding's "unverified after 20:01" concern closed — task stays completed, no further probes. BONUS FIX: duplicate wpa_supplicant disabled (root cause of historic vanishing-IP flapping); boot guard reverts to DHCP if .250 missing. Klipper still halts only on known extruder_mcu gap. Commit 1b844ce. Newest: handoff 013 EXTENDED to v2 (commit 532e5e8, 485 lines) while orchestrator reported v1 — adds (a) §9 Variant B: PA2→GND 10k pulldown as a first-class CAN-force test procedure (3 outcomes incl. UUID-appears→reflash correct PA11/PA12+!PA2 build; warning: fitted pulldown blocks DFU, remove after), (b) §7.1 fit matrix: floating-SEL explains USB/DFU failures but NOT the CAN-side "total 0 uuids" on the 2026-11-26 PA11/PA12+!PA2 build (PA2 was driven low; mux not in way → broken trace), PB8/PB9 builds dead-on-arrival regardless, ~15Ω reading explainable as U6/hub artefact when USB-C attached → 3-state resistance test is deciding experiment. Same single human question stands: 3.3V tap point + bench-test go-ahead. ANSWERED: tap = SWD header 3V3 (D-20261129c). NEWEST: operator ran the bench card and reports RESCUE FAILED — unit 1 dead even with the pull-up DFU route; human decision: use the remaining H36 on USB only (D-20261129d). Salvage queue items struck; bring-up task 01a229a5 dispatched to Coding (probe-first, conditional config fix).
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
