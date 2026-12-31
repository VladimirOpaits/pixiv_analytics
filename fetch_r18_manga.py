"""Fetch top-N unique R-18 mangas from Pixiv (metadata + page images) with resumable checkpointing.

Supports multi-page & multi-week historical ranking traversal via Web cookie (PHPSESSID)
or App API (PIXIV_REFRESH_TOKEN).

Auth (set ONE of these in environment or .env):
  - PIXIV_PHPSESSID=...       (Web AJAX API via browser cookie)
  - PIXIV_REFRESH_TOKEN=...   (App API via pixivpy3)
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import time
from pathlib import Path
from typing import Any

import requests

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Referer": "https://www.pixiv.net/",
}


def load_dotenv(env_path: Path = Path(".env")) -> None:
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def download_image(session: requests.Session, url: str, dest: Path) -> bool:
    if dest.exists() and dest.stat().st_size > 0:
        return True
    dest.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(3):
        try:
            resp = session.get(url, headers=HEADERS, timeout=30)
            if resp.status_code == 200:
                dest.write_bytes(resp.content)
                return True
            if resp.status_code in (429, 500, 502, 503):
                time.sleep(2.0 * (attempt + 1))
                continue
            print(f"  [warn] failed {resp.status_code} for {url}")
            return False
        except requests.RequestException as exc:
            print(f"  [warn] request error ({attempt + 1}/3) for {url}: {exc}")
            time.sleep(2.0 * (attempt + 1))
    return False


def save_checkpoint(mangas: list[dict[str, Any]], meta_path: Path) -> None:
    tmp = meta_path.with_suffix(".tmp.json")
    tmp.write_text(json.dumps(mangas, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(meta_path)


def fetch_via_web_cookie(
    phpsessid: str,
    modes: list[str],
    weeks_back: int,
    top_n: int,
    max_pages_per_manga: int,
    out_dir: Path,
    sleep_sec: float,
    existing: list[dict[str, Any]],
    meta_path: Path,
) -> list[dict[str, Any]]:
    mode_map = {
        "day_r18": "daily_r18",
        "week_r18": "weekly_r18",
        "day_male_r18": "male_r18",
        "day_female_r18": "female_r18",
    }
    web_modes = [mode_map.get(m, m) for m in modes]

    session = requests.Session()
    session.headers.update(HEADERS)
    session.cookies.set("PHPSESSID", phpsessid, domain=".pixiv.net")

    mangas = list(existing)
    seen_ids = {int(m["manga_id"]) for m in mangas}
    print(f"Starting with {len(mangas)} existing mangas; target={top_n}")

    # Build list of dates: None (latest) + stepping back by 7 days
    # Use UTC-based safe dates; if system clock is ahead, latest (None) works and we also derive dates from existing create_date if needed
    ranking_queries: list[tuple[str, str | None, int]] = []
    for wm in web_modes:
        for p in (1, 2):
            ranking_queries.append((wm, None, p))

    # Derive anchor date from latest ranking response so we never depend on local system clock
    anchor_date: dt.date | None = None

    def iter_queries():
        nonlocal anchor_date
        for q in ranking_queries:
            yield q
        if anchor_date is not None and weeks_back > 0:
            for w in range(1, weeks_back + 1):
                d_str = (anchor_date - dt.timedelta(days=7 * w)).strftime("%Y%m%d")
                for wm in web_modes:
                    for p in (1, 2):
                        yield (wm, d_str, p)

    newly_added = 0
    for wm, d_str, page_num in iter_queries():
        if len(mangas) >= top_n:
            break

        url = f"https://www.pixiv.net/ranking.php?mode={wm}&content=manga&p={page_num}&format=json"
        if d_str:
            url += f"&date={d_str}"

        try:
            resp = session.get(url, timeout=30)
            if resp.status_code == 404:
                continue
            resp.raise_for_status()
            data = resp.json()
        except Exception as exc:
            print(f"  [warn] ranking fetch failed for {url}: {exc}")
            time.sleep(2.0)
            continue

        if anchor_date is None and data.get("date"):
            try:
                anchor_date = dt.datetime.strptime(str(data["date"]), "%Y%m%d").date()
                print(f"Detected latest Pixiv ranking date: {anchor_date}")
            except ValueError:
                pass

        contents = data.get("contents") or []
        if not contents:
            continue

        for item in contents:
            if len(mangas) >= top_n:
                break
            if int(item.get("illust_page_count", 1)) < 2:
                continue
            illust_id = int(item["illust_id"])
            if illust_id in seen_ids:
                continue

            try:
                detail_resp = session.get(f"https://www.pixiv.net/ajax/illust/{illust_id}", timeout=30)
                detail_resp.raise_for_status()
                body = detail_resp.json()["body"]

                pages_resp = session.get(f"https://www.pixiv.net/ajax/illust/{illust_id}/pages", timeout=30)
                pages_resp.raise_for_status()
                pages_body = pages_resp.json()["body"]
            except Exception as exc:
                print(f"  [warn] skip id={illust_id}: {exc}")
                time.sleep(sleep_sec)
                continue

            page_urls = [
                (p["urls"].get("regular") or p["urls"].get("small") or p["urls"].get("original"))
                for p in pages_body
                if (p["urls"].get("regular") or p["urls"].get("small") or p["urls"].get("original"))
            ]

            raw_tags = (body.get("tags") or {}).get("tags") or []
            tags = [t["tag"] for t in raw_tags]
            tags_en = [(t.get("translation") or {}).get("en") or t["tag"] for t in raw_tags]

            saved_paths: list[str] = []
            for idx, p_url in enumerate(page_urls[:max_pages_per_manga]):
                ext = Path(p_url.split("?")[0]).suffix or ".jpg"
                dest = out_dir / "images" / str(illust_id) / f"p{idx:03d}{ext}"
                if download_image(session, p_url, dest):
                    saved_paths.append(str(dest))
                time.sleep(0.2)

            if len(saved_paths) < 2:
                continue

            m = {
                "rank": len(mangas) + 1,
                "source_mode": wm,
                "source_date": d_str or str(data.get("date", "")),
                "manga_id": illust_id,
                "title": body.get("title", ""),
                "caption": body.get("description", ""),
                "author_id": int(body["userId"]),
                "author_name": body.get("userName", ""),
                "create_date": body.get("createDate", ""),
                "page_count": int(body.get("pageCount", len(page_urls))),
                "views": int(body.get("viewCount", 0)),
                "bookmarks": int(body.get("bookmarkCount", 0)),
                "likes": int(body.get("likeCount", 0)),
                "comments": int(body.get("commentCount", 0)),
                "x_restrict": int(body.get("xRestrict", 1)),
                "ai_type": int(body.get("aiType", 0)),
                "tags": tags,
                "tags_en": tags_en,
                "page_urls": page_urls[:max_pages_per_manga],
                "local_pages": saved_paths,
            }
            mangas.append(m)
            seen_ids.add(illust_id)
            newly_added += 1

            print(
                f"[{len(mangas):03d}/{top_n}] id={illust_id} ({wm} {m['source_date']}) "
                f"pages={len(saved_paths)}/{m['page_count']} bm={m['bookmarks']} views={m['views']}",
                flush=True,
            )

            if newly_added % 10 == 0:
                save_checkpoint(mangas, meta_path)

            time.sleep(sleep_sec)

    save_checkpoint(mangas, meta_path)
    return mangas


def main() -> None:
    load_dotenv()

    parser = argparse.ArgumentParser(description="Fetch top-N unique R-18 mangas from Pixiv.")
    parser.add_argument(
        "--modes",
        nargs="+",
        default=["weekly_r18", "male_r18"],
        help="Ranking modes to pull from (e.g. weekly_r18 male_r18 female_r18 daily_r18)",
    )
    parser.add_argument("--weeks-back", type=int, default=6, help="How many past weeks to traverse")
    parser.add_argument("--top-n", type=int, default=100)
    parser.add_argument("--max-pages", type=int, default=12, help="Max pages to download per manga")
    parser.add_argument("--out-dir", type=Path, default=Path("data/r18_manga"))
    parser.add_argument("--sleep", type=float, default=0.8)
    args = parser.parse_args()

    args.out_dir.mkdir(parents=True, exist_ok=True)
    meta_path = args.out_dir / "mangas.json"
    existing: list[dict[str, Any]] = []
    if meta_path.exists():
        existing = json.loads(meta_path.read_text(encoding="utf-8"))
        # Normalize local_pages paths if directory was moved
        for m in existing:
            mid = str(m["manga_id"])
            img_dir = args.out_dir / "images" / mid
            if img_dir.exists():
                m["local_pages"] = sorted(str(p) for p in img_dir.glob("p*.*"))

    phpsessid = os.environ.get("PIXIV_PHPSESSID")
    if not phpsessid:
        raise SystemExit("Set PIXIV_PHPSESSID in .env or environment.")

    mangas = fetch_via_web_cookie(
        phpsessid=phpsessid,
        modes=args.modes,
        weeks_back=args.weeks_back,
        top_n=args.top_n,
        max_pages_per_manga=args.max_pages,
        out_dir=args.out_dir,
        sleep_sec=args.sleep,
        existing=existing,
        meta_path=meta_path,
    )
    print(f"\nDone! Total unique mangas in {meta_path}: {len(mangas)}")


if __name__ == "__main__":
    main()
