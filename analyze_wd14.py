"""Run WD14 Tagger v3 on fetched R-18 mangas and print exploratory statistics & cross-manga kNN signal."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

from wd14_tagger import WD14Tagger


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze downloaded R-18 mangas with WD14 Tagger v3.")
    parser.add_argument("--data-dir", type=Path, default=Path("data/top20_r18_manga"))
    parser.add_argument("--general-threshold", type=float, default=0.35)
    args = parser.parse_args()

    meta_path = args.data_dir / "mangas.json"
    if not meta_path.exists():
        raise SystemExit(f"Metadata file not found: {meta_path}. Run fetch_r18_manga.py first.")

    mangas = json.loads(meta_path.read_text(encoding="utf-8"))
    print(f"Loaded {len(mangas)} mangas from {meta_path}")

    tagger = WD14Tagger()
    print(f"WD14 loaded on {tagger.device}")

    rows: list[dict] = []
    embeddings: list[np.ndarray] = []
    all_probs_list: list[np.ndarray] = []

    for m in mangas:
        local_pages = m.get("local_pages") or []
        total_downloaded = len(local_pages)
        views = max(int(m.get("views", 0)), 1)
        bm = int(m.get("bookmarks", 0))
        bm_rate = bm / views

        for idx, p_str in enumerate(local_pages):
            p = Path(p_str)
            if not p.exists():
                continue
            res = tagger.predict(p, general_threshold=args.general_threshold)
            norm_pos = idx / max(total_downloaded - 1, 1)

            rows.append(
                {
                    "rank": m["rank"],
                    "manga_id": m["manga_id"],
                    "author_id": m["author_id"],
                    "title": m["title"],
                    "page_count": m["page_count"],
                    "page_idx": idx,
                    "norm_pos": round(norm_pos, 3),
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

    df = pd.DataFrame(rows)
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
    df["phase"] = pd.cut(df["norm_pos"], bins=[-0.01, 0.33, 0.67, 1.01], labels=["start (0-33%)", "mid (33-67%)", "end (67-100%)"])
    print(
        df.groupby("phase", observed=False)[
            ["rating_general", "rating_sensitive", "rating_questionable", "rating_explicit", "n_general_tags"]
        ]
        .mean()
        .round(3)
    )

    print("\n================ 3. TOP-25 WD14 VISUAL TAGS ACROSS PAGES ================")
    wd_counter = Counter(t for tags in df["top_wd14_tags"] for t in tags)
    for tag, cnt in wd_counter.most_common(25):
        print(f"  {tag:<32} {cnt:4d} pages ({cnt/len(df)*100:4.1f}%)")

    print("\n================ 4. TOP-20 PIXIV TAGS ACROSS MANGAS ================")
    px_counter = Counter(t for tags in manga_df["pixiv_tags"] for t in tags)
    for tag, cnt in px_counter.most_common(20):
        print(f"  {tag:<32} {cnt:4d} mangas")

    print("\n================ 5. CROSS-MANGA kNN SANITY CHECK ================")
    # Cosine similarity matrix (embeddings are already L2-normalized)
    sim = emb_mat @ emb_mat.T
    manga_ids = df["manga_id"].to_numpy()
    same_manga_mask = manga_ids[:, None] == manga_ids[None, :]
    sim_cross = np.where(same_manga_mask, -1.0, sim)

    top1_cross = sim_cross.max(axis=1)
    print(
        f"Cross-manga Top-1 cosine sim: "
        f"min={top1_cross.min():.3f}, median={np.median(top1_cross):.3f}, "
        f"p90={np.percentile(top1_cross, 90):.3f}, max={top1_cross.max():.3f}"
    )

    # Show 5 sample cross-manga matches
    sample_indices = np.linspace(0, len(df) - 1, min(5, len(df)), dtype=int)
    for i in sample_indices:
        j = int(np.argmax(sim_cross[i]))
        src = df.iloc[i]
        dst = df.iloc[j]
        overlap = sorted(set(src["top_wd14_tags"]) & set(dst["top_wd14_tags"]))[:8]
        print(
            f"\n  Query: manga={src['manga_id']} p{src['page_idx']} (pos={src['norm_pos']}, expl={src['rating_explicit']:.2f})"
            f"\n  Match: manga={dst['manga_id']} p{dst['page_idx']} (pos={dst['norm_pos']}, expl={dst['rating_explicit']:.2f}) | sim={sim_cross[i, j]:.3f}"
            f"\n  Shared WD14 tags: {', '.join(overlap)}"
        )

    print(f"\nSaved features & embeddings to {args.data_dir}/")


if __name__ == "__main__":
    main()
