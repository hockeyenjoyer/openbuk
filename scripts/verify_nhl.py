#!/usr/bin/env python3
"""
Darmowy pomocnik weryfikacji wyników NHL (api-web.nhle.com, bez klucza API).

Przykłady użycia:
  python scripts/verify_nhl.py --date 2026-12-28
  python scripts/verify_nhl.py --date 2026-12-28 --player "McDavid"
  python scripts/verify_nhl.py --game-id 2026020580
"""

import argparse
import sys
import unicodedata
import requests

sys.stdout.reconfigure(encoding="utf-8")

NHL_BASE = "https://api-web.nhle.com/v1"
HEADERS = {"User-Agent": "TipsterAuditKit/1.0"}


def norm(s: str) -> str:
    return unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()


def fetch_json(url: str) -> dict:
    r = requests.get(url, headers=HEADERS, timeout=20)
    r.raise_for_status()
    return r.json()


def print_boxscore(game_id: int, player_filter: str = ""):
    data = fetch_json(f"{NHL_BASE}/gamecenter/{game_id}/boxscore")
    away = data.get("awayTeam", {})
    home = data.get("homeTeam", {})
    state = data.get("gameState", "")
    print(
        f"\n[NHL #{game_id}] {away.get('abbrev', '?')} {away.get('score', 0)} - "
        f"{home.get('score', 0)} {home.get('abbrev', '?')} | state={state}"
    )
    pf = norm(player_filter)
    pstats = data.get("playerByGameStats") or {}
    found = 0
    for side in ("awayTeam", "homeTeam"):
        team_abbr = (away if side == "awayTeam" else home).get("abbrev", side)
        side_data = pstats.get(side) or {}
        for group in ("forwards", "defense"):
            for p in side_data.get(group) or []:
                name = (p.get("name") or {}).get("default", "")
                if pf and pf not in norm(name):
                    continue
                g = p.get("goals", 0)
                a = p.get("assists", 0)
                pts = p.get("points", g + a)
                sog = p.get("sog", 0)
                pim = p.get("pim", 0)
                toi = p.get("toi", "")
                if pf or pts > 0 or sog >= 3:
                    print(
                        f"  {team_abbr:4s} | {name:24s} | G:{g} A:{a} PTS:{pts} | "
                        f"SOG:{sog} PIM:{pim} TOI:{toi}"
                    )
                    found += 1
    if pf and found == 0:
        print(f"  (Brak zawodnika pasującego do '{player_filter}' w tym meczu)")


def main():
    ap = argparse.ArgumentParser(description="Weryfikacja wyników i statystyk graczy NHL")
    ap.add_argument("--date", help="Data meczów YYYY-MM-DD (np. 2026-12-28)")
    ap.add_argument("--game-id", type=int, help="Konkretne NHL gameId")
    ap.add_argument("--player", default="", help="Filtr nazwiska zawodnika (np. McDavid)")
    ap.add_argument("--all-boxscores", action="store_true", help="Wypisz boxscore wszystkich meczów dnia")
    args = ap.parse_args()

    if args.game_id:
        print_boxscore(args.game_id, args.player)
        return

    if not args.date:
        ap.error("Podaj --date YYYY-MM-DD albo --game-id.")

    sc = fetch_json(f"{NHL_BASE}/score/{args.date}")
    games = sc.get("games") or []
    print(f"NHL {args.date}: znaleziono {len(games)} meczów.")
    for g in games:
        gid = g.get("id")
        away = g.get("awayTeam", {})
        home = g.get("homeTeam", {})
        st = g.get("gameState", "")
        print(
            f"  #{gid} | {away.get('abbrev', '?')} {away.get('score', '-')} - "
            f"{home.get('score', '-')} {home.get('abbrev', '?')} | {st}"
        )
        if args.player or args.all_boxscores:
            if st in ("OFF", "FINAL", "LIVE", "CRIT"):
                print_boxscore(gid, args.player)


if __name__ == "__main__":
    main()
