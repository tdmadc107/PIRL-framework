---
name: "Layout Verification Instructions"
description: "How an Implement run captures and checks layout with mocks when its diff changes what the user sees: the browser tools, the closed capture set, the evidence, and how Review reads the result; read only when the condition in the Implement contract holds."
applyTo: ".agents/instructions/layout-verification.instructions.md"
metadata:
  id: ".agents/instructions/layout-verification"
  kind: "instruction"
  version: "1.1.10"
  status: "active"
---

# Layout verification with mocks

Read this file only when the condition in the [Implement contract](implement.instructions.md#layout-verification-with-mocks) holds: an Implement run whose diff changes what the user sees, or a Review of such a run.
Who captures, when, and the condition itself stay in that contract.

- **What:** run the frontend in development mode and answer every API call with mocks right in the browser; no backend, database, build or typecheck.
  Drive to each state the diff creates or changes, then capture and measure it inside the capture set below, and nothing outside it.
  Also check what screenshots cannot show: text in the right language, elements inside the viewport, no horizontal scrolling, focus and the Esc key when dialogs stack, the page scrolls after closing.
  This approach is for web UIs served by a dev server; for other UIs (extensions, native apps) the layout part is `BLOCKED` with an owner, without improvising a means.
  How to run a stable server and known environment obstacles belong in the tooling notes of the target repository's context documentation ([AGENTS.md](../../AGENTS.md#target-repository)), not in the framework.
- **Browser tools:** prefer the framework's built-in spec-driven runner `.skills/pirl-implement/scripts/capture_layout.mjs`: write a data-only `capture-spec.json` under `.tmp/` (URLs, viewports from context docs or defaults, languages, API mocks, per-state actions, `measureSelectors` and, for each computed property the Plan asks for beyond the runner's defaults (for example a color), a camelCase name in `styleProps`) and run `capture_layout.mjs` once per side (`--prefix with` / `--prefix without`).
  The runner opens a fresh `BrowserContext` per `(language × state × viewport)` so DOM state never leaks across captures, writes valid JSON measurements and PNGs, and fails fast if any required `measureSelector` returns `0×0` (element hidden or state not opened).
  Do not write custom capture scripts, runners or harnesses inside or outside the repository; only data files (`capture-spec.json` and mock data under `.tmp/`) are allowed.
  When Playwright Node is unavailable (`capture_layout.mjs` returns `fallback: "playwright-mcp"`) or an interaction cannot be expressed in `capture-spec.json`, fall back to the host's browser-automation MCP tools (for example Playwright MCP): reload/navigate cleanly to the target URL (`scrollY = 0`, all overlays/accordions closed) before capturing each new state, and treat a `0×0` box for an element required in an open interactive state as an incomplete capture to fix before handing over to verification.
  The installer registers such an MCP server in the project-level MCP file of each installed host that has one, unless the installation opted out ([Framework structure](standalone-and-maintenance.instructions.md#framework-structure)); the host loads it when a session starts and may ask the user to approve it, so a session opened before that has no such tools.
  When neither `capture_layout.mjs` nor host browser MCP tools are available, the layout part is `BLOCKED` with the user as owner; do not substitute a custom script.
- **Capture set:** exactly the combinations of the three lists below, for each state the diff creates or changes, once with the diff and once without it; nothing else is captured, whatever the reason, including "to be safe".
  A capture outside the set is a defect of the run, not extra assurance.
  - **Patterns:** at most two kinds of mock data.
    `normal`: every field of every shown element filled with ordinary values, every part of the screen present.
    `abnormal`: only the abnormal conditions that a REQ or QG of the Plan, or the specification, names (for example an empty list, an error, a locked state, the longest or largest value the specification allows), each capture naming the item it traces to.
    A row, value, state, role or data variant that no REQ, QG or specification item names is not a pattern.
    A pattern that the person capturing considers missing is reported to the user as a proposal per the [sweep](implement.instructions.md#implementing-and-repairing-per-review) and is not captured.
  - **Viewports:** first check whether the target repository's context documentation defines the responsive sizes (devices or viewports) to capture.
    If it does, capture exactly those sizes.
    If it does not, capture exactly these three default sizes: desktop 1920×1080, tablet 768×1024, mobile 390×844.
    Do not derive sizes from the CSS breakpoints, do not add sizes on both sides of a breakpoint, and do not cross sizes with conditions of your own choosing (for example text size, zoom, theme, role, plan type).
    A display condition that the user's request or a REQ or QG of the Plan names (for example enlarged text) is captured only in the combination that item names.
  - **Languages:** every UI language that the context documentation or the i18n configuration lists.
  The number of captures is therefore at most 2 patterns × the viewports × the languages, for each state and for each side (with and without the diff).
  One screenshot per capture; the bounding boxes, computed styles and scroll areas are measured in the same capture by evaluating in the page, not by extra screenshots.
- **Measurements:** when the diff changes the size or number of elements in a row or frame of constrained width, measure in the browser the bounding boxes of the frame and of each child element in every captured viewport: children stay inside the frame and do not overlap, compared with the same measurements in the state without the diff; screenshots are not enough to conclude that.
  A width threshold between the captured sizes is not captured at sizes around it: the verification role derives it from the CSS with the inputs written out, per the [router](layered-task-execution.instructions.md#verification-by-reasoning), and compares each measured box with that value.
- **State without the diff:** the post-diff capture of the preceding task in the same package, when that capture covered exactly the screens and viewports to compare.
  Otherwise, build and capture separately the source right before the task's changes: the base revision of the run's snapshot ([Implement contract](implement.instructions.md#reading-inputs-and-determining-scope), step 3) plus every later change that does not belong to the task, uncommitted (from other runs, recorded or not) or committed after that revision (for example together with the task's changes).
  If there is no such change, export the base revision into the run's temporary directory (for example `git archive <revision>` into `.tmp/`); if there is, exporting the revision is not enough, so export it and reapply exactly those changes, or, when they are all uncommitted and the working tree holds no change of the task yet, copy the working tree intact (except `.git`) into a temporary directory before the task edits it.
  Do not use stash, checkout or reset on the working repository ([safety rules](../../AGENTS.md#safety)).
  Record in `layout_verification` the base revision and the changes counted in the base; the Plan does not describe how to build this base.
- **State with the diff:** the source as the task's changes leave it, captured right after the task's implementation or repair.
  A capture run made later (for example because the layout part was `BLOCKED` for lack of browser tools), after other tasks of the package changed the same displayed source, captures that state when a copy of it exists (for example the copy of the app that a later run of the package kept before editing); the capture set is read from the task's changes and that state.
  Without such a copy it captures the working tree, and `layout_verification` names the changes counted in it that belong to other tasks or other work.
  A state or language that only those changes add is not captured for this task, the verification role leaves out of the task's checks every element, style and size that only those changes add, and a failed check that only those changes cause is no FAIL of this task: the role reports it to the coordinator as an observation for the task that owns the change ([shared snapshots](layered-task-execution.instructions.md#shared-snapshots-and-older-records)).
- **Where:** mock data, screenshots and the results table go in `.tmp/layout-snapshots/<plan-set>/<task-id>/<YYYYMMDD-HHmmss>/` at the Hub root (ignored by Git), whatever directory holds the Plan; the `pirl-implement` skill's helper script creates it.
  Each run gets a new directory; do not delete or overwrite earlier runs.
  When the displayed source changes after a capture run, whether by a repair or by the implementation role's own change before handing over, a repeat capture in a new run directory covers only the captures the change can affect, and the record names the earlier run that holds the evidence of the others; measurements of the changed source are never added to an earlier run's directory, and the verification roles conclude on the run that shows the source handed over to them.
  This directory is handoff output and is kept; dev servers and browser sessions the run started are still stopped or closed per the [cleanup section](layered-task-execution.instructions.md#cleaning-up-temporary-resources-before-handoff).
- **Role as evidence:** the screenshots and measurements of the checks in the What section are mandatory evidence for the layout part; they accompany, and do not replace, QG reasoning on the source.
  This run does not extend to builds, typechecks, tests outside FUT, a real backend, real devices or releases; those still belong to the user's stage.
  The verification role treats the screenshots as a source when concluding UI QGs and does not run anything itself.
  It opens only the screenshots it needs to conclude a QG, each once per the [working rules](layered-task-execution.instructions.md#working-rules); the measurements are the primary evidence.
  Each failed check is compared, instance by instance, with the same scenario in the state without the diff (an unchanged screen or route): a failure is pre-existing only when the same element fails there for the same measured cause.
  A check that also fails in the state without the diff for another element or another cause does not make the failure pre-existing.
  Only defects caused by the diff are FAIL.
  A wrong layout caused by the diff (overflow, overlap, wrong language, missing state) is a FAIL returned to `frontend-developer`, under the same two-repair limit of Implement; pre-existing defects are recorded in the summary, do not block the task, and are reported to the user with a proposal, per the [sweep](implement.instructions.md#implementing-and-repairing-per-review) of the Implement contract.
  A failed check caused by the diff that the Plan excluded from scope with a REQ naming exactly that behavior and the viewport range, together with a known-gaps entry, is not a FAIL of the task but is still a failed check: `layout_verification` lists it with the REQ and its cause (the diff), and `residual_risk` states the impact; if the Plan did not exclude it, it is a FAIL.
  When no usable browser tools are available, the layout part is `BLOCKED` with an owner; the missing capture is then no FAIL of a verification role ([Implement contract](implement.instructions.md#verifying-quality-gates-by-reasoning)) and no `repair` FIND of Review, which classifies it as caused by the environment ([Review contract](review.instructions.md#ai-agent-roles-at-the-review-layer)).
  A diff that changes the UI without this result cannot be recorded as `implemented`.
- **Differences outside the checks:** a difference between the base and the post-diff state where bounding boxes, computed styles and scroll areas are all unchanged (for example a few differing pixels, a page height that varies between loads) is not a wrong layout caused by the diff.
  Capture the base state repeatedly to learn its own variation, record every value seen in the summary, then stop.
  Looking for the cause of such a difference or of a pre-existing defect, and measuring a behavior the checks do not require (for example hiding an element and measuring again, forcing a viewport change while a state is open, building a separate probe script), is a root-cause investigation that runs only when the user asks for it ([Verification by reasoning](layered-task-execution.instructions.md#verification-by-reasoning)); missing handling visible from the source is recorded by reasoning on the source.
  Pixel counts and repeated base captures, if any, are recorded apart from the checks and marked as not QG evidence.
- **Record:** summarize in the `layout_verification` field of the Implementation Record: states captured, the patterns (each abnormal one with the REQ or QG it traces to), languages, viewports and where they came from (the context documentation or the defaults above), the base used for comparison (revision and the changes counted in it), the changes of other work counted in the state with the diff, number of screenshots, checks passed/failed (each failed check with its cause: pre-existing, or caused by the diff and excluded by a Plan REQ), the directory path, and for each UI QG the files of the run directory and the line ranges in them that hold the measurements of its instances, with and without the diff.
  That index only locates values: the verification role reads exactly those ranges, and the values it reads there are the evidence.
  A UI QG whose measurements the index does not locate, because it names no file with line ranges for that QG (a key name, or ranges that do not say which QG they serve, do not count), is returned to `frontend-developer` as an output defect before the role concludes it.
  `.tmp/` does not go with commits, so the summary is the evidence and the path is for lookup only.
- **Review:** reads Implement's summary and screenshots and does not rerun them.
  A diff that changes the UI while the Record lacks this result, or screenshots showing a layout that violates a QG, is a `repair` FIND for `frontend-developer`.
