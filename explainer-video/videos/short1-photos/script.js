// The narration of the Short "Where do your photos live?".
module.exports = {
  title: 'Where do your family photos live?',
  short: true,
  lines: [
    { scene: 'hook', part: 'slogan', text: 'Who owns your digital life?', hold: 0.15 },
    { scene: 'hook', part: 'where', text: 'Where are your family photos right now?' },
    { scene: 'hook', part: 'else', text: "Probably on someone else's computer." },
    { scene: 'home', part: 'own', text: 'What if they lived on your own?' },
    { scene: 'apps', part: 'list', text: 'Photos. Files. Video calls. A shared whiteboard. Even mail.' },
    { scene: 'apps', part: 'signin', text: 'One sign-in opens all of it.', hold: 0.2 },
    { scene: 'where', part: 'runs', text: 'It runs on a rented server, or on a computer at home.' },
    { scene: 'where', part: 'open', text: 'Open source. No ads.', hold: 0.2 },
    { scene: 'end', part: 'tagline', text: 'SmallWorlds. Every community in control of its digital world.' },
  ],
};
