# Explainer videos

SmallWorlds' explainer videos (1920×1080, 24 fps, English), made entirely in
JavaScript: GSAP scenes captured frame by frame through Playwright, an offline
voice (Kokoro through sherpa-onnx), and ffmpeg for the final mux.

| Video | Folder | For |
|---|---|---|
| Your community's own digital world (about 4:40) | `videos/overview/` | anyone new to SmallWorlds |
| Operating a SmallWorlds cluster, episodes 1–4 | planned | operators |

```bash
npm install                      # GSAP and the speech synthesis (sherpa-onnx)
node voiceover.js overview       # script -> build/overview/narration.wav, timeline, out/overview.en.srt
node render.js overview          # frames + narration -> out/overview.mp4
node render.js overview --stills 42,96.5   # single frames -> build/overview/stills/
```

Requirements: `ffmpeg`, Playwright with Chromium from `../e2e-tests` (`npm ci`
there), and the voice model `kokoro-en-v0_19` from the sherpa-onnx releases
("tts-models"), unpacked under `build/model/`.

- `videos/<video>/script.js` — the narration, one entry per spoken line. `scene`
  and `part` are what the animations sync to; `say` spells a line for the voice;
  `pause` and `hold` add silence before or after a line. **This file is the text
  of the video**: change it, then run both commands again.
- `videos/<video>/scenes-*.js` — the scenes. Every frame is a pure function of
  time (`window.seek(t)`): `videos/<video>/index.html?t=42` shows second 42 in a
  browser, `?play` plays it (without sound). Animations are placed on spoken
  sentences and words (`cue`, `sent`, `word` in `src/core.js`), so they follow the
  narration when its text or pace changes.
- `src/` — what every video shares: the timeline, background, icons, logo,
  painters for photos and QR codes, the chapter bar.

Decisions: voice `bm_george` at speed 1.0, synthesised sentence by sentence with
pauses of 0.4 s after a fragment of up to three words, 0.6 s after a sentence and
1.2 s between scenes; no music; the narration says what SmallWorlds gives rather
than what it is against. App windows are stylized, not screenshots. Rendered MP4s
are not committed (`out/*.mp4` is ignored); the subtitles are.
