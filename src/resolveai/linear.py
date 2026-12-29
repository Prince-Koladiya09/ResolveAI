"""Portable JSON inference for word unigram/bigram TF-IDF classifiers."""

import itertools
import json
import math
import re
from collections import Counter
from hashlib import sha256

LABELS = {
    "intent": {"account", "billing", "delivery", "other", "refund", "technical"},
    "sentiment": {"positive", "negative", "neutral"},
}


class LinearModel:
    def __init__(self, raw, digest, task):
        if sha256(raw).hexdigest() != digest:
            raise ValueError("Model digest mismatch")
        p = json.loads(raw)
        labels = p["labels"]
        if (
            p["task"] != task
            or labels != sorted(LABELS[task])
            or p["format"] != "tfidf-v1"
        ):
            raise ValueError("Model label or format mismatch")
        self.p = p
        self.vocabulary = {word: i for i, word in enumerate(p["features"])}
        if len(p["bias"]) != len(labels) or len(p["weights"]) != len(labels):
            raise ValueError("Invalid model shape")
        for row in [p["idf"], *p["weights"]]:
            if len(row) != len(self.vocabulary) or not all(
                math.isfinite(n) for n in row
            ):
                raise ValueError("Invalid feature shape or value")

    def rank(self, value):
        tokens = re.findall(r"(?u)\b\w\w+\b", value.lower())
        features = tokens + [a + " " + b for a, b in itertools.pairwise(tokens)]
        counts = Counter(self.vocabulary[t] for t in features if t in self.vocabulary)
        vector = {i: n * self.p["idf"][i] for i, n in counts.items()}
        norm = math.sqrt(sum(n * n for n in vector.values())) or 1
        scores = [
            b + sum(weights[i] * n / norm for i, n in vector.items())
            for weights, b in zip(self.p["weights"], self.p["bias"], strict=True)
        ]
        order = sorted(range(len(scores)), key=scores.__getitem__, reverse=True)
        return (
            self.p["labels"][order[0]],
            scores[order[0]] - scores[order[1]],
            bool(vector),
        )

    def predict(self, value):
        label, gap, known = self.rank(value)
        if not known or gap < self.p["threshold"]:
            return "unknown", [
                "Human review required. Insufficient feature coverage or score separation."
            ]
        return label, ["TF-IDF word and phrase match. Scores are uncalibrated."]
