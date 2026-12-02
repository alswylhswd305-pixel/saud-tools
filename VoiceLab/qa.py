import glob, numpy as np, librosa, torch
from transformers import pipeline
asr = pipeline("automatic-speech-recognition", model="openai/whisper-small", device=0)
for f in sorted(glob.glob("out/*.wav")):
    y, sr = librosa.load(f, sr=16000)
    f0,_,_ = librosa.pyin(y, fmin=60, fmax=400, sr=sr)
    lang = "arabic" if "arabic" in f else "english"
    t = asr(y, generate_kwargs={"language": lang})["text"]
    print(f, "median_f0=%.0fHz" % np.nanmedian(f0), "|", t)
