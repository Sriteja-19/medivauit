"""Request-local keyword and sparse character vector search on permitted pages."""

import math
import re
import unicodedata
from collections import Counter

RANKER = "bm25-trigram-v1"
WINDOW = 480
OVERLAP = 100


def tokens(value):
    return re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", value).casefold())


def vector(term):
    padded = "^" + term + "$"
    counts = Counter(padded[i : i + 3] for i in range(len(term)))
    norm = math.sqrt(sum(v * v for v in counts.values()))
    return {k: v / norm for k, v in counts.items()}


def chunks(page):
    text = page["text"]
    start = 0
    ordinal = 0
    while start < len(text):
        end = min(start + WINDOW, len(text))
        if end < len(text):
            boundary = text.rfind(" ", start + WINDOW // 2, end)
            if boundary != -1:
                end = boundary
        excerpt = text[start:end]
        # Ignore token fragments at window edges, especially numeric identifiers.
        left = start
        right = end
        if start and text[start - 1].isalnum():
            while left < right and text[left].isalnum():
                left += 1
        if end < len(text) and text[end].isalnum():
            while right > left and text[right - 1].isalnum():
                right -= 1
        terms = Counter(tokens(text[left:right]))
        if terms:
            yield (
                {k: v for k, v in page.items() if k != "text"}
                | {"ordinal": ordinal, "start": start, "end": end, "excerpt": excerpt},
                terms,
            )
        if end == len(text):
            break
        start = end - OVERLAP
        ordinal += 1


def similarity(term, query_vector, word):
    # Identifiers and numbers must match exactly.
    if not word.isalpha() or len(word) < 4 or abs(len(word) - len(term)) > 2:
        return 0
    other = vector(word)
    return sum(v * other.get(k, 0) for k, v in query_vector.items())


def rank(query, pages, mode="hybrid"):
    terms = list(dict.fromkeys(tokens(query)))
    if not terms:
        return []
    corpus = [entry for page in pages for entry in chunks(page)]
    if not corpus:
        return []
    average = sum(counts.total() for _, counts in corpus) / len(corpus)
    weights = {}
    for term in terms:
        df = sum(term in counts for _, counts in corpus)
        weights[term] = math.log(1 + (len(corpus) - df + 0.5) / (df + 0.5))
    possible = {word for _, counts in corpus for word in counts}
    matches = {}
    for term in terms:
        matches[term] = {term: 1.0}
        if mode != "keyword" and term.isalpha() and len(term) >= 5:
            embedding = vector(term)
            for word in possible:
                score = similarity(term, embedding, word)
                if score >= 0.50:
                    matches[term][word] = min(score, 1.0)

    best = {}
    for item, counts in corpus:
        lexical = 0.0
        fuzzy = 0.0
        exact = True
        for term in terms:
            freq = counts[term]
            if freq:
                saturation = (
                    freq * 2.2 / (freq + 1.2 * (0.25 + 0.75 * counts.total() / average))
                )
                lexical += weights[term] * saturation
                fuzzy += 1.0
            else:
                exact = False
                closest = max((matches[term].get(word, 0) for word in counts), default=0)
                if not closest:
                    break
                fuzzy += closest
        else:
            key = (item["version_id"], item["page"])
            keyword = lexical / sum(weights.values())
            cosine = fuzzy / len(terms)
            score = {
                "keyword": keyword,
                "vector": cosine,
                "hybrid": 0.6 * keyword + 0.4 * cosine,
            }[mode]
            if key not in best or score > best[key][0]:
                best[key] = (score, item | {"match": "exact" if exact else "approximate"})
    return [v[1] for v in sorted(best.values(), key=lambda v: -v[0])[:10]]
