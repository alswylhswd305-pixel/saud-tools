import json,sys
a=json.load(open(sys.argv[1]+r"\analysis.json"))
for w in a:
    if w["window"] in [int(x) for x in sys.argv[2:]]:
        print("w%d" % w["window"], "pres/s", w.get("presents_per_s"))
        for c,tid,nm,st in w.get("threads_top",[])[:6]: print("   %5.1f%%  tid %-6s %-22s %s" % (c,tid,nm or "(unnamed)",st))