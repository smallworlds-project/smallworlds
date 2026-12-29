# Explainer videos

SmallWorlds' explainer videos (1920×1080, 24 fps, English), made entirely in
JavaScript: GSAP scenes captured frame by frame through Playwright, an offline
voice (Kokoro through sherpa-onnx), and ffmpeg for the final mux.

| Video | Folder | For |
|---|---|---|
| [Your community's own digital world](https://www.youtube.com/watch?v=SlmCuCO0QyM) (4:38) | `videos/overview/` | anyone new to SmallWorlds |
| Operating a SmallWorlds cluster — [1. How it is built and installed](https://www.youtube.com/watch?v=UUzfy5GgXNU) (3:21) | `videos/ops1-built/` | operators |
| … [2. Members, data and safety](https://www.youtube.com/watch?v=14mJ1rjMlj0) (2:31) | `videos/ops2-safety/` | operators |
| … [3. Updates you decide on](https://www.youtube.com/watch?v=YR_JC0546Yg) (2:43) | `videos/ops3-updates/` | operators |
| … [4. A community without internet](https://www.youtube.com/watch?v=3pfuS2prmjk) (1:57) | `videos/ops4-offline/` | operators |

Seven YouTube Shorts (vertical, 1080×1920, 30 fps, captions burnt into the picture). The first four
lead to the overview, the last three to trying it (they end on the two commands):

| Short | Folder | For |
|---|---|---|
| Where do your family photos live? (0:34) | `videos/short1-photos/` | anyone |
| Imagine never needing a password again (0:43) | `videos/short2-passkey/` | future members |
| The internet is gone. Our photos are still here. (0:42) | `videos/short3-offline/` | families, the preparedness-minded |
| Self-hosting is fun. Until you press update. (0:44) | `videos/short4-update/` | self-hosters |
| This is not Google Photos. (0:31) | `videos/short5-notgoogle/` | anyone |
| What can one single server run? (0:34) | `videos/short6-oneserver/` | self-hosters |
| Build your own cloud with one command (0:40) | `videos/short7-build/` | people who want to try it |

Published on the [SmallWorlds YouTube channel](https://www.youtube.com/@SmallWorlds-j3q), with the subtitles from `out/`.

```bash
npm install                      # GSAP and the speech synthesis (sherpa-onnx)
node voiceover.js overview       # script -> build/overview/narration.wav, timeline, out/overview.en.srt
node render.js overview          # frames + narration -> out/overview.mp4
node render.js overview --stills 42,96.5   # single frames -> build/overview/stills/
```

Requirements: `ffmpeg`, Playwright with Chromium from `../e2e-tests` (`npm ci`
there), and from the sherpa-onnx releases ("tts-models") the voice model
`kokoro-en-v0_19`, unpacked under `build/model/`, and the English lexicon
`lexicon-en-us.txt` beside it (`build/model/lexicon-en-us.txt`). Since
sherpa-onnx 2 the phonemes come from that lexicon, not from espeak-ng: a word it
does not know would be left out of the speech. `voiceover.js` therefore stops on
one: write its phonemes into `lexicon-extra.txt` (in the lexicon's own notation), or
spell it for the voice with `say`. Listen to every new narration.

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
  painters for photos and QR codes, the chapter bar; for the operator series also
  the episode sting (`series.js`) and a browser window that frames real
  screenshots (`shot.js`).
- A **Short** has `short: true` in its `script.js`: `voiceover.js` then uses shorter
  pauses, 30 fps and a 1080×1920 picture. `src/short.js` adds the captions and the
  end card, `src/short.css` the layout. YouTube's own buttons cover the bottom fifth
  and the lower right edge, so nothing important goes there. The first frame already
  shows the hook. Shorts 1–4 and 7 reuse the screenshots of the operator series.
  `tryCard()` is the closing scene that shows the two commands.
- **Every Short opens with the spoken slogan "Who owns your digital life?"** (`part: 'slogan'`) while the
  picture already shows its own headline. It is one recording for all of them: after speaking a Short
  again, put the same `00.wav` back.
- **The voice of the Shorts** is not Kokoro but a designed voice (a British man in his forties, warm and
  relaxed) from [Breeze TTS 2](https://huggingface.co/BreezeBlue/Breeze-TTS-2), which needs a GPU with
  12 GB. `voice/breeze.py` speaks each narration in one go, always cloning the same reference clip, then
  cuts it into sentences and has Whisper check every one. Collect the text with
  `node voiceover.js <short> --sentences`, put the result (`voice/<short>/`) in `build/<short>/voice/`,
  then run `voiceover.js` and `render.js` as usual. The voice says "Small Worlds" in two words, so write
  it that way in the text it gets and back again in the `sentences.json` it returns. The reference clip
  is not in git; `VOICE=kokoro` still gives a Short without any of this. **Breeze's weights and what they
  speak are for non-commercial use only**: no advertising, sponsoring or monetisation of these videos
  without a licence from BreezeBlue, and name the model in the video's description.
- **What dates a Short:** short 6 names the versions and the number of components Ring 0
  ran on 2026-12-29, and shows the public board of that day; check `ring0.json` before
  rendering it again. Short 5 shows the real applications in those versions, run from their
  images on a workstation with example data (photos: NASA, public domain), because Ring 0's
  member applications answer only on the Member Network; its Jitsi page is Ring 0's own.
- `capture/` — makes those screenshots. `WIZARD_WALK=globe.mjs WIZARD_OUT=… capture/wizard.sh`
  records the wizard's globe for short 7. `capture/wizard.sh` runs the real setup
  wizard against a stub checkout (nothing is created anywhere), answers its
  Hetzner, GitHub and DNS checks with the wizard's own success messages, and
  writes `videos/ops1-built/shots/`: one PNG per screen plus `wizard-boxes.js`,
  the positions of the parts the video frames. Run it again after the wizard
  changes; the scenes frame by those boxes, not by fixed coordinates.
  `capture/join.sh` does the same for the Invitation Desk and the join page
  (join's own code against its test fake Keycloak, a virtual passkey on the
  phone) into `videos/ops2-safety/shots/`. For episode 3, `capture/update_desk.sh`
  runs the real Update Desk on this checkout's main history with Ring 0's cached
  verdicts, a throwaway overlay and the Desk's fake kubectl, and steps through
  one update; `capture/ring0_board.sh` draws the Ring 0 board from
  `origin/ring-state` (fetch it first for a newer picture); and
  `capture/operator_board.sh` draws the Operator Board from documents its own
  `state.build()` makes of example readings, once all well and once with an alert.
  Episode 4 captures nothing: its tools are command-line scripts, drawn with the
  commands and drill figures of `doc/local-deployment.md`.

- `thumbs/` — the channel's pictures: `node thumbs/render.js` writes the profile
  picture (800×800), the banner (2560×1440) and a 1280×720 thumbnail per video
  into `out/thumbs/` (not committed), from the videos' own logo, styles and screenshots.

Decisions: voice `bm_george` at speed 1.0 (the Shorts: see above), synthesised sentence by sentence with
pauses of 0.4 s after a fragment of up to three words, 0.6 s after a sentence and
1.2 s between scenes; no music; the narration says what SmallWorlds gives rather
than what it is against. In the overview, app windows are stylized; the operator
series shows real screenshots of the tools an operator uses (wizard, Desks,
Boards) and stylized pictures for the concepts, with example data only. Rendered MP4s
are not committed (`out/*.mp4` is ignored); the subtitles are.
