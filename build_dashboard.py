#!/usr/bin/env python3
"""
Tipster Audit Kit — Generator statycznego dashboardu (single-tipster i katalog wielotyperowy).

Przykłady:
  python build_dashboard.py                       # Buduje wszystkie audyty z audits/ do dist/
  python build_dashboard.py --demo                # Buduje fikcyjne demo z examples/ (2 typerów)
  python build_dashboard.py --demo --single demo_alfa  # Tryb pojedynczego typera
"""

import argparse
import csv
import json
import os
import re
import shutil
import sys
import unicodedata
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

try:
    from PIL import Image
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

sys.stdout.reconfigure(encoding="utf-8")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
TEMPLATE_PATH = os.path.join(BASE_DIR, "template", "index.html")

STAKING_MODELS = [
    {
        "key": "variant_b",
        "short": "Wariant B (Drabiny)",
        "name": "Wariant B (drabiny bramkowe)",
        "badge": "Domyślny",
        "short_rule": "2+ gole: 0,25j · 3+ gole: 0,15j · reszta: 1j",
        "formula": "Zwykłe typy i 1 gol = 1,00j · 2+ gole = 0,25j · 3+ gole = 0,15j",
        "why": "Główny, sprawiedliwy model audytu: obniża stawki na wysokie szczeble drabin strzelców (2+ i 3+ gole), a pozostałe zakłady liczy równo po 1j.",
        "rules": [
            {"stake": "1,00 j", "title": "Standardowe typy i 1 gol", "desc": "Single, statystyki graczy (odbiory, faule, strzały, kartki, punkty), overy, AKO i BetBuildery.", "color": "zinc"},
            {"stake": "0,25 j", "title": "Drabina: strzelec 2+ gole", "desc": "Pojedynczy zakład na to, że dany zawodnik strzeli minimum 2 bramki w meczu.", "color": "amber"},
            {"stake": "0,15 j", "title": "Drabina: strzelec 3+ gole", "desc": "Pojedynczy zakład na hat-trick zawodnika (minimum 3 bramki w meczu).", "color": "purple"},
        ],
    },
    {
        "key": "flat",
        "short": "Płasko 1j",
        "name": "Płaska stawka 1,00 j na wszystko",
        "badge": "Benchmark",
        "short_rule": "Każdy kupon dokładnie za 1,00j",
        "formula": "Każdy kupon = 1,00j (niezależnie od kursu i rodzaju zakładu)",
        "why": "Najprostszy punkt odniesienia „1 kupon = 1 jednostka” bez żadnego ręcznego ważenia stawek.",
        "rules": [
            {"stake": "1,00 j", "title": "Wszystkie kupony bez wyjątku", "desc": "Zero wyjątków i ręcznych progów — każdy publiczny typ liczony jest identyczną stawką 1,00j.", "color": "zinc"},
        ],
    },
    {
        "key": "odds_3",
        "short": "Kursy (3 progi)",
        "name": "Progi kursowe: 3 stopnie (<5 / 5–15 / 15+)",
        "badge": "Kursowy",
        "short_rule": "<5: 1j · 5–15: 0,25j · 15+: 0,15j",
        "formula": "Kurs <5,00 = 1,00j · 5,00–14,99 = 0,25j · ≥15,00 = 0,15j",
        "why": "Sprawdza scenariusz obniżania stawek na WSZYSTKIE wysokie kursy (od 5,00 wzwyż), nie tylko drabiny bramkowe.",
        "rules": [
            {"stake": "1,00 j", "title": "Kurs poniżej 5,00", "desc": "Standardowe single, statystyki zawodników, overy i niskie AKO.", "color": "zinc"},
            {"stake": "0,25 j", "title": "Kurs od 5,00 do 14,99", "desc": "Podwyższone kursy: wyższe linie, czerwone kartki, wysokie AKO.", "color": "amber"},
            {"stake": "0,15 j", "title": "Kurs 15,00 i wyżej", "desc": "Longshoty: 3+ gole, wysokie BetBuildery i taśmy.", "color": "purple"},
        ],
    },
    {
        "key": "odds_4",
        "short": "Kursy (4 progi)",
        "name": "Progi kursowe: 4 stopnie (<6 / 6–15 / 15–30 / 30+)",
        "badge": "4 progi",
        "short_rule": "<6: 1j · 6–15: 0,5j · 15–30: 0,25j · 30+: 0,1j",
        "formula": "<6,00 = 1,00j · 6,00–14,99 = 0,50j · 15,00–29,99 = 0,25j · ≥30,00 = 0,10j",
        "why": "Łagodniejsze, 4-stopniowe schodzenie ze stawką (100 → 50 → 25 → 10 zł przy 1j = 100 zł).",
        "rules": [
            {"stake": "1,00 j", "title": "Kurs poniżej 6,00", "desc": "Główne typy dnia, single i podstawowe kupony kombinacyjne.", "color": "zinc"},
            {"stake": "0,50 j", "title": "Kurs 6,00 – 14,99", "desc": "Pół stawki na średnio-wysokie kursy.", "color": "sky"},
            {"stake": "0,25 j", "title": "Kurs 15,00 – 29,99", "desc": "Ćwierć stawki na wysokie kursy i mocne kombinacje.", "color": "amber"},
            {"stake": "0,10 j", "title": "Kurs 30,00 i wyżej", "desc": "1/10 stawki na ekstremalne longshoty.", "color": "purple"},
        ],
    },
    {
        "key": "variant_b_high",
        "short": "Hybryda (B + kursy)",
        "name": "Wariant B + wysokie kursy (najłagodniejszy)",
        "badge": "Hybryda",
        "short_rule": "2+G / 5–15: 0,25j · 3+G / 15+: 0,15j",
        "formula": "3+G lub kurs ≥15 = 0,15j · 2+G lub kurs 5–14,99 = 0,25j · reszta = 1,00j",
        "why": "Łączy Wariant B z progami kursowymi, tnąc stawkę zarówno na drabiny 2+/3+ gole, jak i na wszystkie kursy od 5,00 wzwyż.",
        "rules": [
            {"stake": "1,00 j", "title": "Zwykłe typy z kursem < 5,00", "desc": "Standardowe single, statystyki, kartki, overy i AKO poniżej @5,00.", "color": "zinc"},
            {"stake": "0,25 j", "title": "2+ gole LUB kurs 5,00 – 14,99", "desc": "Każdy typ 2+ gole oraz dowolny kupon z przedziału 5,00–14,99.", "color": "amber"},
            {"stake": "0,15 j", "title": "3+ gole LUB kurs ≥ 15,00", "desc": "Każdy typ na hat-trick oraz dowolny kupon z kursem 15,00+.", "color": "purple"},
        ],
    },
]

ODDS_BUCKETS = [
    ("lt2",   "< 2,00",        0.0,   2.0),
    ("2_3",   "2,00 – 2,99",   2.0,   3.0),
    ("3_5",   "3,00 – 4,99",   3.0,   5.0),
    ("5_10",  "5,00 – 9,99",   5.0,  10.0),
    ("10_15", "10,00 – 14,99", 10.0, 15.0),
    ("15_30", "15,00 – 29,99", 15.0, 30.0),
    ("30p",   "30,00+",        30.0, 99999.0),
]

MARKET_DEFS = [
    ("goalscorers",  "Strzelcy goli (1+/2+/3+)"),
    ("player_stats", "Statystyki graczy (pkt / odbiory / strzały)"),
    ("goals_totals", "Overy / linie bramkowe"),
    ("ako",          "AKO / Dubel / Trebel"),
    ("betbuilder",   "BetBuilder / Kombinacje"),
    ("cards",        "Kartki (żółte i czerwone)"),
    ("other",        "Pozostałe rynki"),
]

NON_PLAYER_TOKENS = {
    "rzut", "karny", "btts", "ako", "double", "dubel", "trebel", "powyzej", "ponizej", "over", "under",
    "obie", "druzyny", "gospodarze", "goscie", "mecz", "liczba", "czerwona", "zolta", "kartka", "polowa",
    "tercja", "wygrana", "remis", "handicap", "strzeli", "gola", "gole", "goli", "asysta", "punkt",
}


def strip_accents(s: str) -> str:
    return unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode()


def resolve_tax_mult(cp: dict, cfg: dict) -> float:
    if cp.get("tax_mult") is not None:
        return float(cp["tax_mult"])
    bm = (cp.get("bookmaker") or "").lower()
    bt = (cp.get("bet_type") or "").lower()
    sel = (cp.get("selection") or "").lower()
    notes = (cp.get("notes") or "").lower()
    if "bez podatku" in notes:
        return 1.0
    if "betclic" in bm:
        is_ako = bt == "ako" or any(k in sel for k in ("ako", "dubel", "double:", "taśma", " + ", " | "))
        if is_ako:
            return float(cfg.get("betclic_ako_tax_mult", 1.0))
        return float(cfg.get("betclic_solo_tax_mult", 0.94))
    return 0.88


def infer_ladder_level(cp: dict, bets: list) -> int:
    if cp.get("ladder_level") is not None:
        return int(cp["ladder_level"])
    if cp.get("is_ladder_2_3_goal") is not None:
        return int(cp["is_ladder_2_3_goal"])
    bt = (cp.get("bet_type") or "").lower()
    if len(bets) > 1 or any(k in bt for k in ("builder", "ako", "dubel", "trebel")):
        return 0
    txt = " ".join(f"{b.get('market', '')} {b.get('selection', '')}" for b in bets).lower()
    if any(k in txt for k in ("asyst", "punkt", "pkt", "kartk", "faul", "odbi", "odb.", "strza", "btts", "bb:", "w meczu", "drużyn", "druzyn", "obie", "over ", "under ")):
        return 0
    if re.search(r"\b3\+\s*gol|\bhat-?trick|zawodnik.*liczba goli.*powy[zż]ej\s*2[.,]5", txt):
        return 3
    if re.search(r"\b2\+\s*gol|zawodnik.*liczba goli.*powy[zż]ej\s*1[.,]5", txt):
        return 2
    if any(k in txt for k in ("strzeli", "strzelec", "goalscorer")):
        return 1
    return 0


def infer_market_group(cp: dict, bets: list, ladder_lvl: int) -> str:
    if cp.get("market_group"):
        return cp["market_group"]
    bt = (cp.get("bet_type") or "").lower()
    txt = " ".join(f"{b.get('market', '')} {b.get('selection', '')}" for b in bets).lower()
    if "builder" in bt or txt.startswith("bb:") or "betbuilder" in txt:
        return "betbuilder"
    if len(bets) > 1 or any(k in bt for k in ("ako", "dubel", "trebel")) or txt.startswith("ako") or txt.startswith("double:"):
        return "ako"
    if any(k in txt for k in ("kartk", "kartek", "czerwon", "żółt", "zolt", "card")):
        return "cards"
    if any(k in txt for k in ("odbi", "odb.", "tackl", "faul", "foul", "strza", "strz.", "shot", "celn", "sot", "asyst", "assist", "punkt", "kanadyj", "obron", "save", "spalon", "offsid", "zbiórk", "zbiork", "g/a")):
        return "player_stats"
    if ladder_lvl in (1, 2, 3) or any(k in txt for k in ("strzeli", "strzelec", "hat-trick", "2+ gole", "3+ gole", "goalscorer")):
        return "goalscorers"
    if any(k in txt for k in ("liczba goli", "powyżej", "powyzej", "poniżej", "ponizej", "over ", "under ", "btts", "obie drużyn", "bramk")):
        return "goals_totals"
    return "other"


def extract_single_player(bets: list):
    if len(bets) != 1:
        return None
    sel = (bets[0].get("selection") or "").strip()
    sl = sel.lower()
    if not sel or sl.startswith("ako") or sl.startswith("double:") or "rzut karny" in sl or "btts" in sl:
        return None
    s = re.sub(r"^BB:\s*", "", sel, flags=re.I).strip()
    s = re.sub(r"\([^)]*\)", " ", s)
    cut = r"\s+(?:powy[zż]ej|poni[zż]ej|over|under|otrzyma|kartk|strzeli|zaliczy|g/a|gol\b|bramk|punkt|asyst|\d+\+|\d+[.,]\d+|\>\s*\d|\<\s*\d)"
    head = re.split(cut, s, maxsplit=1, flags=re.I)[0].strip(" -,:;.+")
    if not head or "+" in head or "&" in head:
        return None
    toks = [t for t in re.split(r"\s+", head) if t]
    if len(toks) < 1 or len(toks) > 3:
        return None
    norm_toks = [strip_accents(t).lower().replace(".", "") for t in toks]
    if any(nt in NON_PLAYER_TOKENS for nt in norm_toks):
        return None
    if len(toks) == 1 and len(norm_toks[0]) < 4:
        return None
    sur_raw = toks[-1]
    sur_norm = strip_accents(sur_raw).lower().replace("-", "").replace("'", "")
    first_init = strip_accents(toks[0]).lower().replace(".", "")[:1] if len(toks) >= 2 else ""
    return (first_init, sur_norm), head, sur_raw


def stake_for_model(cp: dict, model: str = "variant_b") -> float:
    odds = float(cp.get("total_odds") or 1.0)
    lvl = int(cp.get("ladder_level") or 0)
    if model == "flat":
        return 1.0
    if model == "odds_3":
        return 1.0 if odds < 5.0 else (0.25 if odds < 15.0 else 0.15)
    if model == "odds_4":
        return 1.0 if odds < 6.0 else (0.5 if odds < 15.0 else (0.25 if odds < 30.0 else 0.1))
    if model == "variant_b_high":
        return 0.15 if (lvl == 3 or odds >= 15.0) else (0.25 if (lvl == 2 or odds >= 5.0) else 1.0)
    return 0.25 if lvl == 2 else (0.15 if lvl == 3 else 1.0)


def calc_coupon(cp: dict, model: str = "variant_b", tax_mode: str = "real") -> dict:
    stake = stake_for_model(cp, model)
    st = cp.get("status")
    odds = float(cp.get("total_odds") or 1.0)
    mult = 1.0 if tax_mode == "zero" else float(cp.get("tax_mult", 0.88))
    if st == "LOST":
        profit = -stake
    elif st == "WON":
        profit = round((odds * stake * mult) - stake, 3)
    else:
        profit = 0.0
    return {"stake": stake, "profit": profit}


def calc_metrics(coupons: list, model: str = "variant_b", tax_mode: str = "real") -> dict:
    total = len(coupons)
    won = sum(1 for c in coupons if c["status"] == "WON")
    lost = sum(1 for c in coupons if c["status"] == "LOST")
    pending = sum(1 for c in coupons if c["status"] == "PENDING")
    void = sum(1 for c in coupons if c["status"] == "VOID")
    settled = won + lost
    win_rate = (won / settled * 100) if settled else 0.0
    stake = profit = 0.0
    for c in coupons:
        if c["status"] in ("WON", "LOST"):
            fin = calc_coupon(c, model, tax_mode)
            stake += fin["stake"]
            profit += fin["profit"]
    yld = (profit / stake * 100) if stake else 0.0
    max_wo = max((float(c["total_odds"] or 0) for c in coupons if c["status"] == "WON"), default=0.0)
    avg_wo = (sum(float(c["total_odds"] or 0) for c in coupons if c["status"] == "WON") / won) if won else 0.0
    return {
        "total": total, "won": won, "lost": lost, "pending": pending, "void": void, "settled": settled,
        "win_rate": round(win_rate, 1),
        "total_stake": round(stake, 3),
        "total_profit": round(profit, 3),
        "yield_val": round(yld, 2),
        "max_win_odds": round(max_wo, 2),
        "avg_win_odds": round(avg_wo, 2),
    }


def build_risk(coupons: list, daily_history: list) -> dict:
    max_loss = cur_loss = 0
    for c in coupons:
        if c["status"] == "LOST":
            cur_loss += 1
            max_loss = max(max_loss, cur_loss)
        elif c["status"] == "WON":
            cur_loss = 0
    max_red = cur_red = red_days = 0
    peak = -1e9
    max_dd = 0.0
    for d in daily_history:
        if d["profit"] < 0:
            red_days += 1
            cur_red += 1
            max_red = max(max_red, cur_red)
        elif d["profit"] > 0:
            cur_red = 0
        if d["cum_profit"] > peak:
            peak = d["cum_profit"]
        dd = d["cum_profit"] - peak
        if dd < max_dd:
            max_dd = dd
    n_days = len(daily_history)
    return {
        "max_loss_streak": max_loss,
        "max_red_days": max_red,
        "max_drawdown": round(max_dd, 2),
        "red_days": red_days,
        "total_days": n_days,
        "red_days_pct": round(red_days / n_days * 100, 1) if n_days else 0.0,
    }


def build_model_stats(coupons: list, source_defs: list, sports: list, model: str, tax_mode: str) -> dict:
    overall = calc_metrics(coupons, model, tax_mode)
    overall["by_sport"] = {
        sp: calc_metrics([c for c in coupons if c.get("category") == sp], model, tax_mode)
        for sp in sports
    }
    overall["by_source"] = [
        {"key": sd["key"], "label": sd["label"], **calc_metrics([c for c in coupons if c.get("source_key") == sd["key"]], model, tax_mode)}
        for sd in source_defs
    ]
    bms = sorted({c.get("bookmaker") or "Superbet" for c in coupons})
    overall["by_bookmaker"] = sorted(
        [{"name": bm, **calc_metrics([c for c in coupons if (c.get("bookmaker") or "Superbet") == bm], model, tax_mode)} for bm in bms],
        key=lambda x: -x["total"],
    )
    overall["by_odds"] = [
        {"key": k, "label": lbl, "min": lo, "max": hi, **calc_metrics([c for c in coupons if lo <= float(c.get("total_odds") or 0) < hi], model, tax_mode)}
        for k, lbl, lo, hi in ODDS_BUCKETS
    ]
    mkts = []
    for k, lbl in MARKET_DEFS:
        sub = [c for c in coupons if c.get("market_group") == k]
        if sub:
            mkts.append({"key": k, "label": lbl, **calc_metrics(sub, model, tax_mode)})
    mkts.sort(key=lambda x: -x["total"])
    overall["by_market"] = mkts

    by_p = defaultdict(list)
    disp_cnt = defaultdict(Counter)
    sur_map = {}
    for c in coupons:
        pi = c.get("_player_info")
        if pi:
            key, disp, sur = pi
            by_p[key].append(c)
            disp_cnt[key][disp] += 1
            sur_map[key] = sur
    top_players = []
    for key, lst in sorted(by_p.items(), key=lambda x: (-len(x[1]), x[0]))[:12]:
        best_name = sorted(disp_cnt[key].items(), key=lambda kv: (-len(kv[0]), -kv[1]))[0][0]
        top_players.append({"name": best_name, "search_key": sur_map[key], **calc_metrics(lst, model, tax_mode)})
    overall["top_players"] = top_players

    by_date = defaultdict(list)
    by_month = defaultdict(list)
    for c in coupons:
        d = c.get("date") or "Brak"
        by_date[d].append(c)
        by_month[d[:7]].append(c)

    daily_history = []
    cum = 0.0
    for d in sorted(by_date.keys()):
        m = calc_metrics(by_date[d], model, tax_mode)
        cum = round(cum + m["total_profit"], 3)
        daily_history.append({
            "date": d, "total": m["total"], "won": m["won"], "lost": m["lost"], "pending": m["pending"],
            "profit": m["total_profit"], "yield_val": m["yield_val"], "cum_profit": cum,
        })

    overall["daily_history"] = daily_history
    overall["by_month"] = [{"month": ym, **calc_metrics(by_month[ym], model, tax_mode)} for ym in sorted(by_month.keys())]
    overall["risk"] = build_risk(coupons, daily_history)
    dates = sorted(by_date.keys())
    overall["min_date"] = dates[0] if dates else ""
    overall["max_date"] = dates[-1] if dates else ""
    return overall


def load_coupons_raw(folder: str) -> list:
    json_path = os.path.join(folder, "coupons.json")
    csv_path = os.path.join(folder, "coupons.csv")
    if os.path.exists(json_path):
        return json.load(open(json_path, "r", encoding="utf-8"))
    if not os.path.exists(csv_path):
        return []
    raw_text = open(csv_path, "r", encoding="utf-8-sig").read()
    sample = raw_text[:2048]
    delim = ";" if sample.count(";") >= sample.count(",") else ","
    reader = csv.DictReader(raw_text.splitlines(), delimiter=delim)

    def pick(row, *names, default=""):
        low = {k.strip().lower(): (v.strip() if isinstance(v, str) else v) for k, v in row.items() if k}
        for nm in names:
            if nm in low and low[nm] != "":
                return low[nm]
        return default

    def to_float(val, default=1.0):
        try:
            return float(str(val).replace(",", ".").strip())
        except Exception:
            return default

    rows = []
    for idx, r in enumerate(reader, start=1):
        dt = pick(r, "date", "data")
        sel = pick(r, "selection", "typ", "zaklad", "zakład")
        if not dt and not sel:
            continue
        item = {
            "id": int(to_float(pick(r, "id", default=idx), idx)),
            "date": dt,
            "category": pick(r, "category", "sport", "dyscyplina", default="PILKA NOZNA"),
            "bookmaker": pick(r, "bookmaker", "bukmacher", "buk", default="Superbet"),
            "bet_type": pick(r, "bet_type", "rodzaj", default="SOLO"),
            "match": pick(r, "match", "mecz", "zdarzenie", default=""),
            "market": pick(r, "market", "rynek", default=""),
            "selection": sel,
            "total_odds": to_float(pick(r, "total_odds", "odds", "kurs", default="1.0"), 1.0),
            "status": pick(r, "status", "wynik_status", default="PENDING").upper(),
            "evidence": pick(r, "evidence", "wynik", "notatka", "notes", default=""),
            "image_name": pick(r, "image_name", "screen", default=""),
            "tweet_url": pick(r, "tweet_url", "link", "url", default=""),
            "tier": pick(r, "tier", "poziom", default="MAIN"),
            "source_key": pick(r, "source_key", "zrodlo", "źródło", default=""),
        }
        ll = pick(r, "ladder_level", "drabina", default="")
        if ll != "":
            item["ladder_level"] = int(to_float(ll, 0))
        tm = pick(r, "tax_mult", "mnoznik_podatku", default="")
        if tm != "":
            item["tax_mult"] = to_float(tm, 0.88)
        rows.append(item)
    return rows


def load_tipster(folder: str):
    slug = os.path.basename(folder)
    cfg_path = os.path.join(folder, "config.json")
    if os.path.exists(cfg_path):
        cfg = json.load(open(cfg_path, "r", encoding="utf-8"))
    else:
        pretty = slug.replace("_", " ").replace("-", " ").title()
        cfg = {
            "id": slug,
            "name": pretty,
            "handle": f"@{slug}",
            "initials": slug[:2].upper(),
            "specialty": "Dziennik zakładów / własny audyt CSV",
            "sources_desc": "Zestawienie typów zaimportowane z pliku CSV / JSON.",
            "sources_section_title": "Podział typów",
            "tax_badge_real": "Podatek: 12% · Betclic SOLO 6% / AKO 0%",
            "betclic_solo_tax_mult": 0.94,
            "betclic_ako_tax_mult": 1.0,
        }
    raw = load_coupons_raw(folder)
    source_defs = cfg.get("source_defs") or [{"key": "main", "label": "Typy główne"}, {"key": "risky", "label": "Opcje ryzykowne"}]
    default_src = source_defs[0]["key"]

    coupons = []
    for idx, r in enumerate(raw, start=1):
        cid = int(r.get("id") or idx)
        odds = float(r.get("total_odds") or r.get("odds") or 1.0)
        bets = r.get("bets")
        if not bets:
            bets = [{
                "id": cid,
                "match": r.get("match") or "",
                "market": r.get("market") or r.get("bet_type") or "Typ",
                "selection": r.get("selection") or "",
                "odds": odds,
                "status": r.get("status") or "PENDING",
                "result_details": r.get("evidence") or "",
            }]
        tid = str(r.get("tweet_id") or "")
        handle_clean = (cfg.get("handle") or "").lstrip("@")
        turl = r.get("tweet_url") or (f"https://x.com/{handle_clean}/status/{tid}" if (tid and handle_clean) else "")
        src_key = r.get("source_key")
        if not src_key:
            tier = (r.get("tier") or "").upper()
            if tier == "RISKY" and any(s["key"] == "risky" for s in source_defs):
                src_key = "risky"
            else:
                src_key = default_src

        cp = {
            "id": cid,
            "date": r["date"],
            "category": (r.get("category") or "PILKA NOZNA").upper(),
            "tweet_url": turl,
            "image_name": (r.get("image_name") or "").strip(),
            "bookmaker": r.get("bookmaker") or "Superbet",
            "bet_type": (r.get("bet_type") or "SOLO").upper(),
            "total_odds": odds,
            "status": (r.get("status") or "PENDING").upper(),
            "source_key": src_key,
            "tier": (r.get("tier") or "").upper(),
            "notes": r.get("notes") or "",
            "bets": bets,
        }
        cp["tax_mult"] = resolve_tax_mult({**r, **cp}, cfg)
        cp["ladder_level"] = infer_ladder_level(r, bets)
        cp["market_group"] = infer_market_group(r, bets, cp["ladder_level"])
        cp["_player_info"] = extract_single_player(bets)
        fin = calc_coupon(cp, cfg.get("default_model", "variant_b"), "real")
        cp["stake"] = fin["stake"]
        cp["profit_loss"] = fin["profit"]
        coupons.append(cp)

    coupons.sort(key=lambda x: (x["date"], x["id"]))
    sports_present = sorted({c["category"] for c in coupons}, key=lambda x: ("PILKA NOZNA", "HOKEJ", "KOSZYKOWKA", "TENIS", "INNE").index(x) if x in ("PILKA NOZNA", "HOKEJ", "KOSZYKOWKA", "TENIS", "INNE") else 99)
    return cfg, coupons, source_defs, sports_present


def export_images(src_img_dir: str, dst_img_dir: str, img_names: set) -> tuple:
    os.makedirs(dst_img_dir, exist_ok=True)
    if not os.path.isdir(src_img_dir) or not img_names:
        return "orig", 0

    def process_one(fname):
        src = os.path.join(src_img_dir, fname)
        if not os.path.exists(src):
            return False
        if HAS_PIL:
            stem = os.path.splitext(fname)[0]
            dst = os.path.join(dst_img_dir, stem + ".webp")
            try:
                with Image.open(src) as im:
                    im = im.convert("RGB")
                    w, h = im.size
                    if w > 820:
                        im = im.resize((820, int(h * 820 / w)), Image.Resampling.LANCZOS)
                    im.save(dst, "WEBP", quality=75, method=4)
                return True
            except Exception:
                return False
        shutil.copy2(src, os.path.join(dst_img_dir, fname))
        return True

    with ThreadPoolExecutor(max_workers=8) as ex:
        ok = sum(1 for r in ex.map(process_one, sorted(img_names)) if r)
    return ("webp" if HAS_PIL else "orig"), ok


def pack_hub_models(mdict: dict) -> dict:
    out = {}
    for m in STAKING_MODELS:
        k = m["key"]
        ms = mdict[k]
        hist = ms.get("daily_history") or []
        months = ms.get("by_month") or []
        nd = len(hist)
        out[k] = {
            "total": ms["total"], "won": ms["won"], "lost": ms["lost"], "void": ms["void"], "pending": ms["pending"],
            "win_rate": ms["win_rate"], "total_stake": ms["total_stake"], "total_profit": ms["total_profit"],
            "yield_val": ms["yield_val"], "avg_win_odds": ms["avg_win_odds"], "max_win_odds": ms["max_win_odds"],
            "avg_per_day": round(ms["total"] / nd, 1) if nd else 0.0,
            "months_plus": sum(1 for x in months if x["total_profit"] > 0),
            "months_total": len(months),
            "green_days": sum(1 for d in hist if d["profit"] > 0),
            "red_days": sum(1 for d in hist if d["profit"] < 0),
            "total_days": nd,
            "max_drawdown": ms["risk"]["max_drawdown"],
            "max_loss_streak": ms["risk"]["max_loss_streak"],
            "sparkline": [round(d["cum_profit"], 2) for d in hist],
        }
    return out


def main():
    ap = argparse.ArgumentParser(description="Tipster Audit Kit — builder dashboardu statycznego")
    ap.add_argument("--input", default=os.path.join(BASE_DIR, "audits"), help="Folder z podfolderami audytów (domyślnie audits/)")
    ap.add_argument("--demo", action="store_true", help="Zbuduj wbudowane fikcyjne demo z examples/")
    ap.add_argument("--single", default="", help="Zbuduj wyłącznie jeden wskazany folder typera (np. demo_alfa)")
    ap.add_argument("--out", default=os.path.join(BASE_DIR, "dist"), help="Folder wyjściowy (domyślnie dist/)")
    args = ap.parse_args()

    src_root = os.path.join(BASE_DIR, "examples") if args.demo else args.input
    if not os.path.isdir(src_root):
        print(f"BŁĄD: Folder źródłowy nie istnieje: {src_root}")
        sys.exit(1)

    slugs = sorted(
        d for d in os.listdir(src_root)
        if os.path.isdir(os.path.join(src_root, d))
        and (
            os.path.exists(os.path.join(src_root, d, "coupons.json"))
            or os.path.exists(os.path.join(src_root, d, "coupons.csv"))
        )
    )
    if args.single:
        if args.single not in slugs:
            print(f"BŁĄD: Nie znaleziono typera '{args.single}' w {src_root}. Dostępne: {slugs}")
            sys.exit(1)
        slugs = [args.single]

    if not slugs:
        print(f"Brak audytów w {src_root}. Dodaj folder z config.json + coupons.json lub użyj --demo.")
        sys.exit(1)

    out_dir = args.out
    data_dir = os.path.join(out_dir, "data")
    kupony_root = os.path.join(out_dir, "kupony")
    if os.path.exists(data_dir):
        shutil.rmtree(data_dir)
    os.makedirs(data_dir, exist_ok=True)
    os.makedirs(kupony_root, exist_ok=True)

    tipsters_hub = []
    all_min_dates = []
    all_max_dates = []

    for slug in slugs:
        tdir = os.path.join(src_root, slug)
        cfg, coupons, source_defs, sports = load_tipster(tdir)
        tid = cfg.get("id") or slug
        def_model = cfg.get("default_model") or "variant_b"

        base = build_model_stats(coupons, source_defs, sports, def_model, "real")
        base["staking_models"] = STAKING_MODELS
        base["source_defs"] = source_defs
        base["sports"] = sports
        base["models"] = {m["key"]: build_model_stats(coupons, source_defs, sports, m["key"], "real") for m in STAKING_MODELS}
        base["models_zero_tax"] = {m["key"]: build_model_stats(coupons, source_defs, sports, m["key"], "zero") for m in STAKING_MODELS}

        settled = sum(1 for c in coupons if c["status"] in ("WON", "LOST"))
        void_cnt = sum(1 for c in coupons if c["status"] == "VOID")
        pending_cnt = sum(1 for c in coupons if c["status"] == "PENDING")
        with_screen = sum(1 for c in coupons if c["image_name"])
        with_url = sum(1 for c in coupons if c["tweet_url"])

        base["audit_meta"] = {
            "updated_at": datetime.now().strftime("%d.%m.%Y, %H:%M"),
            "min_date": base["min_date"],
            "max_date": base["max_date"],
            "total_days": len(base["daily_history"]),
            "total_coupons": len(coupons),
            "settled_coupons": settled,
            "void_coupons": void_cnt,
            "pending_coupons": pending_cnt,
            "with_screenshots": with_screen,
            "with_source_url": with_url,
            "settled_pct": round((settled + void_cnt) / len(coupons) * 100, 2) if coupons else 100.0,
        }

        img_names = {c["image_name"] for c in coupons if c["image_name"]}
        img_ext, img_ok = export_images(os.path.join(tdir, "images"), os.path.join(kupony_root, tid), img_names)

        out_tdir = os.path.join(data_dir, tid)
        os.makedirs(out_tdir, exist_ok=True)
        with open(os.path.join(out_tdir, "stats.json"), "w", encoding="utf-8") as f:
            json.dump(base, f, ensure_ascii=False, separators=(",", ":"))

        compact_cps = [
            {k: v for k, v in cp.items() if k != "_player_info"}
            for cp in reversed(coupons)
        ]
        with open(os.path.join(out_tdir, "coupons.json"), "w", encoding="utf-8") as f:
            json.dump(compact_cps, f, ensure_ascii=False, separators=(",", ":"))

        if base["min_date"]:
            all_min_dates.append(base["min_date"])
        if base["max_date"]:
            all_max_dates.append(base["max_date"])

        tipsters_hub.append({
            "id": tid,
            "name": cfg.get("name") or tid,
            "handle": cfg.get("handle") or f"@{tid}",
            "initials": (cfg.get("initials") or tid[:2]).upper()[:2],
            "x_url": cfg.get("x_url") or "",
            "specialty": cfg.get("specialty") or "Zakłady sportowe",
            "sources_short": cfg.get("sources_short") or cfg.get("handle") or "",
            "sources_desc": cfg.get("sources_desc") or "Publiczne przedmeczowe typy zweryfikowane na oficjalnych protokołach meczowych.",
            "sources_section_title": cfg.get("sources_section_title") or "Podział źródeł / kategorii",
            "tax_badge_real": cfg.get("tax_badge_real") or "Podatek: 12% · Betclic 6% / 0%",
            "tax_note": cfg.get("tax_note") or "Rozliczono realny polski podatek bukmacherski (12% / 6% / 0%) z przełącznikiem na symulację 0%.",
            "completeness_note": cfg.get("completeness_note") or "100% publicznych przedmeczowych typów z analizowanego okresu bez wycinania porażek.",
            "verification_note": cfg.get("verification_note") or "Weryfikacja na rozliczonych screenach, NHL API, ESPN API / Opta oraz Flashscore.",
            "img_prefix": f"./kupony/{tid}/",
            "img_ext": img_ext,
            "sports": sports,
            "source_defs": source_defs,
            "audit_meta": base["audit_meta"],
            "models": pack_hub_models(base["models"]),
            "models_zero_tax": pack_hub_models(base["models_zero_tax"]),
        })
        print(f"  [OK] {cfg.get('handle', tid):18s} | {len(coupons):4d} kup. | Wariant B: {base['total_profit']:+7.2f} j ({base['yield_val']:+6.2f}%) | screeny: {img_ok}")

    min_d = min(all_min_dates) if all_min_dates else ""
    max_d = max(all_max_dates) if all_max_dates else ""
    if len(min_d) >= 10 and len(max_d) >= 10:
        period_lbl = f"{min_d[8:10]}.{min_d[5:7]} – {max_d[8:10]}.{max_d[5:7]}.{max_d[:4]}"
    else:
        period_lbl = ""

    hub_payload = {
        "updated_at": datetime.now().strftime("%d.%m.%Y, %H:%M"),
        "period_label": period_lbl,
        "mode": "single" if len(tipsters_hub) == 1 else "catalog",
        "is_demo": bool(args.demo),
        "staking_models": STAKING_MODELS,
        "tipsters": tipsters_hub,
    }
    with open(os.path.join(data_dir, "tipsters.json"), "w", encoding="utf-8") as f:
        json.dump(hub_payload, f, ensure_ascii=False, separators=(",", ":"))

    shutil.copy2(TEMPLATE_PATH, os.path.join(out_dir, "index.html"))
    with open(os.path.join(out_dir, ".nojekyll"), "w", encoding="utf-8") as f:
        f.write("")
    with open(os.path.join(out_dir, "vercel.json"), "w", encoding="utf-8") as f:
        json.dump({
            "cleanUrls": True,
            "headers": [
                {"source": "/kupony/(.*)", "headers": [{"key": "Cache-Control", "value": "public, max-age=31536000, immutable"}]},
                {"source": "/data/(.*)", "headers": [{"key": "Cache-Control", "value": "public, max-age=300"}]},
            ],
        }, f, indent=2)

    print(f"\nGotowe! Tryb: {'POJEDYNCZY TYPER' if len(tipsters_hub) == 1 else f'KATALOG ({len(tipsters_hub)} typerów)'}")
    print(f"Zbudowano do: {out_dir}")
    print("Podgląd lokalny: python serve_preview.py")


if __name__ == "__main__":
    main()
