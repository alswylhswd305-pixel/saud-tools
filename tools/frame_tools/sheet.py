import sys
from PIL import Image
out=sys.argv[1]; ims=sys.argv[2:]; n=len(ims); cols=min(n,3); rows=(n+cols-1)//cols
W=Image.new("RGB",(427*cols,240*rows))
for k,p in enumerate(ims): W.paste(Image.open(p).resize((427,240)),((k%cols)*427,(k//cols)*240))
W.save(out)