"""Bounded cross-validation and export. Training dependencies stay out of serving images."""

import hashlib
import json
import subprocess
from pathlib import Path
from time import perf_counter

import numpy as np
import yaml
from psycopg.types.json import Jsonb
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, confusion_matrix, f1_score
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.naive_bayes import MultinomialNB
from sklearn.svm import LinearSVC
from sqlalchemy import text
from threadpoolctl import threadpool_limits

from .dataset import encode, load
from .db import connect
from .linear import LinearModel


def candidates():
    for n in (0.25, 1.0):
        yield "MultinomialNB", {"alpha": n}, MultinomialNB
        for weight in (None, "balanced"):
            for cls in (LogisticRegression, LinearSVC):
                yield (
                    cls.__name__,
                    {
                        "C": n,
                        "class_weight": weight,
                        "random_state": 42,
                        "max_iter": 500,
                    },
                    cls,
                )


def vectorizer():
    return TfidfVectorizer(ngram_range=(1, 2), min_df=2)


def fit(train, validation, task, seed):
    x = np.array([r["text"] for r in train])
    y = np.array([r["label"] for r in train])
    groups = [r["group"] for r in train]
    options = list(candidates())
    scores = [[] for _ in options]
    for a, b in StratifiedGroupKFold(n_splits=3, shuffle=True, random_state=seed).split(
        x, y, groups
    ):
        tf = vectorizer()
        features = tf.fit_transform(x[a])
        check = tf.transform(x[b])
        for i, (_, params, cls) in enumerate(options):
            candidate = cls(**params).fit(features, y[a])
            scores[i].append(
                float(f1_score(y[b], candidate.predict(check), average="macro"))
            )
    tf = vectorizer()
    features = tf.fit_transform(x)
    values = [r["text"] for r in validation]
    truth = np.array([r["label"] for r in validation])
    check = tf.transform(values)
    results = {}
    winners = {}
    for i, (name, params, cls) in enumerate(options):
        cv = float(np.mean(scores[i]))
        if name in results and results[name]["cv"] >= cv:
            continue
        model = cls(**params).fit(features, y)
        predictions = model.predict(check)
        labels = model.classes_.tolist()
        metrics = classification_report(
            truth, predictions, labels=labels, output_dict=True, zero_division=0
        )
        results[name] = {
            "cv": cv,
            "params": params,
            "folds": scores[i],
            "macro_f1": metrics["macro avg"]["f1-score"],
            "classes": metrics,
            "confusion": confusion_matrix(truth, predictions, labels=labels).tolist(),
        }
        winners[name] = model
    winner = max(results, key=lambda name: results[name]["macro_f1"])
    model = winners[winner]
    nb = isinstance(model, MultinomialNB)
    payload = {
        "format": "tfidf-v1",
        "task": task,
        "name": winner,
        "labels": model.classes_.tolist(),
        "features": tf.get_feature_names_out().tolist(),
        "idf": tf.idf_.tolist(),
        "weights": (model.feature_log_prob_ if nb else model.coef_).tolist(),
        "bias": (model.class_log_prior_ if nb else model.intercept_).tolist(),
    }
    raw = encode(payload)
    portable = LinearModel(raw, hashlib.sha256(raw).hexdigest(), task)
    ranks = [portable.rank(v) for v in values]
    labels = np.array([r[0] for r in ranks])
    if not np.array_equal(labels, model.predict(check)):
        raise ValueError("Export does not reproduce validation predictions")
    margins = np.array([r[1] if r[2] else -1 for r in ranks])
    frontier = []
    for minimum in np.unique(np.quantile(margins, np.arange(0, 0.51, 0.05))):
        mask = margins >= max(0, minimum)
        if mask.any():
            frontier.append(
                {
                    "threshold": float(max(0, minimum)),
                    "coverage": float(mask.mean()),
                    "error": float(np.mean(labels[mask] != truth[mask])),
                }
            )
    eligible = [point for point in frontier if point["coverage"] >= 0.9]
    selected = min(eligible or frontier, key=lambda v: (v["error"], -v["coverage"]))
    payload["threshold"] = selected["threshold"]
    return payload, {
        "candidates": results,
        "selected": winner,
        "abstention": selected,
        "frontier": frontier,
        "labels": payload["labels"],
        "validation_size": len(validation),
        "training_size": len(train),
    }


def save(settings, payload, metrics, config, manifest):
    task = payload["task"]
    body = encode(payload)
    checksum = hashlib.sha256(body).hexdigest()
    model_path = settings.artifact_dir / "models" / (checksum + ".json")
    model_path.parent.mkdir(parents=True, exist_ok=True)
    model_path.write_bytes(body)
    LinearModel(model_path.read_bytes(), checksum, task)
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    engine = connect(settings)
    with engine.begin() as conn:
        run = conn.scalar(
            text("""
            INSERT INTO runs(task,model_name,artifact_uri,checksum,dataset_hash,config_json,metrics_json,stage,commit_sha)
            VALUES(:task,:name,:uri,:digest,:dataset,:config,:metrics,'candidate',:commit) RETURNING id
        """),
            {
                "task": task,
                "name": payload["name"],
                "uri": model_path.name,
                "digest": checksum,
                "dataset": manifest["dataset_hash"],
                "config": Jsonb(config),
                "metrics": Jsonb(metrics),
                "commit": commit,
            },
        )
    engine.dispose()
    report = {
        **metrics,
        "run": str(run),
        "commit": commit,
        "dataset": manifest["dataset_hash"],
        "checksum": checksum,
    }
    Path("reports").mkdir(exist_ok=True)
    Path(f"reports/{task}-validation.json").write_text(
        json.dumps(report, indent=2) + "\n"
    )
    print(run, metrics["selected"], metrics["abstention"])


def train(settings, task, path):
    config = yaml.safe_load(Path(path).read_text())
    if config["task"] != task:
        raise ValueError("Wrong task configuration")
    rows, manifest = load(config["dataset"])
    start = perf_counter()
    with threadpool_limits(limits=1):
        payload, metrics = fit(
            [r for r in rows if r["split"] == "train"],
            [r for r in rows if r["split"] == "validation"],
            task,
            config["seed"],
        )
    metrics["seconds"] = perf_counter() - start
    save(settings, payload, metrics, config, manifest)
