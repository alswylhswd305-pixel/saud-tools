import json,sys
a=json.load(open(sys.argv[1]+r"\analysis.json"))
for w in a:
    if w["window"] in [int(x) for x in sys.argv[2:]]:
        pi=w.get("present_interval_ms",{}); sc=w["screen_distinct_interval_ms"]
        print("w%d t=%s upd/s %s dist/s %s | present n=%s mean %s p50 %s p95 %s p99 %s max %s | >16.7:%s >25:%s >33.4:%s | draws/pres %s zero-draw %s | screen mean %s p95 %s p99 %s max %s pattern %s" % (w["window"],w["t_start_s"],w["updates_per_s"],w["distinct_per_s"],pi.get("n"),pi.get("mean"),pi.get("p50"),pi.get("p95"),pi.get("p99"),pi.get("max"),pi.get("gt16_7"),pi.get("gt25"),pi.get("gt33_4"),w.get("draws_per_present_mean"),w.get("presents_with_0_draws"),sc.get("mean"),sc.get("p95"),sc.get("p99"),sc.get("max"),w.get("pattern_refreshes")))