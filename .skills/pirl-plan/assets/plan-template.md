---
schema: pirl-plan/v1
content_language: en
plan_set: {{plan_set}}
task_id: {{task_id}}
title: "<Task name>"
layer: implement
status: planned
depends_on: []
created_at: "{{created_at}}"
target_repo: "<Path of the target repository, relative to the Hub root or absolute; . for the Hub itself>"
source_request: "<Short version of the user's request>"
planning_roles: [<planning-role>]
implementation_roles: [<implementation-role>]
verification_roles: [<verification-role>]
---

# {{task_id}}: <Task name>

## What to do

| REQ | Source | Requirement |
| --- | --- | --- |
| REQ-01 | <Request or file/symbol read> | <Business behavior to achieve> |

| Field | Content |
| --- | --- |
| Scope | <Work to be done; write exclusions only when needed to avoid misunderstanding> |
| Allowed paths | `<specific paths of source, documentation and tests under FUT, if any>` |
| Independent outcome | <Output that can be accepted while later/parallel tasks are not yet implemented> |
| User's stage | <If the specification has build/test/release goals: the goals that belong to the user's build/test/release stage> |

## How to do it

| Step | ROLE | Work |
| --- | --- | --- |
| 1 | ROLE-01 | <Which file/symbol to change, how and with what outcome; add steps when there is a real dependency><br><If there are tests: the tests under FUT that ROLE-01 writes/updates for which REQ and which affected functionality, and exactly the tests it runs (file/class/name)> |
| 2 | ROLE-02 | <After step 1, reasons on the diff/source to conclude which QGs; runs no commands/tests> |

| Field | Content |
| --- | --- |
| Prerequisite output | <If depends_on is set: the concrete output to receive from each prerequisite task> |
| End-to-end criteria | <If end-to-end criteria are assigned to another task: the owning task and the integration part to verify; not a QG of this task> |
| Stop conditions | <If any: the input conditions or decisions to stop at> |
| Next step | The user invokes `/pirl-implement` with this Plan file once the Plan content fixes are complete; Implement carries out only this task within the scope above. |

## Participating roles

| ROLE | Type | Role | Responsible for | Input | Done when |
| --- | --- | --- | --- | --- | --- |
| ROLE-01 | implementation | <implementation-role> | <Concrete work> | <Information or dependent results> | <Source/documentation to deliver> |
| ROLE-02 | verification | <verification-role> | <QGs and the questions to answer> | <ROLE-01's diff/source> | <PASS/FAIL/BLOCKED conclusion for each QG by reasoning with sources> |

| Planning | Content |
| --- | --- |
| Analysis | <Each part of the request -> its kind -> the role that settles it> |
| Roles | <The roles in planning_roles, each performed by the coordinator> |

## Required quality gates

| QG | Requirement | Required logic |
| --- | --- | --- |
| QG-01 | REQ-01 | <Situation → where it is handled → outcome/state and failure branches; provable by reasoning on the source with the prerequisite inputs and this task's changes, without tests/builds/runs or later/parallel tasks> |
