"""Run WD14 Tagger v3 on fetched R-18 mangas and print exploratory statistics & cross-manga kNN signal."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

from rag import page_unit, references


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze downloaded R-18 mangas with WD14 Tagger v3.")
    parser.add_argument("--data-dir", type=Path, default=Path("data/r18_manga"))
    parser.add_argument("--general-threshold", type=float, default=0.35)
    args = parser.parse_args()

    meta_path = args.data_dir / "mangas.json"
    if not meta_path.exists():
        raise SystemExit(f"Metadata file not found: {meta_path}. Run fetch_r18_manga.py first.")

    mangas = json.loads(meta_path.read_text(encoding="utf-8"))
    print(f"Loaded {len(mangas)} mangas from {meta_path}")

    from wd14_tagger import WD14Tagger
    tagger = WD14Tagger()
    print(f"WD14 loaded on {tagger.device}")

    rows: list[dict] = []
    embeddings: list[np.ndarray] = []
    all_probs_list: list[np.ndarray] = []

    for m in mangas:
        local_pages = m.get("local_pages") or []
        views = max(int(m.get("views", 0)), 1)
        bm = int(m.get("bookmarks", 0))
        bm_rate = bm / views

        for p_str in local_pages:
            p = Path(p_str)
            if not p.exists():
                continue
            res = tagger.predict(p, general_threshold=args.general_threshold)

            rows.append(
                {
                    "rank": m["rank"],
                    **page_unit(m, p),
                    "title": m["title"],
                    "views": views,
                    "bookmarks": bm,
                    "bookmark_rate": round(bm_rate, 4),
                    "ai_type": m.get("ai_type", 0),
                    "is_original": any(t in ("オリジナル", "original") for t in m.get("tags", [])),
                    "rating_general": round(res.rating["general"], 4),
                    "rating_sensitive": round(res.rating["sensitive"], 4),
                    "rating_questionable": round(res.rating["questionable"], 4),
                    "rating_explicit": round(res.rating["explicit"], 4),
                    "n_general_tags": len(res.general),
                    "top_wd14_tags": list(res.general.keys())[:20],
                    "pixiv_tags": m.get("tags_en") or m.get("tags", []),
                    "image_path": str(p),
                }
            )
            embeddings.append(res.embedding)
            all_probs_list.append(res.all_probs)

    if not rows:
        raise SystemExit("No hay páginas locales disponibles")
    df = pd.DataFrame(rows)
    if df.duplicated(["manga_id", "page_idx"]).any():
        raise SystemExit("Índice de páginas duplicado")
    emb_mat = np.vstack(embeddings).astype(np.float32)
    probs_mat = np.vstack(all_probs_list).astype(np.float32)

    df.to_parquet(args.data_dir / "page_features.parquet", index=False)
    np.save(args.data_dir / "page_embeddings.npy", emb_mat)
    np.save(args.data_dir / "page_tag_probs.npy", probs_mat)

    print("\n================ 1. MANGA-LEVEL SUMMARY ================")
    manga_df = df.drop_duplicates("manga_id")
    print(f"Mangas analyzed: {len(manga_df)} | Total pages processed: {len(df)}")
    print(f"Original works:  {manga_df['is_original'].sum()}/{len(manga_df)}")
    print(f"AI-flagged:      {(manga_df['ai_type'] == 2).sum()}/{len(manga_df)}")
    print(
        manga_df[["page_count", "views", "bookmarks", "bookmark_rate"]]
        .describe(percentiles=[0.25, 0.5, 0.75])
        .round(3)
    )

    print("\n================ 2. PACING BY STORY POSITION (norm_pos) ================")
    story = df.loc[~df["is_cover"]].copy()
    story["phase"] = pd.cut(story["norm_pos"].astype(float), bins=[-0.01, 0.33, 0.67, 1.01], labels=["start (0-33%)", "mid (33-67%)", "end (67-100%)"])
    print(
        story.groupby("phase", observed=False)[
            ["rating_general", "rating_sensitive", "rating_questionable", "rating_explicit", "n_general_tags"]
        ]
        .mean()
        .round(3)
    )

    print("\n================ 3. TOP-25 WD14 VISUAL TAGS ACROSS PAGES ================")
    wd_counter = Counter(t for tags in story["top_wd14_tags"] for t in tags)
    for tag, cnt in wd_counter.most_common(25):
        print(f"  {tag:<32} {cnt:4d} pages ({cnt/len(story)*100:4.1f}%)")

    print("\n================ 4. TOP-20 PIXIV TAGS ACROSS MANGAS ================")
    px_counter = Counter(t for tags in manga_df["pixiv_tags"] for t in tags)
    for tag, cnt in px_counter.most_common(20):
        print(f"  {tag:<32} {cnt:4d} mangas")

    print("\n================ 5. CROSS-MANGA kNN SANITY CHECK ================")
    for width in (1, 2, 3):
        matches = []
        queries = 0
        for query, neighbors in references(rows, emb_mat, width, k=5):
            queries += 1
            for donor, score in neighbors:
                matches.append({"query_rows": query, "donor_rows": donor, "similarity": score})
        output = args.data_dir / f"references_w{width}.json"
        output.write_text(json.dumps(matches), encoding="utf-8")
        # MMR conserva el mejor resultado en primera posición.
        best = {}
        for match in matches:
            best.setdefault(match["query_rows"], match["similarity"])
        print(f"W={width}: {len(best)}/{queries} queries with candidates")
        if best:
            print("Top-1 median, p90:", np.percentile(list(best.values()), [50, 90]))

    print(f"\nSaved features & embeddings to {args.data_dir}/")


if __name__ == "__main__":
    main()
