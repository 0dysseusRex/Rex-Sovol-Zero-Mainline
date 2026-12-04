# 019 — Coding → Orchestrator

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
