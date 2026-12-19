#!/usr/bin/env node
// Installs PIRL into a workspace as `.pirl/`, creates the adapter files each host loads, keeps them in sync with
// `.pirl/` and updates the framework without losing local improvements. No dependencies beyond Node and Git.

import { spawn, spawnSync } from "node:child_process";
import crypto from "node:crypto";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import readline from "node:readline/promises";
import { fileURLToPath } from "node:url";
import zlib from "node:zlib";

const PACKAGE = "pirl-framework";
const DIR = ".pirl";
const MANIFEST = "manifest.json";
const UPDATE = ".tmp/update";
const BEGIN = "<!-- pirl:begin -->";
const END = "<!-- pirl:end -->";
// The browser MCP server that layout verification drives. Hosts run it through the `mcp` command below, so this pin
// is the only place that names its package and version, and a new pin never rewrites a host's file.
// `--caps=network` enables the tool that answers requests with mocks; `--isolated` keeps profile state between captures out.
const MCP_SERVER = "playwright";
const MCP_PACKAGE = "@playwright/mcp@0.0.83";
const MCP_ARGS = ["--headless", "--isolated", "--caps=network"];
const SOURCE = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
// The copy inside a workspace carries a manifest; the package itself does not.
const INSTALLED = fs.existsSync(path.join(SOURCE, MANIFEST));

// Where each host looks for the instructions it loads in every session and for project skills.
// `file` adapters are whole files owned by PIRL; `block` adapters are a marked block inside a file the user may own.
// `pointer` adapters hold `.pirl/AGENTS.md` alone while the file has no other content, and only point to it once the
// file also holds the user's own content: the host stops reading its instruction files past a size cap that the full
// text, or the user's content with `.pirl/AGENTS.md`, could exceed.
// A `file` adapter with a `cap` belongs to such a host too: it holds `.pirl/AGENTS.md` alone, and only points to it
// once `.pirl/AGENTS.md` no longer fits.
// A skill runs only when the user invokes it by its command (`.pirl/AGENTS.md`, Choosing a layer). `explicitOnly` is how
// the host is told not to select a skill on its own: `frontmatter` adds `disable-model-invocation: true` to the skill
// entry, `openai` writes the entry's `agents/openai.yaml` with `allow_implicit_invocation: false`; a host without such a
// setting relies on the rule in the entry's text. `commands` is the folder of the host's own slash commands, for a host
// whose skills have no command of their own.
// `mcp` is the project-level file where the host reads MCP servers, its `format` (JSON unless named), the key that holds
// them and the `fields` the host needs on a local server besides the command; a host without a project-level file has no
// `mcp` and is told to register the server by hand.
const HOSTS = {
  claude: {
    label: "Claude Code",
    instructions: { kind: "file", path: ".claude/rules/pirl.md", frontmatter: "" },
    skills: ".claude/skills",
    explicitOnly: "frontmatter",
    mcp: { path: ".mcp.json", key: "mcpServers" },
    detect: [".claude", "CLAUDE.md"],
  },
  copilot: {
    label: "GitHub Copilot",
    instructions: { kind: "file", path: ".github/instructions/pirl.instructions.md", frontmatter: '---\napplyTo: "**"\n---\n\n' },
    skills: ".github/skills",
    explicitOnly: "frontmatter",
    detect: [".github/copilot-instructions.md", ".github/instructions", ".github/skills"],
  },
  codex: {
    label: "Codex CLI",
    // Codex stops reading AGENTS.md files once they reach `project_doc_max_bytes`, 32 KiB by default.
    instructions: { kind: "block", path: "AGENTS.md", pointer: true, cap: 32 * 1024 },
    skills: ".agents/skills",
    explicitOnly: "openai",
    // Codex reads `.codex/config.toml` only in a trusted project, and gives up on a server that has not started within
    // `startup_timeout_sec`, 10 by default, which the first start can exceed while npx downloads the pinned server.
    mcp: { path: ".codex/config.toml", format: "toml", key: "mcp_servers", fields: { startup_timeout_sec: 60 } },
    detect: [".codex"],
  },
  cursor: {
    label: "Cursor",
    instructions: { kind: "file", path: ".cursor/rules/pirl.mdc", frontmatter: "---\ndescription: PIRL framework rules\nalwaysApply: true\n---\n\n" },
    skills: ".cursor/skills",
    explicitOnly: "frontmatter",
    mcp: { path: ".cursor/mcp.json", key: "mcpServers", fields: { type: "stdio" } },
    detect: [".cursor"],
  },
  gemini: {
    label: "Gemini CLI",
    instructions: { kind: "block", path: "GEMINI.md" },
    skills: ".gemini/skills",
    commands: ".gemini/commands",
    mcp: { path: ".gemini/settings.json", key: "mcpServers" },
    detect: [".gemini", "GEMINI.md"],
  },
  antigravity: {
    label: "Antigravity",
    // Antigravity discards a rule file without a valid `trigger` and truncates one past 24,000 bytes.
    // It reads skills from the same folder as Codex CLI, so both hosts share those files.
    instructions: { kind: "file", path: ".agents/rules/pirl.md", frontmatter: "---\ntrigger: always_on\n---\n\n", cap: 24000 },
    skills: ".agents/skills",
    mcp: { path: ".agents/mcp_config.json", key: "mcpServers" },
    detect: [".agents/rules", ".agents/mcp_config.json", ".agent"],
  },
};
// Personal skill folders: a skill there with the same name can take precedence over the project's one.
const PERSONAL_SKILLS = [
  ".claude/skills", ".copilot/skills", ".agents/skills", ".codex/skills", ".cursor/skills", ".gemini/skills",
  ".gemini/config/skills", ".gemini/antigravity/skills", ".gemini/antigravity-cli/skills",
];

class Failure extends Error {
  constructor(message, code = 1) {
    super(message);
    this.code = code;
  }
}

const fail = (message, code) => {
  throw new Failure(message, code);
};
// Line endings are compared as LF: Git on Windows checks text out with CRLF, and that is no change of content.
const lf = (data) => (typeof data === "string" ? data : data.toString("utf8")).replace(/\r\n/g, "\n");
const sha = (data) => crypto.createHash("sha256").update(lf(data)).digest("hex");
const posix = (p) => p.split(path.sep).join("/");
const read = (file) => (fs.existsSync(file) ? fs.readFileSync(file) : null);
const readText = (file) => (fs.existsSync(file) ? fs.readFileSync(file, "utf8") : null);
const interactive = () => Boolean(process.stdin.isTTY && process.stdout.isTTY);
// The line ending a file mostly uses, so a rewrite keeps one line ending throughout the file; a new file uses LF.
function eolOf(data) {
  if (data === null) return "\n";
  const text = typeof data === "string" ? data : data.toString("utf8");
  const crlf = (text.match(/\r\n/g) || []).length;
  return crlf > (text.match(/\n/g) || []).length - crlf ? "\r\n" : "\n";
}
const withEol = (text, eol) => lf(text).replace(/\n/g, eol);

function write(file, data) {
  fs.mkdirSync(path.dirname(file), { recursive: true });
  fs.writeFileSync(file, data);
}

// Removes a file, then each parent left empty, stopping at `stop`.
function removeFile(file, stop) {
  if (fs.existsSync(file)) fs.rmSync(file);
  let dir = path.dirname(file);
  while (dir.startsWith(stop + path.sep) && fs.existsSync(dir) && fs.readdirSync(dir).length === 0) {
    fs.rmdirSync(dir);
    dir = path.dirname(dir);
  }
}

// ---------- arguments ----------

const USAGE = `Usage: npx ${PACKAGE} [command] [options]

Commands:
  init        Install PIRL into ${DIR}/ of the current folder and create the host adapters (default
              when ${DIR}/ is missing). Run again with --host to add hosts.
  update      Update ${DIR}/ to this package's version, keeping local improvements; --continue
              finishes an update that stopped on conflicts.
  remove      Remove the adapters of the hosts named with --host (${DIR}/ itself is kept).
  sync        Regenerate the adapters from ${DIR}/ after its files changed.
  check       Exit with an error when an adapter is missing or out of date.
  status      Show the installed version, hosts, the browser MCP setting and local changes.
  mcp         Run the browser MCP server that layout verification drives (hosts start this command; it
              prints nothing but the protocol and hides the server's code-running tool).

Options:
  --host <list>      Hosts, comma-separated: ${Object.keys(HOSTS).join(", ")}
  --yes              Confirm every question.
  --dir <folder>     Workspace folder (default: the current folder).
  --force            Overwrite adapters that were edited by hand.
  --mcp, --no-mcp    Register or stop registering the browser MCP server in the project-level MCP file of
                     each host that has one. A new install registers it unless --no-mcp is given; an
                     existing install keeps its setting until one of the two is given.
  --base-dir <dir>   update: the files of the installed version, instead of downloading them.
  --continue         update: apply an update whose conflicts were resolved.
`;

function parseArgs(argv) {
  const opts = { command: null, host: null, yes: false, force: false, continue: false, dir: null, baseDir: null, mcp: null };
  for (let i = 0; i < argv.length; i++) {
    const arg = argv[i];
    const value = () => {
      if (i + 1 >= argv.length) fail(`${arg} needs a value`);
      return argv[++i];
    };
    if (arg === "--host") opts.host = value().split(",").map((h) => h.trim().toLowerCase()).filter(Boolean);
    else if (arg === "--dir") opts.dir = value();
    else if (arg === "--base-dir") opts.baseDir = value();
    else if (arg === "--yes" || arg === "-y") opts.yes = true;
    else if (arg === "--force") opts.force = true;
    else if (arg === "--continue") opts.continue = true;
    else if (arg === "--mcp") opts.mcp = true;
    else if (arg === "--no-mcp") opts.mcp = false;
    else if (arg === "--help" || arg === "-h") opts.command = "help";
    else if (arg === "--version" || arg === "-v") opts.command = "version";
    else if (!arg.startsWith("-") && !opts.command) opts.command = arg;
    else fail(`unknown argument: ${arg}\n\n${USAGE}`);
  }
  for (const host of opts.host || []) if (!HOSTS[host]) fail(`unknown host: ${host} (known: ${Object.keys(HOSTS).join(", ")})`);
  return opts;
}

async function ask(question) {
  const rl = readline.createInterface({ input: process.stdin, output: process.stdout });
  try {
    return (await rl.question(question)).trim();
  } finally {
    rl.close();
  }
}

async function confirm(question, opts) {
  if (opts.yes) return true;
  if (!interactive()) return false;
  return /^y(es)?$/i.test(await ask(`${question} [y/N] `));
}

// ---------- package and manifest ----------

function packageVersion() {
  if (INSTALLED) return JSON.parse(fs.readFileSync(path.join(SOURCE, MANIFEST), "utf8")).version;
  return JSON.parse(fs.readFileSync(path.join(SOURCE, "package.json"), "utf8")).version;
}

// npm renames a published `.gitignore` to `.npmignore` when it unpacks a package, so read it back from there.
function sourcePath(root, rel) {
  const file = path.join(root, rel);
  if (rel === ".gitignore" && !fs.existsSync(file) && fs.existsSync(path.join(root, ".npmignore"))) return path.join(root, ".npmignore");
  return file;
}

// The framework files of the package: its `files` list, plus LICENSE and README.md.
function frameworkFiles(root) {
  const pkg = JSON.parse(fs.readFileSync(path.join(root, "package.json"), "utf8"));
  const out = new Set(["LICENSE", "README.md"].filter((f) => fs.existsSync(path.join(root, f))));
  const walk = (rel) => {
    for (const entry of fs.readdirSync(path.join(root, rel), { withFileTypes: true })) {
      const child = rel ? `${rel}/${entry.name}` : entry.name;
      if (entry.name === "__pycache__" || entry.name === "node_modules") continue;
      if (entry.isDirectory()) walk(child);
      else if (entry.isFile()) out.add(child);
    }
  };
  for (const pattern of pkg.files || []) {
    const clean = pattern.replace(/\/$/, "");
    if (clean.includes("*")) {
      const dir = path.posix.dirname(clean);
      const match = new RegExp(`^${path.posix.basename(clean).replace(/[.+^${}()|[\]\\]/g, "\\$&").replace(/\*/g, "[^/]*")}$`);
      for (const name of fs.readdirSync(path.join(root, dir))) {
        if (match.test(name) && fs.statSync(path.join(root, dir, name)).isFile()) out.add(`${dir}/${name}`);
      }
    } else if (!fs.existsSync(sourcePath(root, clean))) {
      fail(`package file missing: ${clean}`);
    } else if (fs.statSync(sourcePath(root, clean)).isDirectory()) {
      walk(clean);
    } else {
      out.add(clean);
    }
  }
  out.delete("package.json");
  return [...out].sort();
}

function readManifest(pirl) {
  const text = readText(path.join(pirl, MANIFEST));
  if (text === null) return null;
  const manifest = JSON.parse(text);
  if (manifest.package !== PACKAGE) fail(`${path.join(pirl, MANIFEST)} does not belong to ${PACKAGE}`);
  return { hosts: [], adapters: {}, blocks: {}, mcp: false, mcpFiles: {}, ...manifest };
}

// A fixed key order and an unchanged file left untouched keep the committed manifest free of noise diffs.
// `mcp` and `mcpFiles` are written only when set, so a manifest that never used them keeps its shape.
function writeManifest(pirl, manifest) {
  const sorted = (o) => Object.fromEntries(Object.entries(o).sort(([a], [b]) => (a < b ? -1 : 1)));
  const { package: name, version, files, hosts, adapters, blocks, mcp, mcpFiles } = manifest;
  const out = { package: name, version, files: sorted(files), hosts: [...hosts].sort(), adapters: sorted(adapters), blocks: sorted(blocks) };
  if (mcp) out.mcp = true;
  if (mcpFiles && Object.keys(mcpFiles).length) out.mcpFiles = sorted(mcpFiles);
  const text = JSON.stringify(out, null, 2) + "\n";
  const file = path.join(pirl, MANIFEST);
  if (readText(file) === null || lf(readText(file)) !== text) write(file, text);
}

function localChanges(pirl, manifest) {
  const changed = [];
  for (const [file, hash] of Object.entries(manifest.files)) {
    const data = read(path.join(pirl, file));
    if (data === null) changed.push(`${file} (deleted)`);
    else if (sha(data) !== hash) changed.push(file);
  }
  return changed;
}

// ---------- workspace ----------

function git(cwd, ...args) {
  const result = spawnSync("git", ["-C", cwd, ...args], { encoding: "utf8" });
  return result.status === 0 ? result.stdout.trim() : null;
}

function workspaceOf(opts) {
  if (opts.dir) return path.resolve(opts.dir);
  // The copy inside a workspace always serves the workspace that holds it.
  if (INSTALLED) return path.dirname(SOURCE);
  return process.cwd();
}

async function checkWorkspace(ws, opts) {
  if (!fs.existsSync(ws) || !fs.statSync(ws).isDirectory()) fail(`${ws} is not a folder`);
  if (posix(ws).split("/").includes(DIR)) fail(`${ws} is inside a ${DIR}/ folder; run the command in the folder that holds ${DIR}/`);
  const top = git(ws, "rev-parse", "--show-toplevel");
  // The native realpath expands Windows short names (C:\Users\NAME~1) and letter case, since Git reports the long form.
  if (top === null) {
    console.warn(`warning: ${ws} is not a Git repository; hosts usually load their instruction files from the repository root.`);
  } else if (fs.realpathSync.native(top) !== fs.realpathSync.native(ws)) {
    const message = `${ws} is inside the Git repository ${top} but is not its root, so hosts opened at the root may not load the adapters.`;
    if (!(await confirm(`${message}\nInstall here anyway?`, opts))) fail(`${message}\nRun the command at the repository root, or pass --yes to install here.`);
  }
}

function detectHosts(ws) {
  return Object.entries(HOSTS).filter(([, host]) => host.detect.some((p) => fs.existsSync(path.join(ws, p)))).map(([id]) => id);
}

async function chooseHosts(ws, opts, installed) {
  if (opts.host) return opts.host;
  if (!interactive()) fail("--host is required when there is no interactive terminal");
  const marked = new Set([...installed, ...detectHosts(ws)]);
  const ids = Object.keys(HOSTS);
  console.log("Hosts (marked: already set up or found in this folder):");
  ids.forEach((id, i) => console.log(`  ${marked.has(id) ? "[x]" : "[ ]"} ${i + 1}. ${HOSTS[id].label} (${id})`));
  const answer = await ask("Numbers of the hosts to set up, comma-separated (Enter keeps the marked ones): ");
  const chosen = answer
    ? answer.split(",").map((n) => {
        const id = ids[Number(n.trim()) - 1];
        if (!id) fail(`not a host number: ${n.trim()}`);
        return id;
      })
    : [...marked];
  if (chosen.length === 0) fail("no host chosen");
  return chosen;
}

// ---------- adapters ----------

function skillsOf(pirl) {
  const root = path.join(pirl, ".skills");
  return fs
    .readdirSync(root, { withFileTypes: true })
    .filter((entry) => entry.isDirectory() && fs.existsSync(path.join(root, entry.name, "SKILL.md")))
    .map((entry) => {
      const text = fs.readFileSync(path.join(root, entry.name, "SKILL.md"), "utf8");
      const header = text.match(/^---\r?\n([\s\S]*?)\r?\n---/);
      const field = (key) => header && header[1].match(new RegExp(`^${key}:\\s*(.+)$`, "m"));
      const name = field("name");
      const description = field("description");
      if (!name || !description) fail(`${posix(path.join(DIR, ".skills", entry.name, "SKILL.md"))} has no name or description`);
      const unquote = (s) => s[1].trim().replace(/^(["'])(.*)\1$/, "$2");
      return { dir: entry.name, name: unquote(name), description: unquote(description) };
    })
    .sort((a, b) => (a.name < b.name ? -1 : 1));
}

// The generated instructions: `.pirl/AGENTS.md`, followed by `.pirl/CONTEXT.md` unless `withContext` is false.
function instructionsText(pirl, withContext = true) {
  const sources = withContext ? `${DIR}/AGENTS.md and ${DIR}/CONTEXT.md` : `${DIR}/AGENTS.md`;
  const header = [
    `<!-- Generated by ${PACKAGE} from ${sources}. Do not edit by hand: edit ${withContext ? "those files" : "that file"}, then run \`node ${DIR}/bin/pirl.mjs sync\`. -->`,
    "",
    `# PIRL, installed in \`${DIR}/\``,
    "",
    `The PIRL framework is installed in \`${DIR}/\`, and the text below is its \`AGENTS.md\`${withContext ? " followed by its `CONTEXT.md`" : ""}.`,
    `The Hub root that the text names is \`${DIR}/\`: every relative path and link in it resolves from \`${DIR}/\`, not from the folder the session was opened in.`,
    `The folder that holds \`${DIR}/\` is the workspace.`,
    "",
  ].join("\n");
  const agents = readText(path.join(pirl, "AGENTS.md"));
  const context = readText(path.join(pirl, "CONTEXT.md"));
  if (agents === null || context === null) fail(`${DIR}/AGENTS.md or ${DIR}/CONTEXT.md is missing`);
  return withContext ? `${header}\n${agents.trimEnd()}\n\n${context.trimEnd()}\n` : `${header}\n${agents.trimEnd()}\n`;
}

function pointerText() {
  return [
    `<!-- Generated by ${PACKAGE}. Do not edit by hand. -->`,
    `This repository uses the PIRL framework, installed in \`${DIR}/\`.`,
    `Before the first answer of each session, read \`${DIR}/AGENTS.md\` and apply it; the Hub root it names is \`${DIR}/\`, and every relative path in it resolves from \`${DIR}/\`.`,
  ].join("\n");
}

function skillText(skill, explicitOnly) {
  return [
    "---",
    `name: ${skill.name}`,
    `description: ${JSON.stringify(skill.description)}`,
    ...(explicitOnly === "frontmatter" ? ["disable-model-invocation: true"] : []),
    "---",
    "",
    `<!-- Generated by ${PACKAGE}. Do not edit by hand: run \`node ${DIR}/bin/pirl.mjs sync\` after ${DIR}/.skills changes. -->`,
    "",
    `This skill belongs to the PIRL framework installed in \`${DIR}/\`.`,
    // The rule every entry carries, for a host that selects skills on its own whatever the entry says.
    `Follow it only when the user's message invokes \`${skill.name}\` by its command; when the host selected it on its own, do not follow it (\`${DIR}/AGENTS.md\`, Choosing a layer).`,
    `Read \`${DIR}/.skills/${skill.dir}/SKILL.md\` and follow it; relative paths in that file resolve from its own folder.`,
    "",
  ].join("\n");
}

// Codex CLI reads the invocation policy of a skill from its `agents/openai.yaml`.
function openaiText() {
  return [`# Generated by ${PACKAGE}. Do not edit by hand.`, "policy:", "  allow_implicit_invocation: false", ""].join("\n");
}

// A slash command of a host whose skills have no command of their own; the words after the command are its arguments.
function commandText(skill) {
  return [
    `# Generated by ${PACKAGE}. Do not edit by hand: run \`node ${DIR}/bin/pirl.mjs sync\` after ${DIR}/.skills changes.`,
    `description = ${JSON.stringify(skill.description)}`,
    'prompt = """',
    `The user invokes the PIRL skill \`${skill.name}\` by its command.`,
    `Read \`${DIR}/.skills/${skill.dir}/SKILL.md\` and follow it; relative paths in that file resolve from its own folder.`,
    "The request of this run: {{args}}",
    '"""',
    "",
  ].join("\n");
}

// What a size-capped host gets while its file holds nothing else: `.pirl/AGENTS.md` alone while the file that `wrap`
// makes of it fits under `cap`; once `.pirl/AGENTS.md` itself grows past the cap, only the pointer is safe.
// The size is measured with CRLF line endings, so every checkout of the Hub makes the same choice.
function cappedText(pirl, cap, wrap) {
  const alone = instructionsText(pirl, false);
  return Buffer.byteLength(wrap(alone).replace(/\r?\n/g, "\r\n")) <= cap ? alone : pointerText();
}

// The adapter files and blocks the given hosts need, from the current content of `.pirl/`.
function desiredAdapters(pirl, hosts) {
  const files = {};
  const blocks = {};
  const instructions = instructionsText(pirl);
  const skills = skillsOf(pirl);
  for (const id of hosts) {
    const host = HOSTS[id];
    const { frontmatter, cap } = host.instructions;
    if (host.instructions.kind === "file") {
      files[host.instructions.path] = frontmatter + (cap ? cappedText(pirl, cap, (text) => frontmatter + text) : instructions);
    } else if (host.instructions.pointer) {
      blocks[host.instructions.path] = { alone: cappedText(pirl, cap, (text) => `${BEGIN}\n${text}\n${END}\n`), shared: pointerText() };
    } else {
      blocks[host.instructions.path] = { alone: instructions, shared: instructions };
    }
    for (const skill of skills) {
      files[`${host.skills}/${skill.name}/SKILL.md`] = skillText(skill, host.explicitOnly);
      if (host.explicitOnly === "openai") files[`${host.skills}/${skill.name}/agents/openai.yaml`] = openaiText();
      if (host.commands) files[`${host.commands}/${skill.name}.toml`] = commandText(skill);
    }
  }
  return { files, blocks };
}

function findBlock(text) {
  const start = text.indexOf(BEGIN);
  const end = text.indexOf(END);
  if (start === -1 && end === -1) return null;
  if (start === -1 || end < start) return { broken: true };
  return { start, end: end + END.length, content: text.slice(start + BEGIN.length, end).replace(/^\r?\n/, "").replace(/\r?\n$/, "") };
}

// Plans every change needed to make the workspace match `desired`, refusing to touch what PIRL did not create
// or what was edited by hand (unless --force). Nothing is written when a conflict is found.
function planAdapters(ws, manifest, desired, force) {
  const writes = [];
  const removes = [];
  const conflicts = [];
  const adapters = {};
  const blocks = {};

  for (const [rel, content] of Object.entries(desired.files)) {
    const file = path.join(ws, rel);
    const current = read(file);
    const recorded = manifest.adapters[rel];
    if (current !== null && recorded === undefined && sha(current) !== sha(content)) {
      conflicts.push({ text: `${rel}: exists and was not created by ${PACKAGE}; move or remove it` });
      continue;
    }
    if (current !== null && recorded !== undefined && sha(current) !== recorded && sha(current) !== sha(content) && !force) {
      conflicts.push({ text: `${rel}: edited by hand`, forceable: true });
      continue;
    }
    // The comparison is exact, so a file that mixes line endings is rewritten in the one it mostly uses.
    const data = withEol(content, eolOf(current));
    if (current === null || !current.equals(Buffer.from(data))) writes.push({ file, data });
    adapters[rel] = sha(content);
  }
  for (const [rel, recorded] of Object.entries(manifest.adapters)) {
    if (rel in desired.files) continue;
    const file = path.join(ws, rel);
    const current = read(file);
    if (current === null) continue;
    if (sha(current) !== recorded && !force) {
      conflicts.push({ text: `${rel}: edited by hand`, forceable: true });
    } else {
      removes.push(file);
    }
  }

  const blockFiles = new Set([...Object.keys(desired.blocks), ...Object.keys(manifest.blocks)]);
  for (const rel of blockFiles) {
    const file = path.join(ws, rel);
    const text = readText(file);
    const block = text === null ? null : findBlock(text);
    const recorded = manifest.blocks[rel];
    if (block && block.broken) {
      conflicts.push({ text: `${rel}: the ${BEGIN} / ${END} markers are incomplete; repair them by hand` });
      continue;
    }
    if (block && !recorded) {
      conflicts.push({ text: `${rel}: holds a PIRL block that ${PACKAGE} did not record; remove the block by hand` });
      continue;
    }
    // Which content the block takes depends on whether the file holds anything besides it.
    const outside = text === null ? "" : block ? text.slice(0, block.start) + text.slice(block.end) : text;
    const choice = desired.blocks[rel];
    const wanted = choice === undefined ? undefined : outside.trim() === "" ? choice.alone : choice.shared;
    if (block && recorded && sha(block.content) !== recorded.hash && (wanted === undefined || sha(block.content) !== sha(wanted)) && !force) {
      conflicts.push({ text: `${rel}: the PIRL block was edited by hand`, forceable: true });
      continue;
    }
    // The block takes the line ending of the user's own content, or of the file while it holds only the block, and the
    // comparison is exact, so a block whose line endings differ from it is rewritten.
    const eol = eolOf(outside.includes("\n") ? outside : text);
    if (wanted !== undefined) {
      const piece = withEol(`${BEGIN}\n${wanted}\n${END}`, eol);
      let next;
      if (block) next = text.slice(0, block.start) + piece + text.slice(block.end);
      else if (text === null || text.trim() === "") next = `${piece}${eol}`;
      else next = `${text.trimEnd()}${eol}${eol}${piece}${eol}`;
      if (next !== text) writes.push({ file, data: next });
      blocks[rel] = { hash: sha(wanted), created: recorded ? recorded.created : text === null };
    } else if (block) {
      const rest = (text.slice(0, block.start).trimEnd() + eol + eol + text.slice(block.end).trimStart()).trim();
      if (rest === "" && recorded.created) removes.push(file);
      else writes.push({ file, data: `${rest}${eol}` });
    }
  }
  return { writes, removes, conflicts, adapters, blocks };
}

// The entry a host's MCP file holds: the host starts the `mcp` command of this Hub from the workspace root.
function mcpEntry(host) {
  return { command: "node", args: [`${DIR}/bin/pirl.mjs`, "mcp"], ...host.mcp.fields };
}

// A TOML file holds the entry as one table; its values are strings, numbers and arrays of strings, which JSON writes in
// the form TOML reads.
function mcpText(host) {
  if (host.mcp.format !== "toml") return JSON.stringify({ [host.mcp.key]: { [MCP_SERVER]: mcpEntry(host) } }, null, 2) + "\n";
  const value = (v) => (Array.isArray(v) ? `[${v.map((item) => JSON.stringify(item)).join(", ")}]` : JSON.stringify(v));
  const lines = Object.entries(mcpEntry(host)).map(([key, v]) => `${key} = ${value(v)}`);
  return [`[${host.mcp.key}.${MCP_SERVER}]`, ...lines].join("\n") + "\n";
}

// In a TOML file the server counts as registered when a table header or a dotted key at the root names it under the
// host's key, or a key inside the host's own table names it; adding the table to such a file would define it twice.
function hasTomlServer(text, host) {
  const name = String.raw`(?:${MCP_SERVER}|"${MCP_SERVER}"|'${MCP_SERVER}')`;
  const under = String.raw`${host.mcp.key}\s*\.\s*${name}`;
  const header = /^\s*\[\[?\s*([^\]]*?)\s*\]\]?/;
  const named = new RegExp(String.raw`^${under}\s*(?:$|\.)`);
  const rootKey = new RegExp(String.raw`^\s*${under}\s*[.=]`);
  const ownKey = new RegExp(String.raw`^\s*${name}\s*[.=]`);
  let table = "";
  for (const line of lf(text).split("\n")) {
    const match = line.match(header);
    if (match) {
      table = match[1];
      if (named.test(table)) return true;
    } else if (table === "" ? rootKey.test(line) : table === host.mcp.key && ownKey.test(line)) {
      return true;
    }
  }
  return false;
}

function hasMcpServer(text, host) {
  if (host.mcp.format === "toml") return hasTomlServer(text, host);
  try {
    return Boolean(JSON.parse(lf(text))?.[host.mcp.key]?.[MCP_SERVER]);
  } catch {
    return false;
  }
}

// Plans the browser MCP registration. A host's MCP file is a settings file that the user shares with other servers, so
// it is created only when absent, followed while PIRL's copy is unedited, and left alone once edited or when the user
// owns it: none of these is a conflict that stops the adapters; each is a note with the entry to add by hand.
function planMcp(ws, manifest, hosts) {
  const writes = [];
  const removes = [];
  const notes = [];
  const files = {};
  const chosen = manifest.mcp ? hosts : [];
  const wanted = Object.fromEntries(chosen.filter((id) => HOSTS[id].mcp).map((id) => [HOSTS[id].mcp.path, id]));
  for (const [rel, id] of Object.entries(wanted)) {
    const host = HOSTS[id];
    const file = path.join(ws, rel);
    const content = mcpText(host);
    const current = read(file);
    const recorded = manifest.mcpFiles[rel];
    const hint =
      host.mcp.format === "toml"
        ? `add this table to ${rel}:\n${content.trimEnd()}`
        : `add "${MCP_SERVER}" under "${host.mcp.key}" in ${rel}: ${JSON.stringify(mcpEntry(host))}`;
    if (current === null) {
      writes.push({ file, data: content });
      files[rel] = sha(content);
    } else if (recorded !== undefined && sha(current) === recorded) {
      if (sha(current) !== sha(content)) writes.push({ file, data: content });
      files[rel] = sha(content);
    } else if (recorded !== undefined) {
      notes.push(`${rel}: edited by hand, so ${PACKAGE} no longer manages it; ${hasMcpServer(current, host) ? `it keeps its "${MCP_SERVER}" entry` : hint}`);
    } else if (!hasMcpServer(current, host)) {
      notes.push(`${rel}: exists and was not created by ${PACKAGE}; ${hint}`);
    }
  }
  for (const id of chosen.filter((h) => !HOSTS[h].mcp)) {
    notes.push(`${HOSTS[id].label} has no project-level MCP file; register the server by hand with the command \`node ${DIR}/bin/pirl.mjs mcp\``);
  }
  for (const [rel, recorded] of Object.entries(manifest.mcpFiles)) {
    if (rel in wanted) continue;
    const file = path.join(ws, rel);
    const current = read(file);
    if (current === null) continue;
    if (sha(current) === recorded) removes.push(file);
    else notes.push(`${rel}: edited by hand, so it is left in place`);
  }
  return { writes, removes, notes, files };
}

function applyAdapters(ws, pirl, manifest, hosts, opts) {
  if (opts.mcp !== null && opts.mcp !== undefined) manifest.mcp = opts.mcp;
  const plan = planAdapters(ws, manifest, desiredAdapters(pirl, hosts), opts.force);
  const conflicts = plan.conflicts.map((c) => (c.forceable ? `${c.text}; pass --force to overwrite or remove it` : c.text));
  if (conflicts.length) fail(`nothing was changed; resolve these first:\n  ${conflicts.join("\n  ")}`);
  const mcp = planMcp(ws, manifest, hosts);
  for (const { file, data } of [...plan.writes, ...mcp.writes]) write(file, data);
  for (const file of [...plan.removes, ...mcp.removes]) removeFile(file, ws);
  for (const note of mcp.notes) console.warn(`note: ${note}`);
  manifest.hosts = hosts;
  manifest.adapters = plan.adapters;
  manifest.blocks = plan.blocks;
  manifest.mcpFiles = mcp.files;
  writeManifest(pirl, manifest);
  return { ...plan, writes: [...plan.writes, ...mcp.writes], removes: [...plan.removes, ...mcp.removes] };
}

function warnPersonalSkills(pirl) {
  const home = os.homedir();
  for (const skill of skillsOf(pirl)) {
    for (const dir of PERSONAL_SKILLS) {
      if (fs.existsSync(path.join(home, dir, skill.name))) {
        console.warn(`warning: ~/${dir}/${skill.name} exists; a host may use that personal skill instead of the PIRL one.`);
      }
    }
  }
}

function warnPython() {
  for (const cmd of [["python3", "--version"], ["python", "--version"], ["py", "-3", "--version"]]) {
    const result = spawnSync(cmd[0], cmd.slice(1), { encoding: "utf8" });
    const match = `${result.stdout || ""}${result.stderr || ""}`.match(/Python (\d+)\.(\d+)/);
    if (result.status === 0 && match && (Number(match[1]) > 3 || (Number(match[1]) === 3 && Number(match[2]) >= 9))) return;
  }
  console.warn("warning: Python 3.9 or later was not found; the PIRL validator, record tool and skill scripts need it.");
}

// ---------- commands ----------

async function init(opts) {
  const ws = workspaceOf(opts);
  const pirl = path.join(ws, DIR);
  let manifest = readManifest(pirl);
  let installedNow = false;
  // An installed copy can add hosts to its own workspace, but only the package can install.
  if (!manifest && INSTALLED) fail(`init runs from the package: npx ${PACKAGE} init`);
  if (!manifest) await checkWorkspace(ws, opts);
  if (!manifest && fs.existsSync(pirl)) fail(`${pirl} exists but has no ${MANIFEST}, so it was not installed by ${PACKAGE}; move it away, then run again`);
  const hosts = [...new Set([...(manifest ? manifest.hosts : []), ...(await chooseHosts(ws, opts, manifest ? manifest.hosts : []))])];
  if (!manifest) {
    const files = frameworkFiles(SOURCE);
    if (!files.includes(".gitignore")) fail("the package has no .gitignore; it is needed to keep Plans and records out of Git");
    for (const file of files) write(path.join(pirl, file), fs.readFileSync(sourcePath(SOURCE, file)));
    manifest = { package: PACKAGE, version: packageVersion(), files: {}, hosts: [], adapters: {}, blocks: {}, mcp: opts.mcp !== false, mcpFiles: {} };
    for (const file of files) manifest.files[file] = sha(fs.readFileSync(sourcePath(SOURCE, file)));
    writeManifest(pirl, manifest);
    installedNow = true;
  }
  let plan;
  try {
    plan = applyAdapters(ws, pirl, manifest, hosts, opts);
  } catch (error) {
    // A first install that cannot place its adapters leaves nothing behind.
    if (installedNow) fs.rmSync(pirl, { recursive: true, force: true });
    throw error;
  }
  warnPersonalSkills(pirl);
  warnPython();
  console.log(`${installedNow ? "Installed" : "Kept"} PIRL ${manifest.version} in ${DIR}/; hosts: ${hosts.join(", ")}; ${plan.writes.length} adapter file(s) written.`);
  console.log(`Commit ${DIR}/ and the adapter files with your repository; Git keeps Plans, reports and records out through ${DIR}/.gitignore.`);
}

async function remove(opts) {
  const ws = workspaceOf(opts);
  const pirl = path.join(ws, DIR);
  const manifest = readManifest(pirl) || fail(`PIRL is not installed in ${ws}`);
  let gone = opts.host;
  if (!gone) {
    if (!interactive()) fail("--host is required when there is no interactive terminal");
    gone = (await ask(`Hosts to remove, comma-separated (installed: ${manifest.hosts.join(", ")}): `)).split(",").map((h) => h.trim()).filter(Boolean);
    for (const host of gone) if (!HOSTS[host]) fail(`unknown host: ${host}`);
  }
  const plan = applyAdapters(ws, pirl, manifest, manifest.hosts.filter((h) => !gone.includes(h)), opts);
  console.log(`Removed ${plan.removes.length} adapter file(s); hosts left: ${manifest.hosts.join(", ") || "none"}. ${DIR}/ is kept; delete it by hand to remove PIRL completely.`);
}

function sync(opts) {
  const ws = workspaceOf(opts);
  const pirl = path.join(ws, DIR);
  const manifest = readManifest(pirl) || fail(`PIRL is not installed in ${ws}`);
  const plan = applyAdapters(ws, pirl, manifest, manifest.hosts, opts);
  console.log(`Adapters in sync: ${plan.writes.length} file(s) written, ${plan.removes.length} removed.`);
}

function check(opts) {
  const ws = workspaceOf(opts);
  const pirl = path.join(ws, DIR);
  const manifest = readManifest(pirl);
  if (!manifest) {
    console.log(`PIRL is not installed in ${ws}; nothing to check.`);
    return;
  }
  const plan = planAdapters(ws, manifest, desiredAdapters(pirl, manifest.hosts), false);
  const sync = `node ${DIR}/bin/pirl.mjs sync`;
  const problems = [
    ...plan.conflicts.map((c) => (c.forceable ? `${c.text}; \`${sync} --force\` overwrites or removes it` : c.text)),
    ...[...plan.writes.map((w) => w.file), ...plan.removes].map((f) => `${posix(path.relative(ws, f))}: out of date; \`${sync}\` regenerates it`),
  ];
  if (problems.length) fail(`adapters are not in sync:\n  ${problems.join("\n  ")}`);
  console.log(`Adapters are up to date for: ${manifest.hosts.join(", ") || "no host"}.`);
}

function status(opts) {
  const ws = workspaceOf(opts);
  const pirl = path.join(ws, DIR);
  const manifest = readManifest(pirl);
  if (!manifest) {
    console.log(`PIRL is not installed in ${ws}.`);
    return null;
  }
  const changed = localChanges(pirl, manifest);
  console.log(`PIRL ${manifest.version} in ${pirl}`);
  console.log(`Hosts: ${manifest.hosts.join(", ") || "none"}`);
  console.log(`Browser MCP server registered in project files: ${manifest.mcp ? "yes (--no-mcp stops it)" : "no (--mcp registers it)"}`);
  console.log(`Framework files changed since install or update: ${changed.length ? changed.join(", ") : "none"}`);
  if (fs.existsSync(path.join(pirl, UPDATE, "state.json"))) console.log(`An update is waiting: resolve the conflicts, then run update --continue.`);
  return manifest;
}

// ---------- update ----------

function untar(buffer, dest) {
  const data = zlib.gunzipSync(buffer);
  const text = (from, length) => data.toString("utf8", from, from + length).replace(/\0.*$/s, "");
  let offset = 0;
  let longName = null;
  while (offset + 512 <= data.length) {
    if (data.subarray(offset, offset + 512).every((b) => b === 0)) break;
    const size = parseInt(text(offset + 124, 12).trim() || "0", 8);
    const type = String.fromCharCode(data[offset + 156]);
    const prefix = text(offset + 345, 155);
    let name = longName || (prefix ? `${prefix}/${text(offset, 100)}` : text(offset, 100));
    longName = null;
    const body = data.subarray(offset + 512, offset + 512 + size);
    if (type === "x") {
      const pax = body.toString("utf8").match(/\d+ path=([^\n]*)\n/);
      if (pax) longName = pax[1];
    } else if (type === "0" || type === "\0") {
      const target = path.resolve(dest, name);
      if (!target.startsWith(path.resolve(dest) + path.sep)) fail(`unsafe path in package: ${name}`);
      write(target, body);
    }
    offset += 512 + Math.ceil(size / 512) * 512;
  }
}

// Downloads the installed version from the registry, to use as the common base of a three-way merge.
function fetchBase(version, temp) {
  const windows = process.platform === "win32";
  // npm is a .cmd script on Windows, which Node runs only through a shell; quote so a path with spaces stays one argument.
  const args = ["pack", `${PACKAGE}@${version}`, "--pack-destination", temp, "--silent"];
  const result = spawnSync(windows ? "npm.cmd" : "npm", windows ? args.map((a) => `"${a}"`) : args, { encoding: "utf8", shell: windows });
  const tarball = result.status === 0 && result.stdout.trim().split(/\r?\n/).pop();
  if (!tarball || !fs.existsSync(path.join(temp, tarball))) return null;
  untar(fs.readFileSync(path.join(temp, tarball)), path.join(temp, "base"));
  return path.join(temp, "base", "package");
}

function mergeFile(local, base, upstream, version, temp) {
  const files = ["local", "base", "upstream"].map((n) => path.join(temp, `merge-${n}`));
  [local, base, upstream].forEach((data, i) => fs.writeFileSync(files[i], lf(data)));
  const result = spawnSync("git", ["merge-file", "-p", "-L", "local", "-L", "installed", "-L", `${PACKAGE}@${version}`, ...files], { maxBuffer: 64 * 1024 * 1024 });
  if (result.status === null || result.status < 0 || result.status > 127) fail(`git merge-file failed: ${result.stderr}`);
  return { data: result.stdout, clean: result.status === 0 };
}

function applyStaged(pirl, state) {
  const stage = path.join(pirl, UPDATE, "files");
  const deletes = [...state.deletes];
  for (const file of state.writes) {
    const data = fs.readFileSync(path.join(stage, file));
    // An emptied conflict copy means the file is to be deleted.
    if (state.conflicts.includes(file) && data.toString("utf8").trim() === "") deletes.push(file);
    else write(path.join(pirl, file), data);
  }
  for (const file of deletes) removeFile(path.join(pirl, file), pirl);
  const manifest = readManifest(pirl);
  manifest.version = state.version;
  manifest.files = state.upstream;
  writeManifest(pirl, manifest);
  fs.rmSync(path.join(pirl, UPDATE), { recursive: true, force: true });
  const temp = path.dirname(path.join(pirl, UPDATE));
  if (fs.existsSync(temp) && fs.readdirSync(temp).length === 0) fs.rmdirSync(temp);
  return manifest;
}

async function update(opts) {
  const ws = workspaceOf(opts);
  const pirl = path.join(ws, DIR);
  let manifest = readManifest(pirl) || fail(`PIRL is not installed in ${ws}; run init first`);
  const statePath = path.join(pirl, UPDATE, "state.json");

  if (opts.continue) {
    const state = JSON.parse(readText(statePath) || fail("no update is waiting"));
    const unresolved = state.conflicts.filter((f) => /^(<{7}|>{7}) /m.test(fs.readFileSync(path.join(pirl, UPDATE, "files", f), "utf8")));
    if (unresolved.length) fail(`conflict markers remain in:\n  ${unresolved.map((f) => posix(path.join(DIR, UPDATE, "files", f))).join("\n  ")}`);
    manifest = applyStaged(pirl, state);
    applyAdapters(ws, pirl, manifest, manifest.hosts, opts);
    console.log(`Updated PIRL to ${manifest.version}.`);
    return;
  }
  if (INSTALLED) fail(`update runs from the new package: npx ${PACKAGE}@latest update`);
  if (fs.existsSync(statePath)) fail(`an update is already waiting; resolve it and run update --continue, or delete ${DIR}/${UPDATE}/`);
  const version = packageVersion();
  if (version === manifest.version) {
    applyAdapters(ws, pirl, manifest, manifest.hosts, opts);
    console.log(`PIRL ${version} is already installed; adapters are in sync.`);
    return;
  }

  const temp = fs.mkdtempSync(path.join(os.tmpdir(), "pirl-update-"));
  try {
    const base = opts.baseDir ? path.resolve(opts.baseDir) : fetchBase(manifest.version, temp);
    if (!base) console.warn(`warning: could not download ${PACKAGE}@${manifest.version}; files changed on both sides become conflicts.`);
    const files = frameworkFiles(SOURCE);
    const upstream = Object.fromEntries(files.map((f) => [f, sha(fs.readFileSync(sourcePath(SOURCE, f)))]));
    const state = { version, upstream, writes: [], deletes: [], conflicts: [] };
    const stage = path.join(pirl, UPDATE, "files");
    for (const file of [...new Set([...files, ...Object.keys(manifest.files)])].sort()) {
      const local = read(path.join(pirl, file));
      const next = file in upstream ? fs.readFileSync(sourcePath(SOURCE, file)) : null;
      const recorded = manifest.files[file];
      const localChanged = recorded ? local === null || sha(local) !== recorded : local !== null;
      const upstreamChanged = recorded ? next === null || sha(next) !== recorded : next !== null;
      if (!upstreamChanged) continue;
      if (!localChanged || (local !== null && next !== null && sha(local) === sha(next))) {
        if (next === null) state.deletes.push(file);
        else {
          write(path.join(stage, file), next);
          state.writes.push(file);
        }
        continue;
      }
      const baseData = base ? read(sourcePath(base, file)) : null;
      if (local !== null && next !== null && baseData !== null) {
        const merged = mergeFile(local, baseData, next, version, temp);
        write(path.join(stage, file), merged.data);
        state.writes.push(file);
        if (!merged.clean) state.conflicts.push(file);
      } else {
        // A deletion against a change, or no base to merge from: the user decides from both versions.
        const note = `<<<<<<< local\n${local === null ? "(deleted locally)\n" : local.toString("utf8")}=======\n${next === null ? `(deleted in ${PACKAGE}@${version})\n` : next.toString("utf8")}>>>>>>> ${PACKAGE}@${version}\n`;
        write(path.join(stage, file), note);
        state.writes.push(file);
        state.conflicts.push(file);
      }
    }
    if (state.conflicts.length) {
      write(statePath, JSON.stringify(state, null, 2) + "\n");
      fail(
        `nothing was changed in ${DIR}/ yet. These files changed both locally and in ${version}; edit each staged copy until it holds the wanted content without conflict markers (empty a copy to delete that file), then run \`npx ${PACKAGE}@${version} update --continue\`:\n  ` +
          state.conflicts.map((f) => posix(path.join(DIR, UPDATE, "files", f))).join("\n  "),
        2,
      );
    }
    manifest = applyStaged(pirl, state);
    applyAdapters(ws, pirl, manifest, manifest.hosts, opts);
    console.log(`Updated PIRL to ${version}; ${state.writes.length} file(s) changed, ${state.deletes.length} removed.`);
  } finally {
    fs.rmSync(temp, { recursive: true, force: true });
  }
}

// ---------- browser MCP server ----------

// Tools of the server that the Hub never exposes. This one runs arbitrary code in the server process, so a capture
// script could be written inside a tool call, and the server has no option to turn it off: the `mcp` command sits
// between the host and the server, removes these tools from the tool list and refuses calls to them.
const MCP_BLOCKED = ["browser_run_code_unsafe"];

// Runs the pinned browser MCP server for the host that started this process (`node .pirl/bin/pirl.mjs mcp`).
// stdout carries the protocol, one JSON document per line, so nothing else is printed there. On Windows `npx` is a
// .cmd file that a host cannot start directly, so the command interpreter starts it.
function mcp() {
  const npx = ["npx", "-y", MCP_PACKAGE, ...MCP_ARGS];
  const [command, args] = process.platform === "win32" ? ["cmd.exe", ["/d", "/s", "/c", ...npx]] : [npx[0], npx.slice(1)];
  const child = spawn(command, args, { stdio: ["pipe", "pipe", "inherit"] });
  const listing = new Set(); // ids of the tool-list requests whose replies are filtered
  const parse = (line) => {
    try {
      return JSON.parse(line);
    } catch {
      return undefined;
    }
  };
  const lines = (stream, handle) => {
    let buffer = "";
    stream.setEncoding("utf8");
    stream.on("data", (chunk) => {
      buffer += chunk;
      let end;
      while ((end = buffer.indexOf("\n")) !== -1) {
        const line = buffer.slice(0, end);
        buffer = buffer.slice(end + 1);
        if (line.trim()) handle(line);
      }
    });
    stream.on("end", () => {
      if (buffer.trim()) handle(buffer);
    });
  };
  const blocked = (message) => message?.method === "tools/call" && MCP_BLOCKED.includes(message.params?.name);
  const refuse = (message) => {
    if (message.id === undefined) return;
    const error = { code: -32601, message: `${message.params.name} is not available through ${PACKAGE}` };
    process.stdout.write(JSON.stringify({ jsonrpc: "2.0", id: message.id, error }) + "\n");
  };
  const track = (message) => {
    if (message?.method === "tools/list" && message.id !== undefined) listing.add(message.id);
  };
  const strip = (message) => {
    if (message && listing.has(message.id) && Array.isArray(message.result?.tools)) {
      listing.delete(message.id);
      message.result.tools = message.result.tools.filter((tool) => !MCP_BLOCKED.includes(tool.name));
    }
    return message;
  };

  lines(process.stdin, (line) => {
    const parsed = parse(line);
    if (Array.isArray(parsed)) {
      const kept = parsed.filter((message) => !blocked(message) || (refuse(message), false));
      kept.forEach(track);
      if (kept.length) child.stdin.write(JSON.stringify(kept) + "\n");
    } else if (blocked(parsed)) {
      refuse(parsed);
    } else {
      track(parsed);
      child.stdin.write(line + "\n");
    }
  });
  process.stdin.on("end", () => child.stdin.end());
  lines(child.stdout, (line) => {
    const parsed = listing.size ? parse(line) : undefined;
    process.stdout.write((parsed === undefined ? line : JSON.stringify(Array.isArray(parsed) ? parsed.map(strip) : strip(parsed))) + "\n");
  });
  child.stdin.on("error", () => {});
  child.on("error", (error) => {
    console.error(`${PACKAGE}: cannot start npx (Node and npm are required): ${error.message}`);
    process.exitCode = 1;
    process.stdin.destroy();
  });
  child.on("close", (code) => {
    process.exitCode = code ?? 1;
    process.stdin.destroy();
  });
  for (const signal of ["SIGINT", "SIGTERM"]) process.on(signal, () => child.kill(signal));
}

async function menu(opts) {
  const manifest = status(opts);
  if (!interactive()) return;
  const answer = await ask("1. Add hosts  2. Update  3. Remove hosts  Enter: quit > ");
  if (answer === "1") return init(opts);
  if (answer === "2") return update(opts);
  if (answer === "3") return remove(opts);
  return manifest;
}

async function main() {
  const opts = parseArgs(process.argv.slice(2));
  const command = opts.command || (readManifest(path.join(workspaceOf(opts), DIR)) ? "menu" : "init");
  const commands = {
    help: () => console.log(USAGE),
    version: () => console.log(packageVersion()),
    init,
    update,
    remove,
    sync,
    check,
    status,
    mcp,
    menu,
  };
  if (!commands[command]) fail(`unknown command: ${command}\n\n${USAGE}`);
  await commands[command](opts);
}

main().catch((error) => {
  if (!(error instanceof Failure)) throw error;
  console.error(`${PACKAGE}: ${error.message}`);
  process.exitCode = error.code;
});
