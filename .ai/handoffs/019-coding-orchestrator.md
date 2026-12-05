# 019 — Coding → Orchestrator

> **CURRENT STATE = §8 (revision 2026-12-04b, Order 3b).** The bottom-line sentence below ("it is not a
> USB-cable problem") is **superseded**: a second, better-evidenced event proves the toolhead *does*
> detach from the USB bus, with no undervoltage anywhere. §1–§7 are kept as the 12-04a record.

**Order 3** of D-20261204a: why does `extruder_mcu` lose the connection when X homes (Y is fine)?
Scope: **forensics + ranked hypotheses + test plan. No motion was commanded, nothing was edited,
nothing was restarted, nothing was flashed.** Docs committed locally only (no push).

---

## 1. Bottom line

The logs are **conclusive about the signature and it is not a USB-cable problem**:

> At the instant of the X homing move, **both** TMC5160 drivers latch a hardware
> **charge-pump undervoltage** (`GSTAT 00000005 reset=1 uv_cp=1`), and at the same instant the H36's
> USB device **disappears** (`Got EOF when reading from device`) — no MCU error message, no
> "Timer too close", no hardfault. 4.5 s later Klipper gives up and shuts down.

That pairing (motor-side undervoltage + toolhead MCU vanishing, no software error) is the signature
of a **supply collapse on the 24 V rail**, not of a flaky hub. The H36 is **self-powered from the
toolhead loom** (its USB descriptor says `Self Powered`, `MaxPower 100 mA`), so USB VBUS cannot keep
it alive: if 24 V blinks, the board dies instantly and the CDC device detaches — which is exactly
what a host-side EOF looks like.

**Highest-ranked cause:** a **24 V fault that is excited by X travel** — either a chafed/loose 24 V
conductor in the toolhead loom / X drag chain, or a weak 24 V supply/distribution that cannot hold
the two 3 A CoreXY motors on a homing move. Y homing survives because the toolhead loom articulates
on **X**, not Y.

---

## 2. What the logs actually show (the one failure event, 2026-12-04 12:50:46)

Source: `~/printer_data/logs/klippy.log` lines 3560-3860 (session before the 12:50:59 restart) and
`moonraker.log` line 394.

```
451.220590  gcode/script G28                       <- operator pressed Home (X first, per macro)
            (gcode state: last_position=[237.5, 0.0, 5.0], homing_position=[0,0,0])
451.70      -> extruder_mcu: trsync_start oid=13 ... / trsync_set_timeout   (X endstop trsync)
Stats 451.7: ... gcodein=0
            TMC 'stepper_x' reports GSTAT: 00000005 reset=1(Reset) uv_cp=1(Undervoltage!)
            TMC 'stepper_y' reports GSTAT: 00000005 reset=1(Reset) uv_cp=1(Undervoltage!)
            TMC 'stepper_x' reports GSTAT: 00000000
            TMC 'stepper_y' reports GSTAT: 00000000
            b'Got EOF when reading from device'      <- the ttyACM0 device went away
Stats 452.7..455.7   extruder_mcu silent (host retransmitting, rto=0.200)
456.679497  Timeout with MCU 'extruder_mcu'
            Transition to shutdown state: Lost communication with MCU 'extruder_mcu'
            Dumping serial stats: bytes_write=33997 bytes_read=1543556 bytes_retransmit=224
                                  send_seq=4828 receive_seq=4821 rto=0.200 ready_bytes=0
            MCU 'extruder_mcu' shutdown:
            Printer is shutdown
4047+       Homing failed due to printer shutdown   (x2)
```

Moonraker, same moment: `2026-12-04 12:50:46 ... G28 script returned: Homing failed due to printer
shutdown` / `Klippy has shutdown`.

### Facts that matter

1. **`uv_cp=1` is a TMC5160 register bit** (GSTAT bit 2, charge-pump undervoltage), latched by the
   driver itself and read back by the **main** MCU over SPI. Klipper did not invent it and no USB
   problem can set it. Both drivers latch it **simultaneously**.
2. **Both X and Y latch it because this is CoreXY** — homing X drives both motors. So "X kills it,
   Y doesn't" is *not* "driver X vs driver Y"; it is *"this particular move/direction does"*.
3. **The MCU reported no fault.** It did not say "shutdown: …" with a reason — the host got a plain
   EOF on the CDC port. A firmware hardfault or a watchdog would normally surface as an MCU
   shutdown message; an EOF is what a device that lost power and re-enumerated looks like.
4. Up to the last second the toolhead MCU was **busy but healthy**: load-cell bulk data streaming
   (`sensor_bulk_data oid=11`, `possible_overflows=0`, `buffered=28`) and `query_ads1220_status`
   every 100 ms. So this is not a "the load cell killed the MCU" story — but note the MCU is loaded
   ~100 Hz by the load cell, which makes it *less* tolerant of a brownout.
5. The X **endstop is on the toolhead MCU** (`endstop_pin: ^extruder_mcu:PB3`), and homing X uses a
   `trsync` on that MCU. Consequence: the moment the toolhead dies, X homing cannot finish — the
   endstop is a passenger here, not a cause.

### Same signature seen earlier (context, not proof)
* `klippy.log.2026-12-02` (line ~5316): `stepper_x` **and** `stepper_y` `GSTAT 00000005 reset=1
  uv_cp=1(Undervoltage!)` with `gcodein=0` — **no motion at all**, right around klippy reaching
  ready / TMC init. That can be a power-up latch as easily as a real dip, so it does **not** prove a
  motion trigger; it does show the VM rail is not rock-stable.
* Current session (`klippy.log` line 15065): `stepper_z` alone `GSTAT 00000001 reset=1(Reset)` — no
  uv flag, at the point where a move was rejected with "Must home X and Y axes first".

### The CB1 itself power-cycled (this is the bit I need the operator to confirm)
Moonraker counts unclean power losses:
```
Unsafe Shutdown Count: 184  (2026-12-02)  -> 185 (12-02 23:50)  -> 198 (12-04 log start)
Unsafe Shutdown Count: 199  (2026-12-04 12:51:07)   <- CB1 booted at 12:51:01
Unsafe Shutdown Count: 202  (2026-12-04 12:56:13)   <- CB1 booted at 12:56:06
```
So the CB1 lost power **twice in the five minutes around the failure** (and 13 times between
2026-12-02 23:50 and 2026-12-04 12:50). If those are the operator pulling the switch, they are just
troubleshooting. **If the CB1 rebooted on its own, then the whole 24 V/5 V distribution is collapsing
and that is the root cause** — the same event that killed the toolhead.

Boot evidence: `/dev/serial/by-id/usb-Klipper_stm32g431xx_470062000B50475531373820-if00` was created
at boot 12:56 and the current session has been `ready` ever since (no further loss).

**"The printer restarts" — which restart?** Answerable from the logs, and the answer is: **not a
Klipper auto-restart.** `systemctl show klipper -p NRestarts` = **0** and the klippy process
(MainPID 515) has been up since 12:56:11. What actually happened around the failure was
(a) Klipper *went into shutdown* at 12:50:46 and was restarted at 12:50:59 by something outside
klippy itself, and (b) the **CB1 then rebooted at 12:51:01** (Moonraker itself restarted at 12:51:05
and counted the previous shutdown as unsafe). So the operator's "restart" is the **CB1 rebooting /
being power-cycled**, not a Klipper service restart.

---

## 3. Ranked hypotheses

| # | Hypothesis | Confidence | Explains | Falsifier |
|---|---|---|---|---|
| **H1** | **24 V / VM rail collapses at the start of an X move**, taking down TMC5160 charge pumps and the H36's supply together. Root cause is electrical: weak/failing PSU, bad 24 V terminals / DC jack, or a high-resistance/shorting conductor. | **High** | TMC `uv_cp=1` on both drivers; H36 self-powered → USB EOF; the 12:51/12:56 unclean CB1 boots | A clean 24 V trace (min never below ~22 V) during a reproduced X home |
| **H2** | **Toolhead loom / X drag-chain wiring fault**: the 24 V (or 5 V) pair to the H36 is chafed, pinched or loose in a connector, and X travel flexes it. The same wire intermittently shorts/opens and sags the rail. | **High** | X-vs-Y asymmetry; "a few mm then dead"; both symptoms from one fault | Wiggle test / continuity test on the 24 V pair, or an X home that survives with the loom held still |
| **H2b** | **X endstop wiring fault (PB3)** — the lead's suspect #2. The switch is a 2-wire NO to GND on `extruder_mcu:PB3` with the MCU's internal pull-up; nothing in that path is 3V3, so a *normal* actuation cannot brown anything out. It only becomes a killer if the switch lead has **shorted to the 24 V harness** in the drag chain (then the first closure injects 24 V into the toolhead's 3V3 → the G431 resets → USB EOF). | Medium-low | "dies at the first few mm of X travel"; a reset-looking EOF; would also explain a repeated pattern tied to contact | Disconnect the switch connector and repeat one X jog (see T8). If the crash persists without the switch in circuit, H2b is dead |
| **H3** | **X mechanical bind / belt or idler fault** raises motor current until the supply sags. | Medium | UV on X+Y; asymmetry (Y moves the other way) | Hand-push the carriage with drivers off — smooth travel kills it |
| **H4** | **Pure USB signal / camera-header hub problem** (marginal cable, hub, contact resistance) | **Low** — contradicted | A USB fault cannot set TMC undervoltage bits, and the H36 does not take power from VBUS | UV precedes the EOF: already the case here |
| **H5** | **G431 firmware fault / hardfault**, e.g. SWD-pin (PA13 = MOSI) or load-cell driver interaction | **Very low** | — | No MCU shutdown message with a reason; device vanished at the same instant the drivers reported undervoltage |

Why H4/H5 are not "ruled out" but demoted: they cannot produce the driver-side flag. If a later test
shows the H36 dropping **without** any TMC uv event, then H4/H5 (and H2b) move up and the harness /
hub / PA13 path becomes the suspect again.
Note on the version-skew item: the toolhead MCU and host are on the **same** build (v0.14.0-7) and no
protocol/version error appears anywhere in the failure — the skew is on the CB1's own H743 MCU
(v0.13.0-579), which is out of this investigation's scope.

---

## 4. Test plan

### 4.1 Electrical checks — operator, **printer off / unplugged** (do these first)
1. **24 V terminals** at the PSU and at the mainboard/bed distribution: pull-test each screw, look
   for tarnish/heat discolouration. Loose 24 V screws are the classic cause of a sag under load.
2. **Toolhead loom in the X drag chain**: open the chain, inspect the full run for chafe, pinch,
   melted insulation, a screw point or zip-tie cutting the jacket; check the H36's 24 V connector and
   the pins for fretting/backed-out crimps.
3. **Continuity wiggle test** on the loom's 24 V and GND pair while working the chain through its
   travel: any intermittent reading = H2 confirmed.
4. **X motor**: measure phase-to-phase resistance (~1.5-2.5 Ω on this motor) and insulation to
   ground/frame; compare with Y. Also check the X/Y motor connectors at the mainboard.
5. **Mechanics**: with the printer off, push the carriage across the full X travel by hand — feel for
   a bind, grit or a belt/idler problem (H3).

### 4.2 Live checks — operator with a multimeter, one supervised attempt
6. Measure **24 V at the PSU** and **24 V at the H36's input** while jogging X **10 mm** back and
   forth (Mainsail buttons, slow). Write down the **minimum** seen. Below ~22 V = H1 confirmed.
   Also measure +5 V and +3.3 V on the H36 while jogging.
7. Then **one** supervised `G28 X`, with me tailing `klippy.log` over SSH and the meter on 24 V.
   Ordering is the discriminator:
   * 24 V dips **then** `uv_cp` **then** EOF → H1/H2 (supply/loom) confirmed.
   * EOF **with no** `uv_cp` → H4/H5 back in play (then look at the hub/cable/PA13).
   Do **not** repeat it more than once — every attempt resets the TMC5160s mid-move (lost position)
   and stresses the PSU.
8. Wiggle test while idle: on the CB1, `watch -n0.5 "ls /dev/serial/by-id/"` plus `dmesg -w`, and
   work the harness through the X travel by hand (no motor power). A disappearing `ttyACM0` here
   isolates the loom from the motor load.
9. **X endstop / PB3 check (H2b), no homing needed:** unplug the X switch connector at the H36,
   then in the console `SET_KINEMATIC_POSITION X=100 Y=100 Z=20` and a slow 10 mm X jog
   (`G1 X90 F3000`, `G1 X100 F3000`). With the switch out of circuit the pin reads high (NO to GND
   + pull-up = not triggered), so nothing complains. If the crash **disappears** → the switch lead
   is the fault (H2b); if it still dies → the switch is cleared and H1/H2 stand. Then power off and
   re-check the switch lead: continuity PB3↔GND at the connector, **and** PB3↔24 V/5 V (must be
   open) while flexing the head harness. Visually look for the switch wire pinched against the 24 V
   pair in the chain.

### 4.3 Isolation tests (if a spare supply is available)
10. Feed the CB1 from a different 24 V source (or a bench supply) and repeat step 7 → if the crash
    goes away, the printer PSU/24 V distribution is the fault.
11. If the loom permits, feed the H36 from a **separate** 24 V and repeat → separates "loom
    collapses" from "PSU collapses".

### 4.4 Klipper-side checks — within my scope, **no commit**, only with a go-ahead
12. **Read-only sanity (done, no change made):** `run_current: 3` on both TMC5160s with
    `sense_resistor: 0.05`, 64 microsteps, `homing_speed: 90`, `homing_retract_dist: 2`,
    `[printer] max_accel 7310 / max_velocity 1200`, CoreXY. Both motors pulling near 3 A RMS for the
    first time after hours of idle is a real inrush; it should still be well inside a healthy 24 V PSU.
13. **Reversible diagnostic, only with approval:** temporarily drop `run_current` to ~1.5 A and
    `homing_speed` to 30 on X and Y (timestamped backup + restore afterwards, `Live Printer/`
    refreshed, nothing committed). If the crash disappears → load-driven (H1/H3). This is a
    diagnostic, **not** a fix, and must be reverted.
13. **No Klipper config defect is implicated.** Nothing in the config can cause a TMC undervoltage
    flag or an MCU power loss. Do not go chasing a Klipper upgrade: note that the CB1's own H743 MCU
    is on older firmware (v0.13.0-579) than the host (v0.14.0-7) and would need a CAN re-flash after
    any Klipper update — out of scope.

---

## 5. What must not happen next

* No repeated `G28` runs "to see if it happens again" — one supervised attempt maximum.
* Do not re-flash the toolhead, do not change `[mcu extruder_mcu] serial`, do not swap the USB port
  as a "fix" (the evidence says the cable/hub is not the cause; moving it only muddies the trial).
* Do not "fix" the camera/crowsnest errors — the camera is intentionally out.
* If the operator powers the machine off during the work, tell me — it changes the reading of the
  `Unsafe Shutdown Count` (see the question).

## 6. Question for the human (one)

> **At 12:51 and 12:56 today, did you power-cycle the printer yourself, or did the CB1 reboot on its
> own?** The `Unsafe Shutdown Count` went 198 → 199 → 202 across those two boots. If it rebooted by
> itself, the 24 V/5 V distribution is collapsing under load and H1 is confirmed outright — that
> would make the electrical checks (§4.1) mandatory before any further homing.

## 7. Residual risk

* The failure was reproduced exactly once in the available logs; the ranking leans on a single event
  plus one earlier non-motion instance. The test plan is designed to discriminate, not to confirm.
* The 12:51/12:56 boots may be operator-initiated power cuts, in which case they say nothing about
  the supply.
* `uv_cp` can also latch during a slow power-up ramp, so "UV appeared at session start" is weaker
  evidence than "UV appeared at the instant of a move" (which is what happened here).
* Until the electrical check is done, treat any X homing attempt as risky for the TMC5160s, the H36
  and the PSU.

---

# 8. REVISION 2026-12-04b (Order 3b) — the loadcell-push event, and the ranking that changes because of it

Sections §1–§7 are the 12-04a record. Where this section disagrees with them, **this section wins.**
Read-only pass: no config edits, no motion, no push repro, no RESTARTs of my own.

## 8.1 Two corrections to the §1–§7 record

1. **The `Unsafe Shutdown Count` evidence is withdrawn** (operator disclosure via the lead: the
   12:51 / 12:56 CB1 reboots were deliberate power-cycles). My §6 question is answered; the CB1-reboot
   branch of H1/H2 is dead. It also means `NRestarts=0` from §2 was never the contradiction it looked
   like — the operator, not the kernel, was cycling the box.
2. **Inventory correction: there are exactly 2 klippy shutdowns in the whole retained log**
   (`grep -c "Transition to shutdown state"` → `2`, lines 3605 and 15243). Everything in §1–§7 is about
   the first one. The second one had never been looked at, and it is the important one — it is the
   operator's hand push on the toolhead.

## 8.2 What actually happened at 13:22:57 (event 2) — kernel-level facts

The CB1 has **not** rebooted since 12:56:06 (boot 0 `730f770b…`, still current at 13:58 local, `up 55
min`), so this was not a host power event. *All timestamps below are the CB1's own clock* (kernel,
klippy and moonraker agree to the second, which is what the correlation needs) — the operator should
confirm 13:22:57 against his own wall clock, see §8.7. In the kernel ring buffer at that instant:

```
2026-12-04T13:22:57-07:00  usb 8-1.4: USB disconnect, device number 7
2026-12-04T13:22:57-07:00  usb 8-1:   reset full-speed USB device number 2 using ohci-platform
2026-12-04T13:22:58-07:00  usb 8-1.2: new low-speed USB device ... device descriptor read/64, error -62
                          usb 8-1-port2: attempt power cycle  /  unable to enumerate USB device
2026-12-04T13:23:00-07:00  usb 8-1.4: new full-speed USB device number 12 using ohci-platform
2026-12-04T13:23:00-07:00  usb 8-1.4: New USB device found, idVendor=1d50, idProduct=614e, bcdDevice= 1.00
2026-12-04T13:23:00-07:00  usb 8-1.4: Product: stm32g431xx / Manufacturer: Klipper
2026-12-04T13:23:00-07:00  usb 8-1.4: SerialNumber: 470062000B50475531373820
```

(The `8-1.2` lines are summarised, not quoted to the second, because the identical storm is captured at
the 13:23:49 and 13:42:38 re-enumerations — see the "red herring" note in §8.3 before reading anything
into it.)

**`8-1.4` is the H36** (the camera-header hub port it is plugged into, same serial as always). So:
**the toolhead MCU detached from the USB bus by itself and re-attached 3 s later**, on the same port, with
the same firmware (`bcdDevice 1.00`) and the same serial — it never entered the bootloader (that would be
`1d50:606f`).

Corresponding klippy log, in order (lines 15062–15243):

| # | line | content |
|---|---|---|
| 1 | 15062–15063 | `Must home X and Y axes first` ×2 — the operator tried to jog and was refused |
| 2 | 15065–15066 | `TMC 'stepper_z' reports GSTAT: 00000001 reset=1(Reset)` then `00000000` |
| 3 | 15241 | `b'Got EOF when reading from device'` |
| 4 | 15242 | `Timeout with MCU 'extruder_mcu' (eventtime=1241.976483)` |
| 5 | 15243 | `Transition to shutdown state: Lost communication with MCU 'extruder_mcu'` |
| 6 | 15266+ | main MCU stats: `send_seq=5869 receive_seq=5869 bytes_retransmit=0 bytes_invalid=0` |
| 7 | 15470 | the H36 queue shows our own `shutdown` command — i.e. **no MCU-side error string of its own** |

Moonraker then logged `Klippy has shutdown` (13:23:01), and recovery needed more than a soft restart:
`Failed automated reset of MCU 'extruder_mcu'` at 13:23:43; a `FIRMWARE_RESTART` at 13:23:49 finally
re-enumerated the MCU (13:23:52, device 17). A plain klippy `RESTART` at 13:23:37 was not enough.

## 8.3 What event 2 proves, and what it kills

**Proves**

1. **The USB link itself went away** — this is not a Klipper timeout, not a CAN/CRC problem, not
   `trsync`. The device left the bus. Klippy's `EOF → Timeout` is the *consequence*.
2. **The main board was completely healthy throughout.** `bytes_retransmit=0`, `send_seq == receive_seq`,
   and the H743 on bus 5 (`usb 5-1`) shows **no** USB event at 13:22:57 — its only events today are the
   ones each explicit restart causes. So the CB1, the CB1's USB host controllers and the H743 CAN bridge
   were all fine.
3. **No 24 V undervoltage this time.** The only TMC line is `stepper_z reset=1`, and that same line
   appears in event 1 too — it is the Z driver's latched power-on reset bit, not a fresh fault.
   **`stepper_x` and `stepper_y` did not latch `uv_cp` in event 2.** Compare event 1 (lines 3595–3598):
   `stepper_x` and `stepper_y` both `GSTAT 00000005 reset=1(Reset) uv_cp=1(Undervoltage!)`.
4. **Nothing was running.** `gcodein=0`, `print_time` static, no target temperatures, no motion — the
   last thing the machine said was "Must home X and Y axes first".
5. **A static hand push on the toolhead is enough to do it.** This is the single most useful new data
   point in the whole investigation.

**Kills / demotes**

* **The shared-24 V-rail story cannot explain event 2.** With zero motor load the drivers saw no
  undervoltage, yet the toolhead link still dropped. So "PSU/rail collapse" (the 12-04a #1) is at most a
  *co-factor during homing*, not the mechanism.
* **The `8-1.2` low-speed enumeration storm is a red herring — do not chase it.** Same-hub port `8-1.2`
  throws `device descriptor read/64, error -62` → `attempt power cycle` → `unable to enumerate USB
  device` every single time the H36 re-enumerates today, **including the three times that were caused
  deliberately** (13:22:57 the push; 13:23:49 the `FIRMWARE_RESTART`; 13:42:38 my own controlled
  `RESTART` from Order 4). If it were causal it would not appear on a clean restart. It is pre-existing
  noise from another device on that hub. Reproduce with
  `journalctl -k --since "2026-12-04 13:20" | grep "usb 8-1"`.
* **Firmware/hardfault loses almost all of its remaining weight**: the device came back on the same
  firmware with no error string, and the trigger correlates with a physical push, not with anything the
  host did.

**One thing the kernel cannot tell us.** "USB disconnect + re-enumeration" looks identical whether
(a) the *cable/connector* interrupted and the MCU kept running, or (b) the *MCU reset* and its USB
peripheral restarted. Both must be treated as live.

## 8.4 Revised ranking (supersedes the §3 table)

| rank | hypothesis | verdict | why |
|---|---|---|---|
| **AH1** | **Mechanical intermittency in the toolhead USB path** — the H36's USB-C receptacle, the cable through the drag chain, or the plug in the CB1 camera-header port | **High (new #1)** | event 2 is exactly a bus detach + re-attach, with the H743 and the 24 V side untouched. The camera-header port was never designed to carry a toolhead-loom cable that moves. |
| **AH2** | **Mechanical intermittency in the toolhead 24 V feed** (loom 24 V/GND crimps or drag-chain conductors) → the H36's regulator browns out → MCU reset → same USB signature | **High** | indistinguishable from AH1 in the logs; the H36 is self-powered from the loom (100 mA USB descriptor), so a momentary 24 V break resets it. Also the only story that can *unify* event 1 (rail dip under 3 A driver load) with event 2. |
| **AH3** | **Plimsoll / strain-gauge harness fault** — the 5 bridge wires or their 3V3, kinked or shorting against the shroud/frame, loaded directly by a hand push | **Medium (new, specific)** | the trigger *is* a push on the load cell; a 3V3 short on the toolhead collapses its rail and resets the G431. Untested — but it is the item that receives the most mechanical load in event 2. |
| **AH4** | Shared 24 V rail sag / PSU (12-04a H1) | **Medium-low (was High)** | still the best explanation for the X/Y `uv_cp` in event 1, but it **cannot** produce event 2 (no uv_cp, no load). Keep it as a homing-only co-factor. |
| **AH5** | X endstop `PB3` wiring short (12-04a H2b) | **Low (was Medium-low)** | event 2 happened with the head parked and the switch not actuated. Still worth the continuity check during the inspection — but it is not the leading candidate any more. |
| **AH6** | G431 firmware fault / hardfault (12-04a H5) | **Very low** | came back on the same firmware, no MCU error string, trigger is physical |
| — | CB1 reboot / host power (12-04a branch) | **withdrawn** | operator power-cycled deliberately; and boot 0 is continuous across event 2 |

**Honest caveat, stated plainly:** event 1 and event 2 may still be **two different faults** (event 1 =
rail sag under 3 A of driver current during homing; event 2 = mechanical intermittency of the toolhead
harness). AH2 is the only single fault that covers both. Do not assume they are one problem until the
inspection says so.

## 8.5 Sharpened operator inspection card (replaces §4.1 items where they overlap)

**Printer OFF and mains unplugged** for every step except the last.

1. **USB path — all four joints.** (i) the USB-C plug in the H36, (ii) the H36's receptacle (look for a
   cracked shell / a socket lifted off its pads — the toolhead cable pulls on it constantly),
   (iii) the cable inside the drag chain along its **full travel** (pinched at the moving end, jacket
   worn through, tie-wrapped too tight at the chain exit), (iv) the plug in the CB1 camera-header port
   (loose, sagging under the cable's weight). Then **continuity-check the 4 USB conductors
   (VBUS/D-/D+/GND) with a meter while flexing the cable at each end** — do not do this wiggle test live,
   it would just reproduce the failure.
2. **Toolhead 24 V feed.** Crimp pull-test on the 24 V/GND pins at the H36 connector; look for
   discoloration or heat marks on the pins and on the wire; flex the pair through the whole chain travel
   while watching the meter.
3. **Plimsoll harness.** Follow the strain-gauge lead from the toolhead to the H36: no kinks, no strands
   touching the fan shroud / heater block / frame edge, no chafing at the chain exit, module not resting
   against metal. Flex each of the 5 wires while checking continuity **and** check 3V3→GND is not shorted
   intermittently.
4. **Only after 1–3 come back clean:** repeat the push with the meter (or a USB inline power meter)
   attached so we learn *which* supply actually blinked. Do not repeat the bare push test before that —
   every event is another MCU reset on a link that has already dropped three times today.

**A mitigation the operator can choose regardless of findings:** stop running the toolhead USB through
the camera-header port on the loom's own cable. Give it a dedicated, strain-relieved USB run (separate
path, service loop at both ends, anchored so a toolhead push cannot pull on either connector). That port
and that cable routing were not designed for a moving toolhead.

## 8.6 What I did not do

No config edits, no `RESTART`, no motion, no homing, no push test. I read `/dev/serial/by-id` (still
`usb-Klipper_stm32g431xx_470062000B50475531373820-if00 -> ttyACM0`), the kernel ring buffer, `klippy.log`,
`moonraker.log` and one Moonraker object query. My own Order 4 fan measurements were running in the same
window as event 2 (13:15–13:35) but they only issue HTTP queries and heater temperatures — they cannot
detach a USB device — and klippy recorded no gcode, no motion and no errors of mine at 13:22:57.

## 8.7 Question for the human (one, non-blocking)

> **Does 13:22:57 today match the moment you pushed the toolhead / load cell?** (That is the only link
> drop in the log, and the machine had just refused a jog with "Must home X and Y axes first", which is
> exactly when someone would push the head by hand.)
> If yes, the ranking in §8.4 stands as written. Then please run the inspection card in §8.5 — steps
> 1–3 only — and tell me what you find at the USB joints and the 24 V crimps.

## 8.8 Residual risk

* The push correlation rests on one event and on the operator confirming the time (§8.7).
* The logs cannot separate a cable intermittent from an MCU reset, so AH1 and AH2 stay tied at High until
  the meter work is done.
* Event 1's kernel evidence is **unavailable**: the CB1's journal has no records before the 12:51:01
  boot (hour 11 = 1 record; the 12:40–12:52 window is 780 records that all begin at 12:51:01), and that
  session's klippy timestamps come from a clock that was later corrected by NTP. So §1–§7's event-1
  analysis rests on klippy's own log only, as it always did.
* `GSTAT` is a latched, read-clear register and klippy only reads it at shutdown. So "X/Y latched uv_cp"
  is *not* timestamped — it is true that no undervoltage was latched between the last clear and event 2,
  which is why the absence in event 2 is meaningful, but I cannot date event 1's uv_cp to the millisecond.
* Until the inspection is done, treat any X homing **and** any hand-push of the toolhead as able to drop
  the link.

# 8.9 REVISION NOTE 2026-12-04c (Order 5A) — new operator evidence demotes AH3

> Filed as **§8.9** rather than §8.6 because §8.6 ("What I did not do") was already occupied when order
> 5A was written. This is the revision note that order asked for; nothing in §8.1–§8.8 is rewritten.

**New evidence (operator, relayed through the Orchestrator in order 5A):** he **unplugged the Plimsoll
board** and **X homing still crashed.**

**What that proves, and what it costs**

* The crash **survives removal of the entire Plimsoll sub-system** (sensor, its harness, and — with the
  board off the header — the ADS1220's 3V3 draw and SPI activity on the toolhead). AH3 is therefore
  **not necessary** for the homing event → **demoted from Medium to Low** for that event.
* **AH1 (toolhead USB path) and AH2 (toolhead 24 V feed) stay High.** A fault that reproduces with the
  sensor removed lives *upstream* of the sensor, and those two are the only remaining single-fault
  stories that also explain event 2 (the 13:22:57 detach).
* AH4 (shared 24 V rail sag) stays **Medium-low / homing-only co-factor**; AH5 (X endstop PB3 short)
  **Low**; AH6 (G431 hardfault) **Very low**. The §8.4 table otherwise stands.
* **New constraint on every future theory:** any explanation must account for a crash with the Plimsoll
  **disconnected**. Sensor-side shorts, bridge 3V3 consumption, and ADS1220 SPI traffic are excluded as
  the *trigger* (they remain possible as *aggravators* while connected).
* **Caveat, stated plainly:** "unplugged" has not been pinned down to the connector level. If the H36
  itself was also unplugged/replugged around the attempt — and it *is* currently off the bus, see below —
  then AH1/AH2 are immediately back in play, which is exactly why they are not demoted.
* Side fact from the same session, relevant to the load-cell thread: `[load_cell plimsoll]` stays
  **active** in `printer.cfg` and was verified on 2026-12-04 (order 5A, handoff 024) to **not block
  klippy config load** with the board absent. Its pins are all on `extruder_mcu`.