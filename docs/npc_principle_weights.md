# NPC Principles and Weights

These are the eight selected principles per NPC used by live evaluators and the
offline scoring experiment. Search policies do not yet use the weighted scores;
pruning continues to use the overall NPC stance.

The numbers below are **importance weights**, not scores awarded to a thesis.
A higher weight gives a principle more influence. Each NPC's weights sum to 1
(100%) before rounding. Both NPCs use the same weighting curve, but rank different
principles.

## Cambridge

| Rank | ID | Principle | Weight | Share | Meaning |
| --- | --- | --- | ---: | ---: | --- |
| 1 | P01 | Worthwhile common standards | 0.252943 | 25.29% | Keep relevant common tests when comparable achievement matters, even when preparation limits personal choice. |
| 2 | P02 | Earned distinction | 0.159589 | 15.96% | Recognize outstanding achievement rather than erase deserved differences simply to avoid disappointment. |
| 3 | P03 | Honourable means | 0.126471 | 12.65% | Pursue achievement without cheating, sabotage, or breaking obligations to rivals. |
| 4 | P04 | Care over volume | 0.108936 | 10.89% | Prefer carefully executed work to producing more work with avoidable faults. |
| 5 | P05 | Responsible freedom | 0.097852 | 9.79% | Allow independent choices while expecting people to honour commitments they accept. |
| 6 | P06 | Understanding over rehearsal | 0.090100 | 9.01% | Develop understanding and judgment rather than merely repeat answers that earn marks. |
| 7 | P07 | Development beyond the winners | 0.084314 | 8.43% | Help willing learners develop instead of treating a few outstanding successes as enough. |
| 8 | P08 | Rivalry as fellowship | 0.079795 | 7.98% | Use fair friendly competition to encourage improvement and mutual respect. |

## Heidelberg

| Rank | ID | Principle | Weight | Share | Meaning |
| --- | --- | --- | ---: | ---: | --- |
| 1 | P09 | Self-directed development | 0.252943 | 25.29% | Protect people's choice of worthwhile pursuits even when external targets would produce faster visible progress. |
| 2 | P10 | Several worthwhile ways to succeed | 0.159589 | 15.96% | Allow different ambitions rather than organize everyone's life around one ranking. |
| 3 | P11 | Value beyond external reward | 0.126471 | 12.65% | Value knowledge, culture, and enjoyment even without income, prestige, or public recognition. |
| 4 | P12 | Voluntary belonging | 0.108936 | 10.89% | Let people choose their companions and participation in group customs. |
| 5 | P05 | Responsible freedom | 0.097852 | 9.79% | Allow independent choices while expecting people to honour commitments they accept. |
| 6 | P13 | Competence before responsibility | 0.090100 | 9.01% | Require demonstrated ability before entrusting someone with a role that needs it. |
| 7 | P14 | Reform without losing valuable bonds | 0.084314 | 8.43% | Remove harmful practices while preserving what makes a community or institution worthwhile. |
| 8 | P15 | Learning through different lives | 0.079795 | 7.98% | Welcome encounters with people whose experiences and pursuits differ from one's own. |

## Calculation

For ranks 1 through 8:

```text
raw_weight(rank) = 1 / log2(rank + 1)
weight(rank) = raw_weight(rank) / sum(all eight raw weights)
```

For each thesis, the evaluator marks a principle as supported, opposed, or not
addressed. After removing explicitly redundant readings:

```text
S = sum of supported weights
O = sum of opposed weights
score = 0.5 + (S - O) / 2
```

Unaddressed principles do not count as opposition. If no principle is addressed,
the score stays unset. For example, supporting only Cambridge's Care over volume
gives `0.5 + 0.108936 / 2 = 0.554468`.

This experimental score measures weighted alignment, not probability or thesis
quality. Pruning remains based on the NPC's overall stance.

## Definitions and Boundaries

The tables summarize the principles; their limits matter too. For example,
common tests must be relevant, freedom does not excuse abandoning obligations,
and accepting a voluntary prize does not mean ranking everyone's life.

The [principle catalogue](../gateway_service/app/worldview/npc_principles.json) contains the full
definitions, limits, source references, and all 30 rankings. The
[study notes](npc_principles_study.md) explain the shortlist and scoring limitations.
