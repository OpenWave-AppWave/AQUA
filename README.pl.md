<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/brand/openwave-logo-white.svg">
  <img alt="OpenWave" src="assets/brand/openwave-logo-black.svg" height="32">
</picture>

# AQUA

**AI-powered Quality & Unified Application Engineering**

[![Wersja](https://img.shields.io/github/v/release/OpenWave-AppWave/AQUA)](https://github.com/OpenWave-AppWave/AQUA/releases)
[![validate](https://github.com/OpenWave-AppWave/AQUA/actions/workflows/validate.yml/badge.svg?branch=main)](https://github.com/OpenWave-AppWave/AQUA/actions/workflows/validate.yml)
[![Licencja: MIT](https://img.shields.io/github/license/OpenWave-AppWave/AQUA)](LICENSE)

[English](README.md) | Polski

Dokumentacja: [aqua.appwave.dev/pl](https://aqua.appwave.dev/pl)

AQUA to plugin do Claude Code, który prowadzi projekt od pomysłu albo od
kodu, który już masz, do gotowych funkcji, etap po etapie. Decyzje podejmujesz Ty. AQUA sprawdza dostępne
opcje, zadaje pytania, od których coś zależy, przygotowuje środowisko i bez
Twojej zgody nie pomija testów ani przeglądu bezpieczeństwa.

Opiera się na dwóch gotowych narzędziach i własnej metodzie bezpieczeństwa:

- [GitHub Spec Kit](https://github.com/github/spec-kit) - duża funkcja dostaje specyfikację, plan i listę zadań, zanim powstanie kod.
- [Ponytail](https://github.com/DietrichGebert/ponytail) - pilnuje, żeby kodu było mało: najmniejsza zmiana, która w pełni rozwiązuje zadanie.
- Własna metoda bezpieczeństwa AQUA sprawdza każdą dużą funkcję: przegląda diff, zapisuje znaleziska w jednym formacie, każde z nich sprawdza osobnym krokiem, a werdykt wydaje skrypt. Nie potrzebuje żadnego innego skilla. [Skille Trail of Bits](https://github.com/trailofbits/skills), Semgrep, wbudowane w Claude Code `/security-review` oraz Strix do testów OWASP to opcjonalne dodatki, które dają większą głębię.

## Mapa

```mermaid
flowchart TD
    start(["/aqua"]) -- nowy projekt --> s1["1. Discover<br/>cel, problem, stack"]
    start -- istniejący kod --> adapt["1. Adapt, zamiast 1–3<br/>przegląd, kontrole w kopii,<br/>Spec Kit, kolejka"]
    s1 --> s2["2. Deploy<br/>Docker, hosting, dostęp do kont"]
    s2 --> s3["3. Init<br/>finalny stack, scaffold, cold start"]
    s3 --> s4["Toolkit<br/>paczki, skille, serwery MCP"]
    adapt -- po scaleniu --> s4
    s4 --> s5["Agents<br/>subagenci projektu"]
    s5 --> s6["Feature<br/>pętla dla każdej zmiany"]
    s6 --> size{"Mała czy duża?"}

    size -- mała --> sPony["Ponytail<br/>najmniejsza zmiana"]
    sPony --> sSec["Kontrola bezpieczeństwa<br/>/security-review albo pełna<br/>bramka, gdy zmiana jest ryzykowna"]
    sSec --> sTests["Testy<br/>te, których wymagają<br/>zmienione pliki"]
    sTests --> sCommit["Commit"]
    sCommit --> more

    size -- duża --> research["Research<br/>podejście, paczki, ryzyka"]
    research --> questions["Pytania<br/>co najmniej 3"]
    questions --> spec["Spec Kit<br/>specify, clarify, checklist,<br/>plan, tasks, analyze"]
    spec --> impl["Implementacja<br/>z Ponytailem, testy razem z kodem"]
    impl --> review["Przegląd pod kątem nadmiaru<br/>ponytail-review, design<br/>i dostępność"]
    review --> gate["Bramka bezpieczeństwa<br/>przegląd, niezależne sprawdzenie,<br/>werdykt ze skryptu, opcjonalne<br/>skanery, audyt zależności"]
    gate --> tests["Testy<br/>każdy zestaw raz, do tego<br/>własne testy e2e funkcji"]
    tests --> e2e{"T3 albo trzecia<br/>duża funkcja?"}
    e2e -- tak --> full["Pełne testy e2e"]
    e2e -- "nie, odłożone" --> close
    full --> close["Zamknięcie<br/>kryteria akceptacji, commit,<br/>plik stanu"]
    close --> more{"Coś jeszcze w kolejce?"}

    more -- "tak, następna pozycja" --> s6
    more -. "nie, gdy poprosisz" .-> s7["Finalize<br/>CLAUDE.md, AGENTS.md, README"]

    questions -. "zakłada zgłoszenie" .-> tracker["Tracker, opcjonalnie<br/>Jira albo Trello"]
    close -. "aktualizuje zgłoszenie" .-> tracker
    pmap["Mapa produktu, opcjonalnie<br/>procesy, ekrany, przepływ danych"] -. "projekty stają się funkcjami" .-> s6
    close -. "aktualizowana razem z kodem" .-> pmap
    figma["Figma, opcjonalnie<br/>czyta projekt, nic w nim nie zmienia"] -. "ekrany i tokeny" .-> impl
    review -. "porównanie z projektem" .-> figma
```

## Etapy

| Nowy projekt | Istniejący kod | Skill | Co się dzieje | Minimum pytań |
|:-:|:-:|-------|---------------|:-:|
| 1 | – | `aqua-discover` | Określasz cel i problem. Jeśli masz preferencje co do technologii, AQUA je przyjmuje. Jeśli nie, robi research, rekomenduje, a Ty wybierasz. | wg potrzeb |
| 2 | – | `aqua-deploy` | Docker czy nie, gdzie aplikacja będzie działać i dostęp do Twoich kont hostingowych, żeby AQUA mogła wszystko skonfigurować za Ciebie. Pomijany w projektach, których się nie wdraża, na przykład w bibliotece. | 3 |
| 3 | – | `aqua-init` | Zatwierdzasz finalny stack. AQUA tworzy scaffold repo, dodaje Spec Kit, Ponytail, testy, a z Dockerem także kontenery, a potem robi cold start, żeby sprawdzić, że całość działa. | wg potrzeb |
| – | 1 | `aqua-adapt` | Dla projektu, który ma już kod, zamiast Discover, Deploy i Init. AQUA czyta projekt, bezpiecznie uruchamia jego własne testy i narzędzia, na jednej gałęzi dodaje Spec Kit i swoje pliki, a to, czego brakuje, wpisuje do kolejki. | wg potrzeb |
| 4 | 2 | `aqua-toolkit` | AQUA szuka podstawowych paczek, skilli, pluginów i serwerów MCP potrzebnych w tym projekcie. Wybierasz Ty. | 5, istniejący kod: wg potrzeb |
| 5 | 3 | `aqua-agents` | AQUA tworzy mały zespół agentów projektu i każdemu przypisuje skille, których potrzebuje. | 3, istniejący kod: wg potrzeb |
| 6 | 4 | `aqua-feature` | Pętla budowania funkcji. Powtarza się przy każdej zmianie. | 3 na dużą funkcję |
| + | + | `aqua-finalize` | Zalecany po mniej więcej trzech funkcjach. AQUA spisuje CLAUDE.md, AGENTS.md, README i rejestr decyzji na podstawie tego, co powstało. W przejętym projekcie aktualizuje tylko `.aqua/AQUA.md`, chyba że poprosisz o więcej. | wg potrzeb |
| + | + | `aqua-tracker` | Opcjonalny. Synchronizuje duże funkcje z Jirą albo Trello. | wg potrzeb |
| + | + | `aqua-map` | Opcjonalny. Mapa produktu: projektujesz procesy, ekrany i przepływ danych przed budową albo rysujesz je z istniejącego kodu. AQUA aktualizuje mapę przy każdej zmianie. Start: `/aqua map`. | wg potrzeb |
| + | + | `aqua-figma` | Opcjonalny. Czyta projekt z Figmy, nigdy w nim nie zapisuje, a ekrany buduje i sprawdza według niego. Na start wklej link do Figmy w `/aqua`. | wg potrzeb |
| + | + | `aqua-dashboard` | Opcjonalny. Lokalna strona na 127.0.0.1: mapa produktu do oglądania, zmieniania i zatwierdzania, specyfikacje, wybrany stack, etapy i agenci oraz uruchamianie Claude Code z przeglądarki. Start: `/aqua-dashboard`. | brak |

Jeśli nie programujesz, powiedz to. AQUA zapyta wtedy tylko o to, co znasz
z własnej pracy, a decyzje programistyczne podejmie sama i każdą opisze
w jednym zdaniu. Na wszystko, co kosztuje albo instaluje cudzy kod, nadal
czeka na Twoje „tak”.

Punktem wejścia jest `/aqua`. Czyta `.aqua/state.json` w Twoim projekcie
i uruchamia kolejny etap. Gdy oddaje Ci głos, mówi, gdzie
jesteś, co dalej, czy to konieczne, i podaje link do strony o tym kroku.

| Część | Czy trzeba |
|---|---|
| Discover, Deploy, Init albo Adapt przy istniejącym kodzie | Wymagane, raz |
| Toolkit, Agents | Zalecane, raz. Funkcja nigdy na nie nie czeka. |
| Feature | Rdzeń, przy każdej zmianie |
| Finalize | Zalecane, mniej więcej po trzech funkcjach |
| Mapa, Figma, Tracker, Dashboard | Opcjonalne, kiedy chcesz |

`.aqua/state.json` trafia do commita i trzyma to, co dzieli zespół: decyzje
i postęp. Hosty, dane dostępowe, otwarte znaleziska bezpieczeństwa i zgody,
które dajesz AQUA, np. na samodzielny push, zostają w magazynie lokalnym
w folderze gita na Twoim komputerze. Zgoda wpisana do commitowanego pliku
nie daje niczego. Zobacz
[Plik stanu i magazyn lokalny](https://aqua.appwave.dev/pl/docs/concepts/state).

## Pętla budowania funkcji

Zanim AQUA cokolwiek zrobi, ocenia rozmiar zgłoszenia.

**Mała zmiana** to poprawka błędu albo drobna, zamknięta modyfikacja.
Dostaje Ponytail, kontrolę bezpieczeństwa diffa, pasujące do niej testy
i commit. Bez Spec Kit. Zmiana w samych plikach tekstowych nie wymaga ani
kontroli, ani testów.

**Duża funkcja** dodaje nową możliwość, zmienia model danych albo API, albo
dotyka logowania, płatności lub danych osobowych. Przechodzi całą ścieżkę:

1. AQUA sprawdza, jak zrobić to dobrze i które paczki oraz skille mogą pomóc.
2. Zadaje Ci co najmniej 3 pytania.
3. Jeśli działa Jira albo Trello, zakłada zgłoszenie.
4. Uruchamia pełny Spec Kit: specify, clarify, checklist, plan, tasks, analyze. Jeśli programujesz, możesz przed planem włączyć przegląd architektury: AQUA rysuje 2-3 warianty, Ty wybierasz, poprawiasz promptem i zatwierdzasz, a kod czeka na Twoją zgodę.
5. Agenci projektu implementują zadania z Ponytailem.
6. Ponytail przegląda diff pod kątem nadmiaru. Praca nad UI dostaje też przegląd designu i dostępności.
7. Rusza bramka bezpieczeństwa: własny przegląd AQUA, niezależne sprawdzenie każdego znaleziska i werdykt ze skryptu, a do tego opcjonalne skanery, które masz zainstalowane, i audyt zależności.
8. Idą testy, funkcja zostaje zamknięta, a tracker zaktualizowany.

Kod zostaje też tam, gdzie jego miejsce: jeden standard struktury (pakiety według funkcji) jest zapisany w `.aqua/structure.json`, sprawdzany hookami przy każdej edycji i przed zamknięciem funkcji, a agent nie może go poluzować, żeby kontrola przeszła. W istniejącym kodzie decydujesz, czy go włączyć i czy ma ostrzegać, czy blokować.

### Kiedy idą testy

AQUA dobiera kontrole do plików, których dotknęła zmiana, i puszcza każdą
raz. Zmiana tekstu nie uruchamia niczego. Kod dostaje lint, typecheck, testy
unit i smoke oraz testy z nim powiązane. Duża funkcja dostaje wszystkie
zestawy oprócz pełnego e2e, które idą po co trzeciej dużej funkcji. Zmiana
w logowaniu, płatnościach, danych osobowych albo zapisanych danych uruchamia
je od razu, tak samo jak wydanie. Zobacz
[Testy](https://aqua.appwave.dev/pl/docs/concepts/testing).

### Aplikacje webowe

Projekt z interfejsem domyślnie dostaje zestaw skilli do designu:
impeccable, ui-ux-pro-max, frontend-design, web-design-guidelines i przegląd
dostępności. AQUA zapisuje `DESIGN.md`, a każda funkcja z UI powstaje według
niego.

## Mapa produktu

Opcjonalna. Na mapie produktu projektujesz system, zanim powstanie, a potem
AQUA pilnuje, żeby projekt zgadzał się z kodem. Mapa leży w Twoim repozytorium:

- `docs/architecture/system.md`: części systemu, bazy danych i systemy
  zewnętrzne
- `docs/architecture/flows/`: jeden plik na proces biznesowy, na przykład
  „klient rezerwuje wizytę”. Zawiera kroki na diagramie, ekrany, przepływ
  danych, zasady i kod, który je realizuje

```
/aqua map <notatki od klienta, transkrypcja albo pomysł>
/aqua map from code
/aqua map check
```

Od mapy możesz też zacząć nowy projekt: uruchom `/aqua map` w pustym folderze.
Najpierw projektujesz procesy, a `/aqua next` dobiera do nich technologię,
przygotowuje projekt i buduje.

1. **Projekt.** AQUA zamienia notatki w procesy i je rysuje. Poprawiasz je
   zwykłymi słowami i zatwierdzasz. AQUA dzieli je na funkcje i dodaje do
   kolejki.
2. **Istniejący kod.** AQUA rysuje system i procesy, które wybierzesz. Każdy
   krok wskazuje plik i symbol. Zasady odczytane z kodu są oznaczone, dopóki
   ich nie potwierdzisz. Pracuje nad tym wielu agentów jednocześnie, po jednym
   na proces i do pięciu naraz, a potem inny agent porównuje każdy diagram
   z kodem.
3. **Po każdej zmianie.** Skrypt znajduje procesy, których pliki się zmieniły.
   Plugin blokuje commit zamykający zmianę, dopóki mapa nie jest z nią
   uzgodniona. Gdy kod wyszedł inaczej niż projekt, AQUA pyta, co ma ustąpić.

Zanim zobaczysz diagram, AQUA sprawdza jego składnię w Mermaid. Błąd jest
najpierw poprawiany, a projektu z popsutym diagramem nie da się zatwierdzić.

Jeśli programujesz, nowy projekt i kod jego funkcji czekają na Twoją zgodę.
Wtyczka blokuje agentowi udzielenie jej za Ciebie. Jeśli nie programujesz,
AQUA pyta tylko o proces, ekrany i zasady. Więcej:
[Mapa produktu](https://aqua.appwave.dev/pl/docs/concepts/map).

Żeby pracować w przeglądarce, uruchom `/aqua-dashboard`. Żeby otwierać
go z terminala, wykonaj raz `/aqua-dashboard install` w Claude Code, a potem
w dowolnym projekcie wpisuj `aqua .`. Strona sama śledzi pliki projektu,
więc specyfikacje, etapy i zadania są aktualne, gdy Claude pracuje. W zakładce Work
rozmawiasz z Claude Code. Każda wiadomość uruchamia w projekcie `claude -p`
w trybie `acceptEdits`, `manual` albo `plan`, a na prośby o uprawnienia
odpowiadasz na stronie. Obok czatu widzisz, czego dotyczy praca: etapy
funkcji, jej procesy z zaznaczonymi zmienionymi krokami, specyfikację i każdą
zmianę w kodzie. Plik, który należy do innego procesu, jest oznaczony jako poza
zakresem. W zakładce Map porównujesz stan przed i po, zmieniasz proces zwykłymi
słowami albo edytujesz tekst z podglądem na żywo. Projekt zatwierdzasz
przyciskiem. Pliki dla Claude upuszczasz na stronę, a zrzut ekranu wklejasz: brief klienta,
transkrypcję, zdjęcie tablicy. Przycisk Terminal
(Ctrl+`) otwiera Twoją powłokę w folderze projektu.

## Instalacja

W Claude dodasz ją z
[katalogu wtyczek](https://claude.ai/customize/plugins/id/8059726a-be58-42f6-b524-c8455bc7d0d6%40anthropic-plugin-directory?via=directory).
W Claude Code pojawi się w następnej sesji na tym samym koncie. Zobacz
[AQUA dodana w Claude](https://aqua.appwave.dev/pl/docs/from-claude).

Albo w Claude Code, jedna komenda po drugiej:

```
/plugin marketplace add OpenWave-AppWave/AQUA
```

```
/plugin install aqua@aqua
```

Wtyczka pochodzi z najnowszego wydania, przypiętego do commita, a nie
z `main`. Nowe wydanie pobierzesz przez `claude plugin marketplace update aqua`,
a potem `claude plugin update aqua@aqua`.

Możesz też skopiować katalogi z `plugins/aqua/skills/` do
`~/.claude/skills/`. Skopiuj wszystkie: skille etapów czytają wspólne pliki
z sąsiedniego `aqua/references/`. Hooki nie są wtedy instalowane, więc nic
nie jest blokowane automatycznie.

Potem, w pustym katalogu projektu:

```
/aqua Chcę zbudować <Twój pomysł>
```

W projekcie, który ma już kod, po prostu uruchom tam `/aqua`. Zobacz
[Istniejący projekt](#istniejący-projekt).

### Czego AQUA potrzebuje

AQUA sprawdza, czy masz poniższe narzędzia, i proponuje doinstalowanie
brakujących. Niczego nie instaluje bez Twojej zgody.

- Git i środowisko uruchomieniowe wybranego stacku
- [`uv`](https://docs.astral.sh/uv/) dla CLI Spec Kit (`specify`) i do łączenia osobnych repozytoriów
- Python 3 (`python3`) dla skryptów AQUA i strażnika oraz bash do łączenia osobnych repozytoriów
- Ponytail, instalowany z `DietrichGebert/ponytail`
- Docker, jeśli wybierzesz konteneryzację
- Dla rozszerzenia o tracker: serwer MCP Atlassiana (Jira) albo serwer MCP Trello
- Dla rozszerzenia o Figmę: token Figmy tylko do odczytu, serwer MCP Figmy albo oba

## Istniejący projekt

Uruchom `/aqua` w projekcie, który ma już kod. AQUA przejmie go, zamiast
budować od zera. Nic w Twoim folderze nie zmieni się bez Twojej zgody:
testy idą w tymczasowej kopii, a konfiguracja powstaje na osobnej gałęzi.

1. Czyta projekt i pokazuje, co znalazła: części projektu, stack, komendy
   i to, skąd pochodzą, konfigurację wdrożenia, Twoje ustawienia Claude
   Code, Cursora albo Spec Kit oraz sygnały ostrzegawcze, na przykład klucz
   zapisany w repozytorium.
2. Zatwierdzasz jeden plan uruchomienia. AQUA uruchamia Twoją instalację
   zależności, lint, build i testy w tymczasowej kopii głównej gałęzi, tak
   jak zrobiłoby to CI: z lockfile'a, bez Twoich plików `.env` i z pustą
   wartością każdego klucza, który wskazuje zdalną bazę albo usługę.
   Skryptów wdrożenia, migracji ani seedów nigdy nie uruchamia. Plan
   wymienia te klucze, a każde późniejsze polecenie AQUA też zostawia je
   puste. To, co już nie przechodzi, zostaje zapisane, a kolejne funkcje nie
   mogą dodać nowych błędów.
3. Zadaje kilka pytań: czy przez AQUA pracujesz tylko Ty, czy cały zespół,
   jak zmiany trafiają do głównej gałęzi i od czego zacząć.
4. Zatwierdzasz jeden plan zmian. Na nowej gałęzi `aqua/adapt` AQUA dodaje
   tylko własne pliki: `.aqua/`, Spec Kit i jedną linię w CLAUDE.md. Dla
   całego zespołu włącza też plugin w `.claude/settings.json`, a każda
   osoba z zespołu instaluje go raz poleceniem
   `claude plugin install aqua@aqua --scope project`. Jeśli z AQUA
   korzystasz tylko Ty, linia trafia do Twojego CLAUDE.local.md, ale
   `.aqua/` i pliki Spec Kit są mimo to commitowane, więc zespół zobaczy
   skille Spec Kit. Kod produktu i wdrożenie zostają bez zmian. Więcej
   zmienić mogą dwie rzeczy, a plan wymienia każdą zmianę: kontrola
   struktury, jeśli ją włączysz, dodaje hooki i krok w CI, a porządki, jeśli
   się na nie zgodzisz, usuwają albo poprawiają pozostałości po wcześniejszych
   konfiguracjach.
5. Poprawki i brakujące narzędzia trafiają do kolejki funkcji. Scalasz
   gałąź albo otwierasz pull request. Po scaleniu `/aqua` prowadzi dalej:
   najpierw etapy toolkit i agents, jeśli tak zdecydujesz, potem kolejka.
   `/aqua <zmiana>` stawia Twoją zmianę na początku, a `/aqua map from code`
   rysuje architekturę i główne procesy ([Mapa produktu](#mapa-produktu)).

Niektóre projekty wymagają więcej:

- **Spec Kit już jest.** AQUA zostawia Twoją konstytucję, specyfikacje
  i szablony, a dodaje tylko to, czego brakuje.
- **Nie ma jeszcze gita.** AQUA zapisuje `.gitignore` i robi pierwszy
  commit, gdy się zgodzisz.
- **Frontend i backend w osobnych repozytoriach.** Uruchom `/aqua`
  w folderze, w którym leżą oba. AQUA zaproponuje połączenie ich w jedno
  repozytorium z pełną historią każdego z nich albo zostawienie ich osobno.
  Potem zaproponuje funkcję, która wprowadza wspólny kontrakt API, żeby
  zmiana po jednej stronie nie psuła po cichu drugiej.

Podsumowanie na końcu podaje dokładne polecenia, którymi cofniesz
zmiany. Po połączeniu repozytoriów oryginały zostają
w `<folder>-before-aqua`.

## Sekrety

AQUA prosi o dostęp do Twoich kont hostingowych, żeby samodzielnie zrobić
konfigurację. Najpierw proponuje logowanie przez CLI, które uruchamiasz Ty.
Jeśli to nie pasuje, tworzy plik env wpisany do `.gitignore`, który
uzupełniasz. Klucz wklejony na czacie to ostateczność. AQUA nigdy nie
zapisuje sekretu w śledzonym pliku, w commicie, w pliku stanu ani
w zgłoszeniu trackera. Pełne zasady:
[`plugins/aqua/skills/aqua/references/secrets.md`](plugins/aqua/skills/aqua/references/secrets.md).

## Struktura

```
.claude-plugin/        manifest marketplace
plugins/aqua/          plugin: do cache pluginów trafia tylko ten folder
  .claude-plugin/      manifest pluginu
  hooks/               strażnik commitów i edycji oraz stan projektu
                       na początku sesji
  README.md, LICENSE
  skills/
    aqua/              router + wspólne pliki (protokół, stan, sekrety,
                       zestaw security, zestaw design, harmonogram testów,
                       konfiguracja Spec Kit, kontrakt API) + skrypty stanu
                       i strażnika
    aqua-adapt/        etap 1 dla istniejących projektów + skrypty
    aqua-discover/     etap 1
    aqua-deploy/       etap 2
    aqua-init/         etap 3
    aqua-toolkit/      etap 4
    aqua-agents/       etap 5 + szablony agentów
    aqua-feature/      etap 6
    aqua-finalize/     etap 7
    aqua-tracker/      rozszerzenie o Jirę i Trello
    aqua-map/          rozszerzenie o mapę produktu
    aqua-figma/        rozszerzenie o Figmę, tylko do odczytu
    aqua-dashboard/    lokalny panel (specyfikacje, stack, agenci, Claude Code)
  evals/               przypadki dla `claude plugin eval`
site/                  strona z dokumentacją, nie należy do pluginu
```

Instrukcje skilli są po angielsku. AQUA rozmawia z Tobą w języku, w którym
piszesz.

## Współpraca

AQUA to open source, ale bez otwartych kontrybucji. Błędy i pomysły zgłaszaj
w Issues, przez gotowe formularze. Pull requesty otwierają tylko opiekunowie
projektu. Zasady są w [CONTRIBUTING.md](CONTRIBUTING.md) (po angielsku).

## Bezpieczeństwo

Podatność zgłoś prywatnie przez
[GitHuba](https://github.com/OpenWave-AppWave/AQUA/security/advisories/new) albo mailem na office@appwave.dev,
nigdy w publicznym issue. Polityka bezpieczeństwa i opis tego, co AQUA robi na Twoim komputerze, są w
[`.github/SECURITY.md`](.github/SECURITY.md) (po angielsku).

## Autorzy

- Mateusz Cieśliński ([PyMati](https://github.com/PyMati))
- Antoni Łubisz ([lubisz03](https://github.com/lubisz03))
- Jakub Dulas ([jakubdulas](https://github.com/jakubdulas))

Skille i pluginy innych autorów, które AQUA rekomenduje, należą do ich
twórców. AQUA ich nie dołącza. Każdy instaluje z oryginalnego repozytorium.

## Licencja

[MIT](LICENSE)
