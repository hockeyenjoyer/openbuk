#!/usr/bin/env python3
"""
Walidator integralności danych audytu (audits/<slug>).
Sprawdza schemat config.json i coupons.json, wykrywa duble, błędne kursy,
brakujące dowody rozliczenia, nieistniejące screeny oraz wypisuje podsumowanie 5 modeli.

Użycie:
  python scripts/validate_audit.py audits/<slug>
  python scripts/validate_audit.py examples/demo_alfa
"""

import csv
import json
import os
import re
import sys
from collections import Counter

sys.stdout.reconfigure(encoding="utf-8")

VALID_STATUSES = {"WON", "LOST", "VOID", "PENDING"}
VALID_CATEGORIES = {"PILKA NOZNA", "HOKEJ", "KOSZYKOWKA", "TENIS", "INNE"}
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def stake_for(odds: float, lvl: int, model: str) -> float:
    if model == "flat":
        return 1.0
    if model == "odds_3":
        return 1.0 if odds < 5.0 else (0.25 if odds < 15.0 else 0.15)
    if model == "odds_4":
        return 1.0 if odds < 6.0 else (0.5 if odds < 15.0 else (0.25 if odds < 30.0 else 0.1))
    if model == "variant_b_high":
        return 0.15 if (lvl == 3 or odds >= 15.0) else (0.25 if (lvl == 2 or odds >= 5.0) else 1.0)
    return 0.25 if lvl == 2 else (0.15 if lvl == 3 else 1.0)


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


def validate_folder(folder: str) -> int:
    errors = []
    warnings = []

    cfg_path = os.path.join(folder, "config.json")
    cp_json = os.path.join(folder, "coupons.json")
    cp_csv = os.path.join(folder, "coupons.csv")
    img_dir = os.path.join(folder, "images")

    if not os.path.exists(cp_json) and not os.path.exists(cp_csv):
        print(f"BŁĄD: Brak pliku coupons.json ani coupons.csv w {folder}")
        return 1

    if os.path.exists(cfg_path):
        cfg = json.load(open(cfg_path, "r", encoding="utf-8"))
    else:
        slug = os.path.basename(os.path.normpath(folder))
        cfg = {"id": slug, "name": slug, "handle": f"@{slug}", "initials": slug[:2].upper()}
        warnings.append("Brak config.json — użyto domyślnej konfiguracji z nazwy folderu (ok dla szybkiego CSV).")

    if os.path.exists(cp_json):
        coupons = json.load(open(cp_json, "r", encoding="utf-8"))
    else:
        raw_text = open(cp_csv, "r", encoding="utf-8-sig").read()
        delim = ";" if raw_text[:2048].count(";") >= raw_text[:2048].count(",") else ","
        coupons = []
        for idx, r in enumerate(csv.DictReader(raw_text.splitlines(), delimiter=delim), start=1):
            low = {k.strip().lower(): (v.strip() if isinstance(v, str) else v) for k, v in r.items() if k}
            dt = low.get("date") or low.get("data") or ""
            sel = low.get("selection") or low.get("typ") or ""
            if not dt and not sel:
                continue
            odds_raw = (low.get("total_odds") or low.get("odds") or low.get("kurs") or "0").replace(",", ".")
            coupons.append({
                "id": int(float(low.get("id") or idx)),
                "date": dt,
                "category": (low.get("category") or low.get("sport") or "PILKA NOZNA").upper(),
                "bookmaker": low.get("bookmaker") or low.get("bukmacher") or "Superbet",
                "bet_type": (low.get("bet_type") or "SOLO").upper(),
                "selection": sel,
                "total_odds": float(odds_raw or 0),
                "status": (low.get("status") or "PENDING").upper(),
                "evidence": low.get("evidence") or low.get("wynik") or low.get("notatka") or "",
                "image_name": low.get("image_name") or low.get("screen") or "",
            })

    for req in ("id", "name", "handle", "initials"):
        if not (cfg.get(req) or "").strip():
            errors.append(f"config.json: brak wymaganego pola '{req}'")

    if not isinstance(coupons, list) or len(coupons) == 0:
        errors.append("coupons.json: musi być niepustą tablicą kuponów")
        coupons = []

    seen_ids = set()
    seen_sigs = set()
    local_imgs = set(os.listdir(img_dir)) if os.path.isdir(img_dir) else set()
    missing_imgs = 0
    no_evidence = 0

    for i, cp in enumerate(coupons, start=1):
        cid = cp.get("id", i)
        if cid in seen_ids:
            errors.append(f"Duplikat id={cid}")
        seen_ids.add(cid)

        dt = str(cp.get("date") or "")
        if not DATE_RE.match(dt):
            errors.append(f"Kupon #{cid}: nieprawidłowa data '{dt}' (wymagane YYYY-MM-DD)")

        st = cp.get("status")
        if st not in VALID_STATUSES:
            errors.append(f"Kupon #{cid}: nieprawidłowy status '{st}' (dozwolone: {sorted(VALID_STATUSES)})")

        cat = cp.get("category") or "PILKA NOZNA"
        if cat not in VALID_CATEGORIES:
            warnings.append(f"Kupon #{cid}: nietypowa kategoria '{cat}'")

        try:
            odds = float(cp.get("total_odds") or cp.get("odds") or 0)
        except Exception:
            odds = 0.0
        if odds <= 1.0 or odds > 2000:
            errors.append(f"Kupon #{cid}: podejrzany kurs '{odds}'")

        tm = resolve_tax_mult(cp, cfg)
        if tm not in (0.88, 0.94, 1.0) and not (0.75 <= tm <= 1.0):
            warnings.append(f"Kupon #{cid}: nietypowy tax_mult={tm}")

        sel = cp.get("selection") or " | ".join(b.get("selection", "") for b in (cp.get("bets") or []))
        if not sel.strip():
            errors.append(f"Kupon #{cid}: brak opisu typu (selection / bets)")

        sig = (dt, str(cp.get("tweet_id") or ""), sel.strip().lower(), round(odds, 2))
        if sig in seen_sigs:
            errors.append(f"Kupon #{cid}: możliwy duplikat ({dt}, tweet={cp.get('tweet_id')}, '{sel[:45]}', @{odds})")
        seen_sigs.add(sig)

        ev = (cp.get("evidence") or "").strip() or " ".join(
            (b.get("result_details") or "").strip() for b in (cp.get("bets") or [])
        ).strip()
        if st in ("WON", "LOST", "VOID") and not ev:
            no_evidence += 1

        img = (cp.get("image_name") or "").strip()
        if img and img not in local_imgs:
            missing_imgs += 1

    if no_evidence:
        warnings.append(f"{no_evidence} rozliczonych kuponów nie ma opisanego dowodu (evidence / result_details)")
    if missing_imgs:
        warnings.append(f"{missing_imgs} kuponów wskazuje na screen, którego brak w {img_dir}")

    print(f"\n=== WALIDACJA AUDYTU: {cfg.get('handle', folder)} ({len(coupons)} kuponów) ===")
    st_cnt = Counter(cp.get("status") for cp in coupons)
    print(f"Statusy: {st_cnt['WON']}W / {st_cnt['LOST']}L / {st_cnt['VOID']}V / {st_cnt['PENDING']} PENDING")

    for mk in ("variant_b", "flat", "odds_3", "odds_4", "variant_b_high"):
        stk = pl_real = pl_zero = 0.0
        for cp in coupons:
            st = cp.get("status")
            if st not in ("WON", "LOST"):
                continue
            odds = float(cp.get("total_odds") or cp.get("odds") or 1.0)
            lvl = int(cp.get("ladder_level") or cp.get("is_ladder_2_3_goal") or 0)
            s = stake_for(odds, lvl, mk)
            tm = resolve_tax_mult(cp, cfg)
            stk += s
            if st == "WON":
                pl_real += round(odds * s * tm - s, 3)
                pl_zero += round(odds * s - s, 3)
            else:
                pl_real -= s
                pl_zero -= s
        yr = (pl_real / stk * 100) if stk else 0.0
        yz = (pl_zero / stk * 100) if stk else 0.0
        print(f"  {mk:15s} | REAL: {pl_real:+8.2f} j ({yr:+6.2f}%) | 0%: {pl_zero:+8.2f} j ({yz:+6.2f}%)")

    if warnings:
        print(f"\nOSTRZEŻENIA ({len(warnings)}):")
        for w in warnings[:15]:
            print(f"  [!] {w}")
    if errors:
        print(f"\nBŁĘDY ({len(errors)}):")
        for e in errors[:25]:
            print(f"  [X] {e}")
        return 1

    print("\n[OK] Walidacja przeszła pomyślnie — 0 błędów krytycznych.")
    return 0


def main():
    if len(sys.argv) < 2:
        print("Użycie: python scripts/validate_audit.py <sciezka_do_folderu_audytu>")
        sys.exit(2)
    sys.exit(validate_folder(sys.argv[1]))


if __name__ == "__main__":
    main()
