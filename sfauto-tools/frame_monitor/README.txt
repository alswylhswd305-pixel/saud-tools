frame_monitor (stdlib only). Files: frame_monitor.py, START_frame_monitor.bat, logs\ (spike CSVs), test_output\ (offline test).
Live: START_frame_monitor.bat. Replay: --replay --frames X_frames.csv [--stderr X_stderr.log] --speed 20.
Headless spike CSV only: --nogui --replay --frames ... --csv out.csv.  PNG render (any machine with Pillow): --png out.png --at SECONDS.
Needs the 1810frametimec build's per-frame CSV (FRAMELOG=1). Real FPS = real per-frame rows in the last 1000 ms of game time; flips are not used.
