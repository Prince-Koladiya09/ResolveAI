import re
from hashlib import sha256

from .redact import redact

WORDS = re.compile(r"\w+|[^\w\s]", re.UNICODE)
HEADINGS = re.compile(r"^#{1,6}[ \t]+(.+)$", re.MULTILINE)


def checksum(value):
    return sha256(value.encode()).hexdigest()


def normalize(raw):
    if len(raw) > 2 * 1024 * 1024:
        raise OverflowError
    decoded = raw.decode("utf-8-sig")
    if any(ord(c) < 32 and c not in "\n\r\t" for c in decoded):
        raise ValueError("binary input")
    result = "\n".join(redact(line) for line in decoded.splitlines()).strip()
    if not result or not any(c.isalpha() for c in result):
        raise ValueError("missing policy text")
    return result


def chunks(value):
    sections = list(HEADINGS.finditer(value))
    offsets = [0] + [m.end() for m in sections]
    ends = [m.start() for m in sections] + [len(value)]
    headings = ["Overview"] + [m[1] for m in sections]
    ordinal = 0
    for heading, start, end in zip(headings, offsets, ends, strict=True):
        tokens = list(WORDS.finditer(value, start, end))
        i = 0
        while i < len(tokens):
            j = min(i + 350, len(tokens))
            if j < len(tokens):
                for boundary in range(j, i + 250, -1):
                    if (
                        "\n\n"
                        in value[tokens[boundary - 1].end() : tokens[boundary].start()]
                    ):
                        j = boundary
                        break
            a, b = tokens[i].start(), tokens[j - 1].end()
            yield {
                "ordinal": ordinal,
                "heading": heading,
                "start_offset": a,
                "end_offset": b,
                "text": value[a:b],
            }
            ordinal += 1
            if j == len(tokens):
                break
            i = j - 50
