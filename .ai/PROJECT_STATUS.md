---
owner: orchestrator
spec_gate: closed
state: APPROVED
---

# Project status

State: PLANNING

Now: human (running the TMUX136 bench card on unit 1 — 3.3V tap resolved to SWD header per D-20261129c; awaiting DFU/restore result). Parallel human path available: physically connect the working USB H36 to the CB1 (real USB-C cable or re-terminated loom) — that unblocks queue item 4 (Coding printer.cfg serial bring-up). Still open with human: BSSID pin yes/no; Hardware member shutdown yes/no.
Queue:
1. Human: run the bench card (hardware/h36-tmux136-salvage.md steps 1-9, ~15 min): electrical PA2 verify (470Ω to R76, high-Z to rails) → 10k PA2→3.3V → BOOT0+RESET DFU → dfu-util restore of firmware/backups/h36-dfu-flash-dump-20261126.bin (no compile needed)
2. Coding (only if DFU rescue works): build USB-only Klipper .bin (G431/12 MHz/USB PA11-PA12/no offset/startup pin PA2 NOT !PA2), add to firmware/h36-combo-v2/
3. Human: optional Variant B (only AFTER the DFU path is done or skipped — a fitted pulldown blocks DFU): PA2→GND 10k pulldown to force CAN with no reflash, watch canbus_query.py; UUID appears = on-board image wasn't driving PA2 low → CAN reopen via correct PA11/PA12+!PA2 reflash (supersedes D-20261128b, human call); nothing changes = mux theory closed for CAN. Then optional Q6(a) 3-state CANH/CANL resistance test (unpowered / 24V only / USB-C plugged) — deciding evidence before any CAN reopen.
4. Coding: USB bring-up — once operator plugs the working H36 into the CB1 by USB-C: confirm /dev/serial/by-id path, fix [mcu extruder_mcu] serial: line in printer.cfg (SSH via 192.168.11.250), restart, verify ready
5. (optional, on human yes) Coding: add bssid: pin to /etc/netplan/armbian.yaml so the static .250 can't follow the SSID to the wrong AP — network change, not attempted without approval
6. Housekeeping: Hardware member is runtime-paused — ask human whether to shut it down or keep for future hardware reviews
Waiting on human: (1) Go-ahead for USB bring-up once the loom actually carries USB — clarified 2026-11-28: the OEM wire loom cannot show a USB-flashed H36 because USB data lives only on the MCU's PA11/PA12 (wired to the onboard USB-C socket), while the loom is terminated to the board's OEM bus pins (CAN) — Katapult is irrelevant to this. Operator must either run a real USB cable from a CB1 USB-A port through the chain to the H36's USB-C, or re-terminate the loom to the USB pads/swap green-white; then "go" for Coding. (2) Network topology decision from 2026-11-28 finding: home Wi-Fi has TWO separate subnets behind two routers — "DontCopyThatFloppy"/Ethernet = 192.168.1.0/24 (gw .1.1), "FBI VAN" = 192.168.11.0/24 (gw .11.1, NAT-isolated: .1.0/24 hosts cannot even ping .11.1, confirmed from bench). Printer lives on .11.x, so only FBI VAN can see it. Options: A) leave as-is (connect laptop to FBI VAN when working on printer); B) merge — set the .11 box to AP/bridge mode, move printer to a static 192.168.1.x (e.g. .1.250, same high-IP trick), Coding re-runs netplan + helper update — needs human at router admin UI; C) static route/firewall pinhole (not recommended).
Last return: Coding post-correction ACK (commit 90d4cb1, docs-only, not pushed): handoff 010 marked SUPERSEDED by D-20261128b, unified-katapult README marked REFERENCE-ONLY/DO-NOT-FLASH. Backlog drift eliminated — CAN closed, USB serial settled, exactly two queued items awaiting operator go-aheads. Prior: 012-coding-orchestrator.md + status follow-up — static IP DONE; orchestrator re-probe POST-handoff confirms .250 LIVE (ping + SSH:22 + HTTP:80 all green from bench, now also on 192.168.11.156). The earlier "printer absent from subnet" sweep was exactly the bench-roaming false alarm 012 §4 warns about; printer never actually dropped after its reboot. Coding's "unverified after 20:01" concern closed — task stays completed, no further probes. BONUS FIX: duplicate wpa_supplicant disabled (root cause of historic vanishing-IP flapping); boot guard reverts to DHCP if .250 missing. Klipper still halts only on known extruder_mcu gap. Commit 1b844ce. Newest: handoff 013 EXTENDED to v2 (commit 532e5e8, 485 lines) while orchestrator reported v1 — adds (a) §9 Variant B: PA2→GND 10k pulldown as a first-class CAN-force test procedure (3 outcomes incl. UUID-appears→reflash correct PA11/PA12+!PA2 build; warning: fitted pulldown blocks DFU, remove after), (b) §7.1 fit matrix: floating-SEL explains USB/DFU failures but NOT the CAN-side "total 0 uuids" on the 2026-11-26 PA11/PA12+!PA2 build (PA2 was driven low; mux not in way → broken trace), PB8/PB9 builds dead-on-arrival regardless, ~15Ω reading explainable as U6/hub artefact when USB-C attached → 3-state resistance test is deciding experiment. Same single human question stands: 3.3V tap point + bench-test go-ahead.
Cloud spend: ~$0.20 (Coding deepseek-v4.1-flash: $0.02 unified-image + $0.03 Klipper update ops + $0.06 static-IP + $0.09 TMUX136 salvage research, rows in infra/SPEND.md)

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
