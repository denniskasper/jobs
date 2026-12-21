import './run-log.ts';
import { execFileSync } from 'node:child_process';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { claudeCode, createSandbox, type LoggingOption } from '@ai-hero/sandcastle';
import { docker } from '@ai-hero/sandcastle/sandboxes/docker';
import { baseForRun } from './branch-check.ts';

// Works through this repository's `ready-for-agent` tickets one by one, in one sandbox, and leaves
// the commits on `sandcastle/work`. Per ticket: an agent implements it, then a second one reviews
// what was committed with the `code-review` skill and fixes what it finds. A person reads that
// branch, fast-forwards `main` to it and pushes. Pushing `main` deploys, so nothing here pushes.
// Run this from the repository root with: pnpm --dir .sandcastle sandcastle
// (after `pnpm --dir .sandcastle install` once; the run builds the sandbox's image first, since the
// machine's Docker cleanup can delete it between runs)

// This folder, and the repository it belongs to. Worked out rather than written down, so the
// runner works in any clone.
const HERE = dirname(fileURLToPath(import.meta.url));
const REPO = dirname(HERE);
const BRANCH = 'sandcastle/work';
const MAX_TICKETS = 6;

// One folder per ticket, and one file per stage of a run, so the log of the ticket being checked
// is found without reading through the others: logs/issue-<n>/<run>-<stage>.log
const RUN_ID = new Date().toISOString().replace(/[:.]/g, '-');
const logTo = (...parts: string[]): LoggingOption => ({
  type: 'file',
  path: join(HERE, 'logs', ...parts),
});

const agent = () => claudeCode('claude-opus-5-5');

function git(...args: string[]): string {
  return execFileSync('git', args, { cwd: REPO, encoding: 'utf8' }).trim();
}

interface Ticket {
  readonly number: number;
  readonly title: string;
}

/** The tickets ready now, lowest number first, given what the branch already holds. */
function ready(): Ticket[] {
  const exists = (() => {
    try {
      git('rev-parse', '--verify', '--quiet', `refs/heads/${BRANCH}`);
      return true;
    } catch {
      return false;
    }
  })();
  const lines = execFileSync('bash', [join(HERE, 'scripts', 'ready.sh'), exists ? BRANCH : 'main'], {
    cwd: REPO,
    encoding: 'utf8',
  });
  return lines
    .split('\n')
    .filter((line) => line.trim() !== '')
    .map((line) => JSON.parse(line) as Ticket);
}

let baseBranch: string;
try {
  baseBranch = baseForRun(REPO, BRANCH);
} catch (error) {
  console.error(error instanceof Error ? error.message : error);
  process.exit(1);
}

// Tried in this run, whether it ended in a commit or in a comment that the agent is blocked.
const attempted = new Set<number>();
const next = () => ready().find((ticket) => !attempted.has(ticket.number));

if (next() === undefined) {
  console.log('No ticket is ready. Nothing was started.');
  process.exit(0);
}

const sandbox = await createSandbox({
  branch: BRANCH,
  baseBranch,
  cwd: REPO,
  sandbox: docker({
    imageName: 'sandcastle:jobs',
    mounts: [
      // The host's pip cache, so creating the virtualenv does not download every package again.
      { hostPath: '~/.cache/pip', sandboxPath: '/home/agent/.cache/pip' },
      // Playwright's browsers, kept so Chromium is downloaded once and not on every run. A cache
      // of the sandbox's own: installing into the host's would delete the browsers of every host
      // project the sandbox cannot see, since Playwright removes what it takes for unused.
      {
        hostPath: '~/.cache/ms-playwright-sandcastle',
        sandboxPath: '/home/agent/.cache/ms-playwright',
      },
    ],
  }),
  hooks: {
    sandbox: {
      // One command, not several: Sandcastle runs the commands of one hook in parallel, and each
      // of these needs the one before it.
      onSandboxReady: [
        {
          // AGENTS.md asks for a virtualenv built with Python 3.14 itself. Then the browser the
          // Playwright just installed expects: already in the mounted cache unless Playwright
          // was upgraded, in which case it is fetched once. Then the pages, without which the
          // browser tests skip.
          command:
            "python3.14 -m venv .venv && .venv/bin/pip install -q -e '.[dev]'" +
            ' && .venv/bin/playwright install --only-shell chromium' +
            ' && cd frontend && npm ci --no-audit --no-fund && npm run build',
          timeoutMs: 600_000,
        },
      ],
    },
  },
});

try {
  for (let worked = 0; worked < MAX_TICKETS; worked++) {
    // Worked out afresh each time: the last ticket's commit may have made more of them ready.
    const ticket = next();
    if (ticket === undefined) break;
    attempted.add(ticket.number);
    console.log(`\n=== #${ticket.number} ${ticket.title} ===\n`);

    const since = git('rev-parse', BRANCH);
    const stage = (name: string, maxIterations: number) =>
      sandbox.run({
        name,
        logging: logTo(`issue-${ticket.number}`, `${RUN_ID}-${name}.log`),
        maxIterations,
        agent: agent(),
        promptFile: join(HERE, `${name}-prompt.md`),
        promptArgs: {
          TASK_ID: String(ticket.number),
          ISSUE_TITLE: ticket.title,
          BRANCH,
          SINCE: since,
        },
      });

    await stage('implement', 3);
    if (git('rev-parse', BRANCH) === since) {
      console.log(`#${ticket.number}: no commit, so nothing to review. See its comments.`);
      continue;
    }
    await stage('review', 1);
    console.log(`#${ticket.number}: ${git('rev-list', '--count', `${since}..${BRANCH}`)} commit(s).`);
  }
} finally {
  await sandbox.close();
}

console.log(`\nDone. Review with: git log --stat main..${BRANCH}`);
