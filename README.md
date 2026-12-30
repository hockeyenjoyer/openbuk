# OpenBuk

Otwarte narzędzie do budowania własnego trackera zakładów (ze screenów albo CSV) oraz rzetelnego rozliczania publicznych typów z X. Działa z agentami AI (**Antigravity, Claude Code, Cursor, Codex**) i jednym poleceniem generuje gotowy dashboard ze statystykami.

👉 **[Zobacz działające demo na żywo](https://hockeyenjoyer.github.io/openbuk/)** *(100% fikcyjne dane testowe)*

![Podgląd panelu pojedynczego typera (dane demo)](docs/preview_single.png)

<details>
<summary>Zobacz też widok katalogu (gdy dodasz 2+ typerów)</summary>

![Podgląd katalogu wielu typerów (dane demo)](docs/preview.png)

</details>

---

## Jakie narzędzie AI jest potrzebne?

- **Pełny automat (najwygodniej):** agent AI z dostępem do przeglądarki (np. **Antigravity**, **Claude Code / Cursor z Browser / Playwright MCP**). Agent korzysta z Twojej zalogowanej przeglądarki na X, sam zbiera posty i screeny, weryfikuje wyniki przez darmowe API (`scripts/`) i buduje stronę.
- **Zwykły czat AI (ChatGPT / Gemini / Claude w przeglądarce):** zwykły czat sam nie zescrapuje profilu z X (X wymaga logowania), ale nadal nie musisz ręcznie robić CSV. Możesz wrzucić czatowi screeny kuponów lub skopiowane posty z prośbą o wygenerowanie pliku `coupons.json` według schematu z `AGENTS.md`, a potem odpalić lokalnie `python build_dashboard.py`.

---

## Co dostajesz na wyjściu?

Gotowy folder `dist/` (czysty HTML + JSON + skompresowane screeny WebP, 0 zł kosztów serwera, gotowy pod **Vercel** lub **GitHub Pages**), zawierający:

- **Tryb 1 typera LUB katalog wielu typerów (automatycznie):**
  - `1` typer w `audits/` → strona otwiera się od razu w jego pełnym panelu.
  - `2+` typerów w `audits/` → pojawia się **ekran główny z wyborem typera**, mini-krzywymi kapitału SVG i tabelą porównawczą łeb w łeb.
- **5 wbudowanych modeli stawkowania + `⚙ Własny model (na żywo)`:**
  - *Wariant B (Drabiny)*, *Płasko 1j*, *Kursy 3 progi*, *Kursy 4 progi*, *Hybryda* oraz interaktywny edytor własnych progów kursowych przeliczający całą stronę w czasie rzeczywistym.
- **Realny polski podatek bukmacherski (`12% / 6% / 0%`) + symulacja `0%`:**
  - Obsługa standardowego podatku **12%** (`0,88`: Superbet, STS, Fortuna, TOTALbet, Betfan, Etoto, LVBET itd.), **6%** (`0,94` Betclic „Niższy podatek” na single) oraz **0%** (`1,00` Betclic AKO / promocje bez podatku), z natychmiastowym przełącznikiem na tryb `0%`.
- **4 zakładki analityczne:**
  - **Przegląd:** krzywa kapitału / wyniki dzienne / miesięczne, symulator portfela w PLN, porównanie 5 modeli.
  - **Kalendarz:** heatmapa dzień po dniu z podglądem kuponów danego dnia.
  - **Analiza:** przedziały kursów, rynki, dyscypliny, bukmacherzy, podział źródeł / typów głównych vs ryzykownych, Top 12 zawodników.
  - **Archiwum:** wyszukiwarka, filtry, podgląd oryginalnych screenów (lightbox) i eksport całej bazy do CSV.

---

## Szybki start

> **Wymagania:** zainstalowany **Python 3.10+** ([python.org](https://www.python.org/downloads/), na Windowsie zaznacz podczas instalacji *Add Python to PATH*).

### 1. Pobierz repo i zainstaluj lekkie zależności (tylko `requests` i `pillow`)
```bash
git clone https://github.com/hockeyenjoyer/openbuk.git
cd openbuk
pip install -r requirements.txt
```

### 2. Przetestuj od razu na wbudowanym demie (100% fikcyjne dane)
```bash
python build_dashboard.py --demo
python serve_preview.py
```
Otwórz w przeglądarce **http://127.0.0.1:8090**, a zobaczysz kompletny katalog z dwoma przykładowymi profilami (`@demo_alfa` i `@demo_beta`).
Możesz też sprawdzić tryb pojedynczego typera:
```bash
python build_dashboard.py --demo --single demo_alfa
python serve_preview.py
```

### 3. Zrób własny audyt dowolnego typera za pomocą agenta AI (bez ręcznego CSV!)
Otwórz ten folder w swoim agencie AI (**Antigravity**, **Claude Code**, **Cursor** lub **Codex**). Agent automatycznie wczyta zasady z `AGENTS.md`, `CLAUDE.md` oraz `.agent/skills/tipster-audit/SKILL.md`.

Wklej agentowi gotowy prompt:

> **Prompt do skopiowania (nowy audyt):**
> ```text
> Zrób kompletny, rzetelny audyt publicznych typów z X dla profilu https://x.com/NAZWA_TYPERA
> za okres od 2026-12-01 do dziś zgodnie z instrukcjami w AGENTS.md i SKILL.md.
> Jeśli potrzebujesz mojego zalogowania na X w przeglądarce, zatrzymaj się i daj znać.
> Wszystkie wyniki zweryfikuj twardo przez screeny + scripts/verify_espn.py / scripts/verify_nhl.py / Flashscore
> (zero zgadywania), zwaliduj przez scripts/validate_audit.py, a na końcu zbuduj dashboard
> (python build_dashboard.py) i odpal lokalny podgląd.
> ```

> **Prompt do skopiowania (aktualizacja istniejącego audytu):**
> ```text
> Zaktualizuj istniejący audyt w audits/NAZWA_FOLDERU o nowe typy od ostatniej daty w coupons.json
> oraz rozlicz wszystkie kupony ze statusem PENDING zgodnie z AGENTS.md.
> Zweryfikuj dane przez scripts/validate_audit.py i przebuduj dist/ przez build_dashboard.py.
> ```

### 4. Prywatny tracker własnej gry (100% lokalnie: screeny lub CSV)
Nie musisz niczego publikować w sieci ani analizować obcych kont z X. Możesz prowadzić **prywatny dziennik własnych zakładów** wyłącznie u siebie na komputerze (`http://127.0.0.1:8090`) i regularnie dogrywać nowe typy na **dwa sposoby**:

#### Opcja A: Dogrywanie samych screenów (bez ręcznego CSV, z agentem AI)
1. Wrzuć zrzuty swoich kuponów (Superbet, Betclic, STS, Fortuna itd.) do `audits/moje_typy/images/`.
2. Przy pierwszym uruchomieniu lub kolejnym dogrywaniu nowych screenów wklej agentowi:
```text
Sprawdź folder audits/moje_typy/images/, znajdź wszystkie nowe screeny kuponów,
których jeszcze nie ma w audits/moje_typy/coupons.json, odczytaj je (mecze, kursy, bukmacher,
realny podatek 12/6/0%), dopisz bez dubli do coupons.json, rozlicz zakończone mecze
przez scripts/, zwaliduj przez scripts/validate_audit.py i przebuduj dashboard.
```
Agent automatycznie pomija wcześniej dodane screeny i dopisuje wyłącznie nowe kupony + aktualizuje wyniki `PENDING`.

#### Opcja B: Własny plik CSV / Excel (z AI lub całkowicie bez AI)
1. Utwórz folder `audits/moje_typy/` i wrzuć tam plik **`coupons.csv`** (separator `;` z polskiego Excela albo `,`, kursy z kropką lub przecinkiem `2,35`; `config.json` jest opcjonalny!). Nowe kupony po prostu dopisujesz jako kolejne wiersze na końcu pliku.
2. **Minimalny CSV (bez AI: wystarczą 4 kolumny, bez opisu wyniku ani meczu):**
```csv
data;typ;kurs;status
2026-12-20;Saka strzeli gola;2,45;WON
2026-12-21;McDavid 2+ pkt;2,10;LOST
```
*(Opcjonalnie możesz dodać dowolne dodatkowe kolumny: `sport`, `bukmacher`, `mecz`, `rynek`, `wynik`, `bet_type`, `tier`, `ladder_level`, `tax_mult`, `screen`, `link`).*
3. **Jeśli masz już wpisane statusy (`WON`/`LOST`/`VOID`):** odpal po prostu dwie komendy bez żadnego AI:
```bash
python build_dashboard.py
python serve_preview.py
```
4. **Jeśli w CSV masz same typy bez kolumny `status` (chcesz, żeby AI samo sprawdziło wyniki meczów):** wklej agentowi AI:
```text
Rozlicz brakujące statusy (WON/LOST/VOID) dla typów w audits/moje_typy/coupons.csv
za pomocą scripts/ (NHL API, ESPN, Flashscore), zapisz zaktualizowany plik
i przebuduj dashboard (python build_dashboard.py).
```
Otwórz **http://127.0.0.1:8090**. Od razu masz pełną krzywą kapitału, podatek 12/6/0%, kalendarz, analizę kursów/bukmacherów i symulator portfela dla własnej gry.

### 5. Porównanie 2 lub więcej typerów (tryb katalogu)
Każdy typer to po prostu osobny podfolder w `audits/` (możesz dowolnie mieszać audyty z AI w `coupons.json` oraz własne pliki `coupons.csv`):
```text
audits/
├── typer_1/   (coupons.json lub coupons.csv + opcjonalnie config.json i images/)
├── typer_2/   (coupons.json lub coupons.csv + opcjonalnie config.json i images/)
└── moje_typy/
```
Po uruchomieniu `python build_dashboard.py` generator **sam wykrywa liczbę podfolderów**:
- **1 folder** → strona otwiera się od razu w panelu tego jednego profilu.
- **2+ foldery** → automatycznie włącza się **ekran główny katalogu** z kartami porównawczymi, krzywymi SVG i tabelą łeb w łeb.
- Jeśli mając kilka folderów chcesz zbudować stronę tylko dla jednego z nich, użyj flagi `--single`:
```bash
python build_dashboard.py --single typer_1
```

---

## Publikacja w internecie (darmowy Vercel lub GitHub Pages)

### Opcja A: Vercel (30 sekund)
```bash
python build_dashboard.py
npx vercel --prod ./dist
```
Plik `dist/vercel.json` generuje się automatycznie z odpowiednim cache dla obrazków WebP.

### Opcja B: GitHub Pages
Folder `dist/` zawiera gotowy plik `.nojekyll`. Wrzuć zawartość `dist/` na gałąź `gh-pages` (lub ustaw w Settings → Pages) i strona działa od razu bez żadnego backendu.

---

## Struktura repozytorium

```text
openbuk/
├── AGENTS.md                           # Instrukcja główna dla agentów AI (Codex / Cursor / uniwersalna)
├── CLAUDE.md                           # Instrukcja dla Claude Code
├── .agent/skills/tipster-audit/
│   └── SKILL.md                        # Dedykowany skill dla Antigravity i kompatybilnych agentów
├── build_dashboard.py                  # Generator statycznego dashboardu (single + multi-tipster)
├── serve_preview.py                    # Lokalny serwer podglądu (czysty stdlib Pythona, port 8090)
├── template/
│   └── index.html                      # Uniwersalny, responsywny szablon frontendu (Alpine + Chart.js)
├── scripts/
│   ├── verify_espn.py                  # Darmowa weryfikacja piłki nożnej (w tym Opta odbiory!) i NBA
│   ├── verify_nhl.py                   # Darmowa weryfikacja NHL (gole, asysty, punkty, strzały)
│   └── validate_audit.py               # Walidator spójności danych (duble, kursy, podatki, screeny)
├── audits/                             # Tutaj trafiają Twoje audyty (1 podfolder = 1 typer)
└── examples/                           # Fikcyjne dane demonstracyjne (@demo_alfa i @demo_beta)
    ├── demo_alfa/
    └── demo_beta/
```

---

## Najczęstsze pytania (FAQ)

**Czy muszę ręcznie wpisywać kupony do Excela / CSV?**
Nie. Przy użyciu agenta AI z przeglądarką (np. Antigravity, Claude Code / Cursor z MCP przeglądarki) agent sam zbiera typy, pobiera screeny i rozlicza wyniki w `coupons.json`. W zwykłym czacie AI możesz wrzucić screeny, aby wygenerować `coupons.json` bez ręcznego przepisywania.

**Czy potrzebuję płatnego klucza API do X (Twittera) albo płatnych baz wyników?**
Nie. Narzędzie jest w 100% darmowe (licencja MIT). Zbieranie postów z X odbywa się w Twojej własnej zalogowanej sesji przeglądarki, a skrypty weryfikacyjne (`scripts/verify_nhl.py`, `scripts/verify_espn.py`) korzystają wyłącznie z otwartych, bezpłatnych endpointów NHL API i ESPN / ESPN Core (Opta).

**Czy mogę tym narzędziem śledzić własne zakłady (bez X)?**
Tak. Wystarczy wrzucić własny plik `coupons.csv` (nawet bez `config.json`) albo `coupons.json` do folderu `audits/moje_typy/` (albo dogrywać screeny do `audits/moje_typy/images/` przez AI), a następnie uruchomić `python build_dashboard.py`.

**Dlaczego w repozytorium nie ma gotowych baz konkretnych typerów?**
Bo to uniwersalny, neutralny silnik do samodzielnego wykorzystania. W folderze `examples/` znajdują się wyłącznie fikcyjne dane testowe (`@demo_alfa`, `@demo_beta`), aby każdy mógł od razu przetestować działanie projektu.

---

## Założenia

- **Tylko przedmeczowe typy:** kupony wrzucane dopiero po meczu nie są doliczane, jeśli nie było ich przed startem.
- **Twarda weryfikacja:** każdy rozliczony typ ma źródło (`evidence`: screen, NHL API, ESPN / Opta lub Flashscore); bez pewności zostaje `PENDING`.
- **Otwarte dane:** całą bazę kuponów można wyeksportować do CSV i zweryfikować samodzielnie w arkuszu.

> *OpenBuk jest darmowym narzędziem open-source (MIT) do analizy statystyk. Za dane i raporty wygenerowane przy jego użyciu odpowiada wyłącznie ich autor.*

---

## Licencja

[MIT](LICENSE) - korzystaj, forkuj i dostosowuj dowolnie.
