import re
from typing import Iterable, List

from scripts.schemas import CandidatePart


def is_catalog_query(query: str) -> bool:
    """Return whether the query contains a recognizable catalog/part signal."""
    text = query.lower()
    return bool(
        re.search(r"\b(bolt|fastener|bearing|o[- ]?ring|oring|seal|washer|nut|screw)\b", text)
        or re.search(r"\bm\s*\d+(?:\.\d+)?\b", text)
        or re.search(r"\b62\d{2}\b", text)
        or re.search(r"\b(?:ss\s*)?(?:304|316)\b", text)
        or re.search(r"\b(?:nbr|fkm|viton|nitrile)\b", text)
    )


def _required_values(query: str) -> set[str]:
    values = set(re.findall(r"\bm\s*\d+(?:\.\d+)?\b", query))
    values.update(re.findall(r"\b62\d{2}\b", query))
    values.update(re.findall(r"\b\d+\.\d+\b", query))
    values.update(re.findall(r"\b\d+(?:\.\d+)?\s*(?:mm|cm)\b", query))
    values.update(re.findall(r"\b(\d+(?:\.\d+)?)\s*(?:×|x)\s*\d", query))
    values.update(re.findall(r"(?:×|x)\s*(\d+(?:\.\d+)?)\b", query))
    normalized = set()
    for value in values:
        compact = re.sub(r"\s+", "", value)
        if re.search(r"(?:mm|cm)$", compact):
            compact = re.sub(r"(?:mm|cm)$", "", compact)
        normalized.add(compact)
    return normalized


def candidate_conflicts(query: str, description: str, part_type: str = "") -> List[str]:
    """List explicit, recognizable query specs that a catalog candidate violates."""
    q = query.lower()
    d = description.lower()
    conflicts: List[str] = []

    requested_type = None
    for name, pattern in (
        ("bolt", r"\bbolts?\b"),
        ("bearing", r"\bbearings?\b"),
        ("o-ring", r"\bo[- ]?rings?\b|\borings?\b"),
        ("washer", r"\bwashers?\b"),
        ("nut", r"\bnuts?\b"),
        ("screw", r"\bscrews?\b"),
    ):
        if re.search(pattern, q):
            requested_type = name
            break
    if requested_type == "o-ring":
        if "o-ring" not in d and "oring" not in d and part_type.lower() != "o-ring":
            conflicts.append("part type: O-ring")
    elif requested_type and requested_type not in d and requested_type != part_type.lower():
        conflicts.append(f"part type: {requested_type}")

    # Preserve exact technical identifiers and dimensions. Ignore part codes so
    # their digits cannot accidentally satisfy a requested size.
    searchable_description = re.sub(r"\bmp-\d+\b", "", d)
    for value in _required_values(q):
        compact = value.replace("×", "")
        pattern = re.escape(compact)
        value_pattern = rf"(?:\bm\s*{pattern}\b|(?<![a-z0-9]){pattern}(?![a-z0-9]))"
        if not re.search(value_pattern, searchable_description):
            conflicts.append(f"dimension or identifier: {value}")

    exact_materials = (
        ("stainless steel 304", "stainless steel 304"),
        ("stainless steel 316", "stainless steel 316"),
        ("carbon steel", "carbon steel"),
        ("nbr", "nbr"),
        ("fkm", "fkm"),
    )
    for requested, candidate_value in exact_materials:
        if requested in q and candidate_value not in d:
            conflicts.append(f"material: {requested}")
    if "stainless steel" in q and "stainless steel" not in d:
        conflicts.append("material: stainless steel")

    if "fully threaded" in q and "fully threaded" not in d:
        conflicts.append("thread type: fully threaded")
    if "partially threaded" in q and "partially threaded" not in d:
        conflicts.append("thread type: partially threaded")

    for phrase, candidate_phrase, label in (
        ("zinc", "zinc", "zinc finish"),
        ("black oxide", "black oxide", "black oxide finish"),
        ("2rs", "2rs", "2RS seal"),
        ("zz", "zz", "ZZ shield"),
    ):
        if re.search(rf"\b{phrase}\b", q) and candidate_phrase not in d:
            conflicts.append(label)

    if re.search(r"\brubber[- ]sealed\b|\brubber seals?\b", q) and not (
        "rubber sealed" in d or "2rs" in d
    ):
        conflicts.append("seal type: rubber sealed")
    if re.search(r"\bmetal[- ]shield(?:ed)?\b", q) and not (
        "metal shield" in d or "zz" in d
    ):
        conflicts.append("seal type: metal shielded")

    shore_values = re.findall(r"\b(\d+)\s*shore(?:\s*a)?\b", q)
    for value in shore_values:
        if not re.search(rf"\b{re.escape(value)}\s*shore(?:\s*a)?\b", d):
            conflicts.append(f"hardness: {value} Shore A")

    return conflicts


def compatible_candidates(query: str, candidates: Iterable[CandidatePart]) -> List[CandidatePart]:
    return [
        candidate
        for candidate in candidates
        if not candidate_conflicts(query, candidate.description, candidate.part_type)
    ]


def infer_missing_specifications(query: str, candidates: List[CandidatePart]) -> List[str]:
    """Infer only distinguishing attributes that vary among compatible candidates."""
    if len(candidates) < 2:
        return []
    q = query.lower()
    descriptions = [candidate.description.lower() for candidate in candidates]
    missing: List[str] = []

    grade_values = set()
    for description in descriptions:
        match = re.search(r"stainless steel (304|316)|grade (8\.8|10\.9)", description)
        if match:
            grade_values.add(match.group(0))
    if len(grade_values) > 1 and not re.search(r"\b(304|316|8\.8|10\.9)\b", q):
        missing.append(f"Material grade ({', '.join(sorted(grade_values))})")

    threads = set()
    for description in descriptions:
        if "fully threaded" in description:
            threads.add("fully threaded")
        elif "partially threaded" in description:
            threads.add("partially threaded")
    if len(threads) > 1 and not re.search(r"thread", q):
        missing.append(f"Thread type ({' or '.join(sorted(threads))})")

    hardness = set()
    for description in descriptions:
        match = re.search(r"\b\d+\s*shore(?:\s*a)?\b", description)
        if match:
            hardness.add(match.group(0))
    if len(hardness) > 1 and "shore" not in q and "hardness" not in q:
        missing.append(f"Hardness ({' or '.join(sorted(hardness))})")

    seals = set()
    for description in descriptions:
        if "2rs" in description:
            seals.add("2RS rubber seal")
        elif re.search(r"\bzz\b", description):
            seals.add("ZZ metal shield")
        elif "open type" in description:
            seals.add("open type")
    if len(seals) > 1 and not re.search(r"\b(2rs|zz|open|sealed|shield)\b", q):
        missing.append(f"Bearing seal ({', '.join(sorted(seals))})")

    materials = set()
    for description in descriptions:
        if "stainless steel" in description:
            materials.add("stainless steel")
        elif "carbon steel" in description:
            materials.add("carbon steel")
        elif "nbr" in description:
            materials.add("NBR")
        elif "fkm" in description:
            materials.add("FKM")
    if len(materials) > 1:
        specified = any(
            value in q
            for value in ("stainless steel", "304", "316", "carbon steel", "nbr", "fkm")
        )
        if not specified:
            missing.append(f"Material ({', '.join(sorted(materials))})")

    return missing
