// Operator series, episode 4: a community without internet.
module.exports = {
  title: 'Operating a SmallWorlds cluster — 4. A community without internet',
  voice: 'breeze',
  lines: [
    { scene: 'intro', part: 'this', pause: 1.5, text: 'Episode four: a community without internet.' },
    { scene: 'intro', part: 'why', text: 'A family or a group on one network should keep its photos, files and calls when the internet is gone, and be able to set everything up again without it.', hold: 0.4 },

    // Three tools
    { scene: 'tools', part: 'three', text: 'Three tools make that possible. Two run while the internet is still there, and one after.' },
    { scene: 'tools', part: 'bundle', text: 'The offline bundle holds every file any install downloads, for every application: about eleven gigabytes.' },
    { scene: 'tools', part: 'export', text: "The data export takes the community's data from the running cluster: accounts, files, photos and mail." },
    { scene: 'tools', part: 'sticks', text: 'Both go onto USB sticks, and the offline install reads them.', say: 'Both go onto U S B sticks, and the offline install reads them.', hold: 0.4 },

    // How it works offline
    { scene: 'how', part: 'same', text: 'Offline, Argo CD works exactly as everywhere else. Only where the files come from changes.', say: 'Offline, Argo C D works exactly as everywhere else. Only where the files come from changes.' },
    { scene: 'how', part: 'noserver', text: 'There is no registry and no Git server to run.' },
    { scene: 'how', part: 'charts', text: 'Helm charts sit beside the manifests, and one small pod serves the configuration to Argo CD.', say: 'Helm charts sit beside the manifests, and one small pod serves the configuration to Argo C D.' },
    { scene: 'how', part: 'images', text: 'Container images are imported straight into the runtime, and pinned, so they are never cleaned away.' },
    { scene: 'how', part: 'ca', text: "Certificates come from the community's own authority, which can only vouch for the community's own domain." },
    { scene: 'how', part: 'dns', text: 'And phones find the community, because the node answers for its names on the local network.', hold: 0.4 },

    // The drill
    { scene: 'drill', part: 'times', text: 'In the drill, the install took twenty-three minutes, and restoring the data took seven.' },
    { scene: 'drill', part: 'passkeys', text: 'Members sign in as before, with the passkeys they already have.' },
    { scene: 'drill', part: 'rings', text: 'An offline community leaves the update rings: new versions arrive with the next bundle.', hold: 0.6 },

    // Close of the series
    { scene: 'close', part: 'that', text: 'That was SmallWorlds from underneath.' },
    { scene: 'close', part: 'proto', text: 'It is a young project, it is open source, and every operator who tries it makes it better.' },
    { scene: 'close', part: 'repo', text: 'Everything shown here is in the repository and its handbook.' },
    { scene: 'close', part: 'tagline', text: 'SmallWorlds. Every community in control of its digital world.' },
  ],
};
