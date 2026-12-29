// The narration of the Short "Self-hosting is fun, until you press update".
module.exports = {
  title: 'Self-hosting is fun. Until you press update.',
  short: true,
  lines: [
    { scene: 'hook', part: 'slogan', text: 'Who owns your digital life?', hold: 0.15 },
    { scene: 'hook', part: 'fun', text: 'Self-hosting is fun. Until you press update.', hold: 1 },
    { scene: 'canary', part: 'first', text: 'So we run a cluster whose only job is to go first.' },
    { scene: 'canary', part: 'ring', text: 'We call it Ring Zero, and it holds only example data.' },
    { scene: 'test', part: 'steps', text: 'Every update is installed there, tested with real sign-ins, and watched.' },
    { scene: 'test', part: 'fails', text: 'If it fails, it is never offered to you.' },
    { scene: 'desk', part: 'decide', text: 'If it passes, you decide when.' },
    { scene: 'desk', part: 'button', text: 'One button at a time, your server follows.' },
    { scene: 'board', part: 'public', text: 'And anyone can watch. The board is public.', hold: 0.3 },
    { scene: 'end', part: 'tagline', text: 'SmallWorlds. Every community in control of its digital world.' },
  ],
};
