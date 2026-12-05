import csv,json
from pathlib import Path
p=Path(__file__).parent/'demo'; p.mkdir(exist_ok=True)
settings={'resolution':'3840x2160','frame_generation':False,'spu_mode':'mixed','scene':'Okehazama replay','refresh_hz':120,'vsync':True}
runs=[]
for name,mod,pattern in [('baseline',{},[8,25.333333]),('resolution_1080p',{'resolution':'1920x1080'},[9,24.333333]),('spu_native_trial',{'spu_mode':'native'},[16,17.333333]),('fg_trial',{'frame_generation':True},[8,25.333333])]:
    with (p/(name+'.csv')).open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['Application','ProcessID','SwapChainAddress','TimeInMs','MsBetweenPresents','MsBetweenDisplayChange','Dropped','FrameType']); t=0
        for i in range(3900):
            d=pattern[i%2]; t+=d; w.writerow(['SAUD_PS3_BLJM60313.exe',123,'0x1',t,16.666667,d,0,'Application'])
    runs.append(dict(name=name,presentmon=name+'.csv',target_fps=60,settings=settings|mod))
(p/'manifest.json').write_text(json.dumps(dict(synthetic=True,runs=runs),indent=2))
