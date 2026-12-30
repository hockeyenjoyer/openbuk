#!/usr/bin/env python3
"""
Darmowy pomocnik weryfikacji piłki nożnej (w tym oficjalnych statystyk Opta: odbiory,
strzały, celne strzały, faule, kartki, obrony, spalone i zmiany pod SuperZmianę) oraz NBA
przez otwarte API ESPN (site.api.espn.com + sports.core.api.espn.com, bez klucza API).

Przykłady użycia:
  python scripts/verify_espn.py --sport football --date 2026-12-26 --league eng.1
  python scripts/verify_espn.py --sport football --date 2026-12-26 --all-leagues --team "Newcastle"
  python scripts/verify_espn.py --sport football --league eng.1 --event 704567 --core-stats --player "Miley"
  python scripts/verify_espn.py --sport nba --date 2026-12-28 --player "Jokic"
"""

import argparse
import sys
import unicodedata
import requests

sys.stdout.reconfigure(encoding="utf-8")

HEADERS = {"User-Agent": "TipsterAuditKit/1.0"}
COMMON_FOOTBALL_LEAGUES = [
    "eng.1", "eng.2", "esp.1", "ita.1", "ita.2", "ger.1", "ger.2", "fra.1",
    "ned.1", "por.1", "pol.1", "tur.1", "bel.1", "gre.1", "sco.1", "aus.1",
    "uefa.champions", "uefa.europa", "uefa.europa.conf", "uefa.nations",
]


def norm(s: str) -> str:
    return unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()


def fetch_json(url: str):
    r = requests.get(url, headers=HEADERS, timeout=20)
    r.raise_for_status()
    return r.json()


def list_football_scoreboard(date_str: str, leagues: list, team_filter: str = ""):
    ymd = date_str.replace("-", "")
    tf = norm(team_filter)
    for lg in leagues:
        try:
            data = fetch_json(
                f"https://site.api.espn.com/apis/site/v2/sports/soccer/{lg}/scoreboard?dates={ymd}"
            )
        except Exception:
            continue
        events = data.get("events") or []
        for ev in events:
            name = ev.get("name", "")
            if tf and tf not in norm(name):
                continue
            comp = (ev.get("competitions") or [{}])[0]
            st = (comp.get("status") or {}).get("type", {}).get("shortDetail", "")
            teams = comp.get("competitors") or []
            score_txt = " - ".join(
                f"{t.get('team', {}).get('displayName', '?')} {t.get('score', '-')}"
                for t in sorted(teams, key=lambda x: 0 if x.get("homeAway") == "home" else 1)
            )
            print(f"[{lg:16s}] event={ev.get('id')} | {score_txt} | {st}")


def inspect_football_core(league: str, event_id: str, player_filter: str = ""):
    """Pobiera roster + oficjalne statystyki Opta z ESPN Core (w tym totalTackles i zmienników)."""
    pf = norm(player_filter)
    summary = fetch_json(
        f"https://site.api.espn.com/apis/site/v2/sports/soccer/{league}/summary?event={event_id}"
    )
    header = summary.get("header") or {}
    comp = (header.get("competitions") or [{}])[0]
    teams = comp.get("competitors") or []
    title = " - ".join(
        f"{t.get('team', {}).get('displayName', '?')} {t.get('score', '-')}"
        for t in sorted(teams, key=lambda x: 0 if x.get("homeAway") == "home" else 1)
    )
    print(f"\n=== ESPN Core Opta: {title} ({league} / {event_id}) ===")

    # Key match events (goals, cards, subs)
    for item in summary.get("keyEvents") or []:
        t_type = (item.get("type") or {}).get("text", "")
        clock = (item.get("clock") or {}).get("displayValue", "")
        txt = item.get("text", "")
        if any(k in t_type.lower() for k in ("goal", "card", "penalty", "red")) or (pf and pf in norm(txt)):
            print(f"  [{clock:>5s}] {t_type}: {txt}")

    # Roster + Core API Opta statistics per competitor
    for t in teams:
        tid = t.get("id")
        tname = (t.get("team") or {}).get("displayName", tid)
        roster_url = (
            f"https://sports.core.api.espn.com/v2/sports/soccer/leagues/{league}"
            f"/events/{event_id}/competitions/{event_id}/competitors/{tid}/roster"
        )
        try:
            roster = fetch_json(roster_url)
        except Exception as e:
            print(f"  ! Brak rosteru Core dla {tname}: {e}")
            continue

        entries = roster.get("entries") or []
        print(f"\n--- {tname} ({len(entries)} zawodników) ---")
        for en in entries:
            ath_ref = (en.get("athlete") or {}).get("$ref")
            disp = en.get("displayName") or ""
            if not disp and ath_ref:
                try:
                    disp = fetch_json(ath_ref).get("displayName", "")
                except Exception:
                    disp = en.get("playerId", "?")
            if pf and pf not in norm(disp):
                continue

            starter = en.get("starter", False)
            sub_in = en.get("subbedIn", False)
            sub_out = en.get("subbedOut", False)
            did_play = en.get("didNotPlay", False)

            stats_map = {}
            stats_ref = (en.get("statistics") or {}).get("$ref")
            if stats_ref and not did_play:
                try:
                    sdata = fetch_json(stats_ref)
                    for cat in (sdata.get("splits") or {}).get("categories") or []:
                        for st in cat.get("stats") or []:
                            stats_map[st.get("name")] = st.get("value")
                except Exception:
                    pass

            role = "XI" if starter else ("SUB" if sub_in else "DNP")
            sub_flag = " [ZMIENIONY]" if sub_out else ""
            g = int(stats_map.get("totalGoals", 0) or 0)
            a = int(stats_map.get("goalAssists", 0) or 0)
            sh = int(stats_map.get("totalShots", 0) or 0)
            sot = int(stats_map.get("shotsOnTarget", 0) or 0)
            tkl = int(stats_map.get("totalTackles", 0) or 0)
            fls = int(stats_map.get("foulsCommitted", 0) or 0)
            yc = int(stats_map.get("yellowCards", 0) or 0)
            rc = int(stats_map.get("redCards", 0) or 0)
            sv = int(stats_map.get("saves", 0) or 0)
            off = int(stats_map.get("offsides", 0) or 0)
            print(
                f"  {role:3s} | {disp:24s}{sub_flag:12s} | G:{g} A:{a} SH:{sh} SOT:{sot} "
                f"TKL:{tkl} FLS:{fls} YC:{yc} RC:{rc} SV:{sv} OFF:{off}"
            )


def list_nba(date_str: str, player_filter: str = ""):
    ymd = date_str.replace("-", "")
    pf = norm(player_filter)
    data = fetch_json(
        f"https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates={ymd}"
    )
    events = data.get("events") or []
    print(f"NBA {date_str}: znaleziono {len(events)} meczów.")
    for ev in events:
        eid = ev.get("id")
        comp = (ev.get("competitions") or [{}])[0]
        st = (comp.get("status") or {}).get("type", {}).get("shortDetail", "")
        teams = comp.get("competitors") or []
        score_txt = " - ".join(
            f"{t.get('team', {}).get('abbreviation', '?')} {t.get('score', '-')}"
            for t in sorted(teams, key=lambda x: 0 if x.get("homeAway") == "away" else 1)
        )
        print(f"  event={eid} | {score_txt} | {st}")
        if pf:
            summ = fetch_json(
                f"https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event={eid}"
            )
            for bx in (summ.get("boxscore") or {}).get("players") or []:
                t_abbr = (bx.get("team") or {}).get("abbreviation", "?")
                for grp in bx.get("statistics") or []:
                    labels = grp.get("labels") or []
                    for ath in grp.get("athletes") or []:
                        name = (ath.get("athlete") or {}).get("displayName", "")
                        if pf in norm(name):
                            vals = dict(zip(labels, ath.get("stats") or []))
                            print(
                                f"    {t_abbr} | {name:24s} | PTS:{vals.get('PTS','-')} "
                                f"REB:{vals.get('REB','-')} AST:{vals.get('AST','-')} "
                                f"3PT:{vals.get('3PT','-')} MIN:{vals.get('MIN','-')}"
                            )


def main():
    ap = argparse.ArgumentParser(description="Weryfikacja meczów piłki nożnej (ESPN/Opta) i NBA")
    ap.add_argument("--sport", choices=["football", "nba"], required=True)
    ap.add_argument("--date", help="Data YYYY-MM-DD")
    ap.add_argument("--league", default="eng.1", help="Kod ligi ESPN dla piłki (np. eng.1, esp.1, ita.1, uefa.champions)")
    ap.add_argument("--all-leagues", action="store_true", help="Przeszukaj 20 popularnych lig piłkarskich naraz")
    ap.add_argument("--team", default="", help="Filtr nazwy drużyny")
    ap.add_argument("--event", help="ID meczu ESPN do szczegółowych statystyk Opta")
    ap.add_argument("--core-stats", action="store_true", help="Pobierz szczegółowe statystyki graczy z ESPN Core Opta")
    ap.add_argument("--player", default="", help="Filtr nazwiska zawodnika")
    args = ap.parse_args()

    if args.sport == "nba":
        if not args.date:
            ap.error("Dla NBA podaj --date YYYY-MM-DD.")
        list_nba(args.date, args.player)
        return

    if args.event and args.core_stats:
        inspect_football_core(args.league, args.event, args.player)
        return

    if not args.date:
        ap.error("Podaj --date YYYY-MM-DD albo --event <ID> --core-stats.")

    leagues = COMMON_FOOTBALL_LEAGUES if args.all_leagues else [args.league]
    list_football_scoreboard(args.date, leagues, args.team)


if __name__ == "__main__":
    main()
