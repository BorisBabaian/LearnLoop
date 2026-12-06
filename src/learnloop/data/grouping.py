"""Label-blind connected components across student and whole-text equality."""

from collections import defaultdict
from itertools import combinations
import re

from learnloop.data.prepared import sha256

GROUPING_VERSION = "student-fulltext-whitespace-components-v1"


def text_group(text: str) -> str:
    # Whitespace only: no lowercasing, stemming, punctuation removal or phrase matching.
    return sha256(re.sub(r"\s+", " ", text).strip().encode("utf-8"))


def connected_groups(rows: list[dict], source_hash: str) -> dict[str, str]:
    parent = {r["row_ref"]: r["row_ref"] for r in rows}
    if len(parent) != len(rows):
        raise ValueError("Duplicate graph row_ref.")

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        a, b = find(a), find(b)
        parent[max(a, b)] = min(a, b)

    students, texts = {}, {}
    for row in sorted(rows, key=lambda r: r["row_ref"]):
        n, ref = row["normalized"], row["row_ref"]
        student = n["student_id"]
        if student.strip():
            if student in students:
                union(ref, students[student])
            students[student] = ref
        if n["text"].strip():
            key = text_group(n["text"])
            if key in texts:
                union(ref, texts[key])
            texts[key] = ref
    components = defaultdict(list)
    for ref in sorted(parent):
        components[find(ref)].append(ref)
    result = {}
    for refs in components.values():
        group_id = "g-" + sha256((source_hash + "\n" + "\n".join(refs)).encode())
        result.update(dict.fromkeys(refs, group_id))
    return result


def assert_disjoint(parts: dict[str, list[dict]]) -> None:
    """Hard guard independent of trusting component IDs alone."""
    fields = ("submission_id", "student_id", "text_hash", "text_group", "group_id")
    for name, rows in parts.items():
        ids = [r["submission_id"] for r in rows]
        if len(ids) != len(set(ids)):
            raise ValueError(f"Repeated submission_id within {name}.")
        if any(not r.get(field) for r in rows for field in fields):
            raise ValueError(f"Missing leakage key in {name}.")
    for a, b in combinations(parts, 2):
        for field in fields:
            if {r[field] for r in parts[a]} & {r[field] for r in parts[b]}:
                raise ValueError(f"Leakage between {a} and {b}: {field}")
