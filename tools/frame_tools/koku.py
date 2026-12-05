import sys,glob,os
from PIL import Image, ImageDraw
run=sys.argv[1]; out=sys.argv[2]; sel=[float(x) for x in sys.argv[3:]]
fs=sorted(glob.glob(os.path.join(run,'frames','*.jpg'))); ts=[int(os.path.basename(f)[2:-4])/1000 for f in fs]
cols=4; rows=(len(sel)+cols-1)//cols
W=Image.new('RGB',(240*cols,100*rows))
for k,t in enumerate(sel):
    i=min(range(len(ts)),key=lambda j:abs(ts[j]-t)); im=Image.open(fs[i]); w,h=im.size
    c=im.crop((int(w*0.72),int(h*0.78),w,h)).resize((240,100)); ImageDraw.Draw(c).text((3,3),'t=%.1f'%ts[i],fill=(0,255,0)); W.paste(c,((k%cols)*240,(k//cols)*100))
W.save(out)