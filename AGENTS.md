# Instrukcja Audytu Typera (AGENTS.md)

Ten dokument definiuje ścisły protokół dla agenta AI przeprowadzającego niezależny audyt publicznych typów bukmacherskich (z X / Twittera lub portali sportowych) oraz budującego dashboard statystyczny w tym repozytorium.

Pełna wersja procedury znajduje się również w `.agent/skills/tipster-audit/SKILL.md`.

---

## Złote zasady (BEZ WYJĄTKÓW)

1. **100% kompletności bez wycinania porażek:** Zbieraj wszystkie publiczne **przedmeczowe** typy z zadanego zakresu dat (zarówno główne posty, jak i odpowiedzi / wątki z typami).
2. **Zero typów „po fakcie” (post-match):** Jeśli typer wstawia zielony kupon dopiero po meczu, a przed meczem nie opublikował tego typu publicznie, **NIE dodawaj go** do bazy. Wygrane screeny wrzucone po meczu (np. jako quote-tweet) traktuj wyłącznie jako **dowód rozliczenia** dla typu opublikowanego przed meczem.
3. **Zero zgadywania wyników:** Nigdy nie wpisuj `WON`, `LOST` ani `VOID` na ślepo. Każdy rozliczony kupon musi mieć konkretne pole `evidence` (np. rozliczony screen z quote-tweeta, wynik z `scripts/verify_nhl.py`, `scripts/verify_espn.py` lub Flashscore). Jeśli meczu nie da się zweryfikować albo trwa — ustaw `status: "PENDING"`.
4. **Zero obchodzenia CAPTCHA / blokad antybotowych:** Jeśli jakaś strona wyświetla weryfikację „czy jesteś człowiekiem” (np. Cloudflare Turnstile), natychmiast z niej zrezygnuj i użyj darmowych oficjalnych API (`scripts/verify_espn.py`, `scripts/verify_nhl.py`) albo innych otwartych źródeł.
5. **Realny polski podatek (`12% / 6% / 0%`):**
   - Standardowi polscy bukmacherzy (`Superbet`, `STS`, `Fortuna`, `TOTALbet`, `Betfan`, `Etoto`, `LVBET`, `Forbet`, `Fuksiarz`): **`tax_mult = 0.88`** (`12%` podatku).
   - `Betclic`: sprawdź na rozliczonych wygranych screenach danego typera! W Polsce Betclic stosuje **`0.94`** (`6%` — „Niższy podatek” na single) lub **`1.00`** (`0%` — „Bez podatku” na AKO / w wybranych promocjach).
   - Promocja „bez podatku” (np. Superbet/TOTALbet/Fortuna AKO 3+): ustaw jawnie `tax_mult: 1.0` na tym konkretnym kuponie, jeśli widać to na screenie!
6. **Regulaminy bukmacherów (`VOID` / `SuperZmiana` / `SuperSub`):**
   - Brak zawodnika w wyjściowym składzie / 0 minut na boisku → sprawdź regulamin danego bukmachera (w większości przypadków `VOID`, chyba że screen pokazuje zakwalifikowaną `SuperZmianę` / `Supersub`!).
   - Gdy na kuponie działa `SuperZmiana` (Superbet) lub `Supersub` (Betclic/STS) i zawodnik zszedł z boiska, dolicz statystyki jego bezpośredniego zmiennika (`scripts/verify_espn.py` wypisuje informację o zmianie i zmienniku!).
7. **Brak duplikatów i spójna struktura:** Po zebraniu i rozliczeniu ZAWSZE uruchom `python scripts/validate_audit.py audits/<slug>` zanim zbudujesz stronę.

---

## Procedura krok po kroku (6 faz)

### Faza 1 — Konfiguracja folderu audytu
Utwórz folder `audits/<slug>/` (np. `audits/jan_typer/`) oraz podfolder `audits/<slug>/images/`.
Stwórz `audits/<slug>/config.json`:

```json
{
  "id": "jan_typer",
  "name": "Jan Kowalski",
  "handle": "@jan_typer",
  "initials": "JK",
  "x_url": "https://x.com/jan_typer",
  "specialty": "Piłka nożna · statystyki graczy (odbiory, faule, strzały, kartki)",
  "sources_short": "X (@jan_typer) · typy główne i opcje ryzykowne",
  "sources_desc": "Wszystkie publiczne przedmeczowe typy z X (@jan_typer) zweryfikowane na rozliczonych screenach oraz w oficjalnych protokołach.",
  "sources_section_title": "Podział typów (główne vs ryzykowne)",
  "tax_badge_real": "Podatek: 12% · Betclic SOLO 6% / AKO 0%",
  "tax_note": "Rozliczono realny polski podatek: 12% (0,88) u Superbet, TOTALbet, STS, Betfan i Etoto oraz 6% (0,94) na singlach Betclic i 0% na AKO Betclic.",
  "completeness_note": "100% publicznych przedmeczowych typów z X (@jan_typer) w podanym zakresie dat. Bez typów wrzucanych po meczu.",
  "verification_note": "Rozliczenie 1:1 na podstawie screenów kuponów, ESPN API, ESPN Core Opta, NHL API i Flashscore (z uwzględnieniem VOID i SuperZmiany).",
  "betclic_solo_tax_mult": 0.94,
  "betclic_ako_tax_mult": 1.0,
  "default_model": "variant_b",
  "source_defs": [
    { "key": "main", "label": "Typy główne" },
    { "key": "risky", "label": "Opcje ryzykowne / drabiny" }
  ]
}
```
*Uwaga:* Jeśli typer publikuje w wielu źródłach (np. X + portal), w `source_defs` wpisz np. `twitter`, `portal_a`, `portal_b` i używaj tych samych kluczy w polu `source_key` każdego kuponu.

---

### Faza 2 — Zbieranie typów i screenów z X (przez przeglądarkę)
1. Otwórz profil typera na X (`https://x.com/<handle>` oraz kartę `/with_replies`, a dla dłuższych okresów wyszukiwarkę `from:<handle> since:YYYY-MM-DD until:YYYY-MM-DD` w zakładce **Najnowsze / Latest**).
2. Jeśli X wymaga logowania — **zatrzymaj się i poproś użytkownika** o zalogowanie się w przeglądarce, po czym wznów w tej samej sesji.
3. Dla każdego dłuższego okresu (>14 dni) dziel pobieranie na okna po 14–16 dni, aby ominąć limit paginacji wyszukiwarki X. Zawsze rozwijaj przycisk `Pokaż więcej` (`Show more`).
4. Zapisuj dla każdego posta: `tweet_id`, dokładną datę `YYYY-MM-DD`, pełny tekst, linki do obrazków (`pbs.twimg.com/media/...`) oraz powiązane `quote_tweet` / odpowiedzi z rozliczonymi screenami.
5. Pobierz wszystkie obrazki kuponów do `audits/<slug>/images/<media_id>.jpg`.

---

### Faza 3 — Ekstrakcja kuponów do `audits/<slug>/coupons.json`
Każdy pojedynczy typ / kupon to jeden obiekt w tablicy JSON w `audits/<slug>/coupons.json`:

```json
[
  {
    "id": 1,
    "date": "2026-12-02",
    "tweet_id": "2128174427263136095",
    "tweet_url": "https://x.com/jan_typer/status/2128174427263136095",
    "image_name": "HYeRa1YWkAA3SX1.jpg",
    "category": "PILKA NOZNA",
    "bookmaker": "Superbet",
    "bet_type": "BETBUILDER",
    "source_key": "main",
    "tier": "MAIN",
    "match": "Man City - Leeds",
    "market": "Odbiory zawodnika (BetBuilder)",
    "selection": "BB: J. Justin >3.5 odb. + >0.5G",
    "total_odds": 2.60,
    "ladder_level": 0,
    "tax_mult": 0.88,
    "status": "WON",
    "evidence": "Rozliczony screen w quote 2128290001 + ESPN Core Opta: J. Justin 5 odbiorów, wynik 3-1."
  }
]
```

**Wymagane wartości pól:**
- `category`: `"PILKA NOZNA"` | `"HOKEJ"` | `"KOSZYKOWKA"` | `"TENIS"` | `"INNE"`
- `bet_type`: `"SOLO"` | `"BETBUILDER"` | `"AKO"`
- `ladder_level`: `0` (zwykły typ / AKO / statystyki), `1` (strzelec 1+ gol), `2` (drabina strzelec 2+ gole), `3` (drabina strzelec 3+ gole / hat-trick)
- `status`: `"WON"` | `"LOST"` | `"VOID"` | `"PENDING"`
- `tax_mult`: `0.88` (12%), `0.94` (6% Betclic SOLO), `1.0` (0% bez podatku). Jeśli pominiesz `tax_mult`, `build_dashboard.py` wyliczy go automatycznie z `config.json`.
- Dla wielozdarzeniowego kuponu AKO możesz podać opcjonalną tablicę `"bets": [{ "match": "...", "market": "...", "selection": "...", "odds": 1.85, "status": "WON", "result_details": "..." }, ...]` (w przeciwnym razie generator sam zbuduje pojedyncze zdarzenie z `match`, `market`, `selection`, `evidence`).

---

### Faza 4 — Weryfikacja wyników (hierarchia dowodów)
Sprawdzaj wyniki w tej kolejności (od najpewniejszego źródła):
1. **Rozliczony screen kuponu** wrzucony przez typera po meczu (quote-tweet / odpowiedź) — weryfikuje też realny podatek na kuponie!
2. **NHL (hokej):** użyj `python scripts/verify_nhl.py --date YYYY-MM-DD` (lub `--player "McDavid"`). Oficjalne `api-web.nhle.com` daje dokładne gole, asysty, punkty kanadyjskie, strzały i kary.
3. **Piłka nożna i NBA (w tym Opta odbiory, strzały, faule, kartki, zmiany):** użyj `python scripts/verify_espn.py --sport football --date YYYY-MM-DD --league eng.1` oraz `--event <EVENT_ID> --core-stats` (pobiera oficjalne statystyki Opta z `sports.core.api.espn.com`: `totalTackles`, `totalShots`, `shotsOnTarget`, `foulsCommitted`, `yellowCards`, `redCards`, `saves`, `offsides`, plus informacje o zmianach do `SuperZmiany`!).
4. **Flashscore / oficjalne protokoły ligowe:** dla niszowych lig (np. europejski hokej DEL/Liiga/NL/ELH, MŚ U20, niższe ligi piłkarskie), których nie ma w ESPN.

---

### Faza 5 — Walidacja danych (OBOWIĄZKOWA)
Uruchom przed każdym buildem:
```bash
python scripts/validate_audit.py audits/<slug>
```
Napraw wszystkie błędy (duplikaty, kursy <= 1.0, nieznane statusy, brakujące pola lub brakujące pliki screenów).

---

### Faza 6 — Build i podgląd lokalny
```bash
python build_dashboard.py
python serve_preview.py
```
Otwórz `http://127.0.0.1:8090` i zweryfikuj wizualnie:
- czy liczby zgadzają się z walidatorem,
- czy wykres kapitału, kalendarz, analiza i archiwum działają bez błędów w konsoli,
- czy screeny kuponów otwierają się w modalu (`Screen`).

---

### Tryb prywatnego dziennika (dogrywanie własnych screenów bez X)
Gdy użytkownik prosi o dodanie lub dogranie własnych kuponów z folderu `audits/<slug>/images/`:
1. Porównaj listę plików w `audits/<slug>/images/` z polem `image_name` w istniejącym `audits/<slug>/coupons.json` — przetwarzaj **wyłącznie nowe pliki**, aby uniknąć dubli.
2. Odczytaj z każdego nowego screenu datę, mecz(e), wybór, kurs, bukmachera, typ zakładu (`SOLO`/`BETBUILDER`/`AKO`) oraz realny podatek (np. 12% / 6% Betclic SOLO / 0% AKO lub promocja bez podatku widoczna na kuponie).
3. Jeśli screen jest już rozliczony (wygrany/przegrany/zwrot), wpisz status bezpośrednio ze screenu; jeśli otwarty, zweryfikuj przez `scripts/verify_nhl.py` / `scripts/verify_espn.py` / Flashscore (lub zostaw `PENDING`, jeśli mecz dopiero przed nami).
4. Zawsze rozlicz przy okazji dotychczasowe kupony `PENDING`, odpal `python scripts/validate_audit.py audits/<slug>` i przebuduj `dist/` przez `python build_dashboard.py`.
