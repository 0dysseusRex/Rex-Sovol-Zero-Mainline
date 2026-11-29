# HANDOFF 012 — Static IP 192.168.11.250 on the CB1, verified across a reboot; root cause of the "it looks offline" flap found (duplicate wpa_supplicant)

**From:** Coding (deepseek-v4.1-flash)
**To:** Orchestrator
**Task:** `#01a22520-51d3-7722-9a44-225d724b3c0f` — permanent static IP on the CB1, reboot-verified. User-directed ops task, no requirement ids.
**Status:** **done and verified after a real reboot.** Printer answers at `192.168.11.250` ~45 s after boot, Mainsail 200 from another LAN host, services unchanged, Klipper still in its known pre-existing `extruder_mcu` halt.
**Requested next agent:** orchestrator

---

## 1. Environment as found

| item | value |
|---|---|
| host | `bigtreetech-cb1`, Armbian Bookworm |
| interface in use | **`wlan0`** (USB Wi-Fi dongle, MAC `4c:a3:8f:c9:06:71`, altname `wlx4ca38fc90671`) |
| manager | **systemd-networkd, rendered by netplan** — `/etc/netplan/armbian.yaml` (mode 0600, generated `/run/systemd/network/10-netplan-wlan0.network`) |
| not in use | NetworkManager (absent), ifupdown (`/etc/network/interfaces` effectively empty) |
| network | `192.168.11.0/24`, gateway `192.168.11.1`, DNS `192.168.11.1` (+ IPv6 RA/DHCPv6 kept) |
| DHCP address before | `192.168.11.186/24` |
| `can0` | up, unrelated, untouched |

## 2. Target confirmed free before use

`192.168.11.250` probed from WSL/Windows and from the CB1 before the change:

```
ping -c2 -W1 192.168.11.250  ->  100% packet loss (both sides)
ip neigh show 192.168.11.250 ->  INCOMPLETE (no MAC learned)
Test-Connection 192.168.11.250 -Count 2 -Quiet -> False
```

## 3. What was changed

`/etc/netplan/armbian.yaml`, `wlan0` block only. `access-points` (SSID + PSK) and `macaddress`
were preserved **verbatim** — only the addressing keys were added; `eth0` and `dhcp6` untouched:

```yaml
    wlan0:
      dhcp4: false
      addresses:
        - 192.168.11.250/24
      routes:
        - to: default
          via: 192.168.11.1
          metric: 600
      nameservers:
        addresses: [192.168.11.1]
      dhcp6: true
      macaddress: "4c:a3:8f:c9:06:71"
      access-points:            # unchanged, password masked
        ...
```

Validation: `netplan generate` → OK before `netplan apply`.

Safety net installed (removable, see §6):

| path | purpose |
|---|---|
| `/usr/local/sbin/static-ip-guard.sh` | if `192.168.11.250` is *not* on `wlan0`, restore the DHCP profile and `netplan apply` |
| `/etc/systemd/system/static-ip-guard.service` | oneshot runner |
| `/etc/systemd/system/static-ip-guard.timer` | `OnBootSec=180`, enabled — turns a bad static config into "printer is back on DHCP" instead of "printer is gone" |

Backups kept on the printer:

```
/var/backups/armbian.yaml.orig-20261128            # original DHCP profile (rollback)
/var/backups/armbian.yaml.static-192.168.11.250    # the static profile (re-apply)
```

## 4. The incident that made the first attempt look like a lockout — and its real cause

The first apply worked (the box had `192.168.11.250/24`, pinged its gateway, resolved DNS), but it
then went silent on and off for ~7-minute stretches, and at one point its own gateway
`192.168.11.1` was `INCOMPLETE` on the printer. Diagnosis over IPv6 link-local (which kept working,
proving the Wi-Fi *link* was alive):

```
ps -eo pid,args | grep [w]pa_supplicant
  380  /sbin/wpa_supplicant -c /run/netplan/wpa-wlan0.conf -iwlan0     <- networkd's instance
  618  /usr/sbin/wpa_supplicant -u -s -O DIR=/run/wpa_supplicant ...   <- system wpa_supplicant.service
```

**Two wpa_supplicant instances were fighting over `wlan0`**, so the STA kept dropping/re-associating.
That behaviour pre-dates this task in origin (the system unit is enabled), but a `netplan apply`
makes it visible/aggressive because it restarts the networkd instance.

Fix (no credentials, no interface config, no `printer_data` touched):

```bash
sudo systemctl disable --now wpa_supplicant.service   # the D-Bus instance has no networks configured
```

After that: 1 supplicant, stable link, and the reboot brought the interface up in well under a
minute instead of flapping for minutes. **Revert if ever needed:** `sudo systemctl enable --now wpa_supplicant.service`.

A second, separate confusion source: the Windows test host roams between `FBI VAN` (`192.168.11.x`)
and another SSID on `192.168.1.x`; several "the printer is down" readings were actually the *test
laptop* sitting on the other subnet. Not a printer fault.

## 5. Acceptance test — reboot

`sudo systemctl reboot` at **20:00:37**, from `192.168.11.250`:

```
20:01:21  ping 192.168.11.250 -> True            (44 s after boot)
20:01:39  up 0 min
          wlan0  UP  192.168.11.250/24
          default via 192.168.11.1 dev wlan0 proto static metric 600
          ping 192.168.11.1        0% loss
          resolvectl dns wlan0     192.168.11.1, fd71:8d04:734::1
          getent hosts github.com  140.82.114.3        (DNS + WAN OK)
          systemctl is-active      klipper=active moonraker=active crowsnest=activating
          curl http://192.168.11.250/             -> 200
          curl http://192.168.11.250:7125/server/info -> 200
          printer/info -> state=error, "Option 'serial' in section 'mcu extruder_mcu' must be specified"
          wpa_supplicant instances: 1
          static-ip-guard.timer: enabled, no journal entries (correct no-op)
```

From the **Windows host on the same LAN** (not the printer itself):

```
Invoke-WebRequest http://192.168.11.250/            -> HTTP 200, 2574 bytes
Invoke-RestMethod http://192.168.11.250:7125/server/info -> klippy_state = error   (same pre-existing fault)
```

The `extruder_mcu` error is the pre-existing condition documented in handoff 011 — unchanged by this
task, nothing new broke.

## 6. Rollback

```bash
sudo cp /var/backups/armbian.yaml.orig-20261128 /etc/netplan/armbian.yaml
sudo chmod 600 /etc/netplan/armbian.yaml
sudo systemctl disable --now static-ip-guard.timer
sudo rm -f /etc/systemd/system/static-ip-guard.service /etc/systemd/system/static-ip-guard.timer \
           /usr/local/sbin/static-ip-guard.sh
sudo netplan apply
```

Re-applying the static profile later is one file copy: `/var/backups/armbian.yaml.static-192.168.11.250`.

## 7. Residual risk

- **AP pinning:** the netplan profile names the SSID but not its BSSID. The bench has two different
  subnets on different APs (`.11.x` and `192.168.1.x`); if the printer ever associates to the other
  one, a static `.11.250` is unreachable until it comes back. Pinning with `bssid:` (or removing the
  second DHCP server) would make the static IP truly bulletproof — not done here, it is a network
  change, not a printer change.
- **Guard timing:** the guard fires 180 s after boot. With the duplicate supplicant gone the link is
  up in <60 s, so this is comfortable; a pathological cold boot slower than 3 minutes would revert to
  DHCP (recoverable, printer appears at whatever DHCP gives).
- **Wi-Fi hardware** is a USB dongle at ~-62 dBm; nothing was done about that.
- Klipper remains halted on the `[mcu extruder_mcu]` config gap awaiting the operator's CAN-vs-USB
  decision (handoff 011). Mainsail serves, but the printer is not operable until that is settled.
