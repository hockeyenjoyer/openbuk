# Instrukcja dla Claude Code (CLAUDE.md)

Pracujesz w repozytorium **Tipster Audit Kit** — otwartym narzędziu do rzetelnego audytu publicznych typów bukmacherskich i generowania statycznego dashboardu (single-tipster oraz katalogu wielu typerów).

Przed rozpoczęciem audytu lub aktualizacji danych **zawsze zapoznaj się i ściśle przestrzegaj**:
1. `AGENTS.md` (pełny 6-fazowy protokół zbierania, rozliczania i walidacji typów),
2. `.agent/skills/tipster-audit/SKILL.md` (szczegółowa checklista i obsługa przypadków brzegowych).

## Najważniejsze komendy w tym repo
- Walidacja audytu: `python scripts/validate_audit.py audits/<slug>`
- Weryfikacja NHL: `python scripts/verify_nhl.py --date YYYY-MM-DD`
- Weryfikacja piłki / NBA (w tym Opta `totalTackles`): `python scripts/verify_espn.py --sport football --date YYYY-MM-DD`
- Build dashboardu (wszystkie audyty z `audits/`): `python build_dashboard.py`
- Build wbudowanego dema (fikcyjne dane): `python build_dashboard.py --demo`
- Lokalny podgląd `dist/`: `python serve_preview.py` (port `8090`)

## Twarde reguły
- Zero zgadywania wyników meczów — każdy `WON` / `LOST` / `VOID` musi mieć zweryfikowane `evidence`.
- Zero typów wrzucanych dopiero po zakończeniu meczu (post-match).
- Polski realny podatek: `12%` (`0.88`) u standardowych bukmacherów, `6%` (`0.94`) dla singli Betclic / `0%` (`1.0`) dla AKO Betclic i promocji bez podatku (zawsze weryfikuj na wygranych screenach typera).
- Nie używaj skopiowanych avatarów z X — frontend generuje inicjały z `config.json`.
