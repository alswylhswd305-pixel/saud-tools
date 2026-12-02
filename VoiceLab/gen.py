import time, json, torch, soundfile as sf
from chatterbox.tts import ChatterboxTTS
from chatterbox.mtl_tts import ChatterboxMultilingualTTS
import os
os.makedirs("out", exist_ok=True)
EN = "Good evening, Master Saud. I have taken the liberty of putting your Downloads in proper order. Might there be anything further you require?"
AR = "هلا سعود، خلصت ترتيب التنزيلات، تبيني أسوي شي ثاني؟"
Y, V = "ref-librivox-yearsley.wav", "ref-vctk-p232.wav"
jobs = [
 ("01-yearsley-ex0.5-cfg0.5", Y, 0.5, 0.5),
 ("02-yearsley-ex0.7-cfg0.4", Y, 0.7, 0.4),
 ("03-vctk-p232-ex0.9-cfg0.3", V, 0.9, 0.3),
 ("04-default-ex0.7-cfg0.4", None, 0.7, 0.4),
]
rep = []
t = time.time(); m = ChatterboxTTS.from_pretrained(device="cuda"); load = time.time()-t
torch.manual_seed(0); m.generate("Warm up.", exaggeration=0.5, cfg_weight=0.5)
for name, ref, ex, cfg in jobs:
    torch.manual_seed(42); torch.cuda.reset_peak_memory_stats(); torch.cuda.synchronize(); t=time.time()
    wav = m.generate(EN, audio_prompt_path=ref, exaggeration=ex, cfg_weight=cfg) if ref else m.generate(EN, exaggeration=ex, cfg_weight=cfg)
    torch.cuda.synchronize(); dt=time.time()-t
    sf.write(f"out/{name}.wav", wav.squeeze(0).cpu().numpy(), m.sr)
    r = dict(file=name, ref=ref or "default", exaggeration=ex, cfg_weight=cfg, gen_s=round(dt,2), audio_s=round(wav.shape[-1]/m.sr,2), peak_vram_gb=round(torch.cuda.max_memory_allocated()/1e9,2))
    print(r, flush=True); rep.append(r)
del m; torch.cuda.empty_cache()
t=time.time(); mm = ChatterboxMultilingualTTS.from_pretrained(device="cuda"); load2=time.time()-t
for name, ref, ex, cfg in [("05-arabic-yearsley-ex0.7-cfg0.3", Y, 0.7, 0.3), ("06-arabic-default-ex0.7-cfg0.4", None, 0.7, 0.4)]:
    torch.manual_seed(42); torch.cuda.reset_peak_memory_stats(); torch.cuda.synchronize(); t=time.time()
    kw = dict(language_id="ar", exaggeration=ex, cfg_weight=cfg)
    if ref: kw["audio_prompt_path"]=ref
    wav = mm.generate(AR, **kw)
    torch.cuda.synchronize(); dt=time.time()-t
    sf.write(f"out/{name}.wav", wav.squeeze(0).cpu().numpy(), mm.sr)
    r = dict(file=name, ref=ref or "default", lang="ar", exaggeration=ex, cfg_weight=cfg, gen_s=round(dt,2), audio_s=round(wav.shape[-1]/mm.sr,2), peak_vram_gb=round(torch.cuda.max_memory_allocated()/1e9,2))
    print(r, flush=True); rep.append(r)
json.dump(dict(load_en_s=round(load,1), load_mtl_s=round(load2,1), samples=rep), open("out/_report.json","w",encoding="utf-8"), ensure_ascii=False, indent=1)
print("DONE")
