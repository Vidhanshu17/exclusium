import asyncio
import re
from pathlib import Path
from urllib.parse import quote

import httpx
from sqlalchemy import select, text, update

from app.core.database import AsyncSessionLocal, engine
from app.models import Event
from app.models.exclusium import EventMetadata

POSTERS_DIR = Path(__file__).resolve().parent.parent / "static" / "posters"
POSTERS_DIR.mkdir(parents=True, exist_ok=True)

HEADERS = {
    "User-Agent": "ExclusiumPosterFetcher/1.0 (https://exclusium.local; portfolio project)"
}

# Exact per-slug search hints so every show fetches ITS OWN exact poster/photo
SLUG_TARGETS: dict[str, dict] = {
    "avengers-doomsday": {
        "imdb": [("Avengers: Doomsday", ["doomsday"], 2026)],
        "wiki": ["Avengers: Doomsday"],
    },
    "ramayana": {
        "imdb": [("Ramayana Ranbir Kapoor", ["ramayana"], 2026), ("Ramayana 2026", ["ramayana"], None)],
        "wiki": ["Ramayana (2026 film)", "Ramayana"],
    },
    "yeh-prem-mol-liya": {
        "imdb": [("Yeh Prem Mol Liya", ["prem", "mol"], None)],
        "wiki": ["Yeh Prem Mol Liya"],
    },
    "eetha": {
        "imdb": [("Eetha", ["eetha"], None)],
        "wiki": ["Eetha"],
    },
    "interstellar-imax-70mm": {
        "imdb": [("Interstellar", ["interstellar"], 2014)],
        "itunes": [("Interstellar", "movie")],
        "wiki": ["Interstellar (film)"],
    },
    "the-odyssey": {
        "imdb": [("The Odyssey Christopher Nolan", ["odyssey"], 2026), ("The Odyssey 2026", ["odyssey"], 2026)],
        "wiki": ["The Odyssey (2026 film)"],
    },
    "street-fighter": {
        "imdb": [("Street Fighter 2026", ["street fighter"], 2026), ("Street Fighter", ["street fighter"], None)],
        "itunes": [("Street Fighter", "movie")],
        "wiki": ["Street Fighter (2026 film)", "Street Fighter (1994 film)"],
    },
    "fuze": {
        "imdb": [("Fuze Aaron Taylor-Johnson", ["fuze"], None), ("Fuze", ["fuze"], 2025)],
        "wiki": ["Fuze (film)"],
    },
    "hope-premiere": {
        "imdb": [("Hope Na Hong-jin", ["hope"], None), ("Hope Hwang Jung-min", ["hope"], None)],
        "wiki": ["Hope (upcoming film)", "Hope (2026 film)"],
    },
    "coldplay-mumbai-live": {
        "itunes": [("Coldplay Music of the Spheres", "album")],
        "wiki": ["Coldplay", "Music of the Spheres World Tour"],
    },
    "sirra-era-guru-randhawa": {
        "imdb": [("Guru Randhawa", ["guru randhawa"], None)],
        "wiki": ["Guru Randhawa"],
        "itunes": [("Guru Randhawa", "album")],
    },
    "naad-sama-safdarjung": {
        "wiki": ["Safdarjung Tomb"],
    },
    "indian-sneaker-festival-2026": {
        "wiki": ["Lollapalooza India", "Sunburn Festival", "Music festival"],
    },
    "foo-fighters-india-tour": {
        "wiki": ["Foo Fighters"],
        "itunes": [("Foo Fighters", "album")],
    },
    "gaurav-gupta-live": {
        "imdb": [("Gaurav Gupta comedian", ["gaurav gupta"], None), ("Gaurav Gupta", ["gaurav"], None)],
        "wiki": ["Gaurav Gupta (comedian)", "Stand-up comedy"],
    },
    "harsh-gujral-live": {
        "imdb": [("Harsh Gujral", ["harsh gujral"], None)],
        "wiki": ["Harsh Gujral", "Stand-up comedy"],
    },
    "rahul-dua-allow-me": {
        "imdb": [("Rahul Dua", ["rahul dua"], None)],
        "wiki": ["Rahul Dua", "Stand-up comedy"],
    },
    "humare-ram": {
        "imdb": [("Ashutosh Rana", ["ashutosh rana"], None)],
        "wiki": ["Ashutosh Rana"],
    },
    "mughal-e-azam-musical": {
        "imdb": [("Mughal-E-Azam", ["mughal"], None)],
        "wiki": ["Mughal-e-Azam (musical)", "Mughal-e-Azam"],
    },
    "india-vs-australia-t20": {
        "wiki": ["M. Chinnaswamy Stadium", "India national cricket team"],
    },
    "pro-kabaddi-championship": {
        "wiki": ["Pro Kabaddi League", "Kabaddi"],
    },
    "delhi-t20-clash": {
        "wiki": ["Arun Jaitley Cricket Stadium", "Delhi Capitals"],
    },
    "worlds-of-wonder-pass": {
        "wiki": ["Worlds of Wonder (Noida)", "Roller coaster"],
    },
    "nehru-planetarium-show": {
        "wiki": ["Nehru Planetarium, New Delhi", "Planetarium"],
    },
    "himalayas-adventure-expo": {
        "wiki": ["Himalayas"],
    },
}


def _resize_imdb_url(url: str) -> str:
    return re.sub(r"\._V1_.*\.jpg$", "._V1_FMjpg_UX600_.jpg", url)


async def _try_imdb(
    client: httpx.AsyncClient,
    query: str,
    must_contain: list[str],
    prefer_year: int | None = None,
) -> str | None:
    slug_q = re.sub(r"[^a-z0-9 ]+", " ", query.lower()).strip()
    if not slug_q:
        return None
    url = f"https://v3.sg.media-imdb.com/suggestion/x/{quote(slug_q)}.json"
    try:
        r = await client.get(url, timeout=10.0)
        if r.status_code != 200:
            return None
        items = r.json().get("d") or []
    except Exception:
        return None

    scored: list[tuple[int, str]] = []
    for item in items:
        img = (item.get("i") or {}).get("imageUrl")
        label = (item.get("l") or "").lower()
        year = item.get("y")
        if not img:
            continue
        if must_contain and not all(tok in label for tok in must_contain):
            continue
        score = 10
        if prefer_year and year == prefer_year:
            score += 20
        elif prefer_year and year and abs(year - prefer_year) <= 1:
            score += 10
        scored.append((score, _resize_imdb_url(img)))

    if not scored:
        return None
    scored.sort(key=lambda x: x[0], reverse=True)
    return scored[0][1]


async def _try_itunes(
    client: httpx.AsyncClient, term: str, entity: str = "movie"
) -> str | None:
    media = "movie" if entity == "movie" else "music"
    url = f"https://itunes.apple.com/search?term={quote(term)}&media={media}&entity={entity}&limit=5"
    try:
        r = await client.get(url, timeout=10.0)
        if r.status_code != 200:
            return None
        results = r.json().get("results") or []
    except Exception:
        return None

    t_low = term.lower().split()[0]
    for res in results:
        name = (res.get("trackName") or res.get("collectionName") or res.get("artistName") or "").lower()
        art = res.get("artworkUrl100")
        if art and t_low in name:
            return art.replace("100x100bb", "600x900bb")
    return None


async def _try_wikipedia(client: httpx.AsyncClient, page_title: str) -> str | None:
    url = "https://en.wikipedia.org/w/api.php"
    params = {
        "action": "query",
        "titles": page_title,
        "prop": "pageimages",
        "pithumbsize": "700",
        "redirects": "1",
        "format": "json",
    }
    try:
        r = await client.get(url, params=params, headers=HEADERS, timeout=10.0)
        if r.status_code != 200:
            return None
        pages = (r.json().get("query") or {}).get("pages") or {}
        for page in pages.values():
            thumb = (page.get("thumbnail") or {}).get("source")
            if thumb and not thumb.lower().endswith(".svg.png"):
                return thumb
    except Exception:
        return None
    return None


async def _download_image(client: httpx.AsyncClient, img_url: str, dest: Path) -> int:
    try:
        r = await client.get(img_url, headers=HEADERS, follow_redirects=True, timeout=15.0)
        ctype = (r.headers.get("content-type") or "").lower()
        if r.status_code == 200 and "image" in ctype and len(r.content) > 3000:
            dest.write_bytes(r.content)
            return len(r.content)
    except Exception:
        pass
    return 0


async def resolve_poster_for_slug(
    client: httpx.AsyncClient, slug: str, title: str
) -> tuple[str | None, str]:
    dest = POSTERS_DIR / f"{slug}.jpg"
    # Keep existing user-provided or already downloaded local poster
    if dest.exists() and dest.stat().st_size > 3000:
        return f"/static/posters/{slug}.jpg", "cached"

    cfg = SLUG_TARGETS.get(slug) or {
        "imdb": [(title, [title.lower().split()[0]], None)],
        "wiki": [title],
    }

    for q, must, yr in cfg.get("imdb", []):
        img_url = await _try_imdb(client, q, must, yr)
        if img_url:
            size = await _download_image(client, img_url, dest)
            if size:
                return f"/static/posters/{slug}.jpg", f"IMDb ({size // 1024} KB)"

    for term, entity in cfg.get("itunes", []):
        img_url = await _try_itunes(client, term, entity)
        if img_url:
            size = await _download_image(client, img_url, dest)
            if size:
                return f"/static/posters/{slug}.jpg", f"iTunes ({size // 1024} KB)"

    for page_title in cfg.get("wiki", []):
        img_url = await _try_wikipedia(client, page_title)
        if img_url:
            size = await _download_image(client, img_url, dest)
            if size:
                return f"/static/posters/{slug}.jpg", f"Wikipedia ({size // 1024} KB)"

    return None, "fallback-art"


async def main() -> None:
    # 1. Ensure poster_url column exists on event_metadata
    async with engine.begin() as conn:
        await conn.execute(
            text(
                "ALTER TABLE event_metadata ADD COLUMN IF NOT EXISTS poster_url VARCHAR(500)"
            )
        )
    print("[OK] event_metadata.poster_url column verified.")

    async with AsyncSessionLocal() as db:
        rows = (
            await db.execute(
                select(EventMetadata.slug, Event.title)
                .join(Event, Event.id == EventMetadata.event_id)
                .distinct()
            )
        ).all()

        slug_titles: dict[str, str] = {}
        for slug, title in rows:
            if slug and slug not in slug_titles:
                slug_titles[slug] = title

        matched = 0
        async with httpx.AsyncClient() as client:
            for slug, title in sorted(slug_titles.items()):
                local_url, source = await resolve_poster_for_slug(client, slug, title)
                if local_url:
                    await db.execute(
                        update(EventMetadata)
                        .where(EventMetadata.slug == slug)
                        .values(poster_url=local_url)
                    )
                    matched += 1
                    print(f"[POSTER] {slug:<32} <- {source}")
                else:
                    print(f"[MISS  ] {slug:<32} <- using Neo-Brutalist poster art")

        await db.commit()
        print(f"\nDone! Attached real posters to {matched} / {len(slug_titles)} shows.")

    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())