#!/usr/bin/env python3
"""Verify a merged "katapult bootloader + klipper app" image for the H36 Combo V2.

Layout produced by the build (see README.md in this directory):

    0x08000000 +-------------------+  <-- katapult bootloader (linked @ 0x08000000)
               | katapult.bin      |
    0x08002000 +-------------------+  <-- 8 KiB application window
               | 0xFF padding      |
               | klipper.bin       |  <-- linked @ 0x08002000 (8 KiB bootloader offset)
               +-------------------+

Usage:  python3 verify_unified_bin.py <image.bin> [--boot <katapult.bin>] [--app <klipper.bin>]

Exit code 0 = image is structurally flashable, 1 = problem found.
"""
import sys

FLASH_BASE = 0x08000000
FLASH_SIZE = 128 * 1024          # STM32G431CB = 128 KiB
RAM_BASE = 0x20000000
RAM_SIZE = 32 * 1024             # STM32G431CB = 32 KiB
APP_OFFSET = 0x2000              # 8 KiB bootloader window


def rd32(b, off):
    return int.from_bytes(b[off:off + 4], "little")


def check_vectors(img, base, lo, hi, label, errors):
    """A Cortex-M image starts with {stack pointer, reset vector}."""
    sp = rd32(img, base)
    rv = rd32(img, base + 4)
    if not (RAM_BASE < sp <= RAM_BASE + RAM_SIZE):
        errors.append(f"{label}: initial SP 0x{sp:08X} outside SRAM 0x{RAM_BASE:08X}-0x{RAM_BASE+RAM_SIZE:08X}")
    if not (lo <= rv < hi) or (rv & 1) == 0:
        errors.append(f"{label}: reset vector 0x{rv:08X} not a Thumb address inside 0x{lo:08X}-0x{hi:08X}")
    return sp, rv


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    path = argv[1]
    boot_path = app_path = None
    if "--boot" in argv:
        boot_path = argv[argv.index("--boot") + 1]
    if "--app" in argv:
        app_path = argv[argv.index("--app") + 1]

    img = open(path, "rb").read()
    errors = []

    print(f"image            : {path}")
    print(f"size             : {len(img)} bytes")

    if len(img) <= APP_OFFSET:
        errors.append(f"image is only {len(img)} bytes, no application past 0x{APP_OFFSET:X}")
    if FLASH_BASE + len(img) > FLASH_BASE + FLASH_SIZE:
        errors.append(f"image overflows {FLASH_SIZE // 1024} KiB flash")

    # --- bootloader half ---
    sp, rv = check_vectors(img, 0, FLASH_BASE, FLASH_BASE + APP_OFFSET, "bootloader", errors)
    print(f"bootloader SP    : 0x{sp:08X}")
    print(f"bootloader reset : 0x{rv:08X}")

    # --- application half ---
    if len(img) > APP_OFFSET:
        sp, rv = check_vectors(img, APP_OFFSET, FLASH_BASE + APP_OFFSET,
                               FLASH_BASE + len(img), "application", errors)
        print(f"application SP   : 0x{sp:08X}")
        print(f"application reset: 0x{rv:08X}")

        # everything between the end of the bootloader payload and 0x2000 must be erased
        tail = img[APP_OFFSET - 256:APP_OFFSET]
        if any(b != 0xFF for b in tail):
            errors.append("last 256 bytes before 0x2000 are not 0xFF (padding/overlap problem)")
        else:
            print("padding          : 0xFF up to 0x2000 (no bootloader overrun)")

    if boot_path:
        boot = open(boot_path, "rb").read()
        ok = len(boot) <= APP_OFFSET and img[:len(boot)] == boot
        print(f"bootloader match : {'OK' if ok else 'MISMATCH'} ({len(boot)} bytes)")
        if not ok:
            errors.append("katapult.bin is not the leading bytes of the image (or is larger than 8 KiB)")
        if len(boot) > APP_OFFSET:
            errors.append(f"katapult.bin is {len(boot)} bytes and does not fit the 8 KiB window")
        else:
            print(f"bootloader room  : {APP_OFFSET - len(boot)} bytes free of {APP_OFFSET}")

    if app_path:
        app = open(app_path, "rb").read()
        ok = img[APP_OFFSET:APP_OFFSET + len(app)] == app
        print(f"application match: {'OK' if ok else 'MISMATCH'} ({len(app)} bytes @ 0x{FLASH_BASE + APP_OFFSET:08X})")
        if not ok:
            errors.append("klipper.bin is not located at offset 0x2000")

    end = FLASH_BASE + len(img)
    print(f"flash range      : 0x{FLASH_BASE:08X} .. 0x{end:08X}  ({(end - FLASH_BASE) / 1024:.1f} KiB "
          f"of {FLASH_SIZE // 1024} KiB)")

    if errors:
        print("\nFAIL")
        for e in errors:
            print("  - " + e)
        return 1
    print("\nPASS - image layout is consistent")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
