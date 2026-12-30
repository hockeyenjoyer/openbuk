---
name: tipster-audit
description: Przeprowadź pełny, rzetelny audyt publicznych typów bukmacherskich dowolnego typera z X (Twittera) lub portali sportowych, zweryfikuj wyniki przez oficjalne API (NHL, ESPN, ESPN Core Opta, Flashscore) i zbuduj statyczny dashboard HTML w dist/.
---

# Skill: Audyt Publicznych Typów Bukmacherskich (`tipster-audit`)

Używaj tego skilla zawsze, gdy użytkownik prosi o podliczenie, audyt lub aktualizację typów konkretnego typera (np. podaje link `https://x.com/<handle>` i zakres dat).

## 1. Wymagane zasady metodologiczne
- **Zakres:** zbieraj 100% publicznych **przedmeczowych** typów z zadanego zakresu dat (główne posty + odpowiedzi/wątki). Pomijaj wyłącznie posty nietyperowe (memy, komentarze meczowe bez typu, czyste banery afiliacyjne) oraz wygrane kupony opublikowane dopiero **po zakończeniu meczu** (post-match).
- **Brak wycinania porażek i brak dubli:** każdy unikalny przedmeczowy typ trafia do `audits/<slug>/coupons.json` dokładnie raz.
- **Zero zgadywania:** nie wolno oznaczać `WON` / `LOST` / `VOID` bez twardego źródła w polu `evidence`.
- **Polski podatek bukmacherski (`12% / 6% / 0%`):**
  - Superbet, STS, Fortuna, TOTALbet, Betfan, Etoto, LVBET, Forbet, Fuksiarz: domyślnie `tax_mult = 0.88` (chyba że screen jawnie pokazuje promocję „bez podatku” → `1.0`).
  - Betclic: sprawdź na pierwszych 2–3 wygranych kuponach typera (wygrana / (stawka * kurs)):
    - jeśli `~0.94` → `tax_mult = 0.94` (6% „Niższy podatek” na SOLO),
    - jeśli `~1.00` → `tax_mult = 1.00` (0% „Bez podatku”, standardowo na AKO i wybranych promocjach).
- **SuperZmiana / Supersub i VOID:**
  - Jeśli zawodnik nie wyszedł w 1. składzie i nie wszedł z ławki (0 minut), oznacz `VOID` (chyba że regulamin konkretnego zakładu mówi inaczej).
  - Jeśli na kuponie działa `SuperZmiana` (Superbet) lub `Supersub` (Betclic/STS) i zawodnik zszedł z boiska, dolicz statystyki jego zmiennika (widoczne w `scripts/verify_espn.py --event <ID> --core-stats`).
- **Ochrona przed blokadami antybotowymi:** jeśli strona zewnętrzna wyświetla CAPTCHA lub Cloudflare Turnstile, natychmiast ją pomiń i skorzystaj ze skryptów `scripts/verify_espn.py` / `scripts/verify_nhl.py` lub alternatywnego otwartego źródła.

## 2. Kolejność wykonania

1. **Inicjalizacja folderu:**
   - Utwórz `audits/<slug>/config.json` (wg wzoru z `AGENTS.md`) i folder `audits/<slug>/images/`.
2. **Zbieranie postów z X (przeglądarka):**
   - Jeśli użytkownik nie jest zalogowany na X, poproś go o zalogowanie w przeglądarce i poczekaj na potwierdzenie.
   - Dla zakresów > 14 dni dziel pobieranie na okna po 14–16 dni (`from:<handle> since:YYYY-MM-DD until:YYYY-MM-DD`, zakładka *Najnowsze*), żeby ominąć limit przewijania wyszukiwarki X. Zawsze klikaj `Pokaż więcej`.
   - Pobierz obrazy kuponów (`pbs.twimg.com/media/...`) do `audits/<slug>/images/<media_id>.jpg` i zapisz mapowanie `tweet_id -> image_name`.
3. **Ekstrakcja i klasyfikacja kuponów:**
   - Zapisz każdy przedmeczowy typ w `audits/<slug>/coupons.json`.
   - Oznacz `tier`: `"MAIN"` (typ główny) lub `"RISKY"` (opcja ryzykowna / wyższa linia / drabina).
   - Oznacz `ladder_level`: `2` dla pojedynczego typu na `2+ gole` zawodnika, `3` dla `3+ gole / hat-trick`, `1` dla `1+ gol`, `0` dla wszystkich pozostałych (kartki, odbiory, faule, strzały, AKO, BetBuilder).
   - Oznacz `bet_type`: `"BETBUILDER"` (gdy kupon łączy zdarzenia z jednego meczu), `"AKO"` (2+ mecze), `"SOLO"` (pojedynczy typ).
4. **Weryfikacja wyników:**
   - Najpierw dopasuj rozliczone screeny z quote-tweetów / odpowiedzi typera (najszybsze i 100% pewne dla `WON` oraz realnego podatku).
   - Pozostałe mecze NHL sprawdź przez:
     ```bash
     python scripts/verify_nhl.py --date YYYY-MM-DD
     ```
   - Pozostałe mecze piłki nożnej i NBA (w tym statystyki Opta: odbiory `totalTackles`, strzały, celne strzały, faule, kartki, obrony, spalone, zmiany) sprawdź przez:
     ```bash
     python scripts/verify_espn.py --sport football --date YYYY-MM-DD
     python scripts/verify_espn.py --sport football --league eng.1 --event <EVENT_ID> --core-stats
     ```
   - Niszowe ligi europejskie (hokej DEL/Liiga/NL/ELH, MŚ U20, niższe ligi) zweryfikuj na Flashscore lub oficjalnych protokołach ligowych.
5. **Walidacja spójności (obowiązkowo):**
   ```bash
   python scripts/validate_audit.py audits/<slug>
   ```
   Popraw wszystkie zgłoszone błędy aż walidator przejdzie z kodem wyjścia `0`.
6. **Build i weryfikacja wizualna:**
   ```bash
   python build_dashboard.py
   python serve_preview.py
   ```
   Otwórz `http://127.0.0.1:8090`, sprawdź poprawność liczb, wykresów, kalendarza i podglądu screenów.

## 3. Aktualizacja istniejącego audytu lub dogrywanie własnych screenów
Gdy użytkownik prosi o aktualizację audytu z X:
1. Odczytaj ostatnią datę i najwyższe `tweet_id` z `audits/<slug>/coupons.json`.
2. Rozlicz najpierw wszystkie dotychczasowe kupony ze statusem `"PENDING"`.
3. Zbierz wyłącznie nowsze posty (`tweet_id` większe niż ostatnie zapisane), dopisz do `coupons.json`, uruchom `validate_audit.py` i przebuduj `dist/` przez `build_dashboard.py`.

Gdy użytkownik prosi o dogranie własnych screenów (prywatny tracker w `audits/<slug>/images/`):
1. Porównaj pliki w `images/` ze zbiorem `image_name` w `coupons.json` i przetwórz wyłącznie nowe pliki (0 dubli).
2. Wyciągnij dane kuponu ze screenu, rozlicz zakończone mecze (w tym dotychczasowe `PENDING`), uruchom `validate_audit.py` i przebuduj `dist/` przez `build_dashboard.py`.
