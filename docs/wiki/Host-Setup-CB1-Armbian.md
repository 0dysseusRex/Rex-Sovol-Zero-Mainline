# Host Setup (CB1 / Armbian)

The **CB1** is the Linux computer inside the Zero's base. Replacing Sovol's image with **Armbian** gives you a standard, updatable Linux host for mainline Klipper.

Primary reference: **[asnajder/zero-config — Initial Setup](https://github.com/asnajder/zero-config#initial-setup)** (note: zero-config text may describe other CB1 eMMC mounting styles — Sovol Zero uses a **Makerbase header module**; see below)

Alternative deep-dive: **[sovol.lexfrei.dev — OS layer](https://sovol.lexfrei.dev)**

---

## Why replace the host OS?

| Stock Sovol image | Armbian |
|---|---|
| Tied to Sovol Klipper fork | Install any Klipper via KIAUH |
| Hard to update cleanly | Standard `apt` packages |
| Unknown long-term support | Active Armbian community |

Your configs are backed up separately — the eMMC flash **wipes** the old OS.

---

## Sovol Zero eMMC module type (important)

The Zero CB1 does **not** use a spring-slot "SD-like" eMMC socket. It uses a **Makerbase / BTT-style eMMC module**:

- Small PCB module (often labeled **Makerbase**, e.g. `M-K-XX-02079`)
- Plugs onto a **2×10 pin header** on the CB1
- Held down with **two screws** (one at each end of the module)

Other guides (including some CB1 photos online) show a **push-to-release clip** — that is a **different** mounting style. Follow the steps below for the **Sovol Zero**.

**Replacement modules:** A Makerbase or BTT **32 GB eMMC module** with the same **2×10 header** footprint as the CB1 works (e.g. Makerbase `M-K-XX-02079` style). Match the module PCB form factor — not a bare eMMC chip or microSD card.

---

## Remove the eMMC module

1. **Unplug the printer** from the wall and allow capacitors to discharge.  
2. Remove the **base cover** (Sovol service panel).  
3. Locate the **CB1** board and the **Makerbase eMMC module** sitting on a header socket near the CB1.  
4. **Remove the two screws** that hold the eMMC module to the standoffs (small Phillips — same family as your cover screws; don't strip them).  
5. **Pull the module straight up** off the header — gentle, even pressure on both ends.  
   - Do **not** pry at an angle; you can bend the header pins.  
   - If it resists, confirm both screws are fully out.  
6. Set the module aside on a non-static surface.

**Why remove it?** You flash Armbian from a PC using a **USB eMMC reader/adapter** that accepts this **module PCB**, not while it is still plugged into the printer.

> **Do not** try to slide it out like microSD or push a spring clip — the Zero module is **header + screws** only.

---

## Flash Armbian with Armbian Imager

1. Insert the **Makerbase eMMC module** into a compatible **USB eMMC reader/adapter** on your PC.  
   - Use an adapter meant for **BTT/Makerbase CB1 eMMC modules** (module plugs into the adapter socket).  
   - The module is **not** a microSD card — it will not fit a normal SD card reader.
2. Open [Armbian Imager](https://www.armbian.com/download/).  
3. Select:
   - **Manufacturer:** BTT (BIQU)  
   - **Board:** BigTreeTech CB1  
   - **Image:** Minimal → **Armbian Trixie CLI** (or current stable minimal)  
4. Choose the eMMC drive — **triple-check drive letter** (wrong drive wipes your PC disk).  
5. Flash + verify.

### eMMC size note

| Module | Guidance |
|---|---|
| **32 GB Makerbase/BTT module** (recommended) | Works out of the box per [zero-config](https://github.com/asnajder/zero-config#prerequisites) |
| **Stock 8 GB** (factory Makerbase module) | May fail or corrupt without [lexfrei's 40 MHz eMMC overlay](https://sovol.lexfrei.dev) — beginners should use 32 GB |

---

## Edit `armbianEnv.txt` (before first boot in printer)

After flashing, Windows may show a small **boot partition**. Open `armbianEnv.txt`.

Change one line and leave the rest as Armbian wrote it:

```ini
fdtfile=sun50i-h616-bigtreetech-cb1-emmc.dtb
```

**Don't replace the `overlays=` line.** On kernel 7.3 and later it reads `overlays=usb-otg-host`, which turns on the USB port the mainboard is wired to. Without it there is no `can0`.

Earlier versions of this page had `overlays=sun50i-h6-uart3 sun50i-h616-ws2812 sun50i-h616-spidev1_1`. `sun50i-h6-uart3` is for a different chip and can't be applied here, and Armbian's boot script drops every overlay when one fails. If you have that line on kernel 7.3 or later, change the whole line to `overlays=usb-otg-host`. Adding `usb-otg-host` to the end of it does not work.

**Optional (8 GB eMMC only):** add `user_overlays=sovol-zero-emmc-40mhz` — see lexfrei docs.

If you already use that overlay with the old `overlays=` line, change the line before your next `apt upgrade`, on any kernel. From Armbian 26.11 the boot script drops this overlay too, and the 8 GB module runs at 50 MHz instead of 37.5. Holding the kernel doesn't prevent it.

---

## Reinstall the eMMC module (after flashing)

1. **Power off** — printer still unplugged from wall.  
2. Align the module **2×10 header** with the socket on the CB1 — match **pin 1** orientation (check silkscreen on CB1 and module; do not reverse).  
3. Press the module **straight down** onto the header until fully seated.  
4. Reinstall **both screws** — snug only; do not overtighten (PCB standoffs can crack).  
5. Reassemble the base cover before applying power.

---

## First boot in printer

1. Connect **Ethernet** to router (recommended).  
2. Power on printer.  
3. Wait 2–5 minutes for first boot (longer first time).

### Login options

| Method | Steps |
|---|---|
| **SSH** | Find IP on router → `ssh root@IP` → password `1234` |
| **HDMI + keyboard** | Connect monitor to CB1 HDMI |

Armbian forces:
1. New **root** password  
2. Create a **normal user** (remember this name — e.g. `rex`)  
3. Optional prompts — for Wi-Fi, choose **No** now (configure later via `sudo armbian-config`)

---

## Fix boot delay (important)

Without this, boot can hang 2+ minutes waiting for network:

```bash
sudo systemctl disable systemd-networkd-wait-online.service
sudo systemctl mask systemd-networkd-wait-online.service
```

Credit: [Rappetor issue #229](https://github.com/Rappetor/Sovol-SV08-Mainline/issues/229#issuecomment-3765616568)

**Why:** Klipper/Moonraker don't need "online" network at boot — this wait is unnecessary on CB1.

---

## Install base packages

```bash
sudo apt update
sudo apt install git python3-pip python3-serial -y
```

---

## Wi-Fi (optional, after Ethernet works)

```bash
sudo armbian-config
```
Network → Wi-Fi → enter SSID/password.

---

## Expand partition (if needed)

First Armbian boot usually auto-expands. If disk shows small size:

```bash
sudo armbian-config
```
System → Storage → expand root partition.

---

## Verify before KIAUH

```bash
uname -a          # Should show aarch64, Armbian
hostname -I       # Your IP
free -h           # RAM check
df -h /           # Disk space — want several GB free
```

---

## Next step

→ **[Installing the Klipper Stack](Installing-the-Klipper-Stack)** — KIAUH, Katapult, Moonraker
