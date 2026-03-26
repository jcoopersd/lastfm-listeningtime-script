# lastfm-stats

Fetches your top albums from Last.fm and calculates total time spent listening to each track and album, based on your scrobble counts and track durations.

## Requirements

Python 3.7+ and [aiohttp](https://docs.aiohttp.org/):

```bash
pip install -r requirements.txt
```

## Usage

```bash
python3 lastfm_stats.py
```

The script will prompt you for:
- **Last.fm API key** — get one free at [last.fm/api](https://www.last.fm/api)
- **Username** — the Last.fm user to look up
- **Period** — one of: `overall`, `7day`, `1month`, `3month`, `6month`, `12month`
- **Number of albums** — up to 200

## Output

Prints a table for each album showing track durations, play counts, and total time listened, with a grand total across all albums at the end.
