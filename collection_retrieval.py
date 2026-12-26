import math
import re
import unicodedata
from collections import Counter, defaultdict


def words(text):
    return re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", text).casefold())


def passage(record):
    return f"ID: {record['id']}\nНаслов: {record['title']}\nТекст: {record['text']}\n\n"


def evidence_hit(ids, reference):
    if not reference["evidence_sets"]:
        return None
    return any(set(group) <= set(ids) for group in reference["evidence_sets"])


def build_index(evidence):
    postings = defaultdict(list)
    lengths = {}
    for record in evidence:
        terms = words(record["title"] + " " + record["text"])
        lengths[record["id"]] = len(terms)
        for word, frequency in Counter(terms).items():
            postings[word].append((record["id"], frequency))
    return postings, lengths, sum(lengths.values()) / len(lengths)


def rank_evidence(claim, postings, lengths, average):
    scores = Counter()
    for term in sorted(set(words(claim))):
        matches = postings.get(term, [])
        idf = math.log(1 + (len(lengths) - len(matches) + 0.5) / (len(matches) + 0.5))
        for record_id, frequency in matches:
            length = lengths[record_id]
            scores[record_id] += idf * 2.2 * frequency / (frequency + 1.2 * (0.25 + 0.75 * length / average))
    return sorted(scores, key=lambda record_id: (-scores[record_id], record_id))
