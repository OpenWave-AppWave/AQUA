/**
 * Landing page copy. Every claim here comes from the skills in plugins/aqua/skills at the repo root,
 * which stay the source of truth. Change a skill, check this file.
 */

import { bindShortWordsDeep } from './typography';

export interface Stage {
  n: number;
  name: string;
  skill: string;
  summary: string;
  asks: string[];
  gives: string[];
  href: string;
  /** Extras only: what switches the part on. */
  command?: string;
}

export interface LoopPath {
  title: string;
  /** What a user might type for this path. */
  example: string;
  when: string;
  summary: string;
}

export interface HomeContent {
  meta: { title: string; description: string };
  hero: {
    title: string;
    lead: string;
    copy: string;
    copied: string;
    copyFailed: string;
    /** One label per install command, so each command copies on its own. */
    commandLabels: [string, string];
    /** Opens AQUA in the plugin directory of Claude. */
    add: string;
    /** Leads to the three steps after adding it there. */
    added: string;
    docs: string;
    github: string;
    start: string;
    demo: { name: string; caption: string; transcript: string; play: string; pause: string };
  };
  stages: {
    title: string;
    lead: string;
    asksLabel: string;
    givesLabel: string;
    more: string;
    tablistLabel: string;
    pathLabel: string;
    paths: { new: string; existing: string };
    /** One line under the path switch on phones, saying how the two paths differ. */
    pathNote: { new: string; existing: string };
    replaces: string;
    /** Under the parts beside the path, which can be switched on at any point. */
    optional: string;
    turnOn: string;
    /** Whether a stage is needed, in the words of the card AQUA ends with. */
    need: { required: string; wait: string; core: string; after: string };
    edges: { existing: string };
    repeats: string;
    next: string;
    last: string;
    previousStage: string;
    nextStage: string;
    preview: string;
    list: Stage[];
  };
  doors: {
    title: string;
    items: { title: string; body: string; command: string; href: string; link: string }[];
  };
  loop: {
    title: string;
    lead: string;
    phaseLabel: string;
    small: LoopPath;
    large: LoopPath;
    skipped: string;
    /** Phases in order. A null small cell means the small path skips that phase. Text before ": " is set in medium weight. */
    phases: { name: string; small: string | null; large: string }[];
    cadence: string;
    link: string;
  };
  adapt: {
    title: string;
    lead: string;
    points: { title: string; body: string }[];
    terminalLabel: string;
    terminal: {
      heading: string;
      rows: { state: 'pass' | 'known'; name: string; cmd: string; note?: string }[];
      blank: string;
      branch: string;
      question: string;
      options: string[];
      passed: string;
      selected: string;
    };
    link: string;
  };
  map: {
    title: string;
    lead: string;
    points: { title: string; body: string }[];
    commandsLabel: string;
    commands: { cmd: string; note: string }[];
    link: string;
  };
  limits: { title: string; lead: string; items: string[] };
  builtOn: {
    title: string;
    lead: string;
    items: { name: string; role: string; href: string }[];
  };
  faq: { title: string; items: { q: string; a: string }[]; more: string };
  final: { title: string; lead: string; docs: string; github: string };
  footer: {
    tagline: string;
    madeWith: string;
    love: string;
    by: string;
    docsTitle: string;
    projectTitle: string;
    docs: string;
    stages: string;
    existing: string;
    source: string;
    license: string;
    llms: string;
    privacy: string;
    language: string;
    navLabel: string;
  };
}

const en: HomeContent = {
  meta: {
    title: 'AQUA: a Claude Code plugin from idea to production',
    description:
      'Open-source Claude Code plugin that takes a new idea or existing code to production: project definition, deploy plan, scaffold, subagents, specs and tests.',
  },
  hero: {
    title: 'From idea to production, inside Claude Code',
    lead: 'AQUA is an open-source Claude Code plugin. It asks only questions that change what gets built, sets the project up, and puts every large feature through a spec, a security review and tests. Already have code? It takes that over too.',
    copy: 'Copy',
    copied: 'Copied',
    copyFailed: 'Copy failed. Select the commands and copy them by hand.',
    commandLabels: ['Or in Claude Code: add the source', 'Install AQUA'],
    add: 'Add AQUA in Claude',
    added: 'Added it? See the three steps to start',
    docs: 'Read the docs',
    github: 'Source on GitHub',
    start: 'Then, in your project',
    demo: {
      name: 'AQUA in Claude Code: install, /aqua and the first Discover questions',
      caption: 'A real Claude Code session: install, /aqua and the first Discover questions. Sped up, with the waits for the model cut.',
      transcript: 'Read the transcript',
      play: 'Play the demo',
      pause: 'Pause the demo',
    },
  },
  stages: {
    title: 'One command, one stage at a time',
    lead: '/aqua always runs the next step, and says where you are, what comes next and whether you need it. Stop whenever you like. It picks up where you left off.',
    asksLabel: 'AQUA asks',
    givesLabel: 'You get',
    more: 'Read about this stage',
    tablistLabel: 'AQUA stages',
    pathLabel: 'Starting from',
    paths: { new: 'A new project', existing: 'Existing code' },
    pathNote: {
      new: 'Existing code? Adapt replaces the first three stages.',
      existing: 'Adapt replaces Discover, Deploy and Init.',
    },
    replaces: 'Instead of Discover, Deploy and Init',
    optional: 'Optional, at any point',
    turnOn: 'Switch it on with',
    need: { required: 'Required', wait: 'Can wait', core: 'Every change', after: 'After 3 features' },
    edges: { existing: 'existing code' },
    repeats: 'Repeats for every change',
    next: 'Next /aqua',
    last: 'Then back to features',
    previousStage: 'Previous stage',
    nextStage: 'Next stage',
    preview: 'What /aqua does at this stage',
    list: [
      {
        n: 0,
        name: 'Adapt',
        skill: 'aqua-adapt',
        summary: 'For a project that already has code, in place of Discover, Deploy and Init.',
        asks: [
          'Will the whole team work through AQUA, or just you?',
          'How do changes land: merge, or pull request?',
          'Should AQUA check where new code goes, or keep your layout?',
          'What should it work on first?',
        ],
        gives: [
          'Your real commands, checked in a copy',
          'Failures that already exist, written down',
          'Spec Kit and AQUA’s files on one branch',
        ],
        href: '/docs/stages/adapt',
      },
      {
        n: 1,
        name: 'Discover',
        skill: 'aqua-discover',
        summary: 'The goal, the problem, the users, and the smallest version that would help.',
        asks: [
          'What should the project achieve, and for whom?',
          'What hurts today, and how do people cope?',
          'Any stack you want, or should AQUA research one?',
        ],
        gives: ['A project definition', 'A proposed stack with a reason per layer'],
        href: '/docs/stages/discover',
      },
      {
        n: 2,
        name: 'Deploy',
        skill: 'aqua-deploy',
        summary: 'Where the app runs and how it gets there. Skipped for a library.',
        asks: [
          'Docker, or not?',
          'Where does production run, and is there staging?',
          'Managed database, or one in a container?',
        ],
        gives: ['Deployment decisions', 'The names of the secrets it needs, never their values'],
        href: '/docs/stages/deploy',
      },
      {
        n: 3,
        name: 'Init',
        skill: 'aqua-init',
        summary: 'The final stack, a scaffold, and a cold start that proves it runs.',
        asks: ['Is this the stack?', 'Create a remote and push?'],
        gives: [
          'A repository from the framework’s own generator',
          'Spec Kit, Ponytail, tests and CI, plus containers if you choose Docker',
          'Folders organised by feature, checked by a script',
          'A first smoke test of the running app',
        ],
        href: '/docs/stages/init',
      },
      {
        n: 4,
        name: 'Toolkit',
        skill: 'aqua-toolkit',
        summary: 'Packages, skills, plugins and MCP servers for this project, after research.',
        asks: [
          'Which of the close candidates?',
          'How deep should the security checks go?',
          'Which MCP servers to connect?',
        ],
        gives: ['Only what you picked, installed from its original source'],
        href: '/docs/stages/toolkit',
      },
      {
        n: 5,
        name: 'Agents',
        skill: 'aqua-agents',
        summary: 'A small team of project subagents, each with one job.',
        asks: [
          'Which agents to create?',
          'May the implementer commit, or does it report?',
          'Which model for each one?',
        ],
        gives: ['Agents in .claude/agents, wired to the skills they need'],
        href: '/docs/stages/agents',
      },
      {
        n: 6,
        name: 'Feature',
        skill: 'aqua-feature',
        summary: 'The loop that repeats for every change you ask for.',
        asks: ['At least 3 questions for every large feature, fewer if you do not code'],
        gives: ['For a large feature: a spec, a plan and tasks', 'Code that passed a security check and the tests'],
        href: '/docs/stages/feature',
      },
      {
        n: 7,
        name: 'Finalize',
        skill: 'aqua-finalize',
        summary: 'Instructions and records written from what was actually built. In an adapted project, only .aqua/AQUA.md unless you ask.',
        asks: [],
        gives: [
          'CLAUDE.md, AGENTS.md and a README, every command in them run first',
          'A decision record in docs/aqua.md',
          'In files it did not create, edits only between AQUA markers',
        ],
        href: '/docs/stages/finalize',
      },
      {
        n: 8,
        name: 'Figma',
        skill: 'aqua-figma',
        summary: 'Builds your screens from a Figma design and checks them against it. It only reads the file, never changes it.',
        asks: [
          'The link to your Figma file',
          'Figma’s MCP server, a token, or both?',
          'Can you edit the file, or only view it?',
        ],
        gives: [
          'With a token: a model of the screens, components and tokens',
          'Screens built from the design and compared with it',
          'A list of where the product differs, and why',
        ],
        href: '/docs/stages/figma',
        command: '/aqua figma',
      },
      {
        n: 9,
        name: 'Map',
        skill: 'aqua-map',
        summary: 'The product on one map: processes, screens, data and rules, drawn before you build or from the code you have.',
        asks: [
          'What does someone want to get done?',
          'Is this process right, and what is missing?',
        ],
        gives: [
          'Diagrams in docs/architecture that you correct in plain words',
          'Features in the queue, taken from the design you approved',
          'A check with every change that the map is still true',
        ],
        href: '/docs/concepts/map',
        command: '/aqua map',
      },
      {
        n: 10,
        name: 'Tracker',
        skill: 'aqua-tracker',
        summary: 'Keeps Jira or Trello in step with your large features.',
        asks: [
          'Which project or board?',
          'How do features and tasks map to issues?',
          'May it update issues without asking each time?',
        ],
        gives: [
          'Issues made from the spec and its tasks',
          'Statuses that move with the work',
        ],
        href: '/docs/stages/tracker',
        command: '/aqua-tracker setup',
      },
      {
        n: 11,
        name: 'Dashboard',
        skill: 'aqua-dashboard',
        summary: 'A page on your own machine with the chat, the map, specs and agents.',
        asks: [
          'Nothing to set up',
        ],
        gives: [
          'Claude Code in the browser, with every permission question',
          'Specs, diffs and agents beside the chat',
        ],
        href: '/docs/concepts/dashboard',
        command: '/aqua-dashboard',
      },
    ],
  },
  doors: {
    title: 'Start from where you are',
    items: [
      {
        title: 'An empty folder',
        body: 'Describe the idea. AQUA runs discovery, plans the deploy and scaffolds the project.',
        command: '/aqua I want to build <your idea>',
        href: '/docs/quickstart',
        link: 'Quickstart',
      },
      {
        title: 'A project with code',
        body: 'Run /aqua in it. Adapt reads the project, then runs install, lint, build and tests in a copy.',
        command: '/aqua',
        href: '/docs/existing-project',
        link: 'Existing projects',
      },
      {
        title: 'One more change',
        body: 'Ask for it. AQUA sizes the request and puts it first in the queue.',
        command: '/aqua <your change>',
        href: '/docs/commands',
        link: 'Commands',
      },
    ],
  },
  loop: {
    title: 'Every change is sized first',
    lead: 'AQUA looks at each request first and picks one of two paths. Small fixes stay quick; risky features get the full process.',
    phaseLabel: 'Phase',
    small: {
      title: 'Small change',
      example: '/aqua fix the typo in the footer',
      when: 'A bug fix or a contained tweak.',
      summary: 'No research, no spec',
    },
    large: {
      title: 'Large feature',
      example: '/aqua add Stripe payments',
      when: 'A new capability, a data model or API change, or anything near auth, payments or personal data.',
      summary: 'Every phase, with a spec and a security gate',
    },
    skipped: 'skipped',
    phases: [
      { name: 'Understand', small: null, large: 'Research, then at least 3 questions grounded in it' },
      { name: 'Specify', small: null, large: 'Spec Kit: specify, security requirements, clarify, checklist, plan, tasks, analyze. You see the plan before any code' },
      {
        name: 'Build',
        small: 'Ponytail: the smallest change that fully solves it',
        large: 'Ponytail: the project agents work the tasks, tests written with the code',
      },
      {
        name: 'Secure',
        small: '/security-review on the diff, or the full gate for risky code such as auth or secrets. Nothing when only text files changed',
        large: 'Security gate: AQUA\'s own review, every finding checked again, by a separate agent when one can start, the verdict from a script. Optional scanners add depth',
      },
      {
        name: 'Review',
        small: 'UI changes only: checked in the browser against DESIGN.md',
        large: 'Ponytail review: cuts excess; UI also gets a design and accessibility review',
      },
      { name: 'Test', small: 'Only what the changed files need. Nothing for text', large: 'Every suite once, plus the feature’s own e2e tests' },
      {
        name: 'Commit',
        small: 'A commit that says what changed and why',
        large: 'Acceptance criteria checked, final commit, tracker issues moved on',
      },
    ],
    cadence: 'AQUA picks the tests from the files you changed and runs each one once, so a small fix stays quick as the project grows. The full e2e suite runs after every third large feature. Changes to sign-in, payments, personal data, stored data or widely shared components run it right away.',
    link: 'How the feature loop works',
  },
  adapt: {
    title: 'Already have code?\nStart there.',
    lead: 'Adapt brings an existing project into AQUA so later work goes as if AQUA had built it. Nothing in your folder changes until you say yes.',
    points: [
      {
        title: 'Checks run in a copy',
        body: 'Your own install, lint, build and tests run in a temporary copy of the default branch, the way CI would. Never your deploy, migrate or seed scripts.',
      },
      {
        title: 'Secret values stay unread',
        body: 'A local script checks your env files and shows Claude key names and host names, never the values. Every key that points at a remote database or service is empty while checks run.',
      },
      {
        title: 'Today’s failures are written down',
        body: 'Checks that already fail are recorded. Later features must not add new failures, which is a bar a real project can meet.',
      },
      {
        title: 'You decide how it lands',
        body: 'AQUA’s files go on the aqua/adapt branch. Merge it, open a pull request, or leave it. The summary ends with the commands that undo it.',
      },
    ],
    terminalLabel: 'Example of what Adapt shows before the branch lands',
    terminal: {
      heading: 'Checks on a copy of main',
      rows: [
        { state: 'pass', name: 'install', cmd: 'npm ci' },
        { state: 'pass', name: 'lint', cmd: 'npm run lint' },
        { state: 'pass', name: 'typecheck', cmd: 'npm run typecheck' },
        { state: 'known', name: 'unit', cmd: 'npm test', note: '3 known failures, recorded' },
        { state: 'pass', name: 'build', cmd: 'npm run build' },
      ],
      blank: 'Empty during checks: DATABASE_URL, STRIPE_SECRET_KEY',
      branch: 'Branch aqua/adapt, ready to land',
      question: 'How should it land?',
      options: ['Leave it for review', 'Open a pull request'],
      passed: 'passed',
      selected: '(selected)',
    },
    link: 'Bring an existing project',
  },
  map: {
    title: 'Design it on a map.\nFollow it in a dashboard.',
    lead: 'Optional. Draw the processes, screens and data flow before any code exists, or from the code you already have. After that the map changes together with the code.',
    points: [
      {
        title: 'Design first',
        body: 'Paste client notes, a transcript or an idea. AQUA lists the processes, asks what is missing and draws them. You correct them in plain words, and AQUA queues them as features.',
      },
      {
        title: 'Or draw it from the code',
        body: 'Every step points to a file and a symbol, and a script checks that both exist. A rule read from the code stays marked until you confirm it, because today’s code may be a bug.',
      },
      {
        title: 'True after every change',
        body: 'A script finds the processes a change touches. The commit that closes the change waits until the map is settled. When code and design disagree, AQUA asks you which one gives way.',
      },
      {
        title: 'A dashboard on your machine',
        body: 'A local page with the map, specs, stack, agents and the chat with Claude Code. Beside the chat: the feature’s steps, its spec, every diff and the subagents at work. You approve a design with a button, and the plugin blocks the agent from doing it for you.',
      },
    ],
    commandsLabel: 'Where to start',
    commands: [
      { cmd: '/aqua map <client notes>', note: 'Design a process before it is built' },
      { cmd: '/aqua map from code', note: 'Draw the map of an existing project' },
      { cmd: '/aqua-dashboard', note: 'Open the dashboard on 127.0.0.1' },
      { cmd: 'aqua .', note: 'The same from a terminal, after /aqua-dashboard install' },
    ],
    link: 'How the product map works',
  },
  limits: {
    title: 'What AQUA will not do',
    lead: 'The rules below are written into the skills. A standing permission you give, such as auto-push, covers the one action it names and stays on your machine.',
    items: [
      'Push, deploy, open tracker issues or spend money on a host without your go-ahead.',
      'Install a package, skill or plugin you have not approved, or install from a mirror when the original exists.',
      'Write a secret to a tracked file, a commit, the state file or a tracker issue. A hook also blocks a commit that would take one in.',
      'Mark a stage done on a failed check.',
      'Skip the spec, the security gate or the tests on a large feature without your yes.',
    ],
  },
  builtOn: {
    title: 'Built on tools you can check',
    lead: 'AQUA does not reinvent them or bundle them. It installs each one from its original repository: Spec Kit as part of setting up the project, the rest after you agree.',
    items: [
      { name: 'GitHub Spec Kit', role: 'A spec, a plan and tasks before code', href: 'https://github.com/github/spec-kit' },
      { name: 'Ponytail', role: 'The least code that fully solves the task', href: 'https://github.com/DietrichGebert/ponytail' },
      { name: 'Trail of Bits skills', role: 'Optional extra: differential review and static analysis', href: 'https://github.com/trailofbits/skills' },
      { name: 'Semgrep', role: 'Optional extra: pattern-based security scanning', href: 'https://github.com/semgrep/semgrep' },
      { name: 'Strix', role: 'Optional dynamic testing mapped to the OWASP Top 10', href: 'https://github.com/usestrix/strix' },
    ],
  },
  faq: {
    title: 'Questions',
    items: [
      {
        q: 'What is AQUA?',
        a: 'An open-source plugin for Claude Code, released under the MIT license. It walks a project through stages, from the first idea or the code you already have to shipped features, and records the decisions your team shares in .aqua/state.json.',
      },
      {
        q: 'Do I need to know how to code?',
        a: 'No. AQUA picks the technical options itself, says each one in one line, and a developer can change them later. Anything that costs money, needs an account or installs third-party code still waits for your yes.',
      },
      {
        q: 'Does it work on an existing project?',
        a: 'Yes. Run /aqua in a folder that has code and no AQUA state. Adapt reads the project, runs your checks in a temporary copy, and puts its own files on a separate branch for you to land.',
      },
      {
        q: 'What is spec-driven development?',
        a: 'Writing down what a feature must do, and the plan and tasks to get there, before any code exists. AQUA does this for large features with GitHub Spec Kit. Small changes skip it.',
      },
      {
        q: 'Do I have to go through every stage?',
        a: 'No. Deploy is skipped for projects that are not deployed, such as a library. An existing project goes through Adapt instead of Discover, Deploy and Init. Toolkit and Agents are recommended but can wait in any project: ask for a change and AQUA builds it first.',
      },
      {
        q: 'Does AQUA see my secrets?',
        a: 'AQUA is set up not to need them. For hosting access it first offers a CLI login you run yourself, so the token never passes through the chat, then a gitignored env file you fill in. Pasting a key is the last resort. In an existing project a local script checks the env files and shows Claude key names and host names, never the values. Secrets never go into a tracked file, a commit, the state file or a tracker issue. Hosts, access details, open security findings and your permissions stay in a local store on your machine, never in the repository. With your yes, a finding can also go to a draft advisory or a private tracker.',
      },
      {
        q: 'What does it cost?',
        a: 'AQUA is free. You need Claude Code, which has its own plans, and the tools AQUA recommends come from their own authors.',
      },
      {
        q: 'Does it work with Jira or Trello?',
        a: 'Yes, as an optional extension. Once you switch it on and connect the matching MCP server, large features open an issue, sync their tasks, and move to review or done when they close.',
      },
      {
        q: 'Can it build from a Figma design?',
        a: 'Yes, as an optional extension. Paste a Figma link into /aqua. AQUA reads the design, never writes to it, asks only what the design leaves open, and builds every screen from its tokens and components. Before a feature closes it compares the result with the design, and fixes each difference or records it in a file you can send to the client.',
      },
      {
        q: 'Can I design before anything is built?',
        a: 'Yes, with the optional product map. Run /aqua map with client notes, a transcript or an idea, even in an empty folder. AQUA draws the processes, screens and data flow, you correct them in plain words, and /aqua next picks the technology for that design and builds it. On existing code, /aqua map from code draws the map from what is there.',
      },
      {
        q: 'Is there a UI besides the terminal?',
        a: 'Yes, an optional local dashboard. /aqua-dashboard, or aqua . in a terminal, opens a page on 127.0.0.1 with the map, specs, stack, stages and agents, and runs Claude Code from the browser. It follows the project’s files while Claude works. It listens only on your machine, and its data and actions answer only to the browser it signed in.',
      },
    ],
    more: 'Read the full FAQ',
  },
  final: {
    title: 'Try it on your next project',
    lead: 'Two commands in Claude Code, then /aqua.',
    docs: 'Read the docs',
    github: 'Source on GitHub',
  },
  footer: {
    tagline: 'Open-source Claude Code plugin, MIT license.',
    madeWith: 'Made with',
    love: 'love',
    by: 'by',
    docsTitle: 'Docs',
    projectTitle: 'Project',
    docs: 'Getting started',
    stages: 'Stages',
    existing: 'Existing projects',
    source: 'Source on GitHub',
    license: 'MIT license',
    llms: 'llms.txt',
    privacy: 'Privacy',
    language: 'Language',
    navLabel: 'Footer',
  },
};

const pl: HomeContent = {
  meta: {
    title: 'AQUA: wtyczka do Claude Code od pomysłu do produkcji',
    description:
      'Otwarta wtyczka do Claude Code prowadzi nowy pomysł albo istniejący kod do produkcji: opis projektu, plan wdrożenia, szkielet, subagenci, specyfikacje i testy.',
  },
  hero: {
    title: 'Od pomysłu do produkcji, w Claude Code',
    lead: 'AQUA to otwarta wtyczka do Claude Code. Zadaje tylko pytania, od których coś zależy, stawia projekt i każdą dużą funkcję przeprowadza przez specyfikację, przegląd bezpieczeństwa i testy. Masz już kod? Przejmie też istniejący projekt.',
    copy: 'Kopiuj',
    copied: 'Skopiowano',
    copyFailed: 'Nie udało się skopiować. Zaznacz komendy i skopiuj je ręcznie.',
    commandLabels: ['Albo w Claude Code: dodaj źródło', 'Zainstaluj AQUA'],
    add: 'Dodaj AQUA w Claude',
    added: 'Już dodana? Zobacz trzy kroki na start',
    docs: 'Przeczytaj dokumentację',
    github: 'Kod na GitHubie',
    start: 'Potem w swoim projekcie',
    demo: {
      name: 'AQUA w Claude Code: instalacja, /aqua i pierwsze pytania etapu Discover',
      caption: 'Prawdziwa sesja Claude Code: instalacja, /aqua i pierwsze pytania etapu Discover. Przyspieszona, bez czekania na model.',
      transcript: 'Pokaż zapis sesji',
      play: 'Odtwórz demo',
      pause: 'Zatrzymaj demo',
    },
  },
  stages: {
    title: 'Jedna komenda, etap po etapie',
    lead: '/aqua zawsze robi następny krok i mówi, gdzie jesteś, co dalej i czy to konieczne. Możesz przerwać w dowolnym momencie, a AQUA wróci tam, gdzie skończyła.',
    asksLabel: 'AQUA pyta',
    givesLabel: 'Dostajesz',
    more: 'Więcej o tym etapie',
    tablistLabel: 'Etapy AQUA',
    pathLabel: 'Zaczynasz od',
    paths: { new: 'Nowego projektu', existing: 'Istniejącego kodu' },
    pathNote: {
      new: 'Masz już kod? Adapt zastępuje pierwsze trzy etapy.',
      existing: 'Adapt zastępuje Discover, Deploy i Init.',
    },
    replaces: 'Zamiast Discover, Deploy i Init',
    optional: 'Opcjonalnie, w dowolnej chwili',
    turnOn: 'Włączysz komendą',
    need: { required: 'Wymagany', wait: 'Może poczekać', core: 'Każda zmiana', after: 'Po 3 funkcjach' },
    edges: { existing: 'istniejący kod' },
    repeats: 'Powtarza się przy każdej zmianie',
    next: 'Następne /aqua',
    last: 'Potem wracasz do funkcji',
    previousStage: 'Poprzedni etap',
    nextStage: 'Następny etap',
    preview: 'Co /aqua robi na tym etapie',
    list: [
      {
        n: 0,
        name: 'Adapt',
        skill: 'aqua-adapt',
        summary: 'Dla projektu, który ma już kod. Zastępuje Discover, Deploy i Init.',
        asks: [
          'Czy z AQUA pracujesz tylko ty, czy cały zespół?',
          'Jak trafiają zmiany: merge czy pull request?',
          'Czy AQUA ma pilnować układu kodu, czy zostaje twój?',
          'Od czego zacząć?',
        ],
        gives: [
          'Prawdziwe komendy projektu, sprawdzone na kopii',
          'Spis błędów, które już istnieją',
          'Spec Kit i pliki AQUA na jednej gałęzi',
        ],
        href: '/pl/docs/stages/adapt',
      },
      {
        n: 1,
        name: 'Discover',
        skill: 'aqua-discover',
        summary: 'Cel, problem, użytkownicy i najmniejsza wersja, która już pomoże.',
        asks: [
          'Co projekt ma osiągnąć i dla kogo?',
          'Co dziś boli i jak ludzie sobie radzą?',
          'Masz preferowany stack, czy AQUA ma go dobrać?',
        ],
        gives: ['Definicję projektu', 'Proponowany stack z uzasadnieniem dla każdej warstwy'],
        href: '/pl/docs/stages/discover',
      },
      {
        n: 2,
        name: 'Deploy',
        skill: 'aqua-deploy',
        summary: 'Gdzie aplikacja działa i jak tam trafia. Pomijany dla biblioteki.',
        asks: [
          'Docker czy nie?',
          'Gdzie działa produkcja i czy jest staging?',
          'Baza zarządzana czy w kontenerze?',
        ],
        gives: ['Decyzje o wdrożeniu', 'Nazwy potrzebnych sekretów, nigdy ich wartości'],
        href: '/pl/docs/stages/deploy',
      },
      {
        n: 3,
        name: 'Init',
        skill: 'aqua-init',
        summary: 'Ostateczny stack, szkielet projektu i cold start, który dowodzi, że całość działa.',
        asks: ['Czy to ostateczny stack?', 'Założyć zdalne repozytorium i wypchnąć kod?'],
        gives: [
          'Repozytorium z oficjalnego generatora frameworka',
          'Spec Kit, Ponytail, testy i CI, a z Dockerem także kontenery',
          'Foldery według funkcji produktu, sprawdzane skryptem',
          'Pierwszy test smoke działającej aplikacji',
        ],
        href: '/pl/docs/stages/init',
      },
      {
        n: 4,
        name: 'Toolkit',
        skill: 'aqua-toolkit',
        summary: 'Paczki, skille, wtyczki i serwery MCP dla tego projektu, dobrane po researchu.',
        asks: [
          'Którego z podobnych kandydatów wybrać?',
          'Jak głęboko mają sięgać kontrole bezpieczeństwa?',
          'Które serwery MCP podłączyć?',
        ],
        gives: ['Tylko to, co wybierzesz, instalowane z oryginalnego źródła'],
        href: '/pl/docs/stages/toolkit',
      },
      {
        n: 5,
        name: 'Agents',
        skill: 'aqua-agents',
        summary: 'Mały zespół subagentów projektu. Każdy ma jedno zadanie.',
        asks: [
          'Których agentów utworzyć?',
          'Czy implementer może commitować, czy tylko raportuje?',
          'Jaki model dla którego agenta?',
        ],
        gives: ['Agentów w .claude/agents, podpiętych do potrzebnych skilli'],
        href: '/pl/docs/stages/agents',
      },
      {
        n: 6,
        name: 'Feature',
        skill: 'aqua-feature',
        summary: 'Pętla, która powtarza się przy każdej zmianie.',
        asks: ['Co najmniej 3 pytania przy każdej dużej funkcji, mniej, gdy nie programujesz'],
        gives: ['Przy dużej funkcji: specyfikację, plan i zadania', 'Kod po kontroli bezpieczeństwa i testach'],
        href: '/pl/docs/stages/feature',
      },
      {
        n: 7,
        name: 'Finalize',
        skill: 'aqua-finalize',
        summary: 'Instrukcje i dokumentacja napisane na podstawie tego, co faktycznie powstało. W przejętym projekcie tylko .aqua/AQUA.md, chyba że poprosisz o więcej.',
        asks: [],
        gives: [
          'CLAUDE.md, AGENTS.md i README, w których każda komenda została najpierw uruchomiona',
          'Rejestr decyzji w docs/aqua.md',
          'W cudzych plikach zmiany tylko między znacznikami AQUA',
        ],
        href: '/pl/docs/stages/finalize',
      },
      {
        n: 8,
        name: 'Figma',
        skill: 'aqua-figma',
        summary: 'Buduje ekrany według projektu z Figmy i sprawdza je z nim. Plik tylko czyta, nigdy go nie zmienia.',
        asks: [
          'Link do pliku w Figmie',
          'Serwer MCP Figmy, token czy oba?',
          'Możesz edytować plik, czy tylko go oglądać?',
        ],
        gives: [
          'Z tokenem: model ekranów, komponentów i tokenów',
          'Ekrany zbudowane według projektu i z nim porównane',
          'Listę miejsc, w których produkt różni się od projektu, z powodami',
        ],
        href: '/pl/docs/stages/figma',
        command: '/aqua figma',
      },
      {
        n: 9,
        name: 'Mapa',
        skill: 'aqua-map',
        summary: 'Cały produkt na jednej mapie: procesy, ekrany, dane i reguły. Rysujesz ją przed budową albo z kodu, który już masz.',
        asks: [
          'Co ktoś chce załatwić?',
          'Czy ten proces się zgadza i czego brakuje?',
        ],
        gives: [
          'Diagramy w docs/architecture, które poprawiasz zwykłymi słowami',
          'Funkcje w kolejce, prosto z zatwierdzonego projektu',
          'Przy każdej zmianie sprawdzenie, czy mapa nadal jest prawdziwa',
        ],
        href: '/pl/docs/concepts/map',
        command: '/aqua map',
      },
      {
        n: 10,
        name: 'Tracker',
        skill: 'aqua-tracker',
        summary: 'Pilnuje, żeby Jira albo Trello nadążały za dużymi funkcjami.',
        asks: [
          'Który projekt albo tablica?',
          'Jak funkcje i zadania przekładają się na zgłoszenia?',
          'Czy może aktualizować zgłoszenia bez pytania za każdym razem?',
        ],
        gives: [
          'Zgłoszenia utworzone ze specyfikacji i jej zadań',
          'Statusy, które zmieniają się razem z pracą',
        ],
        href: '/pl/docs/stages/tracker',
        command: '/aqua-tracker setup',
      },
      {
        n: 11,
        name: 'Dashboard',
        skill: 'aqua-dashboard',
        summary: 'Strona na twoim komputerze: czat, mapa, specyfikacje i agenci.',
        asks: [
          'Nie trzeba niczego ustawiać',
        ],
        gives: [
          'Claude Code w przeglądarce, z każdym pytaniem o zgodę',
          'Specyfikacje, zmiany w plikach i agenci obok czatu',
        ],
        href: '/pl/docs/concepts/dashboard',
        command: '/aqua-dashboard',
      },
    ],
  },
  doors: {
    title: 'Zacznij tam, gdzie jesteś',
    items: [
      {
        title: 'Pusty folder',
        body: 'Opisz pomysł. AQUA zbierze wymagania, zaplanuje wdrożenie i postawi szkielet projektu.',
        command: '/aqua Chcę zbudować <twój pomysł>',
        href: '/pl/docs/quickstart',
        link: 'Pierwsze kroki',
      },
      {
        title: 'Projekt z kodem',
        body: 'Uruchom w nim /aqua. Adapt najpierw przeczyta projekt i uruchomi jego kontrole na kopii: instalację, lint, build i testy.',
        command: '/aqua',
        href: '/pl/docs/existing-project',
        link: 'Istniejące projekty',
      },
      {
        title: 'Kolejna zmiana',
        body: 'Po prostu o nią poproś. AQUA oceni jej rozmiar i postawi ją na początku kolejki.',
        command: '/aqua <twoja zmiana>',
        href: '/pl/docs/commands',
        link: 'Komendy',
      },
    ],
  },
  loop: {
    title: 'Najpierw rozmiar zmiany',
    lead: 'AQUA najpierw ocenia każdą prośbę i wybiera jedną z dwóch ścieżek. Drobne poprawki idą szybko, a ryzykowne funkcje przechodzą pełny proces.',
    phaseLabel: 'Etap',
    small: {
      title: 'Mała zmiana',
      example: '/aqua popraw literówkę w stopce',
      when: 'Poprawka błędu albo drobna zmiana w jednym miejscu.',
      summary: 'Bez researchu i bez specyfikacji',
    },
    large: {
      title: 'Duża funkcja',
      example: '/aqua dodaj płatności Stripe',
      when: 'Nowa możliwość, zmiana modelu danych lub API albo cokolwiek przy logowaniu, płatnościach czy danych osobowych.',
      summary: 'Wszystkie etapy, ze specyfikacją i bramką bezpieczeństwa',
    },
    skipped: 'pomijane',
    phases: [
      { name: 'Rozpoznanie', small: null, large: 'Research, a potem co najmniej 3 pytania oparte na jego wynikach' },
      { name: 'Specyfikacja', small: null, large: 'Spec Kit: specify, wymagania bezpieczeństwa, clarify, checklist, plan, tasks, analyze. Plan widzisz przed kodem' },
      {
        name: 'Budowa',
        small: 'Ponytail: najmniejsza zmiana, która w pełni rozwiązuje problem',
        large: 'Ponytail: agenci projektu realizują zadania, testy powstają razem z kodem',
      },
      {
        name: 'Bezpieczeństwo',
        small: '/security-review na diffie albo pełna bramka przy ryzykownym kodzie, np. logowaniu czy sekretach. Nic, gdy zmieniły się tylko pliki tekstowe',
        large: 'Bramka bezpieczeństwa: własny przegląd AQUA, każde znalezisko sprawdzone ponownie, w miarę możliwości przez osobnego agenta, werdykt ze skryptu. Opcjonalne skanery dodają głębi',
      },
      {
        name: 'Przegląd',
        small: 'Tylko zmiany w interfejsie: sprawdzenie w przeglądarce według DESIGN.md',
        large: 'Przegląd Ponytail: wycina nadmiar, a interfejs przechodzi też przegląd designu i dostępności',
      },
      { name: 'Testy', small: 'Tylko te, których wymagają zmienione pliki. Przy tekście żadne', large: 'Każdy zestaw raz, do tego własne testy e2e funkcji' },
      {
        name: 'Commit',
        small: 'Commit z opisem, co się zmieniło i dlaczego',
        large: 'Sprawdzone kryteria akceptacji, końcowy commit, zadania w trackerze przesunięte dalej',
      },
    ],
    cadence: 'AQUA dobiera testy do zmienionych plików i puszcza każdy raz, więc mała poprawka zostaje szybka także w dużym projekcie. Pełny zestaw e2e rusza po co trzeciej dużej funkcji. Zmiany w logowaniu, płatnościach, danych osobowych, zapisanych danych i szeroko używanych komponentach uruchamiają go od razu.',
    link: 'Jak działa pętla funkcji',
  },
  adapt: {
    title: 'Masz już kod?\nZacznij od niego.',
    lead: 'Adapt wprowadza istniejący projekt do AQUA tak, żeby dalsza praca szła, jakby AQUA zbudowała go od początku. W twoim folderze nic się nie zmienia, dopóki się nie zgodzisz.',
    points: [
      {
        title: 'Kontrole na kopii',
        body: 'Twoja instalacja, lint, build i testy działają na tymczasowej kopii głównej gałęzi, tak jak w CI. Nigdy skrypty deployu, migracji ani seedów.',
      },
      {
        title: 'AQUA nie czyta wartości sekretów',
        body: 'Lokalny skrypt sprawdza pliki env i pokazuje Claude nazwy kluczy i hostów, nigdy wartości. Każdy klucz wskazujący na zdalną bazę albo usługę jest pusty, gdy działają kontrole.',
      },
      {
        title: 'Dzisiejsze błędy są zapisane',
        body: 'Kontrole, które już nie przechodzą, trafiają na listę. Kolejne funkcje nie mogą dodać nowych błędów. Taki próg da się spełnić w prawdziwym projekcie.',
      },
      {
        title: 'Ty decydujesz, jak to trafi do repo',
        body: 'Pliki AQUA lądują na gałęzi aqua/adapt. Możesz ją scalić, otworzyć pull request albo zostawić. Podsumowanie kończy się komendami, które wszystko cofają.',
      },
    ],
    terminalLabel: 'Przykład tego, co Adapt pokazuje przed domknięciem gałęzi',
    terminal: {
      heading: 'Kontrole na kopii gałęzi main',
      rows: [
        { state: 'pass', name: 'install', cmd: 'npm ci' },
        { state: 'pass', name: 'lint', cmd: 'npm run lint' },
        { state: 'pass', name: 'typecheck', cmd: 'npm run typecheck' },
        { state: 'known', name: 'unit', cmd: 'npm test', note: '3 znane błędy, zapisane' },
        { state: 'pass', name: 'build', cmd: 'npm run build' },
      ],
      blank: 'Puste podczas kontroli: DATABASE_URL, STRIPE_SECRET_KEY',
      branch: 'Gałąź aqua/adapt gotowa',
      question: 'Jak ma trafić do repo?',
      options: ['Zostaw do przejrzenia', 'Otwórz pull request'],
      passed: 'zaliczone',
      selected: '(wybrane)',
    },
    link: 'Wprowadź istniejący projekt',
  },
  map: {
    title: 'Zaprojektuj na mapie.\nŚledź w dashboardzie.',
    lead: 'Opcjonalnie. Narysuj procesy, ekrany i przepływ danych, zanim powstanie kod, albo z kodu, który już masz. Potem mapa zmienia się razem z kodem.',
    points: [
      {
        title: 'Najpierw projekt',
        body: 'Wklej notatki od klienta, transkrypcję albo pomysł. AQUA wypisze procesy, zapyta o to, czego brakuje, i je narysuje. Poprawiasz je zwykłymi słowami, a AQUA dodaje je do kolejki jako funkcje.',
      },
      {
        title: 'Albo mapa z kodu',
        body: 'Każdy krok wskazuje plik i symbol, a skrypt sprawdza, że oba istnieją. Zasada odczytana z kodu zostaje oznaczona, dopóki jej nie potwierdzisz, bo dzisiejszy kod może być błędem.',
      },
      {
        title: 'Zgodna z kodem po każdej zmianie',
        body: 'Skrypt znajduje procesy, których dotyka zmiana. Commit zamykający zmianę czeka, aż mapa będzie aktualna. Gdy kod i projekt się różnią, AQUA pyta, które z nich ustępuje.',
      },
      {
        title: 'Dashboard na twoim komputerze',
        body: 'Lokalna strona z mapą, specyfikacjami, stackiem, agentami i czatem z Claude Code. Obok czatu: kroki funkcji, jej specyfikacja, każdy diff i pracujący subagenci. Projekt zatwierdzasz przyciskiem, a wtyczka blokuje agentowi zrobienie tego za ciebie.',
      },
    ],
    commandsLabel: 'Od czego zacząć',
    commands: [
      { cmd: '/aqua map <notatki od klienta>', note: 'Zaprojektuj proces, zanim powstanie' },
      { cmd: '/aqua map from code', note: 'Narysuj mapę istniejącego projektu' },
      { cmd: '/aqua-dashboard', note: 'Otwórz dashboard na 127.0.0.1' },
      { cmd: 'aqua .', note: 'To samo z terminala, po /aqua-dashboard install' },
    ],
    link: 'Jak działa mapa produktu',
  },
  limits: {
    title: 'Czego AQUA nie zrobi',
    lead: 'Te zasady są zapisane w skillach. Stała zgoda, którą dasz, na przykład na automatyczny push, obejmuje tylko tę jedną czynność i zostaje na twoim komputerze.',
    items: [
      'Nie wypchnie kodu, nie wdroży, nie założy zgłoszeń w trackerze i nie wyda pieniędzy na hosting bez twojej zgody.',
      'Nie zainstaluje paczki, skilla ani wtyczki, których nie zatwierdzisz, ani nie zainstaluje kopii, gdy istnieje oryginał.',
      'Nie zapisze sekretu w śledzonym pliku, commicie, pliku stanu ani zgłoszeniu w trackerze. Commit z sekretem dodatkowo blokuje hook.',
      'Nie oznaczy etapu jako ukończonego, gdy któraś kontrola nie przeszła.',
      'Nie pominie bez twojej zgody specyfikacji, bramki bezpieczeństwa ani testów przy dużej funkcji.',
    ],
  },
  builtOn: {
    title: 'Narzędzia, które możesz sprawdzić',
    lead: 'AQUA ich nie przepisuje i nie dołącza do siebie. Każde instaluje z oryginalnego repozytorium: Spec Kit przy stawianiu projektu, resztę po twojej zgodzie.',
    items: [
      { name: 'GitHub Spec Kit', role: 'Specyfikacja, plan i zadania przed kodem', href: 'https://github.com/github/spec-kit' },
      { name: 'Ponytail', role: 'Najmniej kodu, który w pełni rozwiązuje zadanie', href: 'https://github.com/DietrichGebert/ponytail' },
      { name: 'Skille Trail of Bits', role: 'Opcjonalny dodatek: differential review i analiza statyczna', href: 'https://github.com/trailofbits/skills' },
      { name: 'Semgrep', role: 'Opcjonalny dodatek: skanowanie bezpieczeństwa oparte na wzorcach', href: 'https://github.com/semgrep/semgrep' },
      { name: 'Strix', role: 'Opcjonalne testy dynamiczne według OWASP Top 10', href: 'https://github.com/usestrix/strix' },
    ],
  },
  faq: {
    title: 'Pytania',
    items: [
      {
        q: 'Czym jest AQUA?',
        a: 'Otwartą wtyczką do Claude Code na licencji MIT. Prowadzi projekt etapami, od pomysłu albo istniejącego kodu do wdrożonych funkcji, a decyzje, które dzieli zespół, zapisuje w .aqua/state.json.',
      },
      {
        q: 'Czy muszę umieć programować?',
        a: 'Nie. Wybory techniczne AQUA podejmuje sama, każdy opisuje jednym zdaniem, a programista może je później zmienić. Na to, co kosztuje, wymaga konta albo instaluje cudzy kod, nadal czeka na twoją zgodę.',
      },
      {
        q: 'Czy działa z istniejącym projektem?',
        a: 'Tak. Uruchom /aqua w folderze, który ma kod, a nie ma stanu AQUA. Adapt przeczyta projekt, uruchomi kontrole na tymczasowej kopii i zapisze swoje pliki na osobnej gałęzi. Potem decydujesz, czy ją scalić, otworzyć pull request, czy zostawić.',
      },
      {
        q: 'Czym jest spec-driven development?',
        a: 'To praca, w której najpierw zapisujesz, co funkcja ma robić, a potem plan i zadania. Dopiero na końcu powstaje kod. AQUA robi tak przy dużych funkcjach, z pomocą GitHub Spec Kit. Małe zmiany idą krótką ścieżką.',
      },
      {
        q: 'Czy muszę przechodzić przez każdy\u00a0etap?',
        a: 'Nie. Deploy jest pomijany w projektach, których się nie wdraża, na przykład w bibliotece. Istniejący projekt przechodzi Adapt zamiast Discover, Deploy i Init. Toolkit i Agents są zalecane, ale w każdym projekcie mogą poczekać: poproś o zmianę, a AQUA zrobi ją najpierw.',
      },
      {
        q: 'Czy AQUA widzi moje sekrety?',
        a: 'AQUA jest tak zbudowana, żeby ich nie potrzebować. Do kont hostingowych najpierw proponuje logowanie przez CLI, które uruchamiasz sam, więc token nie przechodzi przez czat. Potem plik env w .gitignore, który sam uzupełniasz. Wklejenie klucza to ostateczność. W istniejącym projekcie pliki env sprawdza lokalny skrypt, który pokazuje Claude nazwy kluczy i hostów, nigdy wartości. Sekret nigdy nie trafia do śledzonego pliku, commita, pliku stanu ani trackera. Hosty, dane dostępowe, otwarte znaleziska bezpieczeństwa i twoje zgody zostają w magazynie lokalnym na twoim komputerze, nigdy w repozytorium. Za twoją zgodą znalezisko może też trafić do szkicu advisory albo prywatnego trackera.',
      },
      {
        q: 'Ile to kosztuje?',
        a: 'AQUA jest darmowa. Potrzebujesz Claude Code, który ma własne plany, a narzędzia polecane przez AQUA pochodzą od swoich autorów.',
      },
      {
        q: 'Czy działa z Jirą albo Trello?',
        a: 'Tak, jako opcjonalne rozszerzenie. Gdy je włączysz i podłączysz odpowiedni serwer MCP, duże funkcje dostają zgłoszenie, ich zadania się synchronizują, a po zamknięciu funkcji zgłoszenie przechodzi do przeglądu albo do ukończonych.',
      },
      {
        q: 'Czy zbuduje aplikację według projektu z Figmy?',
        a: 'Tak, jako opcjonalne rozszerzenie. Wklej link do Figmy w /aqua. AQUA czyta projekt, nigdy w nim nie zapisuje, pyta tylko o to, czego projekt nie rozstrzyga, i buduje każdy ekran z jego tokenów i komponentów. Przed zamknięciem funkcji porównuje wynik z projektem, a każdą różnicę poprawia albo zapisuje w pliku, który możesz wysłać klientowi.',
      },
      {
        q: 'Czy mogę zaprojektować system, zanim powstanie?',
        a: 'Tak, z opcjonalną mapą produktu. Uruchom /aqua map z notatkami od klienta, transkrypcją albo pomysłem, nawet w pustym folderze. AQUA narysuje procesy, ekrany i przepływ danych, ty poprawisz je zwykłymi słowami, a /aqua next dobierze do tego projektu technologię i go zbuduje. W istniejącym projekcie /aqua map from code rysuje mapę z tego, co już jest.',
      },
      {
        q: 'Czy jest interfejs poza terminalem?',
        a: 'Tak, opcjonalny lokalny dashboard. /aqua-dashboard albo aqua . w terminalu otwiera stronę na 127.0.0.1 z mapą, specyfikacjami, stackiem, etapami i agentami, a Claude Code uruchamiasz z przeglądarki. Strona śledzi pliki projektu, gdy Claude pracuje. Nasłuchuje tylko na twoim komputerze, a dane i akcje udostępnia wyłącznie przeglądarce, którą sam zalogował.',
      },
    ],
    more: 'Przeczytaj całe FAQ',
  },
  final: {
    title: 'Wypróbuj ją przy następnym projekcie',
    lead: 'Dwie komendy w Claude Code, a potem /aqua.',
    docs: 'Przeczytaj dokumentację',
    github: 'Kod na GitHubie',
  },
  footer: {
    tagline: 'Otwarta wtyczka do Claude Code na licencji MIT.',
    madeWith: 'Stworzone z',
    love: 'miłością',
    by: 'przez',
    docsTitle: 'Dokumentacja',
    projectTitle: 'Projekt',
    docs: 'Pierwsze kroki',
    stages: 'Etapy',
    existing: 'Istniejące projekty',
    source: 'Kod na GitHubie',
    license: 'Licencja MIT',
    llms: 'llms.txt',
    privacy: 'Prywatność',
    language: 'Język',
    navLabel: 'Stopka',
  },
};

// Polish copy keeps one-letter words off line ends; commands and URLs stay as written.
const plTypeset = bindShortWordsDeep(pl, new Set(['href', 'cmd', 'command', 'skill']));

export const homeContent = { en, pl: plTypeset } as const;

export function getHomeContent(lang: string): HomeContent {
  return lang === 'pl' ? plTypeset : en;
}
