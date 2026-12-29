"""Group exact templates, related records and near duplicates before splitting."""

import random
import re
from collections import Counter, defaultdict
from hashlib import sha256


def signature(value):
    value = re.sub(r"\{\{[^}]+\}\}|\b\w*\d\w*\b|\[[a-z]+\]", " slot ", value.casefold())
    value = re.sub(r"\b(please|hello|hi|hey|thanks|kindly)\b", " ", value)
    return " ".join(re.findall(r"\w+", value))


def group(rows):
    parent = list(range(len(rows)))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def union(i, j):
        a, b = root(i), root(j)
        parent[max(a, b)] = min(a, b)

    keys = {}
    features = {}
    for i, row in enumerate(rows):
        key = signature(row["text"])
        if not key:
            raise ValueError("Empty normalized template")
        if key not in keys:
            features[i] = {key[j : j + 4] for j in range(len(key) - 3)} or {key}
        union(i, keys.setdefault(key, i))
        for field in ("conversation", "template"):
            if row.get(field):
                union(i, keys.setdefault((field, row[field]), i))
    counts = Counter(t for fs in features.values() for t in fs)
    index = defaultdict(list)
    for i, fs in features.items():
        # Prefix filtering. At Jaccard >= .85 both ordered prefixes intersect.
        prefix = sorted(fs, key=lambda t: (counts[t], t))[: len(fs) * 15 // 100 + 1]
        candidates = set()
        for token in prefix:
            candidates.update(index[token])
            index[token].append(i)
        for j in candidates:
            other = features[j]
            if min(len(fs), len(other)) * 100 < 85 * max(len(fs), len(other)):
                continue
            if 100 * len(fs & other) >= 85 * len(fs | other):
                union(i, j)
    for i, row in enumerate(rows):
        row["group"] = sha256(rows[root(i)]["id"].encode()).hexdigest()[:24]


def split(rows, seed):
    groups = defaultdict(list)
    for row in rows:
        groups[row["group"]].append(row)
    labels = Counter(row["label"] for row in rows)
    targets = {"train": 0.7, "validation": 0.15, "test": 0.15}
    totals = {name: Counter() for name in targets}
    order = list(groups.values())
    random.Random(seed).shuffle(order)
    for members in sorted(order, key=len, reverse=True):
        counts = Counter(row["label"] for row in members)

        def cost(name, counts=counts):
            return sum(
                n * (2 * totals[name][label] + n) / (labels[label] * targets[name])
                for label, n in counts.items()
            )

        chosen = min(targets, key=cost)
        totals[chosen].update(counts)
        for row in members:
            row["split"] = chosen
    validate(rows, set(labels))
    return totals


def validate(rows, labels):
    groups = {}
    ids = set()
    seen = defaultdict(set)
    for row in rows:
        if (
            row["id"] in ids
            or groups.setdefault(row["group"], row["split"]) != row["split"]
        ):
            raise ValueError("Duplicate ID or group leakage")
        ids.add(row["id"])
        seen[row["split"]].add(row["label"])
    if set(seen) != {"train", "validation", "test"} or any(
        s != labels for s in seen.values()
    ):
        raise ValueError("Missing required split or class")
