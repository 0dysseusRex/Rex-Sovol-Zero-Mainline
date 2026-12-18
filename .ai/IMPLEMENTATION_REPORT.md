# IMPLEMENTATION_REPORT — H36 Combo V2 / STM32H743 flash task

**Agent:** H36 Flash Engineer (Coding, deepseek-v4.1-flash)
**Task board id:** `01a21b5d-a7b3-7052-9b24-5bcc6c59f3ff`
**Target:** Sovol Zero, `192.168.11.186` (rex/trex, CB1 / Armbian)
**Date:** 2026-11-26
**Requirement ids touched:** none (infrastructure task, no `.ai/SOFTWARE_SPEC.md` id assigned)

## Summary

The requested flash could not be executed, and the evidence says it should not be executed as
briefed. Nothing on that machine is in Katapult/bootloader mode, there is no second MCU on the
bus, and the H743 device on `Bus 008 Dev 002` is the printer's **already-running Klipper
USB-to-CAN bridge**, not a board waiting to be flashed. Flashing it would remove the printer's
only CAN adapter.

The constructive half of the task was completed: a correct STM32H743 Klipper binary was built
out-of-tree, verified for geometry and config, and left on the printer at
`/home/rex/h743-build/out/klipper.bin`. The flash tooling question was also resolved — nothing
needs installing, because Katapult's own `flashtool.py` is already present and working.

## What was verified (read-only)

| Check | Command | Result |
|---|---|---|
| Bootloader present? | `~/katapult/scripts/flashtool.py -i can0 -q` | `Checking for Katapult nodes... CANBus UUID Query Complete` → **0 nodes** |
| Klipper CAN nodes | `klippy-env/bin/python klipper/scripts/canbus_query.py can0` | **Total 0 uuids found** |
| USB bootloader | `ls /dev/ttyACM* /dev/ttyUSB* /dev/serial/by-id/*` | **NONE** |
| DFU | `dfu-util --list` | dfu-util 0.11 installed, **no DFU device** |
| Identity of Bus 8 Dev 2 | `/sys/bus/usb/devices/8-1/{manufacturer,product}` | `manufacturer=Klipper`, `product=stm32h743xx`, `1d50:606f` (gs_usb) |
| Second H743? | `lsusb` (full list) | `1d50:606f` is the only Klipper/Katapult-class device; rest are hubs, a camera, `364d:6366` |
| CAN link health | `ip -s link show can0` | UP, 1 Mbit, ERROR-ACTIVE, 6056 RX / 1335 TX, **0 errors, 0 dropped** |
| Mainboard MCU alive | Moonraker `objects/query?mcu` | `mcu_version v0.13.0-579-g6416d3e2` |
| Printer's only fault | klippy log | `mcu 'extruder_mcu': Unable to connect` |

Interpretation: `manufacturer=Klipper` + `1d50:606f` gs_usb is Klipper's USB-to-CAN bridge in
**application mode** (Katapult would report `manufacturer=katapult`). It is the host's CAN
adapter and it is healthy. `[mcu extruder_mcu]` (~the H36 toolhead) is simply absent from the bus,
consistent with handoffs 002/003/005 recording it as not yet fitted.

## What was built

Built **out-of-tree** so the live `~/klipper` working tree and its `out/` were never touched:

```
BUILD=/home/rex/h743-build     # cp of ~/klipper, .git and out/ excluded
.config (per research/CAN-Bus-and-MCU-Flashing.md §4):
  CONFIG_MACH_STM32=y
  CONFIG_MACH_STM32H743=y
  CONFIG_STM32_CLOCK_REF_25M=y
  CONFIG_STM32_FLASH_START_20000=y        # 128 KiB bootloader offset
  CONFIG_STM32_USBCANBUS_PA11_PA12=y      # USB -> CAN bridge
  CONFIG_STM32_CMENU_CANBUS_PB8_PB9=y
make olddefconfig && make clean && make -j4
```

Artifact:

```
/home/rex/h743-build/out/klipper.bin   49120 bytes
sha256  5507b2bb326206d403366ca138336e7be10e76ca27dfa03dc117e2d454b20343
.text   0x08020000   (128 KiB app offset confirmed)
entry   0x8020000
links   out/src/generic/usb_canbus.o, out/src/stm32/fdcan.o
```

Generated `out/autoconf.h` confirms:
`MACH_STM32H743=1`, `HAVE_STM32_USBCANBUS=1`, `STM32_FLASH_START_20000=1`,
`STM32_CLOCK_REF_25M=1`, `STM32_CANBUS_PB8_PB9=1`, `USBCANBUS=1`.

Live tree untouched (verified after the build): `~/klipper/.config` still
`CONFIG_MACH_STM32F103=y`, `~/klipper/out` mtime still `Jul 22 21:15`, `git status` unchanged.

### Two build traps worth recording

1. A hand-written minimal `.config` is **not** enough. `Makefile:12` does `-include .config`,
   and `src/Makefile` keys off invisible symbols (`CONFIG_HAVE_GPIO`, `CONFIG_WANT_SPI`,
   `CONFIG_WANT_ADC`, …) that only appear after expansion. Without `make olddefconfig` only 4
   objects compile and the build dies at command-table generation with
   `Multiple definitions for command 'identify'`.
2. `tar --exclude=out` does **not** match member names written as `./out`; the stale `out/`
   comes along and injects old `.ctr` sections. Delete `out/` explicitly.

## Flash tooling answer

No install required, and the GitHub workaround in the brief is unnecessary:

- `~/katapult/scripts/flashtool.py` (43701 B, executable) **is** the Katapult-over-CAN flasher, and it runs.
- `picoprog` / `catflash` / `dfu-util` target DFU/UART bootloaders, not Katapult-over-CAN. Absent — irrelevant.
- `~/klipper/scripts/canbus_query.py` present.

The blocker is a missing device, not a missing tool.

## Why the flash step was not performed

1. No Katapult node exists on `can0` (0 nodes, twice, two different tools) and no USB
   CDC/DFU device exists. There is literally no endpoint to write firmware to.
2. The only H743 on the machine is the healthy CAN bridge. Reflashing it is a
   one-way risk to the printer's sole CAN interface with no offset to justify the risk.
3. `research/CAN-Bus-and-MCU-Flashing.md` §4/§5 conflicts with the live hardware: it prescribes
   CAN on PB8/PB9 for the H743, but the running mainboard reports
   `BUS_PINS_i2c1_PB8_PB9` — PB8/PB9 are **I2C1** there. So the doc's H743 recipe is not
   proven correct for this board, and my artifact inherits that uncertainty.
4. `.ai/HARDWARE_REVIEW.md` is `Approval: PENDING`, which by standing rule keeps pin-level
   firmware work queued.

## Residual risk

- The built `.bin` is **structurally** correct but not proven against H36 Combo V2 hardware
  (crystal, offset, CAN pins all come from a doc that the board's own pin map contradicts).
  Do not flash it to anything without confirming the board spec.
- The printer is currently in the same state as before this task: mainboard + can0 healthy,
  `extruder_mcu` unreachable. No regression was introduced.
- Scratch helpers live in `.tmp/` (untracked): `pssh.py` (paramiko SSH runner) plus the
  recon/build scripts. Not committed.

## Question for human

**What is H36 Combo V2 electrically, and is it actually fitted to the CAN bus?**
Project docs say the toolhead is STM32F103 / 8 KiB offset / CAN on PB8–PB9 and the only toolhead
images on the box are F103; the brief says H743. To proceed I need the board's MCU, HSE crystal,
Katapult app offset, and CAN pins — or a confirmation that the H36 is simply not connected yet
and this task should be re-queued.

---

# ADDENDUM — DFU phase (board plugged into the operator's PC)

**Date:** 2026-11-26 (later)
**Trigger:** operator connected the board by USB-C and put it in DFU mode.

## Result: the chip is NOT an STM32H743. It is an STM32G431.

`dfu-util-static.exe --list` (dfu-util 0.11, win64) reports:

```
Found DFU: [0483:df11] ver=0200, alt=2, name="@OTP Memory   /0x1FFF7000/01*01Ke", serial="206837555547"
Found DFU: [0483:df11] ver=0200, alt=1, name="@Option Bytes   /0x1FFF7800/01*40Be", serial="206837555547"
Found DFU: [0483:df11] ver=0200, alt=0, name="@Internal Flash   /0x08000000/64*02Kg", serial="206837555547"
```

Decoding the geometry is enough on its own:

- `@Internal Flash /0x08000000/64*02Kg` = 64 sectors × 2 KiB = **128 KiB of flash**.
  An STM32H743 has **2 MB** in 128 KiB sectors; an STM32F103 reports 1 KiB pages with option
  bytes at `0x1FFFF800`.
- OTP at `0x1FFF7000` and option bytes at `0x1FFF7800` are **STM32G4 family** addresses.
- A flash dump (below) shows `initial SP = 0x20008000`, i.e. **32 KiB of SRAM** — G431 again.
- PID `0483:df11` is ST's **ROM system bootloader**, not Katapult. Katapult does not present ST's
  DFU descriptors, so the board is in factory DFU (BOOT0), and no Katapult is in the picture here.

Therefore the STM32H743 image built earlier (`/home/rex/h743-build/out/klipper.bin`) is the
**wrong silicon** and was not flashed. Writing an H7 image would not run on a G4.

## The board already contains firmware

Read-only DFU upload of 128 KiB to `firmware/backups/h36-dfu-flash-dump-20261126.bin`:

- sha256 `6656EC3BB9587303C8C1F1D9CEC426B753A42180D48820D480EA6EEAC7F795FD`
- vector table valid: `SP=0x20008000`, reset handler `0x08000195` (Thumb)
- programmed region ends at `0xA9E7` → **43496 bytes**, everything after is blank `0xFF`
- i.e. one ~43.5 KB image starting at `0x08000000` (no bootloader offset), not a Katapult+app pair

This contradicts the brief's "H36 has no Klipper firmware loaded yet". Something is already on it.

## Local candidate firmware (not flashed)

`F:\AionUi\tools\klipper\.config` is a **full, previously-used G431 CAN config**:
`MACH_STM32G431`, `MCU="stm32g431xx"`, `FLASH_SIZE=0x20000`, 12 MHz clock ref,
`FLASH_START_0000`, `CANSERIAL` on PB8/PB9, `CANBUS_FREQUENCY=1000000`.
`out/klipper.bin` = 42456 B, built 2026-11-14, same `SP=0x20008000`.

Two reasons it was **not** flashed:

1. Provenance: that klipper source is a **shallow single-commit snapshot** (depth 1, no tags,
   HEAD `29d4ec2`) and does **not** contain the printer's commit `c9559fa0` (v0.14.0). MCU/host
   version compatibility with klippy `v0.13.0-579-g6416d3e2` is unproven.
2. It differs from what the chip actually holds: 75.55% of bytes differ over the common length.
   Flashing it would replace an existing image with a differently-configured one on a guess about
   HSE (12 MHz assumed vs 25 MHz stated in the brief) and CAN pins.

## Blocker for the rest of the plan

The CB1 printer is **unreachable**: 3/3 pings failed over ~5 minutes and paramiko/SSH times out
(it answered normally earlier the same session). So Katapult's `~/katapult/out/canboot.bin` could
not be inspected, no firmware could be rebuilt from the printer's own tree, and the post-flash
`canbus_query.py` verification cannot run.

## Tooling that now works

A Windows `dfu-util` 0.11 was downloaded to `.tmp/dfu-util-0.11-binaries/win64/` (the copy in
`F:\AionUi\tools\dfu-util` is a **Linux ELF** and cannot run on Windows). The DFU device has
WinUSB bound (`oem80.inf`), so `dfu-util` talks to it fine — enumeration and read-back both
succeeded. Flashing is mechanically ready; only a correct, justified image is missing.

## Updated question for human

**Is H36 Combo V2 an STM32G431 (128 KiB) board?** DFU says G431 unambiguously, and a G431 config
already exists in local tooling. If yes, the right next step is: bring the CB1 back up, rebuild
G431/CAN firmware from the printer's own klipper commit (`c9559fa0`) so versions match, then
`dfu-util -a 0 -s 0x08000000:leave -D klipper.bin`. If it is meant to be H743, then the board
plugged in is not the H36.

---

# ADDENDUM 2 — RESOLVED and FLASHED (vendor docs received)

The operator supplied <https://github.com/FYSETC/H36_Combo_V2/blob/main/README.md>. It confirms the
DFU inference exactly and settles every open value.

## Vendor spec (authoritative)

| Setting | Value |
|---|---|
| MCU | **STM32G431CBT3** (matches `64*02KiB` flash, 32 KiB SRAM) |
| Bootloader offset | **No bootloader** (`0x08000000`) |
| Clock | **12 MHz crystal** |
| Communication | **CAN on PA11/PA12**, 1 000 000 bit/s |
| Startup GPIO | **!PA2** (CAN/USB mux on PA2; low = CAN transceiver enabled) |

Corrections to earlier briefs: **not H743**, clock is **12 MHz not 25 MHz**, CAN is on
**PA11/PA12 not PB8/PB9**, and there is **no Katapult** stage at all. The `canboot.bin` on the CB1
is an STM32**F103** build for the old boards and is irrelevant here. `~/klipper/extras/` and
`~/moonraker-builds/` were never touched.

## Build

Source **Klipper tag v0.14.0 == commit `c9559fa0`**, verified via the GitHub API to be the exact
commit the printer runs, so klippy↔MCU protocol versions match. Built in WSL with xpack
`arm-none-eabi-gcc` 13.2.1.

```
CONFIG_LOW_LEVEL_OPTIONS=y
CONFIG_MACH_STM32=y
CONFIG_MACH_STM32G431=y
CONFIG_STM32_CLOCK_REF_12M=y
CONFIG_STM32_FLASH_START_0000=y
CONFIG_STM32_CANBUS_PA11_PA12=y
CONFIG_CANBUS_FREQUENCY=1000000
CONFIG_INITIAL_PINS="!PA2"
```

`STM32_CANBUS_PA11_PA12` depends on `HAVE_STM32_CANBUS || HAVE_STM32_FDCANBUS`; G431 is FDCAN, so
**stock Klipper needs no vendor patch** for this board.

Artifact: `firmware/h36-combo-v2/klipper-can-v0.14.0-gc9559fa.bin`
42008 bytes, sha256 `8F1372B97793118F9590C62A66AB5E01BF0748B776F242E18E5AEF820F0DB101`,
`.text @ 0x08000000`, entry `0x8000000`.
Config committed alongside as `firmware/h36-combo-v2/klipper-can.config`.

## Flash

```
dfu-util -d 0483:df11 -a 0 -s 0x08000000:leave -D klipper-can-v0.14.0-gc9559fa.bin
```

Result: `File downloaded successfully`, 42008 bytes at 100%. The trailing
`Error during download get_status` on the `leave` request is the standard STM32/dfu-util quirk —
the reset had already happened. Confirmation: `VID_0483` **disappeared** from the PC and no new
USB device appeared, which is exactly right for CAN mode with `PA2` driven low.

Backup of the previous flash content remains at
`firmware/backups/h36-dfu-flash-dump-20261126.bin`, so the board is fully recoverable.

## Printer-side state (CB1 recovered)

The earlier outage was a **reboot** (uptime ~1 min on return); `can0` is UP at 1 Mbit with clean
counters. Klipper is `active` but still reports `mcu 'extruder_mcu': No communication with MCU`,
which is expected: the H36 is on the operator's desk, not on the printer's bus.

## Remaining step: CAN discovery (not yet possible)

`canbus_query.py can0` → `Total 0 uuids found`, and it returns 0 **even with klipper stopped**
(verified by actually stopping the service with `sudo -S`, then restoring it). That is not a
firmware fault: the only MCU on the bus is the H743 USB-to-CAN bridge, which does not answer its
own broadcast. A genuinely wired node should appear.

To finish, once the H36 is wired to the printer's CAN bus:

```
sudo systemctl stop klipper
~/klippy-env/bin/python ~/klipper/scripts/canbus_query.py can0    # expect the new UUID
sudo systemctl start klipper
```

then set that UUID for `extruder_mcu` and restart Klipper.

---

# IMPLEMENTATION_REPORT — addendum 2026-11-28: unified Katapult + Klipper image for the H36

**Agent:** Coding (deepseek-v4.1-flash)
**Trigger:** direct user request (no handoff, no `.ai/SOFTWARE_SPEC.md` requirement id).
**Requirement ids touched:** none — user-directed firmware packaging, out of the requirement flow.

## Summary

Built and verified a single flashable image containing **both** Katapult (8 KiB bootloader at
`0x08000000`) and Klipper (app at `0x08002000`), so one ST-Link v2 SWD write produces a toolhead
MCU that can be updated over CAN afterwards without SWD. Neither half was changed in this task;
both were rebuilt with the exact menuconfig settings in the request.

Delivered under `firmware/h36-combo-v2/unified-katapult/`:

| artifact | notes |
|---|---|
| `h36-8kikatapult-pb8.bin` / `.hex` | CAN on PB8/PB9 — **as requested** |
| `h36-8kikatapult-pa11.bin` / `.hex` | CAN on PA11/PA12 — matches FYSETC README + all prior builds |
| `katapult-{pb8,pa11}.config`, `klipper-{pb8,pa11}.config` | resolved `.config` of each half |
| `build_unified_bin.sh` | reproducible build + merge of both variants |
| `verify_unified_bin.py` | offline layout/vector-table verifier |
| `README.md` | menuconfig tables, ST-Link commands, pinout caveat |

## Facts established while building

| Check | Result |
|---|---|
| Katapult supports PB8/PB9 on STM32G431 | yes — `CONFIG_STM32_MMENU_CANBUS_PB8_PB9`, `select CANSERIAL` (FDCAN1 `AF9`) |
| `katapult.bin` size vs 8 KiB offset | **3736 B**, 4456 B headroom — 8 KiB offset is valid, no 16 KiB fallback needed |
| Klipper app size / end address | 42176 B, ends at `0x0800C4C0` — 49.2 KiB of 128 KiB |
| Klipper version used | `v0.14.0` (`c9559fa`) = the printer's running version (from the earlier H36 build tree) |
| Application vector table | SP `0x20008000` (top of 32 KiB SRAM), reset `0x080090A5` |
| Byte-for-byte reproducibility | re-running `build_unified_bin.sh pb8` in a clean directory reproduced `d42fd109…c073` exactly |
| Klipper bootloader-entry support | `CONFIG_HAVE_BOOTLOADER_REQUEST` resolved in; `flashtool.py` can update over CAN later |

## Open question (do not flash blind)

The request specifies CAN on **PB8/PB9**; this repo's own record says **PA11/PA12**
(`firmware/h36-combo-v2/README.md` = FYSETC vendor README; handoffs/009 explicitly called PB8/PB9
the Sovol-original pinout and "wrong for this board"). Both were built so nothing is picked here.
Flashing the wrong pair is non-destructive — the node just stays silent, identical to the current
`Total 0 uuids found` symptom. The separate open `CANH`/`CANL` termination-trace defect (UCAN
bridge on order) would also block enumeration even with the correct image.

---

# IMPLEMENTATION_REPORT — addendum 2026-11-28: Klipper update-manager repair on the CB1

**Agent:** Coding (deepseek-v4.1-flash)
**Trigger:** user-directed ops task, task board `#01a22505-9ef1-7a10-b941-681059c2e17f` (no requirement ids).

## Summary

The Mainsail update manager could not update Klipper because `~/klipper` contained one zero-byte
ref file (`refs/remotes/origin/work-cartesian-20261125`) left by an interrupted fetch, which made
`git fetch origin --prune --progress` abort with `cannot lock ref ... reference broken`. The ref was
moved aside, the fetch and a fast-forward to `origin/master` were run, and Moonraker revalidated the
repo: `is_valid: true`, `commits_behind_count: 0`, `git_messages: []`.

Klipper went `c9559fa0` (v0.14.0) → `e6c3e65f` (v0.14.0-7). All 7 commits are host-side
(chelper/webhooks/docs/scripts); no `klippy/mcu.py` or MCU protocol change, so the existing MCU
firmwares remain compatible. No MCU was flashed, no repo re-cloned, no push.

Restarting klipper exposes a **pre-existing** config error, unrelated to the update:
`Option 'serial' in section 'mcu extruder_mcu' must be specified` — `printer.cfg` lines 34-35 have
both `canbus_uuid` and `serial` commented out. The same error appears 20× on 2026-11-26, 76× on
2026-11-27 and 52× today. `printer.cfg` was left untouched per the task constraints; restoring the
toolhead section is an operator decision (and the H36 is currently absent from both CAN and USB).

Details, evidence and the decision list: `.ai/handoffs/011-coding-orchestrator.md`.

---

# IMPLEMENTATION_REPORT — addendum 2026-11-28: static IP 192.168.11.250 on the CB1

**Agent:** Coding (deepseek-v4.1-flash)
**Trigger:** user-directed ops task, task board `#01a22520-51d3-7722-9a44-225d724b3c0f` (no requirement ids).

## Summary

`wlan0` on the CB1 (netplan -> systemd-networkd, `/etc/netplan/armbian.yaml`) now carries a permanent
`192.168.11.250/24`, default route via `192.168.11.1` metric 600, DNS `192.168.11.1`. WiFi
credentials, `macaddress`, `dhcp6` and `eth0` were preserved verbatim; nothing under
`~/printer_data`, `~/klipper` or `~/katapult` was touched. `netplan generate` validated the file
before it was applied.

Rollback profile `/var/backups/armbian.yaml.orig-20261128` and the static variant
`/var/backups/armbian.yaml.static-192.168.11.250` are kept on the printer, plus a boot-time guard
(`static-ip-guard.timer`, `OnBootSec=180`) that restores DHCP if the static address is ever missing
at boot.

Reboot-verified: 44 s after `systemctl reboot` the printer answered on `192.168.11.250`, gateway and
DNS worked, `klipper`/`moonraker` were `active`, Mainsail returned HTTP 200 both locally and from a
separate LAN host, and Klipper remained in its pre-existing `mcu extruder_mcu` halt (handoff 011) —
nothing new broke.

## Incident found on the way

The first apply appeared to lock the printer out for several minutes at a time. Real cause: **two
`wpa_supplicant` instances fighting over `wlan0`** — networkd's netplan-spawned instance plus the
system `wpa_supplicant.service` (D-Bus, no networks configured). `sudo systemctl disable --now
wpa_supplicant.service` left a single supplicant and stabilised the link; revert with
`sudo systemctl enable --now wpa_supplicant.service`. A second confusion source was the Windows test
host roaming between `192.168.11.0/24` and a `192.168.1.0/24` network.

Details, commands and residual risks: `.ai/handoffs/012-coding-orchestrator.md`.

---

# IMPLEMENTATION_REPORT — addendum 2026-11-29: static .250 revert forensics, guard v2, re-pin to 192.168.1.250

**Agent:** Coding (deepseek-v4.1-flash)
**Trigger:** task board `#01a229bb-2bb0-7f00-8500-e77ab2f7df21` (no requirement ids; operator-side network fix).

## Summary

The `.250 → DHCP` revert was the boot guard's own doing, not a netplan/dongle race: guard **v1** copied
the DHCP profile over the static profile and applied it whenever the static address was missing — a
one-way revert that permanently lost the static config and re-connected wlan0 on every boot. It fired at
`16:35:12` with `192.168.11.250 missing on wlan0 -> reverting netplan to DHCP`.

Beneath that sat an address-level error in the setup: `192.168.11.0/24` / gateway `192.168.11.1` is the
**Wi-Fi repeater's NAT island**, not the printer LAN. The real "FBI VAN" AP (`14:21:03:35:e0:b0`) serves
`192.168.1.0/24`, gateway `192.168.1.1`, with a working WAN (`https://api.ipify.org` → 200 from the CB1).
With the repeater reset, `.11` addresses are unroutable by construction, so the guard fired every boot.

Shipped: guard **v2** (non-destructive; retries static `TRIES×SLEEP` = 6×20 s; on failure swaps in the DHCP
template for anti-lockout but always keeps the static template for the next boot; empty `STATIC_IP` = total
no-op) plus a re-pin of the static profile to `192.168.1.250/24`, gateway `192.168.1.1`, DNS
`192.168.1.1, 1.1.1.1` (host octet and WiFi/`macaddress`/`dhcp6`/`eth0` settings unchanged). Templates live
in `/var/lib/static-ip-guard/{static,dhcp}.yaml`, config in `/etc/static-ip-guard.conf` (600), v1 script
kept at `/var/backups/static-ip-guard.sh.v1-20261129`.

Reboot-verified **twice**: SSH on `192.168.1.250` after 45.7 s and 51.6 s, correct SSID/BSSID, one
`wpa_supplicant`, guard timer logging `192.168.1.250 already up on wlan0`. Mainsail `GET /` → 200; Moonraker
still reports the pre-existing `mcu extruder_mcu` halt (no `serial:` yet).

USB probe (report only): `/dev/serial/by-id/` does not exist, no `0483:*` device in `lsusb` — nothing to
bring up, `01a229a5` stays blocked.

After the two verifications the CB1 dropped off the `192.168.1.0/24` LAN (no ARP entry, MAC absent from a
full sweep, nothing on `.186`/`.250`); leading hypothesis is that the printer was powered off for the H36
wiring. Not a regression of this fix (a DHCP fallback would still have been visible on the sweep).

Details, evidence, rollback and the one open question (accept `.1.250` as final vs. restore the `.11`
island): `.ai/handoffs/015-coding-orchestrator.md`.

---

# IMPLEMENTATION_REPORT — addendum 2026-11-29: .11↔.1 flap fixed (BSSID pin + guard v2.2), Ethernet migration blocked

**Agent:** Coding (deepseek-v4.1-flash)
**Trigger:** task board `#01a22a9f-ff30-7f62-a60d-171554aabd13` (D-20261129g: operator accepted `.1.250`, printer
to move to Ethernet).

## Summary

The flap was a boot-time AP-selection/rewrite problem, not a supplicant roam loop: `/etc/netplan/armbian.yaml`
had been rewritten to the repeater's SSID (`wlan0: Trying to associate with 02:16:78:24:b7:d4 (SSID='CIA TRUCK')`),
giving island DHCP `.11.18`; 180 s later guard v2 restored the static "FBI VAN" template, which restarted the link
onto the real AP and produced `.250` — the operator's `.11.18 → .250` jump. Contributing defect: guard v2.1
returned early on "address already up" *before* comparing the template, so a foreign netplan survived until the
next boot.

Shipped: **BSSID pin** `bssid: "14:21:03:35:e0:b0"` in `/var/lib/static-ip-guard/static.yaml` (confirmed in
`/run/netplan/wpa-wlan0.conf` as `bssid=14:21:03:35:e0:b0`; the DHCP fallback template stays unpinned on purpose)
and **guard v2.2** (`template-first`, plus `IFACE=` parameter for the future Ethernet switch; sha256
`4d6d8d40…d5853`). Reboot-verified: `.250` reachable after **23.5 s**, **zero** associations to the repeater,
one `wpa_supplicant`, guard timer logging "already up" without touching netplan, Mainsail 200.

Blocking discovery for the Ethernet migration: the CB1's wired port is **`end0`** (dwmac-sun8i), while the netplan
stanza is `ethernets: eth0:` — a nonexistent device, so the wired port is never configured and **plugging a cable
does nothing**. `end0` is `NO-CARRIER` (no cable) so the migration was deferred as instructed; the exact 5-step
plan is in `.ai/handoffs/016-coding-orchestrator.md` §3.

Cross-reachability: bench Ethernet `.1.131` is on the **same** ALLO router as the FBI VAN AP; PC→printer
(ICMP/22/80/7125, HTTP 200) and printer→PC (`.131:445`) both work, printer→router + WAN works; a client on the
repeater island (`192.168.11.x`) cannot reach `.1.250` (timeout) — which is the operator's symptom. No router
settings touched.

Details, evidence, rollback, IPv6 lifeline and residual risk: `.ai/handoffs/016-coding-orchestrator.md`.



---

## Addendum — 2026-11-29 — task 01a22aa2 / handoff 017: H36 Combo V2 toolhead pin audit + config build

**Verdict that changed the plan:** `hardware/h36-operator-refs/H36 Pin Definitions.txt` is the
**H36 Combo V1 (STM32G0B1T3, 64-pin)** pinout, not V2. It lists `IO.1 PC7`, `FAN0_TACH PC6`,
`CAN_RX PD0`, `CAN_TX PD1` — pads that do not exist on the 48-pin **STM32G431CB** that this board
actually carries (DFU on 2026-11-28 said STM32G431; FYSETC README/wiki agree; the V2 schematic
revision log says "V2.0: Change MCU to G431CxT3, Remap pin"). The file is line-for-line the wiki's
V1 table. FYSETC's V2 template is *also* mixed: V2 pins with a stale V1 `# IO.0: PA15 …` comment
block — almost certainly where the definitions file came from. Authority used: V2 schematic + V2
wiki table > V2 template + V2 one-key-test config (mutually consistent) > the V1 definitions file.

Operator decisions survive, pin numbers move: `IO.2` = **PB5** (was PA8), `IO.0` = **PB3** (was
PA15), `FAN1`+`FAN2` = **PB2+PB0** (was PB15+PB13), `FAN0` = **PB12**/tach **PB14**, `HE0` =
**PB13**, `TE0` = **PA3**, TMC: step **PB9** / dir **PC15** / enable **PC14** / uart **PB6** /
diag **PA13**, ADXL345 = **PA4/PA5/PA7/PA6**.

Shipped on the CB1 (`~/printer_data/config/printer.cfg`, backup `printer.cfg.bak-20261129-213912`
= `/var/backups/printer.cfg.pre-h36v2-20261129-213912`, sha256 `4f4b2dac…`; new sha256
`96090506…`; 117+/40- lines, archived as `hardware/h36-printer-cfg.diff`): rewritten `[extruder]`
(Sherpa V3: `gear_ratio: 50:8`, `rotation_distance: 22.99` ⇒ 870 steps/mm, PID **placeholder**,
`k2p_thermistor`, `pullup_resistor: 2200`, `max_temp: 360`), `[tmc2209 extruder]` (`run_current:
0.7`, `sense_resistor: 0.110`, `uart_address` dropped), `[adxl345]` replacing `[lis2dw]`,
`[multi_pin part_cooling_pins]` (PB2+PB0) feeding the existing `part_cooling_fan` object name so
the eight macro references keep working, `[heater_fan hotend_fan]`, `[neopixel toolhead_leds]`
(PB5, chain 3, GRB), `[temperature_sensor toolhead_mcu_temp]`, `[temperature_sensor driver_temp]`
(PA0) and `[stepper_x] endstop_pin: ^extruder_mcu:PB3` (IO.0, 2-wire NO switch, pull-up, no
inversion). Cartographer V4 and the Plimsoll ADS1220 ship as **commented placeholders**.
`[mcu extruder_mcu]` keeps its name and its `serial:`/`canbus_uuid:` stay commented.
One declared out-of-scope one-liner: `shaketune.cfg` `accel_chip: lis2dw` → `adxl345`.

QA (static, both MCUs, 15 cfg files, include-tree walk + `[board_pins]` alias resolution):
before — 51 pins, every one of the 14 toolhead claims wrong for a V2 board (including
`enable = PA11 = USB_DM` and `uart = PA12 = USB_DP`); after — **56 pins, 19 on `extruder_mcu`,
0 duplicates, 0 invalid G431CB pads, 0 malformed values**; 55 sections parse; main MCU's only
"duplicates" are the pre-existing duplicated `[filament_switch_sensor filament_sensor]` section
and the two TMC5160s sharing software-SPI lines (legal). No Klipper restart, no flashing, nothing
energized — klippy still cannot start without the toolhead MCU (unchanged).

Open: **one question** — the Plimsoll docs put ADS1220 MOSI on **PB13**, which is the `HE0` heater
gate on V2; the expansion header only carries PA13/PA14/PA15/PB7/PA1/PB10/PB11, so the operator
must trace that wire (candidates PB10/PB11) before `[load_cell]` can be enabled. Also flagged:
`sovol_eddy.cfg` still claims PB10/PB11 for a probe that is not on this toolhead and must be
retired before Cartographer/Plimsoll; the duplicate filament-sensor section silently overrides
`pause_on_runout`; the V2 wiki reports the `HE0` top silk `+`/`−` swapped.

### 01a22aa2 addendum — Plimsoll MOSI answered: PA13

Operator answer (verbatim): **"The correct MOSI pin is PA13."** The `[load_cell plimsoll]` block
went from a commented placeholder to **active** in `~/printer_data/config/printer.cfg`
(lines 469–477; backup `printer.cfg.bak-20261129-214940` taken first; new sha256
`0434d5156734b3e98e37b7cd1feb95753789234950973a8d11c1fd3092645ee2`):

```
[load_cell plimsoll]
sensor_type: ads1220
cs_pin: extruder_mcu:PA14
data_ready_pin: extruder_mcu:PA1
spi_software_sclk_pin: extruder_mcu:PB7
spi_software_mosi_pin: extruder_mcu:PA13
spi_software_miso_pin: extruder_mcu:PA15
gain: 128
sample_rate: 660
```

QA re-run: **61 pins claimed overall, 24 on `extruder_mcu`, 0 duplicates, 0 invalid G431CB pads,
0 malformed values**; `PA13` appears exactly once (the load cell — `[tmc2209 extruder] diag_pin`
stayed commented); 56 sections parse; only the pre-existing duplicate
`[filament_switch_sensor filament_sensor]` remains; `[probe_eddy_current eddy]` still active
(`sovol_eddy.cfg` untouched). No restart, no flash, nothing energized.

Consequences recorded: PA13 = `Driver_DIAG`/`SWDIO` and PA14 = `SWCLK`, so SWD debugging needs the
load cell disabled; `[load_cell]` is a sensor, not a probe — `[load_cell_probe]` (exclusive with
`[probe]`/`[probe_eddy_current]`) is the next step and needs `sovol_eddy.cfg` retired first.
Question for the human: **none**.

### 01a242ae — live config snapshot + bring-up close-out (01a229a5)

**Read-only on the printer** (no config edits, no restarts, no motion, no heating, no flashing).

Snapshot: `Live Printer/config/` = the 16-file live include tree of
`~/printer_data/config/printer.cfg`, copied over SFTP and verified hash-for-hash against the
printer (`Live Printer/manifest.tsv`, `Live Printer/README.txt`, snapshot 2026-12-04T20:13:18Z,
live `printer.cfg` sha256 `91257d0bbc9ca2055fd01de871b166d987163073cbff74a1fdf24e37e345d057`).
`git check-ignore` confirms `.gitignore:17` ignores the folder and `git ls-files "Live Printer"`
returns nothing — it is invisible to git, not untracked-listed. Branch policy stated in the
README: never merge live into the repo, never `git add` it.

**01a229a5 closed** on evidence:
* `/dev/serial/by-id/usb-Klipper_stm32g431xx_470062000B50475531373820-if00 -> ttyACM0`
  (created at boot 12:56; the surviving unit's serial, not the dead `24003…` board).
* `lsusb`: `1d50:614e` Klipper CDC (not Katapult `1d50:606f`) on bus 008, through the
  camera-header's internal 4-port hub.
* `systemctl is-active klipper` = active, `NRestarts=0`; klippy.log shows
  `Loaded MCU 'extruder_mcu' 143 commands (v0.14.0-7-ge6c3e65f)`,
  `CONFIG_MACH_STM32G431=y`, `CONFIG_STM32_FLASH_START_0000=y` (direct USB, no bootloader
  offset), `Configured MCU 'extruder_mcu' (1024 moves)`.
* Moonraker: `state: ready`, `state_message: "Printer is ready"`; object query answered with
  no motion — `extruder 27.33 °C / target 0`, `load_cell plimsoll` live with `errors 0`,
  `neopixel toolhead_leds` = 3 pixels, `homed_axes ""`.

The live `[mcu extruder_mcu]` already carried the correct `serial:` before this pass
(`printer.cfg` line 36); the file's own evidence puts that hand edit between 2026-11-29 21:52 and
2026-12-02 22:32 (operator side — the repo's 11-29 audit left the section with no live serial).
Stale-comment and firmware-version-skew observations are recorded in handoff 018 §5 and were not
changed. Question for the human: **none**.

### Order 3 — X-homing `extruder_mcu` drop forensics (handoff 019)

**Forensics only.** No motion commanded, nothing edited, nothing restarted, nothing flashed.

The one recorded failure (2026-12-04 12:50:46) reads, in order: `gcode/script G28` →
`TMC 'stepper_x'` **and** `TMC 'stepper_y'` report `GSTAT 00000005 reset=1(Reset)
uv_cp=1(Undervoltage!)` → `b'Got EOF when reading from device'` → 4.5 s of silence →
`Timeout with MCU 'extruder_mcu'` → `Lost communication` → shutdown; Moonraker logs
`G28 script returned: Homing failed due to printer shutdown`.

Conclusions:
* `uv_cp` is a TMC5160 hardware bit read by the **main** MCU over SPI — no USB fault can set it,
  so the "flaky hub" theory cannot be the cause.
* Both drivers latch it because CoreXY drives both motors for an X move; it is a *move-dependent*
  supply event, not driver X vs driver Y.
* The toolhead MCU reported **no** fault — the host got a CDC EOF, i.e. the device disappeared. The
  H36's USB descriptor says `Self Powered` / `MaxPower 100 mA`, so it lives on the loom's 24 V;
  USB VBUS cannot keep it alive.
* The X endstop is on the same MCU (`^extruder_mcu:PB3`, `trsync`), so a toolhead brownout
  necessarily aborts X homing.
* CB1 evidence: `Unsafe Shutdown Count` 198 → 199 (12:51:07) → 202 (12:56:13) — the board lost
  power twice around the failure (question to the operator: manual or spontaneous?).

Ranked: H1 24 V rail collapse at X-move start (High), H2 toolhead loom / X drag-chain wiring fault
(High), H3 X mechanical bind raising current (Medium), H4 USB/hub only (Low — contradicted),
H5 G431 firmware fault (Very low — no MCU shutdown message). Test plan: 24 V terminals and drag-chain
inspection, continuity wiggle test, motor phase resistance, hand-push bind check, a 24 V min-hold
meter during a 10 mm X jog, then **one** supervised `G28 X` with a klippy.log tail (order of UV vs.
EOF is the discriminator), and only with approval a reversible `run_current`/`homing_speed`
diagnostic. One question for the human (power-cycle at 12:51/12:56: operator or spontaneous?).

### Order 4 (task 01a242ae-a531) — hotend fan "stuck at 70 %": duty vs RPM vs pull-up

Reported symptom: the hotend fan only ever shows as running at 70 %. Diagnosed on the live CB1
(handoff 020). No motion, no flashing, one inert config token, docs-only commit.

* **The 70 % is `fan_speed: 0.7`, a constant duty**, rendered by Mainsail as a percentage. A
  `[heater_fan]` is only ever off or at `fan_speed`, so that number cannot vary. Not a fault.
* **`rpm` does exist for `[heater_fan]`** in v0.14.0-7 (`get_status` -> `{'speed','rpm'}`; live object
  keys `['rpm','speed']`), and **it is exactly 0.0** whenever the fan is commanded.
* **Control that proves the host pipeline:** `fan_generic exhaust_fan` (main MCU `PB0`, tach `PB1`) read
  **2139–2161 rpm** at `speed 0.5`, and back to 0.0 at 0. So Moonraker/Klipper RPM reporting works on
  this machine; the hotend fan simply produces no edges.
* **Pull-up ruled out by experiment:** `tachometer_pin` changed to the vendor's `^extruder_mcu:PB14`
  (STM32 internal pull-up, exactly FYSETC's H36 V2 sample), `RESTART` -> `ready`, re-measured:
  **still 0.0**. `pulse_counter.MCU_counter` calls `lookup_pin(can_pullup=True)`, so `^` is honoured;
  `src/pulse_counter.c` polls `gpio_in_read()` at 1.5 ms (≈330 Hz ceiling, far above a 2510 fan).
* **PPR ruled out by arithmetic:** `rpm = freq * 30 / ppr`; a wrong `tachometer_ppr` (2 vs 1) halves a
  *non-zero* reading, it cannot yield a flat zero. `tachometer_ppr`/`tachometer_poll_interval` were
  deliberately left alone.
* **Pin matrix re-run:** 62 pins / 2 MCUs / 0 invalid / 0 problems; `PB14` claimed once
  (`printer.cfg:448 tachometer_pin`), `PB12` once (`printer.cfg:447 pin`); the 4 duplicates are the
  known benign ones (shared TMC SPI PB4/PB5/PB6, duplicate filament sensor section on PB2).
  `cfg_check`: 60 sections, `[heater_fan hotend_fan] ok`, no malformed pin values.
* Live config delta (operation, not committed): one token, backup `printer.cfg.bak-20261204-134229`
  (verified 17958 B / old sha `91257d0b…d057`), new sha `3e43061e…d214` / 18196 B; `Live Printer/`
  refreshed (only `printer.cfg` differs) and still git-ignored.
* Vendor facts used: H36 Combo **V2** page (G431) — Fan0 = `24V` / `GND(PB12)` / `TACH(PB14)`; 3-wire
  fans connect straight in; the `[output_pin fan0_power]`/`PA10` pattern is **4-wire only** and must
  not be used here; `tachometer_pin: ^H36_combo:PB14` in their sample; fan headers have a 24 V/5 V
  jumper.
* **Conclusion:** physical, upstream of the MCU. Either the fan is not turning (supply/jumper/dead) or
  there is no tach wire on `PB14` (2-wire fan, or the tach lead is not landed). One question for the
  human: is the fan spinning, and is it 2-wire or 3-wire?
* Weak-but-noted datum: cooldown with the fan at 0.7 ran ~0.1 °C/s (65 -> 50 °C in about two minutes),
  consistent with little airflow but not proof at a 25 K ΔT. A 49/52 °C heater-power airflow test was
  inconclusive (`power ≈ 0.005` in both arms). No heat above ~74 °C was used.
* Tests: `py -3 -m unittest discover -s tests -v` -> **36 tests OK**; `pin_matrix.py` -> 0 problems;
  `cfg_check.py` -> OK.
### Order 3b (task 01a242bc) — the loadcell-push link drop, and the 019 ranking revision

Read-only forensics. No config edit, no RESTART of my own, no motion, no push repro. Written into
handoff 019 as **§8 (revision 2026-12-04b)**; §1-§7 of 019 remain the 12-04a record.

* **CTX (operator disclosure): the 12:51/12:56 CB1 reboots were deliberate power-cycles**, so the
  `Unsafe Shutdown Count` evidence in 019 is withdrawn and the "did the CB1 reboot" branch is closed.
  The whole retained log holds **exactly 2** klippy shutdowns (lines 3605 and 15243 of `klippy.log`).
* **Event 2 found and dated: 13:22:57 (CB1 clock).** Kernel ring buffer, bus 8 = the camera-header hub:
  `usb 8-1.4: USB disconnect, device number 7` then, 3 s later, `usb 8-1.4: new full-speed USB device
  number 12 … idVendor=1d50 idProduct=614e bcdDevice=1.00 … stm32g431xx … SerialNumber
  470062000B50475531373820`. **The H36 detached from the USB bus by itself and re-attached**, same port,
  same firmware, never entering the bootloader. klippy then logged `Got EOF` →
  `Timeout with MCU 'extruder_mcu' (eventtime=1241.976483)` → `Lost communication`.
* **The main board was healthy**: `send_seq=5869 receive_seq=5869 bytes_retransmit=0`, and the H743 on
  bus 5 shows no USB event at 13:22:57 (its only events are the ones each explicit restart causes).
  The CB1 did not reboot — boot 0 `730f770b…` from 12:56:06 is still current at 13:58 (`up 55 min`).
* **No 24 V undervoltage in event 2.** Only `TMC 'stepper_z' GSTAT 00000001 reset=1` (the same latched
  power-on bit appears in event 1) — **`stepper_x`/`stepper_y` did NOT latch `uv_cp`**, unlike event 1
  where both did (`GSTAT 00000005 reset=1 uv_cp=1(Undervoltage!)`). The machine was idle: last gcode was
  `Must home X and Y axes first` x2, `gcodein=0`, no targets, no motion.
* **`8-1.2` low-speed `error -62` storm is a red herring**: it fires at *every* H36 re-enumeration today
  including the three deliberate ones (13:22:57, 13:23:49 `FIRMWARE_RESTART`, my own 13:42:38 `RESTART`).
* **Recovery**: `Failed automated reset of MCU 'extruder_mcu'` (13:23:43); a plain `RESTART` at 13:23:37
  was not enough, the MCU needed `FIRMWARE_RESTART` (13:23:49 → re-enumerated 13:23:52).
* **Revised ranking**: AH1 mechanical intermittency of the toolhead **USB** path (High, new #1);
  AH2 mechanical intermittency of the toolhead **24 V feed** → H36 regulator brownout → MCU reset →
  identical USB signature (High, indistinguishable in logs, and the only story that unifies both
  events); AH3 **Plimsoll/strain-gauge harness** short (Medium, new — a push loads exactly this wiring);
  AH4 shared 24 V rail sag (Medium-low, demoted: explains event 1's uv_cp, cannot explain event 2);
  AH5 X endstop PB3 short (Low, demoted); AH6 firmware (Very low). CB1-reboot branch withdrawn.
  Two events may still be two different faults — stated explicitly rather than assumed away.
* Sharpened operator inspection card (printer off): USB path at all four joints + meter continuity while
  flexing; toolhead 24 V crimps/heat marks; Plimsoll harness routing and 3V3-vs-GND intermittent short;
  and only then one instrumented push with a meter attached. Plus a mitigation: give the toolhead USB a
  dedicated strain-relieved run instead of the camera-header port.
* One non-blocking question: **does 13:22:57 match the operator's push?**
* Note for the record: no journal records exist before the 12:51:01 boot, so event 1 has no kernel-side
  evidence; and `GSTAT` is latched/read-clear, so absence of `uv_cp` in event 2 is meaningful but
  event 1's uv_cp cannot be timestamped to the millisecond.
* Tests: `py -3 -m unittest discover -s tests -v` -> 36 tests, OK.
### Order 5 (task 01a242ae-a532) — STOPPED on the order's own condition: the eddy IS the Z probe

Read-only pass. **Nothing on the CB1 was changed** — no config edit, no backup needed, no clone into
place, no RESTART, no flashing. Handoff 021. Task left `in_progress` pending one answer.

* **The order's constraint is contradicted by the machine.** `printer.probe.name ==
  "probe_eddy_current eddy"` (live Moonraker), and `[stepper_z] endstop_pin: probe:z_virtual_endstop`
  (`printer.cfg:168`). Mechanism: `probe_eddy_current.py:732` calls `probe.HomingViaProbeHelper`, and
  `probe.py` registers chip `probe` + implements only `z_virtual_endstop`. There is **no `[probe]`
  section anywhere** in the 16-file include tree, and `[probe_pressure]` registers chip `probe_pressure`,
  so nothing else can supply it.
* **Removing the eddy today strands the printer**: `probe:z_virtual_endstop` unresolvable → klippy never
  reaches `ready`; `[bed_mesh]` needs `lookup_object("probe")`; the `G28` override in `Macro.cfg:61`
  indexes `printer.configfile.settings['probe_eddy_current eddy']` and would KeyError on every home.
  Ten dependencies enumerated in handoff 021 §3 (incl. the mesh itself living in `sovol_eddy.cfg`,
  `[axis_twist]`, `EDDY_CALIBRATE_*`, the display menu, and the orphaned SAVE_CONFIG block).
* **"Point stepper_z at the bed load cell" does not rescue it**: `probe_pressure` does implement a
  `z_virtual_endstop` endstop chip, but it does not satisfy `[bed_mesh]`, and `[safe_z_home]
  home_xy_position` is 76.2,76.2 while the cell sits at ~X25 Y20 per `probe_pressure.cfg` — homing there
  would drive the nozzle into the bed.
* **The config already documents the intended swap** (`printer.cfg:476-478`, `496-497`): Cartographer
  "requires (a) its by-id serial and (b) retiring [probe_eddy_current eddy] — Klipper allows only one
  probe". So the design is a *swap*, not a removal with a probe-less gap.
* Prep delivered for part (B), so the answer is immediately actionable: upstream is
  **`Cartographer3D/cartographer-klipper`** (the repo name in the order does not exist), reachable by git
  from the CB1, `master` HEAD `d8fbed7` (2026-03-19, "Fix Klipper v0.13 API change: register_response →
  register_serial_response"); **pyusb 1.3.1 + pyserial 3.4 already in `klippy-env`**; no
  `cartographer.py`/`scanner.py` present; three existing `[update_manager]` blocks in `moonraker.conf` to
  copy the pattern from; the commented `[mcu cartographer]` + `[probe] pin: cartographer:PA3` placeholder
  already sits at `printer.cfg:476-488`.
* **Permission gap flagged**: installing writes into `~/klipper/klippy/extras/` and touches
  `moonraker.conf` + `klippy-env`, all previously off-limits without explicit permission.
* **Question asked (one), three options**: (a) swap-in-place — install the Cartographer software now,
  keep the eddy live, retire it in the same edit that enables Cartographer (recommended, no probe-less
  window); (b) eddyless now and accept a printer that cannot home or mesh until the hardware arrives;
  (c) promote the bed load cell to the Z endstop (needs `home_xy_position` moved + mesh dropped/shimmed).
* State verified unchanged afterwards: `state=ready`, `v0.14.0-7-ge6c3e65f-dirty`,
  `load_cell plimsoll` sample_rate 660 / errors 0, `probe.name = probe_eddy_current eddy`, printer.cfg
  sha256 still `3e43061e…d214`, no new backups, no restarts.
* Tests: `py -3 -m unittest discover -s tests -v` -> 36 tests, OK.

### Order 5 part B/C (task 01a242ae-a532) — Cartographer V4 software installed inert, verified after restart

**Scope note.** Part A of the order (remove the eddy) remains **stopped** at the order's own premise
clause, recorded in handoff 021 and left untouched here. This addendum covers only the half of the order
that does not depend on the eddy decision: install the Cartographer V4 software in USB mode, keep it
inert, restart, verify no regression.

**Review status.** Part B/C accepted by the orchestrator, and the single judgement call — skipping the
upstream `requirements.txt` pip step — **approved on the record**. The approval is conditional on the
three modules continuing to import-smoke-test clean under the existing `klippy-env` and on no device
being physically present; if upstream ever demands its pins at real bring-up, that becomes its own task
with a ShakeTune compatibility check first. Recorded in handoff 022 §3 item 2.

**Requirement coverage**

| id | change | path | test | result |
|---|---|---|---|---|
| Order 5(B) install | clone upstream, symlink 3 driver modules into the klipper tree, register them in `.git/info/exclude`, add `[update_manager cartographer]`, add a fully-commented non-included `cartographer.cfg` | `/home/rex/cartographer-klipper`, `~/klipper/klippy/extras/{cartographer,scanner,idm}.py`, `~/klipper/.git/info/exclude`, `~/printer_data/config/{moonraker.conf,cartographer.cfg}` | import smoke test (`import extras.<mod>` under `klippy-env`, 3/3 OK) + Moonraker `machine/update/status` | OK — tracked as `v1.2.5-0`, `is_valid`, no warnings |
| Order 5(C) verify | klipper restart, state, load-cell health, pin regressions | live CB1 | `machine.services/restart?service=klipper`, then object/section diff + log scan | OK — `ready`, 205 sections, 152 objects, `ADDED: NONE`, `REMOVED: NONE` |
| Order 5(A) remove eddy | **not done** — blocked by the premise check | — | — | STOPPED, question open (021 §5) |

**Key facts**

* Upstream used: `Cartographer3D/cartographer-klipper`, HEAD `d8fbed7` = tag **`v1.2.5`** (2026-03-19).
  The order's `esoterical/Cartographer3D` does not exist on GitHub. Network from the CB1 to
  github.com / codeload is fine (HTTP 200) — `git clone` worked; the old wget-to-GitHub note does not
  reproduce this way.
* The machine hosts **python 3.13.5** with **numpy 2.2.2 / scipy 1.18.0 / matplotlib 3.9.4** already in
  `klippy-env` (owned by `[update_manager Klippain-ShakeTune]`, which also declares that virtualenv).
  Upstream `requirements.txt` pins `numpy~=1.16` -> running `install.sh`'s pip step would **downgrade
  numpy to 1.x** under scipy 1.18 for no benefit (the device is absent, the modules are never imported).
  Only the install *mechanism* was replicated (symlinks + exclude), not the pip step. This is the single
  judgement call in the pass and it is called out in handoff 022 §3.
* Nothing is enabled. `cartographer.cfg` has **zero** active `[...]` sections and is not `{include}`d;
  klippy's 205 sections are identical before and after, and no `cartographer`/`scanner` object exists.
  `printer.probe.name` is still `probe_eddy_current eddy`, so Part A's subject is untouched.
* `[load_cell plimsoll]` re-checked after the restart: `sample_rate 660.0 / errors 0 / overflows 0` —
  identical to the order-4 baseline, i.e. bed-loadcell Z probing was not disturbed.
* `printer.cfg` sha256 unchanged at `3e43061e240058c6e2b50f78379edcca998b2948bf59d6a3de12c2cb6384d214`
  (18196 B). `moonraker.conf` appended by 13 lines, backup `moonraker.conf.bak-20261204-140942`.
  A no-edit safety copy `printer.cfg.bak-20261204-140942` was taken anyway.
* `Live Printer/` refreshed (it now also mirrors `moonraker.conf` and `cartographer.cfg`, because both
  are live state this order changed); still git-ignored, still never staged.
* Tests: `py -3 -m unittest discover -s tests` -> 36 tests, OK.

### Task 01a243c5 — reconcile the operator's manual fan edits, apply datasheet tach settings, verify scale

**Requirement coverage**

| id | change | path | test | result |
|---|---|---|---|---|
| (a) diff the operator's edits | compared the 21:09Z snapshot against his live file | `printer.cfg` | `git diff --no-index` old snapshot vs new | 3 edits, net -3 B, all in `[heater_fan hotend_fan]` + `[fan_generic part_cooling_fan]` |
| (b) add `tachometer_ppr: 2` + `tachometer_poll_interval: 0.0005` | added both exactly per the fan datasheet, replaced the now-false `^` comment | live `printer.cfg:447-470` | restart + `configfile.settings` | loaded: `ppr 2`, `poll 0.0005`, `fan_speed 1.0` |
| (c) verify with the fan running | `M104 S55` (no motion, no filament), sampled, `M104 S0`, cooled | live | Moonraker `objects/query?heater_fan hotend_fan` | fan reached duty 1.0 and rpm followed; rpm 0.0 once below 50 C |
| (d) scale sanity-check vs 20 000 rpm +/-5 % | measured, then a single-variable A/B on the poll interval | live | 10 samples at 0.0005 vs 6 at 0.0015 | **median 20 066 rpm = 1.003x spec (in band)**; default poll = median 120 rpm |
| (e) refresh `Live Printer/` | re-pulled all 18 include-tree files + 2 extras, regenerated manifest, rewrote README deltas and superseded the Order-4 tach bullet | `Live Printer/` | `snap_live.py` verify pass | `VERIFY ALL OK`, 20 files, still git-ignored, 0 tracked |
| (f) handoff + SPEND + docs commit | handoff 023, this block, SPEND row, local commit | `.ai/` | `py -3 -m unittest discover -s tests` | 36 OK |

**Key facts**

* The operator's edits were already live: klippy restarted itself at **18:12:15** via Klipper's own
  `RESTART` (which re-execs inside the systemd unit, so `ExecMainStartTimestamp` still reads 14:10:57 --
  do not date a config reload from systemd on this host; use `Start printer at` in `klippy.log`).
* A failed first attempt is in the log: `Option 'ramp_time' is not valid in section
  'fan_generic part_cooling_fan'`. He dropped `ramp_time` and kept `cycle_time: 0.05`. Not a bug of ours.
* `ppr: 2` is arithmetically exact here, and that was checked in source rather than assumed:
  `src/pulse_counter.c` counts **both edges** (`if (last_value != value) c->count++`), so edges/s =
  2*ppr*rpm/60; `klippy/extras/fan.py` uses `rpm = freq*30./ppr`; with ppr 2 the factors cancel to rpm.
* The default poll interval is genuinely broken for this fan: 20 000 rpm x 2 ppr = 1333 edges/s (one every
  0.75 ms) while `0.0015 s` samples the pin at 667 Hz -> aliasing. Measured cost of the default: median
  120 rpm instead of 20 066 (a factor of ~170), i.e. "reads but the scale is garbage", exactly the
  operator's caveat.
* **Correction to Order 4 (recorded in handoff 020's subject matter via 023 §1):** the `^` pull-up was not
  inert, it was the blocker. The vendor sample's `^H36_combo:PB14` does not apply to this fan. My 020
  conclusion generalised "adding a pull-up does not help" into "the pull-up question is closed", which was
  wrong; the empirical result wins.
* Final live state: `printer.cfg` `04634e26…8fbb` (19203 B), backup `printer.cfg.bak-20261204-181756` =
  the operator's own state. 205 sections / 152 objects unchanged, `[load_cell plimsoll]` 660 Hz / 0 errors,
  `probe` still the eddy, both MCUs re-attached after 4 restarts, no config errors.
* Not touched, per the lead: the main-MCU fan family `cycle_time` values, and the stale comment at
  `printer.cfg:40`. `SAVE_CONFIG` did not reformat anything (auto block starts at :521, unchanged).
* Tests: `py -3 -m unittest discover -s tests` -> 36 tests, OK.

---

## Task `01a243e0` — Order 5 Part A: full eddy retirement, Cartographer becomes the Z probe (2026-12-04 18:5xZ)

Handoff: `.ai/handoffs/024-coding-orchestrator.md`. Live-config change (ops-only, not committed); docs
commit local only, not pushed. Backup `/home/rex/printer_data/config-backup-20261204-185355/`.

**Review status:** Part A **accepted** by the Orchestrator; parent task `01a242ae` **closed** (Order 5 A+B+C
complete). The one judgement call — using the v1.2.5 installer-canonical `[mcu scanner]` + `[scanner]`
shape instead of the stale `[mcu cartographer]` + `[probe] pin: cartographer:PA3` placeholder — is
**REVIEWED and APPROVED** on the record (approval quoted in handoff 024 §2.3).

| Requirement (order 5A step) | What was done | Files touched | Evidence | Result |
|---|---|---|---|---|
| (1) retire `sovol_eddy.cfg`/`{include}`, preserve `[bed_mesh]` verbatim | `[include sovol_eddy.cfg]` -> `[include cartographer.cfg]`; `[bed_mesh]` copied byte-identical (sovol_eddy.cfg:26-42) into cartographer.cfg; the old file moved OUT of the config tree to `config-backup-20261204-185355/sovol_eddy.cfg.retired` | live `printer.cfg:22`, new live `cartographer.cfg`, archive | 5 klippy starts; `[bed_mesh]` + `[bed_mesh default]` PRESENT | `[stepper_z]` + `[bed_mesh]` resolve to the cartographer; eddy gone |
| (2) fix every eddy reference from 021 §3 | 10 dependencies closed: G28 override deleted (stock G28 back), 6 eddy macros deleted, eddy `BED_MESH_CALIBRATE` rapid_scan wrapper deleted, 2 display menus deleted, `[eddy_loadcell_calibrate]` deleted, SAVE_CONFIG eddy block deleted, comments de-eddied | live `printer.cfg`, `Macro.cfg`, `display_macros.cfg` | `grep -rni eddy` over live `.cfg` = **zero non-comment hits** | no live eddy reference remains |
| (3) enable the cartographer probe, device-probe first, serial commented if absent | device-absent confirmed (no `lsusb` entry, no `/dev/ttyACM*`/`ttyUSB*`, empty by-id); config uses the **v1.2.5 installer-canonical** shape `[mcu scanner]` + `[scanner] mcu: scanner / sensor: cartographer`, transport lines commented | live `cartographer.cfg` | `~/cartographer-klipper/scripts/setup.py` + `scanner.py:294-302`; object list shows `probe`, `scanner`, `mcu scanner` | probe object + probe chip both registered, no device dependency invented |
| (4) end state = halt exclusively on the cartographer MCU; cfg_check + pin matrix + full grep | reached exactly that halt; two-run proof that no other config error exists (temp serial -> full 195-section load -> revert -> sha-identical) | live config | final `state=error`: `Option 'serial' in section 'mcu scanner' must be specified`; `cfg_check.py` OK; `pin_matrix.py` 60 pins / 0 invalid / 0 problems | **205 -> 195 sections, arithmetic closes** (-9 eddy -2 menus +1 `[mcu scanner]`) |
| (5) record new operator evidence, keep load cell active, verify it does not block startup | 019 **§8.9** revision note written (AH3 -> **Low** for the homing event, AH1/AH2 stay High, new "must explain a crash with the Plimsoll disconnected" constraint); `[load_cell plimsoll]` untouched and ACTIVE | `.ai/handoffs/019-coding-orchestrator.md` §8.9; live `printer.cfg:510` | `[load_cell plimsoll]` PRESENT in a full config load with the board absent | load cell does not block config load; left active |

**Key facts**

* **The halt is the deliverable, not a failure:** `Option 'serial' in section 'mcu scanner' must be
  specified`. Deleting the sections instead would leave `[stepper_z]` with no probe chip and `[bed_mesh]`
  with no probe object — a worse error.
* The `[mcu cartographer]` + `[probe] pin: cartographer:PA3` placeholder from 021 §3 is the **legacy**
  `[cartographer]` driver shape and is *not* used. Two traps were reproduced rather than guessed: a bare
  `[scanner]` instantiates the scanner section itself as an MCU (`Option 'serial' in section 'scanner'`),
  and `[scanner]` registers the `probe` object itself so a second `[probe]` would collide.
* Klipper builds all `[mcu …]` objects (`klippy.py:120-121`) **before** loading ordinary sections, which is
  why a transport-less `[mcu …]` masks everything further down. That mask is what sent me to
  `scripts/setup.py` for the canonical shape.
* "cfg_check" on this box = make the whole config load for real with a dummy serial, then revert. Done
  twice, sha-verified identical after each restore.
* Pin matrix after retirement: **PB10/PB11 (the eddy's software-I2C) are now claimed by nothing**; the 4
  duplicate claims are the pre-existing HB2 double `[filament_switch_sensor filament_sensor]` and the
  shared TMC5160 SPI bus (PB4/PB5/PB6); 0 invalid pins on the G431CB; the cartographer adds **no host pins**.
* Carried over from the eddy on purpose: `x_offset: -19.8`, `y_offset: -0.75` (flagged in-file as needing
  re-measurement for the V4 mount) and the eddy-era `[bed_mesh default]` profile.
* **Not mine:** `printer.cfg` already carried the operator's load-cell keys (`spi_speed: 256000`,
  `input_mux: AIN0_AIN1`, `vref: internal`, `counts_per_gram: 127.5427`, `reference_tare_counts: -115000`)
  by the time I edited, and the H36 was already offline (`mcu 'extruder_mcu': Unable to connect`).
* Final live shas: `printer.cfg 70fa0afa…a943` (17 395 B), `Macro.cfg 8616 B`, `display_macros.cfg`
  13 761 B, `cartographer.cfg 4100 B`, `probe_pressure.cfg 8635572a…` (3 808 B, **unchanged**).
* Tests: `py -3 -m unittest discover -s tests` -> 36 tests, OK.

---

## Task `01a24cfd` — Do the six rpcyan586 PRs ask the maintainer anything? (2026-12-06 20:17Z)

**Mode: read-only.** No merge, no comment, no review, no push, no checkout. Handoff
`.ai/handoffs/026-coding-orchestrator.md`.

| Requirement (from the handoff) | What changed | File paths | Evidence / command | Result |
|---|---|---|---|---|
| Per-PR table: state, #comments, #reviews | §3 — one row per PR, plus inline/linked-issue/label columns | `.ai/handoffs/026-coding-orchestrator.md` | `gh pr view <N> --json number,title,author,state,isDraft,createdAt,url,body,commits,comments,reviews,reviewDecision,labels,closingIssuesReferences,mergeable,additions,deletions,changedFiles` for N in 12,14,15,16,17,18 | 6 rows: all **OPEN · MERGEABLE**, comments **1/0/0/0/0/1**, reviews **0**, inline **0**, labels **none**, `reviewDecision` **null**, linked issues **none** |
| Verbatim quotes of maintainer-directed questions/asks, each reduced to "he wants X decision", or explicit "none found" | §4 — one subsection per PR: the closest passage quoted verbatim, then a one-line translation, then why it is not a question | same file, §4.1–§4.6 | Full corpus pulled (body + single-commit message + issue comments + reviews + inline `--paginate`) and swept for `?` | **none found, 6/6.** Exactly one `?` in the corpus: #16's console hint `Tuned for another material? SAVE_VARIABLE …`, addressed to the printer's end user |
| Note anything the author flags as needing follow-up AFTER merge | §5 — six-row table (what, who acts, does it block) | same file, §5 | quotes carried from §4 | 6 items, none blocking: #18 tap threshold re-check after divider 2→3; #16 first print must be the material `z_offset` was tuned for else one `SAVE_VARIABLE`, and `Z_OFFSET_APPLY_PROBE1` stays broken ("a separate fix"); #12 `CHAMBER` stops waiting and `CHAMBER_MIN` needs Orca 2.4.1; #17 stock pad not our brass-brush stage; #15 per-unit numbers on PE13; #14 Sovol 1.3.7 + go2rtc, not crowsnest |
| No merge / comment / review / push | nothing performed; the scan is `gh pr view` + `gh api …/comments` (GET) only | — | `git status --short` | clean apart from untracked `.ai` files; no remote writes |

**Verdict delivered to the operator:** **No — there is no question waiting for us.** All six are
single-commit, unreviewed, unlabelled, `MERGEABLE`, with `reviewDecision: null`, so there was never a
review or review thread in which a question could have been raised. The nearest things to a request
are declarative notes (#18 "the tap threshold is worth a re-check after the change"; #16 "that's a
separate fix"), logged as post-merge follow-ups rather than as answers owed to the author.

**My reading, kept separate from his words (§6):** the merges do hand *us* three decisions — #12 is a
behaviour change (`CHAMBER` no longer waits), #18 and part of #14 now only touch the distribution
template because the live CB1 retired `sovol_eddy.cfg` on 2026-12-04, and #14's 2 µm result was measured
on the eddy mesh path rather than the Cartographer path the printer now uses.

* Tests: no code changed; the repo suite was not re-run for this task (nothing to test).
* Commit: docs-only, local. No push.

---

## Task `01a24d10` — Merge the six rpcyan586 PRs, answer #12, note the Orca requirement (2026-12-06)

**Authorised remote writes (operator D-20261206b):** 6 merges + 1 comment + 1 README commit/push.
Handoff `.ai/handoffs/027-coding-orchestrator.md`. `origin/master` `0475cca` → **`2677732`**.

| Requirement (from the handoff) | What changed | File paths / remote objects | Evidence / command | Result |
|---|---|---|---|---|
| Pre-flight write auth | verified as the repo owner with admin | — | `gh api user --jq .login`; `gh api repos/… --jq .permissions` | `0dysseusRex`, `admin=true`; no `push --dry-run` probe used |
| Merge #18 → #15 → #14 → #17 → #16 → #12 with `--squash` | six squash commits on `origin/master`, one at a time | `origin/master`: `20fdb84`, `a9779d9`, `9d14fe0`, `81a15cd`, `00d9eaa`, `8d550d3` | `gh pr merge <N> --squash --delete-branch=false` + `git fetch origin` + tip check after each | 6/6 MERGED, no conflict, no rebase, 0 open PRs |
| Reply on #12 about the Orca requirement | one comment | `pull/12#issuecomment-7464506349` | `gh pr comment 12 --body-file`, re-read via `gh api …/issues/12/comments` | posted once, verbatim recorded in §5 |
| README note (`CHAMBER` set-only, `CHAMBER_MIN` to wait, Orca ≥ 2.4.1, bare-`CHAMBER` scripts go silent) | +9 lines beside the start-gcode block | `README.md`, commit **`2677732`** | detached worktree off `origin/master` → commit → FF-check → `git push origin HEAD:master` | pushed; note sits directly before the `chamber_minimal_temperature` paragraph |
| Leave local bench master clean; no CB1 / `Live Printer/` / flash / restart touch | local `master` untouched at `5d1c1c9` | — | `git rev-list --count` | 58 ahead / 18 behind — an ff is impossible by design; nothing local pushed |

**Finding, reported and deliberately not fixed:** the merged tree has **3 test errors** (2 in
`tests/test_print_start.py`, 1 in `tests/test_nozzle_growth.py`) because `PRINT_START` now reads
`printer.print_stats.state` — added by #12 — while the #14/#16 helpers still render it with
`params`/`rawparams` only. Neither PR could have caught it alone: #12's 94-test run predates those
files. A two-line stub patch was proven in a throwaway worktree (**107/107 OK**), kept in
`.tmp/tests-fix.patch`, and **not** pushed — a seventh `master` commit is outside the authorised
scope; it needs a go, or can go to the author as a follow-up PR.

**Deviation recorded:** history shows `Merge pull request #11/#13` (merge commits), not squash, and
only `#9` squash-merged. The explicit `--squash` instruction was followed anyway (it has precedent,
and the shape is not reversible under the no-force rule); flagged in handoff §4 in case the
merge-commit style is the real preference.

* Tests: `py -3 -m unittest discover -s tests` on `origin/master`@`2677732` → 107 tests, **3 errors**;
  with the prepared patch → **107 tests, OK**.
* Commits: remote — the six merges + `2677732` (authorised). Local — docs only, no push.

---

## Task `01a24d3b` — Push the test fix, close out #12, record the merge-commit style (2026-12-06)

**Authorised remote writes (operator D-20261206c):** 1 push + 1 comment. Handoff
`.ai/handoffs/028-coding-orchestrator.md`. `origin/master` `2677732` → **`3f81f53`**.

| Requirement (from the handoff) | What changed | File paths / remote objects | Evidence / command | Result |
|---|---|---|---|---|
| Push the parked test fix as a normal non-force commit | `printer` stub at both `PRINT_START` render sites, plus the one-line docstring correction | `tests/test_print_start.py`, `tests/test_nozzle_growth.py`, commit **`3f81f53`** (+6 / −3) | worktree off `2677732` → `git apply` → suite → commit → FF check → `git push origin HEAD:master` | pushed `2677732..3f81f53`; `git ls-remote` confirms `3f81f53…` |
| Re-run the suite to 107 tests, 0 errors / 0 failures, before push | — | — | `py -3 -m unittest discover -s tests` before the push, and again in a fresh worktree at the pushed tip | `Ran 107 tests` / `OK` both times |
| Commit message references the merge-sequence side effect | message explains #12's `print_stats.state` vs the #14/#16 helpers and why no single PR could see it | commit `3f81f53` | `git show --stat` | 2 files, +6/−3 |
| Post one closing comment on #12 (README SHA + fix SHA) | one comment | `pull/12#issuecomment-7465176645` | `gh pr comment 12 --body-file`, re-read via `gh api …/issues/12/comments` | posted once; PR still `MERGED`, `labels=0`, 3 comments total |
| Record the merge-commit preference for future PRs | handoff §3, governance block for `DECISIONS.md` | `.ai/handoffs/028-coding-orchestrator.md` | — | `gh pr merge --merge` for future rpcyan586 PRs; **do not** rewrite the six squash commits |
| No CB1 / `Live Printer/` / other GitHub change; one local docs commit | local `master` only | — | `git rev-list --count`, `gh pr view 12 --json state,labels` | 61 ahead / 19 behind, nothing pushed; no PR state, label or branch change |

**Correction recorded in the handoff:** the assignment named `_render_with_macro_params` and
`_load_kcup_template`; neither exists. The real sites are `print_start()` in
`tests/test_print_start.py:20` and an inline render at `tests/test_nozzle_growth.py:146`. The patch
that was actually parked and proven in 027 §8 was applied — same two files, same two edges.

**Judgement calls, both allowed by the assignment and both noted:** the docstring correction was
included (it is the sentence that caused the bug — a helper documenting a false precondition about the
macro), and `.tmp/tests-fix.patch` was kept (untracked, gitignored, now superseded by `3f81f53`, cited
by 027 §8).

* Tests: `py -3 -m unittest discover -s tests` → 107 tests, `OK`, before the push and on the pushed tip.
* Commits: remote — `3f81f53` (authorised). Local — docs only, no push.

---

## Task `01a24f0f` — Cartographer V4 live bring-up on the CB1 (2026-12-06)

**Live-config edits authorised for this scope (D-20261206d).** Handoff
`.ai/handoffs/029-coding-orchestrator.md`. **Status: config fixed and proven valid; startup blocked
by the board leaving USB.** No homing, no mesh, no shaper, no reboot, no flash, no push.

| Requirement (from the handoff) | What changed | File paths | Evidence / command | Result |
|---|---|---|---|---|
| 1 — diagnose + fix the config shape | `[scanner] mcu: cartographer` → `mcu: scanner`; status header rewritten | CB1 `~/printer_data/config/cartographer.cfg` | `Unknown config object 'mcu cartographer'` was the legacy driver's name; klippy then built every object | **fixed** — error gone |
| 1 — serial preserved, device verified | untouched | same | `ls /dev/serial/by-id/` → `usb-Cartographer_stm32g431xx_4F002800…` on `5-1.1`; H36 is the separate `470062000B50…` on `5-1.4`; klippy reported `CARTOGRAPHER v4 6.2.0`, 102 commands | correct device, operator's path kept byte-for-byte |
| 1 — clean startup | — | — | scanner connected, then `usb 5-1.1: USB disconnect` 11 s later at `Sending MCU 'scanner' printer configuration…` | **BLOCKED (hardware)** — needs a physical replug; two hypotheses recorded, none guessed |
| 2 — probe offsets | `x_offset: -19.8 → 0.0`, `y_offset: -0.75 → 19.22` | `cartographer.cfg` | config dump shows `x_offset = 0.0  y_offset = 19.22` | done |
| 3 — input-shaper accel → cartographer | `[adxl345]` repointed to `cs_pin: scanner:PA3` + `spi_bus: spi1`; H36 chip kept commented | CB1 `printer.cfg` | shape is `cartographer-klipper` v1.2.5 `scripts/setup.py:480-498`; verified against klippy `0.14.0-7` `bus.py:124` (bus resolves on the `cs_pin` MCU) and the scanner's `BUS_PINS_spi1=PA6,PA7,PA5` | done, **unproven on hardware** |
| 3 — `[resonance_tester]` | unchanged (`accel_chip: adxl345` already) | `shaketune.cfg:40` | section name is what the tester references, so no edit needed | resolves to the scanner chip |
| 4 — Z travel +6.5 mm | `[stepper_z] position_max: 155 → 161.5` | CB1 `printer.cfg` | config dump shows `position_max = 161.5` | done; **no `[printer] max_z` exists in Klipper** (Z options are `max_z_velocity`/`max_z_accel`), so `position_max` is the only clamp, and `pause_cancel_macros.cfg:70` reads it dynamically |
| 5 — housekeeping | snapshot + manifest + README state block + one local docs commit | `Live Printer/` (gitignored), `.ai/handoffs/029…` | `snap_live.py` re-fetch + sha verify | `printer.cfg` 17979 B `a178fc22…`, `cartographer.cfg` 4021 B `28165f57…`; manifest 18→17 rows |

**Do not touch, and did not:** `probe_pressure.cfg`, `[load_cell plimsoll]`, `sovol_eddy.cfg` (still
retired/absent), `Macro.cfg`, `display_macros.cfg`. Backups on the box:
`config-backup-20261206-225325/` plus `cartographer.cfg.pre-01a24f0f` / `printer.cfg.pre-01a24f0f`.

**Honest caveat recorded in the handoff:** the operator's own 2-byte delta in `printer.cfg`
(17395 → 17397 B) is not attributable — no pre-operator copy of that file survived on the box, so it
could not be diffed; nothing in it is malformed, since klippy built every object from it.

**Incident, self-inflicted, no harm (handoff 029 §12.1):** while staging the bisect, a `check`
argument was silently dropped by the SSH helper, so the stage-1 script applied itself — the scanner
accelerometer was switched to the H36 for about forty seconds and **klipper was restarted** at
23:08:26. klippy died at `Unable to open serial port` before any pin configuration reached a board,
so nothing was applied and nothing moved; the restore is byte-exact (`a178fc22…`, 17979 B, matching
the snapshot). The helper now forwards arguments and both scripts carry an asserted `check` mode,
re-verified without writing.

* Tests: none run — the gates forbade homing, mesh, shaper and movement. The startup proof is the
  klippy config dump plus the transport failure, both quoted in handoff §7.
* Commits: local docs only, no push. `origin/master` remains `3f81f53`.

**Follow-up, same task, branch 3 of the agreed conditional plan (handoff 029 §13).** The operator
reported the problem persisting after a replug and a power-cycle, so the staged accelerometer bisect
was due. Preconditions were checked first and the drop line was unchanged: this boot enumerated the
V4 at 23:10:51 (`usb 6-1.2`, serial `4F002800…`), klippy started at 23:10:52, and the kernel logged
`usb 6-1.2: USB disconnect, device number 3` at 23:11:12, exactly at
`Sending MCU 'scanner' printer configuration…` followed by `Got EOF`.

| Item | Finding |
|---|---|
| Attribution (two identical `1d50:614e`) | device number 3 = `6-1.2` = the Cartographer, by serial; the H36 (`…470062…`, device 4, `6-1.4`) survived. Board-level detach, not hub-wide — matches the operator. |
| Nature of the loss | a real kernel `USB disconnect`, but **the device never re-enumerates**; port 2 stayed `not attached`, no `new device` line, `over_current_count=0`. Worse than the previous state: dead until power is removed. |
| Remote revive | sysfs power-cycle of **port 2 only** (`disable` 1 → 0, polled 20 s) did nothing and produced no kernel event. Port 4/H36 never touched. |
| Staged bisect | **not run, deliberately.** With no `by-id` node, klippy dies at `Unable to open serial port` before any config byte is sent, so `[adxl345]` is never exercised; a run would be meaningless and would read as a false "still drops". |
| Config state | unchanged and byte-identical: `printer.cfg` `a178fc22…` 17979 B, `cartographer.cfg` `28165f57…` 4021 B. No `bisect_off.sh` needed. |
| Klipper | measured first (no churn: 1401405 B → 1401405 B over 8 s; the §12.1 loop died with the 23:10:51 reboot), then **stopped deliberately** so a hung startup process cannot grab the port and re-kill the board the moment it reappears. `inactive`, MainPID 0, log frozen. |
| `Live Printer/` | not refreshed — no live file changed state, so there is no second config variant to capture. |

Gates held throughout: no homing, no calibration, no motion, no heat, no Klipper update, no flash, no
GitHub, nothing pushed. One question is now with the operator (handoff 029 §13.8): whether the V4 runs
stock Cartographer firmware or a self-flash — only he knows, and it decides whether a firmware fault is
an upstream report or a build to replace. The rpcyan586 repro is **not** drafted; it waits for the
isolation result, as the plan requires.

**Firmware lens, per D-20261206f (handoff 029 §13.11).** Asked to report what the on-box docs *say*
about USB-vs-CAN, DFU and minimum versions, I read them and did not infer past them. The tree
(`d8fbed7` / `v1.2.5`) ships **no v4 firmware** — only `v1/carto-rp2040.uf2` and `v2-v3/*`, where USB
and CAN are separate images with separate filenames; `firmware/v2-v3/README.md` is six lines, gates on
Klipper `v0.12.0-85` and defers upgrade/downgrade to docs.cartographer3d.com; DFU appears only as a
flasher transport (`scripts/firmware.py:51`, `:473`); and **no minimum-firmware-version gate exists in
either driver** (`scanner.py:1338` only records `mcu_version`, `:1737`/`:2458`/`:2468` key a saved
ScannerModel on it). So the v4 flashing procedure is off-box by the repo's own account.

One host-side fact sharpens the diagnosis without guessing: `mcu.py:1069-1070` prints
`Sending MCU 'scanner' printer configuration...` **only after** `_finalize_config()` has serialized every
command against the firmware's advertised command list, so reaching that line proves the firmware
advertises everything about to be sent — a missing command would have failed earlier. `[adxl345]`
contributes exactly three commands (`config_spi` at `bus.py:53`, `config_adxl345` at `adxl345.py:215`,
`query_adxl345 … rest_ticks=0` at `adxl345.py:217`) and the repo's own driver contributes none
(`add_config_cmd` appears nowhere). The device therefore leaves USB while processing a config it has
declared it supports — consistent with a firmware fault in the SPI/accelerometer path, not an
unsupported-command error, and not proof of it either, since the same block carries the non-SPI scanner
config. Held as "consistent with", with the bisect as the test that separates them.

**Third reproduction and the discriminating run, armed (handoff 029 §13.12–13.15).** The operator
power-cycled; the box rebooted at 23:30:47 and the V4 detached again at 23:31:07 — this time the log
shows `b'Got error -1 in write: (19)No such device'` immediately before the EOF, i.e. the device left
*mid config write*. Three boots, three detaches, no recovery.

Two operational facts were found while preparing the run: the unit is `Restart=always` with
`RestartSec=10` (`NRestarts=15`, the source of every churn episode), and **two klippy processes ran
concurrently** at that boot — two `Start printer at` records 0.1 s apart in uptime, and a torn log line
fusing one session's config dump with the other's banner, while systemd logged a single `Started`. It is
not the root cause (the crash also reproduced on a single-start boot) but it is a confound, so the run
is now single-start by construction.

Stage 1 is applied and verified — `[adxl345]` moved to `extruder_mcu:PA4` with software SPI on
PA5/PA7/PA6, 4 active H36 lines and 0 active scanner lines, `printer.cfg` `6bc0971…` / 18134 B, backup
`printer.cfg.pre-bisect-20261206-233801` holding the original `a178fc22…` — with klipper **inactive and
disabled** and 0 klippy processes, so the next power-cycle cannot be consumed by an automatic start or a
doubled host. `cartographer.cfg` untouched. The run order and both outcomes are written into §13.14
before execution.

Also answered the flasher/docs question factually: `scripts/firmware.py:1144` hardwires the flasher to
`firmware/v2-v3/` (so it cannot flash a v4), `:2114` downloads a branch tarball (prebuilt images, never
a source build), `scripts/README.md` says nothing about source builds, crystal/clock or Klipper-version
matching, no v4 image exists on any fetched ref, and the clone's `origin/master` is `d8fbed7` from
2026-03-19. The on-box material cannot confirm or exclude a firmware/driver mismatch; a reflash stays
behind the operator's explicit go and was not attempted.

**BISECT RESULT — stage 1 is clean (handoff 029 §14).** The operator power-cycled at 23:44:00; because
klipper had been disabled, nothing auto-started and the window was intact (the log was still untouched
from 23:31:07). Gate passed on both serials and the stage-1 hash, then exactly one start, with the
process count verified as 1 rather than the doubled host seen earlier.

Result, with `[adxl345]` moved to the H36 and **no** SPI/accelerometer config reaching the scanner:

```
Loaded MCU 'scanner' 102 commands (CARTOGRAPHER v4 6.2.0 / )
Sending MCU 'scanner' printer configuration...
Configured MCU 'scanner' (1024 moves)
```

`state: ready`, scanner counters advancing (`send_seq=173 receive_seq=173`, clock `169999512`), no
kernel disconnect after the 23:44:09 enumeration, `5-1-port2` stayed `configured`, `NRestarts=0`. The
session's own config dump confirms stage 1 was in force while it ran.

Conclusion held to what was measured: the trigger is the scanner-MCU SPI/accelerometer config — exactly
the three commands `[adxl345]` contributes — while the base scanner config transfer is fine. That
excludes "firmware accepts no config at all" and "wrong crystal/clock" (it enumerates, streams its dump
and clocks correctly). Which of the three commands faults is **not** claimed.

Left on the box: `printer.cfg` `6bc0971…` / 18134 B (stage 1, live and the only configuration this
firmware boots with), production file preserved as `printer.cfg.pre-bisect-20261206-233801`
(`a178fc22…`), `cartographer.cfg` untouched, klipper re-enabled and ready, `Live Printer/` refreshed with
both variants recorded in its README. A tight rpcyan586 repro is drafted in §14.4 and **not posted**; the
one physical power-cycle that remains is held until the author actually wants the extra discrimination.
No firmware touched, no reflash, no movement, no push.

**Thread finalisation — the operator's four decisions (handoff 029 §14.8).** Facts as relayed by the
lead; nothing inferred.

| # | Decision |
|---|---|
| 1 | **No post, anywhere.** The §14.4 rpcyan586 draft is archived evidence, not a pending action. His rationale: the Cartographer setup is live-printer-only while other users of the repo run eddy or loadcell, so an upstream issue or an rpcyan586 message has no audience. Not to be offered later unless he reopens it. |
| 2 | **The DFU-disclosure paragraph is moot** — with no post there is nothing to include or strike. Directive noted-and-void. |
| 3 | **Q1 answered:** he used the **official Cartographer firmware flasher** per docs.cartographer3d.com (*v4-switching-from-usb-to-can* and *switching-protocols*; URLs as given, not fetched here), and in his words "possible something went awry when flashing." An incomplete or faulty final DFU flash is therefore the leading root cause of the accel-path fault — consistent with, not proof of, the §14.3 conclusion. |
| 4 | **Q2 closed:** he clicked **RESTART** in the UI mid-boot at 23:30, which is exactly the second klippy process. No mystery starter exists; the §13.13 anomaly is retired. |

### Permanent bench rule

**No UI RESTART — Mainsail, Fluidd or Moonraker — while the machine is booting, and none during a
controlled test.** It bypasses `systemctl disable`, spawns a second klippy racing the first for the same
MCU, and it is what produced the 23:30 double-start. On this box that is not cosmetic: two hosts
streaming config to one scanner MCU is the one condition never to have during a firmware investigation.
Restart of klippy for a controlled test is done from the shell, single-start, with the process count
verified.

**Open, held by the lead:** re-flash the V4 USB firmware with the official tool as the candidate cure —
go or no-go. **No-go** ⇒ stage 1 becomes the accepted permanent state, the `config_spi` lever is retired
unspent, and the thread closes with the accel path recorded as a known limitation of this board's
current flash. **Go** ⇒ guide-and-verify only: the operator performs physical DFU entry and runs the
official flasher from Windows; I verify on the CB1 before and after (by-id serial, then the firmware
version string at the next boot) and re-run the staged scanner-accelerometer test in one guarded window.
I flash nothing; the only permissible target is the V4's own DFU identity, and `1d50:606f` is never in
scope.

* Tests: none run — this turn was documentation only; nothing was executed against the printer.
* Commits: local docs only, no push.

## Phase 0 of the v6.3 re-flash — pre-stage complete, window armed (task 01a24f51, D-20261206j)

The operator authorised flashing the V4 to 6.3.0 USB FULL with the official on-printer updater. He flashes;
this side supports and verifies. Phase 0 is done; Phase 1 is waiting on his completion signal.

**Documentation, as fetched from `docs.cartographer3d.com` on the CB1** (facts, not inference):

* The updater is `cd ~/cartographer_firmware && ./fw_update.sh`, run on the printer host. It detects V3/V4 and
  USB/CAN "by reading your klippy.log, by querying Moonraker, and by querying the Cartographer API", then
  offers protocol → version (latest default) → Full/Lite (Full = option 1), and prints the exact path and
  interface before writing.
* The docs text is older than the firmware repo: its examples still say 6.2.0 and it never names 6.3. The
  version menu is populated from the repo, so this is stale prose, not a conflict — the repo really has 6.3.0.
* Full vs Lite, verbatim: "Full and Lite firmware behave the same, except that Lite sends fewer samples to
  the host to reduce its load. Use Lite if your host is a lower-powered board … or if you see connection
  losses with Full. Otherwise use Full." FULL is the documented default and correct for a CB1.
* `_8kib_offset.bin` is the update image and is written **through Katapult**; `combined-firmware/` is DFU-only
  at `0x08000000`. 6.3.0 ships **no** combined image — the combined images in the repo are older, so a DFU
  recovery would land on an older image. DFU is out of scope here and `1d50:606f` is never touched.

**Pre-stage performed on the CB1:**

* Cloned `~/cartographer_firmware` (it did not exist), head `4678981f…`, `git describe` = **6.3.0**, dated
  2026-12-04, `lis2dw-support` merge, clean tree. No Moonraker `update_manager` entry was added, so nothing
  auto-updates. The target image the operator's selection resolves to is
  `firmware/v4/firmware/6.3.0/CartographerV4_6.3.0_USB_full_8kib_offset.bin`, 34672 B, sha256
  `0df98daf160483f569b3e8bb0e99c3a3321745c9eb83fc3db1b4e1e6bb9d64d3`.
* `systemctl disable --now klipper` (root, password path) → service **disabled**, **inactive**,
  `pgrep -f klippy` = **0**, no process holding `/dev/serial/by-id/usb-Cartographer_…`. Moonraker stays up.
  The UI will report "Klippy Host not connected" for the duration — intentional, that is the port being free.
* Restore source verified intact: `printer.cfg.pre-bisect-20261206-233801`, sha `a178fc22…`, 17979 B, with
  `[adxl345] cs_pin: scanner:PA3` + `spi_bus: spi1` active. Current stage-1 live file `6bc097…`, 18134 B,
  preserved as `printer.cfg.bisect-stage1-20261207-001004` so the revert is a single copy.
* Baseline captured: both by-id nodes present (V4 `4F0028001850303655333520` → `ttyACM0`, H36
  `470062000B50475531373820` → `ttyACM1`), both enumerated 7.5 s after boot, no USB event since; last good
  log line `Loaded MCU 'scanner' 102 commands (CARTOGRAPHER v4 6.2.0 / )` — the string Phase 1 must see
  become 6.3.0.
* `klippy-env` snapshotted to `/tmp/v63-presnap` plus the plugin file hashes, because the updater's
  `min_plugin_version` gate uses `pip list`, our plugin is a git checkout (not pip-installed), and the script
  will therefore pip-install `cartographer3d-plugin` unattended. The loaded Klipper module is the symlinked
  git checkout in `klippy/extras`, so attribution survives; the diff will be reported either way.
* Script behaviour recorded: detection understands `[mcu scanner]`; it enters the bootloader through
  `flash_usb.enter_bootloader` and needs the port free; it calls no `systemctl`, so Phase 1 must bring klipper
  back manually.

**Phase 1 (armed, not started):** identity by serial → restore `a178fc22…` → `enable` + single `start` →
`pgrep` = 1 → session-scoped log read → confirm **6.3.0** in `Loaded MCU 'scanner'` →
`Sending MCU 'scanner' printer configuration…` → `Configured MCU 'scanner'` → Ready. Survivors get the
`Live Printer/` snapshot re-pointed back to production and the accel saga closed; a drop on 6.3.0 captures
everything, reverts to stage 1, and converts the hypothesis without any further flip. Full runbook, exact
commands, expected strings and abort rules are in `.ai/handoffs/030-coding-orchestrator.md`.

* Tests: none run against the printer. Phase 0 was read-only on the machine plus the two state changes named
  above (`disable --now klipper`, the updater clone) and one local file copy.
* Commits: local docs only, no push.

## The updater's detection dead end, and the machine returned to service (task 01a24f51, same day)

The operator ran `fw_update.sh`, it found `klippy.log`, found `[mcu scanner]`, parsed the V4 serial and chose
the USB link, then stopped at "Could not determine probe type automatically". He halted instead of improvising,
which was the instructed outcome.

**Cause — vendor-side, not local.** Probe type comes only from `query_cartographer_api_v4` (line 387/393,
`https://api.cartographer3d.com/q/device_name/<name>?update=1`, needs HTTP 200 plus a body carrying
`serial_number|device_uuid|mcu_type|firmware_version`) or from Moonraker via `is_v4_mcu_in_response` (line 508,
line 511 = `grep -qiE 'stm32g431|stm32g474'`). Live lookups from the CB1 returned **404 "No record found"** for
every plausible name (`usb-…-if00`, `Cartographer_…-if00`, `Cartographer_…`, the bare chip UID) and for
`/q/uuid/4F002800…`. The probe has no record in the vendor registry, so the USB REST path cannot succeed.

**The klipper-start workaround is refuted, by the vendor's own code and by live data.** Line 507 says "V4 CAN
probes: Moonraker object query often reports stm32g431xx (USB path uses REST API instead)"; the fallback at
line 561 hardcodes `mcu cartographer` while our MCU is `scanner`; and the live `mcu scanner` object reports
`mcu_version: "CARTOGRAPHER v4 6.2.0"` with `mcu_build_versions: ""`, so line 511's grep could never match.
No boot cycle was spent testing it.

**No manual type selection exists** — no `getopts`, no flags, no `FWU_*` type/skip override, no prompt.
`show_firmware_recommendation` (1297) returns with `FWU_FW_SELECTED_PATH` empty and the flash is gated at 1890
by `if [[ -n "${FWU_FW_SELECTED_PATH:-}" ]]`, so **nothing can be written at that screen** — exiting is inert.

**Machine restored** on the lead's instruction: `printer.cfg` back to stage 1 (`6bc0971…`, 18134 B), klipper
enabled and started, one process, `NRestarts=0`, session-scoped log shows
`Loaded MCU 'scanner' 102 commands (CARTOGRAPHER v4 6.2.0 / )` → `Configured MCU 'scanner' (1024 moves)`, and
Moonraker reports `state: ready`, "Printer is ready". Re-entering the flash window is one command, run only on
instruction.

**Prepared, not run:** handoff 030 §0.7 holds a copy-paste block for the vendor's documented manual USB
fallback (`enter_bootloader` then `flash_can.py -f CartographerV4_6.3.0_USB_full_8kib_offset.bin -d <katapult
node>`), taken verbatim from the updating-firmware page's "Manual update via Katapult over USB" section with
only the version folder/file changed, as that page itself instructs. It carries the pre-flight (klipper
disabled, `pgrep` 0, by-id present, pinned sha), per-step expected outcomes, and the stop rule on a non-zero
exit. Route (ii) is the operator's call and it is his paste; I never execute a flash.

**Authorisation updated:** the operator chose route (ii) — **D-20261207a** (committed `c1fa94e`) — so the
governing authorisations are now **D-20261206j + D-20261207a**: the flash is the documented manual USB fallback,
performed by his hands, with this side doing pre/post verification only. Handoff 030's header carries the same
line. Two corrections now in the block: the transport is addressed with `-d` (device path), never `-u`
(`flashtool.py` parses `-u` as the CAN uuid via `int(args.uuid, 16)`), and the post-flight now includes checks
he can run himself — the Cartographer app node must come back (not a `katapult` node, not `0483:df11`, not
`1d50:606f`), plus the `pip list` probe for a leftover `cartographer3d-plugin` against `/tmp/v63-presnap`.

* Tests: read-only probes (four REST lookups + uuid lookup, Moonraker object query) and the restore
  verification listed above. No flash, no motion, no calibration, no post.
* Commits: local docs only, no push.

## Post-flash verification: 6.3.0 is on the board and the accel fault reproduces (D-20261207b)

The operator ran route (ii) himself at 00:35:16 box-local (Katapult `1d50:6177` at 3016 s, back from the write
at 3038 s as `1d50:614e` with Manufacturer `Klipper`, hub/mainboard re-enumeration at 3060-3061 s). D-20261207b
authorised the single-line `cartographer.cfg` serial update plus Phase 1.

**What was done, all on instruction and all reversible:**

* `cartographer.cfg` backup `cartographer.cfg.pre-v63-20261207-004116`, then line 45 → the renamed node
  `usb-Klipper_stm32g431xx_4F0028001850303655333520-if00`; new sha256 `683f61da…`. Only that line touched.
* Production config restored for the test (`a178fc22…`/17979 B, scanner `[adxl345]` active), one guarded start,
  one process, `NRestarts=0`.

**Result — the fault is not the image.** The board identifies as **`CARTOGRAPHER 6.3.0`** and advertises 103
commands (6.2.0 advertised 102), then `Sending MCU 'scanner' printer configuration...` →
`b'Got EOF when reading from device'` → kernel `usb 5-1.2: USB disconnect, device number 7` at 3390.56 s, with
**no re-enumeration**. The scanner node is gone; only the H36 ACM remains. That is the identical signature the
6.2.0 image produced three times out of three, so a clean 6.3.0 USB FULL image written through the documented
path does not cure it — the fault is in the scanner's accelerometer/SPI path.

**Gate mismatch, flagged rather than smoothed over:** the authorised string was `CARTOGRAPHER v4 6.3.0`; the
build reports `CARTOGRAPHER 6.3.0` (no `v4` token). Version is right, drop is real, but the literal gate does
not match, so the lead decides whether that counts as 6.3.0 identification. No survive/drop verdict claimed here
beyond the observed behaviour.

**State left behind:** `printer.cfg` back to stage 1 (`6bc0971…`/18134 B); `cartographer.cfg` keeps the new
serial (the only name 6.3.0 answers on); klipper **stopped** (enabled/inactive, 0 processes) because the unit
would otherwise restart forever against an absent board. A power cycle is required before the machine is usable
again, and that is the operator's action.

**Hygiene:** `/tmp/v63-presnap` pip diff = none, `cartographer3d-plugin` still absent, plugin symlinks intact.
No package contamination of the test.

**Recorded, not acted on:** 6.3.0's head is the `lis2dw-support` merge and the command count rose by one, while
the plugin still writes `[adxl345] cs_pin: scanner:PA3` / `spi_bus: spi1`. Whether the 6.3.0 config for the
onboard accel should now be `[lis2dw]` is a vendor-docs question and a config change — it needs authorisation and
was not attempted. Watch item: the renamed `usb-Klipper_…` node will also defeat the vendor updater's REST
detection next time, so future updates need the same manual path or a vendor-side fix.

* Tests: the single guarded Phase 1 start above, plus the pip diff and node-descriptor checks. No calibration, no
  homing, no mesh, no motion, no post.
* Commits: local docs only, no push.

## Verdict claimed: drop reproduces on 6.3.0, bad-image hypothesis dead (D-20261207c)

The lead ruled (D-20261207c, committed `7546ba8`) that **`CARTOGRAPHER 6.3.0` satisfies the version gate** — the
missing `v4` token is a build-string artefact of this image, not an ambiguity about the version. With the gate
satisfied, the §1.3 verdict is now claimed formally in handoff 030 **§0.9a**:

> The drop reproduces on 6.3.0. The bad-image hypothesis is dead. The fault lives in the scanner's
> accelerometer/SPI config path, not in the firmware image that was on the board.

Closed by test: the 6.2.0-vs-6.3.0 axis — a clean 6.3.0 USB FULL image, written through the documented path,
fails at the identical point, so re-flashing cannot be the cure and the "something went awry when flashing" theory
is retired. Retired with it: the `config_spi` lever. Not closed: which command in the accel/SPI path faults —
§1.4's limit stands, and the only live lever is the `[lis2dw]`-vs-`[adxl345]` question, which is the operator's
call.

**Docs updated in this turn (030):** header status and authorisations now name D-20261207c; §0.9 item 4 records the
ruling instead of leaving the mismatch open; new §0.9a claims the verdict with what it does and does not close; the
lis2dw lever carries the first-move rule (docs-reading of the vendor's 6.3 changelog/docs and the plugin checkout,
zero power cycles, no config flip without a lead decision); §1.1 and §1.2 are marked superseded/VOID so the stale
runbook cannot be read as live instructions; the tail states the hold and the exact five-step recovery scope.

**State: HOLD.** The board is absent after the detach and needs one operator power cycle, which the lead cannot
authorise — the request went to the operator. Nothing on the box is touched until he reports it done; the recovery
is then one `systemctl start klipper`, Ready/stage-1 confirmation, and a `Live Printer/` snapshot refresh to
stage-1-live plus the new `usb-Klipper_…` serial line (snapshot only, never committed). No config flips, no
production re-test, no calibration.

* Tests: none this turn — documentation only, no host or box command beyond read-only file verification.
* Commits: local docs only, no push.

## Recovery executed: stage-1 live, Ready on 6.3.0, snapshot realigned (D-20261207c)

Operator power-cycled; the recovery ran inside the pre-approved scope and nothing else.

* Enumeration: `usb-Klipper_stm32g431xx_4F0028001850303655333520-if00` (V4, ttyACM0) and
  `usb-Klipper_stm32g431xx_470062000B50475531373820-if00` (H36, ttyACM1). No `katapult`, no `0483:df11`, no
  `1d50:606f` anywhere in the toolhead chain.
* Config: `printer.cfg` 18134 B `6bc09714…` (bisect stage 1), `cartographer.cfg` 4016 B `683f61da…` (new
  `usb-Klipper_…` serial on line 45).
* klipper: **no start command issued, deliberately** — the enabled unit had already brought klippy up at
  monotonic 9.84 s, and a start would have required a stop first, i.e. the extra cycle the bench rule forbids.
  One process (PID 514), `NRestarts=0`, Moonraker `{"state": "ready", "state_message": "Printer is ready"}`,
  toolhead position 0 and no axes homed.
* Proof: `Loaded MCU 'scanner' 103 commands (CARTOGRAPHER 6.3.0 / )` → `Sending MCU 'scanner' printer
  configuration...` → `Configured MCU 'scanner'`, with `mcu` 140 and `extruder_mcu` 143 configured alongside;
  scanner live afterwards (`freq ≈ 169 999 676`, `coil_temp 26.5 C`, counters advancing).
* Correction flagged rather than smoothed: the scope expected `102 commands`, the board reports **103**. The
  command count is a firmware-image property (6.2.0 = 102, 6.3.0 = 103, measured twice), so 103 is the correct
  6.3.0 number.
* Boot churn recorded honestly: the hub brought the toolhead chain up at monotonic 63 s and re-enumerated at
  77 s, which cost klippy two printer sessions (`Failed automated reset of MCU 'scanner'`, `Restarting printer`
  at 63.5 s and 78.3 s) before the 78.3 s session came up clean. Since then ≈370 s quiet, no kernel USB event,
  no EOF, no shutdown. Distinct from the accel fault, which never re-enumerates at all.
* Snapshot realigned (`Live Printer/`, snapshot only, never committed): stage-1 `printer.cfg` + new-serial
  `cartographer.cfg`, `manifest.tsv` rewritten from the box (duplicate `cartographer.cfg` row deduped),
  `README.txt` header sha updated and a new closing block added.

* Tests: read-only verification only — by-id listing, hashes/sizes, unit state, session-scoped klippy log,
  Moonraker REST state, kernel USB log. No restart, no motion, no homing, no calibration, no production re-test.
* Commits: local docs only, no push.

## Docs-read: the accel pin is the fault — `scanner:PA3` is the V3 pin, V4.0/V4.1 want `scanner:PA0` (D-20261207d)

Read-only investigation (task `01a24f8c`): vendor docs, the firmware repo on the CB1, and the plugin checkout.
No board writes, no restarts, no power cycles; the printer stayed `ready` on stage 1.

Vendor's current klipper-setup page, verbatim: *"Danger — The wrong cs_pin causes an endless boot loop. Use only
the block for your probe version."* V3 (ADXL345) = `cs_pin: cartographer:PA3`; **V4.0 and V4.1 (ADXL345) =
`cs_pin: cartographer:PA0`**; V4.2 (LIS2DW, requires 6.3.0) = `[lis2dw]` over I²C (`i2c1_PA13_PA14`, address 25).
Our MCU is `[mcu scanner]`, so the pin is `scanner:PA0`.

What we have been running, in production and in the failed bisect: `[adxl345] cs_pin: scanner:PA3 spi_bus: spi1`
— the **V3** block on a V4 board. The plugin's own installer is the source: `cartographer-klipper` v1.2.5
`scripts/setup.py` hard-codes PA3, and `git log -S "PA0"` shows no commit has ever touched it. The 2024 legacy
scanner-plugin docs repeat PA3 for both chip variants.

Why this is the first hypothesis that fits every observation: the drop occurs exactly where `config_spi` and
`config_adxl345` are first sent (the only thing stage 1 removes); it is identical on 6.2.0 and 6.3.0 (a config
fault predicts that, a firmware bug does not); it ends in a detach that never re-enumerates, i.e. the vendor's
"endless boot loop", cleared only by a power cycle. Caveat recorded: the docs state the outcome, not the
mechanism, and PA0 has not been measured — this is a strong inference, not proof.

Correction recorded: my 2026-12-04 config comment claiming "V4 onboard LIS2DW ... SPI1 with PA3" is wrong on both
counts for a V4.0; it came from the 6.3.0 merge title, not the vendor's revision table.

**Recommended next step, gated on the lead:** change those two lines to `cs_pin: scanner:PA0` (keep `[adxl345]`
and `spi_bus: spi1`), restore production `a178fc22…`, one guarded start. GO only if the lead authorises one
guarded test and the operator re-confirms V4.0/V4.1 (not V4.2, which would require the `[lis2dw]`/I²C block
instead). Success = `Configured MCU 'scanner'` + `ready`; any detach = capture, revert, stop, one operator power
cycle, no retry. Calibration/homing/mesh/shaping stay the operator's chain.

* Tests: none run on hardware — documentation and repository reads only (docs fetches, `git log`/`git show`,
  `grep`, in-repo binary string scan which found no recoverable accel strings).
* Commits: local docs only, no push.

**Addendum the lead asked for (030 §0.11a), probe fixed as V4.0:** 6.3.0 ships **no changelog** — the release
commit body is `6.3.0 Initial Push` and the `lis2dw-support` merge (`4678981`) touches 5 files with 4 insertions
(four binaries + four CSV rows). So 6.3.0's own artefacts say nothing about the accelerometer; the "LIS2DW needs
6.3.0" statement exists only in the docs and is scoped to **V4.2**. The plugin does not own the pin at all:
`cartographer-klipper` v1.2.5 mentions `lis2dw` only in the list of headers it comments out, writes
`[adxl345] cs_pin: scanner:PA3` unconditionally, and has no `PA0` anywhere; the current `cartographer3d-plugin`
1.11.0 (PyPI sdist) contains no accel/pin code whatsoever. Host-side, `lis2dw.py` supports SPI *or* I²C and
`adxl345.py` builds its bus from `cs_pin`+`spi_bus`, so both shapes are legal Klipper — the choice is hardware.
Verdict unchanged and sharpened: 6.3 did **not** move the V4.0 interface, PA3 is the V3 pin, the vendor documents
that mistake as an endless boot loop, and PA0-vs-PA3 is the experiment that separates "wrong pin" from "firmware
crashes on any ADXL init". One boot, not authorised.

## PA0 window: aborted at pre-flight, PA0 never applied (task `01a25377`, D-20261207e/f)

The operator confirmed **V4.0** ("V4.0 test") and the lead dispatched the PA0 branch of `.tmp/queued-pa0.md`:
fail-closed pre-flight → work-on-a-copy → two-hunk diff (production accel block restored with
`cs_pin: scanner:PA0`, `[adxl345]` + `spi_bus: spi1` kept, queued comment correction folded in) → stop-once →
apply → diff-verify → **one** start.

The fail-closed gate fired at step 1 and the script exited **before any write**.

* `/dev/serial/by-id/` did not exist — no V4 node, no H36 node.
* The CB1 had been **power-cycled by someone else** (uptime 292 s, session start monotonic 9.66 s, klippy
  PID 518 not 514), and live `printer.cfg` had moved to `0698cdc0820c8f360fb3ce65345f063af99d221b7cb3002dfbfae98c3e5ccfd3`
  / 18138 B: only `run_current: 3` → `2.5` on `[stepper_x]`/`[stepper_y]` differ from stage-1 `6bc09714…` — an
  operator edit, not mine. Accel block still parked.
* Cause: `ttyACM0`/`ttyACM1` came up at 7.41/7.42 s and both dropped at 33.70/33.71 s; the QinHeng hub `usb 5-1`
  wedged (*device descriptor read/all, error -62*; *hub_ext_port_status failed (err = -62)*; *Failed to suspend
  device, error -62*) and never re-enumerated. Moonraker: `shutdown — Lost communication with MCU 'extruder_mcu'`.
* Writes: none. Verified no `printer.cfg.pre-pa0-*`, no `printer.cfg.pa0-work`, production `a178fc22…`/17979 B
  intact, live file untouched. Klipper actions: none (no start/stop/restart). `Live Printer/` not touched — the
  brief moves it only on a pass.

Verdict split: **PA0 untested** — neither PASS nor FAIL; the window itself **aborted at pre-flight, zero writes**.
Useful by-product: that boot's stage-1 session had already reached `Loaded MCU 'scanner' 103 commands
(CARTOGRAPHER 6.3.0 / )` → `Sending…` → `Configured MCU 'scanner'`, so the accel-free shape remains clean and
tonight's fault is hub/H36-side, not the accel path.

Correction carried forward: the FAIL branch's "revert to stage-1 `6bc09714…`" target is stale — the correct
revert target is the **then-current live config**, or the operator's `run_current` change gets silently discarded.

* Tests: read-only diagnostics only — by-id listing, hashes/sizes, `uptime`, pgrep, kernel USB log, Moonraker
  REST state. No boot with PA0, no restart, no calibration, no power cycle.
* Next action: **operator power cycle** (theirs, on the lead's relay), then a fresh PA0 dispatch with the
  corrected revert target.
* Commits: local docs only, no push.

## PA0 pack rebased onto the live config (D-20261207h, 030 §0.12a)

Lead ruling: revise the pack first, re-dispatch as a new task after recovery — sequenced. The drift breaks the
**forward** path too, not just the fail path.

* `.tmp/queued-pa0.md` (scratch, untracked) rebuilt so the PA0 test **builds on whatever `printer.cfg` is live at
  re-dispatch time**, never on `a178fc22…`: that production backup predates the operator's `run_current: 3 → 2.5`
  edit on `[stepper_x]`/`[stepper_y]`, so a wholesale restore would silently clobber his tuning.
* Fail-revert object is now the snapshot taken **inside** the window (`printer.cfg.pre-pa0-<stamp>`); `a178fc22…`
  and `6bc09714…` are demoted to references for the accel block's **content**, never whole-file restore targets.
* Pre-flight now also requires the **whole toolhead chain** — scanner `4F002800…` **and** the H36 `extruder_mcu`
  node — plus stage-1 Ready re-proven, plus a fresh GO on a new task.
* The pack ships a **fail-closed builder** instead of a hand-edit step: `.tmp/p400_apply.py <base> <out>` replaces
  only the `[adxl345]` block, asserts exactly one hunk, and refuses (exit 2, nothing written) on no/duplicate
  `[adxl345]`, no/duplicate `cs_pin: scanner:PA?`, wrong namespace, real content inside the block, CRLF, or an
  already-applied file. Tested against a synthetic parked base (1 hunk, 456 → 898 B) and a 5-case refusal matrix
  (`.tmp/p401_tests.py`); one case initially slipped through (`junk_between`) and the check was tightened to scan
  every line in the replaced range.
* Docs-only cross-thread note added: tonight's hub wedge (`usb 5-1`, `error -62`, boot-time) is the **second**
  toolhead-link-drop data point after the `13:22:57` push detach, so the parked X-crash AH1 / USB-path thread
  may share a root. Hypothesis recorded, no investigation opened, PA0 plan unchanged.

* Tests: none on the box — scratch edit plus docs. No start, no stop, no probe, no write to the CB1.
* Commits: local docs only, no push.

## Read-only forensics: scanner "unable to connect" after the 5V/GND removal (task `01a253a1`, 030 §0.13)

Read-only session on the CB1 — no writes, no restarts, no config edits, machine left exactly as found.

**Classification: PRESENT-but-not-responding.** Scanner enumerates (`1d50:614e`, serial `4F002800…`), the by-id
node exists and resolves, `ttyACM0` is created, and Klipper opens it (no `Unable to open serial port` in any
session from 19:53 on) — but 18 × `Timeout on connect` (17–18 × `Wait for identify_response`) per boot end in the
90-second `Unable to connect`. Not absent (`ENOENT` lines in the log are all from the earlier missing-node
window), not a node-name mismatch (configured string matches the symlink verbatim).

Evidence:
* **Bus/hub clean this boot**: QinHeng `4-1` present (4 ports, 12 M) with exactly two `1d50:614e` under it
  (`4-1.2` scanner → `ttyACM0`, `4-1.4` H36 → `ttyACM1`); 0 × `error -62`, 0 × `hub_ext_port_status`, 0 ×
  over-current, 0 descriptor errors, no toolhead-chain disconnect. The only USB drop this boot is the H743 CAN
  bridge `7-1` (`1d50:606f`) at 20:04:03, coincident with a Moonraker config upload — unrelated to the hub.
* **Both `/dev/serial/by-id` nodes present**; `cartographer.cfg:42-45` carries the scanner string verbatim.
* **Moonraker**: `state=error`, "mcu 'scanner': Unable to connect … Error configuring printer"; only `mcu`
  (H743, 140 commands) loaded; `extruder_mcu` never attempted because config aborts at the scanner.
* **Last healthy session (19:25)**: scanner + H36 both loaded and configured, 0 timeouts, 0 EOF — same config sha
  (`0698cdc0…`, 18138 B, stage-1 shape with the H36 accel active on `extruder_mcu:PA4`). Two config uploads at
  20:04:02/20:05:28 carried identical content (sha unchanged), so no config variable moved.
* **Implication (facts only)**: the board still receives VBUS, enumerates and runs its USB stack, but no longer
  executes the application handshake — so the removal did not put it off-bus; the regression is in the data/run
  path and coincided with the cable change. Nothing here is evidence about PA0 or the 6.3.0 image.

No rewiring recommendation made — operator's hardware call. PA0 stood down (D-20261207j).

* Tests: read-only only — `lsusb`/`lsusb -t`, `dmesg -T`, `journalctl`, `stat`, `udevadm info`, `curl` GET,
  klippy.log reads, sysfs reads. No open of the serial ports, no restart, no write.
* Commits: local docs only, no push.

## Post-power-cycle confirmation: signature unchanged, no churn, klipper left running (task `01a253b5`, 030 §0.14)

Read-only except the churn decision, which was **"leave it"** — no `disable` was issued.

* **Signature is bit-for-bit the same.** Normalized per-session connect vocabulary gives
  `SIG_SHA256=a898b146075b43f8…` for the post-cycle session, **identical** to the 19:58 and 20:05 sessions:
  `Starting serial connect=1, Wait for identify_response=18, Timeout on connect=18, Unable to open serial
  port=0, Unable to connect=4, No communication with MCU=36, Loaded MCU 'mcu'=1, Loaded MCU 'scanner'=0,
  Loaded MCU 'extruder_mcu'=0, Configured MCU 'scanner'=0, Got EOF=0, Error configuring printer=1`.
  Same class as §0.13: port opens, MCU never answers, 90 s deadline, config aborts at the scanner.
* **Boot/bus**: boot `btime` 1796700528 (20:28:48 local); toolhead hub now bus **5** (`5-1` QinHeng → `5-1.2`
  scanner → ttyACM0, `5-1.4` H36 → ttyACM1); it has alternated 4-1/5-1 across the last four boots, so key by
  serial. `cdc_acm` binds at boot+8 s. dmesg error classes all **0** (`-62`, `hub_ext_port_status`,
  over-current, descriptor-read, resets, disconnects). Both by-id nodes resolve; the scanner node is still
  `usb-Klipper_…` (post-6.3.0 stamp). Config unchanged (`0698cdc0…`/18138 B, `683f61da…`/4016 B).
* **Churn: not looping.** `NRestarts=0`, `ActiveState=active`, `SubState=running`, `MainPID=514`, one klippy
  process, `Starting Klippy` count 17 → 17 over 45 s, scanner `urbnum` 94180 → 94180. `Restart=always` never
  fired because the process never exited. Disable precedent (D-20261206g/07c) does not apply → service left
  exactly as found.
* **H36 knowability**: kernel-level alive (enumerated `1d50:614e`, `bcdDevice 1.00`, `bMaxPower 100 mA`, 12 M,
  `authorized=1`, ACM bound, zero errors, `urbnum` 14 static); application health **unknowable** — klippy never
  attempts it because config aborts at the scanner, and no probe was made. Its silence is inherited, not observed.
* **Re-run recipe**: `.tmp/p601.sh` + `.tmp/p602.sh` are re-runnable; expected constants are the `SIG_SHA256`,
  `Unable to open serial port=0`, `Loaded MCU 'extruder_mcu'=0`, `NRestarts=0` with a flat session count, and the
  same two by-id serials. Any deviation is the finding.

* Tests: read-only commands only (plus the explicit no-op churn decision); no config edit, no flash, no restart,
  no PA0 action.
* Commits: local docs only, no push.

## GND re-pin verified: scanner alive, full chain loaded, no link events (task `01a253be`, 030 §0.15)

Read-only throughout (staged `p601.sh`/`p602.sh` plus extra probes); no edits, no restarts, no motion commands,
no PA0. **Verdict: the re-pin works — everything broken at §0.14 is healthy, nothing new broke.**

* **Signature changed:** `SIG_SHA256` `a898b146075b43f8…` → **`d354693f5cfccc19…`**; `Timeout on connect` 18 → **0**,
  `Unable to connect`/`No communication` 4/36 → **0/0**, `Error configuring printer` 1 → **0**.
* **All three MCUs loaded + configured in one session:** `mcu` 140 cmds (v0.13.0-579-g6416d3e2),
  `scanner` **103 cmds (CARTOGRAPHER 6.3.0 / )**, `extruder_mcu` **143 cmds (v0.14.0-7-ge6c3e65f)**. Moonraker
  `ready`, PID 513, `NRestarts=0`, session count flat over a 45 s watch. H36 app health now **observed**, not
  inherited.
* **Homing:** Klipper does not log a successful home, so the X-home is inferred from motion counters —
  `print_time` settled at 160.042 s with `buffer_time=0`, `print_stall=0`; largest post-config bursts at
  t≈131–133 s (`mcu` +2600/+2504/+974 B/s, `extruder_mcu` +3058/+1601/+230 B/s vs medians 144/76 B/s) with
  `[stepper_x] endstop_pin = ^extruder_mcu:PB3`. **Zero kernel USB events** (`USB disconnect=0`, `error -62=0`,
  `reset=0`) and zero MCU errors around it. Z untouched: `probe:z_virtual_endstop`, `position_max=161.5`, no
  `CARTOGRAPHER_CALIBRATE` run. Note `Pausing toolhead to calculate stepper_z phase offset` is `tmc.py:468` init,
  not a Z event.
* **Baseline, not findings:** TMC `uv_cp=1(Undervoltage!)` GSTAT lines at init (present in 8 earlier sessions incl.
  the healthy 19:25) and the chronic `canstat_mcu` `bus_state=passive tx_error=…` — both pre-date the re-pin.
* **Config untouched:** `printer.cfg` `0698cdc0…`/18138 B (stage-1, scanner accel **parked**, H36 accel active on
  `extruder_mcu:PA4`), `cartographer.cfg` `683f61da…`/4016 B → the PA0/cs-pin question is still untouched.
* **Wiring per evidence:** USB data + GND present and healthy; boards run from their own rail with USB ground
  referenced through the re-pinned GND; software cannot prove the absence of cable VBUS, only that it is not needed.
* Tooling caveats for re-runs: hub is now bus **`1-1`** (was `5-1`), so `p602`'s hard-coded `5-1.2`/`5-1.4` sysfs
  lines came back empty while the rest of the pass stayed bus-agnostic; new helpers `p604`–`p607` cover homing
  evidence and baseline comparison.

* Tests: read-only only — `lsusb`, `dmesg`, `journalctl -k -b`, sysfs, klippy.log parse, Moonraker GET, unit
  properties. No writes, no restarts, no motion.
* Commits: local docs only, no push.

## CAN appendix: the emitter is the H743 block, verdict `benign-no-partner` (D-20261207q, 030 §0.15.6)

Read-only appendix riding on the closed `01a253be` pass. The operator's reading recorded as D-20261207q — the
forever-growing CAN `tx_error` / error-passive state is simply the OEM CAN toolhead being unplugged, so there is no
ACK partner — asked for the emitter to be named once and for all. It now is.

**Named:** the counter is **`canstat_mcu`, i.e. klipper's `canbus_stats mcu` object — the STM32H743's own CAN
peripheral registers** (`extras/canbus_stats.py` → `get_canbus_status`; `src/stm32/can.c` owns
`CAN_Errors.tx_error` and derives `bus_state`). It is **not** the CB1's kernel `can0` socketcan link, whose error
counters are all zero and stayed zero across both samples.

**Measured (two samples, `.tmp/p610.out`, `.tmp/p613.out`):**

* `canstat_mcu` `eventtime` 1122.480 → 1128.748: `tx_error` **8 237 003 → 8 282 240 = +45 237 in 6.27 s (≈7.2 k/s)**,
  `bus_state=passive`, `rx_error=0`, `tx_retries=0`. klippy's own 1 s Stats lines agree in magnitude with a
  rock-steady **+7 540 per line**.
* Host `can0` (`gs_usb`, USB `8-1`, `1d50:606f` "Geschwister Schneider CAN adapter", sysfs `stm32h743xx`
  serial `33003C001851333232373631`): `state UP`, **`can state ERROR-ACTIVE restart-ms 0`**, bitrate 1 000 000,
  `re-started 0 bus-errors 0 arbit-lost 0 error-warn 0 error-pass 0 bus-off 0` on both samples, RX/TX errors **0/0**;
  only payload moved (RX +2 175 B/+334 pkt, TX +705 B/+107 pkt in 5.02 s).
* Kernel: `journalctl -k -b` has **0** lines mentioning `can0` this boot — only `gs_usb … Configuring for 1
  interfaces`, the `gs_usb` registration, and the `can`/`can_raw` protocol banners.
* Config: the only CAN transport reference is `[mcu] canbus_uuid = 570424c137dd`; Moonraker subscribes
  `canbus_stats mcu`. Nothing else references CAN.
* The klipper link itself is clean in the same window (`bytes_retransmit=0`, `bytes_invalid` static at 69,
  `send_seq`/`receive_seq` matched), which is what makes the growth benign rather than a fault.

**Verdict: `benign-no-partner`.** Standing rule now in 030 §0.15.6: `canstat_mcu: bus_state=passive
tx_error=<ever-growing>` is expected baseline on this machine, never fault evidence, and never something to "fix" —
no `ip link set`, no config edit, nothing aimed at `1d50:606f`. One honest caveat recorded with no action attached: a
broken segment or missing termination on the same unpopulated path would present the same MCU-side signature.

**Follow-up the probe opened, now closed (030 §0.15.7):** klippy lines pairing `gcode/script` `G28 X`/`G28 Y` with
`MCU 'mcu' shutdown:` looked like a contradiction of §0.15.2. They are **historical**. klippy.log holds exactly 7
`MCU 'mcu' shutdown:` events; the last is line 73 194 in the **18:16:47** session, while the current session starts at
line 96 538. There are **zero** in the current session and zero in all seven sessions since 19:25:31; a plain
`shutdown` grep over the last-session window returns only config artefacts (`shutdown_machine` remote method,
`[menu __main __setup __shutdown]`, `shutdown_value = 0`). Six of the seven historical events land inside a second of
an operator/UI `G28` (00:47:27 `G28 X` @48.99, 12:56:37 `G28 Y` @104.12, 13:10:26 `G28 Y` @54.38, 13:19:35 `G28 X`
@53.56, 18:06:01 `G28 X` @32.47, 18:16:47 `G28 Y` @32.50), the seventh right after a `mcu scanner` status query. So
§0.15.2's clean X-home stands uncorrected, and the parked X-crash AH1 / USB-path thread gains a datable bound: last
occurrence 18:16:47. Docs note only — no investigation opened.

* Tests: read-only only — `ip -details -statistics link show can0` (×2), `journalctl -k -b`, module list, `lsusb -d`,
  sysfs readlink, Moonraker `objects/query?canbus_stats%20mcu&mcu&print_stats` (×2, 6 s apart), klippy.log scans
  (`.tmp/p610`/`p613`/`p614`/`p615`/`p616`). No `ip link set`, no config change, no restart, no motion.
* Commits: local docs only, no push.

## PA0 window PASSED — `cs_pin: scanner:PA0` is the correct V4.0/V4.1 pin (task `01a253e7`, 030 §0.16)

Authorized directly by the human (Orchestrator rate-limited; "next step is the PA0 test"), which satisfies gate 3 of
D-20261207h. Gates 1 and 2 were re-proven read-only before any write: both by-id nodes present
(`4F0028001850303655333520` → ttyACM0, `470062000B50475531373820` → ttyACM1), klipper active since 21:05:30,
`NRestarts=0`, one klippy, Moonraker `ready`, idle, live config `0698cdc0…`/18138 B exactly as expected.

**A second defect of my own pack was found at pre-flight and fixed before any write.** `.tmp/queued-pa0.md` §3 said
the H36 accel block "stays untouched"; in the live stage-1 file the H36 block is the **active** one and the scanner
pair is commented with trailing `# BISECT stage 1: parked` annotations. Klipper allows one `cs_pin` per `[adxl345]`,
so the PA0 test is necessarily a **mirror-image swap**, and the pack's `p400_apply.py` (`CS_RE` anchored at
end-of-line) would have refused the live base. Fixed in scratch: `p402_apply.py` derives the parked H36 lines from
the base **verbatim**, refuses unless the base is recognisably stage-1 (CRLF, no section, two active cs_pin, junk
inside, pre-bisect shape, wrong namespace, missing scanner hint, already-applied), and asserts the output is exactly
one hunk with everything outside the section byte-identical. `p403_tests.py` ran the matrix against the **real
downloaded live base**: **9/9 pass**, every refusal exit 2 with no output file; expected output pinned
`7feaabab…`/18192 B.

**The window** (`.tmp/p701.sh`, stamp `20261207-2135`): re-verify live sha → in-window snapshot
`printer.cfg.pre-pa0-20261207-2135` (sha re-checked = stage 1; this is the fail-revert object, never
`a178fc22`/`6bc09714`) → build on the box → work-copy sha asserted equal to the locally verified one → **one** stop
(verified inactive, 0 klippy) → install (sha re-checked) → **one** start.

**Verdict: PASS.**

* `Loaded MCU 'scanner' 103 commands (CARTOGRAPHER 6.3.0 / )` → **`Configured MCU 'scanner' (1024 moves)`** — the
  line that never once appeared in any PA3 attempt — plus `Configured MCU 'mcu'` and `Configured MCU 'extruder_mcu'`.
* Moonraker `ready` 21 s after the start; service active, `NRestarts=0`, one klippy; box config sha `7feaabab…`.
* Window slice error counts, all **0**: `Timeout on connect`, `Unable to open serial port`, `Unable to connect`,
  `No communication with MCU`, `Got EOF`, `Error configuring printer`, `MCU '<x>' shutdown`.
* **Chip proof, motionless and without heaters, `ACCELEROMETER_QUERY` ×2:** `-518.144159, 0.000000, 9806.022374` and
  `-666.185348, 0.000000, 9882.631924` (≈1 g on Z, stable), with `ADXL345 starting/finished 'adxl345' measurements`.
* Baseline unchanged: `canstat_mcu: bus_state=passive tx_error=372 154 → 424 911` — §0.15.6's benign signature; the
  absolute value restarted from 0 at the mid-window re-enumeration, which does not touch the counter's **source**.

**One anomaly, captured:** two klippy session boundaries 12 s apart (`21:30:21`, `21:30:33`) with a whole-chain
kernel USB detach/re-enumerate at `21:30:32` (`5-1.4` = the toolhead hub port, plus `5-1.2`, `8-1`, same serials).
Exactly one `systemctl start` was mine; there was no shutdown/shutdown-cascade, no lost-communication, no EOF, and the
service never restarted. Both sessions carried the PA0 config and the settled one configured all three MCUs, so the
verdict is unaffected. Recorded as another data point for the parked toolhead-link-drop thread (this one recovered).

**Consequences and hand-off:** input shaping now measures the **Cartographer** (`[resonance_tester]
accel_chip: adxl345` unchanged). `Live Printer/` was refreshed **because this was a PASS** (config copy, manifest,
README closing block). Owed by the operator: `CARTOGRAPHER_CALIBRATE` → `G28 Z` → fresh bed mesh →
`SHAPER_CALIBRATE`. Revert in one line: `cp ~/printer_data/config/printer.cfg.pre-pa0-20261207-2135
~/printer_data/config/printer.cfg && sudo systemctl restart klipper`.

* Tests: `py -3 .tmp\p403_tests.py` (9/9, real base) → `.tmp/p700.sh` pre-flight → `py -3 .tmp\pssh2.py put
  .tmp\p402_apply.py /tmp/p402_apply.py` → `.tmp/p701.sh 20261207-2135` (one stop/one start) → `.tmp/p702.sh`
  (two `ACCELEROMETER_QUERY` reads + state/error/USB checks).
* Discipline: one stop/start, one config write, snapshot kept on the box, no flash, no PA3 retry, nothing pushed,
  `Live Printer/` never `git add`ed.
* Commits: local docs only, no push.

## Cartographer macro audit — all present; the gap is state, not macros (task `01a253f3`, 030 §0.17)

Asked to "make sure all the cartographer macros that should be in a standard cartographer setup are there". Read-only
audit; **no config change was made, so there is nothing to revert.**

**Structural finding first:** for this plugin generation the Cartographer "macro set" is not `[gcode_macro]` sections
at all — the driver registers the commands in Python at load time, and `~/cartographer-klipper` (tag v1.2.5) ships no
macro file (only its CI fixture `cartographer_ci_test.cfg` contains `[gcode_macro …]`). So the correct audit is *live
command surface vs what the driver registers*, and any macro we "added to be standard" would be our invention.

**Result: 16/16 registered commands are live** — `CARTOGRAPHER_CALIBRATE`, `_TOUCH`, `_THRESHOLD_SCAN`,
`_ESTIMATE_BACKLASH`, `_QUERY`, `_STREAM`, `_MODEL_SELECT/_SAVE/_REMOVE/_LIST`, plus the shadowed `PROBE`,
`PROBE_ACCURACY`, `PROBE_SWITCH` ("swith between scan and touch" — the vendor's own typo, which is how we know it is
theirs), `Z_OFFSET_APPLY_PROBE`, and the `BED_MESH_CALIBRATE` override ("Perform Mesh Bed Leveling", with **no**
`BED_MESH_CALIBRATE1` left behind, i.e. the takeover was clean). Names are `{sensor.upper()}_*` and `[scanner]
sensor: cartographer` is what makes them `CARTOGRAPHER_*`, so the prefix itself proves the right sensor is bound.

**Why `PROBE_CALIBRATE` is not there, and why that is correct:** the `…1` family (`PROBE_CALIBRATE1`,
`PROBE_ACCURACY1`, `PROBE_PRESSURE1`, `Z_OFFSET_APPLY_PROBE1`) belongs to **Sovol's load-cell module**
(`extras/probe_pressure.py`), which registers those names **with the `1` hard-coded** because Klipper raises
`gcode command X already registered` on a duplicate (`gcode.py:142-144`). Cartographer's z-cal is
`CARTOGRAPHER_CALIBRATE` + `Z_OFFSET_APPLY_PROBE`; adding `[probe]` would hit that error against the scanner's `PROBE`.
The printer's own macros call the **load-cell** variant deliberately (`GP3D_Macro.cfg:93`, `display_macros.cfg:293,335`
— the `END_PRINT_G` / display save flows persist the offset tuned with the load-cell nozzle touch), so they were left
alone.

**Static reference audit:** across all 36 `.cfg` files in the config dir (including the dated `printer-2026*` backups),
95 distinct command tokens appear in `gcode:` blocks and every *extended* command resolves against the live table; the
only unresolved tokens are standard G/M codes, which `/printer/gcode/help` never lists. No typo, no dangling
reference.

**The real gaps are state:** `scanner.model = None` and `scanner.last_sample = None` — `CARTOGRAPHER_CALIBRATE` has
never run (the driver's own error text is "No model currently selected - make sure you have run CARTOGRAPHER_CALIBRATE
first"); `mode` is set nowhere, so the driver default `scan` applies (`scanner.py:202-203`,
`config.get("mode", config.get("calibration_method", "scan"))`), switchable and persistable with
`PROBE_SWITCH TOUCH|SCAN` + `SAVE_CONFIG`; and `bed_mesh.profiles.default` is a full 15×15 grid collected before the
Cartographer, which must be re-probed (already the "fresh mesh" item on the owed chain).

* Tests/evidence (read-only): `curl -s 127.0.0.1:7125/printer/gcode/help`, `/printer/objects/list`,
  `/printer/objects/query?scanner&bed_mesh`; `grep register_command` in `extras/scanner.py`, `extras/probe_pressure.py`,
  `gcode.py`; repo/plugin inventory; static token audit (`.tmp/p710`–`p722`).
* Discipline: no stop/start, no config write, no motion, no `PROBE_SWITCH`, no flash, nothing pushed,
  `Live Printer/` untouched (no change to snapshot).
* Commits: local docs only, no push.

## Bed-mesh inspection: eddy-era `[bed_mesh]` is geometrically invalid for the V4 (finding, no change applied)

* Task: follow-up to `01a253f3`; asked to inspect the bed-mesh macro that was copied verbatim from the eddy setup.
* **Finding (hard):** `[bed_mesh]` `mesh_min: 12,12` / `mesh_max: 132,140` were authored for `y_offset: −0.75`. With
  the V4's `y_offset: 19.22` the scanner frames the mesh as *probe* coordinates (`_collect_zero_ref` moves to
  `[x − xo, y − yo]`; the sample callback adds them back), so `mesh_min_y` maps to nozzle `y = 12 − 19.22 = −7.22`
  against `position_min: −2`. `_generate_path` emits that as the first `manual_move` ⇒
  `Move out of range: 12.000 -7.220 …` and `PRINT_START` aborts at `Macro.cfg:251`. Sign-independent: the opposite
  offset sense breaks the last row instead (`159.22 > 152.5`). The block still *loads* — stock `bed_mesh` only
  validates parse/ordering at config time — so a clean config check is not evidence.
* **Secondary:** the driver's auto-overscan inspects only the aligned axis (`dir = x`), so it cannot catch the bad
  perpendicular range; it computes a healthy 10.571 mm lead-in and `corner_radius` 4.571 mm from the X span. Also
  `_is_valid_position` carries a typo (`min_y <= y <= min_y`, `scanner.py:3536`) and only feeds the invalid-sample
  counter, so `!! Encountered N invalid samples!` is near-unreachable — "0 invalid samples" is not evidence; the
  positive `Sampled … / Samples binned …` lines are.
* **Inert keys identified:** `horizontal_move_z: 2.0` has no consumer in `scanner.py` (kept because stock bed_mesh
  requires it); `scan_overshoot: 2` belongs to the retired `rapid_scan` path. `adaptive_margin: 3` is live but only
  with `ADAPTIVE=1`, which `PRINT_START` does not pass.
* **Correct and unchanged:** `zero_reference_position: 77.50, 76.25` equals the vendor formula `position_max/2`
  (`setup.py:298`) and is reachable; the bare `BED_MESH_CALIBRATE` reaches the scanner (`scanner.py:3246`, default
  `method = "scanner"`); the bicubic/fade set is consumed by the real `bed_mesh` object after the scan;
  `speed: 150` is the scan speed and is below the vendor template's 200.
* **Fix applied** in a guarded window (first half of this block was the inspection; the fix is below):
  `mesh_min: 12,12` → `mesh_min: 12, 20`, one value, after the operator confirmed the V4 sits 19.22 mm **behind** the
  nozzle. Corrected constraint window: `mesh_min_y ≥ 17.22 + margin` (nozzle floor −2 + offset 19.22),
  `mesh_max_y ≤ 152.5 − margin` (bed edge), X unchanged. An earlier draft of §0.18.5 wrote `19.22 / 171.72` — both
  wrong (the offset is not a bound; `171.72` is the axis, not the bed) and corrected in place.
* Files: `.ai/handoffs/030-coding-orchestrator.md` §0.18 (+ header UPDATE), this block. No `software/`, `firmware/`
  or `docs/` change.
* Tests/evidence: inspection `.tmp/p730`–`p743` (13 read-only SSH probes, all exit 0) — live `[bed_mesh]`/`[scanner]`
  text, axis envelopes, `scanner.py` ~3155/3246/3302/3514/3536/3564/3792, `bed_mesh.py` 42-52/140-146/1720,
  `toolhead.py:62-65`, vendor `setup.py` 298/307/430-505, stored `[bed_mesh default]` geometry, macro call sites.
  Window `.tmp/p800`–`p807`: builder 9/9 refusal matrix (`.tmp/p802_tests.py`), one stop/one start, ready in 27 s,
  `configfile.settings` showing `mesh_min [12.0, 20.0]`, 3 × `Configured MCU`, and the path arithmetic computed from
  the **running** config (first row nozzle `y = 0.780`, margin 2.780 mm, arcs `1.429…142.571` inside `[−10, 155]`).
* Discipline: one stop/one start, timestamped snapshot, no motion, no flash, nothing pushed, `Live Printer/` refreshed
  on PASS.
* Anomaly: 5 × `extruder_mcu: Wait for identify_response` on this boot vs 0 on the adjacent one — not a link drop
  (no USB event at 23:25 in `dmesg -T`; both `1d50:614e` stayed enumerated; all 3 MCUs configured) and with precedent
  across the log (boots 22/23/25/26 had 17–18 retries; `scanner` had 6–7 earlier). Classified benign cold-start CDC
  retry, distinct from the H36 bus-detach signature.
* Not run, deliberately: `BED_MESH_CALIBRATE` — `calibrate()` does not guard on `model is None` (`scanner.py:3361`), so
  a scan would move at 150 mm/s with an unvalidated probing height on a still-uncalibrated scanner.
* Commits: local only, no push.

## 2026-12-08 — Cartographer calibration: the ordered sequence, derived from the driver before anything moves

* Scope: handoff 030 §0.19. Read-only code inspection + Moonraker state query; **no command executed on the printer**,
  no config edited, no restart. The operator asked for the commands and runs them personally.
* Live state pinned first: `homed_axes: 'xy'` (Z **not** homed), toolhead `[74.5, 72.5, 5.0]`, `scanner.model: None`,
  `mode: scan`, `trigger_distance 2.0`, extruder 28.09 °C, bed 24.07 °C.
* Why the order is forced, not chosen: with `model: None`, `_update_thresholds` returns before touching
  `trigger_freq`/`untrigger_freq` (`scanner.py:1764-1768`), so `probe:z_virtual_endstop` has no threshold to trigger on
  and `G28` / `G28 Z` / `BED_MESH_CALIBRATE` cannot be the first step. `CARTOGRAPHER_CALIBRATE` is the only entry point.
* Two driver behaviours that shaped the instructions:
  - The manual-probe branch **declares** Z at `position_max - 2.0 - ceil(cal_ceil)` = **154.5** and marks `z` homed
    without moving (`scanner.py:1614-1631`). It is safe because the fit is fully relative —
    `cal_min_z = touch_z`, `cal_max_z = touch_z + 4.9` (`:1671-1674`) — but the displayed Z must not be trusted while
    jogging, and that is called out in the handover.
  - `SKIP_MANUAL_PROBE=1` is unreachable code: it calls `_calibrate(..., cal_nozzle_z=None, manual_mode=False)` and
    `_calibrate` raises *"A calculated nozzle Z position is required if not in manual mode, this is an error in our
    code."* (`:1675-1679`). The touch is mandatory in this build.
* Frame note worth keeping: `touch_location` is `zero_reference_position` = `(77.50, 76.25)` (`:156-162`), used as a
  **nozzle** target, while the same pair is a **probe** position for `[bed_mesh]`. `_calibrate` re-applies the offset
  (`:1690-1691`), so the nozzle sits at y 57.03 while the probe lands on 76.25.
* Post-calibration chain handed over: `SAVE_CONFIG` (model is dirty config; second controlled restart) → `SCANNER_QUERY`
  (expect a mm reading) → `G28` (`[safe_z_home] 76.2, 76.2` ⇒ probe at (76.2, 95.42), on the bed) →
  `CARTOGRAPHER_ESTIMATE_BACKLASH` (optional) → `BED_MESH_CALIBRATE` (bounds already fixed; then **another**
  `SAVE_CONFIG`, else the mesh is lost and the stale eddy 15×15 profile survives) → `SHAPER_CALIBRATE` separately.
* Commits: local only, no push.

## 2026-12-08 — Incident: klippy shutdown during `CARTOGRAPHER_CALIBRATE` (plugin defect, calibration itself passed)

* Scope: handoff 030 §0.20. Read-only forensics only (`p822`–`p828`); nothing executed on the printer, no config edited.
* Verdict: the calibration **succeeded** (`Scanner calibrated at 77.500,57.030 from 32.000 to 36.900, speed 1.00 mm/s,
  temp 26.02C`, model_range `0.1–5.0`, fw `CARTOGRAPHER 6.3.0`, 61 samples). Klippy then died on the **first streaming
  sample enriched with a model present**: `scanner.py:1831 TypeError: ...get_z_compensation_value() missing 1 required
  positional argument: 'pos'`.
* Root cause: `_handle_connect` installs a fallback wrapper `def get_z_compensation_value(self, pos)` (a nested plain
  function with a stray `self`), chosen because the `hasattr(axis_twist_comp, "get_z_compensation_value")` capability probe
  is stale for Klipper `v0.14.0-7-ge6c3e65f`, which applies twist compensation on the `probe:update_results` event.
  Two further defects in the same block: `self.raw_axis_twist_comp = self.mod_axis_twist_comp` (None) and its use on
  line 1306.
* Trigger condition: `_enrich_sample` only subtracts when `dist is not None` ⇒ the fault is armed by the model, which is
  why it never appeared before the model existed and would have recurred on every mesh/homing from now on.
* `MCU 'scanner' shutdown: Command request` is klippy's own emergency stop during shutdown (`src/basecmd.c:349`), not an
  independent MCU fault. All three MCUs re-identify normally.
* Fix chosen: disable `[axis_twist_compensation]` in `probe_pressure.cfg` (uncalibrated — no `z_compensations:` — and
  every consumer guards `None`, so it is a functional no-op today and makes the crash path unreachable). Re-enabling it
  later requires a real twist calibration *and* the plugin fix.
* Not persisted: `printer.cfg` unchanged (`7feaabab…`/18192 B, 62 `#*#` lines) ⇒ the model was lost with the crash;
  re-calibration is required.
* Commits: local only, no push.

## 2026-12-08 — Cartographer calibration PASSED and persisted; command-name correction (`SCANNER_QUERY` → `CARTOGRAPHER_QUERY`)

* Scope: handoff 030 §0.21. Read-only verification (`p829`, `p830`); nothing executed on the printer.
* Calibration: `Scanner calibrated at 77.500,57.030 from 140.500 to 145.400, speed 1.00 mm/s, temp 26.40C`, then
  `SAVE_CONFIG` wrote `printer.cfg` (`7feaabab…` → `6263e5de…`, 72 `#*#` lines) with `[scanner model default]` +
  `model_coef`, and its own backup `printer-20261208_000651.cfg`.
* §0.20 fix verified in the running config: `configfile.settings` has no `axis_twist_compensation`; and
  `scanner.last_received_sample.dist = 4.981…` proves the formerly-fatal `_enrich_sample` path now executes cleanly with
  `mod_axis_twist_comp is None`. No shutdown, `Printer is ready`.
* Correction I owed the operator: the command prefix is the `sensor:` option, not the section name, so the family is
  `CARTOGRAPHER_*`; `SCANNER_QUERY` is not registered. My §0.19.2 listed the wrong name and the operator hit the error.
  §0.19.2 is corrected in place with an explicit correction note, and §0.21.1 records why.
* Remaining: `CARTOGRAPHER_QUERY` → `G28` (`homed_axes` empty after the restart) → `BED_MESH_CALIBRATE` → `SAVE_CONFIG`
  (the mesh profile is staged the same way, and it must replace the stale eddy-era 15×15 block).
* Commits: local only, no push.

## 2026-12-08 00:10:20 — Shutdown during `G28` Z home: shared USB hub reset, both toolhead MCUs dropped (not a probe fault)

* Scope: handoff 030 §0.22. Read-only forensics (`p831`–`p836`); nothing executed on the printer, no config edited.
* Root cause: kernel `usb 6-1.2` (V4, `4F002800…`) and `usb 6-1.4` (H36, `470062000B5…`) disconnected 16 ms apart, the
  `1a86:8091` 4-port hub on `6-1` reset, and both re-enumerated ~1 s later as `ttyACM2`/`ttyACM3`. No over-current, no
  error codes. Previous three boots have zero USB disconnects ⇒ one-off hub-level event, first of its kind.
* Klipper's reaction was correct: `_stream_timeout` (`scanner.py:1852-1858`) fired while the Z home had the bulk stream
  armed → `Scanner sensor not receiving data` shutdown; `extruder_mcu: No communication` is the same event from the other
  link. Nothing in the probe, the model, or the homing logic is implicated.
* Danger window: `buffer_time=1.064`, `print_time` advancing ⇒ a homing move was in the planner and steppers were disabled
  by the shutdown. Physical check of nozzle/gantry required before the next home.
* Recovery: full klipper restart (the MCU fds are dead; `FIRMWARE_RESTART` cannot re-open them). Model is intact on disk
  from the 00:06:51 `SAVE_CONFIG`, so nothing was lost.
* Retry: restart → `CARTOGRAPHER_QUERY` → `G28`. Recurrence points at the shared bus-powered hub; mitigation is a USB load
  split or a powered hub (bench decision). `BED_MESH_CALIBRATE` is the highest-risk remaining step because it streams for
  minutes.
* Commits: local only, no push.

## 2026-12-08 — EBB36 Gen2 migration research (read-only): fact sheet, H36 IO diff, loadcell ADC verdicts

* Scope: task `01a25928`, handoff 030 §0.23. Research only: sources pulled, three files fetched for citation, no box
  writes, no config changes, nothing flashed, nothing pushed.
* Sources: BTT `EBB_GEN2/EBB36_GEN2` sample config + `BIGTREETECH_EBB36_GEN2_SCH.pdf` (5 sheets, text extracted with
  pypdf), esoterical EBB36 Gen2 page, `global.bttwiki.com/EBB36_GEN2.html`; plus TI `ads1120.pdf` device-comparison table,
  `ti.com/product/ADS1120`, and Klipper v0.14.0 `load_cell.py` / `ads1220.py` / `ads1x1x.py` / `hx71x.py` / `cs1237.py`.
* Key facts established: MCU **STM32G0B1CBT6** (128 KB); Katapult offset **8 KiB** (app at `0x08002000`), DFU is the
  first-flash path, factory pre-flash state **UNKNOWN**; 1× TMC2209 2 A; onboard **LIS2DW12TR** on SPI2; 1 heater 120 W;
  TH0 + onboard driver NTC; FAN0/FAN1 2-pin + FAN2 3-pin with tach `PA4`; per-fan 5 V/24 V jumpers with **reversed FAN0
  vs FAN2 pin order**; RGB `PC7` buffered to 5 V; Endstop `PA15` + Filament `PD0`; 10 kΩ-pull-up I²C header `PA7/PA6`;
  USB-C data only (**cannot power the board**), 24 V via XT30 on the mandatory adapter; passthrough `P7` is a USB
  downstream of an on-board **FE1.1S hub** plus a **TUSB212** redriver.
* Loadcell verdicts: (a) ADS1120 on I²C is **impossible** — TI lists ADS1120 as SPI-only (I²C siblings are
  ADS1119/1219/112C04/122C04), and Klipper `[load_cell]` has no I²C sensor type at all; (b) ADS1120 over SPI is out —
  `ads1220.py` is ADS1220-specific (24-bit, 8-bit `RREG 0x20`/`WREG 0x40`), the ADS1120 is 16-bit with 16-bit commands, and
  the only SPI pins are consumed by the onboard LIS2DW and are not broken out; (c) ranked: keep the ADS1220 on the main
  H743 if the sensor is really bed-mounted (the config's own comment says "bed load cell"), else CS1237 or HX717 on the
  I²C header as plain GPIO (both klipper-native, 2 pins), with ADS122C04 as the only true I²C twin and the only option
  needing a new driver.
* Item B drift, stated in the section: the CB1 was unreachable during the research, so the inventory comes from the
  `Live Printer/config` snapshot (`printer.cfg` `7feaabab…`/18192 B) rather than the live `6263e5de…`. Pins are unaffected
  by the model-block save, but it must be re-verified before any window.
* Deliverable: six subsections (§0.23.1 A … §0.23.6 F) with tables, verdicts and six open questions.

## 2026-12-08 — Loadcell re-verify with the CORRECTED board (`mulcmu/Plimsoll` `mini_ads1220`): ADS1220 soft SPI on the EBB36 Gen2

* Scope: task `01a25935`, handoff 030 **§0.24**. Read-only research + one repo edit (this block and the handoff section).
  No box access needed or attempted: no config changes, nothing flashed, nothing pushed.
* Sources: `github.com/mulcmu/Plimsoll` `README.md` (2 726 B, quoted verbatim), `mini_ads1220/` listing via GitHub API,
  `mini_ads1220-schematic.pdf` (1 sheet, text-extracted), `plimsoll.kicad_sch` (724 011 B, parsed); FYSETC
  `wiki.fysetc.com/docs/H36-Combo-V2`; `global.bttwiki.com/EBB36_GEN2.html` + BTT `sample-bigtreetech-ebb36-gen2-v1.0.cfg`;
  Klipper `v0.14.0-7-ge6c3e65f` `ads1220.py` / `load_cell.py` as deployed on the CB1.
* **Correction that drives the section:** the board is an **ADS1220**, not an ADS1120 — i.e. the exact chip the native
  `[load_cell] sensor_type: ads1220` driver already runs on the H36. §0.23.4's chip-level verdicts are amended one by one;
  the ADS1120-on-I²C finding stands as history and is now irrelevant. The loadcell question is reopened and reduces to
  pins + mechanics.
* **Driver verdict: yes, zero Klipper code changes.** `ads1220.py:76` uses `bus.MCU_SPI_from_config(config, 1, …)` ⇒
  arbitrary soft-SPI GPIOs + any `cs_pin`; `data_ready_pin` is required and forced onto the same MCU (`:80-87`);
  `spi_speed` derives to 256 000 (512 000 turbo) but is overridable (floor 100 000); `gain`/`sample_rate`/`input_mux`/`vref`
  defaults (`128`/330/`AIN0_AIN1`/`internal`) equal our live values ⇒ the port is a pin rename, not a re-tune, and
  `counts_per_gram: 127.5427` carries across.
* **Pin verdict: four free vs five needed.** A faithful H36→EBB36 migration leaves `PA6`, `PA7`, `PB5`, `PD0` wireable and
  free (`PD0` is free because the runout sensor lives on the mainboard, `switch_pin: PB2`); `PB8` is input-only behind an
  opto with a jumper-selected 5 V/24 V rail. Role assignment: SCLK `PA7`, MOSI `PA6`, MISO `PB5` (the only unprotected
  direct MCU pin), DRDY `PD0`, 5 V + GND from the I²C header; the fifth signal is bought by **R1** (move the X endstop to
  the mainboard, freeing `PA15`), **R2** (strap `~{CS}` low + phantom `cs_pin: EBB:PA2`, needs the SBAS501 check), or
  **R3** (measure `PB8`).
* **Corrections to earlier sections:** §0.23.1's "extra output PA2 / Output connector" is wrong — `PA2` is the onboard
  `rled` and is not brought out (BTT sample cfg + wiki interface list). The upstream H36-V2 example is wrong on
  `spi_software_mosi_pin` (`PB13` is `Heat` on a V2; `PA13` is the correct MOSI, matching our live config) and omits the
  `toolhead:` prefixes.
* **Evidence method (the "test" for a research deliverable):** the J1 pinout was not guessed — `plimsoll.kicad_sch` was
  parsed and J1's five signal wires resolved to signal+position label pairs (`~CS`/`B6`, `MOSI`/`B5`, `MISO`/`B4`,
  `CLK`/`B3`, `~DRDY`/`C13`), which is consistent with the README's V1 config block, with `PB3/PB4/PB5 = SPI1_SCK/MISO/MOSI`,
  and with the V1 HX717 block (`sclk PB3`, `dout PB4`). The README, FYSETC's V2 pin table and BTT's Gen2 sample config were
  cross-checked against each other and against our live `printer.cfg`.
* Deliverable: §0.24.1–§0.24.8 (items 1–6), with the free-pin ledger, the four wire headers/risks, the revised ranking
  (ADS1220-soft-SPI-on-EBB36 now option 1, CS1237 promoted to 2, mainboard ADS1220 demoted to 3, HX717 4, ADS122C04 5,
  ADS1120 dead) and the refreshed open questions (Q1/Q2 resolved; six new gates, the blocking one being the fifth pin).

## 2026-12-08 (cont.) — §0.24.9 operator Q3–Q6 folded in, and §0.25 R2 datasheet check (ADS1220 `~CS` low) + `JP2` resolved

* Scope: lead messages (Q3–Q6 answers) and task `01a25940`. Read-only: one TI PDF plus the board's own `plimsoll.kicad_sch`.
  No box access, no config change, nothing flashed, nothing pushed, `DECISIONS.md`/`PROJECT_STATUS.md` untouched.
* **Q3–Q6 folded into §0.24.9.** Tach: plan keeps a tach, fallback (tach cut) accepted, no pin contortion — and the finding
  that on the EBB36 Gen2 the **only tach-capable output is FAN2 `PD2` + `PA4`** (vendor sample has no tach on FAN1/`PA5`), so
  "hotend fan tach survives" implies the hotend fan goes to FAN2; **`PA4` must be configured without `^`** (the PB14 lesson;
  the vendor sample uses no `^` on any tach). Transport: USB locked, only-CAN-future rationale recorded, plus the honest
  context (main MCU already runs CAN via the CB1 `gs_usb` adapter; a USB-CAN dongle would be a separate `can1`). Fans: 24 V
  per fan, amps still unmeasured ⇒ checklist item, plus the **reversed FAN0/FAN2 jumper pin-order** hazard. LED: 3-pin plug,
  `PC7` 5 V-buffered / 3.3 V logic — fine.
* **§0.25 verdict: R2 SAFE.** TI SBAS501 explicitly supports a permanently-low `~CS` (p.4 pin table "Connect to DGND if not
  used"; p.9 timing note 2; p.36 §8.5.1 / §8.5.1.1), frames commands by clock count (`complete command` = command byte +
  register bytes), and **self-resynchronises** via the SPI timeout (§8.5.1.6: 14000 × t_MOD normal / 28000 × t_MOD turbo =
  ≈54.7 ms, then "the next SCLK pulse starts a new communication cycle"). p.51 §9.1.6 makes only the CS *GPIO setup* step
  conditional, so POR/RESET/WREG/RREG/START/SYNC/DRDY all behave identically. Benign caveats: DOUT/DRDY is always driven with
  CS low (single slave — true here) and DRDY is always actively driven. Klipper's `ads1220.py` already issues whole commands
  per transfer (`:206-218`) and validates the reset image on every start (`:179-192`), so there is no permanent desync path.
* **`JP2` RESOLVED (was UNKNOWN):** `Jumper:SolderJumper_3_Bridged12` at `(256.54, 181.61)` rot 270 — a 3-pad SPDT selector,
  pads 1+2 factory-bridged. Geometry-resolved nets: **pad 1 = header `~{CS}`/`B6`**, **pad 2 = the ADS1220's `~{CS}`**
  (wire runs toward `U1` at x = 218.44), **pad 3 = GND** (wire to the GND symbol at 194.31). Factory 1–2 = normal SPI;
  **2–3 = ADC `~{CS}` to GND** — the strap-low option is designed into the board. Residual: confirm pad orientation by
  continuity (factory state pads 1–2 ring together, pad 3 isolated and ringing to GND); R2 stands either way.
* Cross-references patched so §0.24 is no longer stale: §0.24.1 schematic bullet, §0.24.4 R2, §0.24.5 CS row + jumpers risk,
  §0.24.8 items 1–2 (R2 = recommended, R3 no longer needed, JP2 closed).
* Deliverable: §0.24.9 + §0.25.1–§0.25.6.

## 2026-12-08 (cont.) — §0.26 loadcell alternatives comparison (ADS1115 / CS1237 / ADS122C04 / Mellow ALPS vs R2)

* Scope: team task `01a25952`. **Read-only research**: the box's installed Klipper tree was read over SSH (`git describe` =
  v0.14.0-7-ge6c3e65f; only `grep`/`awk`/`wc`), plus two TI datasheets and two public ALPS docs. No box writes, no config
  edit, nothing flashed or restarted, nothing pushed; `DECISIONS.md` / `PROJECT_STATUS.md` untouched; `Live Printer/` not
  refreshed (read-only pass, no PASS to record).
* **Verdict: R2 (`mini_ads1220`, JP2 pads 2-3, 4-wire soft SPI) stays primary.** Nothing on the sheet beats native driver +
  already-owned board + a strap the board was designed for (§0.25.5). **Single best fallback = R1 on the same board** (free
  `PA15` by moving the X endstop), not a different ADC. Ladder: R2 > R1 > CS1237 > ADS122C04 > ADS1115 > ALPS.
* **(A) ADS1115 — reject, and the operator's "would need a driver" understates it.** The in-tree `ads1x1x.py` (398 lines)
  does cover the part but publishes it as **pin type `adc` only** (`:206-212`, check at `:208`; `setup_adc_sample`/`_callback`
  at `:382`/`:385`), consumed by thermistors/analog buttons/filament-width sensors (`adc_temperature.py:23`,
  `temperature_mcu.py:32`, `buttons.py:108`, `hall_filament_width_sensor.py:65,69`, `adc_scaled.py:15,55`,
  `tsl1401cl_filament_width_sensor.py:35`, `gcode_button.py:16-20`) — **never** by `[load_cell]`
  (`load_cell.py:534-541` = hx71x/ads1220/cs1237/ads131m0x only; `load_cell_probe.py:673-680` same four). Missing piece is
  also analog: 16-bit, best PGA FSR ±0.256 V (datasheet p.1/3/4/15) ⇒ LSB 7.81 µV ⇒ **≈32 g/count** against our recorded
  243 nV/g (`counts_per_gram: 127.5427`, `printer.cfg:532`), i.e. ~4100x coarser than the ADS1220 today before any amplifier.
* **(B) CS1237 — keep as the #2 board option.** Native (`CS1237_SENSOR_TYPE`, `cs1237.py:124`), 2 pins (`sclk_pin`+`dout_pin`,
  same-MCU, `:30-40`), rates 10/40/640/1280 with default 640 (`:19-28`) — our 330 SPS is not a native rate. 4 free pins − 2
  leaves 2 spare, so it *fixes* the §0.24.4 shortfall; but it replaces the board we own, needs a re-tune, and the **module
  dimensions are UNKNOWN** (one bounded web attempt returned no results page; no retry per task rule; no noise claim made).
* **(C) ADS122C04 — best hardware fit, worst availability.** 24-bit, 2 kSPS, I2C (soft I2C supported, `bus.py:302-327`),
  16 addresses (A0/A1), `DRDY` needs a pull-up to DVDD, separate `RESET`, WQFN 3.0x3.0x0.75 mm / TSSOP. **No Klipper support**
  ⇒ ≈150-220-line new `[load_cell]` module (port of `ads1220.py`'s 229-line structure onto I2C) and, being chip-only with no
  hobby module found, a custom PCB. Price **UNKNOWN** (TI page JS-rendered; operator's "expensive" recorded as unverified).
* **(D) Mellow ALPS — reject; it is an MCU board, not an ADC board.** Mellow FLY-ALPS **v6** = **STM32F072 + ADS131M02**,
  flashed as a standalone Klipper MCU over USB (`autopa/docs/ALPS.md:1,3-5,137`), configured `[mcu alps]` +
  `[load_cell_probe] sensor_type: ads131m02` with `cs_pin: alps:PA15`, `spi_bus: spi1_PB4_PB5_PB3` (`:84-101`) — the ADC sits
  behind its own MCU bit-banging SPI, so the EBB36 can never reach it. `ads131m02` is in-tree (`ads131m0x.py:406-409` →
  `load_cell.py:534-541`) but only *through* that MCU ⇒ a **4th MCU**, colliding with the locked USB transport (Cartographer
  owns the EBB passthrough) or re-opening CAN. Operator's "custom firmware" is directionally wrong — it is a stock menuconfig
  MCU build — while "the cartographer takes up the usb" is exactly right. Springs/price/what cell ships **UNKNOWN**;
  `ALPS-logger` README:203 says Mellow publishes neither sensor, gain nor sensitivity.
* Deliverable: §0.26.1-§0.26.9 (criteria + pin-cost floor, one subsection per option, comparison table, recommendation,
  explicit UNKNOWN list, migration-plan impact).

## 2026-12-08 (cont.) — §0.27 ADS122C04 re-evaluated with the Adafruit 6432 STEMMA QT module

* Scope: team task `01a2596f`. **Docs-only / read-only**: three scripted read passes on the box's klipper tree
  (`grep`/`awk`/`wc`/`ls` only), plus public web fetches (Adafruit product page, learn-guide `/pinouts` + `/downloads`,
  the board's Eagle `.sch` parsed for parts+nets, the MIT CircuitPython driver, TI ADS122C04 datasheet, BTT EBB36 Gen2
  schematic text). No box writes, no config, no flash, no restarts, nothing pushed; `DECISIONS.md` /
  `PROJECT_STATUS.md` untouched; `Live Printer/` not refreshed.
* **Verdict: R2 still wins this migration.** The module objection is closed, the *work* objection is not. C moves up to the
  credible **future / tap-test path** and now ranks above CS1237 on capability.
* Module facts: **$19.95** (1-9), 78 in stock; **25.5 x 17.7 x 4.7 mm, 1.6 g, four mounting holes**; two STEMMA QT (keyed
  JST-SH) + two 0.1" 6-pin headers; ``JP1`` = AIN0-AIN3 + REF_P/REF_N only, ``JP2`` = VCC/GND/SCL/SDA/!DRDY/!RESET;
  R1 10k pack on SCL/SDA to VCC, **R3 10k pull-up on !DRDY**, **R4 10k on !RESET** (⇒ both optional), SJ1/SJ2 address
  jumpers (4 boards; TI silicon allows 16), SJ3 cuts the LED. **STEMMA power pin is VIN 2.5-5 V — no regulator, no 3V3.**
* **Load-cell duty: electrically yes.** The chip IS the bridge part — TI §9.2.3 Figure 79 (p.59-60) documents a 4-wire
  1 kg / 3 mV/V cell at 5 V excitation, gain 128, ratiometric reference, with the standard RF1/RF2 + CDIF1/CCM1/CCM2/CDIF2
  filter ring and the explicit note that AVDD can serve as the reference. **The board has none of that**: AIN/REF nets go
  straight from the chip to JP1; only VCC/AVDD decoupling (C1/C3/C5, FB3/FB4) exists. So cell + excitation + filter are a
  hand-built analog cluster on the gantry, not a plug-in.
* **Wiring math:** EBB P6 = **5V/GND/SCL/SDA** with **10k pull-ups to 3.3 V** (R34/R35) and **470R series + RB521S-30
  clamps to 3.3 V** (R40/R41, D13/D15); **no 3.3 V pin**. Powering the module at 5 V puts its own 10k on 5 V ⇒ idle ~3.6 V
  (clamped), ~140 µA, and V_IH = 0.7·DVDD = 3.5 V (TI p.7) leaves ~0.1 V margin ⇒ **prefer VIN = 3.3 V**; where to tap 3.3 V
  is a bench check (UNKNOWN). GPIO cost **2** (PA6/PA7) — **frees two pins vs R2's 4**; DRDY is a 3rd pin only if wired via
  JP2, RESET a 4th, both optional in a poll-only design (Adafruit's driver reads the status register).
* **CORRECTION to §0.26:** the "~150-220 line new `[load_cell]` module" estimate was too low. All four native families are
  **MCU-side C streamers** (`src/sensor_ads1220.c` 179, `sensor_cs1237.c` 322, `sensor_ads131m0x.c` 258), and MCU-side I2C
  streaming has a template (`src/sensor_lis2dw.c` 281: `i2ccmds.h`, `i2c_dev_read`). Realistic cost ≈**400-500 lines over
  `src/sensor_ads122c04.c` + `klippy/extras/ads122c04.py` + glue, plus an EBB36 firmware rebuild**. The register half is
  free: Adafruit's MIT driver gives RESET/START/RREG/WREG/RDATA, all 4 config registers, mux/gain/rate enums incl.
  **RATE_330SPS** (today's rate is native on this chip), 24-bit sign-extended read, and a polled `data_ready`.
* Mounting: **four holes** beats the `mini_ads1220`'s single hole; **keyed** JST-SH beats the unkeyed 2x6 stack; but total
  wiring is worse because the analog work moves off-board.
* Ladder: **R2 > R1 > ADS122C04/6432 > CS1237 > ADS1115 > ALPS** (C now above B: real module, 4 holes, keyed harness,
  330 SPS identical to today, 2 kSPS headroom, complete register reference; B stays only because it is zero-code).
* Deliverable: §0.27.1-§0.27.8 (module fact table, objection audit, bridge-duty analysis, EBB36 wiring math + driver
  size correction, mounting, verdict/ladder, 7 UNKNOWNs, explicit corrections to §0.26).

## 2026-12-08 (cont.) — §0.28 the operator's KiCad project: definitive `mini_ads1220` pinout, JP2 truth, final R2 harness

* Scope: team task `01a2598a`. **Docs-only and strictly read-only on `C:\Users\udrdr\Downloads\mini_ads1220`** — every file
  was parsed as text by throwaway S-expression parsers in `.tmp/kicad/` (untracked); no KiCad app was launched, nothing in
  that directory was modified, moved or re-saved. No box access, no config, no flash, no restart, nothing pushed;
  `DECISIONS.md` / `PROJECT_STATUS.md` untouched; `Live Printer/` not refreshed.
* Inventory parsed: `plimsoll.kicad_pcb` (pad↔net pairs, pad shapes/coords, silks, courtyards, Edge.Cuts, stackup,
  thickness), `plimsoll.kicad_sch` (symbol pin names + net labels), `jlcpcb/production_files/BOM-plimsoll.csv` +
  `CPL-plimsoll.csv`, `Gerber/` (`GTL/G1/G2/GBL` ⇒ 4 layers, `GML` outline, empty bottom BOM/POS). The `jpg`/`pdf`
  artefacts were **not** used as evidence (no raster reader); `installed.jpg`/`installed2.jpg` are flagged as the human's
  best ground truth on the intended mounting.
* **`J1` fully pinned** (this closes the gap §0.24.1 explicitly left open — "still has to be read off the silkscreen"):
  1 `VBUS` 5 V · 2 `+3V3` (DVDD) · 3 `/B6` (JP2.1) · 4 GND · 5 GND · 6 `/B5` MOSI (U1.16 DIN) · 7 `/D2` **dead end** ·
  8 `/B4` MISO (U1.15 DOUT) · 9 `/D3` **dead end** · 10 `/B3` SCLK (U1.1) · 11 GND · 12 `/C13` `~DRDY` (U1.14). Female
  2 mm socket on **B.Cu** at (29.48, 47.48) rot −90; pad 1 = the only `roundrect` pad + silk step-notch; row A (y 47.48)
  = odd/power, row B (y 45.48) = even/all four SPI+DRDY signals. The bottom-face silk legend `GND C13 / D3 B3 / D2 B4 /
  GND B5 / B6 GND / 5V 3v3` matches the netlist pair-for-pair.
* **Mis-pin hazard map** (5 cases): row swap puts **5 V on `+3V3` = `U1.13 DVDD` ⇒ ADC destroyed** (most likely builder
  error); end-for-end flip puts **5 V on `U1.14 ~DRDY` and 5 V on the EBB DRDY pin ⇒ both destroyed**; column +1 = bus
  dead only; column −1 puts **GND on `+3V3` = across the LDO output ⇒ `U5` destroyed**.
* **`JP2` verified, §0.25's conclusion CONFIRMED pad-for-pad** (pad 1 `/B6` ← `J1.3` only; pad 2 `Net-(JP2-C)` → `U1.2`
  the ADC's `~{CS}` and nothing else; pad 3 GND; footprint `…_Bridged12` = factory 1–2). The **continuity caveat is
  dropped** as a design question (the folder carries the matching JLCPCB production package, so the file is the fabricated
  revision); a 20-second ring-out stays as build insurance. Jumper sits **directly behind `U1`** (bottom side) ⇒ iron, not
  hot air. The rework is **non-destructive in every failure mode** (2–3 plus the old 1–2 still gives `~CS` = GND; the only
  bad outcome is "no change").
* **`J3` = JST PH 4-pin vertical**, pads 1–4 = `E+` = **`+3.3VADC` (3.3 V excitation!)**, `E−` = GND, `S−` → R8 100 Ω →
  U1.10 AIN1, `S+` → R7 100 Ω → U1.11 AIN0/REFP1; pad 1 = roundrect marker; **`S−` precedes `S+`** (polarity trap).
  Front end fitted = R7/R8 100 Ω + **C7 100 nF differential** across AIN0/AIN1; **C1/C2 DNP** (no common-mode caps);
  REFP0 = excitation / REFN0 = GND (hardware is ratiometric) but the driver keeps `vref: internal`; CLK = GND.
  **Zero ESD/TVS on the board.**
* **BLOCKING FINDING — the board needs TWO rails.** `+3V3` = {`J1.2`, `U1.13` DVDD, `C9.1`} and nothing links it to the
  LDO's `+3.3VADC`; 5 V alone powers AVDD and leaves DVDD dead. The EBB36 Gen2 has **no 3.3 V connector pin** ⇒ **MOD-1:
  one 30 AWG wire `U5` pin 5 (36.13, 40.615) → `J1` pin 2 (29.48, 45.48)**, 8.2 mm, fallback `J3` pin 1. Module becomes
  single-supply 5 V; `J1.2` then left unconnected; module must not be re-stacked on a Plimsoll host without removing it.
* **Board physical:** 15.12 × 29.15 overall, main body 15.12 × 20.36, tongue 13.43 × 6.35, concave R≈1.22 mm left-edge
  relief at y 40.36–42.80 (purpose UNKNOWN); **1.6 mm, 4 layers** (F/In1/In2/B, 0.1 mm prepregs); **one** NPTH 3.2 mm M3
  hole at (36.6, 31.84) — 4.6 mm from the right edge, 5.1 mm from the nearest part — so an M3 head clears; all 12 SMD parts
  on **top**, `J1` + `JP2` on **bottom**, `J3` on **top** ⇒ harness plugs from below, cell cable from above, rework before
  mounting; heights **UNKNOWN** (model links only). Recommendation: bracket with a 2×6 male header + an M3 at `H1`
  (17.2 mm apart) = two-point mount, replacing §0.24.5's "free-hanging pouch".
* **Final R2 harness table written for the runbook:** 7 conductors — 5 V `J1.1`, GND `J1.4`, SCLK `PA7`(P6 SCL)→`J1.10`,
  MOSI `PA6`(P6 SDA)→`J1.6`, MISO `PB5`(probe)→`J1.8`, DRDY `PD0`(filament)→`J1.12`, phantom `cs_pin: extruder_mcu:PA2`
  (onboard LED), optional 2nd GND `J1.11`, plus MOD-1 on-board — with wire colours and the exact `[load_cell plimsoll]`
  block, plus a continuity-ring build check and a current-limited first power-up.
* **Corrections forced on earlier records:** **C-1** board needs 5 V **and** 3.3 V (amends §0.24.1, §0.24.5, §0.26 power
  rows); **C-2** `D2`/`D3` are MCU net labels, **not** ESD diodes — the board has no diodes at all (amends §0.24.1);
  **C-3** the 10 µF is on the analog rail and `C6` 1 µF is the VBUS bulk cap, `C7` is the differential filter (amends
  §0.24.1); **C-4** excitation is 3.3 V; **C-5** the mechanical facts (single hole, 4-layer, tongue, bottom-side harness,
  female socket); **C-6** cosmetic silk (`CDS1220 Mini`, `Loadd Cell`, no JP2 numbers).
* Deliverable: §0.28.0-§0.28.7 (`J1` table + layout + hazard map, JP2 verification + bench procedure, `J3`/front end,
  board physical, **FINAL R2 HARNESS TABLE** + MOD-1 + config block, surprise/correction table, 7 UNKNOWNs), plus a
  §0.28.5 cross-reference block to `D-20261208s` flagging that the table's `PD0` row is a **contested** pin in the MMU era
  (filament sensor mandatory on the EBB36, `PA15`/`PC7` untouchable ⇒ zero MMU-era headroom): this window's table stands, the
  pin-budget/pad-hunt/escape-hatch work belongs to **§0.29** (task `01a25993`), and §0.28 contributes the hard fact that the
  *board* cannot shrink the four-wire requirement — only the driver/transport can.

---

## §0.29 — MMU-ready toolhead pin budget: load-cell-as-filament-sensor verdict + exhaustive EBB36 Gen2 pad hunt

*Task `01a25993` (requirement ids §0.29.1-§0.29.6). Read-only: docs + schematic + Klipper source. **No box access, no config
edit, no flash, no probe move.** Written into `.ai/handoffs/030-coding-orchestrator.md` §0.29 (appended after §0.28.7), with
§0.28.8 added for `D-20261208u`. **⚠ §0.29.2's "EMPTY" and §0.29.3's "only route = C04/6432" are WITHDRAWN by §0.29.6
(`PB8` survives) — read this block top-to-bottom including §0.29.6 before quoting any conclusion from it.***

*Test/verification commands used (all local, all recorded in `.tmp/ebb36/`): `py -3 s29j.py` (page/word census), `s29l.py`
(region word dumps with coordinates), `s29n.py`/`s29p.py` (vector segment dumps + union-find net tracing), `s29q.py` (label
bbox → wire y anchoring), plus two `Invoke-WebRequest` fetches of Klipper master (`buttons.py`, `filament_switch_sensor.py`).*

* Scope held to the lead's consolidated instruction: R2 **locked** for this window (`D-20261208r`), so the deliverable is
  **documentation of consequences**, not a reopened decision. Three operator constraints in force throughout: (a) the
  toolhead filament sensor **must** land on the EBB36 — no second wire to the lowrider unit; (b) **`PA15` untouchable**
  (X endstop) ; (c) **`PC7` untouchable** (RGB) ; plus the earlier preference to keep a hotend **tach** if possible.

* **§0.29.1 — "can the load cell be the filament sensor?" ⇒ NO for the MMU sense.** Facilities table with line-accurate
  citations: force→counts streamer `load_cell.py:43` `add_client` / `:395` `add_mux_endpoint("load_cell/dump_force")` ;
  `LOAD_CELL_TARE` `:86`, `LOAD_CELL_CALIBRATE` `:94`, `LOAD_CELL_READ` `:98`, `LOAD_CELL_DIAGNOSTIC` `:110` ;
  MCU-side analog trigger `load_cell_probe.py:357-358` `set_trigger("abs_ge", …)` with `trigger_analog` imported `:15` ;
  `trigger_force` / `force_safety_limit` (2000 g default) `:268-271` ; `ProbeCommandHelper` `:693` ; `LOAD_CELL_TEST_TAP`
  `:632-637`. **Neither `load_cell.py` nor `load_cell_probe.py` mentions `pressure` or `advance`** ⇒ **there is no in-tree
  load-cell pressure-advance auto-tune path** — the only in-tree consumers are loading and probing. Verdict table: presence
  = **NO** (no force when there is no filament; **no load-cell entry point in `filament_switch_sensor`/`filament_motion_sensor`**);
  mid-print runout = **NO as a discrete event**, at best a force-collapse signature indistinguishable from air-printing /
  under-extrusion; jam/over-force = **yes-ish but out-of-tree** (a bespoke client on `dump_force`); PA-from-force = **NO**.
  The physical arrangement cannot rescue it: the cell senses its own beam, the filament path is not routed over it (the live
  config itself calls it a "bed load cell", §0.23.1). **Recorded for the record: the lead's relayed claim ("the load cell can
  itself serve as a filament sensor") is wrong for the MMU sense.**

* **§0.29.2 — the exhaustive EBB36 Gen2 pad hunt, result EMPTY.** Method: `sch36.pdf` p1 word-coordinate adjacency for
  pin↔net, then a **single-occurrence test** per candidate token (`PC13`, `PC14`, `PC15`, `PA1`, `PA9`, `PA10`, `PB0`, `PB7`,
  `PB9`, `PB15` occur **exactly once, as the symbol pin name** ⇒ no net, no pad, no via) and `TP*`/`TEST`/`SWDIO`/`SWCLK`
  occur **zero times** ⇒ **no test pads and no SWD header exist on this board**. Full accessible-pin table (function, net,
  connector, state under the migration) plus the per-candidate verdicts the lead asked for: **`PA2`/`RLED`** fine as GPIO but
  **already spent** as the phantom load-cell `cs_pin`; **`2DW_CS PB1` / `2DW_CLK PB2` / `2DW_MISO PB11` / `2DW_MOSI PB10`
  (LIS2DW12 `U12`)** = **no electrical contention** (`R59` 10 k pull-up on CS de-selects the chip when no `[lis2dw]`/
  `[adxl345]` section exists, `R58`/`R60`/`R61` 20.5 k on the rest) **but mechanically unreachable** (they terminate on the
  LGA and the LQFP48 leads only) ⇒ NO for a runbook; **BOOT0/`PA14`** = **HARD NO** (sampled at reset ⇒ a switch holding it
  high boots the ROM bootloader on a board you then cannot talk to; also the recovery entry point); **`/NRST`** NO; **`PA4`**
  (FAN2 tach) = **last resort only**; **`PA0`** = motor-driver NTC divider, not broken out; **`PA13`** = no SWD header;
  unconnected LQFP48-lead set = bare leads. Bonus runbook note: `PA2` drives `R23` 1.5 k + `D11` **directly**, so the red run
  LED will look **dim/off while the load cell streams** (soft SPI toggles CS above flicker fusion) — cosmetic, not a fault.

* **§0.29.3 — consequence table under the three hard constraints** (rows R2 / R2+CS1237 / C04-6432 / R1 × pin consumption,
  free pins afterwards, re-tune cost, code cost, risk). Headline: **R2 ⇒ zero headroom — only `PA4`/tach remains and it is
  last-resort**; R2+CS1237 frees `PD0`+`PA7` but the operator already demoted it (`D-20261208r`); **the `ADS122C04`/Adafruit
  6432 I²C path is the only no-sacrifice MMU-era route** (`PA6`/`PA7` only ⇒ returns `PD0`, the board's own protected filament
  input, *and* `PB5`), at the price of a new driver (**≈400-500 lines C+Python + a firmware rebuild**) ; R1 is **forbidden**
  (`PA15` = endstop). Recommendation framed as documentation: **R2 stands for this window**, C04/6432 is the MMU-era plan,
  `PA4` is the fallback. Included the cost note the operator must see: **adopting R2 now means re-wiring the ADC legs later**
  (`PD0` DRDY + `PB5` MISO become the switch and a spare; the other two become I²C) — a toolhead re-wire plus a driver, not a
  config edit, but **not** a reason to change this window. And the direct answer: **"Does the runbook change before the
  operator's GO? — NO"** (R2 harness = §0.28.5 verbatim; only §0.28's MOD-1 strap and the `PA2`-LED note are added).

* **§0.29.4 — does MOD-1 change the §0.26/§0.27 framing? No ranking change, one factual amendment.** §0.26's "`mini_ads1220`
  needs no rework" must be read as **"needs one strap wire (MOD-1)"**, because `DVDD` is a separate 3.3 V input the EBB36
  cannot feed (§0.28.6 C-1); R2 is therefore a **one-wire** build, still far cheaper than C04/6432/CS1237/ALPS. §0.27's
  6432 analysis is untouched (it was about that board's own rails/pull-ups). And §0.26's driver-cost objection is
  **reinforced**: the driver is exactly what buys back the two pins ⇒ **the driver cost is the price of an MMU-ready toolhead.**

* **§0.29.5 — residual UNKNOWNs:** whether the cell is physically on the nozzle beam or under the bed (does not change any
  verdict); the `U12` pin-repurposing plan is untested (and ruled out anyway); whether the lowrider/Pico-MMU stack can consume
  a **toolhead-MCU-hosted** `filament_switch_sensor` at all (its software side was not fetched); `PA9`/`PA10` show no label
  (treated as NO); R2's own bring-up risks unchanged from §0.28.7.

* **§0.29.6 — CORRECTION after the lead's `01a259a4` pivot: `PB8` SURVIVES ⇒ `D-20261208s`'s "zero headroom" is
  WITHDRAWN.** The §0.29.2/§0.29.3 verdicts were right that there is **no spare bare pad**, and wrong in their last step:
  they treated the **probe port as occupied**, when in this build the probe is the **Cartographer (its own USB MCU)**. Re-read
  the probe sub-circuit off `sch36.pdf` p1 (index 1) with **real vector wire connectivity** (`page.get_drawings()`, union-find
  over segment endpoints, crossings not joined) **plus label anchoring** (a local label's text box `y1` lands exactly on its
  wire — validated on `P5`'s `24VIN`/`VPROBE`/`5V` = 2.72 pt above their wires, and on `P4`'s `SERVOS` = 217.90 and `PROBE` =
  232.28, both exactly `P4` pin-wire y values). Result: **`P4` = 5-pin probe port, 1 = `PROBE` (signal), 2 = GND, 3 = `SERVOS`
  (`PB5`, direct MCU, no protection — `bttwiki.txt:429`), 4 = `VPROBE` (jumper rail), 5 = GND**; `P4.1` → **`R8` 4.7 kΩ**
  pull-up to `VPROBE` → **`R10` 1 kΩ** → **`E2` `EL357N(B)(TA)-G`** LED; collector pulled to **3.3 V by `R9` 10 kΩ** → **`R11`
  100 Ω** → `PROBE_OUT` → **`PB8`**, with **`C57` 22 nF** to GND (≈2.2 µs edge, ≈220 µs rise). `P5` = 3-pin jumper
  **[1]=5 V, [2]=`VPROBE`, [3]=`24VIN`** ⇒ **5 V is available on the same connector**; jumper **OUT** = LED never conducts ⇒
  **`PB8` stuck HIGH = permanent "filament present"** (silent failure, now a runbook pre-flight check); 2-3 = 24 V on the
  sensor's VCC = destructive. Polarity derived from the circuit and grounded in Klipper source fetched this session
  (`buttons.py:76` `button ^= self.invert`; `filament_switch_sensor.py` `note_filament_present(state)` ⇒ detected = logical 1):
  **sink-to-GND = present = `PB8` 1 ⇒ `switch_pin: <mcu>:PB8`, NO `!`** — this port is the *inverse* of a bare switch input, so
  **BTT's own `^!EBB:PB8` BLTouch recipe (`s36.txt`) must not be copied** (a BLTouch asserts HIGH on trigger; copying it reports
  runout when filament is present). PNP/sourcing sensors **cannot work**; `filament_motion_sensor` is **not** usable through
  the RC. Superseding consequence table: **R2 = MMU-ready** (RGB `PC7`, tach `PA4`, X endstop `PA15` all intact; exactly one
  protected input left), **C04/6432 demoted from "only no-sacrifice route" to optional luxury** (it would add `PD0` back as a
  *second* input), and **`D-20261208p`/`D-20261208s` resolve at zero hardware cost**. §0.29.2's "EMPTY" line and §0.29.3's
  recommendation are left standing as the record and marked **SUPERSEDED/WITHDRAWN** inline, as is the §0.28.5 blockquote's
  "zero MMU-era headroom" sentence.

* **§0.28.8 — mounting consequence of `D-20261208u` (M3 standoff only).** The declined two-point bracket's risk is **not**
  retired: one standoff fixes translation, not rotation, and the load path is now the **12-pin socket tongue carrying a
  friction-retained plug**. Four no-redesign mitigations recorded (harness strain relief within ~3 cm of the plug; RTV/gel or a
  plug keeper for retention; an adhesive pad or keying washer for a friction second point; mount flat-side-down with the tongue
  parallel to the harness exit), plus what to watch at first power (socket creep, `data_ready` timeouts, noise-floor drift
  after a print). **New non-negotiable surfaced from `bttwiki.txt:441-443`:** every mounting hole is tied to ground through
  **100 kΩ**, and BTT requires **conductive mounting** for the motor-ESD bleed to work ⇒ **metal standoff + metal screw on a
  chassis-grounded surface**, or the ring-terminal wire fallback; a nylon standoff silently disables it.

* **No code, no firmware, no config, no pin changed.** This block closes task `01a25993` as **documentation + citations only**.

---

## §0.30 — CAN-mode pivot: live pull, re-pin card, prepared config pack (task `01a272d5`)

**Agent:** Coding (deepseek-v4.1-flash) · **Order:** `01a272d5-2a11-7c11-80c1-0c44aabd7d19` · **Date:** 2026-12-13
(host clock read `2026-12-14T04:39Z`) · **Requirement ids:** none in `.ai/SOFTWARE_SPEC.md` (documentation/config-
preparation task). Operator pivot **`D-20261208z`**. **Nothing pushed; nothing uploaded or applied to the CB1; the CB1
was accessed read-only. The EBB42 (chamber, `7e6b0e05d61f`) is untouched and its code stays local.**

### Summary

The EBB36 Gen2 is live on CAN as `cd2e6e579199`, so the migration runbook's USB-mode Phase 1 premise is dead. I pulled
the live state read-only, settled what `can0` actually *is*, wrote the operator's wiring card, generated the config pack
mechanically from the byte-exact live file, and amended the runbook with a dated supersession section plus the future
V4-to-CAN flash card. **All four files are documentation/config drafts; no boot, no flash, no restart happened.**

### Requirement coverage

| Deliverable (order text) | What was produced | Path | Verification |
|---|---|---|---|
| (1) read-only live pull + record, raw pulls under `pull-<ts>/` | 7 survey pulls, one full capture, the four configs as sha256-verified byte-exact copies, and `can-evidence.md` as the index | `.ai/runbooks/ebb36-can-config/pull-20261213-213529/` | `sha256sum` on the box vs locally recomputed: `6263e5de…`/18456 B, `22b052eb…`/4282 B, `fa8e0c47…`/3719 B, `d6f70567…`/8616 B — **all match**, no drift |
| (2) re-pin map card, CAN-flavoured, operator-runnable | six pre-power checks, per-function table (H36 → EBB36 pin + the exact config line), connector map, jumper hazards, load-cell R2 (transport-independent), `P7` unused, `PB8` reservation, "what got better" | `.ai/runbooks/ebb36-can-repin-map.md` | every pin cross-checked against the live `printer.cfg` key lines and §0.23/0.24/0.28/0.29 |
| (3) prepared config pack + diff + apply instructions | `printer.cfg.proposed` (12 anchored replacements, each asserted once), `.diff`, `cartographer.cfg.proposed` + `.diff` (single commented sanctioned edit), `APPLY.md` with two upload sequences, rollback, `cfg_check` story | `.ai/runbooks/ebb36-can-config/` | `.tmp/make_proposed.py` refuses on any non-unique anchor; `.tmp/verify_proposed.py` (configparser) shows **60→59 sections** and **exactly the 13 intended option values** changed; `SAVE_CONFIG` block verified **identical** to live; active-line scan for surviving H36 pins = **none** |
| (4) runbook amendment + V4-to-CAN flash card | dated "Phase 1 SUPERSEDED" banner, §10.1 supersession table, §10.2 three inline errata, §10.3 flash card, §10.4 gate changes, §10.5 artifact index | `.ai/runbooks/ebb36-gen2-migration-window.md` | inline errata placed at the three disputed claims (§5.1 transport, §5.2 `board_pins` row, §9 CAN lock) |

### The two findings that change how the lead should read the order

*(Neither contradicts `D-20261209a` — "both EBB boards on the mainboard CAN terminals" is exactly what the evidence
shows; the only correction is that there is no separate USB-CAN adapter box to retire, the mainboard itself is the
bridge. Ferrule sizing is folded into the map card's §1.1 as an honest **UNKNOWN**.)*

1. **`can0` is provided by the printer's own STM32H743 mainboard** (`1d50:606f`, `Product: stm32h743xx`,
   `Manufacturer: Klipper`), on a **12 Mbit/s USB 1.1** link — **not** a CB1 built-in CAN controller and **not** an
   external dongle. And the same H743 is **also** a live CAN node (`[mcu]`, `canbus_uuid 570424c137dd`, unchanged since
   2026-07-24): `CANBUS_BRIDGE=1` is declared by the bridge firmware (`src/generic/usb_canbus.c:21`) and read by
   `klippy/mcu.py:724` only to decide *how to restart it*. **Never power-cycle or re-flash the mainboard to "fix CAN".**
2. **klippy is in `error` today for a reason that has nothing to do with CAN:** `mcu 'scanner': Unable to connect` on the
   dead USB by-id path `…4F0028001850303655333520-if00` (18 open failures). `[mcu]` loads fine over CAN;
   `extruder_mcu` is never attempted because its section follows `scanner`. **So the pack cannot be validated by a boot
   until the V4's transport is settled** — which is why `APPLY.md` gives two legal sequences (keep the V4 on USB ⇒ no
   V4 CAN flash needed; or flash the V4 first, then upload both files together).

### One correction to the order (implemented, flagged)

The order said to **delete the `[board_pins]` H36 block**. That instruction came from my own 2026-12-08 runbook and it is
**wrong**: `[board_pins]` has no `mcu:` key, so it binds to the **mainboard**, and `[display]` +
`[neopixel Screen_Colour]` bind its `EXP1_3/EXP1_4/EXP1_5/EXP1_6/EXP2_1/EXP2_3/EXP2_5` aliases. Deleting it kills the
screen at parse time. The pack **keeps the block** with an explanatory comment; the errata is recorded in the runbook
§5.2 row, in `APPLY.md` §5 and in handoff §0.30.4.

### Tests run (there is no test suite for docs; these are the executable checks)

| Command | Result |
|---|---|
| `py .tmp/make_proposed.py` | 12/12 anchored edits applied exactly once; proposed file **21 277 B**, sha256 `4e3ec67d…`; active-line scan for the 12 retired H36 pins = **none** |
| `py .tmp/verify_proposed.py` | independent `configparser` check: 60 live sections → 59 (only `[load_cell plimsoll]` gone); **exactly 13 option values changed**, every one of them intended; nothing else differs |
| `py .tmp/split_cfg.py` | four configs extracted from the raw capture and sha256-compared to the live values → all **MATCH** |
| `py .tmp/make_carto_proposed.py` | 1/1 edit; `SAVE_CONFIG` lines live=…, proposed=…, **identical = True**; `model_fw_version` preserved = True |
| `py tools/scripts/printer_ssh.py --script …` ×7 | read-only pulls, all returned |
| `git diff --stat` + commit | local commit only, no push |

### Residual risk

* **Nothing was executed on hardware.** The pack's parse state is unproven: klippy is in `error` on the scanner, and
  `cfg_check` is parse-by-restart on this host. The window must snapshot before applying.
* `sense_resistor: 0.110` and driver-NTC `sensor_type: Generic 3950` are **carried over as UNKNOWN placeholders** and
  flagged in-file; both need a physical check before the first move.
* `canbus_stats mcu` (the historical no-ACK-partner storm) is **unmeasured** — it needs a live klippy. Host counters are
  zero; no improvement claim is made.
* Sequence A depends on the V4's USB by-id path still existing; if the operator has already unplugged it, only
  Sequence B applies.
* Two pre-existing warts (duplicate `[filament_switch_sensor]` section, stale `[adxl345]` bisect comments) are named and
  deliberately **not** fixed — no requirement id covers them.

### Addendum (operator follow-ups, folded in — no restart of the order)

| Point | Action | Evidence / result |
|---|---|---|
| "the CB1 built-in adapter's `can0` bus" | reconciled in the map card §1.1 and `can-evidence.md` §9.1 | `live-survey-8-canifaces.txt`: **`can0` is the only CAN interface** (`ip -br link show type can`); no other `can*` netdev; only `gs_usb`/`can_dev`/`can_raw`/`can` modules; sysfs `/sys/devices/platform/soc/5101400.usb/usb8/8-1/8-1:1.0`, `clock 48000000`. So "the CB1's can0" **is** the bus the H743 lives on — one interface, mainboard bridge. Map card now names the **mainboard CAN pair as the connection point** |
| EBB42 on the bus unconfigured | documented as **benign** (§1.1) | Klipper CAN is request/response; nobody polls it, it consumes no bandwidth; and `bus-errors/error-warn/error-pass/bus-off = 0/0/0/0` is positive proof its bitrate matches — a wrong-speed node would be spraying error frames |
| termination now that `can0` carries **three** nodes | §1.1 rewritten around the 3-node case | 120 Ω at the two electrical ends (mainboard + far board), **OFF on the middle board**, stubs short; power-off meter check ~60 Ω good / ~40 Ω third terminator / ~120 Ω only one |
| HE0 screw terminals, operator refuses bare stranded wire | new map-card **§1.2**, checklist item 5, runbook §4 row, UNKNOWN table | BTT `bttwiki.txt`: "drop-down, pressure plate type screw terminals. **Please do not use wires with soldered ends** … if the solder creeps with time." ⇒ **ferrules are correct, pre-tinning is the real hazard** — the opposite of a "solid wire only" note |
| HE0 part number / pitch / wire range | **UNKNOWN, stated as such; no part number invented** | the wiki has no spec table and the schematic's text layer names only the XT30 (`AMASS__2+2PIN_5R0`), the JST-XH steppers and the jumpers ⇒ measure the pitch with calipers, match the sleeve to the cage |
| recommended ferrule | given **by conductor**, since the conductor is the known quantity | 18 AWG ≈0.82–1.0 mm² → **AI 1.0-6**; 16 AWG ≈1.31 mm² → **AI 1.5-6** (‑8 only if the cage is deeper), with an explicit "check the ≈3.0 mm sleeve enters the cage" caveat; plus die/pin-length/insulated-only/one-wire-per-pole/tug-test-after-first-heat-cycle rules |

No config or proposed-file byte changed in the addendum — the pack's `printer.cfg.proposed` (12 edits, sha `4e3ec67d…`)
and the verifier results stand exactly as recorded above.

### Termination — H-A: mainboard-internal, insertion-switched terminator (`D-20261209f`, docs-only)

The one reading the earlier model could not explain is now explained, and the card no longer calls it unreconciled.
**H-A (operator's model, lead-endorsed):** the OBH432 exposes **no user-facing** terminator, but presents **120 Ω
across the CAN net while the heater plug is EMPTY** and removes it when the plug is **OCCUPIED**. All four readings
pass — (1) both EBBs + both jumpers + plug occupied ⇒ 120‖120 = **60 Ω**; (2) one jumper out ⇒ **120 Ω** with both
nodes still enumerated; (3)/(4) only EBB36 wired + jumper, plug empty ⇒ internal ON ⇒ **60 Ω**. **No model other than
a hidden plug-toggled third 120 Ω explains {60, 120, 60}**; the four earlier "probe artefact" guesses are withdrawn.

Kept in the card: a **falsifiable two-test matrix** (~10 s each, power off) — T1 both boards on the bus with **both**
EBB jumpers **out** and the heater plug **occupied** → **∞ confirms**, **~120 falsifies** (then probe the plug jaws);
T2 EBB42 unplugged with EBB36's jumper out → **~120 confirms**, **∞ keeps it unknown**. **As-built stays correct under
either model**, so nothing changes on the machine; the durable consequence is **future port usage** — the heater
plug's termination behaviour is load-bearing for the chamber-heater/MMU era (occupying it may drop the mainboard's
terminator: harmless with EBB42's own 120 Ω fitted, not harmless if someone later removes it believing the mainboard
carries it). New UNKNOWN row: whether the internal circuit is on **only the heater jack** or both (no Sovol mainboard
schematic) — if only the heater jack, our case relies on EBB42 doing end-1 duty, as the card already says.
**Config pack untouched** (still 12 edits / sha `4e3ec67d…`).

### Load cell: Adafruit 6432 (ADS122C04, I²C) replaces the Plimsoll (`D-20261209h`, `D-20261209i`, order `01a2731c`, docs-only)

The board decision changed the *shape* of the load-cell work, not its status: still parked, still blocked, but now
blocked on a **driver that does not exist** rather than on a strap and a fifth pin.

| Requirement | What changed | Where |
|---|---|---|
| `01a2731c` (1) runbook revision | Phases 2 and 3, the §4.1 wiring row, the §5.2 `[load_cell plimsoll]` row, §5.3, **Gate 3**, §7.1/§7.2, §8 rows 1–2 and new rows 10–13, the §9 "no C04 migration" bullet (**reversed**), Appendix A row 3 + legend, §10.4 and §10.5 — every Plimsoll-specific block now carries a **⚠ RETIRED BY `D-20261209h`** banner and stays **verbatim as history**; **new §11** carries the C04 plan (11.1 retired/survives table, 11.2.0 driver gate, 11.2.1 power card, 11.2.2 the four wires, 11.2.3 Fig 79 cluster, 11.2.4 cell/excitation + ratiometric, 11.2.5 mount, 11.2.6 rebuild + `flash_can.py -u cd2e6e579199` + command-count discipline, 11.2.7 config, 11.3 the C04 gate, 11.4 risks, 11.5 non-claims) | `.ai/runbooks/ebb36-gen2-migration-window.md` |
| `01a2731c` (2) pin card | revision banner; §2 load-cell and MMU rows; §3 `P4`/`P6`/`PA2`/`PB5`/`PD0`; **§4 rewritten** — 4.1 C04 wiring, 4.2 what is still ours, 4.3 the retired R2 table verbatim, 4.4 the 5 V-vs-3.3 V power card; §5 three explicit **FREE** rows; §6 freed-pin note; §7 six new UNKNOWN rows | `.ai/runbooks/ebb36-can-repin-map.md` |
| `01a2731c` (3) draft config | new `loadcell-c04.cfg.draft` (170 lines): DO-NOT-APPLY banner, `[load_cell c04]` with `sensor_type: ads122c04`, `i2c_mcu: extruder_mcu`, `i2c_software_scl_pin: PA7`, `i2c_software_sda_pin: PA6`, `i2c_address: 64`, `i2c_speed: 100000`, `gain: 128`, `sample_rate: 330`, `vref: internal` (+ ratiometric variant), placeholder calibration, optional `data_ready_pin: PD0`; plus the driver contract, the plimsoll→C04 mapping table (incl. "`spi_speed` has no analog"), the live-path procedure and the wiring assumptions | `.ai/runbooks/ebb36-can-config/loadcell-c04.cfg.draft` |
| `01a2731c` (4) driver build plan | **§0.31**: gate chain G1–G5, why it is not a config edit, the two register-map sources (TI **SBAS780** + Adafruit's MIT driver) with a "no memory-transcribed constants" rule, file-by-file (`src/sensor_ads122c04.c` ← `sensor_lis2dw.c` I²C plumbing + `sensor_ads1220.c` queue; `klippy/extras/ads122c04.py` ← `bus.MCU_I2C_from_config`; one `load_cell.py:534-541` dict line; Kconfig/Makefile/protocol glue marked **verify, don't assume**), poll-only vs DRDY, the config contract, build/flash/verify on the G0B1-in-CAN target, the 8-step pre-gantry test plan, a 10-row risk table and an explicit non-decision list | `.ai/handoffs/030-coding-orchestrator.md` |
| `01a2731c` (5) memory | both load-cell memories carry a **SUPERSEDED / UPGRADED** banner (Plimsoll + ranked ladder = history) and `MEMORY.md`'s two index lines lead with the new board + freed pins | agent memory dir |

**Frozen pack proven untouched:** `verify_proposed.py` re-run after all edits — same 60→59 sections, same 13 intended
option values; `printer.cfg.proposed` sha256 **`4e3ec67d…`** unchanged; `cartographer.cfg.proposed` and `tools/` show
**no git modification**.

**Corrections made during the pass** (each one an over-claim I caught before committing): the ~0.1 V `V_IH` margin is
the **ADC's** (`0.7 × DVDD` at `DVDD` = 5 V) because the 6432's own 10 kΩ pull-ups go to `VIN`, **not** a G0B1
threshold; the driver size is the **corrected** ≈400–500 lines (§0.27.4), not 200–300 C plus 150–200 Py; `REF_P`/`REF_N`
are **available** on `JP1` (so the ratiometric option is not an unknown); and the 6432's dimensions are **known**
(25.5 × 17.7 × 4.7 mm, 1.6 g, four holes) — only the hole **pitch** is unmeasured.

**Tests Run:** `py .ai/runbooks/ebb36-can-config/tools/verify_proposed.py` → exit 0, `live sections: 60 proposed: 59`,
`only live: ['load_cell plimsoll']`, `option-level changes: 13`; `printer.cfg.proposed` sha256
`4E3EC67D…C7C1B67F` **unchanged**; `git status --porcelain --untracked-files=no` → exactly the five intended paths.
**Commit:** `f6a3991` (local, **not pushed**).

**Residual risk:** the whole C04 section is a plan — no module, no datasheet transcription, no compile. `D-20261209i`'s
search may rewrite the file/option names in §0.31.3/§0.31.5 (two documents, not the decision).

### Search-first gate (`D-20261209i`, order `01a27324`) — verdict `NOTHING-EXIST-CONFIRMED`

Read-only research; the only repo write is handoff **§0.32**. No driver exists to adopt, so §0.31 stands **as a build
plan** and has been bannered conditional on that verdict.

| Requirement | What was done | Where |
|---|---|---|
| `01a27324` (1) mainline | issues **and** PRs searched (`ads122c04`, `122c04`, `i2c load cell`, `ads1220 i2c`) — **0** C04 hits; master `klippy/extras` has **no `ads122c04.py`**, `src` has **no `sensor_ads122c04.c`**; master `load_cell.py` (**544 lines**) still registers exactly **four** families (imports `:7-10`, `sensors.update` `:536-539`); newest registry commit **2026-09-19 `8cdfdd98c0` = CS1237 (#7370)** ⇒ **nothing newer than our `v0.14.0-7` adds a family** | handoff §0.32.2 rows 1-2, 4-6, 10-13 |
| `01a27324` (2) forks | `mulcmu/klipper` (Plimsoll author) and `garethky/klipper@load-cell-probe-community-testing` checked **at file level** → `ads1220`/`ads1x1x` only; Sourcegraph `fork:yes`: `sensor_ads122c04` **0**, `ads122c04 repo:klipper` **0**, `ads122c04 file:\.py$` 11 hits all in a parts-database repo; named forks `Artillure`/`Pedrozc1993`/`diacakra`/`mindclaws` **404**, `Roguard` 0 public repos | §0.32.2 rows 14-20 |
| `01a27324` (3) adjacent chips | no as-is candidate: C04 is I²C, the in-tree ADS1220 is **SPI** (`ads1220.py:76`), and the only I²C ADC (`ads1x1x.py`, 398 lines, `:195`) is an `adc`-pin provider, not a `BulkSensorAdc` streamer. Register-map sources exist and are **MIT** (permissive → GPLv3 OK) | §0.32.3 |
| `01a27324` (4) if-hit analysis | not applicable — no hit; the ADAPT-CLOSE-RELATIVE analysis is recorded against the *building blocks* instead, with the licensing check | §0.32.3 |
| `01a27324` (5) negative + shape | verdict stated with the 22-surface ledger, the method limitation (GitHub code-search API 401 → Sourcegraph `fork:yes` + repo trees), and the approved shape: **new fork of mainline Klipper, upstreamable, operator submits any PR himself** | §0.32.2, §0.32.4 |

**Tests Run:** no code changed; the commands were `Invoke-RestMethod` / `Invoke-WebRequest` against
`api.github.com`, `raw.githubusercontent.com`, `sourcegraph.com`, `klipper.discourse.group` (all read-only), plus
`Select-String` on the fetched upstream files. Raw upstream copies cached in `.tmp/` (never staged).

**Residual risk:** Sourcegraph does not index every fork, so an unindexed/private fork could still hold a driver; §0.32.4
carries the 10-minute re-check (rows 1-2, 6, 13, 14, 17) to run immediately before the driver work starts.

### ADS122C04 external-driver adoption review (`D-20261209l`, order `01a2879d`) — 2026-12-17

Read-only examination of `0dysseusRex/klipper-ADS122C04` branch `feature/ads122c04-driver` @ `b277340` (scratch clone
`.tmp/ads122c04-driver`, never staged) + local docs alignment. No CB1/printer access, no flash, no push; the verified
pack is untouched (`verify_proposed.py` exit `0`, `printer.cfg.proposed` sha256
`4E3EC67DACDBCF50A8344C6553C8A22D3D1BA4B6C1E82CAEB077B14CC7C1B67F`).

| Requirement | What changed | Where |
|---|---|---|
| `01a2879d` (Part 1 — examine repo/branch) | Full Klipper fork, not a patch repo; 2 driver commits (`ce07de4`, `78b0257`) + merge of upstream `9ef7a5b`; base `c9559fa0` = `v0.14.0`; **config surface** realised from the code: options live in `[load_cell]` (no `[ads122c04]` section), `sensor_type: ads122c04`, `data_ready_pin` **required** (3-pin), `i2c_mcu`/`i2c_address`/`i2c_speed`/`i2c_software_*_pin`, `gain`, `sample_rate` (330 valid), `vref` choice not float, `input_mux`, `pga_bypass`, `burnout_current_sources`, `use_internal_temp`, `conversion_mode` (inert), `idac_*`; pins must be `extruder_mcu:…` | handoff 030 §0.33.2 |
| `01a2879d` (architecture MCU-C vs poll) | **MCU-side C** (`src/sensor_ads122c04.c`, 208 lines: timer DRDY poll + task `i2c_dev_read` 4-byte RDATA; 4 commands + enum) ⇒ stock EBB36 CAN image cannot host it ⇒ **rebuild + flash via `flash_can.py -u cd2e6e579199` required**; exact G0B1/CAN menuconfig+Makefile steps recorded (`WANT_ADS122C04`, 8 KiB Katapult, 8 MHz crystal, CAN) | handoff 030 §0.33.3; runbook §11.2.0 / §11.2.6 |
| `01a2879d` (conformance) | registry diff = 2 lines in `load_cell.py` + 2 in `load_cell_probe.py`; 330 SPS path exists (normal set) and matches the tuning block; GPLv3 files, no MIT code, copied `ads1220` copy-right header nit; code-quality notes incl. **2 blockers** (`self.bcs` AttributeError at `ads122c04.py:229`; `WREG_MASK = 0xE0` at `:26` zeroes the register field) and 3 `\\` Kconfig continuation typos (kconfiglib proven to fail) | handoff 030 §0.33.4 |
| `01a2879d` (drift risks) | base `v0.14.0` vs our live `v0.14.0-7-ge6c3e65f`: **zero driver-relevant drift** (none of the 7 live commits or the 17 upstream-master commits touch load-cell/I²C/bulk-sensor/Kconfig); "renamed" doc assumptions listed (separate `[ads122c04]` section, `vref` float, optional DRDY, bare pin names) | handoff 030 §0.33.1 / §0.33.4 |
| `01a2879d` (Part 2 — align docs) | runbook §11 intro/11.1/11.2.0/11.2.2/11.2.4/11.2.6/11.2.7/11.4/11.5 + header rows rewritten to adoption steps and the 5-wire/required-DRDY reality; repin-map §4 status/4.1/4.2/4.3 + §6 freed-pin rows updated (`PD0` re-consumed as `DRDY`, `PB5`/`PA2` free, `extruder_mcu:` namespace); `loadcell-c04.cfg.draft` rewritten to the driver's real option names/defaults + expanded DO-NOT-APPLY-UNTIL-FIRMWARE banner; §0.31 bannered **SUPERSEDED BY §0.33** (kept verbatim); §0.33 added; memory card `klipper-ads122c04-driver.md` + MEMORY.md index line; pointer added to `sovol-zero-loadcell-eeb36-migration.md` | the four docs + memory |

**Summary:** the operator-gated ADS122C04 driver exists in an external Klipper fork (base `v0.14.0`, no host drift, clean
2-line registry) but is **MCU-side C** and **not runnable as committed** (two blocking defects + Kconfig typos); adopting
it means installing 3 files on CB1 klipper, fixing the defects, and **rebuilding+flashing the EBB36** before the
load-cell window, with `DRDY` now mandatory on `PD0`.

**Tests Run:**
* `py -3 .ai/runbooks/ebb36-can-config/tools/verify_proposed.py` → exit `0`, `printer.cfg.proposed` sha256
  `4E3EC67DACDBCF50A8344C6553C8A22D3D1BA4B6C1E82CAEB077B14CC7C1B67F` **unchanged**.
* Kconfig proof: `kconfiglib.Kconfig('src/Kconfig')` on the fork clone → fails on the `\\` token (syntax error).
* AST check on `klippy/extras/ads122c04.py` → `bcs` is the only `self` attribute used but never assigned; `py_compile`
  passes (syntax OK, runtime blocker stands).
* `git diff/status` verified: only the four intended docs modified (+ memory outside the repo).

**Residual risk:** two driver defects are static findings — nothing from the fork has been built or run on hardware;
whether they are the only runtime faults, the 330 SPS/100 kHz soft-I²C margin, the DRDY poll cadence and the JP2 pad
pinout are bench/hardware UNKNOWNs (handoff §0.33.6).

**Commit:** local, not pushed (see handoff 031).

### EBB36 Gen2 official schematic check: TMC2209 sense resistor + driver NTC (order 01a287a7) — 2026-12-17

**Summary:** the official Gen2 schematic (`BIGTREETECH_EBB36_GEN2_SCH.pdf`, 5 pages, sha `0F9F027F…`) prints the
TMC2209 sense resistors as `R3 0R11` (pin 23 `BRA` → GND) and `R5 0R11` (pin 27 `BRB` → GND) on page 3 — a single
fixed population of two 0.11 Ω resistors, no alternative value, no DNP/NC, no package marking. `sense_resistor: 0.110`
is therefore confirmed as printed and the physical shunt read drops from a mandatory gate to an optional 30-second
confirmation. Bonus: page 1 net `NTC` shows `U4` pin 11 (`PA0`) with `R57 2.2k` to `3.3V`, `R67 NTC100K` to GND and
`C56 2.2uF`; `U2` pin 25 is NC — the pin and 2200 Ω pull-up are confirmed, the thermistor beta is not printed.

| Id | What changed | Files |
|---|---|---|
| 01a287a7 | Map-card UNKNOWN rows updated (sense resistor CONFIRMED with page/designators; driver NTC wiring/pull-up confirmed, type open); driver-NTC plan row annotated | `.ai/runbooks/ebb36-can-repin-map.md` |
| 01a287a7 | §4.1 driver-NTC row, §5.2 `[tmc2209 extruder]` + `[temperature_sensor driver_temp]` rows, §6 Gate 5 row, §8 UNKNOWN item 3 downgraded/closed | `.ai/runbooks/ebb36-gen2-migration-window.md` |
| 01a287a7 | New §0.34 with the schematic quotes (§0.34.1 sense resistors, §0.34.2 driver NTC, §0.34.3 docs) | `.ai/handoffs/030-coding-orchestrator.md` |

**Tests Run:** `py -3 .ai/runbooks/ebb36-can-config/tools/verify_proposed.py` → exit 0; `printer.cfg.proposed` sha256
`4E3EC67DACDBCF50A8344C6553C8A22D3D1BA4B6C1E82CAEB077B14CC7C1B67F` unchanged (pack frozen, `tools/make_proposed.py`
untouched). PDF text extraction: `pymupdf` → 5 pages; `0R11` appears exactly twice; word coordinates confirm
`R3`/`0R11` and `R5`/`0R11` sit on the `BRA`/`BRB` nets next to `U2 TMC2209`.

**Residual risk:** package size of R3/R5 is not printed (value and population are); the NTC beta/B-value is not printed,
so `sensor_type` stays a placeholder until the cold read or BTT's sample; text extraction (not a pixel read) was used
because the text layer is machine-readable.

**Commit:** local, not pushed (this task's handoff).

### Cartographer V4 USB→CAN flash attempt (order 01a28aac, D-20261209l Sequence B) — 2026-12-18 — BLOCKED AT PRE-FLIGHT

**Summary:** pre-flight inventory only; **nothing was written or flashed** — the probe is still untouched in its
6.3.0 USB app on COM11 (`USB\VID_1D50&PID_614E\4F0028001850303655333520`). The required peripheral is missing:
no CAN interface reachable from this PC (no USB-CAN adapter on Windows, no `can0` in WSL Ubuntu-25.10; the
printer's `can0` is excluded by the order), and the vendor v4 USB→CAN page's step 4 needs a CAN bus to flash the
CAN firmware. One question handed to the human naming the missing item and three bench routes (USB-CAN adapter
here; CAN half on the printer's `can0` in a separate window; USB-only DFU recovery with a combined image).

| Id | What changed | Files |
|---|---|---|
| 01a28aac | New pre-flight / vendor-vs-device record (inventory, deviations, derived candidate UUID `6122dd58c7b9`, termination/physical next steps) | `.ai/runbooks/ebb36-can-migration-notes.md` (new) |
| 01a28aac | Handoff with required template sections; verdict BLOCKED AT PRE-FLIGHT | `.ai/handoffs/033-coding-orchestrator.md` (new) |
| 01a28aac | This report block | `.ai/IMPLEMENTATION_REPORT.md` |

**Tests Run:** none (no code change). Read-only checks: PnP/USB/Ports/NetAdapter enumeration; `usbipd list`; WSL
`ip -br link`, `ls /sys/class/net`, `lsmod | grep -i can`, tty glob; vendor API GETs → HTTP 404 (both names);
`printer.cfg.proposed` sha256 `4E3EC67DACDBCF50A8344C6553C8A22D3D1BA4B6C1E82CAEB077B14CC7C1B67F` unchanged.

**Residual risk:** candidate CAN UUID `6122dd58c7b9` is derived from the USB serial (STM32 96-bit UID via
Klipper/Katapult canserial `fasthash64`) and is NOT confirmed on a bus — `canbus_query.py can0` after the probe
is on the CAN bus is authoritative. WSL tooling gaps to close before any USB/CAN run: `~/klipper/scripts/flash_usb.py`
absent (exists at `~/h36klipper/scripts`), `~/klippy-env` lacks `pyserial`, probe not `usbipd`-attached to WSL.

**Commit:** local, not pushed (033 handoff).

### Cartographer V4 USB→CAN flash — re-examined and EXECUTED (order 01a28abb, D-20261209l / D-20261218a / D-20261218b) — 2026-12-18 — SUCCESS (USB-only CAN app deploy)

**Summary:** the 033 "blocked at pre-flight" verdict is superseded. Source check: `fw_update.sh switch_to_can()`
(lines 1731-1883) flashes the CAN deployer over USB then requires a CAN interface for the CAN app, so the vendor
switch script cannot finish USB-only. But `~/katapult/scripts/flashtool.py` (≡ `flash_can.py`) validates only
file existence (`_check_firmware` line 569), its `SerialSocket` `-d` path accepts a Klipper USB device and sends
the 1200-baud bootloader request itself (`_request_usb_bootloader` line 962), writes at the bootloader-reported
`app_start_addr`; the vendor's own `perform_firmware_flash` CAN branch (lines 1257-1275) has the same `-d` fallback
("using serial -d mode", line 1273). Executed `flash_can.py -f CartographerV4_6.3.0_CAN_1M_full_8kib_offset.bin
-d <usb-katapult by-id>` after the bootloader request re-enumerated the probe to `1d50:6177` (needed an elevated
`usbipd bind --busid 11-4` + attach for the new instance; the tool's own 4 s reconnect wait timed out before any
write). Flash result: `Application Start: 0x8002000`, 17 pages written, 530 blocks verified, `Verification
Complete: SHA = 1E25FA0B4FE28F6087C75C317608D7D289FE9D46` (= SHA1 of the file 0xFF-padded to 64-byte blocks,
recomputed match), `Programming Complete`, exit 0. Post-flash: the probe is gone from USB (`usbipd list` has no
`11-4`; no `1D50:*`/`0483:*` in PnP; no `/dev/serial/by-id` or `/dev/ttyACM*` in WSL). The CAN UUID was NOT read
(no CAN talker here); derived candidate `6122dd58c7b9`; next gate = `canbus_query.py can0` on the printer's CB1
after wiring. Recovery route (DFU `BOOT0`/`0483:df11` + `dfu-util`, combined 6.2.0 recovery image; printer `can0`)
was written into runbook §7.4 before the write. Caveat: the deployer was skipped, so the bootloader remains the
USB Katapult (`v0.0.1-104-gfcb2f84-dirty`) — the probe works on the printer CAN bus, but CAN-side updates
(`flash_can.py -i can0 -u`) will not find it until the CAN bootloader is installed later.

| Id | What changed | Files |
|---|---|---|
| 01a28abb | New §7 (source verdict, image set, recovery route pre-write, execution/result, caveat, next gate); header status updated | `.ai/runbooks/ebb36-can-migration-notes.md` |
| 01a28abb | Handoff with required sections; verdict SUCCESS | `.ai/handoffs/034-coding-orchestrator.md` (new) |
| 01a28abb | This report block | `.ai/IMPLEMENTATION_REPORT.md` |

**Tests Run:** `wsl -d Ubuntu-25.10 -- bash -lc 'python3 ~/katapult/scripts/flash_can.py -f .../CartographerV4_6.3.0_CAN_1M_full_8kib_offset.bin -d /dev/serial/by-id/usb-katapult_stm32g431xx_4F0028001850303655333520-if00'`
→ exit 0, write + verification complete (SHA `1E25FA0B…`, 530 blocks). `py -3 .ai/runbooks/ebb36-can-config/tools/verify_proposed.py`
→ exit 0; `printer.cfg.proposed` sha256 `4E3EC67DACDBCF50A8344C6553C8A22D3D1BA4B6C1E82CAEB077B14CC7C1B67F` unchanged.
Post-check `usbipd list`, `Get-PnpDevice -PresentOnly`, WSL `/dev/serial/by-id/` → probe absent from USB.

**Residual risk:** CAN UUID unconfirmed (needs the printer's `can0`); bootloader is the USB Katapult not the CAN
Katapult (deployer skipped) so vendor CAN-side updates will not find the probe until the deployer/CAN app are
installed over USB+CAN later; the probe is currently on no bus (expected post-flash state); the usbipd attach on
the new `1d50:6177` instance needed a one-time UAC-elevated bind.

**Commit:** local, not pushed (034 handoff).

---

### README: UC1701 screen work + rpcyan586 chamber-heating section (order 01a28ad7, D-20261218d) — 2026-12-18 — SUCCESS

`README.md` only. Base finding: local `HEAD`'s README was 12 README commits behind `origin/master`
(`merge-base` `b7afbff`; local `19 222` vs origin), and the brief's existing-subsection / Orca 2.4.1
references only match the `origin/master` README. `README.md` was restored from `origin/master` first, then
two new H2 sections added:

| Id | What changed | Files |
|---|---|---|
| D-20261218d (a) | New `## UC1701 display menus` (status icons, bottom line, menu table, include order, `network_status` extra + install script, `Show IP` persistence, `Screen_Colour` persistence, knob direction, hidden OctoPrint entries, wiki link) | `README.md` |
| D-20261218d (b) | New `## rpcyan586's chamber-heating macros` (credit + forum thread, PR #6/#11/#13/#12 table, why the `M191` waits / `CHAMBER_MIN` split exists, `CANCEL_PRINT`/`END_PRINT` relation; points to the existing chamber subsection and upgrade notice instead of restating them) | `README.md` |
| 01a28ad7 | Handoff with required sections, BEFORE/AFTER heading lists, evidence table | `.ai/handoffs/035-coding-orchestrator.md` (new) |
| 01a28ad7 | This report block | `.ai/IMPLEMENTATION_REPORT.md` |

**Tests Run:** README-only change, no test suite. Checks run: heading list before/after; forbidden-string grep
(`.ai/`, `D-2026`, `handoff`, `01a2`) -> no matches; `git diff --stat origin/master -- README.md` -> additions
only; every claim checked against `config/display_macros.cfg`, `config/Rex_Macros.cfg`, `config/Macro.cfg`,
`config/pause_cancel_macros.cfg`, `klipper/extras/network_status.py`, `scripts/install-network-status.sh`,
`docs/wiki/UC1701-Display-and-Menus.md`, and commits `56cc50d`, `818b78f`, `11c5b77`, `0d00371`, `40188ec`,
`bda2f29`, `0e2dd03`, `8d550d3`, `2677732`, `735a032`, merges `d8ff452`, `26e7519`, `0475cca`.

**Residual risk:** the commit's README is `origin/master` text + the two sections, so the commit diff against
local `HEAD` also carries the 12 origin README commits (PR #11/#12/#13 docs) until the branches reconcile;
files the origin README references that local `HEAD` does not have (`config/chamber_preheat.cfg`,
`klipper/extras/chamber_preheat.py`) were not created (out of scope). No push.

**Commit:** one local commit on `master`, not pushed (035 handoff); ahead of `origin/master` = 223, behind = 19.

---

## ADS122C04 driver re-verification (task 01a28ae0, D-20261209m/n, D-20261218f) — 2026-12-18 — COMPLETE (ISSUES FOUND)

**Summary:** Re-verified `0dysseusRex/klipper-ADS122C04` `feature/ads122c04-driver` at the current remote
head `392a1ec61a0bc3a96aa4c822571f30a96a98e332` against B1–B3. **VERDICT: ISSUES FOUND — none of B1/B2/B3 is
fixed.** Commit `15d9d21` claims the fixes in its message but its tree is content-identical to `b277340`
after CRLF normalisation (`git diff --ignore-cr-at-eol --stat b277340 15d9d21` empty; 6477+/6477- CR-only);
`17ada6f`/`392a1ec` are `docs/Config_Reference.md`-only (and `392a1ec` regresses a fence at `:5473`).

## Requirement Coverage

| Id | What changed | Files | Test / check | Result |
|---|---|---|---|---|
| D-20261209m | B1 (`ads122c04.py:25 WREG_MASK=0xE0`, used `:265`/`:273`) — NOT FIXED; B2 (`ads122c04.py:229 self.bcs`) — NOT FIXED; B3 (`src/Kconfig:195/289/293` `\\`, kconfiglib parse fails) — NOT FIXED. Registry/MCU-C/GPLv3/`data_ready_pin` REQUIRED/PB5-PA2 free unchanged. | `.ai/reports/2026-12-18-ads122c04-driver-reverify-for-authoring-team.md` (new); `.ai/handoffs/036-coding-orchestrator.md` (new) | WSL python3 blob reads + CR-strip compare; kconfiglib parse; AST used-minus-assigned walk; GitHub/Sourcegraph search gate | all defects reproduced; 0 search hits |
| D-20261209n | no driver code edited; fix ownership stays with authoring team; paste-ready report written | report + handoff 036 | forbidden-internal-id check on the report body | clean |
| D-20261218f | ISSUES FOUND shape: self-contained report for the authoring team with exact head sha, file:line, expected vs actual, severity, minimum change | `.ai/reports/2026-12-18-ads122c04-driver-reverify-for-authoring-team.md` | read-back | report ready to hand off |
| D-20261218f | Cherry-pick set re-derived on the new head: `ce07de4` + `78b0257` only; skip `b277340` (merge with `9ef7a5b` = 17 upstream commits after v0.14.0, 10 after live `e6c3e65`), `15d9d21` (CRLF-only), `17ada6f`/`392a1ec` (docs-only); add the real fix commit when it lands | handoff 036; `.ai/runbooks/ebb36-gen2-migration-window.md` §11.2.0; `loadcell-c04.cfg.draft` | `git log/diff --ignore-cr-at-eol` | consistent |
| D-20261218f | Doc re-alignment: runbook header/§11.2.0/§11.2.6/§11.4; map §4 status + firmware bullet; draft header/(c)/docs-note/cherry-pick note/Kconfig note. `printer.cfg.proposed` untouched (sha `4E3EC67D…` re-checked). | 3 runbook/map/draft files | Get-FileHash + `git diff --stat` (80+/31-) | sha unchanged |
| 030 §0.32.4 | owed search gate re-check | scratch only | GitHub API issues/PR/commits + mainline tree + master `load_cell.py` + Sourcegraph | all 0 / 404 → NOTHING-EXIST-CONFIRMED holds |
| 030 §0.32.4 | no build, no flash, no board/CB1 contact, read-only on their repo | — | — | obeyed |

**Tests Run:** no software test suite applies (read-only verification). Checks run: `git fetch origin` +
`ls-remote` head confirm (`392a1ec…`); `git diff --ignore-cr-at-eol --stat b277340 15d9d21` → empty;
`git diff --stat b277340 15d9d21` → 3 files 6477+/6477-; Python CR-strip compare of all driver files at
`b277340`/`15d9d21`/`392a1ec`; numbered blob greps for B1/B2/B3 cites; kconfiglib `Kconfig("src/Kconfig")`
→ KconfigError; AST walk → `bcs`; GitHub/Sourcegraph search gate; `printer.cfg.proposed` sha256.

**Residual Risk:** re-check is static (no MCU/hardware run — blocked on the missing fixes); the authoring
team may have local edits not pushed (their `15d9d21` message claims them) — the report asks; our snapshot of
their repo is `.tmp/ads122c04-driver` at `392a1ec` (if they force-push/force-update the branch head is
whatever `git ls-remote` shows next run). `D-20261209n` boundary holds: no driver code written by us.

**Commit:** one local commit on `master`, not pushed (036 handoff); ahead of `origin/master` = 224, behind = 19.

---

## Order 6: ADS122C04 toolhead load-cell test macros (task 01a242ae, D-20261209h/n, D-20261218c/f/j) — 2026-12-18 — COMPLETE (build + static validation only)

**Summary:** New separate `config/toolhead_loadcell_c04_test.cfg` with `[load_cell c04]` (verbatim copy of
`loadcell-c04.cfg.draft` lines 66-157) + three test macros (`TOOLHEAD_LC_TAP` finger-tap, `TOOLHEAD_LC_BED_TAP`
bed-tap via Cartographer `PROBE_ACCURACY`, `TOOLHEAD_LC_BED_MESH` mesh wrapper mirroring PRINT_START), and a
COMMENTED include line in `config/printer.cfg`. Driver `392a1ec` is still broken (B1/B2/B3) and not installed, so
nothing is enabled, no CB1 upload, no motion/probing, no driver code. **Upstream head moved during validation**
to `48a349175e66078d1711e5f22d101f5fecfca63c` ("Fix ADS122C04 driver: B1..., B3/Kconfig"), unreviewed — needs a
re-verify before any uncomment/build/flash.

## Requirement Coverage

| Id | What changed | Files |
|---|---|---|
| Order 6 (01a242ae) 1/3 finger-tap | `[gcode_macro TOOLHEAD_LC_TAP]`: `COUNT` x `LOAD_CELL_READ LOAD_CELL=c04` (~1 s each, prints force/percent; `---.-g` before calibration), optional `INTERVAL_MS` (`G4`), status header (`is_calibrated`, `counts_per_gram`, `reference_tare_counts`, `tare_counts`, `sample_rate`, `errors`, `overflows`, optional buffered `force_g/min/max`); no motion/home; raises when no `[load_cell]` | `config/toolhead_loadcell_c04_test.cfg` |
| Order 6 2/3 bed-tap | `[gcode_macro TOOLHEAD_LC_BED_TAP]`: calls existing Cartographer scanner `PROBE_ACCURACY` at current XY (`SAMPLES=10 SKIP=0` defaults; forwards `PROBE_SPEED`, `LIFT_SPEED`, `SAMPLE_RETRACT_DIST`, `ALLOW_FAULTY_COORDINATE` only when given; `HOME=0/1`); no probe config touched; guards `probe` and homed (`xyz`) | same |
| Order 6 3/3 bed-mesh | `[gcode_macro TOOLHEAD_LC_BED_MESH]`: existing flow (`G28` when `HOME=1`, `STOP_CAMERA`, `BED_MESH_CLEAR`, `BED_MESH_CALIBRATE`, `START_CAMERA`), parameters `HOME CAMERA CLEAR PROFILE MESH_MIN MESH_MAX PROBE_COUNT ADAPTIVE ADAPTIVE_MARGIN PROBE_SPEED SPEED RUNS CLUSTER_SIZE`; camera macros guarded by `gcode_macro` membership; no mesh/probe config edit, no SAVE_CONFIG | same |
| Order 6 pin-surface reconciliation | `[load_cell c04]` block = verbatim draft lines 66-157 (`data_ready_pin: extruder_mcu:PD0`, soft I2C `PA7`/`PA6`, `i2c_address: 64`, `input_mux: AIN0_AIN1`, `gain: 128`, `sample_rate: 330`, `vref: internal`) | same; reconciled with `.ai/runbooks/ebb36-can-config/loadcell-c04.cfg.draft`, `.ai/runbooks/ebb36-can-repin-map.md` §4 |
| Order 6 include line (commented only) | One COMMENTED include line added after `[include line_purge.cfg]`; backup `config/printer.cfg.bak` (= HEAD, gitignored); `Live Printer/` NOT touched (read-only snapshot of live config, untouched in this task) | `config/printer.cfg` (+1/-0), `config/printer.cfg.bak` |
| Order 6 handoff | Handoff with required sections, exact validations run vs impossible | `.ai/handoffs/037-coding-orchestrator.md` (new) |
| Order 6 report | This block | `.ai/IMPLEMENTATION_REPORT.md` |

**Tests Run:** (1) `wsl -d Ubuntu-25.10 -e python3 .tmp/validate_037_lc_cfg.py` -> TOTAL 61 checks, 0 failed
(klipper-like parse; section list; `[load_cell c04]` active options+order and block text identical to the draft;
all 11 option names consumed by driver `392a1ec` (`git show` of `ads122c04.py`/`load_cell.py`/`bus.py`);
`data_ready_pin` present; B1/B2/B3 still present at `392a1ec`; `LOAD_CELL_READ` mux key `LOAD_CELL`; jinja2 render
of all three macros against a GetStatusWrapper-equivalent for parked/homed/not-homed/params/absent-object cases;
emitted commands subset of existing live/driver commands; `printer.*` references guarded; include line commented;
no active include anywhere in `config/`; backup == HEAD (eol-normalised); `config/printer.cfg` diff `1 0`;
`printer.cfg.proposed` sha256 = `4e3ec67d…`; CRLF/no-BOM). (2) `wsl -d Ubuntu-25.10 -e python3 -m unittest
discover -s tests -v` -> Ran 36 tests, OK. **Could NOT run:** a live klippy config parse (CB1 off-limits; driver
not installed on CB1 and unbuildable at `392a1ec` — `[load_cell c04]` would halt klippy at parse; no local
`klippy/` package present); any `[load_cell]` runtime command (`LOAD_CELL_READ`/`_DIAGNOSTIC`/`_TARE`); any
`PROBE_ACCURACY`/`BED_MESH_CALIBRATE`/`G28`/camera-macro hardware run; verification that the CB1 runs the
Cartographer `scanner.py` v1.2.5 the parameter names were read from; klippy's own `GetStatusWrapper` on device
(re-implemented in the validator from `392a1ec:gcode_macro.py`).

**Residual Risk:** `PROBE_ACCURACY`/`BED_MESH_CALIBRATE` parameter names taken from the downloaded Cartographer
`scanner.py` v1.2.5, not from the copy on the CB1 (version unverified); `STOP_CAMERA`/`START_CAMERA` existence
inferred from repo config + `Live Printer` snapshot + `Macro.cfg` calls (2026-12-13 pull had no
`camera_macros.cfg`), guarded so a missing macro is skipped; `[load_cell c04]` block is a copy of the draft (drift
risk — validator asserts identity); upstream head moved to `48a3491` (unreviewed; `use_internal_temp` renamed
`temperature_sensor` there); the include stays commented until a re-verify + driver install + EBB36 rebuild/flash
+ bench gate.

**Commit:** one local commit on `master`, not pushed (push gate D-20261218j unused); ahead of `origin/master` = 225,
behind = 19.

## Merge origin/master into master and push master (task `01a28b54`, D-20261218j, operator authority 2026-12-18) — 2026-12-18 — COMPLETE

**Agent:** Coding (`01a223bf-f44c-7ec0-a439-e27cea726bdc`), team "Sovol Zero Git".
**Target:** local git repo + `origin` `master` ref only. Nothing on the CB1 / printer / `can0` / Cartographer /
EBB36 was touched; no build, flash, klipper restart, or driver change.
**Requirement ids touched:** none (git integration task; no `.ai/SOFTWARE_SPEC.md` id assigned). Authority: the
operator's 2026-12-18 message "Coding's work with the readme is approved. You are authorized to push to the git."
re-opening the no-push gate D-20261204a for this merge+push only.

**Summary:** After a fresh `git fetch origin`, `master` was ahead 225 / behind 19 of `origin/master`
(`3f81f53089e41141b68383e0a81e6ecbfa44469b`; merge-base `b7afbff67d2252d74907bf8ea1425d6d27980eb1`).
`git merge-tree --write-tree HEAD origin/master` returned tree `7e8976af3c8ecd07170df9c842895f86b4b9e4a0`
with exit 0 and no conflicted paths, so `git merge --no-ff origin/master` was run (no rebase, no squash, no
history rewrite, no `reset --hard`, no force/lease): exit 0, 22 files changed, 2257 insertions(+), 56 deletions(-),
merge commit `ed09bc0263f634b5dac876f775c5e8f31c36014a` with parents `9b13857127bb76b59c2bf60e1c1839034ee437b9`
(ours) and `3f81f53089e41141b68383e0a81e6ecbfa44469b` (theirs). `git push origin master` (plain) then updated
`3f81f53..ed09bc0  master -> master` (226 commits pushed); remote `master` head is now
`ed09bc0263f634b5dac876f775c5e8f31c36014a`. Post-push `git fetch origin` + `git status -sb` shows
`## master...origin/master`, `git rev-parse HEAD origin/master` both `ed09bc0…`, left-right count `0 0`.
Upstream brought in 19 commits / 23 files (PR #11–#18 range incl. `config/chamber_preheat.cfg`,
`klipper/extras/chamber_preheat.py`, `scripts/install-chamber-preheat.sh`, `tests/test_chamber_preheat.py`,
`tests/test_clean_nozzle.py`, `tests/test_nozzle_growth.py`, `tests/test_print_start.py`, config/docs/slicer
updates). README.md was NOT edited beyond the merge (rpcyan586 #14–#18 gap deferred to `01a28b58`).

## Requirement Coverage

| Id | What changed | Files |
|---|---|---|
| 01a28b54 step 1 — re-measure + dry run | `git fetch origin`; ahead 225 / behind 19; merge-base `b7afbff…`; `git merge-tree --write-tree HEAD origin/master` → `7e8976af…` exit 0, no conflicted paths | git only (no file writes) |
| 01a28b54 step 2 — merge | `git merge --no-ff origin/master` → `ed09bc0263f634b5dac876f775c5e8f31c36014a` (parents `9b13857` + `3f81f53`), 22 files changed, +2257 / -56; no rebase/squash/rewrite/force | git only; upstream files landed via the merge |
| 01a28b54 step 3 — post-merge sanity | `printer.cfg.proposed` sha256 still `4e3ec67dacdbcf50a8344c6553c8a22d3d1ba4b6c1e82caeb077b14cc7c1b67f`; no conflict markers; README.md still has `## UC1701 display menus` (172) and `## rpcyan586's chamber-heating macros` (404); merge left README identical to our parent; upstream README text additive (0 removed / 33 added) with no duplication/contradiction; `config/printer.cfg` keeps upstream's commented `# [include chamber_preheat.cfg]` (20) and our parked `# [include toolhead_loadcell_c04_test.cfg]` (27) | read-only; `README.md`, `config/printer.cfg` (merged content only) |
| 01a28b54 step 4 — push + verify | `git push origin master` → `3f81f53..ed09bc0  master -> master`, 226 commits; remote head `ed09bc0263f634b5dac876f775c5e8f31c36014a`; post-push `git fetch` + `git status -sb` → `## master...origin/master`; `rev-parse HEAD origin/master` agree; left-right `0 0` | `origin` `master` ref |
| 01a28b54 step 5 — README gap deferred | README.md untouched beyond the merge; rpcyan586 #14–#18 gap left to task `01a28b58` per operator "Push as is and follow up afterwards." | none |
| Handoff + report | Handoff 038 with required sections; this block; committed locally after the push (not pushed), leaving `master` ahead 1 / behind 0 | `.ai/handoffs/038-coding-orchestrator.md` (new), `.ai/IMPLEMENTATION_REPORT.md` |

**Tests Run:** none required for this git-only task (no build, no klipper parse, no runtime). Evidence is the
git commands above and the read-only post-merge sanity (frozen sha256, `git grep` for conflict markers → exit 1
with no output, README heading grep, `git diff --stat HEAD~1 HEAD -- README.md` empty, `git diff --numstat
origin/master HEAD -- README.md` = 0 removed / 33 added). The merge-tree dry run was re-executed on the freshly
fetched `origin/master` rather than taken from the lead's recon.

**Residual Risk:** the docs commit made after the push (this handoff + report) is local-only and leaves `master`
ahead of `origin/master` by 1 until the push gate is re-opened; `origin` was reachable only through the local
credential helper (a benign `gh auth git-helper` stderr line was printed while the ref update succeeded); the
upstream `README.md` changes were inspected by headings and diff counts only, not line-by-line prose review — the
PR #14–#18 description gap is explicitly deferred to `01a28b58`; upstream's new `config/chamber_preheat.cfg`
include remains commented in `config/printer.cfg`, so nothing upstream runs on the printer from this merge alone;
no printer-side state changed.

**Commit:** merge commit `ed09bc0263f634b5dac876f775c5e8f31c36014a` pushed to `origin/master` (226-commit range
`3f81f53089e41141b68383e0a81e6ecbfa44469b..ed09bc0263f634b5dac876f775c5e8f31c36014a`); one local docs commit
after the push (handoff 038 + this block), ahead of `origin/master` = 1, behind = 0.
