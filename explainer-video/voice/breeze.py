"""The voice of the Shorts: Breeze TTS 2, cloning one designed voice so that it stays the same.

    python breeze.py speak  <work dir>    in Breeze's environment; BREEZE_APP = folder of the reader's app.py
    python breeze.py cut    <work dir>    in an environment with transformers, librosa and Whisper large-v3-turbo

The work dir holds ref.wav, ref.txt and sentences.json ({video: [sentence, ...]}, from
`node voiceover.js <video> --sentences`). `speak` reads each narration in one go, because a sentence
spoken on its own loses its flow, and writes TAKES takes. `cut` finds the sentences by Whisper's word
times, cuts in the pause between them, transcribes every piece again, and writes the best take whose
sentences all came back word for word to voice/<video>/NN.wav.
"""
import difflib, json, os, re, sys
from pathlib import Path

import numpy as np
import soundfile as sf

MODE, W = sys.argv[1], Path(sys.argv[2])
TAKES, SEED = int(os.environ.get("TAKES", "4")), int(os.environ.get("SEED", "2026"))
STYLE = ("Speak naturally and fluently, credible and convincing, with a quiet spark of enthusiasm. "
         "Like a real person talking to a friend, not like an advert.")
SENTENCES = json.loads((W / "sentences.json").read_text())


def speak():
    os.environ["READER_DATA"] = str(W / "reader-data")
    sys.path.insert(0, os.environ["BREEZE_APP"])
    import app
    app.ENGINE.load()
    if app.ENGINE.error:
        sys.exit(app.ENGINE.error)
    ref = {"instruction": STYLE, "ref_audio_path": str(W / "ref.wav"), "ref_text": (W / "ref.txt").read_text().strip()}
    (W / "takes").mkdir(exist_ok=True)
    videos = list(SENTENCES)
    for take in range(TAKES):
        clips = app.ENGINE.generate([{**ref, "text": " ".join(SENTENCES[v])} for v in videos], SEED + take, 900)
        for v, a in zip(videos, clips):
            sf.write(W / "takes" / f"{v}.{SEED + take}.wav", a, app.SR, subtype="PCM_16")


NUM = {"23": "twenty three", "28": "twenty eight", "7": "seven", "0": "zero", "3": "three", "1": "one"}


def words(s):
    s = re.sub(r"\d+", lambda m: f" {NUM.get(m[0], m[0])} ", s.lower().replace("’", "'").replace("smallworlds", "small worlds"))
    return re.findall(r"[a-z0-9']+", s)


def joined(s):  # "sign-in", "sign in" and "signin" are the same to the ear
    return "".join(words(s)).replace("'", "")


def cut():
    import librosa, torch
    from huggingface_hub import snapshot_download
    from transformers import pipeline
    asr = pipeline("automatic-speech-recognition", dtype=torch.float16, device="cuda",
                   model=snapshot_download("openai/whisper-large-v3-turbo", local_files_only=True))
    kw = {"task": "transcribe", "language": "en"}

    def f0(a, sr):
        f = librosa.yin(librosa.resample(a, orig_sr=sr, target_sr=16000), fmin=60, fmax=350, sr=16000)
        return float(np.median(f))
    ref_audio, ref_sr = sf.read(W / "ref.wav", dtype="float32")
    ref_f0 = f0(ref_audio, ref_sr)

    for video, sents in SENTENCES.items():
        best = None
        for file in sorted((W / "takes").glob(f"{video}.*.wav")):
            a, sr = sf.read(file, dtype="float32")
            low = librosa.resample(a, orig_sr=sr, target_sr=16000)
            got = asr({"raw": low, "sampling_rate": 16000}, generate_kwargs=kw, return_timestamps="word")["chunks"]
            heard = [(w, c["timestamp"]) for c in got for w in words(c["text"])]
            want = [(w, i) for i, s in enumerate(sents) for w in words(s)]
            first, last = {}, {}
            for o in difflib.SequenceMatcher(None, [w for w, _ in want], [w for w, _ in heard], autojunk=False).get_matching_blocks():
                for k in range(o.size):
                    i, (b, e) = want[o.a + k][1], heard[o.b + k][1]
                    first.setdefault(i, b); last[i] = e or b
            if set(first) != set(range(len(sents))):
                print(f"{file.name}: not every sentence was heard"); continue
            # Loudness every 5 ms; the cut goes into the longest quiet stretch near the word times.
            hop = int(sr * 0.005)
            db = 20 * np.log10(librosa.feature.rms(y=a, frame_length=hop * 4, hop_length=hop)[0] + 1e-6)
            quiet = db < np.percentile(db, 95) - 32
            cuts = [0]
            for i in range(1, len(sents)):
                lo, hi = int((min(last[i - 1], first[i]) - 0.35) / 0.005), int((max(last[i - 1], first[i]) + 0.35) / 0.005)
                lo, hi = max(lo, int(cuts[-1] / hop) + 20), min(hi, len(db))
                runs, start = [], None
                for j in range(lo, hi + 1):
                    if j < hi and quiet[j]:
                        start = j if start is None else start
                    elif start is not None:
                        runs.append((j - start, start)); start = None
                n, s = max(runs) if runs else (0, lo + int(np.argmin(db[lo:hi])))
                cuts.append((s + n // 2) * hop)
            cuts.append(len(a))
            pieces, bad = [], []
            for i, s in enumerate(sents):
                p = a[cuts[i]:cuts[i + 1]]
                loud = np.flatnonzero(db[cuts[i] // hop:cuts[i + 1] // hop] > np.percentile(db, 95) - 38)
                b, e = max(0, loud[0] * hop - int(0.04 * sr)), min(len(p), loud[-1] * hop + int(0.09 * sr))
                p = p[b:e].copy(); n = int(0.012 * sr)
                p[:n] *= np.linspace(0, 1, n); p[-n:] *= np.linspace(1, 0, n)
                pieces.append(p)
            pad = np.zeros(8000, dtype=np.float32)
            texts = asr([{"raw": np.concatenate([pad, librosa.resample(p, orig_sr=sr, target_sr=16000), pad]), "sampling_rate": 16000}
                         for p in pieces], generate_kwargs=kw, batch_size=16)
            bad = [(s, t["text"].strip()) for s, t in zip(sents, texts) if joined(s) != joined(t["text"])]
            pitch = f0(a, sr); secs = sum(map(len, pieces)) / sr
            off = abs(12 * np.log2(pitch / ref_f0))
            print(f"{file.name}: {secs:.1f} s spoken, pitch {pitch:.0f} Hz (reference {ref_f0:.0f}), {len(bad)} differ {bad}", flush=True)
            if best is None or (len(bad), off) < best[0]:
                best = ((len(bad), off), file.name, pieces, sr)
        if best is None:
            sys.exit(f"{video}: no usable take, try another SEED")
        out = W / "voice" / video
        out.mkdir(parents=True, exist_ok=True)
        for i, p in enumerate(best[2]):
            sf.write(out / f"{i:02d}.wav", p, best[3], subtype="PCM_16")
        (out / "sentences.json").write_text(json.dumps(sents))
        print(f"==> {video}: {best[1]}, {best[0][0]} sentences differ", flush=True)


{"speak": speak, "cut": cut}[MODE]()
