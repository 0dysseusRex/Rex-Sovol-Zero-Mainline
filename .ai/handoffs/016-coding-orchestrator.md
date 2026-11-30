# Handoff 016 — Coding → Orchestrator

**Task:** `01a22a9f` — "Diagnose the CB1 `.11 ↔ .1` roaming flap (repeater clone), pin it to the real FBI VAN AP,
and migrate the static `192.168.1.250` to Ethernet once the cable is connected."
**Date:** 2026-11-29 · **Agent:** Coding (deepseek-v4.1-flash) · **Commits:** local only, push gate closed.

---

## One-paragraph answer

The flap is **not** a mid-session `wpa_supplicant` roam loop. At boot the CB1 associated to the repeater
(`02:16:78:24:b7:d4`) using **SSID `CIA TRUCK`** — i.e. `/etc/netplan/armbian.yaml` had been rewritten to the
repeater's network (neither guard template has ever contained that SSID; it came in from an operator-side
Wi-Fi UI / manual edit after the repeater was renamed). It took island DHCP **`.11.18`**; 180 s later guard
v2 restored the static "FBI VAN" template, which restarted the link onto the real AP and produced **`.250`** —
exactly the `.11.18 → .250` jump the operator described. Two defects came out of that: (**1**) no BSSID pin, so
which AP serves "FBI VAN" was left to signal strength, and (**2**) guard v2.1's "address already up → exit"
fast path ran *before* the template comparison, so a foreign netplan survived until the next boot and
guaranteed one flap per reboot. Both are fixed: the static template now pins **`bssid: 14:21:03:35:e0:b0`**
(visible in the generated `/run/netplan/wpa-wlan0.conf` as `bssid=14:21:03:35:e0:b0`), and guard **v2.2**
restores the template *first* (also `IFACE=`-parameterised for the coming Ethernet move). Reboot-verified:
**`.250` in 23.5 s**, **zero** associations to the repeater this boot, one `wpa_supplicant`, and the +180 s timer
logging `192.168.1.250 already up on wlan0` with no netplan touch.

**Part C (Ethernet migration) is deferred, and there is a blocking defect to report:** the CB1's wired port is
**`end0`** (dwmac-sun8i), *not* `eth0`, and the netplan stanza is `ethernets: eth0:` — a device that does not
exist. Nothing has ever configured the wired port, so **plugging a cable into the printer today does nothing at
all** (no DHCP, no address, no route). `end0` currently reports `NO-CARRIER`, so no cable is plugged yet; the
one-line rename + metric ordering needed for the migration is spelled out in §4 ready to apply the moment
`carrier` reads `1`.

---

## 1. Step A — forensics on the flap

### Evidence (current boot, before the fix)

```
$ ip -o link show | cut -d: -f2
lo  end0  can0  wlan0  wlan1                      # NO eth0 anywhere; wired port is end0
$ cat /sys/class/net/end0/carrier   -> Invalid argument      (admin down; later: NO-CARRIER)
$ cat /sys/class/net/end0/operstate -> down
$ ip -o link show end0              -> end0: <NO-CARRIER,BROADCAST,MULTICAST,UP>   (after manual `ip link set end0 up`)

# the boot association that produced .11.18:
wlan0: Trying to associate with 02:16:78:24:b7:d4 (SSID='CIA TRUCK' ...)
wlan0: Associated with 02:16:78:24:b7:d4
# ... 180 s later, guard v2 restored the static template:
static-ip-guard: activated static netplan template, applying once
wlan0: Trying to associate with 14:21:03:35:e0:b0 (SSID='FBI VAN' ...)
static-ip-guard: 192.168.1.250 came up on wlan0 at try 1
```

* `/etc/netplan/armbian.yaml` at that moment was **not** either guard template (`static.yaml` /
  `dhcp.yaml` both contain only `"FBI VAN"`, verified byte-wise) → it was an outside rewrite.
* Only **one** SSID is configured; no priority, no BSSID, no second network. So the choice of *which*
  "FBI VAN" BSSID to join was whatever `wpa_supplicant` picked, and the rewrite chose the repeater outright.
* Repeater identity: BSSID `02:16:78:24:b7:d4` = locally-administered clone MAC of `00:16:78:24:b7:d4`
  (advertises `CIA TRUCK` / `Repeater-B7D6`), island `192.168.11.0/24`, gateway `192.168.11.1` (LAN MAC
  `00:16:78:24:b7:d5`). The real AP is `14:21:03:35:e0:b0` (radio) / `14:21:03:35:e0:ac` (LAN), SSID
  "FBI VAN", LAN `192.168.1.0/24`, gateway `192.168.1.1`.
* Regulatory domain: no `iw`/`iwconfig`/`wpa_cli`/`rfkill` binaries are installed on this image, so
  `iw reg get` is not available; the kernel's `CTRL-EVENT-REGDOM-CHANGE ... alpha2=US` is the only regdom
  evidence. Nothing in the logs suggests a regdom/country problem.
* Single `wpa_supplicant` still holds: `systemctl is-enabled wpa_supplicant.service` → `disabled`; exactly one
  process, netplan-spawned (`-c /run/netplan/wpa-wlan0.conf -iwlan0 -Dnl80211,wext`).
* `wlan1` exists (second VAP of the same SDIO Wi-Fi module, shares `macaddress` parent), down and unmanaged —
  not involved, but note that the Wi-Fi hardware is **SDIO/mmc1**, not the USB dongle the earlier notes named.

### Root cause, stated plainly

1. **Operator-side netplan rewrite** to the repeater's SSID → island DHCP `.11.18` at boot.
2. **Guard v2.1 ordering bug**: `have_ip → exit 0` happened before the template comparison, so while `.250`
   was still up the guard considered everything fine and never undid the rewrite; the damage only surfaced at
   the next boot, and then as a flap.
3. **No BSSID pin** → the "FBI VAN" SSID alone did not determine which physical AP was joined.

---

## 2. Step B — pin to the real AP (done, verified)

### Change

`/var/lib/static-ip-guard/static.yaml` (the data-safe copy is also §5) gained one key under the network:

```yaml
      access-points:
        "FBI VAN":
          auth:
            key-management: "psk"
            password: <unchanged>
          bssid: "14:21:03:35:e0:b0"
```

Pre-edit copy: `/var/lib/static-ip-guard/static.yaml.pre-bssid-<ts>`. Netplan's `bssid` key is supported by
this version and lands in the generated wpa config (`bssid=14:21:03:35:e0:b0`, 132 B file) — no dispatcher
hack needed.

Deliberate choice: the pin lives **only in the static template**. `dhcp.yaml` (the anti-lockout fallback) stays
unpinned so that if that BSSID's radio is ever dead the box can still associate to whatever advertises
"FBI VAN" (e.g. the 5 GHz BSSID `:b1`) and stay reachable. Reachability beats determinism on the fallback path.

### Guard v2.2 (deployed, 3206 B, mode 755, sha256 `4d6d8d40…d5853`)

Full text is in `.ai/handoffs/015-coding-orchestrator.md` §4a for v2; the v2.1 → v2.2 delta is small but is the
whole point of this task:

```
-  # 2. Fast path: address already on the watched interface.
-  if have_ip; then exit 0; fi
-  # 1. netplan must be the static template
+  # 1. netplan must be the static template (also undoes operator-side rewrites).
   if ! cmp -s "$STATIC_TPL" "$NETPLAN"; then  ... restore + netplan apply ...
+  # 2. Fast path: address already on the watched interface.
+  if have_ip; then log "... already up ..."; exit 0; fi
```

plus `IFACE=${IFACE:-wlan0}` with `IFACE=wlan0` appended to `/etc/static-ip-guard.conf`, so the future Ethernet
switch is a config change, not a code change. Backup of v2.1/v2.0: `/var/backups/static-ip-guard.sh.v2-20261129`.
The wait-then-DHCP fallback (6 × 20 s) and "never lose the static template" semantics are unchanged.

### Verification (live, then across a reboot)

```
$ grep -E 'ssid|bssid' /run/netplan/wpa-wlan0.conf
  ssid=P"FBI VAN"
  bssid=14:21:03:35:e0:b0
$ ip -4 -o addr show dev wlan0
4: wlan0    inet 192.168.1.250/24 ...
$ ps -eo pid,cmd | grep [w]pa_supplicant
    393  /sbin/wpa_supplicant -c /run/netplan/wpa-wlan0.conf -iwlan0 -Dnl80211,wext
$ systemctl reboot   →  SSH on 192.168.1.250 after 23.5 s
$ journalctl -b | grep -c 'Associated with 02:16:78'   -> 0        # never touched the repeater
$ journalctl -b -t static-ip-guard
Nov 29 21:13:18 static-ip-guard[1864]: 192.168.1.250 already up on wlan0     # timer at +180 s, no netplan touch
$ cmp -s static.yaml /etc/netplan/armbian.yaml && echo MATCHES              -> MATCHES
```

Timing bonus: a deterministic BSS removed the 20–45 s of the previous "wait for the address" path — boot to
SSH went from 45.7/51.6 s (handoff 015) to **23.5 s**.

Health: TCP 22/80/7125 open on `.250`, Mainsail `GET /` → **200**.

---

## 3. Step C — Ethernet migration: **BLOCKED on hardware, and on a config defect**

| Check | Result |
|---|---|
| Cable present? | **No.** `end0` = `<NO-CARRIER,...>`, `carrier` reads 0 after `ip link set end0 up` |
| Wired interface name | **`end0`** (dwmac-sun8i driver), MAC not exposed while down; `eth0` does not exist on this box |
| Netplan stanza | `ethernets: eth0: {optional: true, dhcp4: true}` → **matches nothing**, so the wired port is never configured and never gets DHCP |
| Address on `end0` | none |

Per the assignment ("if no carrier … leave C for a follow-up pass without rebooting pointlessly") **nothing was
migrated**. The important part for the operator: **connecting the printer's Ethernet cable before that
follow-up will not make the printer reachable on the wired port** — the stanza is a dead name. It will keep
working over Wi-Fi (which it does, at `.250`), which is exactly how a "the cable is plugged in but nothing
happens" report would look.

### Ready-to-apply plan for the follow-up pass (all verified-safe on paper, none of it deployed)

1. In **both** templates rename `ethernets: eth0:` → `ethernets: end0:` with
   `optional: true`, `dhcp4: true`, and `dhcp4-overrides: {route-metric: 500}` so the wired DHCP default route
   wins over wlan0's static `metric: 600` while Wi-Fi stays configured.
2. Move the static identity to `end0`: `dhcp4: false`, `addresses: [192.168.1.250/24]`,
   `routes: [{to: default, via: 192.168.1.1, metric: 100}]`, `nameservers: [192.168.1.1, 1.1.1.1]`;
   **remove the address from wlan0** (keep the SSID + BSSID pin + `dhcp4: true`) so the two interfaces never
   fight over the same `/24`. Same address, so the operator's bookmarks keep working.
3. Set `IFACE=end0` in `/etc/static-ip-guard.conf` (guard v2.2 already reads it).
4. Reboot with the cable in, verify: `end0` carrier 1, address on `end0`, `wlan0` still associated to
   `14:21:03:35:e0:b0` as a fallback, SSH on `.250`, and the guard's +180 s line.
5. Rollback of step 2 is the current `static.yaml` (sha256 `22b4dbe5…e745f5`), kept as
   `static.yaml.pre-ethernet-<ts>` at that time.

Interface note for later: `can0` also exists on the box (the `1d50:606f` gs_usb CAN adapter). Untouched.

---

## 4. Step D — cross-reachability (answers the "why can't the PC see the printer" question)

Bench facts (Windows PC): Wi-Fi `192.168.11.156` (**repeater island**), Ethernet `192.168.1.131`
(**same router as the FBI VAN AP** — gateway `192.168.1.1` has LAN MAC `14-21-03-35-E0-AC`; AP BSSID is
`14:21:03:35:e0:b0`, same OUI/box). So the bench does **not** have a second `192.168.1.x` router — it has one
ALLO router plus the repeater's island.

| Source → target | Result |
|---|---|
| PC (Ethernet, `.1.131`) → printer `.1.250` ICMP | **OK** (42 ms, Wi-Fi hop) |
| PC (Ethernet) → printer TCP 22 / 80 / 7125 | **OK**, HTTP `GET /` → **200** |
| Printer (`.250`) → router `.1.1` ICMP / HTTP | **OK** (2/2, 200) — WAN is fine too (`api.ipify.org` 200, handoff 015 §2) |
| Printer → PC `.1.131:445` | **OK** (TCP open) — both directions work |
| PC sourcing from the **island** (`ping -S 192.168.11.156 192.168.1.250`) | **TIMEOUT** — the island has no route to the `.1` LAN |

Conclusion for the operator's report ("even with the repeater OFF, on FBI VAN Wi-Fi, my PC cannot reach the
printer via ethernet or other SSIDs"):

* Reaching `.1.250` **requires the client to be on `192.168.1.0/24`**. A client on the repeater's island
  (`192.168.11.x`) can never reach it — that is the failure mode I can reproduce, and it is also what the
  printer itself was doing at boot while it sat on `CIA TRUCK`.
* When both ends are on the router's LAN, wired↔wireless **is not isolated** on my bench (table above). So the
  router is not the blocker in the path I can test. What I could **not** test is the operator's own PC on
  FBI VAN Wi-Fi, because that would mean changing the Windows bench machine (out of scope): their remaining
  candidates are a VPN/split-tunnel entry still naming `192.168.11.0/24`, a stale ARP/route, or simply the
  printer being on the island at the moment they looked (which the flap guarantees happens).
* If the operator meant **cabling the printer**, that is the `eth0`/`end0` defect in §3 — the wired port was
  never configured, and the cable is not even detected yet.

No router settings were changed (per the brief).

---

## 5. IPv6 link-local lifeline (kept current, per task E)

```
wlan0  fe80::4ea3:8fff:fec9:671/64  (proto kernel_ll, from MAC 4c:a3:8f:c9:06:71)
end0   (none — down, no carrier)
router fe80::1621:3ff:fe35:e0ac on wlan0 (RA-learned, STALE) — 192.168.1.1 LAN MAC 14:21:03:35:e0:ac
```

Lifeline recipe unchanged: `ssh rex@fe80::4ea3:8fff:fec9:671%wlan0` works while the IPv4 address is broken, as
long as the client's interface is on `192.168.1.0/24` L2 (same as IPv4, the island cannot reach it). With the
BSSID pin, the link-local address is now also stable across boots (same interface, same MAC).

---

## 6. State of the box (for the record)

| Path | sha256 / size | Note |
|---|---|---|
| `/usr/local/sbin/static-ip-guard.sh` | `4d6d8d40…d5853` / 3206 B | v2.2: template-first, `IFACE`-aware |
| `/etc/static-ip-guard.conf` | `39a981cf…4e6dc` | `STATIC_IP=192.168.1.250`, `TRIES=6`, `SLEEP=20`, `IFACE=wlan0` |
| `/var/lib/static-ip-guard/static.yaml` | `22b4dbe5…e745f5` / 554 B | static `.250` + BSSID pin (active netplan, `cmp` identical) |
| `/var/lib/static-ip-guard/dhcp.yaml` | `029241aa…efd55` / 326 B | anti-lockout fallback, unpinned on purpose |
| `/var/lib/static-ip-guard/static.yaml.pre-bssid-<ts>` | 517 B | pre-pin template |
| `/var/backups/static-ip-guard.sh.v2-20261129` | 2738 B | previous guard |
| `/var/backups/static-ip-guard.sh.v1-20261129` | 313 B | the destructive original |

Cosmetic leftover: the unit description still reads "Revert wlan0 to DHCP if the static IP did not come up"
(v1 wording). Behaviour is v2.2; the description is a one-line `Description=` edit — not touched here to keep
the scope tight.

## 7. Rollback

* Undo the BSSID pin: `sudo cp /var/lib/static-ip-guard/static.yaml.pre-bssid-<ts> /var/lib/static-ip-guard/static.yaml`
  then `sudo systemctl start static-ip-guard.service` (v2.2 restores it into netplan and applies).
* Undo guard v2.2: `sudo cp /var/backups/static-ip-guard.sh.v2-20261129 /usr/local/sbin/static-ip-guard.sh`.
* Go back to DHCP: `sudo cp /var/lib/static-ip-guard/dhcp.yaml /etc/netplan/armbian.yaml && sudo netplan apply`.
* Note that a manual `netplan apply` on the pinned profile briefly drops wlan0; run it detached
  (`systemd-run --unit=… /usr/local/sbin/static-ip-guard.sh`) if you are on the box over SSH.

## 8. Residual risk

* **Single-BSSID dependency (by design):** if the 2.4 GHz radio `14:21:03:35:e0:b0` stops beaconing, the static
  path has no Wi-Fi at all; the guard then falls back to the *unpinned* DHCP profile so the box is still
  reachable on the router's LAN (possibly via 5 GHz). Verified only in code, not by breaking the AP.
* **Operator-side rewrites are now self-healing but still noisy:** any Wi-Fi UI that rewrites
  `/etc/netplan/armbian.yaml` is reverted at the next timer run (≤ 3 min after boot, or on service start) —
  which restarts the link once. Better to make operator-side SSID changes in `/var/lib/static-ip-guard/static.yaml`.
* **Part C is unverified** — nothing about `end0` has been exercised with a cable; the plan in §3 is
  paper-only. Do not treat "Ethernet" as done.
* **Client isolation on the ALLO router for Wi-Fi↔Wi-Fi pairs is untested** (would have required reconfiguring
  the bench PC). Wired↔wireless is proven working.
* The `.11` island is still on the air (repeater `CIA TRUCK`): any device that joins it drops out of
  `192.168.1.0/24`. The printer no longer can (BSSID pin + SSID), which is the point.

## 9. Suggested next steps

1. Operator: tell me when the Ethernet cable is in (or just say "go") and I run §3 end-to-end with a reboot;
   the address stays `192.168.1.250` so bookmarks keep working.
2. Operator: for the PC-side check, confirm the client is on `192.168.1.0/24` and that no VPN route claims
   `192.168.11.0/24`; if it still fails with both ends on the router's LAN, then it is AP/client isolation and
   the ALLO admin page is the place to look (not something I can change).
3. Do **not** re-add `CIA TRUCK`/island SSIDs to the printer; if an SSID change is ever needed, edit
   `/var/lib/static-ip-guard/static.yaml` (and the pin) instead of the live netplan.
4. `01a229a5` (USB bring-up) is still blocked: `/dev/serial/by-id/` absent, no `0483:*` device — unchanged by
   this task, no `printer.cfg` edits made.
