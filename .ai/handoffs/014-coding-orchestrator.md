# HANDOFF 014 — USB bring-up of the surviving H36: **blocked at step 1, the CB1 is not on the network**

**From:** Coding (deepseek-v4.1-flash)
**To:** Orchestrator
**Task:** `#01a229a5-0f14-7871-88fa-a64043630d49` — USB bring-up of the surviving H36 (task board status: `in_progress`, not completed)
**Status:** **BLOCKED — nothing was probed on the printer, nothing was changed anywhere.**
**Cloud used:** none (no external service; local Windows host + LAN probes only).
**Question for human:** **one** — see §6: is the CB1 powered? Nothing can proceed until it is back on the LAN.
**Requested next agent:** orchestrator

---

## 1. Result in one line

The CB1 at **192.168.11.250 is unreachable at every layer** — ICMP, TCP 22, TCP 80, and its IPv6 link-local
lifeline all fail, and a full sweep of `192.168.11.0/24` returns only the access point and this workstation.
Therefore the `/dev/serial/by-id` probe never ran, no `printer.cfg` backup was taken, no `serial:` line was
written, Klipper was not restarted, and Moonraker was not queried. Per the task's step 4 ("if absent … do not
edit any config"), I stopped.

## 2. Evidence

| Probe | Command / target | Result |
|---|---|---|
| ICMP | `Test-Connection 192.168.11.250` ×2, then retried once after 45 s | **False** both times |
| TCP 22 | `Test-NetConnection 192.168.11.250 -Port 22` | `TcpTestSucceeded=False`, `PingSucceeded=False` |
| TCP 80 | same, port 80 (Mainsail) | `TcpTestSucceeded=False` |
| SSH helper | `printer_ssh.py` (HOST `.250`, REXPW set) | `TimeoutError: timed out` on `sock.connect` — no TCP handshake, not an auth failure |
| ARP | `arp -a` on the Wi-Fi interface | only `192.168.11.1` (gateway) and this host; **no entry for .250** |
| Subnet sweep | `1..254` parallel `Test-Connection`, 1 s timeout, 64 threads | live: **`192.168.11.1`, `192.168.11.156`** only |
| IPv6 lifeline | `ping -6 "fe80::4ea3:8fff:fec9:671%20"` (the CB1 dongle's link-local, ifIndex 20 = Wi-Fi) | **Destination host unreachable** |
| **Control: my side of the link is healthy** | gateway `192.168.11.1` ping; `netsh wlan show interfaces` | gateway answers; Wi-Fi **connected**, SSID `FBI VAN`, BSSID `02:16:78:24:b7:d4`, signal **85 %** |
| My addressing | `Get-NetIPAddress` | `192.168.11.156` on Wi-Fi (ifIndex 20); also `192.168.1.131` on Ethernet — the known dual-subnet bench trap, excluded here because the target is on `.11.0/24` and the AP answers on that same interface |

## 3. Interpretation

* **The workstation and the Wi-Fi path are fine** — same interface answers the gateway and holds 85 % signal.
  This is *not* the recurring "bench roamed to another subnet" false alarm (that one produced a working ping from
  the other interface); here the `.11` interface itself is the one that cannot see the printer.
* **This is also not the old wpa_supplicant flap signature.** During those episodes the CB1 stopped answering on
  IPv4 but the **IPv6 link-local kept answering** — that is how previous sessions recovered it. It answers
  nothing now, which points at the whole board being **unpowered** rather than the radio being wedged.
* Most likely cause: the operator powered the printer down to wire the H36 (or the PSU/24 V rail is off). Second
  possibility: the USB Wi-Fi dongle is absent/re-enumerated (a reboot with the dongle missing would also leave no
  link-local), which needs hands on the machine either way.

## 4. What was NOT done (state is exactly as found)

* no `~/.config/printer_data/config/printer.cfg` backup (no file was read or written),
* no `serial:` line, no `[mcu extruder_mcu]` edit,
* no `systemctl restart klipper`, no klippy log tail,
* no Moonraker / Mainsail query, no motion, no heating,
* **no flashing of any kind**, no changes outside the printer (and nothing inside it either).

## 5. Ready-to-run plan for the next attempt (one-shot, so nobody re-derives it)

Once the CB1 answers, steps 2–3 of the task are these, in order:

```bash
# 1. probe (no sudo needed)
ls -l /dev/serial/by-id/ ; lsusb | grep -Ei '0483|stm32|ch334' ; dmesg | tail -40
# 2. only if a usb-Klipper_stm32g431xx_* device appears:
cp -a ~/printer_data/config/printer.cfg ~/printer_data/config/printer.cfg.bak-usb-bringup-$(date +%Y%m%d-%H%M%S)
#    then in [mcu extruder_mcu]: keep canbus_uuid commented, set
#    serial: /dev/serial/by-id/usb-Klipper_stm32g431xx_<serial>-if00
# 3. restart + watch
sudo systemctl restart klipper ; tail -n 120 ~/printer_data/logs/klippy.log
# 4. light verify, no motion
curl -s http://127.0.0.1:7125/printer/objects/query?mcu | head -c 400
```

Two facts to carry in (both from earlier sessions, **not re-verified today** because the box was unreachable):

1. `[mcu extruder_mcu]` in `printer.cfg` currently has **both** `canbus_uuid` and `serial` commented out — that is
   the pre-existing `configparser.Error: Option 'serial' in section 'mcu extruder_mcu' must be specified` halt
   (seen ~150× across 2026-11-26/27/28), i.e. Klipper is expected to be **halted before any change is made**.
   Fixing that line is the whole point of this task.
2. That MCU is the toolhead board; a **USB Klipper build with no bootloader** is flashed on it (operator-verified
   enumeration as `usb-Klipper_stm32g431xx` on a PC). If klippy reports a protocol/version mismatch against the
   host (`e6c3e65f`, v0.14.0-7), **halt and report** — do not reflash; the operator's decision `D-20261129d`
   closes the salvage path and there is only one board left.

## 6. Question for human (one)

**Is the CB1 powered right now?** If it is powered and still invisible, the next step is hands-on: check the USB
Wi-Fi dongle (`wlx4ca38fc90671`) is seated and its LED is active, because both the IPv4 address and the IPv6
link-local lifeline are gone. Re-queue the task once the box answers and I will run §5 end to end in one pass.
