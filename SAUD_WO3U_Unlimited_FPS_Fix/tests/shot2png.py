# shot2png.py NAME [maxw] -- convert sandbox_game\shots\NAME.bmp to tests\shots\NAME.png (downscaled for viewing)
import os, sys
from PIL import Image
D = r"C:\Users\souds\Documents\Codex\SAUD_WO3U_Unlimited_FPS_Fix"
n = sys.argv[1]; mw = int(sys.argv[2]) if len(sys.argv) > 2 else 1280
im = Image.open(os.path.join(D, 'sandbox_game', 'shots', n + '.bmp')); im.thumbnail((mw, mw))
os.makedirs(os.path.join(D, 'tests', 'shots'), exist_ok=True)
out = os.path.join(D, 'tests', 'shots', n + '.png'); im.save(out); print(out, im.size)
