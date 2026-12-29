// Operator series, episode 2: members, data and safety.
module.exports = {
  title: 'Operating a SmallWorlds cluster — 2. Members, data and safety',
  voice: 'breeze',
  lines: [
    { scene: 'intro', part: 'this', pause: 1.5, text: 'Episode two: members, data, and safety.', hold: 0.6 },

    // Identity
    { scene: 'identity', part: 'keycloak', text: 'Every member signs in through Keycloak, with a passkey.' },
    { scene: 'identity', part: 'nopw', text: "There are no passwords in the members' realm at all." },
    { scene: 'identity', part: 'admin', text: "The operator's administrator account lives in a separate realm, apart from the members." },
    { scene: 'identity', part: 'clients', text: 'Each application registers itself with Keycloak when it is installed.', hold: 0.4 },

    // Invitations
    { scene: 'invite', part: 'by', text: 'People join by invitation.' },
    { scene: 'invite', part: 'desk', text: 'On the Invitation Desk, which answers only on the private network, the operator creates a short code, and shows it as a QR code or prints it.', say: 'On the Invitation Desk, which answers only on the private network, the operator creates a short code, and shows it as a Q R code or prints it.' },
    { scene: 'invite', part: 'hash', text: "The code travels in the link's fragment, so it never reaches a server log, and the cluster keeps only its hash." },
    { scene: 'invite', part: 'redeem', text: 'The new member creates a passkey on their own device, and is signed in straight away.', hold: 0.4 },

    // Data and backups
    { scene: 'data', part: 'now', text: 'Now the data.' },
    { scene: 'data', part: 'wal', text: 'Every application database is archived continuously: a full backup every night, and every change in between, so it can be restored to any moment of the past week.' },
    { scene: 'data', part: 'nightly', text: 'Cluster resources, file volumes and buckets are copied every night to a separate backup store.' },
    { scene: 'data', part: 'offsite', text: 'From there, a replicator can copy all of it to a second place, at a storage provider you choose.' },
    { scene: 'data', part: 'nas', text: 'Or, if your files live with a storage provider, your own NAS at home can pull an encrypted copy every day.' },
    { scene: 'data', part: 'nasown', text: 'Nothing in the cluster can change or delete that copy.' },
    { scene: 'data', part: 'preupdate', text: 'Before an update changes a database, a fresh backup is taken. If it fails, the update waits.' },
    { scene: 'data', part: 'pods', text: 'Members can also keep an append-only copy of their own photos on a device at home.' },
    { scene: 'data', part: 'drilled', text: 'And the restore is drilled, on a throwaway cluster, by a script you can run yourself.', hold: 0.4 },

    // Network
    { scene: 'net', part: 'decides', text: 'The network decides who can reach what.' },
    { scene: 'net', part: 'three', text: 'The Traefik router has three entrances.', say: 'The Traffic router has three entrances.' },
    { scene: 'net', part: 'public', text: 'The public one carries what guests may see.' },
    { scene: 'net', part: 'operators', text: "The operators' entrance is reached only through the private gateway: a node on the operator's own Tailscale network, whose control server, Headscale, runs in the cluster." },
    { scene: 'net', part: 'members', text: "With the Member Network switched on, a second, separate network does the same for members' devices, and only share links and calls stay public." },
    { scene: 'net', part: 'pairs', text: 'Every operator interface comes as a pair: one route through the private network, one for the home network only, and none on the internet.' },
    { scene: 'net', part: 'edge', text: 'Underneath, there are rate limits and security headers at the edge, databases that answer only their own application, and a firewall on the node.' },
    { scene: 'net', part: 'open', text: 'Some hardening is still open, and the handbook lists it.', hold: 0.4 },

    { scene: 'outro', part: 'next', text: 'Next episode: how updates reach your world, and how you stay in charge of them.' },
  ],
};
