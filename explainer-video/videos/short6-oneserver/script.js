// The narration of the Short "What runs on one server". The figures are Ring 0's own
// (ring0.json, 2026-12-29); check them against the board before rendering it again.
module.exports = {
  title: 'What can one single server run?',
  short: true,
  lines: [
    { scene: 'hook', part: 'slogan', text: 'Who owns your digital life?', hold: 0.15 },
    { scene: 'hook', part: 'one', text: 'One server. Guess how much runs on it.' },
    { scene: 'board', part: 'all', text: 'Photos, files, office, video calls, mail, a whiteboard, even our own Git.' },
    { scene: 'platform', part: 'under', text: 'Plus sign-in, backups, monitoring and a private network.' },
    { scene: 'count', part: 'n', text: 'Twenty-eight parts. All healthy.' },
    { scene: 'robots', part: 'who', text: 'And who keeps it up to date? Mostly robots.' },
    { scene: 'robots', part: 'test', text: 'They install every update here first, and sign in like a real member to test it.' },
    { scene: 'robots', part: 'live', text: 'This is the real board, and you can watch it live.', hold: 0.2 },
    { scene: 'end', part: 'tagline', text: 'SmallWorlds. Now build your own.' },
  ],
};
