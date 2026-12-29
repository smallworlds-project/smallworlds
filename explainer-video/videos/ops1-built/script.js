// Operator series, episode 1: how it is built and installed.
module.exports = {
  title: 'Operating a SmallWorlds cluster — 1. How it is built and installed',
  voice: 'breeze',
  lines: [
    // Title and who this is for
    { scene: 'intro', part: 'series', text: 'This series is for the person who runs a small world: the operator.' },
    { scene: 'intro', part: 'four', text: 'In four short episodes, we look underneath: how it is built, how people and data are kept safe, how updates work, and how a community runs without internet.' },
    { scene: 'intro', part: 'this', text: 'Episode one: how it is built, and how it gets installed.', hold: 0.6 },

    // What you need
    { scene: 'need', part: 'four', text: 'To start, you need four things.' },
    { scene: 'need', part: 'list', text: 'A domain name. A machine, or an account with a cloud provider. An access token for a Git host. And an afternoon.' },
    { scene: 'need', part: 'rest', text: 'Everything else is automated.', hold: 0.4 },

    // Architecture: one node, four waves
    { scene: 'arch', part: 'node', text: 'A small world is one Linux machine.' },
    { scene: 'arch', part: 'k3s', text: 'It runs K3s, a compact Kubernetes, with Argo CD on top.', say: 'It runs K three S, a compact Kubernetes, with Argo C D on top.' },
    { scene: 'arch', part: 'waves', text: 'Argo CD installs everything else, in four waves.', say: 'Argo C D installs everything else, in four waves.' },
    { scene: 'arch', part: 'w1', text: 'First the foundation: certificates, the database operator, storage, and the Traefik router.', say: 'First the foundation: certificates, the database operator, storage, and the Traffic router.' },
    { scene: 'arch', part: 'w2', text: 'Then object storage, for files and backups.' },
    { scene: 'arch', part: 'w3', text: 'Then identity with Keycloak, monitoring, and cluster backups.' },
    { scene: 'arch', part: 'w4', text: 'And last, the applications your community chose.' },
    { scene: 'arch', part: 'db', text: 'Each application gets its own PostgreSQL database, run by CloudNativePG.', say: 'Each application gets its own Postgres database, run by Cloud Native P G.' },
    { scene: 'arch', part: 's3', text: 'They share one object store, each with its own bucket and its own key.', hold: 0.4 },

    // Two repositories
    { scene: 'repos', part: 'git', text: 'Everything the cluster should be is written down in Git, in two repositories.' },
    { scene: 'repos', part: 'base', text: 'The public base holds the manifests for every application, the same for every community.' },
    { scene: 'repos', part: 'overlay', text: 'Your private overlay names one version of the base, and adds what makes the world yours: your domain, your apps, your settings.' },
    { scene: 'repos', part: 'secrets', text: 'Passwords and keys never go into Git. The installer creates them on the node.' },
    { scene: 'repos', part: 'argo', text: 'Argo CD watches the overlay at one exact commit, and keeps the cluster identical to it.', say: 'Argo C D watches the overlay at one exact commit, and keeps the cluster identical to it.' },
    { scene: 'repos', part: 'commit', text: 'So nothing changes by accident. Every change is a commit, and every deploy is a pull.', hold: 0.4 },

    // Installing
    { scene: 'install', part: 'one', text: 'Installing starts with one command.' },
    { scene: 'install', part: 'wizard', text: 'A setup wizard opens in your browser, asks five questions, and checks every answer against the real services before anything is created.' },
    { scene: 'install', part: 'scripts', text: 'Behind it are two scripts, which you can also run directly, even without a screen.' },
    { scene: 'install', part: 'hetzner', text: 'On Hetzner, the installer creates the server, finds a location with capacity, reserves a fixed address, and writes DNS records only for the apps you chose.', say: 'On Hetzner, the installer creates the server, finds a location with capacity, reserves a fixed address, and writes D N S records only for the apps you chose.' },
    { scene: 'install', part: 'ssh', text: 'On a server rented anywhere else, or a machine at home, it connects over SSH and sets up the same node, with a firewall on the machine when it faces the internet.', say: 'On a server rented anywhere else, or a machine at home, it connects over S S H and sets up the same node, with a firewall on the machine when it faces the internet.' },
    { scene: 'install', part: 'manual', text: 'Without a DNS provider to automate, you keep one wildcard record yourself.', say: 'Without a D N S provider to automate, you keep one wildcard record yourself.' },
    { scene: 'install', part: 'pins', text: 'Every path installs exactly the same K3s and Argo CD, checked against a fingerprint on the node itself, so a changed file upstream cannot slip in.', say: 'Every path installs exactly the same K three S and Argo C D, checked against a fingerprint on the node itself, so a changed file upstream cannot slip in.', hold: 0.4 },

    // After the install
    { scene: 'after', part: 'three', text: 'When the install finishes, three steps are left, in this order.' },
    { scene: 'after', part: 'join', text: "First, join the node and your own computer to the operator's private network." },
    { scene: 'after', part: 'close', text: 'Second, close the public SSH and Kubernetes ports. From now on, you reach them only through that network.', say: 'Second, close the public S S H and Kubernetes ports. From now on, you reach them only through that network.' },
    { scene: 'after', part: 'invite', text: 'Third, invite your members.' },
    { scene: 'after', part: 'next', text: 'Next episode: how members join, how their data is kept, and how the network keeps it private.' },
  ],
};
