---
name: "Coding Checklist Instructions"
description: "The coding checklist that the implementation roles apply to every unit of code they create or change in an Implement run, that one verification role checks on the diff, and that code-reviewer checks again at Review; read only when the diff changes code."
applyTo: ".agents/instructions/coding-checklist.instructions.md"
metadata:
  id: ".agents/instructions/coding-checklist"
  kind: "instruction"
  version: "1.2.2"
  status: "active"
---

# Coding checklist

This file holds the items of the checklist; the [Clean code](implement.instructions.md#clean-code) section of the Implement contract owns who applies them, who checks them and how an item that does not hold is handled at Implement, and the [Coding checklist section](review.instructions.md#coding-checklist-check-the-code-against-the-checklist) of the Review contract owns how `code-reviewer` checks them again at Review, apart from Business.
The items restate the heuristics of the book *Clean Code* (Robert C. Martin) in a form that holds for every language, framework and repository.

- **Code** means the source, test code, configuration and scripts of the target repository that the diff creates or changes; documentation follows `technical-writer`, except item CC-30.
- **Unit** means the smallest piece of code that has a name of its own in the repository's language: a function, method, class, component, module, configuration block or script.
- Each item is a question about the code, answered by reading the code and the conventions of the target repository; none is answered by running a build, a typecheck, a linter or a formatter ([verification by reasoning](layered-task-execution.instructions.md#verification-by-reasoning)).
  An item is concluded from the code, those conventions and the item itself, never from the preference of the role that answers it.
- An item applies to the units the diff creates or changes and to the code they must stay consistent with.
  Code the diff does not touch is not rewritten to satisfy an item; a violation found there is an out-of-scope finding of the Implement contract.
- An item that does not apply to a unit (for example the test items for a unit that has no test under FUT) is skipped, not answered.

## Conventions of the target repository

The conventions that apply are those of the target repository, never ones the Agent prefers.
When an item below and a convention of the target repository disagree, the repository's convention applies, and the item is read as satisfied by following it.

Before writing code, and before checking it at Implement or at Review, the role reads, together in one step per the [working rules](layered-task-execution.instructions.md#working-rules):

- the conventions that the context documentation of the target repository states ([Target repository](../../AGENTS.md#target-repository));
- the configuration files of the formatters, linters, compilers and type checkers the repository holds (for example an editor configuration, a lint configuration or compiler options), read as sources of rules and not run;
- at least two existing units of the same kind near the change (for example another handler of the same API, another component of the same screen, another test of the same module), which show the conventions no file writes down.

Items:

- **CC-01** Names, file and directory placement, import order and style, and formatting (indentation, quotes, line length, trailing commas) follow the repository's conventions and the configuration of its formatters and linters.
- **CC-02** Similar things are done the way the existing code does them: the same error types and error paths, logging calls, configuration access, data access, dependency wiring, UI string mechanism and test helpers; the change introduces no second way of doing something the repository already does.
- **CC-03** The change adds no dependency, framework, library or abstraction layer unless a REQ needs it and nothing in the repository already provides it; it adds to a dependency manifest, or installs, only the packages the Plan names, under exactly the name the Plan writes (the packages they depend on follow in the lockfile), and a new dependency that the Plan does not name is a decision handed back per the Implement contract, never installed first.
- **CC-04** No check is switched off: no comment, annotation or setting disables a lint rule, a type check, a compiler warning, a test, a validator or a security check, and no error is caught only to get past one.

## Names

- **CC-05** Each name says what the thing is or does, in the terms the sources already use (REQs, domain types, existing code), at the level of abstraction of its unit; a name needs no comment to be understood.
- **CC-06** One word per concept across the change and the code around it, no word used for two concepts, and no abbreviation, type prefix or encoding that the repository does not use; the length of a name grows with its scope.
- **CC-07** A name states every effect: a function that also creates, caches, writes, deletes or sends something says so, and a boolean name reads as a true or false question.

## Functions and units

- **CC-08** Each function does one thing at one level of abstraction: a function whose body has parts (for example validating, computing, saving and notifying) is split into functions named after those parts, and the calling function reads as the list of steps.
- **CC-09** A function stays short enough to be read at once, within the sizes the repository's own functions keep; nesting stays shallow, and a body that needs a blank line or a comment to separate its parts, or that nests blocks more than two levels deep, is split; a function without a name of its own written inside the body (a callback, a handler, a closure) counts as one of those levels.
- **CC-10** A function takes few arguments (three at most, unless an existing signature or interface fixes more; otherwise related arguments become one object); no boolean or selector argument switches its behavior, and no argument is used as an output.
- **CC-11** A function either changes state or returns information about it, not both, unless it follows an established pattern of the repository (for example a create call that returns the created record).
- **CC-12** A function has no hidden side effect: it changes only what its name says, not its arguments, global or shared state; when calls must happen in a given order, each call takes the result of the one before it, so they cannot be called out of order.
- **CC-13** The change does not duplicate logic: it reuses the existing function, constant, type or component that already does the same thing, and logic or a condition chain that the change would repeat is written once and called from each place.
- **CC-14** Each piece of code sits where a reader expects it: in the module that owns its concept, with defaults and configuration values at the level that owns them and passed down; a general helper is not placed inside a specific module, and a unit calls its direct collaborators instead of reaching through them to theirs.

## Clarity and comments

- **CC-15** No magic value: a number or string whose meaning is not obvious from the line is a named constant, an enumeration or the existing configuration value.
- **CC-16** A complex expression or condition is broken into variables or functions named after their intent; a condition is stated positively where the language allows; a boundary computation (for example the next index, the last element or an offset by one) is computed once into a named variable.
- **CC-17** A comment says why (the intent, a warning, a constraint the code cannot show), never what the next line does; no comment holds a change history, an author or a date, and no code is left commented out; a comment that the change makes wrong is updated or removed.
- **CC-18** The change leaves no dead code or clutter: no unused variable, parameter, import, function or type, no branch that cannot run, no condition or operand that cannot change the outcome for any input or event the unit can receive (unless the language or its type checker requires it), no debug output and no temporary code.

## Correctness and error handling

- **CC-19** Each input a unit accepts is handled at its boundaries: empty, missing, zero, negative, the maximum, a duplicate, a wrong type or format, and the first and the last element; the behavior a reader expects from the unit's name is implemented, not only the case the REQ shows.
- **CC-20** Each decision is precise: a lookup expected to return one result checks that it does; money and other exact quantities use the exact type the repository uses, not floating point; a value that can be absent is checked where it is read; an update that can run concurrently uses the lock, transaction or atomic operation the repository uses.
- **CC-21** Errors use the repository's error mechanism (exceptions, result types or error codes) the way the code around does; no error is ignored, swallowed or reported as success; each error states the operation that failed and why, without secrets or private data ([Safety](../../AGENTS.md#safety)); each resource opened is released on every path, including the error paths.
- **CC-22** The change does not return or pass an absent value (null, nil, undefined or the language's equivalent) where the repository offers an empty collection, an optional type or a special-case object; where the repository does use absent values, every caller in the diff handles them.
- **CC-23** Untrusted input is validated at the trust boundary with the repository's validators; values that enter a query, a command, a file path, markup or a log are passed as parameters or through the escaping the repository uses, never concatenated; each permission check uses the repository's existing guard.
- **CC-24** Third-party and external code is called from few places, through the wrapper or adapter the repository already has, and its failure modes (errors, timeouts, empty or partial responses) are handled.
- **CC-25** State shared across threads, requests or processes is kept to the minimum the REQ needs, and every access to it uses the repository's synchronization mechanism.

## Tests

These items apply only to the tests the [FUT rule](layered-task-execution.instructions.md#functional-tests-fut-rule) allows, and they never widen what FUT allows.

- **CC-26** Each test checks one concept and is named after the behavior it checks; it does not depend on another test or on the order of tests, does not need the network or machine-specific state, and passes or fails without anyone reading its output.
- **CC-27** Tests use the repository's test conventions, fixtures and helpers; each expected value in an assertion is named or obvious from the test; the boundary conditions that the REQ names have their tests; no test is skipped, disabled or weakened so that it passes.

## Additions per role

- **CC-28** `backend-developer`: a write keeps the data consistent when an error happens midway, by the transaction or compensating step the repository uses; a change to a stored format, a schema or a public contract (API, event, file format) keeps existing data and callers working, or the Plan names the migration.
- **CC-29** `frontend-developer`: every user-facing string goes through the repository's UI string mechanism for every UI language, with none written into markup; styles use the repository's design tokens, variables and existing components instead of literal values or copies; every display state that the REQs name (for example loading, empty, error, disabled) is rendered by the code; content from users or from the server is rendered through the framework's escaping; accessibility attributes follow the repository's existing components.
- **CC-30** `technical-writer`, and any implementation role for the documentation it writes: code, commands and configuration shown in documentation match the current source (names, signatures, paths, defaults) and follow the conventions of the code.
