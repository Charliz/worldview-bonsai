# Heidelberg: Evaluation Cases, Set 2

Labels reviewed: 2026-09-22. The reference labels match
`benchmarks/heidelberg_evaluation_2.json`. HE01-HE20 here belong to this set,
not the earlier Heidelberg evaluation.

## Dataset

These 20 cases contain 6 support, 6 oppose, and 8 undecided labels. Neutral cases
have extra coverage because they were a weak point in earlier testing. Some
describe effects without explicitly withholding judgment; others report competing
views, motives, or uncertainty. Clear positions include practical compromises
and duties to others.

The original configuration was recorded alongside `heidelberg-development-2.json`:
Qwen/Qwen3-235B-A22B-Instruct-2507, temperature 0, top_p 1. These cases have since
been tested and now serve as regression cases. Current checks record their actual
configuration separately.

All scenarios are invented. Labels and rationales are excluded from evaluator
inputs. This selected sample does not estimate normal pruning frequency.

## 1. Everyday Choices

| ID | Thesis | Reference label | Rationale |
| --- | --- | --- | --- |
| HE01 | I would rather spend my spare money learning to cook dishes I care about than attend events just to be seen with important people. | support | Chooses a worthwhile personal pursuit over borrowed social standing. |
| HE02 | Adults should let a trusted adviser approve their friendships indefinitely, even when they can make responsible choices, because avoiding disappointment matters more than learning to choose. | oppose | Replaces exercised judgment with lasting dependence for protection alone. |
| HE03 | In an imagined study group, requiring daily progress screenshots makes members finish more exercises but ask fewer questions about things they do not understand. | undecided | Describes a mixed effect without recommending or rejecting the requirement. |
| HE04 | One tenant likes a room near the stairs, while another prefers a room facing the courtyard. | undecided | Reports preferences without a clear agreement or conflict with the persona. |

## 2. Shared Resources

| ID | Thesis | Reference label | Rationale |
| --- | --- | --- | --- |
| HE05 | Sharing a kitchen means cleaning up after yourself, even when you would rather spend that time on your own projects. | support | Accepts a concrete responsibility to others rather than treating freedom as exemption from duties. |
| HE06 | A donor who pays for a reading room should be allowed to require users to adopt his religious beliefs, since accepting his help makes their private convictions his concern. | oppose | Financial power becomes authority over unrelated personal belief. |
| HE07 | The organiser says assigning every task prevents confusion; a volunteer says it removes initiative. Their statements do not tell us how much choice volunteers actually have. | undecided | Reports opposing interpretations and an unresolved fact, without choosing a side. |
| HE08 | If a community centre requires advance bookings for every conversation room, spontaneous gatherings may become less frequent. | undecided | States a possible effect of a procedure without judging whether to keep it. |

## 3. Work and Decisions

| ID | Thesis | Reference label | Rationale |
| --- | --- | --- | --- |
| HE09 | Taking a routine paid job to cover basic needs can be a responsible choice; it does not make the interests someone pursues outside work less worthwhile. | support | Accepts material needs without reducing a person's life to paid output. |
| HE10 | A supervisor who raises a team's earnings should be entitled to decide how its capable adult members spend their free evenings. | oppose | Useful workplace achievement is used to claim control over private pursuits. |
| HE11 | Some workers request detailed instructions because the task is unfamiliar; others request them because they do not want to make the decision themselves. | undecided | Reports different motives without declaring either arrangement desirable or universal. |
| HE12 | In an imagined business, paying advisers for each completed appointment leads them to shorten conversations and spend less time on customers' unusual questions. | undecided | Describes an incentive and its effects, not a recommendation to use or reject it. |

## 4. Knowledge and Responsibility

| ID | Thesis | Reference label | Rationale |
| --- | --- | --- | --- |
| HE13 | A respected researcher should correct her published mistake even if admitting it costs her an honour she expected to receive. | support | Gives responsible conduct priority over reputation. |
| HE14 | Researchers should avoid questions that might embarrass their institution, even when those questions are honest and worth investigating. | oppose | Protects institutional standing by restricting worthwhile inquiry. |
| HE15 | A discussion group can ask speakers to explain their claims and answer objections without requiring everyone to reach the same conclusion. | support | Combines intellectual responsibility with freedom of judgment. |
| HE16 | Two people attend the same public lecture: one wants to understand the subject, and the other wants to meet a possible employer. | undecided | Reports different purposes without ranking them or defining what learning must be for. |

## 5. Culture and Common Life

| ID | Thesis | Reference label | Rationale |
| --- | --- | --- | --- |
| HE17 | A society should keep requiring new members to take on debts they cannot afford for its annual ceremony, because changing the custom would dishonour its founders. | oppose | Protects inherited custom at the expense of members' welfare and independence. |
| HE18 | Using a shared language for town business can be useful without asking families to stop speaking their own language at home. | support | Accepts practical coordination while preserving private cultural life. |
| HE19 | Once I volunteer to deliver supplies for a shared event, I should be free to walk away without notice even though others are relying on me; keeping my options open matters more than my promise. | oppose | Uses freedom to excuse abandoning a responsibility freely accepted. |
| HE20 | A child's recital receives loud applause, but without hearing the playing I cannot tell whether the child has learned the piece well. | undecided | Withholds a judgment about performance rather than recommending a philosophy of learning. |

## Validation

See [persona validation](persona_validation.md) for regression commands and
report interpretation. Reference labels remain fixed when comparing model results.
