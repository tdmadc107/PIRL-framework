---
name: "Security Gate Instructions"
description: "The Security Gate of a Review round: the trigger on security touchpoints, the local scan (Layer A), the analysis and false-positive filter of the two security roles (Layer B), the boundary of what lies outside the repository (Layer C), the SEC items and security_verdict."
applyTo: ".agents/instructions/security-review.instructions.md"
metadata:
  id: ".agents/instructions/security-review"
  kind: "instruction"
  version: "1.1.0"
  status: "active"
---

# Security Gate Instructions

Read this file in a Review round, at the step of the [`pirl-review` skill](../../.skills/pirl-review/SKILL.md#procedure) that runs the Security Gate; the coordinator reads it in full, and each security role receives only the section its assignment names.
This file owns the four stages of the Gate, the SEC items and `security_verdict`; the [Review contract](review.instructions.md#security-check-the-change-against-the-security-gate) owns where the Gate sits in the round and how its result joins the report's `verdict`, and the skill owns the order of the steps, the command and the report format.
The three-phase analysis, the confidence filter, the hard exclusions and the precedents of Layer B adapt those of Anthropic's [`claude-code-security-review`](https://github.com/anthropics/claude-code-security-review) (MIT License), restated for every host and joined with the local scan, the trigger and the `PASS`, `FAIL`, `BLOCKED` conclusions of this framework.

## Scope of the Gate

- The Gate examines the change under review: the snapshot the coordinator identified for the round ([router](layered-task-execution.instructions.md#assignment-principles)), which covers the working tree changes against `HEAD` (staged and unstaged), the untracked files that Git does not ignore and, when the reviewed run committed its work, the commits from the base revision; a [direct Review](review.instructions.md#direct-review) of existing code with no change examines the paths the user named, every line of them.
- Only a vulnerability that the change creates or exposes is a SEC item.
  A weakness found outside the change, which the change neither adds nor makes reachable, is old debt: it is written once in the `Residual risk` row of the `Security` section, with its location, and it does not change `security_verdict`.
- The Gate concludes no QG and does not change `business_verdict` or `coding_checklist`; how a vulnerability that also breaks a QG is written is settled in [Writing SEC items](#writing-sec-items).

## Stage 1: trigger on security touchpoints

The Gate runs its later stages only when the change reaches at least one security touchpoint:

1. **Authentication and authorization:** sign-in, sessions, tokens, OAuth, roles and permissions, middleware or guards.
2. **Data stores:** queries, ORM calls, raw queries, migrations.
3. **External input and rendering of dynamic data:** routes, controllers, webhooks, uploads, parsers of structured formats (for example XML, YAML, HTML, PDF), and UI code that takes or renders data from a user, a URL or a server response (for example a query parameter, raw HTML insertion).
4. **Configuration and environment:** environment files, deployment and edge configuration (for example a hosting provider's configuration file or a headers file), CORS and CSP, server configuration, CI workflows, and any secret or environment file the scan finds in the change.
5. **Dependencies:** a dependency manifest or lockfile of any ecosystem.

The scan of [Stage 2](#stage-2-layer-a-local-scan) lists the touchpoints it matches in `touchpoints`; the coordinator adds a touchpoint that it sees in the diff and that the scan's patterns missed, including the place of each security suspicion of `code-reviewer` that breaks no QG, and never removes one the scan found.
When the change reaches none (for example it changes only styles, static copy or documentation, and the scan finds no secret or environment file), `security_verdict` is `N/A`, the `Security` section says so in one sentence, and Stages 3 and 4 do not run.

## Stage 2: Layer A, local scan

The skill's `security_scan.py` reads the change with Git and the Python standard library and prints one JSON object; it costs no reasoning and runs before the trigger is decided, because its output feeds it.
It leaves out the `.pirl/` folder and each path given with `--exclude`, which the coordinator gives for a folder of the framework's own files that sits inside the target repository under another name, never for a product path.
It is a contractual procedure of the Review like the validator ([router](layered-task-execution.instructions.md#verification-by-reasoning)): its output is a source of the `Security` section only, never evidence for a QG, and the coordinator reads each location it reports on the source before writing an item, without copying a secret's value into any output ([Safety](../../AGENTS.md#safety)).

| Output | What the coordinator writes |
| --- | --- |
| `secrets` | One SEC item per entry, Layer A, `repair`: remove the value from the change, read it from the environment or the secret store the repository uses, and have the user rotate it when it has left the machine. An entry that reading the line shows is not a credential (for example a sample value the provider documents as public) is dropped, with the reason, on the `Scan` line |
| `secret_candidates` | Passed to `security-scanner` as candidates; never an item by themselves |
| `env_files` | An entry with `in_scope: true` (a new file Git would track, or a tracked file the change touches) is one SEC item, Layer A, `repair`: keep the file out of Git through `.gitignore`, keep an example file without values, and have the user rotate what it held when it was committed. A tracked file outside the change is old debt |
| `dependencies.added` | An entry with `in_plan: false` is one SEC item, Layer A, `repair`: remove the package, or name it in the Plan through a Plan run, because a package that no Plan settled may be a misspelled or invented name. `in_plan: null` means the Plan could not be read: one `escalate` item. In a [direct Review](review.instructions.md#direct-review) the scan gets no `--plan`, so each added package is `in_plan: null`: it is one `escalate` item for the user to confirm it, unless the user's quoted request names it |
| `audit` | `vulnerable`: one SEC item per package, Layer A, `repair`, naming the advisory the tool reports. `tool_missing`, `tool_error`, `no_lockfile`, `unsupported` or `skipped`: one `escalate` item for the user, naming the dependency file and the audit to run; a dependency file that changed is never concluded clean without its audit |
| `errors`, or the scan could not run | One `escalate` item for the user, naming the error |

The `Scan` row of the `Security` section records the command, its `result` and the count of each output above, never a value.

## Stage 3: Layer B, analysis by two security roles

Both roles reason on the source as the [router](layered-task-execution.instructions.md#verification-by-reasoning) requires and run in separate agents per the [delegation rules](../../AGENTS.md#ai-agent-roles); their assignments follow the [assignment principles](layered-task-execution.instructions.md#assignment-principles) and leave out the coordinator's Business and Coding checklist drafts.

### `security-scanner`: three-phase analysis

Its inputs are the snapshot, the changed paths, the touchpoints and `secret_candidates` of the scan, and the REQs of the Plan, or the behaviors a direct Review checks, that state a protection the change must give (for example a limit on a costly endpoint).

1. **Repository context:** read the security mechanisms the repository already uses for the touched areas: authentication middleware, validators, sanitizers, query builders, secret handling, and any threat model its context documentation states.
2. **Comparison:** compare the changed code with those mechanisms and find where it departs from them or opens a new attack surface.
3. **Data flow:** trace each untrusted input from where it enters to the sensitive operation it reaches, through the categories below.

| Category | Examples of what is looked for |
| --- | --- |
| Input validation and injection | SQL, NoSQL or command injection, XXE, template injection, path traversal |
| Authentication and authorization | bypass, privilege escalation, a record read or changed without checking that it belongs to the caller (IDOR), session or token handling |
| Cryptography and secrets | a hard-coded key, password or token, a weak algorithm or hash, insecure randomness, certificate checks turned off, a secret placed in a client bundle |
| Code execution and XSS | deserialization of untrusted data, dynamic evaluation, reflected, stored or DOM-based XSS |
| Data exposure | a secret, password or personal data written to a log, a response that returns sensitive fields it does not need, a stack trace or debug data sent to the client |
| Library misuse | a security function of a library called in its unsafe form (for example decoding a token without verifying it, concatenating into a raw query, turning off certificate checks, passing a whole request body to an update and allowing mass assignment) |

It returns each candidate of severity High or Medium with its category, `path:line`, trigger → mechanism → consequence, an exploit scenario and a recommendation; an entry of `secret_candidates` that reading shows to hold a real secret is returned as such a candidate, and each other entry with the reason it holds none.
A weakness outside the change goes to `Residual risk`, not to the candidates.
When it finds no candidate, it says so with the touchpoints it traced.

### `security-verifier`: false-positive filter

It runs after `security-scanner`, once for all the candidates together, and only when there is at least one: the scanner's candidates, plus the security suspicions that `code-reviewer` met and that break no QG.
For each candidate it reads the cited source, traces whether an attacker can reach the path within the product's real deployment, scores its confidence of a real exploit from 1 to 10, and keeps only the candidates scored 8 or more.

Hard exclusions, dropped whatever their score:

- denial of service or resource exhaustion in general terms, and regular-expression denial of service;
- missing hardening that has no concrete exploit scenario, and missing audit logs;
- race conditions or timing attacks that stay theoretical, without a clear exploit path;
- memory-safety defects in a memory-safe language;
- findings only in unit-test files or documentation, and log spoofing that exposes no secret or personal data;
- server-side request forgery that controls only the path, not the host or the protocol.

Kept despite the rules above:

- a secret committed to Git or placed in client code;
- a missing rate or size limit on a new endpoint that costs money or quota (for example a call to a paid API, sending email, signing in) when a REQ of the Plan, or a behavior a direct Review checks, asks for that protection.

Precedents:

- UI frameworks that escape output by default are not reported for XSS unless the code uses their raw-HTML insertion, their trust-bypass functions or direct DOM manipulation.
- A missing permission check or input validation in client-side code is not reported, because the server is the layer that enforces them.
- Random identifiers of the UUID kind are treated as unguessable; server-side environment variables and command-line flags are trusted input, except variables with a prefix that the build exposes to the client, which must never hold a secret.
- Logging is reported only when it exposes a secret, a password or personal data.
- Tabnabbing, cross-site leaks, open redirects and theoretical prototype pollution are reported only at a confidence of 9 or more.
- A shell script or CI workflow is reported only when untrusted input clearly reaches it through its trigger.

It returns each kept candidate with its score and the source of that score, and each dropped candidate with the exclusion, precedent or score that dropped it.

## Stage 4: Layer C, boundary of the repository

What lives outside the repository (edge firewall or rate rules, CORS set in a provider's dashboard, the network access of a database, production secrets) is never concluded `PASS` from the source.
When the change adds an endpoint, changes a domain, CORS or security headers, or reads an environment variable that the repository did not read before, the coordinator writes one `escalate` SEC item, Layer C, owned by the user, naming what to confirm before the deployment and where.

## Writing SEC items

The coordinator writes each Layer A item, each Layer C item and each candidate that `security-verifier` kept as one SEC item of the `Security` section, with the fields of the [report template](../../.skills/pirl-review/assets/review-template.md); an item of Layer A or C takes the category of what it found (cryptography and secrets, dependency, environment or repository boundary) and no confidence score.
It adds no item of Layer B that the verifier did not keep and drops none that it kept.

- A `repair` item is a vulnerability: its `Roles` field names the implementation role that owns the code, and that role joins `repair_roles`.
- An `escalate` item is a check that only the user can settle: its `Roles` field is `user`, and it names the input to provide.
- When a SEC item and a FIND of the `Business` section name the same vulnerability, both stay, because each answers its own question, and the FIND's `Instructions` refer to the SEC item instead of repeating the fix, so no fix is assigned twice.
- A dependency that the Plan does not name is a SEC item, not a CODE item of item CC-03 of the [coding checklist](coding-checklist.instructions.md).

## `security_verdict`

- `FAIL`: the `Security` section holds at least one `repair` SEC item; the `escalate` items it also holds stay listed.
- `BLOCKED`: no `repair` item, and at least one `escalate` item.
- `PASS`: the change reaches a touchpoint, the scan ran, `security-scanner` ran, and no SEC item remains.
- `N/A`: Stage 1 found no touchpoint.

The precedence is `FAIL` > `BLOCKED` > `PASS` > `N/A`.
