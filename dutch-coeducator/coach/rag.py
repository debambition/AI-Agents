"""Reference-aware curriculum retrieval using local BM25 text search."""

from collections import Counter
from dataclasses import dataclass
import hashlib
import math
from pathlib import Path
import re

REFERENCE = re.compile(r"\b(?:A1|A2|B1|B2)-(?:SYL-(?:M|S|H)\d+(?:-\d+)?|BANK-(?:SEC|H)\d+|S\d{3}|DLG\d+|(?:EX|ANS)-[A-D](?:-\d+)?)\b", re.I)
ANCHOR = re.compile(r'<a id="([^"]+)"></a>')


class CoachError(RuntimeError):
    pass


@dataclass
class Chunk:
    reference: str
    filename: str
    title: str
    text: str
    answer: bool
    level: str


def load_chunks(root):
    chunks = []
    for level in ("A1", "A2", "B1", "B2"):
        for suffix in ("SYLLABUS", "SENTENCE-BANK"):
            filename = f"DUTCH-{level}-{suffix}.md"
            path = root / "curriculum" / filename
            if not path.is_file():
                raise CoachError(f"Missing curriculum document: {filename}")
            text = path.read_text(encoding="utf-8")
            matches = list(ANCHOR.finditer(text))
            title = filename
            answer = False
            for i, match in enumerate(matches):
                body = text[match.end():matches[i + 1].start() if i + 1 < len(matches) else len(text)].strip()
                reference = match[1].upper()
                if reference.endswith("REFERENCES"):
                    continue
                heading = re.search(r"^(#{1,3}) (.+)", body, re.M)
                if heading:
                    title = heading[2]
                    if len(heading[1]) <= 2:
                        answer = "answer key" in title.lower()
                protected = answer or "-ANS-" in reference
                body = re.sub(r"\*\*Reference:\*\* `[^`]+`", "", body).strip()
                if not body:
                    continue
                # Bound long modules without losing their stable reference IDs.
                for start in range(0, len(body), 2400):
                    chunks.append(Chunk(reference, filename, title, body[start:start + 2400], protected, level))
    if not chunks:
        raise CoachError("No reference-indexed curriculum content was found.")
    return chunks


def fingerprint(root):
    digest = hashlib.sha256()
    for level in ("A1", "A2", "B1", "B2"):
        for suffix in ("SYLLABUS", "SENTENCE-BANK"):
            path = root / "curriculum" / f"DUTCH-{level}-{suffix}.md"
            digest.update(path.name.encode())
            digest.update(path.read_bytes())
    return digest.hexdigest()


class Index:
    def __init__(self, root):
        self.chunks = load_chunks(Path(root))
        self.searchable = [chunk for chunk in self.chunks if not chunk.answer]
        self.terms = [Counter(re.findall(r"[^\W_]+", f"{chunk.title}\n{chunk.text}".casefold()))
                      for chunk in self.searchable]
        self.lengths = [sum(terms.values()) for terms in self.terms]
        self.average_length = sum(self.lengths) / len(self.lengths) if self.lengths else 1
        self.document_frequency = Counter(term for terms in self.terms for term in terms)

    def retrieve(self, query, level=None, limit=6):
        refs = list(dict.fromkeys(ref.upper() for ref in REFERENCE.findall(query)))
        allow_answers = bool(re.search(r"\b(?:show|give|reveal)\b.{0,30}\b(?:answers?|solutions?)\b|\banswer key\b|-ANS-", query, re.I))
        if refs:
            found = []
            for reference in refs:
                matches = [chunk for chunk in self.chunks if chunk.reference == reference]
                if not matches:
                    raise CoachError(f"Unknown curriculum reference: {reference}")
                if any(chunk.answer for chunk in matches) and not allow_answers:
                    raise CoachError("Answer material is hidden until explicitly requested.")
                found.extend(matches)
            if len(refs) == 2 and re.search(r"\b(?:through|to)\b", query, re.I):
                first, last = refs
                if (re.fullmatch(r"(A1|A2|B1|B2)-S\d{3}", first)
                        and re.fullmatch(r"(A1|A2|B1|B2)-S\d{3}", last)
                        and last[:3] == first[:3]):
                    low, high = int(first[-3:]), int(last[-3:])
                    if high < low or high - low > 30:
                        raise CoachError("Use an ascending sentence range of at most 31 examples.")
                    found = []
                    for number in range(low, high + 1):
                        ref = f"{first[:4]}{number:03d}"
                        match = [chunk for chunk in self.chunks if chunk.reference == ref]
                        if not match:
                            raise CoachError(f"Missing sentence in requested range: {ref}")
                        found.extend(match)
            if sum(len(chunk.text) for chunk in found) > 18000:
                raise CoachError("The reference request is too large; choose fewer sections.")
            return found
        query_terms = set(re.findall(r"[^\W_]+", query.casefold()))
        ranked = []
        count = len(self.searchable)
        for chunk, terms, length in zip(self.searchable, self.terms, self.lengths):
            if level and chunk.level != level:
                continue
            score = 0
            for term in query_terms & terms.keys():
                frequency = self.document_frequency[term]
                weight = math.log(1 + (count - frequency + 0.5) / (frequency + 0.5))
                score += weight * terms[term] * 2.5 / (terms[term] + 1.5 * (0.25 + 0.75 * length / self.average_length))
            if score > 0:
                ranked.append((score, chunk))
        return [chunk for _, chunk in sorted(ranked, key=lambda row: row[0], reverse=True)[:limit]]
