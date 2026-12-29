from uuid import uuid4

from psycopg.types.json import Jsonb
from sqlalchemy import text

from .chunking import checksum, chunks


def stage(conn, slug, title, body):
    document = conn.scalar(
        text("""
        INSERT INTO documents(slug,title) VALUES(:slug,:title)
        ON CONFLICT(slug) DO NOTHING RETURNING id
    """),
        {"slug": slug, "title": title},
    )
    if document is None:
        existing = conn.execute(
            text("SELECT id,title FROM documents WHERE slug=:slug FOR UPDATE"),
            {"slug": slug},
        ).one()
        if existing.title != title:
            raise ValueError("Document title differs")
        document = existing.id
    return conn.scalar(
        text("""
        INSERT INTO revisions(document_id,number,checksum,state,text_redacted)
        SELECT :document,coalesce(max(number),0)+1,:checksum,'staged',:body
        FROM revisions WHERE document_id=:document RETURNING id
    """),
        {"document": document, "checksum": checksum(body), "body": body},
    )


def enqueue_index(conn, rid):
    return conn.scalar(
        text("""
        INSERT INTO jobs(kind,revision_id,dedupe_key)
        VALUES('index',:rid,:key) RETURNING id
    """),
        {"rid": rid, "key": str(uuid4())},
    )


def verify(conn, row):
    expected = list(chunks(row.text_redacted))
    saved = (
        conn.execute(
            text("""
        SELECT ordinal,heading,start_offset,end_offset,text FROM chunks WHERE revision_id=:rid ORDER BY ordinal
    """),
            {"rid": row.id},
        )
        .mappings()
        .all()
    )
    if not expected or expected != saved or checksum(row.text_redacted) != row.checksum:
        raise ValueError("Invalid policy index")
    return {
        "count": len(saved),
        "checksum": row.checksum,
        "format": "word-punctuation-v1",
    }


def index(conn, rid):
    row = (
        conn.execute(
            text("SELECT * FROM revisions WHERE id=:rid FOR UPDATE"), {"rid": rid}
        )
        .mappings()
        .one()
    )
    if row.state in ("active", "retired"):
        verify(conn, row)
        return rid
    parts = [{"rid": rid, **p} for p in chunks(row.text_redacted)]
    if not parts:
        raise ValueError("Empty policy")
    conn.execute(
        text("""
        INSERT INTO chunks(revision_id,ordinal,heading,start_offset,end_offset,text)
        VALUES(:rid,:ordinal,:heading,:start_offset,:end_offset,:text)
        ON CONFLICT(revision_id,ordinal) DO NOTHING
    """),
        parts,
    )
    manifest = verify(conn, row)
    conn.execute(
        text(
            "UPDATE revisions SET index_manifest=:manifest,state='indexed' WHERE id=:rid"
        ),
        {"manifest": Jsonb(manifest), "rid": rid},
    )
    return rid


def publish(conn, rid, activate=True):
    doc = (
        conn.execute(
            text("""
        SELECT d.* FROM documents d JOIN revisions r ON r.document_id=d.id
        WHERE r.id=:rid FOR UPDATE OF d
    """),
            {"rid": rid},
        )
        .mappings()
        .one()
    )
    row = (
        conn.execute(
            text("SELECT * FROM revisions WHERE id=:rid FOR UPDATE"), {"rid": rid}
        )
        .mappings()
        .one()
    )
    if activate:
        if row.state != "indexed" or row.index_manifest != verify(conn, row):
            raise ValueError("Invalid staged index")
    elif doc.active_revision_id != rid:
        raise ValueError("Not current")
    if doc.active_revision_id:
        conn.execute(
            text("UPDATE revisions SET state='retired',retired_at=now() WHERE id=:id"),
            {"id": doc.active_revision_id},
        )
    conn.execute(
        text("UPDATE documents SET active_revision_id=:rid WHERE id=:id"),
        {"id": doc.id, "rid": rid if activate else None},
    )
    if activate:
        conn.execute(
            text(
                "UPDATE revisions SET state='active',effective_at=now() WHERE id=:rid"
            ),
            {"rid": rid},
        )
