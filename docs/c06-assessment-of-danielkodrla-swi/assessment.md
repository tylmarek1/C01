# C06 — Assessment Form (CZ)

## Projekt

```text
Hodnotící tým:        Courtly
Hodnocený tým:        Daniel Kodrla a spol.
Projekt:              Rezervační systém učeben — https://gitlab.com/danielkodrla/swi
Assessed commit/tag:  main @ 65973666c344f1fe92d3274a4789730b3161dd3a ("Merge branch 'c05' into 'main'", 2026-10-19)
                      Kód je shodný s tagem cv5 (git diff cv5 HEAD = jen smazání 6 duplicitních .md v docs/)
Datum:                2026-10-19
```

Převzetí projektu:

```text
How to build / run:   README.md (venv → pip install -r requirements.txt → .env z .env.example → docker compose up -d → migrate → runserver); vše se spouští ze složky src/
How to run tests:     cd src && python manage.py test reservations -v 2
Path to C02:          docs/States-and-invariants.md, docs/OP1-Create.md … docs/OP5-Approve.md, docs/assets/*.svg
Path to C03:          docs/architecture-and-decisions.md (A–L), docs/evidence-and-evolution.md § C03
Path to C04:          — v kurzu bylo C03–C04 jedno zadání (architektura), samostatné C04 Quality & Measurement nebylo zadáno
Path to C05:          docs/architecture-and-decisions.md § "C05 - Detailed Design", docs/evidence-and-evolution.md § C05
```

Hodnoceno proti zadáním v `zadani/` (C01, C02, C03–C04, C05).

Evidence v `kontrola/evidence/`:
- `test_c06_verification.py` + `c06-verification-run.txt`: naše dočasné ověřovací testy proti jejich PostgreSQL;
- `e2e_run.py` + `e2e_run_output.txt` + `e2e_db_state.txt`: průchod běžící aplikací přes HTTP (`runserver`), tedy registrace, login, create, availability, confirm, approve, cancel.

## Stavy

`YES / PARTLY / NO / N/A`

## Baseline

| ID | Odpověď | Evidence / komentář |
|---|---|---|
| B1 Stejná identifikovaná baseline pro docs/code/tests | **YES** | Commit `6597366` na `main`. Docs, `src/` i `src/reservations/tests.py` jsou ve stejném commitu. `git diff cv5 HEAD` mění jen 6 duplicitních `.md` (commit `3517039`), kód a testy jsou shodné s tagem `cv5`, na který odkazuje `docs/evidence-and-evolution.md` § C05. Drobnost: C03 uvádí „Baseline v0.2“, ale tag `v0.2` v repu neexistuje (tagy jsou jen `cv2`, `cv3`, `cv5`). |
| B2 Relevantní produkt nebo testy lze spustit | **YES** | Postup podle `README.md`: venv, `pip install -r requirements.txt` (Django 6.1, psycopg 3.3.6), `.env` z `.env.example`, `docker compose up -d` (postgres:17 na portu 5433), `migrate` (0001–0004 OK), `python manage.py test reservations -v 2` → **Ran 15 tests … OK**. Aplikace spuštěna i přes `runserver` a prošli jsme ji přes HTTP (`e2e_run_output.txt`). Fungují registrace, login, create (student → PENDING, učitel → CONFIRMED), zamítnutí překryvu / neplatného intervalu / kapacity / minulosti, `/availability/` (překryv → false, navazující → true, neplatný → 400), approve správcem (kolize → zamítnuto, bez kolize → CONFIRMED), cancel (cizí uživatel zamítnut, idempotentní opakování, uvolněný termín lze znovu rezervovat). Drobnosti: README neuvádí, že příkazy se spouští ve `src/`. V UI chybí tlačítko Zrušit u `PENDING` (šablona `reservation_detail.html` ho ukazuje jen pro DRAFT/CONFIRMED), backend ale zrušení PENDING umí (OP-4 REQ-11). |

## C02 — Engineering Specification

Vybraná operace: **OP-3 Confirm Reservation** (`docs/OP3-Confirm.md`)
Vybraný business rule / invariant: **BR-02 — exkluzivní zdroj** (`docs/States-and-invariants.md:32-35`)

| ID | Odpověď | Evidence / komentář |
|---|---|---|
| R1 Operation: input + precondition + postcondition/state | **YES** | `OP3-Confirm.md`: vstup = rezervace X (ř. 9), předpoklady ř. 17-22 (existuje, `DRAFT`, nevyžaduje schválení, učebna aktivní), stav po provedení ř. 24-28, změna stavu `DRAFT → CONFIRMED` ř. 32, chybové větve A1-A5 ř. 49-68. Potvrzovací kontrola je definovaná společně pro OP-3 a OP-5 v `States-and-invariants.md:57-66`. |
| R2 Business rule/invariant je jednoznačný | **YES** | Vlastními slovy: *Pro jednu učebnu nesmí v žádném okamžiku existovat dvě rezervace ve stavu `CONFIRMED`, jejichž polootevřené intervaly [start, end) se překrývají (s₁ < e₂ ∧ s₂ < e₁). Blokuje pouze `CONFIRMED`; navazující intervaly (11:00/11:00) nekolidují. Závazně se vynucuje atomicky při vstupu do `CONFIRMED` (OP-3, OP-5).* Zdroj: `States-and-invariants.md:31-35, 38-40, 66`. |
| R3 Operation/rule je konzistentní se state modelem | **YES** | Na úrovni specifikace sedí: přechod `DRAFT → CONFIRMED` (OP-3) je v tabulce přechodů `States-and-invariants.md:22`, ř. 27 říká, že do `CONFIRMED` vedou jen OP-3 a OP-5, a BR-02 se vynucuje právě při těchto vstupech (ř. 34). `docs/assets/StateDiagram.svg` obsahuje stejné přechody (OP-1, OP-3 bez schvalování, OP-4, OP-5). Že kód tento model nedodržuje, řeší R4 / F2. |
| R4 Implementace odpovídá specifikované semantics | **PARTLY** | **Odpovídá:** `services.py:119-137` `confirm()` přijme jen `DRAFT` (ř. 127-132), odmítne studenta / BR-03 (ř. 133-134), `_assert_can_enter_confirmed` (ř. 69-82) kontroluje aktivní učebnu, překryv `CONFIRMED` (`check_availability`, ř. 28-33, `starts_at < end AND ends_at > start` = BR-01) a kapacitu. BR-02 navíc vynucuje DB `ExclusionConstraint` (`models.py:78-90`). **Neodpovídá:** (1) Potvrzovací kontrola bod 2 (DP-2 „ještě nezačal“, DP-3 „provozní doba“) není implementovaná a rezervaci, která už začala, lze potvrdit → **F1**. (2) `create()` (`services.py:96-115`) zapisuje `CONFIRMED` přímo bez `DRAFT` a bez OP-3, takže vzniká třetí vstup do `CONFIRMED`, který spec zakazuje → **F2**. |
| R5 Existuje vhodná verification evidence | **PARTLY** | BR-02 je ověřen dobře: `tests.py:89-101` (overlap → `RESOURCE_ALREADY_BOOKED`, stav `DRAFT`), `119-130` (BR-01 navazující), `103-117` (bypass app checku → constraint), `178-197` (constraint v `pg_constraint`). **Chybí:** test na OP-3 A5 (začatý interval / provozní doba / neaktivní učebna při confirm). `ConcurrentConfirmTests` (`tests.py:214-257`) navzdory názvu není souběžný (sekvenčně + patch `check_availability`). Naším dočasným testem se skutečně paralelními vlákny jsme ověřili, že REQ-10 platí: 2 paralelní confirm → 1× `CONFIRMED`, 1× zamítnuto (`[A4]`, `[A4c]` v `c06-verification-run.txt`). |

## C03 — Architecture

Vybraná responsibility: **Autoritativní rozhodnutí o konfliktu / vynucení BR-02** (C2 tabulka, `architecture-and-decisions.md:193`)
Vybraná interaction: **H1 — Confirm Reservation** (`architecture-and-decisions.md:452-513`, `docs/diagrams/h1-confirm-sequence.puml`)
Vybrané ADR/decision: **ADR-01 — BR-02 vynucuje PostgreSQL `ExclusionConstraint`** (`architecture-and-decisions.md:320-353`)

| ID | Odpověď | Evidence / komentář |
|---|---|---|
| A1 Responsibility + owner jsou explicitní | **YES** | Owner = PostgreSQL Database (`ExclusionConstraint`), `ReservationService.check_availability` je jen informativní: C2 `:193`, cross-view I `:602` („Informativní `checkAvailability` není druhý owner invariantu“), G2 `:404-406` („owns: BR-02 (ExclusionConstraint)“), G3 `:418, :420`, DD DR-04 `:740`. |
| A2 Skutečný code ownership odpovídá architektuře | **YES** | `models.py:78-90` `ExclusionConstraint(name="reservations_confirmed_no_overlap", classroom =, tstzrange(starts_at, ends_at,'[)') &&, condition status='CONFIRMED')`, migrace `0003` (+ `btree_gist`) a `0004`. Ověřeno: (a) jejich test `tests.py:178-197` najde constraint v `pg_constraint`; (b) náš test `[A4b]`: přímý ORM `update(status="CONFIRMED")` mimo `ReservationService` → `IntegrityError / ExclusionViolation`. Ochrana tedy platí i mimo servis, jak tvrdí ADR-01 („bez ohledu na to, jakou cestou se zapisuje“). |
| A3 Dynamic interaction odpovídá skutečnému call path | **PARTLY** | Call path: `views.reservation_confirm` (`views.py:84-95`, authorize = vlastník nebo staff) → `ReservationService.confirm` (`select_for_update`, `services.py:121-125`) → kontrola stavu / BR-03 → `_assert_can_enter_confirmed` → `check_availability` → `_commit_confirmed` (vnořený `atomic`, `IntegrityError → ValidationError`, `services.py:58-66`) → `notifier.reservation_confirmed`. Pořadí lifelines sedí. **Rozdíly:** (1) H1 `:477` `allowConfirmation() DRAFT, BR-03, DP-1/2/3/5`, ale kód nekontroluje DP-2 ani DP-3 (→ F1). (2) H1 `:484-486` posílá notifikaci až po `committed`. V kódu je `confirm()` obalený `@transaction.atomic` (ř. 118), vnitřní `atomic` v `_commit_confirmed` je jen savepoint, takže notifier se volá **před** commitem. Ověřeno testem `[D2]`: `connection.in_atomic_block == True` uvnitř notifieru. |
| A4 ADR/decision odpovídá současné implementaci | **YES** | ADR-01 alternativa B je v kódu (`models.py:78-90`, migrace 0003/0004), `IntegrityError` se překládá na doménovou chybu (`services.py:44-45, 50-54, 60-64`), a to na všech cestách do `CONFIRMED` (create / confirm / approve), jak požaduje J `:634`. Ověřeno skutečným souběhem: `[A4]` 2 paralelní confirm → 1 `CONFIRMED`; `[A4c]` totéž s vypnutým app checkem → constraint zamítne druhý. Poznámka (není finding): kontext ADR `:325` tvrdí, že `select_for_update()` zamyká jen rezervaci. Díky `select_related("classroom","user")` ale `FOR UPDATE` zamyká i řádek učebny, takže potvrzení téže učebny jsou fakticky serializovaná (pozorováno v našem souběhovém testu). |

## C04 — Quality & Measurement

Quality concern: —
Criterion: —

| ID | Odpověď | Evidence / komentář |
|---|---|---|
| Q1 Criterion je skutečně evaluable | **N/A** | V tomto běhu kurzu bylo C03–C04 jedno zadání („Zmapování architektury a definice architektury“, `zadani/SWI_C03_students_bilingual_v10.html`). Samostatné C04 Quality & Measurement zadáno nebylo, takže tým nic takového dodat neměl (C06 nesmí zpětně přidávat požadavky). Odpovídá tomu i repo: žádný C04 artefakt, žádný tag `cv4`. |
| Q2 Measurement měří criterion ve správném contextu | **N/A** | viz Q1 |
| Q3 Decision odpovídá výsledku měření | **N/A** | viz Q1 |

## C05 — Detailed Design & Unit Verification

Vybraná software unit: **Reservation Confirmation** (`ReservationService.confirm` / `approve` + PostgreSQL `ExclusionConstraint`), `architecture-and-decisions.md:712-1017`

| ID | Odpověď | Evidence / komentář |
|---|---|---|
| D1 Design intent je explicitní a pochopitelný | **YES** | DR-01…DR-07 (`:723-731`), ownership (`:735-743`), kontrakt `ReservationConfirmationPort` s pre/post/failures (`:747-778`), structural view (`:782-832`), 4 operace (`:836-890`), pseudokód + rozhodovací tabulka + stavové přechody (`:894-939`), detailní sekvence (`:943-967`). |
| D2 DD odpovídá skutečné implementaci | **PARTLY** | Metody a algoritmus sedí řádek po řádku: pseudokód `:894-917` ↔ `services.py:119-137, 58-82`, tedy `_assert_can_enter_confirmed`, `_commit_confirmed`, `_translate_integrity_error`, `_requires_approval` (role STUDENT). **Rozdíl:** postcondition kontraktu `:767` „Po úspěšném commit je volán `NotificationService.reservation_confirmed`“ a `:741`. V kódu je notifier volán uvnitř stále otevřené vnější transakce (test `[D2]`). Tabulka „Design ↔ implementation consistency“ `:1014` uvádí „Notifikace jen po úspěšném commit — YES“, což neplatí. Navíc DD DR-02 `:726` zužuje „platný interval“ na `ends_at > starts_at`, takže DD sice odpovídá kódu, ale ne C02 potvrzovací kontrole (DP-2/DP-3) → F1. |
| D3 Unit/component tests jsou odvoditelné z DD | **YES** | Tabulka „Tests derived from DD“ `:980-989` (+ `evidence-and-evolution.md:290-299`) mapuje každý test na DD prvek (contract, BR-01 branch, A4 failure, DR-04, notify collaboration, BR-03 boundary, DR-07, ownership). Všechny uvedené testy existují v `tests.py` a procházejí. |
| D4 Relevantní branches/boundaries/states/failures jsou ověřeny | **PARTLY** | Rozhodovací tabulka DD `:921-930` má větve bez testu: neexistující rezervace (`DoesNotExist`), jiný stav než `DRAFT`/`PENDING` (např. `CANCELED`, `CONFIRMED` → `INVALID_STATE`), neaktivní učebna, překročená kapacita **při confirm/approve** (`test_capacity_rule_is_enforced` jde přes `create()` → `full_clean`, ne přes gate), approve s kolizí → zůstává `PENDING` (Operation 4 `:890`). Náš dočasný test `[D4]` ukazuje, že se kód v těchto větvích chová podle DD, takže jde o mezeru v ověření, ne o chybu. Souběh viz R5. |
| D5 Vybraný test má smysluplný oracle/expected result | **YES** | `test_confirm_rejects_overlap_after_draft` (`tests.py:89-101`): oracle = `ValidationError` s `RESOURCE_ALREADY_BOOKED` **a** stav po `refresh_from_db()` zůstává `DRAFT`. Vychází přímo ze specifikace OP-3 A4 (`OP3-Confirm.md:62-64`: „zamítnuto … rezervace zůstává ve stavu DRAFT“) a z DD tabulky `:928`, ne z aktuálního chování kódu. Data testu (posun o 30 min) pokrývají skutečný částečný překryv podle BR-01. |

## Candidate findings

### F1

```text
Source:              C02 (+ C03 H1, C05 DD)
Engineering claim:   Vstup do CONFIRMED (OP-3 i OP-5) je možný jen tehdy, když interval je platný
                     a ještě nezačal a leží v provozní době (DP-1, DP-2, DP-3).
Expected:            docs/States-and-invariants.md:57-62 (Potvrzovací kontrola, bod 2);
                     docs/OP3-Confirm.md:13 (REQ-08), :66-68 (A5 → zamítnuto, zůstává DRAFT);
                     docs/OP5-Approve.md:57, :98-101 (A7 → zamítnuto, zůstává PENDING);
                     H1 architecture-and-decisions.md:477 allowConfirmation() DP-1/2/3/5.
                     Navíc DP-3 platí i pro OP-1 (States-and-invariants.md:50, OP1-Create.md A3).
Observed:            ReservationService._assert_can_enter_confirmed (services.py:69-82) kontroluje jen
                     is_available, překryv a kapacitu; nikde se neporovnává starts_at s now.
                     DP-3 (provozní doba) není implementováno nikde v src/ (grep: žádný výskyt).
                     DD DR-02 (architecture-and-decisions.md:726) podmínku zúžil na ends_at > starts_at.
Evidence:            services.py:69-82, :119-137, :141-153; forms.py:56-90; grep src/ na hodiny/DP-3 bez výsledku
Verification performed:
                     Dočasný test kontrola/evidence/test_c06_verification.py (F1ConfirmationGateTimeRules),
                     proti PostgreSQL z jejich docker-compose:
                     [F1a] DRAFT, začátek před 1 h → confirm() → status=CONFIRMED (očekáváno: zamítnuto)
                     [F1b] PENDING, začátek před 30 min → approve() → status=CONFIRMED (očekáváno: zamítnuto)
                     [F1c] create 23:00–24:00 (DP-3 6:00–22:00) → status=CONFIRMED (očekáváno: zamítnuto)
                     Reprodukováno i v běžící aplikaci přes UI formulář (e2e_run_output.txt):
                     „teacher EC3 23:00-23:45 … → rezervace #4 vytvořena, stav=CONFIRMED“.
                     Žádný test týmu tuto větev (OP-3 A5 / OP-5 A7) nepokrývá.
Result:              VERIFIED FINDING
```

### F2

```text
Source:              C02 (state model) + C03 (G3 ownership přechodů)
Engineering claim:   Create Reservation vytvoří rezervaci ve stavu DRAFT (případně ji převede do PENDING);
                     do CONFIRMED se lze dostat pouze přes OP-3 (z DRAFT) nebo OP-5 (z PENDING).
Expected:            docs/OP1-Create.md:10 (REQ-01), :12 (REQ-03 vytvoření nezablokuje učebnu), :22-24
                     (NONE → DRAFT [→ PENDING]); docs/States-and-invariants.md:20-27 („Do CONFIRMED se lze
                     dostat pouze dvěma cestami“); G3 architecture-and-decisions.md:416-423 (žádný přechod
                     NONE → CONFIRMED); H1/DD: po vstupu do CONFIRMED se volá notifikace.
Observed:            ReservationService.create (services.py:96-115): role != STUDENT → rovnou CONFIRMED,
                     bez DRAFT, bez confirm(), bez notifikace. Student → rovnou PENDING (bez DRAFT).
                     DRAFT tedy nevznikne žádnou cestou UI/API, takže OP-3 confirm (jednotka C05) je
                     v běžícím produktu prakticky nedosažitelný (DRAFT jde vytvořit jen v testech / adminu).
                     Tým to sám zaznamenal (architecture-and-decisions.md:618, J :634), ale spec, stavový
                     model ani G3 neaktualizoval. L1 (:686) navíc uvádí test_teacher_create_becomes_confirmed
                     jako evidenci „success path DRAFT → CONFIRMED“, přitom tento test žádný DRAFT nepoužívá.
Evidence:            services.py:96-115; views.py:48-68, :129-144; tests.py:51-59; architecture-and-decisions.md:618, :634, :686
Verification performed:
                     Dočasný test F2CreateBypassesDraftAndConfirm:
                     [F2] TEACHER: create → CONFIRMED; confirm() called=False; notify_confirmed called=False
                     [F2] OTHER:   create → CONFIRMED; confirm() called=False; notify_confirmed called=False
                     [F2] STUDENT: create → PENDING
                     Běžící aplikace (e2e_run_output.txt): učitel přes formulář → #2 CONFIRMED hned po
                     vytvoření; tlačítko „Potvrdit“ se v detailu nikdy nezobrazí (šablona ho ukazuje jen
                     pro DRAFT). Úspěšný Confirm tak v aplikaci nejde předvést, přestože C02 bod 11/14
                     požaduje demonstraci všech operací a soulad běžící aplikace s baseline v0.2.
                     Zadání C02 §4: „Tým může zvolit jinou politiku, ale musí ji explicitně popsat
                     a používat konzistentně. AI toto rozhodnutí nesmí udělat potichu za vás.“
                     Politika „učitel = rovnou CONFIRMED“ ve specifikaci popsaná není.
                     Vedlejší pozorování: roli si uživatel volí sám při registraci (forms.py:11-31,
                     [F2-note] self-registration as TEACHER valid=True), takže kdokoli se může zaregistrovat
                     jako učitel a schvalovací proces BR-03 obejít.
Result:              VERIFIED FINDING
```

### F3

```text
Source:              C05 (+ C03 H1)
Engineering claim:   Notifikace o potvrzení se volá až po úspěšném commitu; při konfliktu se neodešle.
Expected:            DD kontrakt, postcondition (architecture-and-decisions.md:767), ownership DR-05 (:741),
                     tabulka konzistence „Notifikace jen po úspěšném commit — YES“ (:1014),
                     H1 :484-486 (DB-->>RM: committed → RM->>NI reservationConfirmed).
Observed:            confirm()/approve() jsou obalené @transaction.atomic (services.py:118, :140).
                     Vnitřní atomic v _commit_confirmed (services.py:61) je proto jen savepoint
                     a notifier (services.py:65) se volá dřív, než se vnější transakce commitne.
                     Pokud commit selže (výpadek spojení, chyba při commitu), uživatel dostane
                     notifikaci o potvrzení, které v DB neexistuje.
                     Tabulka konzistence v DD tvrdí YES, aniž by to ověřovala. Test
                     test_notification_not_sent_when_confirm_conflicts ověřuje jen větev konfliktu,
                     ne „až po commitu“.
Evidence:            services.py:58-66, :117-118, :139-140; architecture-and-decisions.md:741, :767, :1014; tests.py:199-211
Verification performed:
                     Dočasný test D2NotifyAfterCommit (TransactionTestCase, reálná transakce):
                     [D2] uvnitř notifieru connection.in_atomic_block == True, tedy transakce ještě není commitnutá.
Result:              VERIFIED FINDING
```

## Owner disposition

*Vyplní vlastnící tým (danielkodrla/swi).*

| Finding | ACCEPTED / REJECTED / DEFERRED | Reason/evidence | Action / no-change |
|---|---|---|---|
| F1 | | | |
| F2 | | | |
| F3 | | | |
