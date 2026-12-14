# Demo AQUA: zapis tekstowy

Nagranie ekranu bez dźwięku, 29 sekund. Wtyczka AQUA działa w Claude Code w terminalu, w pustym folderze
`~/habit-tracker`. Nagranie jest przyspieszone: przerwy, w których model myśli, są wycięte, a część fragmentów leci
trochę szybciej. Fragmenty ekranu powitalnego Claude Code z danymi konta są rozmyte. Teksty w terminalu są po
angielsku, tak jak na ekranie. Poniżej podajemy je w oryginale, a w nawiasach po polsku.

## 01. Dodajesz marketplace i instalujesz wtyczkę

Ekran powitalny Claude Code (wersja 2.1.346, folder `~/habit-tracker`). Użytkownik wpisuje:

    /plugin marketplace add OpenWave-AppWave/AQUA

Claude Code odpowiada: „Added marketplace: aqua” (dodano marketplace aqua). Użytkownik wpisuje:

    /plugin install aqua@aqua

Claude Code odpowiada: „Successfully installed plugin: aqua@aqua (scope: user)”. To znaczy, że wtyczka jest
zainstalowana, pochodzi z github:OpenWave-AppWave/AQUA i może uruchamiać kod na tym komputerze z dostępem do plików
i powłoki. Wczytano 1 wtyczkę, 10 umiejętności i 6 agentów.

## 02. Opisujesz projekt jednym zdaniem

Użytkownik wpisuje:

    /aqua I want to build a habit tracker for small teams

(Chcę zbudować aplikację do śledzenia nawyków dla małych zespołów).

## 03. Folder jest pusty, więc AQUA zaczyna od etapu 1: Discover

AQUA: „I'll start by reading AQUA's protocol and checking for existing state” (Najpierw czytam protokół AQUA
i sprawdzam, czy istnieje zapisany stan). Uruchamia jedno polecenie w powłoce. Potem pisze: „Empty folder, no state →
stage 1, aqua-discover” (Pusty folder, brak stanu, więc etap 1, aqua-discover). Wczytuje umiejętność
`aqua:aqua-discover`.

## 04. Discover pyta o decyzje, od których zależy reszta projektu

AQUA: „Stage 1: defining the project. You've said it's a habit tracker for small teams. A few decisions will shape
everything after this:” (Etap 1: definiujemy projekt. Piszesz, że to tracker nawyków dla małych zespołów. Kilka
decyzji ukształtuje wszystko, co będzie dalej).

Formularz z zakładkami Core problem (główny problem), App type (typ aplikacji), MVP scope (zakres MVP), Stack
i Submit (wyślij).

Pytanie 1: „What problem should the team habit tracker solve first?” (Jaki problem tracker ma rozwiązać najpierw?)

1. Peer accountability (Recommended). Wzajemna motywacja, opcja zalecana. Członkowie zespołu widzą swoje odhaczenia
   i serie, dopingują się nawzajem. Towarzysko, bez presji.
2. Lead visibility. Wgląd dla lidera. Lider ustala nawyki (np. notatki z porannego stand-upu, code review)
   i sprawdza, czy są wykonywane. Bardziej narzędzie do zarządzania.
3. Personal habits, shared. Osobiste nawyki, częściowo wspólne. Każdy śledzi własne, prywatne nawyki i wybiera,
   które zobaczy zespół.
4. Type something else. Wpisz własną odpowiedź.

Użytkownik wybiera odpowiedź 1.

## 05. Pytanie po pytaniu: problem, typ aplikacji, zakres MVP, stack

Pytanie 2: „What kind of app should the habit tracker be?” (Jaką aplikacją ma być tracker?)

1. Responsive web app / PWA (Recommended). Responsywna aplikacja webowa lub PWA, opcja zalecana. Jeden kod na
   komputer i telefon, można ją dodać do ekranu głównego. Najszybciej do wdrożenia.
2. Native mobile app. Natywna aplikacja mobilna na iOS i Androida (np. React Native). Lepsze przypomnienia i praca
   offline, ale dochodzi publikacja w sklepach z aplikacjami.
3. Slack/Teams bot + small web UI. Bot na Slacku lub w Teams i prosty panel w przeglądarce. Zespół odhacza nawyki
   tam, gdzie już rozmawia, a historia jest w panelu.
4. Type something else. Wpisz własną odpowiedź.

Użytkownik wybiera odpowiedź 2, aplikację mobilną.

Pytanie 3, można zaznaczyć kilka odpowiedzi: „What should the first usable version of the habit tracker include?”
(Co ma się znaleźć w pierwszej używalnej wersji?)

1. Teams, invites, daily check-ins. Zespoły, zaproszenia, codzienne odhaczanie. Tworzysz zespół, zapraszasz ludzi
   linkiem lub mailem, definiujesz nawyki i odhaczasz je każdego dnia.
2. Streaks and team dashboard. Serie i panel zespołu. Serie każdej osoby i widok tego, kto odhaczył nawyki dziś
   i w tym tygodniu.
3. Reminders. Przypomnienia mailem lub powiadomieniem push, gdy ktoś jeszcze nie odhaczył nawyku.
4. Comments / reactions. Komentarze i reakcje. Krótkie reakcje lub komentarze pod odhaczeniami, żeby się
   wzajemnie dopingować.
5. Type something else. Wpisz własną odpowiedź.

Użytkownik zaznacza odpowiedź 1. Nagranie kończy się na tym pytaniu. Pytanie o stack i zakładka Submit są jeszcze
przed nim.
