"""The voice of the Shorts: Breeze TTS 2, cloning one designed voice so that it stays the same.

    python breeze.py speak  <work dir>    in Breeze's environment; BREEZE_APP = folder of the reader's app.py
    python breeze.py cut    <work dir> [name ...]    in an environment with transformers, librosa and Whisper large-v3-turbo

The work dir holds ref.wav, ref.txt and sentences.json ({name: [sentence, ...]}, from
`node voiceover.js <video> --sentences`). `speak` reads each narration in one go, because a sentence
spoken on its own loses its flow, and writes TAKES takes. `cut` finds the sentences by Whisper's word
times, cuts in the pause between them, transcribes every piece again, and writes the best take whose
sentences all came back word for word to voice/<name>/NN.wav.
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
if sys.argv[3:]:  # only these names, to share the work between processes
    SENTENCES = {k: v for k, v in SENTENCES.items() if k in sys.argv[3:]}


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
    # Many texts in one batch are far quicker than one batch per take; the longest first, 16 fit into 24 GB.
    jobs = sorted(((v, t) for v in videos for t in range(TAKES)), key=lambda j: -len(" ".join(SENTENCES[j[0]])))
    for k in range(0, len(jobs), 16):
        part = jobs[k:k + 16]
        longest = len(" ".join(SENTENCES[part[0][0]]))
        clips = app.ENGINE.generate([{**ref, "text": " ".join(SENTENCES[v])} for v, _ in part], SEED + k,
                                    min(1500, int(longest / 9 * 12.5) + 60))
        for (v, t), a in zip(part, clips):
            sf.write(W / "takes" / f"{v}.{t}.wav", a, app.SR, subtype="PCM_16")


ONES = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
TENS = "twenty thirty forty fifty sixty seventy eighty ninety".split()


def number(d):
    n = int(d)
    return ONES[n] if n < 20 else (TENS[n // 10 - 2] + (" " + ONES[n % 10] if n % 10 else "")) if n < 100 else d


def words(s):
    s = re.sub(r"€(\d+)", r"\1 euros", s)
    s = re.sub(r"\d+", lambda m: f" {number(m[0])} ", s.lower().replace("’", "'").replace("smallworlds", "small worlds").replace("neighborhood", "neighbourhood"))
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
            # Whisper's times are rough: search widely first, more closely if a sentence came out wrong.
            tries = []
            for near in (0.35, 0.2, 0.1, 0.05):
                cuts, tight = [0], []
                for i in range(1, len(sents)):
                    lo, hi = int((min(last[i - 1], first[i]) - near) / 0.005), int((max(last[i - 1], first[i]) + near) / 0.005)
                    lo = max(lo, int(cuts[-1] / hop) + 20); hi = min(max(hi, lo + 2), len(db))
                    runs, start = [], None
                    for j in range(lo, hi + 1):
                        if j < hi and quiet[j]:
                            start = j if start is None else start
                        elif start is not None:
                            runs.append((j - start, start)); start = None
                    n, s = max(runs) if runs else (0, lo + int(np.argmin(db[lo:hi])))
                    cuts.append((s + n // 2) * hop)
                    if n < 12:  # under 60 ms: the voice runs on, so this place gets no trimming and no pause
                        tight.append(i)
                cuts.append(len(a))
                pieces = []
                for i, s in enumerate(sents):
                    p = a[cuts[i]:cuts[i + 1]]
                    loud = np.flatnonzero(db[cuts[i] // hop:cuts[i + 1] // hop] > np.percentile(db, 95) - 38)
                    b, e = max(0, loud[0] * hop - int(0.04 * sr)), min(len(p), loud[-1] * hop + int(0.09 * sr))
                    b, e = 0 if i in tight else b, len(p) if i + 1 in tight else e
                    p = p[b:e].copy(); n = int(0.012 * sr)
                    if i not in tight:
                        p[:n] *= np.linspace(0, 1, n)
                    if i + 1 not in tight:
                        p[-n:] *= np.linspace(1, 0, n)
                    pieces.append(p)
                pad = np.zeros(8000, dtype=np.float32)
                texts = asr([{"raw": np.concatenate([pad, librosa.resample(p, orig_sr=sr, target_sr=16000), pad]), "sampling_rate": 16000}
                             for p in pieces], generate_kwargs=kw, batch_size=16)
                bad = [(s, t["text"].strip()) for s, t in zip(sents, texts) if joined(s) != joined(t["text"])]
                tries.append((len(bad), len(tight), len(tries), bad, pieces, tight))
                if not bad and not tight:
                    break
            _, _, _, bad, pieces, tight = min(tries, key=lambda t: t[:3])
            pitch = f0(a, sr); secs = sum(map(len, pieces)) / sr
            off = abs(12 * np.log2(pitch / ref_f0))
            print(f"{file.name}: {secs:.1f} s spoken, pitch {pitch:.0f} Hz (reference {ref_f0:.0f}), {len(bad)} differ {bad}, {len(tight)} without a pause {[sents[i] for i in tight]}", flush=True)
            if best is None or (len(bad), len(tight), off) < best[0]:
                best = ((len(bad), len(tight), off), file.name, pieces, sr, tight)
        if best is None:
            sys.exit(f"{video}: no usable take, try another SEED")
        out = W / "voice" / video
        out.mkdir(parents=True, exist_ok=True)
        for i, p in enumerate(best[2]):
            sf.write(out / f"{i:02d}.wav", p, best[3], subtype="PCM_16")
        (out / "sentences.json").write_text(json.dumps(sents))
        (out / "tight.json").write_text(json.dumps(best[4]))
        print(f"==> {video}: {best[1]}, {best[0][0]} sentences differ, {best[0][1]} without a pause", flush=True)


{"speak": speak, "cut": cut}[MODE]()
