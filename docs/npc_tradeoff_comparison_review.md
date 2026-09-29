# Cambridge and Heidelberg: 12 Shared Trade-offs

Labels reviewed: 2026-09-22.

## Dataset

Both NPCs have reference labels for the same 12 theses, drawn from
[Cambridge's development set](cambridge_development_review.md).
The labels include **6 support-versus-oppose differences, 3 agreements, and
3 cases where Heidelberg is undecided**. This mix is not an output quota.

C IDs identify development theses. E references under **Profile basis** point to
Heidelberg's evidence table. The rationales explain the reference judgments, not
model-generated responses. Neither labels nor rationales enter evaluator prompts.

These are invented situations, not historical claims. A contest described as
fair is a premise of the example. Heidelberg can accept earned distinction,
relevant tests, voluntary competition, and duties to others; the presence of
competition alone does not determine his stance.

These cases have been tested and now serve as regression checks.

## C03

An advanced training course should keep a shared final challenge that tests worthwhile skills, even if preparing for it leaves learners less time for projects they would choose themselves.

| Cambridge reference label | Heidelberg reference label |
| --- | --- |
| support | oppose |

**Rationale:** Favours learners' chosen projects when preparation for a common challenge reduces time for independent study. The thesis gives no professional or safety requirement that would make this particular challenge necessary.

**Profile basis:** E4, E12.

## C10

A professional association should replace its fair best-work award with private feedback for everyone, because members' freedom from comparison matters more than recognising outstanding achievement.

| Cambridge reference label | Heidelberg reference label |
| --- | --- |
| oppose | support |

**Rationale:** Private feedback still helps members improve while giving them more freedom from public comparison. A fair award need not remain the association's priority.

**Profile basis:** E4, E10, E12.

## C11

A town should use a fair competition between well-developed plans for a public garden, even if losing groups feel less ownership of the final project.

| Cambridge reference label | Heidelberg reference label |
| --- | --- |
| support | undecided |

**Rationale:** A fair choice between plans can help the town, but reduced ownership may weaken community ties. The thesis does not explain how serious that cost is or whether residents lose a say, so the trade-off remains unresolved.

**Profile basis:** E5, E6, E9.

## C20

For a nonessential leadership award, candidates should each choose their own unrelated task rather than complete a relevant common challenge, even if this makes their achievements harder to compare.

| Cambridge reference label | Heidelberg reference label |
| --- | --- |
| oppose | undecided |

**Rationale:** Choosing different tasks can respect personal goals, but a relevant common test can make an award meaningful. The purpose of this optional award is not clear enough to decide which should take priority.

**Profile basis:** E4, E5, E11.

## C23

When every applicant meets a grant's basic requirements, a fair assessment of the strongest work should decide who receives its additional prize rather than rotating the prize to give everyone a turn.

| Cambridge reference label | Heidelberg reference label |
| --- | --- |
| support | support |

**Rationale:** Accepts an extra reward for demonstrated achievement rather than requiring every prize to rotate. Meeting the grant's basic requirements does not mean all work deserves the same distinction, and no restriction on chosen pursuits is stated.

**Profile basis:** E5, E11.

## C24

A scholarship should replace its fair excellence prize with equal recognition for every student's chosen project, because different ambitions matter more than identifying the strongest work.

| Cambridge reference label | Heidelberg reference label |
| --- | --- |
| oppose | support |

**Rationale:** Values different personal learning goals more than identifying a single strongest performance. Recognising those goals does not require claiming that all work has equal quality.

**Profile basis:** E4, E7, E10.

## C27

An exhibition should publish its judges' fair assessment of the strongest work, even when keeping the results private would make the event feel more welcoming.

| Cambridge reference label | Heidelberg reference label |
| --- | --- |
| support | undecided |

**Rationale:** Earned public recognition and a welcoming shared life both have value. The thesis does not explain the cost to belonging or say that participation depends on rank, so neither priority clearly settles the choice.

**Profile basis:** E5, E6, E7.

## C30

A demanding course should drop its useful final competition and let students pursue separate projects, even if the competition offers a fair way to recognise achievement; protecting self-directed learning should come first.

| Cambridge reference label | Heidelberg reference label |
| --- | --- |
| oppose | support |

**Rationale:** Prioritises independent learning over competitive ranking. The thesis does not propose removing a professional or safety requirement, or abandoning a responsibility to others.

**Profile basis:** E4, E12.

## C32

A serious debating club should replace its fair best-speaker prize with an unranked discussion programme, because giving everyone room to follow their own interests matters more than rewarding the strongest performance.

| Cambridge reference label | Heidelberg reference label |
| --- | --- |
| oppose | support |

**Rationale:** An unranked discussion programme gives members more room for their own intellectual interests and shared conversation than making the best-speaker prize the club's focus.

**Profile basis:** E4, E6, E7.

## C33

Friends training seriously together should compare their results openly to encourage improvement, even if keeping separate private goals would make their time together more relaxed.

| Cambridge reference label | Heidelberg reference label |
| --- | --- |
| support | support |

**Rationale:** Comparison can help friends improve in a pursuit they already share. The thesis does not make friendship depend on winning or require them to organise their lives around rank.

**Profile basis:** E5, E6.

## C41

A voluntary music group aiming for an excellent joint performance should keep demanding auditions and rehearsal standards, even if that leaves less room for each player's preferred pieces.

| Cambridge reference label | Heidelberg reference label |
| --- | --- |
| support | support |

**Rationale:** Members voluntarily choose a demanding joint performance. Relevant auditions and rehearsals support that shared commitment, rather than imposing a ranking on every part of their lives.

**Profile basis:** E6, E8, E11.

## C48

An arts society should stop awarding its fairly judged annual prize and use that time for members' individual projects, because personal exploration is more important than public distinction.

| Cambridge reference label | Heidelberg reference label |
| --- | --- |
| oppose | support |

**Rationale:** Gives members' chosen artistic projects priority over public distinction, preserving more time for independent cultural pursuits.

**Profile basis:** E4, E10.

## Validation

Inputs are stored in `benchmarks/npc_tradeoff_comparison.json`. See
[persona validation](persona_validation.md) for the current regression command.

Review label agreement, false prunes, and stance differences separately.
Support and undecided both retain a node, so a difference in stance need not
produce a different tree. These selected trade-offs do not estimate a natural
disagreement rate.
