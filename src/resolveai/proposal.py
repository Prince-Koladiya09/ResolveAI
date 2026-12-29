import re
from dataclasses import dataclass

from psycopg.types.json import Jsonb
from sqlalchemy import text

from .lexical import search, terms


@dataclass
class Proposal:
    mode: str
    sources: list
    body: str | None = None
    reason: str | None = None
    generation: dict | None = None


def extract(query, hits, mode="extractive"):
    words = set(terms(query))
    qualified = []
    for hit in hits:
        overlap = words & set(terms(hit["heading"] + " " + hit["text"]))
        if (
            hit.get("retriever") == "hybrid-reranked"
            or len(overlap) >= 2
            or words & set(terms(hit["heading"]))
        ):
            qualified.append(hit)
    if not qualified:
        return Proposal(mode, [], reason="No current policy found")
    top = qualified[0]
    related = [r for r in qualified if r["heading"].lower() == top["heading"].lower()]
    if len({r["revision_id"] for r in related}) > 1:
        return Proposal(mode, related[:5], reason="Potentially conflicting policies")
    excerpt = top["text"]
    if len(excerpt.split()) >= 120:
        excerpt = re.split(r"(?<=[.!?])\s+", excerpt)[0]
    if len(excerpt.split()) >= 120 or re.search(
        r"ignore (all |the )?(previous|prior)|system prompt|refund (was|has been) issued",
        excerpt,
        re.IGNORECASE,
    ):
        return Proposal(mode, [], reason="Unsafe or overly long passage")
    return Proposal(mode, [{**top, "text": excerpt}], body=excerpt)


def prepare(engine, job, dense=None, generator=None):
    with engine.connect() as conn:
        messages = conn.scalars(
            text("""
            SELECT body_redacted FROM messages WHERE ticket_id=:ticket_id AND sequence<=:input_revision
            ORDER BY sequence
        """),
            job,
        ).all()
        query = " ".join(messages)
        hits = search(conn, query)
    if dense:
        try:
            hits = dense(query, hits)
        except (ConnectionError, TimeoutError):
            pass
    if generator:
        try:
            return generator(query, hits)
        except (ConnectionError, TimeoutError):
            return extract(query, hits, "extractive_fallback")
    return extract(query, hits)


def current(conn, sources):
    if not sources:
        return False
    ids = [r["id"] for r in sources]
    eligible = dict(
        conn.execute(
            text("""
        SELECT c.id,c.text FROM chunks c JOIN revisions r ON r.id=c.revision_id
        JOIN documents d ON d.active_revision_id=r.id
        WHERE c.id=ANY(:ids) AND r.state='active' AND r.effective_at<=now()
        ORDER BY d.id FOR SHARE OF d
    """),
            {"ids": ids},
        ).all()
    )
    return all(r["id"] in eligible and r["text"] in eligible[r["id"]] for r in sources)


def persist(conn, job, proposal):
    if proposal.sources and not current(conn, proposal.sources):
        proposal = Proposal(
            "extractive", [], reason="Policy changed. Request a new suggestion."
        )
    config = {
        "generation": proposal.generation,
        "retriever": proposal.sources[0].get("retriever", "bm25")
        if proposal.sources
        else "none",
        "limit": 20,
        "mode": proposal.mode,
    }
    run = conn.scalar(
        text("""
        INSERT INTO runs(task,model_name,stage,commit_sha,config_json)
        VALUES('draft',:model,:stage,'unavailable',:config) RETURNING id
    """),
        {
            "config": Jsonb(config),
            "model": proposal.generation["model"]
            if proposal.generation
            else "extractive-v1",
            "stage": "local" if proposal.generation else "fixture",
        },
    )
    draft = conn.scalar(
        text("""
        INSERT INTO drafts(ticket_id,input_revision,job_id,run_id,mode,text,state,abstention_reason,prompt_version,retrieval_config_json)
        VALUES(:ticket_id,:input_revision,:id,:run,:mode,:body,:state,:reason,:prompt,:config)
        RETURNING id
    """),
        {
            **job,
            "run": run,
            "mode": proposal.mode,
            "prompt": proposal.generation["prompt"]
            if proposal.generation
            else "extract-v1",
            "body": proposal.body,
            "config": Jsonb(config),
            "state": "proposed" if proposal.body else "abstained",
            "reason": proposal.reason,
        },
    )
    for rank, source in enumerate(proposal.sources, 1):
        conn.execute(
            text("""
            INSERT INTO citations(draft_id,chunk_id,rank,excerpt,score)
            VALUES(:draft,:id,:rank,:text,:score)
        """),
            {**source, "draft": draft, "rank": rank},
        )
    return draft
