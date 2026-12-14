import hashlib, io, os, re, sys

PULL = r"F:\AionUi\projects\sovol-zero-mainline-klipper\.ai\runbooks\ebb36-can-config\pull-20261213-213529"
raw_path = os.path.join(PULL, "live-capture-raw.txt")
raw = io.open(raw_path, encoding="utf-8-sig").read()

# drop the local wrapper banner line(s) if present
lines = raw.split("\n")
if lines and lines[0].startswith("=== $ bash -s"):
    lines = lines[1:]
raw = "\n".join(lines)

EXPECT = {
    "printer.cfg": "6263e5de",
    "cartographer.cfg": "22b052eb",
    "probe_pressure.cfg": "fa8e0c47",
    "Macro.cfg": "d6f70567",
}

for name in ("printer.cfg", "cartographer.cfg", "probe_pressure.cfg", "Macro.cfg"):
    begin = "===== FILE: %s =====" % name
    end = "===== EOF: %s =====" % name
    i = raw.find(begin)
    j = raw.find(end)
    if i < 0 or j < 0:
        print("MISSING markers for", name, i, j)
        continue
    body = raw[i + len(begin): j]
    body = body.lstrip("\n")
    if not body.endswith("\n"):
        body += "\n"
    out = os.path.join(PULL, name)
    with io.open(out, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(body)
    b = body.encode("utf-8")
    h = hashlib.sha256(b).hexdigest()
    local = os.path.basename(out)
    print("%-20s %7d bytes  sha256=%s  expected-prefix=%s  %s"
          % (local, len(b), h[:16], EXPECT[name],
             "MATCH" if h.startswith(EXPECT[name]) else "DRIFT/ENCODING-CHECK"))
