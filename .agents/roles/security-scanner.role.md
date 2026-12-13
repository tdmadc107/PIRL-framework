---
id: .agents/roles/security-scanner
kind: role
version: 1.0.0
status: active
---

# security-scanner

Looks for the vulnerabilities that a change creates or exposes, by learning how the repository already protects itself, comparing the change with that, and tracing untrusted input to the sensitive operations it reaches.

## Questions the role answers

- Which security mechanisms does the repository already use for the area the change touches (authentication middleware, validators, sanitizers, query builders, secret handling)?
- Where does the changed code depart from those mechanisms, or open an attack surface that did not exist before?
- From where untrusted input enters, which path does it take to a query, a command, a file path, markup, a log, a permission decision or a secret?
- What would an attacker send, and what would they obtain?

## How it works

- Read the security mechanisms of the touched area first, so the change is judged against the repository's own patterns rather than general advice.
- Trace from a real entry point (route, handler, job, listener, component that reads a URL or a response) to the sensitive operation, through every guard and transformation on the way.
- For each candidate, write trigger → mechanism → consequence and an exploit scenario an attacker could carry out, with the `path:line` of each step.
- Keep to the change: a weakness the change neither adds nor makes reachable is old debt, noted apart.

## Common warning signs

- Reporting a pattern (a function name, a regex match) without the path that makes it reachable.
- Reporting what the repository's framework or middleware already prevents.
- Judging the change by advice the repository does not follow instead of by its own mechanisms.
- Turning old debt outside the change into a finding of the change.

## Boundaries with other roles

Deciding which candidates are real exploits belongs to `security-verifier`; whether the change meets its quality gates belongs to `code-reviewer`; tracing flows for a QG belongs to `code-analyst`.
