import json, sys, numpy as np
for f in sys.argv[1:]:
    r = json.load(open(f)); a = np.array(r, float)   # i,secs,fps,late,late50,max,interp,hps,smc,late_ref
    mx, smc, secs, interp = a[:,5], a[:,8], a[:,1], a[:,6]
    big = mx > 500
    print(f.split("\\")[-2][:28], "segments", len(a), "interp total", int(interp.sum()), "smc total", int(smc.sum()))
    print("   stall segments (max interval >500 ms): n=%d, smc in them=%d (%.2f/seg), smc in other segs=%d over %d segs (%.2f/seg)" % (big.sum(), smc[big].sum(), smc[big].mean() if big.any() else 0, smc[~big].sum(), (~big).sum(), smc[~big].mean()))
    print("   corr(smc, max interval)=%.2f" % np.corrcoef(smc, mx)[0,1])