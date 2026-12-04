"""Review-text features from ALL reviews of every relevant business.

Streams the full Washington review dump (about 16.5M reviews) twice:

  pass 1  fits a vocabulary of the most frequent unigrams + bigrams on a sample of the reviews that
          belong to relevant businesses (stop words removed, terms in more than 50% of reviews dropped);
  pass 2  turns EVERY text review of every relevant business into term counts and sums them per
          business, and sums the review-keyword hits of scripts/label_rules.py (indoor/outdoor, age
          bands, seasons) over every review.

No review is dropped or truncated (reviews shorter than --min-chars are ignored as noise). Instead of
keeping review text, the output keeps per-business counts, which is small enough to share:

  data/processed/relevant/review_bow.npz         sparse counts (businesses x vocabulary), idf, gmap_ids
  data/processed/relevant/review_vocab.json      vocabulary
  data/processed/relevant/review_stats.parquet   gmap_id, n_reviews_text, n_words, hits_<signal>...

scripts/18 and 21 read these through scripts/review_features.py (ReviewTfidf).

Usage:
  python scripts/24_build_review_text.py
  python scripts/24_build_review_text.py --vocab-size 8000 --sample-every 6
"""
from __future__ import annotations

import argparse
import gzip
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import scipy.sparse as sp
from sklearn.feature_extraction.text import CountVectorizer

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from label_rules import REVIEW_PATTERNS  # noqa: E402
from relevant_filter import BUSINESS_NAMES, RELEVANT_DIR, business_path  # noqa: E402

RAW_REVIEWS = ROOT / "data" / "raw" / "google_local" / "review-Washington.json.gz"
BOW_NPZ = RELEVANT_DIR / "review_bow.npz"
VOCAB_JSON = RELEVANT_DIR / "review_vocab.json"
STATS_PARQUET = RELEVANT_DIR / "review_stats.parquet"
OLD_DIGEST = RELEVANT_DIR / "review_text.parquet"  # replaced by the three files above

CHUNK = 60_000


def relevant_ids() -> list[str]:
    ids: set[str] = set()
    for name in BUSINESS_NAMES:
        with gzip.open(business_path(name, True), "rt", encoding="utf-8") as f:
            for line in f:
                ids.add(json.loads(line)["gmap_id"])
    return sorted(ids)


def stream_reviews(index: dict[str, int], min_chars: int, label: str):
    """Yield (business_row, text) for every text review of a relevant business."""
    t0 = time.time()
    n = 0
    with gzip.open(RAW_REVIEWS, "rt", encoding="utf-8") as f:
        for line in f:
            n += 1
            if n % 4_000_000 == 0:
                print(f"  [{label}] scanned {n:,} reviews ({time.time() - t0:.0f}s)")
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                continue
            row = index.get(r.get("gmap_id"))
            if row is None:
                continue
            t = " ".join((r.get("text") or "").split())
            if len(t) >= min_chars:
                yield row, t
    print(f"  [{label}] done: {n:,} reviews in {time.time() - t0:.0f}s")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--vocab-size", type=int, default=6000)
    ap.add_argument("--sample-every", type=int, default=8, help="pass 1 uses every N-th review")
    ap.add_argument("--min-chars", type=int, default=25, help="ignore reviews shorter than this")
    a = ap.parse_args()

    if not RAW_REVIEWS.exists():
        raise SystemExit(f"Missing {RAW_REVIEWS} (the raw Google Local review dump is not stored in git)")
    ids = relevant_ids()
    index = {g: i for i, g in enumerate(ids)}
    print(f"relevant businesses: {len(ids):,}")

    # ---- pass 1: vocabulary ----------------------------------------------------------------
    sample: list[str] = []
    k = 0
    for _, t in stream_reviews(index, a.min_chars, "vocab"):
        k += 1
        if k % a.sample_every == 0:
            sample.append(t)
    print(f"text reviews of relevant businesses: {k:,}; vocabulary sample: {len(sample):,}")
    cv = CountVectorizer(
        ngram_range=(1, 2), stop_words="english", max_features=a.vocab_size, min_df=20, max_df=0.5,
        dtype=np.int32,
    )
    cv.fit(sample)
    del sample
    vocab = cv.get_feature_names_out().tolist()
    print(f"vocabulary: {len(vocab):,} terms, e.g. {vocab[:5]} … {vocab[-3:]}")

    # ---- pass 2: per-business counts over ALL reviews ----------------------------------------
    n_biz, n_voc = len(ids), len(vocab)
    acc = sp.csr_matrix((n_biz, n_voc), dtype=np.int64)
    sig_names = list(REVIEW_PATTERNS)
    hits = np.zeros((n_biz, len(sig_names)), dtype=np.int64)
    n_rev = np.zeros(n_biz, dtype=np.int64)
    n_words = np.zeros(n_biz, dtype=np.int64)
    buf_rows: list[int] = []
    buf_txt: list[str] = []

    def flush() -> None:
        nonlocal acc
        if not buf_txt:
            return
        X = cv.transform(buf_txt)
        rows = np.asarray(buf_rows)
        G = sp.csr_matrix((np.ones(len(rows), dtype=np.int64), (rows, np.arange(len(rows)))),
                          shape=(n_biz, len(rows)))
        acc = acc + (G @ X.astype(np.int64))
        buf_rows.clear()
        buf_txt.clear()

    n_done = 0
    for row, t in stream_reviews(index, a.min_chars, "counts"):
        n_rev[row] += 1
        n_words[row] += t.count(" ") + 1
        low = t.lower()
        for j, p in enumerate(REVIEW_PATTERNS.values()):
            c = len(p.findall(low))
            if c:
                hits[row, j] += c
        buf_rows.append(row)
        buf_txt.append(t)
        n_done += 1
        if len(buf_txt) >= CHUNK:
            flush()
    flush()
    print(f"counted {n_done:,} reviews")

    # ---- save ------------------------------------------------------------------------------
    acc.data = np.minimum(acc.data, 65535)
    acc.eliminate_zeros()
    acc = acc.tocsr()
    df = np.asarray((acc > 0).sum(axis=0)).ravel()
    n_with = int((n_rev > 0).sum())
    idf = (np.log((1 + n_with) / (1 + df)) + 1.0).astype(np.float32)
    RELEVANT_DIR.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        BOW_NPZ,
        data=acc.data.astype(np.uint16),
        indices=acc.indices.astype(np.uint16 if n_voc < 65536 else np.int32),
        indptr=acc.indptr.astype(np.int64),
        shape=np.array(acc.shape, dtype=np.int64),
        idf=idf,
        gmap_ids=np.array(ids),
    )
    VOCAB_JSON.write_text(json.dumps(vocab), encoding="utf-8")
    stats = pd.DataFrame({"gmap_id": ids, "n_reviews_text": n_rev, "n_words": n_words})
    for j, name in enumerate(sig_names):
        stats[f"hits_{name}"] = hits[:, j]
    stats.to_parquet(STATS_PARQUET, index=False, compression="zstd")
    if OLD_DIGEST.exists():
        OLD_DIGEST.unlink()
    print(
        f"{n_with:,}/{n_biz:,} businesses have review text ({int(n_rev.sum()):,} reviews, "
        f"{int(n_words.sum()):,} words; median {int(np.median(n_rev[n_rev > 0]))} reviews per business)\n"
        f"wrote {BOW_NPZ.name} ({BOW_NPZ.stat().st_size / 1e6:.1f} MB), {STATS_PARQUET.name} "
        f"({STATS_PARQUET.stat().st_size / 1e6:.1f} MB), {VOCAB_JSON.name}"
    )


if __name__ == "__main__":
    main()
