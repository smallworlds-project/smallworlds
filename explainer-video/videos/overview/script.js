// Narration of Video 1, "Your community's own digital world".
// One entry per spoken line. `scene` and `part` are what the animations sync to;
// `text` is what is read and subtitled; `say` (optional) is the same line spelled
// for the voice; `pause` adds silence before a line, `hold` after it.
module.exports = {
  title: "SmallWorlds — Your community's own digital world",
  voice: 'breeze',
  lines: [
    // 1. The problem
    { scene: 'problem', part: 'slogan', text: 'Who owns your digital life?', hold: 0.4 },
    { scene: 'problem', part: 'ours', text: 'Our photos, our files, our conversations.' },
    { scene: 'problem', part: 'servers', text: 'More and more of our lives sits on the servers of a few large corporations.' },
    { scene: 'problem', part: 'terms', text: 'They set the terms, and they can change them overnight.' },
    { scene: 'problem', part: 'closest', text: "Even what we share with the people closest to us passes through someone else's hands.", hold: 0.6 },

    // 2. The idea
    { scene: 'idea', part: 'hands', text: 'SmallWorlds puts all of this back into your hands.' },
    { scene: 'idea', part: 'every', text: 'Every community, a family, a club, a neighbourhood, runs its own digital world.' },
    { scene: 'idea', part: 'open', text: "Open source. No ads. Nobody else's terms." },
    { scene: 'idea', part: 'apps', text: 'Just the everyday apps you need, on a server that belongs to you.', hold: 0.6 },

    // 3. A day in a small world
    { scene: 'day', part: 'invite', text: 'It starts with an invitation.' },
    { scene: 'day', part: 'passkey', text: 'Lena scans a code, and her phone creates a passkey.' },
    { scene: 'day', part: 'signin', text: 'From now on, one sign-in opens every app.' },
    { scene: 'day', part: 'backup', text: "Her phone backs up each new photo to the family's own server." },
    { scene: 'day', part: 'grandma', text: 'After the holidays, she sends grandma a link to the album, and grandma simply opens it.', hold: 0.4 },
    { scene: 'day', part: 'files', text: 'Down the road, the choir keeps its sheet music in shared folders, and edits its budget together, right in the browser.' },
    { scene: 'day', part: 'call', text: 'On Thursday evening they meet on a video call, and a guest from another choir joins with a simple link.' },
    { scene: 'day', part: 'board', text: 'The children sketch the stage plan on a whiteboard.' },
    { scene: 'day', part: 'mail', text: "Whoever wants one gets an email address with the community's own name." },
    { scene: 'day', part: 'dash', text: 'And everything sits behind one dashboard: one place, one sign-in, all your apps.', hold: 0.8 },

    // 4. Where it runs
    { scene: 'where', part: 'setup', text: 'Setting up a small world takes one guided setup, in your web browser.' },
    { scene: 'where', part: 'twenty', text: 'You choose your apps and your domain, and about twenty minutes later your world is running.' },
    { scene: 'where', part: 'cloud', text: 'It can live on a rented server from a cloud provider.' },
    { scene: 'where', part: 'providers', text: 'Hetzner, OVH and Contabo are examples, and many others work just as well.', say: 'Hetzner, O V H and Contabo are examples, and many others work just as well.' },
    { scene: 'where', part: 'price', text: 'A server like that costs around twenty euros a month.' },
    { scene: 'where', part: 'home', text: 'Or your world lives on a computer at home, on hardware you already have.' },
    { scene: 'where', part: 'offline', text: 'Your world can even run at home on its own, without any internet at all.' },
    { scene: 'where', part: 'sticks', text: 'One stick carries the software. A second one carries your data.' },
    { scene: 'where', part: 'next', text: 'New versions simply arrive on the next stick.', hold: 0.6 },

    // 5. It runs itself
    { scene: 'itself', part: 'written', text: 'Behind the scenes, everything your server should be is written down, in one place.' },
    { scene: 'itself', part: 'drift', text: 'The server keeps itself in exactly that state, and puts right whatever drifts.' },
    { scene: 'itself', part: 'updates', text: 'Updates arrive by themselves, too.' },
    { scene: 'itself', part: 'ring0', text: 'Each one first goes to a test world full of example data, called Ring Zero.' },
    { scene: 'itself', part: 'tested', text: 'There it is installed, tested, and watched, before any real community is offered it.' },
    { scene: 'itself', part: 'back', text: 'If an update fails, Ring Zero takes it back on its own.' },
    { scene: 'itself', part: 'steward', text: 'And when something gets stuck, an AI steward repairs it, and the same tests judge the repair.', hold: 0.6 },

    // 6. You stay in control
    { scene: 'control', part: 'decides', text: 'Your community decides when an update arrives.' },
    { scene: 'control', part: 'desk', text: 'The Update Desk shows your operator what Ring Zero has verified.' },
    { scene: 'control', part: 'button', text: 'One button at a time, your server moves there, whenever you are ready.' },
    { scene: 'control', part: 'recorded', text: 'Every change is recorded, so you can always see what changed, and when.' },
    { scene: 'control', part: 'stick', text: 'And your whole community fits on a stick.' },
    { scene: 'control', part: 'data', text: "Photos and albums. Files, calendars and contacts. Mail, and every member's account." },
    { scene: 'control', part: 'move', text: 'All of it can move to another machine, whenever you choose.', hold: 0.6 },

    // 7. Safe and private
    { scene: 'safety', part: 'passkeys', text: 'Signing in works with passkeys only, so there are no passwords to steal.' },
    { scene: 'safety', part: 'backups', text: 'Every app keeps its own database, and backups run every day by themselves.' },
    { scene: 'safety', part: 'second', text: 'Your operator can keep a second copy in another place.' },
    { scene: 'safety', part: 'hidden', text: 'The admin side cannot be seen from the internet.' },
    { scene: 'safety', part: 'private', text: "It answers only on the operator's own devices, through a private network." },
    { scene: 'safety', part: 'switch', text: "With one switch at setup, the members' apps can move into a private network of their own." },
    { scene: 'safety', part: 'tailscale', text: 'Members join it with the standard Tailscale app and their passkey, with no outside account.' },
    { scene: 'safety', part: 'guests', text: 'Guests still open share links and join calls, without installing anything.' },
    { scene: 'safety', part: 'doors', text: 'Three doors: one for guests, one for members, and one for the operator.', hold: 0.8 },

    // 8. Close
    { scene: 'close', part: 'young', text: 'SmallWorlds is a young project, and it is growing fast.' },
    { scene: 'close', part: 'person', text: 'Every small world needs one person who looks after it, and the tools are built to make that job light.' },
    { scene: 'close', part: 'help', text: 'It is open source, and everyone who wants to help is welcome.' },
    { scene: 'close', part: 'series', text: 'If you would like to run a small world yourself, the operator series shows how it works underneath.' },
    { scene: 'close', part: 'tagline', text: 'SmallWorlds. Every community in control of its digital world.' },
  ],
};
