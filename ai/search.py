"""Semantic search over a small set of texts.

With an API key : real embeddings + cosine similarity.
Without a key   : TF-IDF vectors (word matching) + a synonym list.
The in-memory list of vectors plays the role of a vector database.
"""
import re

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from . import llm

# Only used offline: helps word matching understand a few everyday phrases.
SYNONYMS = {
    "measure": "measuring instrument dimensions caliper",
    "protect": "protective safety gloves",
    "hands": "hand gloves",
    "move water": "pump water transfer",
    "stop flow": "valve shut off isolating",
    "misaligned": "misalignment self aligning",
    "rust": "corrosion resistant stainless",
    "send back": "return returns",
    "refund": "return returns",
    "guarantee": "warranty",
    "shipping": "delivery",
    "pay": "payment",
}
_cache = {}


def expand(query):
    q = query.lower()
    return q + " " + " ".join(extra for key, extra in SYNONYMS.items() if key in q)


def rank(query, texts, top_k=3):
    """Return [(index, score), ...] of the texts closest in meaning to the query."""
    scores = _embedding_scores(query, texts)
    if scores is None:
        scores, minimum = _tfidf_scores(query, texts), 0.05
    else:
        minimum = 0.0
    order = np.argsort(scores)[::-1][:top_k]
    return [(int(i), round(float(scores[i]), 3)) for i in order if scores[i] > minimum]


def _tfidf_scores(query, texts):
    vectorizer = TfidfVectorizer(stop_words="english", token_pattern=r"(?u)\b\w+\b")
    clean = [re.sub(r"s\b", "", t.lower()) for t in texts]  # crude plural removal
    matrix = vectorizer.fit_transform(clean)
    return cosine_similarity(vectorizer.transform([re.sub(r"s\b", "", expand(query))]), matrix)[0]


def _embedding_scores(query, texts):
    if not llm.enabled():
        return None
    key = (llm.embed_model(), tuple(texts))
    if key not in _cache:
        vectors = llm.embed(list(texts))
        if vectors is None:
            return None
        _cache[key] = vectors
    query_vector = llm.embed([query])
    if query_vector is None:
        return None
    return cosine_similarity(query_vector, _cache[key])[0]
