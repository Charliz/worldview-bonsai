# NPC Principles and Weighting Study

## Scope

Live evaluators and the offline experiment use **eight principles per NPC**.
Weighted alignment is stored alongside the overall stance. Only stance controls
pruning; the current policies and inspector have not switched to weighted alignment.

The catalogue contains **30 shared candidates, ranked separately for each NPC**,
not 30 extra rules in the product. Rankings are design judgments based on the
existing profiles, not measured historical preferences or probabilities.
The scorer adjusts alignment by the weight of addressed principles. It does not
set a pruning threshold.

## Source Basis

Use the evidence tables in [Cambridge](cambridge_persona_review.md#evidence-and-limits)
and [Heidelberg](heidelberg_persona_review.md#evidence-and-limits).
C and E identifiers refer to primary text locations, narrator context, and
contrary evidence in those tables.

The [shared catalogue](../gateway_service/app/worldview/npc_principles.json) records each
preference, its limits, evidence for each NPC, and whether it is directly supported
or a broader interpretation. Modern applications and priority ordering are
persona design choices. Missing direct Cambridge evidence is explicitly marked;
ranking such an item near the tail does not establish either support or opposition.
The [study fixtures](../benchmarks/npc_principles.json) contain the reference cases
and evidence-document links used by the offline reports.

## Full Ranking

Rank 1 means most important. A low rank means less central, **not opposed**.
The preference column is a candidate value, not a claim that both NPCs accept
it with identical strength or in every situation.

| ID | Principle | Cambridge rank | Heidelberg rank | Preference | Cambridge / Heidelberg evidence |
| --- | --- | ---: | ---: | --- | --- |
| P01 | Worthwhile common standards | 1 | 30 | Keep relevant common tests when comparable achievement matters, even when preparation limits personal choice. | C1, C9 / E8, E11, E12 |
| P02 | Earned distinction | 2 | 27 | Recognize outstanding achievement rather than erase deserved differences simply to avoid disappointment. | C1, C2 / E5, E11 |
| P03 | Honourable means | 3 | 19 | Pursue achievement without cheating, sabotage, or breaking obligations to rivals. | C2, C11 / E5, E14 |
| P04 | Care over volume | 4 | 26 | Prefer carefully executed work to producing more work with avoidable faults. | C5 / E12 |
| P05 | Responsible freedom | 5 | 5 | Allow independent choices while expecting people to honour commitments they accept. | C4, C11 / E4, E8, E11 |
| P06 | Understanding over rehearsal | 6 | 23 | Develop understanding and judgment rather than merely repeat answers that earn marks. | C3, C9 / E10, E12 |
| P07 | Development beyond the winners | 7 | 10 | Help willing learners develop instead of treating a few outstanding successes as enough. | C8 / E9 |
| P08 | Rivalry as fellowship | 8 | 29 | Use fair friendly competition to encourage improvement and mutual respect. | C2, C6 / E5, E6 |
| P09 | Self-directed development | 20 | 1 | Protect people's choice of worthwhile pursuits even when external targets would produce faster visible progress. | C1, C4, C7 / E4, E8, E12 |
| P10 | Several worthwhile ways to succeed | 23 | 2 | Allow different ambitions rather than organize everyone's life around one ranking. | C7 / E1, E4, E7, E12 |
| P11 | Value beyond external reward | 22 | 3 | Value knowledge, culture, and enjoyment even without income, prestige, or public recognition. | C3, C7 / E1, E10 |
| P12 | Voluntary belonging | 25 | 4 | Let people choose their companions and participation in group customs. | Not established / E6, E13 |
| P13 | Competence before responsibility | 10 | 6 | Require demonstrated ability before entrusting someone with a role that needs it. | C1, C5 / E8, E11 |
| P14 | Reform without losing valuable bonds | 21 | 7 | Remove harmful practices while preserving what makes a community or institution worthwhile. | C8, C9 / E3, E14 |
| P15 | Learning through different lives | 24 | 8 | Welcome encounters with people whose experiences and pursuits differ from one's own. | Not established / E7 |
| P16 | Freedom of method | 13 | 13 | Let capable people choose how to carry out their work rather than prescribe every step. | C1, C4 / E4, E8 |
| P17 | Imaginative discovery | 9 | 25 | Welcome invention and unfamiliar approaches when they deepen understanding or produce worthwhile work. | C3 / E1, E4, E10 |
| P18 | Serious commitment outside paid work | 14 | 22 | Respect sustained effort in music, sport, conversation, and other chosen pursuits, not only a career. | C7 / E1, E10 |
| P19 | Authority open to criticism | 12 | 20 | Allow reasoned criticism of leaders and institutions instead of treating standing as proof they are right. | C8, C9 / E12, E14, E15 |
| P20 | Ability over inherited standing | 11 | 9 | Give respect and opportunities for responsibility on demonstrated merit rather than wealth or family name alone. | C8 / E5, E11 |
| P21 | Institutions that enable shared life | 16 | 16 | Support organized provision and shared rules when they make learning and common pursuits possible. | C1, C6 / E9, E12 |
| P22 | Proportionate responses to wrongdoing | 29 | 18 | Repair harm with an apology or proportionate sanction instead of escalating a dispute into ritual violence. | Not established / E3, E14 |
| P23 | Constitutional public freedom | 30 | 15 | Value political freedom alongside personal learning and community attachment. | Not established / E15 |
| P24 | Guidance toward independence | 26 | 12 | Help people become able to judge for themselves instead of keeping them permanently dependent on instructions. | C4, C9 / E4, E12 |
| P25 | Room for manageable mistakes | 27 | 11 | Accept some avoidable mistakes as a cost of people learning to choose for themselves. | C4 / E4 |
| P26 | Space outside constant assessment | 28 | 21 | Leave time for study and experience that is not organized around the next examination or ranking. | C4, C7, C9 / E1, E12 |
| P27 | Achievement is not immunity | 15 | 24 | Hold accomplished people accountable for misconduct unrelated to their skill. | C11 / E5, E14 |
| P28 | Material access to learning | 17 | 17 | Offer practical help so financial barriers do not alone prevent people from developing their abilities. | C8 / E9 |
| P29 | Durable friendship | 18 | 14 | Value lasting bonds built through shared experience, not just useful transactions. | C2, C6 / E2, E6 |
| P30 | Reasoned ethical judgment | 19 | 28 | Consider reasons and obligations when deciding what is right rather than rely only on a rehearsed answer. | C9 / E4, E14 |

Several candidates are narrower parts of broader values. They have different
questions, but are **not 30 statistically independent dimensions**. For example,
choosing a pursuit (P09), choosing a method (P16), and accepting obligations (P05)
are distinguishable, yet one thesis can involve all three. That is a reason to
shortlist them carefully rather than add 30 votes.

## Selected Shortlists

| Rank | Cambridge | Heidelberg | Weight | Cumulative |
| ---: | --- | --- | ---: | ---: |
| 1 | P01 Worthwhile common standards | P09 Self-directed development | 25.29% | 25.29% |
| 2 | P02 Earned distinction | P10 Several worthwhile ways to succeed | 15.96% | 41.25% |
| 3 | P03 Honourable means | P11 Value beyond external reward | 12.65% | 53.90% |
| 4 | P04 Care over volume | P12 Voluntary belonging | 10.89% | 64.79% |
| 5 | P05 Responsible freedom | P05 Responsible freedom | 9.79% | 74.58% |
| 6 | P06 Understanding over rehearsal | P13 Competence before responsibility | 9.01% | 83.59% |
| 7 | P07 Development beyond the winners | P14 Reform without losing valuable bonds | 8.43% | 92.02% |
| 8 | P08 Rivalry as fellowship | P15 Learning through different lives | 7.98% | 100.00% |

Rounded percentages may not total exactly 100%.

**Cambridge:** P01 and P02 preserve his distinctive preference for common
standards and earned recognition. P03-P06 keep honour, quality, responsibility,
and understanding visible. P07 prevents excellence from excusing neglect of
ordinary learners. P08 preserves the positive social role he gives friendly
rivalry. Standards, rewards, and fellowship are related but ask different
questions: what counts, who is recognized, and how people improve together.

**Heidelberg:** P09-P12 cover choice of pursuits, room for different goals,
value beyond rewards, and voluntary membership. P05 and P13 preserve obligations
and competence, avoiding a persona who rejects every constraint. P14-P15 add
reform and learning from different lives, so the profile is not only about
individual freedom. Choice (P09) and plural goals (P10) can overlap; mentioning
choice alone does not establish support for both.

Only P05 appears in both eight-item lists. **That is not a prediction of high
disagreement.** Both NPCs can accept principles outside their shortlist. The
different lists emphasize central priorities; they are not opposite belief sets.
Scores based on different lists will also need a common meaning before their
difference can be called tension.

### Six, Eight, or Ten?

| Size | Cambridge | Heidelberg | Assessment |
| --- | --- | --- | --- |
| 6 | P01-P06 in ranked order | P09, P10, P11, P12, P05, P13 | Leaner, but loses Cambridge's concern for willing learners and fellowship; loses Heidelberg's reform and broader experience. |
| 8 | Adds P07, P08 | Adds P14, P15 | Selected balance of distinctive priorities, limits, and breadth. |
| 10 | Adds P17, P13 | Adds P20, P07 | Adds invention and explicit competence for Cambridge; earned standing and help for learners for Heidelberg. Useful alternatives, but more overlap and more judgments per thesis. |

P13 overlaps Cambridge P01 when a common test establishes competence. P17 can
overlap P06 when invention demonstrates understanding. Heidelberg P20 separates
birth from earned standing, while P13 asks about ability needed for a role.
Use the ten-item lists only if broader thesis coverage justifies those extra
distinctions, not because ten scores look more precise.

### Tail Treatment

Tail candidates are not deleted from the source-backed profiles and are not
dismissed as false. Some refine selected principles:

- P16, P24, P25, P26 refine freedom, development, and its costs.
- P27 refines accountability and honourable means.
- P28 refines help for learners with a specific material barrier.
- P29 describes lasting bonds; P08 asks about rivalry's role in creating them.
- P30 focuses on ethical judgment rather than understanding subject matter.

Others, such as constitutional freedom (P23), are valuable but narrower in topic
and historical support. P22 has strong Heidelberg evidence about disputes but is
not central enough for every node to be checked against it.

**A shortlist is not a replacement for the persona's limits.** In particular,
a low weight must not imply that cheating or dangerous incompetence becomes
acceptable when several other values are satisfied. Live stance judgment remains
separate and unchanged. The offline score is not a replacement for it, and must
not silently become a pruning rule.

## Weight Experiment

For a retained list of length k:

```text
discount(rank) = 1 / log2(rank + 1)
weight(rank) = discount(rank) / sum(discount(1)..discount(k))
```

Retained principles are ranked again from 1 to k, preserving their selected order.
Do not keep their old gaps in the 30-item ranking or normalize over discarded
principles. The calculator also supports a nonconsecutive ordered selection
through its small `rank_weights` function.

These are rank-discount weights, inspired by the discount in DCG. They are not
DCG relevance scores and do not prove a preference strength. At eight items,
the top three hold 53.90% of the mass. That concentration is a design choice to
inspect, not an independently established property of either persona.

Run from the **repository root**, with Python 3 and no services or dependencies:

```bash
python3 scripts/study_npc_principles.py
python3 scripts/study_npc_principles.py --size 6
python3 scripts/study_npc_principles.py --size 10
python3 scripts/study_npc_principles.py --size 30 --npc heidelberg
python3 -m unittest discover -s gateway_service/tests -p test_npc_principles.py
```

The report includes exact weights, cumulative weights, original thesis text,
existing reference labels, principle-level interpretations, coverage, and
experimental alignment scores. It only reads
local files and prints a report. There is no model-call flag and no report is
overwritten. The 30-item variant prints weights only; the worksheet examines
the 6-, 8-, and 10-item shortlists, not every tail principle.

## Coverage-Adjusted Alignment

Each selected principle has one of three readings:

- **Supports:** the thesis takes a position agreeing with this principle.
- **Opposes:** the thesis takes a position against this principle.
- **Not addressed:** the thesis takes no position on it. Omitted readings mean
  the same thing. Merely mentioning a value does not count as supporting it.

Let S be counted supporting weight and O counted opposing weight:

```text
coverage = S + O
conditional alignment = S / (S + O)
coverage-adjusted alignment = 0.5 + coverage * (conditional alignment - 0.5)
                           = 0.5 + (S - O) / 2
```

Both alignments are **unset when coverage is zero**. This is an undecided case
with no score-based reason to prune, not opposition and not a fabricated 0.5.
By contrast, equally weighted support and opposition gives a real score of 0.5
with nonzero coverage. The report keeps those cases distinct.

The conditional alignment answers: "How much of the addressed weight agrees?"
The adjusted alignment answers: "How far does the addressed evidence move the
score toward support or opposition across this shortlist?" Unaddressed values
add no opposition; they only limit how extreme the adjusted score can become.
The 0.5 centre is a design baseline, not a claim that missing values agree halfway.

| Example | S | O | Coverage | Conditional | Adjusted |
| --- | ---: | ---: | ---: | ---: | ---: |
| One supported principle with weight 0.20 | 0.20 | 0 | 20% | 1.00 | 0.60 |
| One opposed principle with weight 0.20 | 0 | 0.20 | 20% | 0.00 | 0.40 |
| Support and opposition | 0.30 | 0.10 | 40% | 0.75 | 0.60 |
| No position | 0 | 0 | 0% | Unset | Unset |
| Equal, fully addressed support and opposition | 0.50 | 0.50 | 100% | 0.50 | 0.50 |

A single supported principle in the selected eight can no longer produce an
adjusted score of 1.0. Supporting every independently addressed principle at full
coverage still can. The raw conditional score can be 1.0 and is kept for
inspection, not presented as complete profile agreement.

Coverage measures **counted principle weight**, not confidence, factual truth,
the quality of a thesis, or accuracy against the persona. The adjustment is a
simple experimental choice without another tuning parameter. It softens narrow
opposition as well as narrow support; an explicit violation can still matter
more to the NPC's live stance than its modest adjusted score suggests.

### Excluding Duplicate Readings

The offline reference worksheet includes exact excerpts for inspecting its
interpretations. Live and trial ratings use a map from each principle ID to
`1` (supports), `0` (not addressed), or `-1` (opposes), without quotes or evidence
references. All eight IDs are required. A sentence can promote
voluntary membership and different life goals, for example. Both count when they
express distinct values, even if their evidence uses the same sentence.

Redundancy is instead recorded explicitly for each case and NPC, with principle
IDs and a short reason. Within such a group, only the **highest-weight retained
principle** counts. Other readings remain visible as excluded overlaps, not as
unaddressed or opposed principles. There is no automatic semantic classifier.

For example, C15's licensing-test clause supports both P01 and P13. Cambridge's
ten-item variant counts P01 only. Its separate clause about better preparation
supports P07 and counts separately. Coverage uses only the counted weights.
If a group member is outside a smaller shortlist, it cannot suppress the remaining
member. Separate quotes can also be marked redundant if they repeat the same idea.

The offline worksheet validates its reference excerpts separately. Live and trial
responses must rate each of the eight expected principles exactly once, using
supports, opposes, or not_addressed. An entirely unaddressed annotation remains
unscored. The overall NPC stance retains its own quote check. The scorer rejects
redundancy groups without a reason, unknown or unaddressed members, repeated IDs,
overlapping groups, and opposite positions within a redundancy group. It never
silently drops an objection as a duplicate of support. Distinct principles can
legitimately have opposite readings of a shared quote when no redundancy is
claimed. Equal weights use principle ID as a stable tie-break; the rank-discount
shortlists have no ties.

These checks validate structure, not meaning. An exact quote can still be
misread, and separate excerpts can repeat the same point. The worksheet records
redundancy groups explicitly; the trial asks the evaluator to supply them.
Repeating a position never earns multiple votes for the same principle.

## Existing Thesis Check

The six cases below are linked to their original datasets by ID. Their text and
approved labels are loaded directly, never copied or relabeled. They are known
examples for design analysis, **not an unseen test or measured accuracy result**.

The per-principle readings are this study's interpretations. A missing reading
means the claim does not take a position on that principle, not that it opposes
it. A merely descriptive mention does not count as endorsement.

| Case | Situation | Relevant selected principles | Finding |
| --- | --- | --- | --- |
| Cambridge C15 | Relevant licensing test plus better preparation; approved Cambridge support | Cambridge P01/P07 support; Heidelberg P13 support | A good, narrow claim leaves most principles untouched. Cambridge's tenth principle P13 would overlap P01 here. |
| Cambridge C18 | Excellent results used to excuse secret rule-breaking; approved Cambridge oppose | Cambridge P03 opposes; Heidelberg P05 opposes | One important objection can matter more than several unaddressed values. |
| Shared C03 | Useful common challenge limits time for chosen projects; Cambridge support, Heidelberg oppose | Cambridge P01 supports; Heidelberg P09 opposes | Priority differences can explain different judgments without claiming either NPC dislikes learning. |
| Heidelberg HE03 | Imagined leaderboard changes behaviour; approved Heidelberg undecided | No endorsed position for either shortlist | Description alone must not become approval or opposition. |
| Heidelberg H05 | Deep learning without higher pay; approved Heidelberg support | Cambridge P06 supports; Heidelberg P11 supports | One directly relevant value can be enough for support. |
| Cambridge C05 | Fewer carefully checked designs; approved Cambridge support | Cambridge P04 supports; no explicit position on Heidelberg's selected eight | Casual language works. An unaddressed shortlist can reflect limited coverage, not a negative worldview judgment. |

Only shared C03 has approved labels for both NPCs. The report marks the other
NPC as **not labeled** rather than inventing a reference verdict.

## Prepared Boundary Cases

Six synthetic fixtures cover mixed priorities, different coverage, and duplicate
readings. Their annotations test scoring mechanics; they do not have validated
overall stance labels and are not an independent evaluation dataset.

| Case | Boundary | Result with eight principles |
| --- | --- | --- |
| SB01 | Keep a fair prize by dropping help for willing beginners | Cambridge has both support and opposition: 0.538. Heidelberg's eight do not cover these values; his score is unset. |
| SB02 | Choose interesting projects even at the cost of accepted commitments | Heidelberg has both support and opposition: 0.578. The positive score does not settle the objection to broken commitments. |
| SB03 | Choose projects and honour commitments | Both readings contain only support, yet Cambridge scores 0.549 and Heidelberg 0.675. The gap is coverage, not opposition. |
| SB04 | Useful tests, fair recognition, and help for beginners alongside dishonest leadership | Cambridge scores 0.685 despite 12.65% opposed weight. Benefits can outweigh an important objection in the aggregate. |
| SB05 | Freely join a group that welcomes different goals | Heidelberg P12 and P10 both count despite one shared quote: voluntary membership and different goals are distinct values. |
| SB06 | Winning never excuses breaking agreed contest rules | Cambridge P03 and P05 repeat the same rule-following interpretation here. P03 counts; P05 is explicitly excluded. Heidelberg retains P05 because P03 is outside his shortlist. |

The report shows **supporting weight, opposing weight, coverage, conditional
alignment, and adjusted alignment** together. Mixed readings receive a note that
the aggregate cannot settle important objections. When both NPC readings contain
only support, the report explicitly says that any score gap is not opposition.
Exclusions include their annotation reason, so a reader can inspect the decision.

### Scoring Limits

1. **Absence is not opposition.** C05 supports P04, only 10.89% of Cambridge's
   selected weight. A binary support sum with a 0.5 cutoff would reject this
   support case. H05 presents the same problem for Heidelberg at 12.65%.
2. **Narrow claims need coverage.** Conditional alignment alone can reach 1.0
   for a single addressed principle. The coverage adjustment limits that effect.
3. **Averages can hide objections.** C18 isolates dishonest means; SB04 shows
   how several benefits can outweigh that objection numerically. Opposed weight
   remains visible, and pruning is separate from the score.
4. **Score gaps are not always disagreement.** Different shortlists, coverage,
   and double-counted concepts can produce gaps without opposed positions.

## Bounded Evaluator Trial

The separate [trial runner](../scripts/run_principle_trial.py) checks whether the
model can supply the annotations used by this calculation. It does not generate
new theses or change Grow. The shortlist stays at eight, and the formula and
live pruning remain unchanged.

The trial uses the six referenced and six prepared cases above for **24 sequential
NPC/case calls**, with no retries. It sends only the thesis, current NPC profile,
and selected principle definitions and limits. Reference annotations, reference
labels, case names, expected scores, and explanations never enter the prompt.
The model returns eight numeric ratings keyed by principle ID and any explicit
redundancy groups with short reasons. Individual ratings do not need separate
explanations. The shared runtime scorer calculates scores;
the model does not invent a score or pruning decision.

### Commands

Run from **gateway_service/** using its existing Poetry environment. Offline check:

```bash
poetry run python ../scripts/run_principle_trial.py
```

Expected output: 24 planned NPC/case calls validated, with **no model calls made**.

When ready to make the paid calls, keep the inference service running. From the
repository root, if it is stopped:

```bash
docker compose -f docker-compose.minimal.yaml -f docker-compose.research.yaml up -d inference_service
```

Then run from **gateway_service/**:

```bash
poetry run python ../scripts/run_principle_trial.py --run --output ../benchmarks/results/principle-trial-5.json
```

No gateway rebuild is needed. The local script uses the existing inference
service on port 8002, with the model/settings that service reports. Do not change
the service configuration mid-run. The trial requests structured JSON, up to
2048 output tokens per call, zero retries, and a 180-second timeout per request.
An alternate endpoint or finite positive timeout can be supplied with
`--inference-service-url` or `--timeout-seconds`.

Use a new filename for each run. The runner reserves the report before any
network request, refuses to overwrite an existing file, and saves after every
attempt. A technical error, malformed annotation, or timeout stops further calls.
Ctrl-C preserves completed results and the interrupted attempt; a client timeout
or cancellation cannot guarantee the remote provider stops processing immediately.

### Reading the Report

The report records input/profile snapshots, the study fingerprint, exact prompts,
response schema, starting runtime metadata, raw responses, explanations, parsed
annotations, reference differences, and scores. The summary includes:

- Agreement across all 192 possible principle readings, plus agreement on the
  reference's supported/opposed readings separately. This prevents numerous
  unaddressed matches from hiding errors on meaningful judgments.
- Confusion counts, missed addressed principles, additional activations, and
  direct support/opposition flips, both overall and for each NPC.
- Missed and extra redundant principle pairs. Quote wording and claim IDs are
  not compared for exact identity; equivalent evidence can be worded differently.
- Score-presence mismatches; each case also records an absolute score difference
  when both the reference and model have a score. Unset never becomes zero.
- Mean and maximum absolute score differences, with the number of comparable
  cases, and mean signed coverage difference. Positive coverage difference means
  more weight was counted than in the prepared reference, not necessarily an error.
- `npc_score_gaps`: absolute Cambridge/Heidelberg score gaps for each completed
  pair, compared with the prepared reference. An unscored NPC leaves the gap unset;
  missing or failed responses are not compared. This is a diagnostic for possible
  search use, not the production Tension formula. Different coverage can produce
  a gap even when neither NPC opposes the thesis.
- Median and maximum valid-call latency, plus time spent across all attempts.
  This measures a single-NPC trial request including transport, not production
  batch throughput, token generation alone, or total Grow time.

`VALID` means structurally valid, **not correct**. The console also prints the
position mismatch count. `completed=true` means all 24 responses were valid, not
that the trial passed a product quality bar. Errors and partial completion are
reported separately; agreement metrics use only valid responses.

The principle annotations are design fixtures, not independently validated
labels. Agreement measures consistency with those fixtures, not general accuracy.
Inspect reasons for mixed cases, neutral descriptions, and overlapping values.
The report does not make pruning decisions.

### Annotation Scope

The instructions require a position expressed in the thesis, without adding
motives or goals to make more principles apply. Clear paraphrases count;
matching exact principle vocabulary is not required. A description of harm is
not automatically support for, or opposition to, the practice. Separate stated
values can receive separate readings.

Version 2 retains version 1's cases, profiles, weights, schema, and call budget.
Compare score differences, coverage, and NPC gaps across runs. Additional readings
can be reasonable; a mismatch with a sparse fixture is not necessarily an error.
Search usefulness requires checking branch ordering, not just label agreement.

Offline regression tests from **gateway_service/**:

```bash
poetry run python -m unittest discover -s tests -p '*principle*.py'
```

## Search Integration

Weighted scores are intended for branch ranking, with pruning kept separate and
derived from each NPC's overall stance. Neither a score below 0.5 nor low coverage
is a pruning rule. Missing alignment must not become zero when comparing NPCs.

Before integration, compare branch ordering, stance decisions, and latency on
generated candidates. These twelve known fixtures are not an unseen accuracy test.
