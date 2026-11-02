"""Calculate offline principle rankings and coverage-adjusted alignment."""

import argparse
import json
import math
from pathlib import Path
import re


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CATALOGUE = ROOT / "benchmarks" / "npc_principles.json"
NPCS = ("cambridge", "heidelberg")
READINGS = {"supports", "opposes", "not_addressed"}


def rank_weights(ordered_ids):
    """Re-rank the retained items, then normalize over those items only."""
    if not ordered_ids or any(not isinstance(item, str) or not item.strip()
                              for item in ordered_ids):
        raise ValueError("Provide a nonempty list of principle IDs.")
    if len(set(ordered_ids)) != len(ordered_ids):
        raise ValueError("Principle IDs must be unique.")
    discounts = [1 / math.log2(rank + 1) for rank in range(1, len(ordered_ids) + 1)]
    total = math.fsum(discounts)
    return dict(zip(ordered_ids, (value / total for value in discounts)))


def score_principles(weights, readings, claims, thesis, redundancies=()):
    """Calculate weighted alignment, excluding explicitly redundant readings."""
    if (not weights or any(type(weight) not in (int, float) or not math.isfinite(weight)
                           or weight <= 0 for weight in weights.values())
            or not math.isclose(math.fsum(weights.values()), 1, rel_tol=0, abs_tol=1e-12)):
        raise ValueError("Principle weights must be positive, finite, and sum to one.")
    if not set(readings) <= set(weights):
        raise ValueError("Readings must refer to retained principles.")
    spans = []
    for claim_id, quote in claims.items():
        if (not isinstance(claim_id, str) or not claim_id.strip()
                or not isinstance(quote, str) or not quote.strip()
                or thesis.count(quote) != 1):
            raise ValueError("Each claim needs a nonempty ID and a unique exact thesis excerpt.")
        start = thesis.index(quote)
        end = start + len(quote)
        if any(start < other_end and end > other_start for other_start, other_end in spans):
            raise ValueError("Claim excerpts overlap; reuse a claim ID or separate the assertions.")
        spans.append((start, end))

    addressed = set()
    for identifier, reading in readings.items():
        if not isinstance(reading, dict) or reading.get("position") not in READINGS:
            raise ValueError("Each reading needs a supported position value.")
        if reading["position"] == "not_addressed":
            if set(reading) != {"position"}:
                raise ValueError("Not-addressed readings must not attach a scored claim.")
            continue
        if set(reading) != {"position", "claim"} or reading["claim"] not in claims:
            raise ValueError("Support and opposition need an exact claim reference.")
        addressed.add(identifier)

    grouped_ids = set()
    excluded = []
    for group in redundancies:
        if (not isinstance(group, dict) or set(group) != {"principles", "reason"}
                or not isinstance(group["reason"], str) or not group["reason"].strip()):
            raise ValueError("A redundancy group needs principles and an explanation.")
        identifiers = group["principles"]
        if (not isinstance(identifiers, list) or len(identifiers) < 2
                or any(not isinstance(identifier, str) for identifier in identifiers)
                or len(set(identifiers)) != len(identifiers)
                or not set(identifiers) <= addressed):
            raise ValueError("Redundancy groups need distinct, addressed principle IDs.")
        if grouped_ids.intersection(identifiers):
            raise ValueError("A principle cannot belong to multiple redundancy groups.")
        grouped_ids.update(identifiers)
        if len({readings[identifier]["position"] for identifier in identifiers}) != 1:
            raise ValueError("Redundant readings cannot have conflicting positions.")
        # Only explicitly redundant readings compete for one vote, regardless of quote sharing.
        winner = min(identifiers, key=lambda identifier: (-weights[identifier], identifier))
        excluded.extend(identifier for identifier in identifiers if identifier != winner)
    counted = sorted(addressed - set(excluded))
    support = math.fsum(weights[identifier] for identifier in counted
                        if readings[identifier]["position"] == "supports")
    opposition = math.fsum(weights[identifier] for identifier in counted
                           if readings[identifier]["position"] == "opposes")
    coverage = min(1.0, support + opposition)
    conditional = support / (support + opposition) if coverage else None
    alignment = 0.5 + coverage * (conditional - 0.5) if coverage else None
    return {
        "supported_weight": support,
        "opposed_weight": opposition,
        "coverage": coverage,
        "conditional_alignment": conditional,
        "alignment_score": alignment,
        "counted_principles": sorted(counted),
        "excluded_overlaps": sorted(excluded),
        "not_addressed": sorted(identifier for identifier in weights
                                if identifier not in readings
                                or readings[identifier]["position"] == "not_addressed"),
    }


def resolve_case(item):
    """Load a fixture or resolve thesis text and labels from its source dataset."""
    if "candidate_thesis" in item:
        if "dataset" in item or not isinstance(item["candidate_thesis"], str) or not item["candidate_thesis"].strip():
            raise ValueError("Prepared boundary cases need thesis text, without a reference dataset.")
        return item["candidate_thesis"], {}
    filename = item["dataset"]
    if Path(filename).name != filename or not filename.endswith(".json"):
        raise ValueError("Worksheet datasets must be JSON filenames under benchmarks/.")
    dataset = json.loads((ROOT / "benchmarks" / filename).read_text())
    if not dataset.get("approved_on"):
        raise ValueError(f"Worksheet dataset is not approved: {filename}")
    matches = [case for case in dataset["cases"] if case["case_id"] == item["case_id"]]
    if len(matches) != 1:
        raise ValueError(f"Expected one reference case: {filename}:{item['case_id']}")
    case = matches[0]
    if "expected_stances" in case:
        labels = case["expected_stances"]
    else:
        labels = {case["agent_id"]: case["expected_stance"]}
    return case["candidate_thesis"], labels


def score_case(data, item, npc, size):
    """Project annotations onto the shortlist without carrying excluded tail weights."""
    retained = data["rankings"][npc][:size]
    readings = {key: value for key, value in item["readings"][npc].items() if key in retained}
    groups = []
    for group in item.get("redundancies", {}).get(npc, []):
        identifiers = [identifier for identifier in group["principles"] if identifier in retained]
        if len(identifiers) > 1:
            groups.append({"principles": identifiers, "reason": group["reason"]})
    thesis, _ = resolve_case(item)
    return score_principles(rank_weights(retained), readings, item["claims"], thesis, groups)


def validate_catalogue(data):
    principles = data["principles"]
    ids = [principle["id"] for principle in principles]
    if len(ids) != 30 or set(ids) != {f"P{index:02d}" for index in range(1, 31)}:
        raise ValueError("Expected exactly 30 unique IDs, P01 through P30.")
    if len({principle["name"] for principle in principles}) != 30:
        raise ValueError("Principle names must be unique.")
    if set(data["rankings"]) != set(NPCS) or set(data["evidence_documents"]) != set(NPCS):
        raise ValueError("Both NPCs need rankings and evidence documents.")
    if type(data["recommended_size"]) is not int or data["recommended_size"] not in (6, 8, 10):
        raise ValueError("Recommended shortlist size must be 6, 8, or 10.")
    evidence_ids = {}
    for npc in NPCS:
        ranking = data["rankings"][npc]
        if len(ranking) != 30 or set(ranking) != set(ids):
            raise ValueError(f"{npc}: ranking must contain each principle exactly once.")
        evidence = (ROOT / data["evidence_documents"][npc]).read_text()
        evidence_ids[npc] = set(re.findall(r"^\| ([CE]\d+) \|", evidence, re.MULTILINE))
    for principle in principles:
        for key in ("name", "preference", "limit", "basis"):
            if not isinstance(principle[key], str) or not principle[key].strip():
                raise ValueError(f"{principle['id']}: {key} must have text.")
        if set(principle["evidence"]) != set(NPCS):
            raise ValueError(f"{principle['id']}: evidence must distinguish both NPCs.")
        if not any(principle["evidence"].values()):
            raise ValueError(f"{principle['id']}: at least one source basis is needed.")
        for npc in NPCS:
            references = principle["evidence"][npc]
            if len(references) != len(set(references)) or not set(references) <= evidence_ids[npc]:
                raise ValueError(f"{principle['id']}: invalid {npc} evidence references.")
    seen = set()
    required_kinds = {"clear support", "clear opposition", "meaningful trade-off",
                      "neutral description", "narrowly relevant claim", "casual everyday claim"}
    if len(data["worksheet"]) != 6 or {item["kind"] for item in data["worksheet"]} != required_kinds:
        raise ValueError("Worksheet must contain the six distinct study situations.")
    boundary_cases = data["boundary_cases"]
    if len(boundary_cases) != 6 or {item["case_id"] for item in boundary_cases} != {f"SB{i:02d}" for i in range(1, 7)}:
        raise ValueError("Expected six prepared boundary cases, SB01 through SB06.")
    for item in data["worksheet"] + boundary_cases:
        if item in boundary_cases and "candidate_thesis" not in item:
            raise ValueError("Boundary cases need their own thesis, not a reference label.")
        if item in data["worksheet"] and "candidate_thesis" in item:
            raise ValueError("Existing cases must keep their original dataset references.")
        if not item["kind"].strip():
            raise ValueError("Each case needs a description of its boundary.")
        reference = (item.get("dataset"), item["case_id"])
        if reference in seen:
            raise ValueError("Worksheet references must be distinct.")
        seen.add(reference)
        thesis, _ = resolve_case(item)
        if not item["reason"].strip() or set(item["readings"]) != set(NPCS):
            raise ValueError("Each worksheet case needs a reason and both NPC readings.")
        if not set(item.get("redundancies", {})) <= set(NPCS):
            raise ValueError("Redundancy annotations must name a known NPC.")
        for npc in NPCS:
            readings = item["readings"][npc]
            score_principles(rank_weights(data["rankings"][npc]), readings, item["claims"], thesis,
                             item.get("redundancies", {}).get(npc, []))


def load_catalogue(path=DEFAULT_CATALOGUE):
    data = json.loads(path.read_text())
    validate_catalogue(data)
    return data


def render_report(data, size=8, npcs=NPCS):
    if type(size) is not int or size not in (6, 8, 10, 30):
        raise ValueError("Choose 6, 8, 10, or 30 principles.")
    if not npcs or not set(npcs) <= set(NPCS):
        raise ValueError("Choose Cambridge, Heidelberg, or both.")
    principles = {item["id"]: item for item in data["principles"]}
    lines = ["# NPC Principle Weighting Study", "",
             "Offline design study. No model calls or pruning decisions.", "",
             "Weights = (1 / log2(rank + 1)) / sum of retained rank discounts.",
             "Ranks start at 1 again after selection. Low importance is not opposition.", ""]
    for npc in npcs:
        retained = data["rankings"][npc][:size]
        weights = rank_weights(retained)
        lines += [f"## {npc.title()}: {size} Principles", "",
                  "| Rank | ID | Principle | Weight | Cumulative |",
                  "| ---: | --- | --- | ---: | ---: |"]
        cumulative = 0
        for rank, (identifier, weight) in enumerate(weights.items(), 1):
            cumulative += weight
            lines.append(f"| {rank} | {identifier} | {principles[identifier]['name']} | "
                         f"{weight:.2%} | {cumulative:.2%} |")
        lines += ["", "Rounded percentages may not add to exactly 100%.", ""]
    if size == 30:
        lines += ["The thesis worksheet covers the 6-, 8-, and 10-item shortlists only.",
                  "It does not classify every tail principle.", ""]
        return "\n".join(lines)
    lines += ["## Thesis Checks", "",
              "Principle readings are design fixtures, not independently validated labels.",
              "Unlisted retained principles are not addressed. No overall stance is inferred.",
              "Conditional alignment = support / (support + opposition).",
              "Coverage-adjusted alignment = 0.5 + coverage * (conditional alignment - 0.5).",
              "Coverage counts nonredundant principle weight; it is not confidence or thesis quality.",
              "Shared quotes can support distinct readings. Only annotated redundancies are excluded.",
              "No addressed position means no score: undecided, with no basis for pruning.", ""]
    for item in data["worksheet"] + data["boundary_cases"]:
        thesis, labels = resolve_case(item)
        source = (f"Reference: benchmarks/{item['dataset']}" if "dataset" in item else
                  "Synthetic scoring fixture; overall stance labels unavailable.")
        lines += [f"### {item['case_id']}: {item['kind']}", "", thesis, "",
                  source, ""]
        scores = {}
        for npc in npcs:
            readings = item["readings"][npc]
            score = score_case(data, item, npc, size)
            scores[npc] = score
            addressed = [f"{identifier} {readings[identifier]['position']}"
                         for identifier in score["counted_principles"]]
            conditional = score["conditional_alignment"]
            alignment = score["alignment_score"]
            lines += [f"- {npc.title()} reference label: {labels.get(npc, 'not labeled')}. "
                      f"Readings: {', '.join(addressed) or 'none'}. "
                      f"Not addressed: {len(score['not_addressed'])}/{size}. "
                      f"Overlaps excluded: {', '.join(score['excluded_overlaps']) or 'none'}.",
                      f"  Supporting weight: {score['supported_weight']:.2%}; "
                      f"opposing weight: {score['opposed_weight']:.2%}.",
                      f"  Conditional alignment: {f'{conditional:.3f}' if conditional is not None else 'unset'}; "
                      f"coverage: {score['coverage']:.2%}; "
                      f"coverage-adjusted alignment: {f'{alignment:.3f}' if alignment is not None else 'unset'}."]
            if score["supported_weight"] and score["opposed_weight"]:
                lines.append("  Mixed readings: the aggregate does not resolve important objections.")
            for group in item.get("redundancies", {}).get(npc, []):
                excluded = sorted(set(group["principles"]) & set(score["excluded_overlaps"]))
                if excluded:
                    lines.append(f"  Excluded {', '.join(excluded)}: {group['reason']}")
        if len(scores) == 2 and all(s["supported_weight"] > 0 and s["opposed_weight"] == 0 for s in scores.values()):
            lines += ["", "Both readings contain only support. Any score gap reflects weights/coverage, not opposition."]
        lines += ["", item["reason"], ""]
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--size", type=int, choices=(6, 8, 10, 30))
    parser.add_argument("--npc", choices=(*NPCS, "both"), default="both")
    args = parser.parse_args(argv)
    data = load_catalogue()
    npcs = NPCS if args.npc == "both" else (args.npc,)
    print(render_report(data, args.size or data["recommended_size"], npcs))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
