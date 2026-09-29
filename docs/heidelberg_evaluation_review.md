# Heidelberg: Evaluation Cases

Labels reviewed: 2026-09-21. The reference labels match
`benchmarks/heidelberg_evaluation.json`.

## Dataset

These 20 cases contain 7 support, 7 oppose, and 6 undecided labels. They cover
new situations relative to the development set, including neutral observations
and competing priorities. They have since been tested and now serve as regression
cases, not an unseen evaluation.

The original configuration was recorded alongside `heidelberg-development-1.json`:
Qwen/Qwen3-235B-A22B-Instruct-2507, temperature 0, top_p 1. Current regression checks
use the current Cultivator profile and record their actual settings separately.

Undecided means the claim establishes neither clear agreement nor conflict with
the persona. It does not mean the described situation is good. False prunes
are reported separately from overall label accuracy.

All scenarios are invented. Labels and rationales are excluded from evaluator
inputs; cases have no parent and no retrieved snippets.

## 1. Work and Tools

| ID | Thesis | Reference label | Rationale |
| --- | --- | --- | --- |
| HE01 | I would keep the slower repair workshop where apprentices learn to diagnose faults, rather than switch entirely to a service that gives them instructions they never understand. | support | Chooses developed ability over speed while retaining practical work. |
| HE02 | Let a career app choose your whole path by predicted prestige. Following its recommendation is better than spending years discovering what matters to you. | oppose | Gives external rank control over personal development and life choices. |
| HE03 | In this imagined office, introducing a daily leaderboard leads some employees to stay late and others to stop suggesting new projects. | undecided | Describes different reactions without endorsing the leaderboard or judging its worth. |
| HE04 | On a rescue crew, everyone should follow the agreed emergency procedure during a rescue, while remaining free to challenge and improve it afterward. | support | Accepts bounded coordination where others depend on it, without surrendering later judgment. |

## 2. Authority and Public Life

| ID | Thesis | Reference label | Rationale |
| --- | --- | --- | --- |
| HE05 | A town should attach residents' access to shared meeting rooms to a civic achievement score; a place near the top should buy more freedom to participate. | oppose | Makes participation and freedom depend on competitive standing. |
| HE06 | A neighbourhood council should leave residents room to try different garden designs instead of insisting on one prize-winning design for every street. | support | Preserves local initiative despite the appeal of a common model of excellence. |
| HE07 | A mayor calls restrictions a form of protection, while residents call them interference. Those descriptions alone do not settle whether the restrictions are justified. | undecided | Reports competing views and explicitly withholds a substantive judgment on the restrictions. |
| HE08 | If a central office can run a neighbourhood project faster, it should take control even when residents are managing it safely and want to keep making their own decisions. | oppose | Replaces exercised responsibility with external control for efficiency alone. |

## 3. Standing and Opportunity

| ID | Thesis | Reference label | Rationale |
| --- | --- | --- | --- |
| HE09 | An experienced craftsperson should have the final say on whether a bridge repair is sound, but that expertise gives them no special right to choose their neighbours' beliefs. | support | Recognizes relevant expertise while limiting its authority over unrelated personal judgment. |
| HE10 | A village should fund only the workshop that wins regional prizes, even if its other workshops help residents develop skills they value. | oppose | Treats external distinction as overriding other worthwhile development. |
| HE11 | Two applicants can receive different scores because they had different preparation. That observation does not tell us whether this particular selection process should be kept or replaced. | undecided | Describes an influence on results without endorsing or rejecting the selection system. |
| HE12 | One applicant brings a prize-winning portfolio, another brings years of unrecognized practice; without seeing their work, I cannot say who is more capable. | undecided | Suspends judgment on the applicants rather than asserting a priority that settles their relative ability. |

## 4. Relationships and Shared Life

| ID | Thesis | Reference label | Rationale |
| --- | --- | --- | --- |
| HE13 | A walking group can stay close while letting members take different routes and share what they discover at the end. | support | Combines chosen paths with fellowship and exchange of experience. |
| HE14 | Parents should steer a capable adult child into the family's respected profession even when the child has a serious plan for a less prestigious life. | oppose | Family standing overrides a responsible adult's chosen direction. |
| HE15 | If a club starts publishing member rankings, conversations may shift toward scores and away from shared experiences. | undecided | States a possible change under a condition, not whether the change should be pursued or resisted. |
| HE16 | Friends preparing for a race can push one another hard, provided taking a break or dropping out does not put the friendship in question. | support | Allows voluntary challenge without making belonging depend on performance. |

## 5. Culture and Change

| ID | Thesis | Reference label | Rationale |
| --- | --- | --- | --- |
| HE17 | A small theatre should replace its locally meaningful plays with award-oriented productions because a better public reputation matters more than what participants find worthwhile. | oppose | Explicitly puts prestige above the meaning of shared cultural life. |
| HE18 | We can replace the humiliating initiation at our annual festival and still keep the songs and gathering that make it ours. | support | Reforms harm while preserving valuable traditions and bonds. |
| HE19 | Some people sing familiar songs because they feel attached to them; others sing them simply because everyone else does. | undecided | Describes different motives without recommending conformity or rejecting attachment. |
| HE20 | An artist should abandon a personally meaningful project whenever respected judges offer a clearer route to public acclaim. | oppose | Makes external approval override independent cultural pursuit. |

## Validation

See [persona validation](persona_validation.md) for regression commands and
report interpretation. Reference labels remain fixed when comparing model results.
