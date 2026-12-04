"""Review-text features built from ALL reviews of each business (see scripts/24_build_review_text.py).

Script 24 streams the whole Washington review dump and stores, per relevant business,
  * a bag of words over a fixed vocabulary of unigrams and bigrams (counts of every review summed),
  * review statistics and keyword hit counts (indoor/outdoor, age bands, seasons) summed over
    every review.
This module loads those files and exposes them to the models:

  ReviewTfidf   sklearn transformer: gmap_id -> L2-normalised sublinear TF-IDF row (zero row when the
                business has no review text), so it can sit next to the name/category TF-IDF in a
                ColumnTransformer.  The matrix is loaded once per process and is NOT pickled with
                the models.
  load_stats()  per-business DataFrame (n_reviews_text, n_words, hits_*).
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import scipy.sparse as sp
from sklearn.base import BaseEstimator, TransformerMixin

ROOT = Path(__file__).resolve().parents[1]
RELEVANT_DIR = ROOT / "data" / "processed" / "relevant"
BOW_NPZ = RELEVANT_DIR / "review_bow.npz"
VOCAB_JSON = RELEVANT_DIR / "review_vocab.json"
STATS_PARQUET = RELEVANT_DIR / "review_stats.parquet"

_CACHE: dict = {}


def available() -> bool:
    return BOW_NPZ.exists() and VOCAB_JSON.exists() and STATS_PARQUET.exists()


def _load() -> dict:
    if "tfidf" in _CACHE:
        return _CACHE
    z = np.load(BOW_NPZ, allow_pickle=False)
    counts = sp.csr_matrix(
        (z["data"].astype(np.float32), z["indices"].astype(np.int32), z["indptr"]), shape=tuple(z["shape"])
    )
    vocab = json.loads(VOCAB_JSON.read_text(encoding="utf-8"))
    idf = z["idf"].astype(np.float32)
    raw = counts.copy()
    # sublinear tf * idf, then L2 normalise each row
    counts.data = (np.log1p(counts.data) * idf[counts.indices]).astype(np.float32)
    norms = np.sqrt(np.asarray(counts.multiply(counts).sum(axis=1)).ravel())
    norms[norms == 0] = 1.0
    counts = sp.diags(1.0 / norms) @ counts
    ids = [str(g) for g in z["gmap_ids"]]
    _CACHE.update(tfidf=counts.tocsr(), raw=raw, vocab=vocab, index={g: i for i, g in enumerate(ids)}, ids=ids)
    return _CACHE


def term_counts(gids, terms: list[str]) -> np.ndarray:
    """(len(gids), len(terms)) raw counts, summed over all reviews, for terms that are in the vocabulary."""
    c = _load()
    pos = {t: i for i, t in enumerate(c["vocab"])}
    cols = [pos[t] for t in terms if t in pos]
    rows = np.array([c["index"].get(str(g), -1) for g in gids])
    out = np.zeros((len(rows), len(cols)), dtype=np.float32)
    ok = rows >= 0
    if cols and ok.any():
        out[ok] = c["raw"][rows[ok]][:, cols].toarray()
    return out


def vocabulary() -> list[str]:
    return list(_load()["vocab"])


def n_businesses_with_text() -> int:
    c = _load()["tfidf"]
    return int((np.diff(c.indptr) > 0).sum())


def has_text(gmap_id: str) -> bool:
    c = _load()
    i = c["index"].get(gmap_id)
    return i is not None and c["tfidf"].indptr[i + 1] > c["tfidf"].indptr[i]


class ReviewTfidf(BaseEstimator, TransformerMixin):
    """gmap_id column -> sparse review TF-IDF (rows of businesses without reviews are all zero)."""

    def __init__(self, scale: float = 1.0):
        self.scale = scale

    def fit(self, X, y=None):
        return self

    def transform(self, X):
        c = _load()
        gids = np.asarray(X).ravel()
        rows = np.array([c["index"].get(str(g), -1) for g in gids], dtype=np.int64)
        m = c["tfidf"]
        ok = rows >= 0
        picked = m[np.where(ok, rows, 0)]
        mask = sp.diags(ok.astype(np.float32))
        res = (mask @ picked).tocsr()
        return res * self.scale if self.scale != 1.0 else res

    def get_feature_names_out(self, input_features=None):
        return np.array(["rev:" + t for t in _load()["vocab"]])


def load_stats() -> pd.DataFrame:
    """Per-business review statistics ({} semantics: empty frame when script 24 has not run)."""
    if not STATS_PARQUET.exists():
        return pd.DataFrame(columns=["gmap_id"]).set_index("gmap_id")
    return pd.read_parquet(STATS_PARQUET).set_index("gmap_id")
