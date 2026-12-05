import json,sys
a=json.load(open(sys.argv[1]+r"\analysis.json")); w=a["windows"] if isinstance(a,dict) and "windows" in a else a
for x in w:
    p=x["present_interval_ms"]; s=x["screen_distinct_interval_ms"]
    print("w%d t%.0f pres/s %.2f draws/p %.0f | pres mean %.2f p50 %.2f p95 %.2f p99 %.2f max %.1f >16.7:%d >25:%d >33.4:%d | scr distinct/s %.2f upd/s %.2f scr p99 %.1f max %.1f | top: %s"%(x["window"],x["t_start_s"],x["presents_per_s"],x["draws_per_present_mean"],p["mean"],p["p50"],p["p95"],p["p99"],p["max"],p["gt16_7"],p["gt25"],p["gt33_4"],x["distinct_per_s"],x["updates_per_s"],s["p99"],s["max"],[(t[0],t[2]) for t in x["threads_top"][:3]]))
