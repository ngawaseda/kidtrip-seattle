"""Push Seattle businesses (not review text) from Parquet to Render Postgres.

Also stores how many reviews each business has in our local corpus.
Re-runnable: existing rows are updated in place.

Usage: python scripts/04_push_businesses.py [--processed data/processed]
Needs DATABASE_URL in the environment or in .env.
"""
import argparse
import os
from pathlib import Path

import duckdb
import psycopg


def load_env():
    p = Path(".env")
    if p.exists():
        for line in p.read_text().splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--processed", default="data/processed")
    a = ap.parse_args()
    load_env()
    d = Path(a.processed)

    con = duckdb.connect()
    rows = con.execute(f"""
        SELECT b.gmap_id, b.name, b.address, b.latitude, b.longitude, b.category,
               b.avg_rating, b.num_of_reviews, b.price, b.hours, b.misc, b.status, b.url,
               coalesce(r.n, 0) AS n_reviews_in_corpus
        FROM read_parquet('{d / "seattle_business.parquet"}') b
        LEFT JOIN (SELECT gmap_id, count(*) AS n
                   FROM read_parquet('{d / "seattle_review.parquet"}') GROUP BY gmap_id) r
          USING (gmap_id)
    """).fetchall()
    print(f"{len(rows):,} businesses to push")

    with psycopg.connect(os.environ["DATABASE_URL"]) as conn, conn.cursor() as cur:
        cur.execute("""CREATE TEMP TABLE stage (LIKE gl_business INCLUDING DEFAULTS) ON COMMIT DROP""")
        with cur.copy("""COPY stage (gmap_id, name, address, latitude, longitude, category, avg_rating,
                                     num_of_reviews, price, hours, misc, status, url, n_reviews_in_corpus)
                         FROM STDIN""") as cp:
            for r in rows:
                cp.write_row(r)
        cur.execute("""
            INSERT INTO gl_business SELECT * FROM stage
            ON CONFLICT (gmap_id) DO UPDATE SET
              name = EXCLUDED.name, address = EXCLUDED.address, latitude = EXCLUDED.latitude,
              longitude = EXCLUDED.longitude, category = EXCLUDED.category,
              avg_rating = EXCLUDED.avg_rating, num_of_reviews = EXCLUDED.num_of_reviews,
              price = EXCLUDED.price, hours = EXCLUDED.hours, misc = EXCLUDED.misc,
              status = EXCLUDED.status, url = EXCLUDED.url,
              n_reviews_in_corpus = EXCLUDED.n_reviews_in_corpus""")
        cur.execute("SELECT count(*), pg_size_pretty(pg_total_relation_size('gl_business')) FROM gl_business")
        n, size = cur.fetchone()
        print(f"gl_business now holds {n:,} rows ({size} on disk)")


if __name__ == "__main__":
    main()
