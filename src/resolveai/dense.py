from functools import lru_cache
from uuid import UUID

import httpx
from sqlalchemy import text

from .fusion import fuse, rerank
from .networks import PINS, Network


def active(conn):
    return {
        r.id: dict(r)
        for r in conn.execute(
            text("""
        SELECT c.id,c.heading,c.text,c.revision_id,r.number,d.title,d.slug FROM documents d
        JOIN revisions r ON d.active_revision_id=r.id JOIN chunks c ON c.revision_id=r.id
        WHERE r.state='active' AND r.effective_at<=now() ORDER BY c.id
    """)
        ).mappings()
    }


class Vectors:
    def __init__(self, url, root, collection=None):
        self.client = httpx.Client(base_url=url, timeout=5, trust_env=False)
        self.collection = collection or "policy_" + PINS["encoder"][1][:12]
        self.path = "/collections/" + self.collection
        self.encoder = Network(root, "encoder")
        self.ranker = Network(root, "reranker")
        self.indexed = None

    def sync(self, rows):
        ids = frozenset(rows)
        if ids == self.indexed:
            return
        status = self.client.get(self.path)
        if status.status_code == 404:
            result = self.client.put(
                self.path, json={"vectors": {"size": 384, "distance": "Cosine"}}
            )
            if result.status_code != 409:
                result.raise_for_status()
        else:
            status.raise_for_status()
        for i in range(0, len(rows), 32):
            batch = list(rows.values())[i : i + 32]
            points = [
                {
                    "id": str(r["id"]),
                    "vector": self.encoder.embed(r["heading"] + " " + r["text"]),
                    "payload": {"revision": str(r["revision_id"])},
                }
                for r in batch
            ]
            self.client.put(
                self.path + "/points?wait=true", json={"points": points}
            ).raise_for_status()
        self.indexed = ids

    def query(self, query, rows):
        if not rows:
            return []
        self.sync(rows)
        response = self.client.post(
            self.path + "/points/query",
            json={
                "query": self.encoder.embed(query),
                "limit": 20,
                "filter": {"must": [{"has_id": [str(key) for key in rows]}]},
            },
        )
        if response.status_code == 404:
            self.indexed = None
        hits = response.raise_for_status().json()["result"]["points"]
        return [
            {**rows[UUID(h["id"])], "score": h["score"]}
            for h in hits
            if UUID(h["id"]) in rows
        ]

    def drop_test_collection(self):
        if not self.collection.startswith("test_"):
            raise ValueError("Disposable collections only")
        self.client.delete(self.path).raise_for_status()
        self.client.close()


@lru_cache(maxsize=1)
def networks(url, root):
    return Vectors(url, root)


def retrieve(engine, settings, query, lexical):
    try:
        with engine.connect() as conn:
            rows = active(conn)
        vectors = networks(settings.qdrant_url, settings.artifact_dir)
        dense = vectors.query(query, rows)
        ranked = rerank(
            query, fuse([h for h in lexical if h["id"] in rows], dense), vectors.ranker
        )
        with engine.connect() as conn:
            eligible = active(conn)
        return [
            {**h, "retriever": "hybrid-reranked"}
            for h in ranked
            if h["id"] in eligible and h["score"] >= settings.rerank_minimum
        ][:5]
    except (OSError, ValueError, httpx.HTTPError, ImportError) as exc:
        raise ConnectionError("Dense retrieval unavailable") from exc
