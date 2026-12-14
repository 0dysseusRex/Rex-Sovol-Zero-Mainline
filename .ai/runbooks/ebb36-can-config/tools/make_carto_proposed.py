import io, os, difflib, hashlib
PULL = r"F:\AionUi\projects\sovol-zero-mainline-klipper\.ai\runbooks\ebb36-can-config\pull-20261213-213529"
OUT = r"F:\AionUi\projects\sovol-zero-mainline-klipper\.ai\runbooks\ebb36-can-config"
src = io.open(os.path.join(PULL, "cartographer.cfg"), encoding="utf-8", newline="").read()

old = """[mcu scanner]
# Cartographer V4 on the CB1 internal USB2 header: it is its own USB MCU.
# Fit the board, then take the path from:  ls /dev/serial/by-id/
serial: /dev/serial/by-id/usb-Klipper_stm32g431xx_4F0028001850303655333520-if00
#canbus_uuid:
"""
new = """[mcu scanner]
# Cartographer V4. ONE TRANSPORT ONLY -- never both lines active at once.
#
# 2026-12-13: the V4 is STILL USB and that is fine in this window (the toolhead
# went CAN, the probe did not). CAN is a LATER, SEPARATE window: the V4 has no
# canbus_uuid yet, so the placeholder below MUST stay commented.
#
# DO-ENABLE-AFTER-V4-CAN-FLASH -- exactly, in this order:
#   1. flash the V4 to CAN (its USB-C stays unplugged afterwards)
#   2. read its uuid:
#        ~/klippy-env/bin/python ~/klipper/scripts/canbus_query.py can0
#   3. replace <V4-UUID-UNKNOWN> with that uuid, then comment the serial line
#      and uncomment the canbus_uuid line -- i.e. two lines swapped, nothing else
#   4. restart klipper (full service restart, not FIRMWARE_RESTART)
# Klippy WILL FAIL TO START if canbus_uuid is set to a uuid that is not on the
# bus, and ALSO if both serial: and canbus_uuid: are active. That is the only
# legal edit to this file: every other byte stays as it is, including the
# [bed_mesh] geometry and the SAVE_CONFIG [scanner model default] block that
# lives in printer.cfg (it is transport-independent).
serial: /dev/serial/by-id/usb-Klipper_stm32g431xx_4F0028001850303655333520-if00
#canbus_uuid: <V4-UUID-UNKNOWN>   # DO-ENABLE-AFTER-V4-CAN-FLASH
"""
assert src.count(old) == 1, src.count(old)
text = src.replace(old, new)
dest = os.path.join(OUT, "cartographer.cfg.proposed")
io.open(dest, "w", encoding="utf-8", newline="\n").write(text)
diff = difflib.unified_diff(src.splitlines(True), text.splitlines(True),
                            fromfile="cartographer.cfg (live, sha256 22b052eb..., 4282 B)",
                            tofile="cartographer.cfg.proposed", n=2)
io.open(os.path.join(OUT, "cartographer.cfg.proposed.diff"), "w",
        encoding="utf-8", newline="\n").writelines(diff)
print("bytes:", len(text.encode()), "sha256:", hashlib.sha256(text.encode()).hexdigest())

# machine check: proposed printer.cfg must still contain every SAVE_CONFIG line
live = io.open(os.path.join(PULL, "printer.cfg"), encoding="utf-8", newline="").read()
prop = io.open(os.path.join(OUT, "printer.cfg.proposed"), encoding="utf-8", newline="").read()
save_live = [l for l in live.splitlines() if l.startswith("#*#")]
save_prop = [l for l in prop.splitlines() if l.startswith("#*#")]
print("SAVE_CONFIG lines live=%d proposed=%d identical=%s"
      % (len(save_live), len(save_prop), save_live == save_prop))
print("scanner model line preserved:",
      any("model_fw_version" in l for l in save_prop))
