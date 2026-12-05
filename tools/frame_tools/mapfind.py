import re
m = r"C:\Users\souds\Documents\Codex\SAUD_PS3_AutoConverter_work\BLJM60313\build\SAUD_PS3_BLJM60313.map"
syms = {}
for l in open(m, errors="replace"):
    mm = re.match(r"\s*0001:[0-9a-f]+\s+(\S+)\s+([0-9a-f]{16})\s", l)
    if mm: syms.setdefault(int(mm.group(2), 16), mm.group(1))
print(len(syms))
d = {"spurs kernel": 0x2c0, "spu job": 0x6710, "unnamed": 0x69220}
ks = sorted(syms)
S = set(ks); hits = []
for a in ks:
    if (a + 0x2c0) in S and (a + 0x6710) in S and (a + 0x69220) in S: hits.append(a)
for a in hits[:5]:
    print(hex(a), syms[a], "|", syms[a + 0x2c0], "|", syms[a + 0x6710], "|", syms[a + 0x69220])