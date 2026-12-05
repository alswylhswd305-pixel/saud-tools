import sys,glob,os
from PIL import Image, ImageDraw
run=sys.argv[1]; sel=[float(x) for x in sys.argv[3:]]
fs=sorted(glob.glob(os.path.join(run,'frames','*.jpg'))); ts=[int(os.path.basename(f)[2:-4])/1000 for f in fs]
cols=4; rows=(len(sel)+cols-1)//cols
W=Image.new('RGB',(320*cols,180*rows))
for k,t in enumerate(sel):
    i=min(range(len(ts)),key=lambda j:abs(ts[j]-t)); im=Image.open(fs[i]).resize((320,180)); ImageDraw.Draw(im).text((4,4),'t=%.0f'%ts[i],fill=(255,255,0)); W.paste(im,((k%cols)*320,(k//cols)*180))
W.save(sys.argv[2])