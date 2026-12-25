# [sunxi-6.18 / H616 / BigTreeTech CB1] 26.11.10 (6.18.70) regression: the `phy0_dual_route` guard added by `drv-phy-sun4i-usb-fix-otg-host-mode.patch` ignores the host-mode request when the DT says `dr_mode = "peripheral"`, so EHCI0/OHCI0 never own the OTG port and a USB device on it (a USB-CAN bridge, 1d50:606f) never enumerates

**Status:** open — regression between 26.8.3 (6.18.44) and 26.11.10 (6.18.70) on Armbian `current` for sunxi64.

## Summary

On a BigTreeTech CB1 (Allwinner H616, `sun50i-h616`, arm64) running Armbian `current` / sunxi-6.18, a USB-CAN bridge (STM32H743 in Klipper USB-CAN-bridge mode, USB ID `1d50:606f`) plugged into the board's USB-C OTG port stopped enumerating after the upgrade from **26.8.3 (6.18.44)** to **26.11.10 (6.18.70)**.

The bridge is a USB host device attached to port 0 (PHY0, the OTG/dual-route port). On 6.18.44 the port switches to host mode and `ohci-platform 5101400.usb` owns it (the device appears as `usb 8-1: new full-speed USB device`). On 6.18.70 the port never switches: the journal has no `Changing dr_mode to 1` line and nothing at all appears on any bus for that port; the bridge never enumerates, `gs_usb` is never bound and `can0` never appears. Other USB devices on the board enumerate normally in the failing boots as well (boot `-5`: a USB hub on `ehci-platform 5311000.usb`, a 2.4 GHz keyboard/mouse receiver on `ohci-platform 5310400.usb`).

The regression comes from a patch added to the sunxi-6.18 series between the two releases: `drv-phy-sun4i-usb-fix-otg-host-mode.patch` (`series.conf` line 646). Its new guard in `sun4i_usb_phy_set_mode()` drops the host-mode request whenever the DT's `dr_mode` is not already `host`. The CB1's DTB has `&usbotg { dr_mode = "peripheral"; }` (with `&ehci0`/`&ohci0` enabled), so the guard always rejects the request from the HCI drivers and PHY0 stays routed to MUSB. The upstream `drivers/phy/allwinner/phy-sun4i-usb.c` is byte-identical in 6.18.44 and 6.18.70, so this is not a 6.18.44→6.18.70 upstream change.

## Environment

| | |
|---|---|
| Board | BigTreeTech CB1, Allwinner H616 (`sun50i-h616`), arm64 (`aarch64`) |
| OS | Armbian `current`, sunxi64, kernel series `sunxi-6.18` |
| Kernel packages | `linux-image-current-sunxi64`, `linux-dtb-current-sunxi64` |
| Good | `26.8.3` → `6.18.44-current-sunxi64` |
| Bad | `26.11.10` → `6.18.70-current-sunxi64` |
| Build | Armbian build repo commit `2519286` (`BUILD_REPOSITORY_COMMIT=2519286`) |
| Device on port 0 | STM32H743 USB-CAN bridge, `idVendor=1d50 idProduct=606f`, `Product: stm32h743xx`, `Manufacturer: Klipper`, driver `gs_usb` |
| DT | `bigtreetech-cb1` (Armbian DTS patch `arm64-dts-sun50i-h616-bigtreetech-cb1.patch`) |

`apt-cache policy` on the board reports Installed `26.8.3` / Candidate `26.11.10` for both packages (both currently held with `apt-mark hold`, so `apt-get -s upgrade` reports 2 not upgraded). `/var/log/apt/history.log` is empty on this image, so we cannot quote the upgrade/downgrade transactions themselves; the two kernels above are the two package sets the board has booted, with no other change made between the boots in the table.

`armbian-firmware` and `linux-u-boot-bigtreetech-cb1-current` are at `26.11.6` on the board (checked on a working 6.18.44 boot); there was no firmware or U-Boot change and no reflash between the working and the failing boots.

## Regression window

9 consecutive boots were checked in `journalctl -k` (boot `-8` … `0`), alternating between the two kernel package sets on the same board, same cable, same bridge:

| boot | kernel | `Changing dr_mode to 1` lines | OHCI0 (`5101400.usb`) bus | `1d50`/`gs_usb` lines | boot wall-clock start |
|---|---|---|---|---|---|
| -8 | 6.18.44 | 1 | 8 | 3 | 2026-12-21 23:42:57 |
| -7 | 6.18.70 | 0 | 5 | 0 | 2026-12-22 20:12:22 |
| -6 | 6.18.70 | 0 | 7 | 0 | 2026-12-22 20:15:00 |
| -5 | 6.18.70 | 0 | 5 | 0 | 2026-12-22 20:27:40 |
| -4 | 6.18.44 | 1 | 8 | 3 | 2026-12-22 21:04:34 |
| -3 | 6.18.44 | 1 | 8 | 3 | 2026-12-22 21:55:28 |
| -2 | 6.18.44 | 1 | 8 | 3 | 2026-12-23 00:31:51 |
| -1 | 6.18.44 | 1 | 8 | 3 | 2026-12-23 20:53:52 |
| 0 | 6.18.44 | 1 | 8 | 3 | 2026-12-24 00:52:07 |

Every 6.18.44 boot: one `Changing dr_mode to 1`, OHCI0 on bus 8, and 3 journal lines matching `1d50`/`gs_usb` (`idVendor=1d50, idProduct=606f`, `gs_usb 8-1:1.0: Configuring for 1 interfaces`, `usbcore: registered new interface driver gs_usb`), preceded by `usb 8-1: new full-speed USB device number 2 using ohci-platform`.
Every 6.18.70 boot: zero lines matching `dr_mode`, `1d50` or `gs_usb`, and no device on any bus for port 0. The bus number for OHCI0 varies per boot (5 / 7 / 8) — only the controller (`5101400.usb`) is stable.

## What changed between the two releases

Two Armbian patches touch the sun4i USB-phy driver in the 26.11.10 `sunxi-6.18` series; only one is relevant here:

- **Added: `patch/kernel/archive/sunxi-6.18/patches.armbian/drv-phy-sun4i-usb-fix-otg-host-mode.patch`** — 5,711 bytes, 183 lines (sha256 `f6bc7ac0…`), `From: Philippe Simons`, dated 2025-01-18, 94 insertions, listed in `series.conf` at line 646. It is not present in the 26.8.3 series archive.
- The other added sun4i-usb patch (`patches.armbian/drv-phy-sun4i-usb-disable-the-clock-that-was-enabled-for-phy2.patch`, `series.conf` line 645, 1 insertion / 1 deletion in `sun4i_usb_phy_init()`) touches only the phy2 clock and not the port-0 mode path.

The relevant hunk of the new patch:

```diff
@@ -545,6 +567,17 @@ static int sun4i_usb_phy_set_mode(struct phy *_phy,
 		return -EINVAL;
 	}

+	if (data->cfg->phy0_dual_route) {
+		/*
+		 * On dual-route SoCs the mux route selects the controller.
+		 * Ignore requests from the other controller. Host-only boards
+		 * have no OTG role change, so keep their host mode request.
+		 */
+		if (!(new_mode == USB_DR_MODE_HOST &&
+		      data->dr_mode == USB_DR_MODE_HOST))
+			return 0;
+	}
+
 	if (new_mode != data->dr_mode) {
 		dev_info(&_phy->dev, "Changing dr_mode to %d\n", new_mode);
 		data->dr_mode = new_mode;
@@
 	data->id_det = -1; /* Force reprocessing of id */
 	data->force_session_end = true;
 	queue_delayed_work(system_wq, &data->detect, 0);
```

## Root cause / causal chain

1. H616 uses `sun50i_h616_cfg` in `phy-sun4i-usb.c`, which sets `.phy0_dual_route = true`.
2. The CB1 DTB has `&usbotg { dr_mode = "peripheral"; status = "okay"; }` (it also enables `&ehci0` and `&ohci0`). At probe PHY0 therefore has `data->dr_mode = USB_DR_MODE_PERIPHERAL`.
3. The enabled HCI drivers (`ehci-platform`, `ohci-platform`) probe and request host mode for PHY0 via `phy_set_mode(phy, PHY_MODE_USB_HOST)` → `new_mode = USB_DR_MODE_HOST`.
4. **6.18.44 (no guard):** `set_mode()` accepts it: it prints `Changing dr_mode to 1`, sets `data->dr_mode = USB_DR_MODE_HOST`, and queues the detect work. `sun4i_usb_phy0_reroute(data, id_det=0)` then clears `OTGCTL_ROUTE_MUSB`, routing PHY0 to EHCI/OHCI. OHCI0 (`5101400.usb`) owns the port and the bridge enumerates (`usb 8-1`, `1d50:606f`), `gs_usb` binds and `can0` appears.
5. **6.18.70 (with the guard):** `new_mode == HOST` but `data->dr_mode == PERIPHERAL` (from the DT), so the guard's condition is true and `set_mode()` returns 0 immediately. No `dr_mode` change, no detect work, no re-route: PHY0 stays on MUSB, EHCI0/OHCI0 register their buses (buses 1–8) but the port's data lines are not routed to them, so no device is ever seen on the port.
6. Effect for us: the USB-CAN bridge never enumerates → no `gs_usb` → no `can0` → Klipper logs `mcu 'mcu': Unable to connect` (Klipper's `[mcu]` is that bridge's CAN node). Nothing else on the board is affected.

The DTS file itself documents the intended use — the comment above the `&usbotg` node reads `Any user of this setup would need to adjust the DT accordingly: dr_mode set to 'host', enabling OHCI0 and EHCI0` — but the node shipped for the CB1 sets `dr_mode = "peripheral"` while the same patch enables `ehci0`/`ohci0`. Before this patch that mismatch was harmless (the host request was honoured); the new guard turns it into a hard failure.

## Evidence

`journalctl -k` working boot (6.18.44), first seconds (hostname column stripped):

```
[    8.820082] phy phy-5100400.phy.0: Changing dr_mode to 1
[    8.924239] usb 8-1: new full-speed USB device number 2 using ohci-platform
[    8.926354] usb 8-1: New USB device found, idVendor=1d50, idProduct=606f, bcdDevice= 0.00
[    8.928227] usb 8-1: Product: stm32h743xx
[    8.929167] usb 8-1: Manufacturer: Klipper
[    8.975373] gs_usb 8-1:1.0: Configuring for 1 interfaces
[    8.975507] usbcore: registered new interface driver gs_usb
```

`journalctl -k` failing boot (6.18.70), same window — no `dr_mode` line, no `1d50`, no `gs_usb`; the only enumerations are unrelated devices:

```
[    8.735359] ehci-platform 5101000.usb: new USB bus registered, assigned bus number 1
...
[    8.747257] ohci-platform 5101400.usb: new USB bus registered, assigned bus number 5
...
[    8.834551] usb 4-1: new high-speed USB device number 2 using ehci-platform
[    8.835479] usb 4-1: New USB device found, idVendor=1a40, idProduct=0101, bcdDevice= 1.11
[    8.841157] usb 4-1.4: new high-speed USB device number 3 using ehci-platform
[    8.842142] usb 4-1.4: New USB device found, idVendor=364d, idProduct=6366, bcdDevice= 1.00
...
[ 1544.060114] usb 7-1: new full-speed USB device number 2 using ohci-platform
[ 1544.276102] usb 7-1: New USB device found, idVendor=040a, idProduct=2814, bcdDevice= 1.00
```

(On one 6.18.70 boot — `-5` — OHCI0 additionally logged `ohci-platform 5101400.usb: remove, state 4` at 762.44 s, `USB bus 5 deregistered`, and re-registered at 767.60 s; that is the only unusual event on the bad boots and not needed to explain the failure.)

`lsusb` in the failing state: no `1d50:606f`. In the good state: `1d50:606f` on the OHCI0 root port.

## Why this is not an upstream 6.18.44 → 6.18.70 change

- `drivers/phy/allwinner/phy-sun4i-usb.c` is **byte-identical** in the 6.18.44 and 6.18.70 trees (sha256 `14103123…`, 27,851 bytes, 1,050 lines); the kernel config diff between the two releases contains no USB or sunxi-PHY option change.
- The relevant DTB nodes are the same in both releases (`&usbotg` → `dr_mode = "peripheral"`; `&ehci0` / `&ohci0` `status = "okay"`).
- The difference comes from the Armbian patch above, which is present only in the newer series and adds the guard inside the PHY driver.
- The 6.18.70 kernel is not broken for USB in general: in the failing boot `-5` the other controllers on the same SoC enumerate their devices (the hub on `ehci-platform 5311000.usb`, the keyboard on `ohci-platform 5310400.usb` at 1544 s).

## Caveats (what we could not measure)

- On a failing 6.18.70 boot the bridge never enumerates, so we cannot quote its firmware version from a failing boot; we did not change the bridge's firmware between the working and failing boots, and a kernel + DTB rollback alone (to 26.8.3, with everything else untouched) restores enumeration, so the bridge is not the variable.
- We did not patch the kernel or change the DTB to test a fix; the diagnosis is from the 9-boot journal correlation and the source comparison.
- The exact boot-time race order in the journal (which HCI driver requests host mode first) was not traced beyond the `set_mode()` call path.

## Proposed remedies (any one would un-break this)

1. **DT fix (preferred for the CB1):** set `dr_mode = "host"` for `&usbotg` in the CB1 DTS (and in any sun50i-h616 DTS that enables `ehci0`/`ohci0` for a host-only port) — this is what the DTS comment itself instructs, and it makes the guard's condition pass. Note this makes port 0 host-only (no gadget/device mode), which is what those boards use.
2. **Guard carve-out in the patch:**
   - allow the host-mode request when the HCI controller for port 0 is enabled/available (e.g. the board has `ehci0`/`ohci0` `status = "okay"` and no OTG role switch is used), or
   - only block the *device/peripheral* requests on dual-route boards (keep `new_mode == HOST` passing), which is the direction the patch's own comment describes ("Ignore requests from the other controller. Host-only boards have no OTG role change, so keep their host mode request").
3. **Property / parameter:** add a DT boolean (or a module parameter) for "port 0 is host-only" that the guard honours in addition to `dr_mode == host`.
4. **Temporary:** drop the patch from `series.conf` for sunxi-6.18 until 1–3 are sorted (26.8.3 behaves correctly).

## Workaround in use

We stay on `linux-image-current-sunxi64` / `linux-dtb-current-sunxi64` **26.8.3** (6.18.44) with `apt-mark hold` on those two packages; `apt-get -s upgrade` then reports "2 not upgraded" and the board keeps working. (We do not hold any other packages.)

## Reproduction

On a CB1 (or any H616 board with `&usbotg { dr_mode = "peripheral" }` and `ehci0`/`ohci0` enabled):

1. Install `linux-image-current-sunxi64` + `linux-dtb-current-sunxi64` 26.11.10 (6.18.70), reboot; any USB device on port 0 (the OTG port, `usbotg`) is then missing. On the CB1 that port carries the board's internal STM32H743 USB-CAN bridge (`1d50:606f`), so both the bridge and the CAN interface (`can0`, `gs_usb`) disappear.
2. `journalctl -k | grep -E "dr_mode|ohci-platform 5101400|gs_usb|1d50"` → no `Changing dr_mode`, no device.
3. Downgrade the two packages to 26.8.3 (6.18.44), reboot → `Changing dr_mode to 1`, `usb X-1: new full-speed USB device`, `1d50:606f`, `gs_usb` appear again (the bus number varies per boot; key on the controller address `5101400.usb`).

## Attachments / excerpts we can provide

- `journalctl -k -b` excerpts (first ~30 s after boot) for one good boot (6.18.44) and one bad boot (6.18.70), full lines with timestamps.
- The 9-boot table above as CSV (`journalctl --list-boots` + per-boot `grep -c`).
- `lsusb` / `lsusb -t` output in both states (bridge present vs absent).
- The added patch file (`drv-phy-sun4i-usb-fix-otg-host-mode.patch`) and the `series.conf` line 646 context; diff of the two series directories (Aug vs Dec snapshot).
- `sha256sum` of `drivers/phy/allwinner/phy-sun4i-usb.c` in both kernel trees (identical) and the two relevant `sun50i-h616` phy config entries.
- The CB1 DTS patch hunk (`&usbotg`, `&ehci0`, `&ohci0`) as shipped by Armbian.
- `uname -a`; `dpkg -l 'linux-image-current-sunxi64' 'linux-dtb-current-sunxi64'`; `apt-mark showhold`; `apt-cache policy` output for both packages.
