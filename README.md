<div align="center">

# 🧭 PIRL — Plan · Implement · Review Layer

**Give your AI coding agent a team, a plan and a review — in one `npx` command.**

[![npm version](https://img.shields.io/npm/v/pirl-framework?color=2f6fe4&label=npm)](https://www.npmjs.com/package/pirl-framework)
[![license](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![node](https://img.shields.io/badge/node-%E2%89%A518-339933?logo=node.js&logoColor=white)](https://nodejs.org)
[![python](https://img.shields.io/badge/python-%E2%89%A53.9-3776AB?logo=python&logoColor=white)](https://www.python.org)

[⚡ Quick Start](#-quick-start) · [🧰 Hosts](#-supported-hosts) · [🔧 Commands](#-commands) · [📖 Docs](#-documentation)

</div>

---

## 🤔 Why PIRL?

PIRL turns the AI coding agent you already use into a small, disciplined team, running entirely on instruction files:

- 📝 **Plan → 🔨 Implement → 🔍 Review → 🧠 Learn.** Work is settled into tasks with quality gates, implemented, checked against those gates on the source, and audited at the end of a package.
- 👥 **Specialist roles.** Each layer hands the work to roles such as `business-analyst` or `code-reviewer`: the coordinator performs most roles itself and loads each one only when its step needs it, while the roles that check output or conclusions of the same session run in a sub-agent, so no role verifies its own output.
- 🧠 **Self-improving.** At the end of a package, `pirl-learn` (`process-auditor`) audits the structured execution records and fixes the framework's own instructions at the root cause.
- 🔒 **Safe by default.** The agent never commits, pushes, deploys or touches secrets without your explicit request.

PIRL calls no model and needs no API key: your host runs it with the model you already chose.

---

## ⚡ Quick Start

At the root of your repository:

```powershell
npx pirl-framework
```

The installer copies the framework into `.pirl/`, asks which hosts you use and writes their adapter files.
In a script or CI, name the hosts: `npx pirl-framework init --host claude,codex`.

Commit `.pirl/` and the adapter files so the whole team shares the same rules; Plans, reports and records stay out of Git through `.pirl/.gitignore`.
Then open your host at the repository root and invoke a skill by its command, followed by your request in plain words:

| You want to | Example request |
| --- | --- |
| Plan | `/pirl-plan Customers get an email when an order is cancelled` |
| Implement a Plan task | `/pirl-implement Plan T01` |
| Implement a request directly | `/pirl-implement Add a "Copy link" button to the order page` |
| Review a Plan task | `/pirl-review the implementation of Plan T01` |
| Review directly | `/pirl-review PR #42`, `/pirl-review the uncommitted changes` or `/pirl-review src/billing/` |
| Fix per a Review | `/pirl-implement Fix per report <report path>` |
| Learn (audit package) | `/pirl-learn plan set <plan-set>` |
| Work outside a Plan | `/pirl-standalone Update the AGENTS.md of this repository` |
| Change the framework | `/pirl-maintain Fix the cleanup rule in the router` |

A skill runs only when you invoke its command; a request without a command is answered as ordinary work, and a Plan, a Review report or a framework change is not started without its command.
Codex CLI invokes a skill with `$` in place of `/` (`$pirl-implement …`).
A direct `/pirl-implement` makes no Plan and writes no file of its own: your request is the requirements, and the run is kept in its execution record; a direct `/pirl-review` needs no Plan or record, writes no file of its own, gives its result in the reply and keeps the history in its execution record, reviewing against your request, or against the requirements the change itself shows.

---

## 🧰 Supported Hosts

| Host | `--host` | Instructions loaded in every session | Skills |
| --- | --- | --- | --- |
| Claude Code | `claude` | `.claude/rules/pirl.md` | `.claude/skills/pirl-*/` |
| GitHub Copilot | `copilot` | `.github/instructions/pirl.instructions.md` | `.github/skills/pirl-*/` |
| Codex CLI | `codex` | A marked block in `AGENTS.md` | `.agents/skills/pirl-*/` |
| Cursor | `cursor` | `.cursor/rules/pirl.mdc` | `.cursor/skills/pirl-*/` |
| Gemini CLI | `gemini` | A marked block in `GEMINI.md` | `.gemini/skills/pirl-*/` |
| Antigravity | `antigravity` | `.agents/rules/pirl.md` | `.agents/skills/pirl-*/` |

Each skill runs only on your command.
Claude Code, GitHub Copilot and Cursor read `disable-model-invocation: true` in each skill entry, and Codex CLI reads `allow_implicit_invocation: false` in each skill's `agents/openai.yaml`.
Gemini CLI and Antigravity have no such setting, so each skill entry tells the agent not to follow a skill you did not invoke; Gemini CLI also gets the `/pirl-*` commands in `.gemini/commands/`.

In a file you own, PIRL writes only between `<!-- pirl:begin -->` and `<!-- pirl:end -->`, and it never writes to `CLAUDE.md`.
Antigravity does not read the `.gemini/` folder of the workspace, so it has its own adapter.
It truncates a rule file past 24,000 bytes, so `.agents/rules/pirl.md` holds `.pirl/AGENTS.md` alone, and only points to it once that file no longer fits; Codex CLI and Antigravity share `.agents/skills/`.

### Browser MCP server

Layout verification drives a browser through an MCP server, so a new install also registers one in the project-level MCP file of each host that has one: `.mcp.json` (Claude Code), `.codex/config.toml` (Codex CLI), `.cursor/mcp.json` (Cursor), `.gemini/settings.json` (Gemini CLI) and `.agents/mcp_config.json` (Antigravity).
The entry runs `node .pirl/bin/pirl.mjs mcp`, which starts a version-pinned Playwright MCP server through `npx`; it needs Node, npm and a browser on the machine, and nothing in your project.
The command sits between the host and the server and hides the server's code-running tool (`browser_run_code_unsafe`): it leaves the tool list and calls to it are refused.
The host asks you to approve the server, or to trust the folder, before it runs; restart the host after the install.
Codex CLI reads `.codex/config.toml` only in a project you marked as trusted, and its entry allows the server 60 seconds to start, since the first start downloads it.
PIRL creates such a file only when it is absent and never overwrites one you own or edited: it prints the entry to add by hand instead.
GitHub Copilot has no project-level file, so register the command `node .pirl/bin/pirl.mjs mcp` as an MCP server yourself.
Skip it with `--no-mcp`; an installation made before this setting existed keeps it off until you run `node .pirl/bin/pirl.mjs sync --mcp`.

---

## 🔧 Commands

| Command | What it does |
| --- | --- |
| `npx pirl-framework` | Installs PIRL; once installed, shows its status and offers to add hosts, update or remove hosts |
| `npx pirl-framework@latest update` | Updates `.pirl/` and keeps local improvements; on conflicts it changes nothing until you resolve them and run `update --continue` |
| `npx pirl-framework remove --host <list>` | Removes those hosts' adapter files; delete `.pirl/` to uninstall |
| `node .pirl/bin/pirl.mjs sync` | Regenerates the adapter files after `.pirl/` changed |

Options: `--host <list>`, `--yes`, `--dir <folder>`, `--force` (overwrite adapters edited by hand), `--mcp` / `--no-mcp` (register or stop registering the browser MCP server), `--help`.

---

## 📖 Documentation

| To learn about | Read |
| --- | --- |
| Core rules, flow, roles, target repository | [`AGENTS.md`](AGENTS.md) |
| How the agent presents its answers | [`CONTEXT.md`](CONTEXT.md) |
| Layer boundaries, shared contracts, self-improvement | [Router](.agents/instructions/layered-task-execution.instructions.md) |
| Running each kind of work | [`.skills/`](.skills/) |
| Framework structure, role catalog, checks | [Standalone and maintenance instructions](.agents/instructions/standalone-and-maintenance.instructions.md) |

To work on PIRL itself, clone this repository and run the tests at its root:

```powershell
python -B -m unittest discover -s .agents/evals/tests -p "test_*.py"
```

To release a version, raise `version` in `package.json` and add its `## [X.Y.Z]` section to `CHANGELOG.md` in the pull request.
Once it is merged into `main`, the [publish workflow](.github/workflows/publish.yml) runs the tests, publishes the package to npm with provenance and creates the `vX.Y.Z` tag and its GitHub release; a merge that keeps a version npm already has publishes nothing.

---

## 📄 License

[MIT](LICENSE) © tdmadc107
