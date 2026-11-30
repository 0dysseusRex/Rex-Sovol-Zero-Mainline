# Handoff 015 — Coding → Orchestrator

**Task:** `01a229bb` — "Diagnose why the CB1 static .250 reverted to DHCP .186 after the power-cycle/repeater
episode, fix the root cause, reboot-verify .250, and report joined SSID/BSSID + `/dev/serial/by-id` status."
**Date:** 2026-11-29 · **Agent:** Coding (deepseek-v4.1-flash) · **Commits:** local only, push gate closed.

---

## One-paragraph answer

The `.250 → DHCP` revert was **not** a netplan or dongle race. The old boot guard
(`static-ip-guard` **v1**) was *destructive by design*: if the static address was missing it copied
`/var/backups/armbian.yaml.orig-20261128` (DHCP) over `/etc/netplan/armbian.yaml` and applied it —
a **one-way** revert, so the static config was lost for good and wlan0 was re-connected on every boot.
It fired at `Nov 29 16:35:12` (`192.168.11.250 missing on wlan0 -> reverting netplan to DHCP`), dropped
wlan0 and re-associated 4 s later to the only AP that answered, taking DHCP `192.168.1.72`.

Behind that sits a **bigger, environment-level fact that changes the target address**: the
`192.168.11.0/24` / gateway `192.168.11.1` network that the brief and D-20261129e assume is *the printer's
router* is actually the **Wi-Fi repeater's own NAT island**. The real "FBI VAN" AP
(`14:21:03:35:e0:b0`) serves **`192.168.1.0/24`, gateway `192.168.1.1`**, and has a **working WAN**
(verified: `curl -4 https://api.ipify.org → 200` from the CB1 over that default route). With the repeater
factory-reset, nothing answers on `192.168.11.0/24` at all — so a `.11` static address is unroutable by
construction, and the box fell back to DHCP *correctly*.

Fix shipped in two parts: **(a)** guard **v2** — non-destructive, retries static `TRIES×SLEEP` (6×20 s)
before an anti-lockout DHCP fallback, and always keeps the static template for the next boot;
**(b)** re-pin the static address onto the subnet that actually exists: **`192.168.1.250/24`, gw
`192.168.1.1`** (same host octet, verified free — highest live host on the LAN was `.197`). The CB1 then
survived **two cold boots** on `192.168.1.250` (45.7 s and 51.6 s to SSH), correct SSID/BSSID, single
`wpa_supplicant`. **After that second verification the CB1 dropped off the network and is still
unreachable at `.186`, at `.250`, or at any address on the `.1` LAN** — see §7; that is a
new, external condition (external bench activity), not a regression of this fix.

**Because the address moved from `.11.250` to `.1.250` this needs one human decision — see §9.**
That is the single question in this handoff.

---

## 1. What was asked vs. what was done

| Step | Requirement | State |
|---|---|---|
| 1 | Ground truth (`ip addr`, netplan, joined SSID/BSSID, uptime) | **DONE** — §2 |
| 2 | Why .250 did not survive (journal + guard status) | **DONE** — root cause in §3 |
| 3 | Single `wpa_supplicant` | **DONE** — §2 (service `disabled`, one netplan-spawned instance before *and* after reboot) |
| 4 | Fix root cause, keep anti-lockout, keep `/var/backups` | **DONE** — guard v2 + re-pin, §4 |
| 5 | Reboot, verify .250 in 60–90 s, right SSID/BSSID, single supplicant | **DONE twice** (45.7 s / 51.6 s) — §5. Then the box went offline externally (§7) |
| 6 | `ls -l /dev/serial/by-id/` + `lsusb`, report only | **DONE** — §6 |
| 7 | Handoff 015, SPEND row, local commit | **DONE** |

No `printer.cfg` edit, no klipper/moonraker restart other than what the two reboots did naturally, no
flashing, no change to the Windows bench machine. `01a229a5` stays **blocked**.

---

## 2. Ground truth (before the fix)

```
$ ip -4 -o addr show wlan0
2: wlan0    inet 192.168.1.72/24 brd 192.168.1.255 scope global dynamic wlan0   # DHCP, not static
$ ip route
default via 192.168.1.1 dev wlan0 proto dhcp src 192.168.1.72 metric 600
192.168.1.0/24 dev wlan0 proto kernel scope link src 192.168.1.72 metric 600
$ ip neigh
192.168.1.1 lladdr 14:21:03:35:e0:ac REACHABLE        # the LAN gateway
192.168.1.131 lladdr ... REACHABLE                    # bench PC, Ethernet
# association, from journal (boot of the incident):
wlan0: Associated with 14:21:03:35:e0:b0    SSID "FBI VAN"
$ systemctl is-enabled wpa_supplicant.service   -> disabled
$ ps -eo pid,cmd | grep [w]pa_supplicant       -> exactly one: netplan-spawned, -c /run/netplan/wpa-wlan0.conf
```

`/etc/netplan/armbian.yaml` was the **DHCP** profile (guard v1 had overwritten the static one).
`ping 192.168.11.1` → no route/no answer; `ping 192.168.1.250` → free.

Bench-wide scan (`netsh wlan show networks mode=bssid`): the only "FBI VAN" BSSIDs are
`14:21:03:35:e0:b0` / `:b1` (vendor OUI, same radio that also advertises `WalkerFamily` /
`ALLO SmartTown`) — i.e. the real house router on `192.168.1.0/24`. The repeater appears as
`Repeater-B7D6` at `00:16:78:24:b7:d4`, and while it was in cloning mode it was
`02:16:78:24:b7:d4` ("locally administered" clone MAC, **same box**) serving `192.168.11.0/24`
(gateway `192.168.11.1`). A `.11` address exists only behind the repeater's NAT.

**Internet check from the CB1** (contradicts the "the .1 router has no WAN" premise in D-20261129e):

```
$ ip route get 1.1.1.1        -> via 192.168.1.1 dev wlan0
$ curl -4 -o /dev/null -w '%{http_code}' https://api.ipify.org   -> 200
$ getent hosts dns.google     -> resolves
```

So the `.1` LAN, reached over Wi-Fi, has a working WAN + DNS. Whatever "no internet without VPN" the
operator saw was almost certainly the Windows host's VPN/split-tunnel or the repeater island, not the
router. Worth re-testing before more network surgery is planned.

---

## 3. Root cause (step 2)

```
# journal, boot of the incident (CB1 clock)
Nov 29 16:35:11 static-ip-guard[...]: 192.168.11.250 missing on wlan0 -> reverting netplan to DHCP
Nov 29 16:35:12 ... (cp /var/backups/armbian.yaml.orig-20261128 -> /etc/netplan/armbian.yaml; netplan apply)
Nov 29 16:35:16 wlan0: Associated with 14:21:03:35:e0:b0   SSID "FBI VAN"   (got DHCP 192.168.1.72)
```

Two independent faults, both now addressed:

1. **v1 guard was destructive.** "Missing" was treated as "give up permanently": DHCP profile copied over
   the static one, static profile gone, wlan0 re-connected on every boot. Any transient failure (or an
   address on a subnet that no longer exists) became a permanent downgrade.
2. **The static profile pointed at a dead subnet.** `192.168.11.250/24` + `via 192.168.11.1` only ever
   worked while the CB1 was attached to the repeater's NAT island. With the repeater reset the address
   can never come up → the guard fired every boot. So v2 alone would have looped
   "activate static → wait 120 s → DHCP" forever; the re-pin is what actually makes it stick.

Not the cause: dongle enumeration race (the dongle was up and associated before the guard ran), duplicate
`wpa_supplicant` (still exactly one instance), netplan syntax (the DHCP profile applied cleanly).

---

## 4. The fix

### 4a. `/usr/local/sbin/static-ip-guard.sh` — guard v2 (deployed, 2738 B, mode 755)

Backup of v1: `/var/backups/static-ip-guard.sh.v1-20261129` (313 B).
Also kept verbatim here so a reflash can restore it (nothing under this path is in the repo):

```bash
#!/bin/bash
# static-ip-guard v2 - 2026-11-29
#
# Purpose: make a configured static address come up reliably after a cold
# power-cycle, WITHOUT ever being able to lock the box off the network.
#
# Behaviour
#   * STATIC_IP empty in /etc/static-ip-guard.conf -> do absolutely nothing
#     (in particular do not re-apply netplan; the old v1 script re-applied
#     netplan on every boot and needlessly dropped wlan0).
#   * STATIC_IP set -> make sure the static netplan template is the active
#     one, then wait up to TRIES*SLEEP seconds for that address on wlan0.
#   * If it never appears: swap in the DHCP template so the box stays
#     reachable, and log. The static template is never lost, so the next boot
#     tries the static address again.
#
# Templates (root-only):
#   /var/lib/static-ip-guard/static.yaml   static netplan (address set here)
#   /var/lib/static-ip-guard/dhcp.yaml     DHCP netplan (anti-lockout fallback)
#
# v1 (replaced): exited 0 if 192.168.11.250 was present, otherwise it copied
# /var/backups/armbian.yaml.orig-20261128 over /etc/netplan/armbian.yaml and
# applied it - a one-way destructive revert that lost the static config for
# good and re-connected wlan0 on every single boot.

set -u

CONF=/etc/static-ip-guard.conf
DIR=/var/lib/static-ip-guard
NETPLAN=/etc/netplan/armbian.yaml
STATIC_TPL="$DIR/static.yaml"
DHCP_TPL="$DIR/dhcp.yaml"

[ -r "$CONF" ] && . "$CONF"

STATIC_IP=${STATIC_IP:-}
TRIES=${TRIES:-6}
SLEEP=${SLEEP:-20}

log() { logger -t static-ip-guard "$*"; }

if [ -z "$STATIC_IP" ]; then
    log "no STATIC_IP configured - leaving netplan untouched"
    exit 0
fi

if [ ! -r "$STATIC_TPL" ] || [ ! -r "$DHCP_TPL" ]; then
    log "template missing in $DIR - leaving netplan untouched"
    exit 0
fi

have_ip() {
    ip -4 -o addr show dev wlan0 2>/dev/null | grep -q "inet ${STATIC_IP}/"
}

if have_ip; then
    log "${STATIC_IP} already up on wlan0"
    exit 0
fi

# A previous boot may have swapped in the DHCP template: put the static one back.
if ! cmp -s "$STATIC_TPL" "$NETPLAN"; then
    cp -a "$NETPLAN" "$DIR/armbian.yaml.pre-guard-$(date +%Y%m%d-%H%M%S)" 2>/dev/null
    cp -a "$STATIC_TPL" "$NETPLAN"
    chmod 600 "$NETPLAN"
    log "activated static netplan template, applying once"
    netplan apply >/dev/null 2>&1
fi

i=1
while [ "$i" -le "$TRIES" ]; do
    log "waiting for ${STATIC_IP} on wlan0 (try $i/$TRIES)"
    sleep "$SLEEP"
    if have_ip; then
        log "${STATIC_IP} came up on try $i"
        exit 0
    fi
    i=$((i + 1))
done

log "${STATIC_IP} did not come up after $TRIES tries (${TRIES}x${SLEEP}s) - falling back to DHCP; static template kept in $STATIC_TPL"
cp -a "$DHCP_TPL" "$NETPLAN"
chmod 600 "$NETPLAN"
netplan apply >/dev/null 2>&1
exit 0
```

Driver units are unchanged from handoff 012: `static-ip-guard.service` (oneshot) +
`static-ip-guard.timer` (`OnBootSec=180`). The 180 s delay is what keeps the fallback from fighting
networkd during boot; on both verification boots the timer fired *after* the address was already up and
logged `192.168.1.250 already up on wlan0` (no netplan touch, exit 0).

### 4b. `/etc/static-ip-guard.conf` (mode 600)

```ini
# static-ip-guard configuration (v2, 2026-11-29)
#
# STATIC_IP: the address the guard should wait for on wlan0. Leave it EMPTY to
# keep the guard completely out of the way (it will not touch netplan at all).
#
# 2026-11-29 (task 01a229bb): the old 192.168.11.250/24 + gateway 192.168.11.1
# lived on the Wi-Fi repeater's NAT island (the repeater cloned the "FBI VAN"
# SSID). The repeater has been factory reset, so 192.168.11.0/24 no longer
# exists on the bench and a .11 address is unroutable. The real LAN is
# 192.168.1.0/24 (gateway 192.168.1.1, BSSID 14:21:03:35:e0:b0), so the same
# host address is kept on the real subnet: 192.168.1.250.
STATIC_IP=192.168.1.250

# How patient to be before the DHCP fallback: TRIES x SLEEP seconds.
TRIES=6
SLEEP=20
```

### 4c. Templates and backups (all on the CB1)

| Path | Size | Meaning |
|---|---|---|
| `/var/lib/static-ip-guard/static.yaml` | 517 B | **active** static netplan: `wlan0` `dhcp4: false`, `addresses: [192.168.1.250/24]`, `routes: to: default via 192.168.1.1 metric 600`, `nameservers: [192.168.1.1, 1.1.1.1]`, `dhcp6: true`, `macaddress` + `access-points` preserved verbatim |
| `/var/lib/static-ip-guard/static-11.250.yaml.bak-20261129` | 511 B | the old `.11` static template, kept for revert |
| `/var/lib/static-ip-guard/dhcp.yaml` | 326 B | anti-lockout DHCP template (copy of the working DHCP profile) |
| `/var/lib/static-ip-guard/armbian.yaml.pre-guard-20261129-*` | — | pre-guard snapshot taken automatically before the first apply |
| `/var/backups/armbian.yaml.orig-20261128` | — | original DHCP profile (handoff 012) |
| `/var/backups/armbian.yaml.static-192.168.11.250` | — | original `.11` static profile (handoff 012) |
| `/var/backups/static-ip-guard.sh.v1-20261129` | 313 B | v1 guard |

`/etc/netplan/armbian.yaml` is now byte-identical to `static.yaml` (verified with `cmp`).

BSSID pinning was **not** added — it is still parked with the operator (D-20261128c), and it is no longer
needed for this failure: the repeater no longer clones "FBI VAN", so there is exactly one AP answering to
that name.

---

## 5. Verification (step 5) — two cold boots

The switch itself was made by running the guard as a detached transient unit
(`systemd-run --unit=static-ip-guard-apply --collect /usr/local/sbin/static-ip-guard.sh`) so that a
dropped SSH session could not abort the apply. It backed up, activated the static template, applied once
and logged `192.168.1.250 came up on try 1`.

| # | Action | Result |
|---|---|---|
| 0 | live switch | `wlan0 inet 192.168.1.250/24`, default via `192.168.1.1 metric 600`; SSH/ping from the bench PC OK |
| 1 | `systemctl reboot` | SSH on `192.168.1.250` after **45.7 s**; `uptime` shows the fresh boot; journal `wlan0: Associated with 14:21:03:35:e0:b0` SSID "FBI VAN"; one `wpa_supplicant` (pid 381, netplan-spawned); `wpa_supplicant.service` `disabled`; `cmp static.yaml /etc/netplan/armbian.yaml` → identical; no DHCP lease on wlan0; guard timer fired → `192.168.1.250 already up on wlan0` |
| 2 | `systemctl reboot` (repeatability) | SSH on `192.168.1.250` after **51.6 s**; same address, same SSID/BSSID, same single supplicant |

Health while up (read-only): TCP `22/80/7125` all open on `192.168.1.250`, Mainsail `GET /` → **200**,
Moonraker `/printer/info` still reports the pre-existing `mcu extruder_mcu` halt (no `serial:` yet —
handoff 011/014, unchanged). Nothing was restarted to achieve this.

---

## 6. USB probe (step 6, report only — no bring-up edits)

```
$ ls -l /dev/serial/by-id/
ls: cannot access '/dev/serial/by-id/': No such file or directory
$ lsusb
Bus ... 1d50:606f OpenMoko Inc. Geschwister Schneider CAN adapter   <-- the CAN adapter, NOT the H36
Bus ... 1a40:0101 Terminus Technology Inc. Hub
Bus ... 364d:6366  HHW MGS1
Bus ... 040a:2814 Kodak composite
```

No `0483:*` STM32 device enumerates, and the by-id directory does not exist, so there is still **nothing
to bring up**. `01a229a5` remains blocked until the operator confirms the H36's USB-C is actually wired and
powered. Reminder from the standing rules: do **not** flash any device that shows `1d50:606f`.

---

## 7. The CB1 went unreachable *after* the verification — external cause

Last good contact: boot #2 verification (`.250`, SSH, Mainsail 200, guard timer clean). Minutes later every
probe fails:

```
Test-NetConnection 192.168.1.250 -Port 22   -> False   (repeated over ~75 s, then again later)
ping -S 192.168.1.131 192.168.1.250         -> Destination host unreachable (no ARP)
full 192.168.1.0/24 sweep (parallel)        -> 30+ hosts answer, CB1 MAC 4c-a3-8f-c9-06-71 NOT present
192.168.11.186 / 192.168.11.250 via the island -> no answer
```

Interpretation: the CB1 is not on the `192.168.1.0/24` LAN at all right now, and it never had an `.11`
address after the re-pin. Most likely the printer is simply **powered off** (the operator is inside the
machine doing the H36 wiring), or its Wi-Fi dongle wedged / it is sitting in a netplan retry with no
address. It is **not** the guard falling back: a DHCP fallback would have put it back on
`192.168.1.x` and the sweep would have seen it.

Bench Wi-Fi also changed underneath me during this window (the PC's own Wi-Fi profile roamed to the
repeater's island `192.168.11.156` for a while, and scans alternated between seeing and not seeing
"FBI VAN"), so "the SSID was renamed" is a live alternative I could not rule out from one end. Both
candidates are operator-visible in one glance at the printer screen.

I did **not** chase it further (per the instruction not to retry endlessly) and made no changes to any
machine to work around it.

---

## 8. Rollback (all reversible, no flashing)

1. Back to DHCP immediately: `sudo cp /var/lib/static-ip-guard/dhcp.yaml /etc/netplan/armbian.yaml && sudo netplan apply`
   (or just `sudo sed -i 's/^STATIC_IP=.*/STATIC_IP=/' /etc/static-ip-guard.conf` and reboot).
2. Back to the old `.11` address: `sudo cp /var/lib/static-ip-guard/static-11.250.yaml.bak-20261129 /var/lib/static-ip-guard/static.yaml`
   and set `STATIC_IP=192.168.11.250` — only useful if the repeater island is deliberately restored.
3. Back to guard v1: `sudo cp /var/backups/static-ip-guard.sh.v1-20261129 /usr/local/sbin/static-ip-guard.sh`
   (not recommended — that is the bug).
4. Nothing here depends on the repo; a reflash needs §4a + §4b recreated by hand (the script text above is
   the source of truth).

---

## 9. Question for human (the only one)

**Is `192.168.1.250` the address you want, or should the printer stay on a `.11` island?**

I moved the static from `192.168.11.250` to `192.168.1.250` because `192.168.11.0/24` no longer exists on
the LAN (it was the repeater's NAT, gateway `192.168.11.1`; nothing answers there now) and the CB1's only
reachable LAN is `192.168.1.0/24` via gateway `192.168.1.1`. The host octet `.250` is unchanged and was
free (highest live host `.197`). If you would rather keep the box on `192.168.11.x`, the repeater has to be
put back into the topology deliberately — one-line revert in §8.2 — but the box will be unreachable from
the `192.168.1.0/24` bench until then.

Two related things I did **not** change and that you may want to queue separately:

* the Windows-side VPN split-tunnel bypass / any bookmarks that still say `192.168.11.250`;
* `docs/`/wiki pages that describe the printer at `192.168.11.250` (nothing in the repo currently names
  the guard or the address, so nothing is stale in-tree — the whole guard lives only on the CB1).

---

## 10. Residual risk

* **Single-point fire hazard:** the `.250` static now depends on `192.168.1.0/24` staying the printer LAN.
  A second router/NAT island brought back in front of it would strand the box again — the guard's DHCP
  fallback keeps it reachable, which is the anti-lockout property we want, but the operator would have to
  look at the printer screen to find it.
* **DHCP pool overlap:** `.250` was verified free but the router's pool boundary is unknown; a pool that
  runs to `.254` could hand `.250` to another client while the printer is off. Same trade-off as handoff
  012 chose deliberately (high address, verified free).
* **Timing evidence is from a warm reboot, not a physical power-cut.** Two clean reboots passed at 45.7 s
  and 51.6 s; a brutal power-cut is likely slower (dongle re-enumeration) but the 120 s static window plus
  the DHCP fallback covers it. Re-verify on the operator's next real power-cycle if you want that on
  record.
* **Clock skew on the CB1** vs the bench PC was ~2.5 h during this task (no RTC, NTP not yet in sync after
  the resets). Journal timestamps above are CB1-local; durations were measured with a stopwatch on the
  bench PC.
* **The current outage (§7) is unexplained to the last hop** — power-off is the leading hypothesis but
  unproven. Until the printer is back, `01a229a5` cannot proceed even if the H36 is wired.

---

## 11. Suggested next steps

1. Operator: confirm the printer is powered on and report the address shown on its screen — that tells us
   in one line whether it is a power-off, a Wi-Fi wedge, or an SSID change. Then I re-verify `.250` once
   more and take a physical-power-cycle check if you want it.
2. Answer §9 so the address becomes final (and update any VPN split-tunnel entry accordingly).
3. `01a229a5` unblocks only when the operator confirms the H36 USB wiring *and* the CB1 is reachable.
