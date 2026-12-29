#!/usr/bin/env node
// The narration, offline: sherpa-onnx with Kokoro (speaker bm_george), or for a Short
// and a script with `voice: 'breeze'` the sentences voice/breeze.py has spoken into
// build/voice/ (see README.md).
//
//   node voiceover.js <video>        e.g. node voiceover.js overview
//
// Reads videos/<video>/script.js and writes, under build/<video>/:
//   narration.wav   the whole voice track, pauses included
//   timeline.js     window.PLAN: when each scene, line and sentence is spoken
// and out/<video>.en.srt beside the video.
//   node voiceover.js <video> --sentences   only prints what is to be spoken, as JSON
//   VOICE=kokoro node voiceover.js <video>  the Kokoro voice for a video that has the other one
//
// Each sentence is synthesised on its own and the pauses are inserted here,
// because Kokoro's own pauses between sentences are too short for a calm read.
const fs = require('fs');
const path = require('path');
const sherpa = require('sherpa-onnx-node');

const VIDEO = process.argv[2] || 'overview';
const { title, lines, short, voice } = require(`./videos/${VIDEO}/script.js`);
const SPEED = Number(process.env.VOICE_SPEED || 1.0);
const SPEAKER = 9; // bm_george
// Pauses in seconds: after a fragment of up to three words, after a sentence, between scenes.
// A YouTube Short (`short: true` in its script) is vertical, starts at once and moves faster.
const GAP = short ? { short: 0.22, sentence: 0.32, scene: 0.5 } : voice === 'breeze' ? { short: 0.3, sentence: 0.5, scene: 1.1 } : { short: 0.4, sentence: 0.6, scene: 1.2 };
const LEAD = short ? 0.2 : 0.8, PRE_ROLL = short ? 0.3 : 0.45, TAIL = short ? 2.2 : 3.0, FPS = short ? 30 : 24;

const split = (s) => s.split(/(?<=[.!?:])\s+(?=[A-Z0-9"“])/);
const words = (s) => s.trim().split(/\s+/).length;
// What voice/breeze.py speaks in one go: a whole Short, or one scene of a longer video.
// The slogan is one recording for every video, so it is not among them.
const BREEZE = short || voice === 'breeze';
const toSay = {};
for (const l of lines) if (l.part !== 'slogan') (toSay[short ? VIDEO : `${VIDEO}.${l.scene}`] ||= []).push(...split(l.say || l.text).map((s) => s.replace(/SmallWorlds/g, 'Small Worlds')));
if (process.argv.includes('--sentences')) { console.log(JSON.stringify(toSay)); process.exit(); }

// Sentences spoken beforehand; they must be those of the script as it is now.
function recorded() {
  const root = path.join(__dirname, 'build/voice'), files = [];
  for (const [take, sents] of Object.entries(toSay)) {
    const list = path.join(root, take, 'sentences.json');
    if (!fs.existsSync(list)) throw new Error(`${list} is missing: see README.md (the Breeze voice), or VOICE=kokoro`);
    if (JSON.stringify(JSON.parse(fs.readFileSync(list, 'utf8'))) !== JSON.stringify(sents)) throw new Error(`${take}: script.js has changed since voice/breeze.py spoke it`);
    sents.forEach((_, i) => files.push(path.join(root, take, String(i).padStart(2, '0') + '.wav')));
  }
  const waves = files.map((f) => sherpa.readWave(f));
  // Sentences the voice ran into without a pause: they follow the one before at once.
  let first = 0;
  for (const [take, sents] of Object.entries(toSay)) {
    const list = path.join(root, take, 'tight.json');
    if (fs.existsSync(list)) for (const i of JSON.parse(fs.readFileSync(list, 'utf8'))) waves[first + i].tight = true;
    first += sents.length;
  }
  // The slogan as loud as the rest of this narration.
  const rms = (list) => { let sum = 0, n = 0; for (const w of list) for (const x of w.samples) if (Math.abs(x) > 0.01) { sum += x * x; n++; } return Math.sqrt(sum / n); };
  const slogan = lines.some((l) => l.part === 'slogan') && sherpa.readWave(path.join(root, 'slogan.wav'));
  if (slogan) { const g = rms(waves) / rms([slogan]); slogan.samples = slogan.samples.map((x) => Math.max(-0.95, Math.min(0.95, x * g))); }
  return (_, part) => (part === 'slogan' ? slogan : waves.shift());
}

// sherpa-onnx 2 no longer ships espeak-ng (its `dataDir` is ignored): Kokoro reads
// its phonemes from a lexicon, `lexicon-en-us.txt` from the same "tts-models" release.
function kokoro() {
const modelRoot = path.join(__dirname, 'build/model');
const modelDir = path.join(modelRoot, 'kokoro-en-v0_19');
const lexicon = path.join(modelRoot, 'lexicon-en-us.txt');
if (!fs.existsSync(lexicon)) throw new Error(`missing ${lexicon}: see README.md (Requirements)`);
// The model skips a word it has no pronunciation for and only mentions it on stderr.
// Words missing from that lexicon are written in lexicon-extra.txt; any other stops here.
const extra = path.join(__dirname, 'lexicon-extra.txt');
const known = new Set([lexicon, extra].flatMap((f) => fs.readFileSync(f, 'utf8').split('\n').map((l) => l.split(' || ')[0])));
const unknown = [...new Set(lines.flatMap((l) => (l.say || l.text).toLowerCase().replace(/’/g, "'").match(/[a-z]+(?:'[a-z]*)*/g) || []))].filter((w) => !known.has(w));
if (unknown.length) throw new Error(`no pronunciation for: ${unknown.join(', ')} (add them to lexicon-extra.txt, or use "say")`);
const merged = path.join(modelRoot, 'lexicon-merged.txt');
fs.writeFileSync(merged, [extra, lexicon].map((f) => fs.readFileSync(f, 'utf8').trim()).join('\n') + '\n');
const tts = new sherpa.OfflineTts({
  model: {
    kokoro: {
      model: path.join(modelDir, 'model.onnx'),
      voices: path.join(modelDir, 'voices.bin'),
      tokens: path.join(modelDir, 'tokens.txt'),
      lexicon: merged,
    },
    numThreads: 4,
    provider: 'cpu',
  },
  maxNumSentences: 1,
});
return (text) => tts.generate({ text, sid: SPEAKER, speed: SPEED });
}
const speak = (process.env.VOICE || (BREEZE ? 'breeze' : 'kokoro')) === 'kokoro' ? kokoro() : recorded();

let sr = 24000;
const chunks = [];
let t = 0;
const push = (samples) => { chunks.push(samples); t += samples.length / sr; };
const silence = (s) => push(new Float32Array(Math.round(s * sr)));

// Generate first, so the sample rate is known before the first silence.
const spoken = lines.map((line) => {
  const shown = split(line.text), said = split(line.say || line.text);
  if (shown.length !== said.length) throw new Error(`"say" must have as many sentences as "text": ${line.text}`);
  return said.map((s, i) => {
    const a = speak(s, line.part);
    sr = a.sampleRate;
    return { text: shown[i], samples: a.samples, tight: a.tight };
  });
});

silence(LEAD);
const cues = lines.map((line, i) => {
  if (i > 0 && !spoken[i][0].tight) {
    const prev = lines[i - 1];
    const lastSentence = spoken[i - 1][spoken[i - 1].length - 1].text;
    silence(prev.scene !== line.scene ? GAP.scene : words(lastSentence) <= 3 ? GAP.short : GAP.sentence);
  }
  if (line.pause) silence(line.pause);
  const start = t;
  const sents = spoken[i].map((s, k) => {
    if (k > 0 && !s.tight) silence(words(spoken[i][k - 1].text) <= 3 ? GAP.short : GAP.sentence);
    const s0 = t;
    push(s.samples);
    return { text: s.text, start: +s0.toFixed(3), end: +t.toFixed(3) };
  });
  const cue = { scene: line.scene, part: line.part || null, text: line.text, start: +start.toFixed(3), end: +t.toFixed(3), sents };
  if (line.hold) silence(line.hold);
  return cue;
});
silence(TAIL);
const total = Math.ceil(t * FPS) / FPS;

const scenes = {};
for (const c of cues) if (!scenes[c.scene]) scenes[c.scene] = { start: +Math.max(0, c.start - PRE_ROLL).toFixed(3) };
const names = Object.keys(scenes);
scenes[names[0]].start = 0;
names.forEach((n, i) => { scenes[n].end = i + 1 < names.length ? scenes[names[i + 1]].start : total; });

const outDir = path.join(__dirname, 'build', VIDEO);
fs.mkdirSync(outDir, { recursive: true });
const all = new Float32Array(chunks.reduce((n, c) => n + c.length, 0));
let o = 0;
for (const c of chunks) { all.set(c, o); o += c.length; }
sherpa.writeWave(path.join(outDir, 'narration.wav'), { samples: all, sampleRate: sr });
const plan = { video: VIDEO, title, fps: FPS, total, scenes, cues, ...(short && { short: true, size: [1080, 1920] }) };
fs.writeFileSync(path.join(outDir, 'timeline.js'), 'window.PLAN = ' + JSON.stringify(plan) + ';\n');

// Subtitles: one entry per sentence, at most two lines of about 42 characters;
// a longer sentence is cut at a comma or colon, its time shared by length.
const MAX = 84;
function pieces(text) {
  if (text.length <= MAX) return [text];
  const parts = text.split(/(?<=[,:;])\s+/);
  const out = [];
  let cur = '';
  for (const p of parts) {
    if (cur && (cur + ' ' + p).length > MAX) { out.push(cur); cur = p; } else cur = cur ? cur + ' ' + p : p;
  }
  if (cur) out.push(cur);
  return out;
}
function wrap(text) {
  if (text.length <= 42) return text;
  const mid = text.length / 2;
  let best = -1;
  for (let i = 0; i < text.length; i++) if (text[i] === ' ' && (best < 0 || Math.abs(i - mid) < Math.abs(best - mid))) best = i;
  return best < 0 ? text : text.slice(0, best) + '\n' + text.slice(best + 1);
}
const stamp = (s) => new Date(Math.round(s * 1000)).toISOString().slice(11, 23).replace('.', ',');
const subs = [];
for (const c of cues) for (const s of c.sents) {
  const ps = pieces(s.text), len = ps.reduce((n, p) => n + p.length, 0);
  let a = s.start;
  for (const p of ps) {
    const b = a + (s.end - s.start) * (p.length / len);
    subs.push([a, b, wrap(p)]);
    a = b;
  }
}
fs.mkdirSync(path.join(__dirname, 'out'), { recursive: true });
fs.writeFileSync(path.join(__dirname, `out/${VIDEO}.en.srt`),
  subs.map(([a, b, x], i) => `${i + 1}\n${stamp(a)} --> ${stamp(b)}\n${x}\n`).join('\n'));

console.log(`${VIDEO}: ${total.toFixed(1)} s, ${cues.length} lines, ${subs.length} subtitles`);
for (const n of names) console.log('  ' + n.padEnd(10), scenes[n].start.toFixed(1).padStart(6), '→', scenes[n].end.toFixed(1).padStart(6));
