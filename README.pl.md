# AQUA

**AI-powered Quality & Unified Application Engineering**

[English](README.md) | Polski

AQUA to plugin do Claude Code, który prowadzi projekt od pomysłu do gotowych
funkcji, etap po etapie. Decyzje podejmujesz Ty. AQUA sprawdza dostępne
opcje, zadaje pytania, od których coś zależy, przygotowuje środowisko i nie
pozwala pominąć testów ani przeglądu bezpieczeństwa.

Opiera się na trzech gotowych narzędziach:

- [GitHub Spec Kit](https://github.com/github/spec-kit) - duża funkcja dostaje specyfikację, plan i listę zadań, zanim powstanie kod.
- [Ponytail](https://github.com/DietrichGebert/ponytail) - pilnuje, żeby kodu było mało: najmniejsza zmiana, która w pełni rozwiązuje zadanie.
- Zestaw skilli bezpieczeństwa, który sprawdza każdą funkcję: [skille Trail of Bits](https://github.com/trailofbits/skills), Semgrep, wbudowane w Claude Code `/security-review` oraz Strix do testów OWASP.

## Mapa

```mermaid
flowchart TD
    start(["/aqua"]) --> s1["1. aqua-discover<br/>cel, problem, stack"]
    s1 --> s2["2. aqua-deploy<br/>Docker, hosting, dostęp do kont"]
    s2 --> s3["3. aqua-init<br/>finalny stack, scaffold, cold start"]
    s3 --> s4["4. aqua-toolkit<br/>paczki, skille, serwery MCP"]
    s4 --> s5["5. aqua-agents<br/>agenci projektu"]
    s5 --> size{"6. aqua-feature<br/>mała czy duża zmiana?"}

    size -- mała --> lean["Ponytail<br/>kontrola bezpieczeństwa diffa"]
    lean --> testsS["Lint, unit, smoke"]
    testsS --> next

    size -- duża --> research["Research<br/>co najmniej 3 pytania"]
    research --> spec["Spec Kit<br/>specify, clarify, checklist,<br/>plan, tasks, analyze"]
    spec --> impl["Implementacja z Ponytailem"]
    impl --> gate["Bramka bezpieczeństwa<br/>differential review, Semgrep,<br/>/security-review"]
    gate --> review["Przegląd Ponytail<br/>przegląd designu i dostępności"]
    review --> testsL["Lint, unit, smoke<br/>własne testy e2e funkcji"]
    testsL --> e2e{"Trzecia duża funkcja<br/>albo pusta kolejka?"}
    e2e -- tak --> full["Pełne testy e2e"]
    e2e -- nie --> next
    full --> next{"Coś jeszcze w kolejce?"}

    next -- tak --> size
    next -- nie --> s7["7. aqua-finalize<br/>CLAUDE.md, AGENTS.md, README"]

    research -. "zakłada zgłoszenie" .-> tracker["aqua-tracker, opcjonalnie<br/>Jira albo Trello"]
    testsL -. "aktualizuje status" .-> tracker
```

## Etapy

| # | Skill | Co się dzieje | Minimum pytań |
|---|-------|---------------|:-:|
| 1 | `aqua-discover` | Określasz cel i problem. Jeśli masz preferencje co do technologii, AQUA je przyjmuje. Jeśli nie, robi research, rekomenduje, a Ty wybierasz. | wg potrzeb |
| 2 | `aqua-deploy` | Docker czy nie, gdzie aplikacja będzie działać i dostęp do Twoich kont hostingowych, żeby AQUA mogła wszystko skonfigurować za Ciebie. Pomijany w projektach, których się nie wdraża, na przykład w bibliotece. | 3 |
| 3 | `aqua-init` | Zatwierdzasz finalny stack. AQUA tworzy scaffold repo, dodaje Spec Kit, Ponytail, testy i kontenery, a potem robi cold start, żeby sprawdzić, że całość działa. | wg potrzeb |
| 4 | `aqua-toolkit` | AQUA szuka podstawowych paczek, skilli, pluginów i serwerów MCP potrzebnych w tym projekcie. Wybierasz Ty. | 5 |
| 5 | `aqua-agents` | AQUA tworzy mały zespół agentów projektu i każdemu przypisuje skille, których potrzebuje. | 3 |
| 6 | `aqua-feature` | Pętla budowania funkcji. Powtarza się przy każdej zmianie. | 3 na dużą funkcję |
| 7 | `aqua-finalize` | AQUA spisuje CLAUDE.md, AGENTS.md, README i rejestr decyzji na podstawie tego, co powstało. | wg potrzeb |
| + | `aqua-tracker` | Opcjonalny. Synchronizuje duże funkcje z Jirą albo Trello. | wg potrzeb |

Punktem wejścia jest `/aqua`. Czyta `.aqua/state.json` w Twoim projekcie
i uruchamia kolejny etap.

## Pętla budowania funkcji

Zanim AQUA cokolwiek zrobi, ocenia rozmiar zgłoszenia.

**Mała zmiana** to poprawka błędu albo drobna, zamknięta modyfikacja.
Dostaje Ponytail, kontrolę bezpieczeństwa diffa, lint, testy unit i smoke
oraz commit. Bez Spec Kit.

**Duża funkcja** dodaje nową możliwość, zmienia model danych albo API, albo
dotyka logowania, płatności lub danych osobowych. Przechodzi całą ścieżkę:

1. AQUA sprawdza, jak zrobić to dobrze i które paczki oraz skille mogą pomóc.
2. Zadaje Ci co najmniej 3 pytania.
3. Jeśli działa Jira albo Trello, zakłada zgłoszenie.
4. Uruchamia pełny Spec Kit: specify, clarify, checklist, plan, tasks, analyze.
5. Agenci projektu implementują zadania z Ponytailem.
6. Rusza bramka bezpieczeństwa: differential review, Semgrep, `/security-review` i audyt zależności.
7. Ponytail przegląda diff pod kątem nadmiaru. Praca nad UI dostaje też przegląd designu i dostępności.
8. Idą testy, funkcja zostaje zamknięta, a tracker zaktualizowany.

### Kiedy idą testy

Lint, testy unit i smoke idą na końcu każdej funkcji, małej i dużej. Duża
funkcja uruchamia też testy e2e, które sama dodała.

Pełne testy e2e trwają długo, więc AQUA puszcza je partiami. Gdy funkcje
czekają w kolejce, pełny zestaw idzie po co trzeciej dużej funkcji. Idzie
też wtedy, gdy kolejka się opróżni, żeby żadna funkcja nie została bez
sprawdzenia.

### Aplikacje webowe

Projekt z interfejsem domyślnie dostaje zestaw skilli do designu:
impeccable, ui-ux-pro-max, frontend-design, web-design-guidelines i przegląd
dostępności. AQUA zapisuje `DESIGN.md`, a każda funkcja z UI powstaje według
niego.

## Instalacja

```
/plugin marketplace add OpenWave-AppWave/AQUA
/plugin install aqua@aqua
```

Możesz też skopiować katalogi z `skills/` do `~/.claude/skills/`. Skopiuj
wszystkie: skille etapów czytają wspólne pliki z `skills/aqua/references/`.

Potem, w pustym katalogu projektu:

```
/aqua Chcę zbudować <Twój pomysł>
```

### Czego AQUA potrzebuje

AQUA sprawdza, czy masz poniższe narzędzia, i proponuje doinstalowanie
brakujących. Niczego nie instaluje bez Twojej zgody.

- Git i środowisko uruchomieniowe wybranego stacku
- [`uv`](https://docs.astral.sh/uv/) dla CLI Spec Kit (`specify`)
- Ponytail, instalowany z `DietrichGebert/ponytail`
- Docker, jeśli wybierzesz konteneryzację
- Dla rozszerzenia o tracker: serwer MCP Atlassiana (Jira) albo serwer MCP Trello

## Sekrety

AQUA prosi o dostęp do Twoich kont hostingowych, żeby samodzielnie zrobić
konfigurację. Najpierw proponuje logowanie przez CLI, które uruchamiasz Ty.
Jeśli to nie pasuje, tworzy plik env wpisany do `.gitignore`, który
uzupełniasz. Klucz wklejony na czacie to ostateczność. AQUA nigdy nie
zapisuje sekretu w śledzonym pliku, w commicie, w pliku stanu ani
w zgłoszeniu trackera. Pełne zasady:
[`skills/aqua/references/secrets.md`](skills/aqua/references/secrets.md).

## Struktura

```
.claude-plugin/        manifesty pluginu i marketplace
skills/
  aqua/                router + wspólne pliki (protokół, stan, sekrety,
                       zestaw security, zestaw design, harmonogram testów)
  aqua-discover/       etap 1
  aqua-deploy/         etap 2
  aqua-init/           etap 3
  aqua-toolkit/        etap 4
  aqua-agents/         etap 5 + szablony agentów
  aqua-feature/        etap 6
  aqua-finalize/       etap 7
  aqua-tracker/        rozszerzenie o Jirę i Trello
```

Instrukcje skilli są po angielsku. AQUA rozmawia z Tobą w języku, w którym
piszesz.

## Autorzy

- Mateusz Cieśliński ([PyMati](https://github.com/PyMati))
- Antoni Łubisz ([lubisz03](https://github.com/lubisz03)), współautor (rozszerzenie o Jirę)

Skille i pluginy innych autorów, które AQUA rekomenduje, należą do ich
twórców. AQUA ich nie dołącza. Każdy instaluje z oryginalnego repozytorium.

## Licencja

[MIT](LICENSE)
