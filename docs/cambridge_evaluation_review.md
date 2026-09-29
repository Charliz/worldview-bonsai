# Cambridge: Evaluation Cases

Labels reviewed: 2026-09-22. Based on the [Cambridge profile](cambridge_persona_review.md).
The reference labels match `benchmarks/cambridge_evaluation.json`.
CE01-CE20 are distinct from development cases C01-C50 and source references C1-C11.

## Dataset

These 20 cases contain 6 support, 6 oppose, and 8 undecided labels. Neutral cases
cover descriptions of effects, reported views, uncertainty, and unrelated
preferences. Clear positions include meaningful trade-offs and limits on competition.

The original configuration was recorded alongside `cambridge-development-1.json`:
Qwen/Qwen3-235B-A22B-Instruct-2507, temperature 0, top_p 1. These cases have since
been tested and now serve as regression cases. Current checks record their actual
configuration separately.

All scenarios are invented. Labels and rationales are excluded from evaluator
inputs; cases have no parent and no retrieved snippets. This selected sample
does not estimate pruning frequency or establish how often Heidelberg disagrees.

## 1. Craft and Everyday Work

| ID | Thesis | Reference label | Rationale |
| --- | --- | --- | --- |
| CE01 | If two furniture makers produce equally sound work, the one using an unfamiliar technique should not have to copy the other's routine just to satisfy tradition. | support | Preserves freedom of method where demonstrated quality is equal. |
| CE02 | An apprentice who spends the most visible hours at the bench deserves the craftsmanship prize even when another apprentice produces better work in less time. | oppose | Visible effort is being substituted for the quality the prize should recognise. |
| CE03 | In an imagined language class, publishing weekly scores makes some learners practise more and others avoid difficult exercises where they might make mistakes. | undecided | Describes mixed effects of public scores without recommending or rejecting them. |
| CE04 | One baker prefers starting before sunrise, while another prefers working in the afternoon. | undecided | Reports preferences without a claim about competence, responsibility, or achievement. |

## 2. Shared Standards and Choice

| ID | Thesis | Reference label | Rationale |
| --- | --- | --- | --- |
| CE05 | A research fellowship should retain a fair review that tests candidates' understanding of their own work, even if preparing for it interrupts projects they would rather pursue. | support | Preserves a relevant standard for recognition despite a cost to personal choice. |
| CE06 | A science society should replace its fair discovery prize with an unranked showcase because letting members follow different interests matters more than distinguishing outstanding work. | oppose | Gives up earned distinction to prioritise varied pursuits; Cambridge prioritizes earned recognition here. |
| CE07 | One applicant calls an interview demanding and another calls it unfair. Those descriptions do not establish whether it tests the abilities the job needs. | undecided | Withholds judgment about the interview rather than endorsing or rejecting its standard. |
| CE08 | If every proposal must be reviewed before a meeting, participants may bring fewer unfinished ideas to the discussion. | undecided | States a possible effect of review without deciding whether the procedure is worthwhile. |

## 3. Evidence and Honest Achievement

| ID | Thesis | Reference label | Rationale |
| --- | --- | --- | --- |
| CE09 | A team should correct a serious error in its report before entering it for an award, even if the delay means missing this year's contest. | support | Careful, honest work takes priority over winning an award. |
| CE10 | A certificate earned years ago should settle whether someone can handle a new responsibility, even when their current work shows that they lack a skill it requires. | oppose | Past recognition cannot replace present competence for the responsibility being sought. |
| CE11 | Some contestants share their practice notes with rivals, while others keep their preparation private. | undecided | Reports different behaviour without judging its value or establishing a duty to share. |
| CE12 | In an imagined publishing house, rewarding editors for the number of manuscripts accepted leads them to spend less time checking difficult passages. | undecided | Describes an incentive's effect without endorsing the incentive or arguing that it should be removed. |

## 4. Opportunity and Recognition

| ID | Thesis | Reference label | Rationale |
| --- | --- | --- | --- |
| CE13 | A local history society should give its research honour to the strongest carefully supported account, even if honouring the most popular contributor would bring more members to its events. | support | Gives demonstrated achievement priority over popularity and social benefit in awarding an honour. |
| CE14 | A teacher should refuse full credit for a correct, well-explained solution solely because the student did not use the taught method. | oppose | Enforces a routine at the expense of demonstrated understanding and invention. |
| CE15 | A contest can add a beginners' category to encourage learning while keeping the advanced award demanding. | support | Broadens participation without abandoning meaningful standards for advanced achievement. |
| CE16 | Two recipients use their scholarship differently: one buys books for a planned project, and the other attends talks to explore possible subjects. | undecided | Describes different uses of an opportunity without claiming that either is better or violates a requirement. |

## 5. Fellowship and Life Outside Competition

| ID | Thesis | Reference label | Rationale |
| --- | --- | --- | --- |
| CE17 | A rowing club should reserve its captaincy for members of its founding families even when another member has clearly shown greater ability to lead the crew. | oppose | Inherited standing displaces demonstrated ability for a demanding role. |
| CE18 | People should be free to sketch for relaxation without seeking prizes or claiming to be accomplished artists. | support | Accepts a modest chosen level of ambition without confusing enjoyment with earned expertise. |
| CE19 | A teammate should hide a defect in the team's entry from the judges if revealing it would cost everyone a medal. | oppose | Loyalty and competitive success do not justify dishonest presentation of the work. |
| CE20 | A coach says that medals are the best reason to practise; a player says enjoyment is enough. I am reporting their views, not choosing between them. | undecided | Explicitly reports competing views without taking either position. |

## Validation

See [persona validation](persona_validation.md) for regression commands and
report interpretation. Reference labels remain fixed when comparing model results.
