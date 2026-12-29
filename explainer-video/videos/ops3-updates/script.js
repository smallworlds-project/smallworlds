// Operator series, episode 3: updates you decide on.
module.exports = {
  title: 'Operating a SmallWorlds cluster — 3. Updates you decide on',
  voice: 'breeze',
  lines: [
    { scene: 'intro', part: 'this', pause: 1.5, text: 'Episode three: updates you decide on.', hold: 0.6 },

    // The queue
    { scene: 'queue', part: 'renovate', text: 'New versions of every component are found by Renovate, which opens a pull request for each one.' },
    { scene: 'queue', part: 'queue', text: 'Minor updates and patches join a queue, and they are merged one at a time, so every verdict is about a single update.', hold: 0.4 },

    // Ring 0
    { scene: 'ring0', part: 'canary', text: 'The queue feeds Ring Zero: a canary cluster with every application and plenty of example data.' },
    { scene: 'ring0', part: 'merge', text: 'Its follower merges one update, then verifies it.' },
    { scene: 'ring0', part: 'steps1', text: 'It backs up any database the update may change, syncs everything, waits for the node to settle, and tests every address from inside.' },
    { scene: 'ring0', part: 'steps2', text: 'It runs the end-to-end tests with real sign-ins, checks the example data, and waits five quiet minutes without a critical alert.' },
    { scene: 'ring0', part: 'verdict', text: 'The verdict is a status on the commit: verified, or rejected.' },
    { scene: 'ring0', part: 'revert', text: 'A rejected update is reverted at once, unless it touched a database. Then the way back is the backup, and it becomes an incident.' },
    { scene: 'ring0', part: 'forty', text: 'About forty updates a day can pass this way.', hold: 0.4 },

    // The steward
    { scene: 'steward', part: 'stuck', text: 'When Ring Zero cannot move on by itself, it opens an incident and calls the steward.' },
    { scene: 'steward', part: 'what', text: 'The steward is an AI agent that runs in a GitHub workflow. It may look at Ring Zero but not at its secrets, and it fixes forward through pull requests.' },
    { scene: 'steward', part: 'judge', text: 'It cannot change what judges it: a change to the tests or to the canary waits for the owner.' },
    { scene: 'steward', part: 'three', text: 'After three attempts, it hands over to a person.' },
    { scene: 'steward', part: 'majors', text: 'Major upgrades go to the steward too, one at a time, while the queue is idle.' },
    { scene: 'steward', part: 'board', text: 'All of it is public, on the Ring Zero board.', hold: 0.4 },

    // Ring 2: the Update Desk
    { scene: 'desk', part: 'ring2', text: 'Your cluster is in Ring Two, and none of this reaches it on its own.' },
    { scene: 'desk', part: 'local', text: 'You run the Update Desk on your own computer.' },
    { scene: 'desk', part: 'shows', text: 'It shows the verified states since your last update, and any manual step one of them needs.' },
    { scene: 'desk', part: 'buttons', text: "One button at a time, it commits to your overlay, pushes, moves the cluster's pin, and follows the rollout until everything is healthy." },
    { scene: 'desk', part: 'state', text: 'It keeps no state of its own: where you stand is read from your overlay and your cluster.' },
    { scene: 'desk', part: 'releases', text: 'If you prefer releases, a version is tagged only after seventy-two hours verified on Ring Zero, and your Follow Policy decides when you are offered it.', hold: 0.4 },

    // Day 2
    { scene: 'day2', part: 'board', text: 'Day to day, the Operator Board shows whether the cluster is well, and turns red only for a real alert.' },
    { scene: 'day2', part: 'alerts', text: 'Alerts reach your phone as push notifications, and an outside heartbeat notices when the cluster goes silent.' },
    { scene: 'day2', part: 'handbook', text: 'The technical handbook covers the rest.' },
    { scene: 'day2', part: 'next', text: 'Last episode: a community without internet.' },
  ],
};
