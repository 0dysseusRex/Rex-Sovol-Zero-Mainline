import configparser, io, sys
PULL = r"F:\AionUi\projects\sovol-zero-mainline-klipper\.ai\runbooks\ebb36-can-config\pull-20261213-213529\printer.cfg"
PROP = r"F:\AionUi\projects\sovol-zero-mainline-klipper\.ai\runbooks\ebb36-can-config\printer.cfg.proposed"

def load(p):
    txt = io.open(p, encoding="utf-8").read()
    # Klipper strips the #*# SAVE_CONFIG block and expands includes; mimic just the strip.
    keep = [l for l in txt.splitlines() if not l.startswith("#*#")]
    cp = configparser.RawConfigParser(strict=False, allow_no_value=True,
                                      inline_comment_prefixes=("#", ";"))
    cp.optionxform = str
    cp.read_string("\n".join(keep))
    return cp

a, b = load(PULL), load(PROP)
sa = [s for s in a.sections()]
sb = [s for s in b.sections()]
print("live sections:", len(sa), "proposed:", len(sb))
print("section lists identical:", sa == sb)
if sa != sb:
    print("only live :", [s for s in sa if s not in sb])
    print("only prop :", [s for s in sb if s not in sa])

# per-section option diff (values), ignoring comments
changes = []
for s in sa:
    if s not in sb:
        continue
    oa = dict(a.items(s, raw=True))
    ob = dict(b.items(s, raw=True))
    for k in sorted(set(oa) | set(ob)):
        va, vb = oa.get(k), ob.get(k)
        if va != vb:
            changes.append((s, k, va, vb))
print("\noption-level changes: %d" % len(changes))
for s, k, va, vb in changes:
    print("  [%s] %-28s %r -> %r" % (s, k, va, vb))
