import sys,glob,os,json
from PIL import Image, ImageDraw
run=sys.argv[1]; a=json.load(open(os.path.join(run,'analysis.json')))
fs=sorted(glob.glob(os.path.join(run,'frames','*.jpg'))); ts=[int(os.path.basename(f)[2:-4])/1000 for f in fs]
W=Image.new('RGB',(320*5,180*3))
for k,w in enumerate(a[:15]):
    t=w['t_start_s']+15; i=min(range(len(ts)),key=lambda j:abs(ts[j]-t)); im=Image.open(fs[i]).resize((320,180)); ImageDraw.Draw(im).text((4,4),'w%d t=%d'%(w['window'],t),fill=(255,255,0)); W.paste(im,((k%5)*320,(k//5)*180))
W.save(os.path.join(run,'scene_sheet.jpg'))
for w in a: print(w['window'],w['t_start_s'],'dist/s',w['distinct_per_s'],'pres/s',w.get('presents_per_s'),'pres gt25',w['present_interval_ms'].get('gt25'),'max',w['present_interval_ms'].get('max'),'ppu',w['threads_top'][0][0] if w.get('threads_top') else None,'spu',w['threads_top'][1][0] if w.get('threads_top') else None)