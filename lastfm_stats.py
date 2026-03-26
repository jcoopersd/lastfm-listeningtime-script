import asyncio
import aiohttp

PERIODS = ["overall", "7day", "1month", "3month", "6month", "12month"]
BASE = "https://ws.audioscrobbler.com/2.0/"


def ask(prompt, choices=None):
    while True:
        val = input(prompt).strip()
        if choices and val not in choices:
            print(f"  Please enter one of: {', '.join(choices)}")
        elif val:
            return val


async def fetch(session, params, retries=4):
    params = dict(params)
    params["api_key"] = API_KEY
    params["format"] = "json"
    for attempt in range(retries):
        try:
            async with session.get(BASE, params=params) as r:
                data = await r.json()
                # Last.fm signals rate limiting with error codes 29 or 11
                if isinstance(data, dict) and data.get("error") in (29, 11):
                    wait = 2 ** attempt
                    print(f"    [rate limited, retrying in {wait}s]")
                    await asyncio.sleep(wait)
                    continue
                return data
        except Exception:
            if attempt == retries - 1:
                raise
            await asyncio.sleep(2 ** attempt)
    return {}


async def get_top_albums(session, user, period, limit=200):
    data = await fetch(session, {
        "method": "user.gettopalbums",
        "user": user,
        "period": period,
        "limit": limit,
    })
    return data.get("topalbums", {}).get("album", [])


async def get_album_tracks(session, artist, album):
    data = await fetch(session, {
        "method": "album.getinfo",
        "artist": artist,
        "album": album,
    })
    tracks = data.get("album", {}).get("tracks", {}).get("track", [])
    if isinstance(tracks, dict):  # single-track album edge case
        tracks = [tracks]
    return tracks


async def get_track_scrobbles(session, user, artist, track):
    data = await fetch(session, {
        "method": "user.getTrackScrobbles",
        "user": user,
        "artist": artist,
        "track": track,
    })
    attr = data.get("trackscrobbles", {}).get("@attr", {})
    return int(attr.get("total", 0))


async def process_album(session, user, album_entry, idx, total):
    artist = album_entry["artist"]["name"]
    album = album_entry["name"]
    album_plays = int(album_entry.get("playcount", 0))
    print(f"  [{idx}/{total}] {artist} — {album} ({album_plays} album scrobbles)")

    tracks = await get_album_tracks(session, artist, album)
    if not tracks:
        return None

    # Fetch track scrobbles sequentially with a small stagger to avoid rate limiting
    scrobbles = []
    for i, t in enumerate(tracks):
        sc = await get_track_scrobbles(session, user, artist, t["name"])
        scrobbles.append(sc)
        if i < len(tracks) - 1:
            await asyncio.sleep(0.1)

    rows = []
    for t, sc in zip(tracks, scrobbles):
        duration = int(t.get("duration") or 0)
        m, s = divmod(duration, 60)
        time_str = f"{m}:{s:02d}" if duration else "—"
        total_sec = duration * sc
        th, rem = divmod(total_sec, 3600)
        tm, ts = divmod(rem, 60)
        total_str = f"{th}h {tm}m {ts}s" if th else f"{tm}m {ts}s"
        rows.append({
            "track": t["name"],
            "time": time_str,
            "plays": sc,
            "total_sec": total_sec,
            "total_str": total_str if total_sec else "—",
        })

    return {"artist": artist, "album": album, "album_plays": album_plays, "tracks": rows}


def print_results(results):
    grand_total = 0
    for r in results:
        if not r:
            continue
        print(f"\n{'═'*70}")
        print(f"  {r['artist']} — {r['album']}  ({r['album_plays']} scrobbles)")
        print(f"{'═'*70}")
        print(f"  {'Track':<35} {'Time':>6}  {'Plays':>6}  {'Total time':>12}")
        print(f"  {'-'*65}")
        album_total = 0
        for t in r["tracks"]:
            print(f"  {t['track']:<35} {t['time']:>6}  {t['plays']:>6}  {t['total_str']:>12}")
            album_total += t["total_sec"]
        ah, rem = divmod(album_total, 3600)
        am, as_ = divmod(rem, 60)
        album_total_str = f"{ah}h {am}m {as_}s" if ah else f"{am}m {as_}s"
        print(f"  {'-'*65}")
        print(f"  {'Album total':<35} {'':>6}  {'':>6}  {album_total_str:>12}")
        grand_total += album_total

    gh, rem = divmod(grand_total, 3600)
    gm, gs = divmod(rem, 60)
    print(f"\n{'═'*70}")
    print(f"  GRAND TOTAL: {gh}h {gm}m {gs}s  ({grand_total:,} seconds)")
    print(f"{'═'*70}\n")


async def main():
    global API_KEY
    print("\n=== Last.fm Album Scrobble Stats ===\n")
    API_KEY = ask("Last.fm API key: ")
    user = ask("Username: ")
    print(f"Period options: {', '.join(PERIODS)}")
    period = ask("Period: ", choices=PERIODS)
    limit_str = ask("How many top albums? (max 200): ")
    limit = min(int(limit_str), 200)

    print(f"\nFetching top {limit} albums for {user} ({period})...\n")

    connector = aiohttp.TCPConnector(limit=5)  # conservative concurrency
    async with aiohttp.ClientSession(connector=connector) as session:
        albums = await get_top_albums(session, user, period, limit)
        if not albums:
            print("No albums found. Check your username and API key.")
            return

        print(f"Found {len(albums)} albums. Fetching track data...\n")

        results = []
        batch_size = 3  # process 3 albums at a time
        for i in range(0, len(albums), batch_size):
            batch = albums[i:i+batch_size]
            batch_results = await asyncio.gather(*[
                process_album(session, user, a, i+j+1, len(albums))
                for j, a in enumerate(batch)
            ])
            results.extend(batch_results)
            await asyncio.sleep(0.5)  # pause between batches

    print_results(results)


if __name__ == "__main__":
    asyncio.run(main())
