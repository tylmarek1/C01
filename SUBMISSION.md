# Final project submission / Závěrečné odevzdání

Zadání: `docs/course/final-submission.md`. Tento soubor je rozcestník k existujícím
artefaktům; cesty jsou relativní ke kořeni projektu. Co není ověřené, je tak označené.

## 1. Identification / Identifikace

- **Projekt / doména:** Courtly — rezervace sportovních kurtů (tenis, volejbal, badminton).
- **Tým / cvičení:** VTG Courts, cvičení C/04 (S. Štolfa, pondělí 9:00–10:30, POREB113).
- **Členové (jméno, login):** Marek Tyl (TYL0046), Adam Mikoláš (MIK0542), Adam Vrána (VRA0163), Josef Glogar (GLO0064).
- **Repozitář:** https://github.com/tylmarek1/C01 (veřejný; PR, review a CI běhy jsou dostupné tam).
- **Odevzdaná verze:** *DOPLNIT při odevzdání: tag/commit, ze kterého je ZIP.* Poslední release je `v4.2.0` (`07f6d49`, C09 release změny CR-01). Na `main` za ním je ošetření rizika R-07 (PR #105, `d1823b4`) a podklady C12.
- **Build, spuštění, testy:** `README.md` § „Run“ (včetně „Port 5432 already taken“); podrobně `backend/README.md` § „Run“, „Tests“, „Configuration“ a `frontend/README.md`. Testy: `cd backend && uv run pytest -q` proti skutečnému PostgreSQL 16 (vlastní databáze `<db>_test`); `cd frontend && npm ci && npm run build && npm run lint`. CI: `.github/workflows/ci.yml` (backend na PostgreSQL 16, frontend build + lint).
- **Testovací data a konfigurace:** `cd backend && uv run python -m reservations.seed` (idempotentní demo data, vypíše demo účty); konfigurace jen proměnnými prostředí, `backend/README.md` § „Configuration (`.env`)“. Data pro validaci C12: `docs/c12/c12_kit.py` a `docs/validation-plan.md` § „Příloha“.

## 2. Product status / Stav produktu

Specifikace: `docs/specification.md` (baseline v0.4, schválená všemi čtyřmi, §11). Ověření = automatické testy, které běží v CI (520 passed na `d1823b4`), plus živé běhy v `docs/evidence-and-evolution.md`.

| Function / rule | Specified | Designed | Implemented | Verified | Evidence or known gap |
|---|---|---|---|---|---|
| Create Reservation | YES — OP-01 (REQ-01…03, VE-01.x) | YES — C03 G2 (`api/reservations.py` → `rules.py` → DB constraint) | YES — `create_reservation` v `backend/src/reservations/api/reservations.py` | YES | `backend/tests/test_spec_baseline.py` `test_ve_01_*`; živý běh `docs/evidence-and-evolution.md` § „Evidence C02“ OP-01 |
| Check Availability | YES — OP-02 (VE-02.x) | YES — C03 G2 | YES — `GET /courts/{id}/availability` (`api/courts.py`) | YES | `test_spec_baseline.py` `test_ve_02_*`, `test_opening_hours_api.py` VE-02.8; živý běh § „Evidence C02“ OP-02. Známá mezera: denní přehled dostupnosti (G-01) je mimo baseline (spec §9) |
| Confirm Reservation | YES — OP-03 (REQ-04, 05, 07) | YES — C03 (ADR-005), C05 DD | YES — `confirm_reservation`, `lifecycle.transition()` | YES | viz §3 (deklarovaná funkce) |
| Cancel Reservation | YES — OP-04 (BR-03 vč. storno lhůty v0.4) | YES — C05 `check_cancellable`, C08 Change Card | YES — `cancel_reservation`, `lifecycle.check_cancellable` | YES | `test_spec_baseline.py` `test_ve_04_1…8`, `test_cancel_cutoff_api.py` VE-04.9…12, `test_c08_cancel_baseline.py` |
| Approval workflow (C02 v0.2) | YES — OP-05 Approve, OP-06 Reject, REQ-10/11, BR-11/12 | YES — `docs/change-c02-impact.md`; C03 G3; C05 GUARDS | YES — `approval_service.py`, `approve`/`reject` v `api/reservations.py`, `worker._expire_stale_approvals` | YES | `backend/tests/test_approval_api.py` VE-05…VE-08; živý běh § „Evidence C02“ OP-05/06 + expirace |
| BR-02 Exclusive Resource (žádný překryv blokujících stavů) | YES — BR-02 | YES — ADR-001 | YES — `ExcludeConstraint no_overlapping_active_reservations` (`models/reservation.py`) | YES | `test_ve_01_9` (souběžné create), `test_approval_api.py` guard „constraint = ACTIVE_RESERVATION_STATUSES = BR-02“; C01 spike `test_persistence_spike.py` |
| BR-09 Lifecycle (jediný zapisovatel stavu) | YES — BR-09, §5.2 | YES — C05 DD | YES — `lifecycle.py` (`ALLOWED_TRANSITIONS`, `GUARDS`) | YES | `test_lifecycle.py` DD-T1…T9; `test_architecture.py` (stav mění jen Lifecycle) |
| BR-03 storno lhůta 2 h (C08 CR-01, v0.4) | YES | YES — Change Card | YES — `rules.CANCEL_CUTOFF` | YES | `test_cancel_cutoff_api.py`; § „C08“, „C09“ |
| BR-12 žádost má vždy termín (R-07) | YES — BR-12 | YES — C05 tabulka D | YES — `approval_service.submit_for_approval` + check constraint `reservation_pending_approval_has_deadline` (migrace `0007`) | YES | `backend/tests/test_r07_approval_deadline.py`; § „Follow-up 2026-12-05 — R-07 treated“ |

Další funkce aplikace (platby, ceník, čekací listina, chat, notifikace, …) jsou mimo specifikační baseline (`docs/specification.md` §9); mají vlastní testy v `backend/tests/`, ale nejsou předmětem tohoto hodnocení.

## 3. Declared completed functionality / Deklarovaná dokončená funkcionalita

- **Vybraná funkce:** **Confirm Reservation** (OP-03) — stejná inženýrská linie jako C03 (AS-IS trace a ADR-005), C05 (DD Reservation Lifecycle) a C07 technical review.
- **Uživatelský cíl a výsledek:** hráč má kurt opravdu zajištěný. Na běžném kurtu se 5minutový hold (`PENDING`) změní na `CONFIRMED`; na kurtu se schvalováním se z něj stane žádost `PENDING_APPROVAL` s termínem pro rozhodnutí správce (BR-12). Kurt přitom stále blokuje (BR-02) a nic se nesmí ztratit při souběhu ani při výpadku push notifikací.
- **Scénáře:** hlavní OP-03 kroky 1–6 (5a běžný kurt, 5b kurt se schvalováním); alternativní/chybové: vypršelý hold (REQ-05, VE-03.3), jiný stav než `PENDING` (VE-03.2, VE-03.10), neaktivní kurt (VE-03.4), cizí uživatel (VE-03.5), souběh Confirm ‖ Cancel (REQ-07, VE-03.6), správce potvrzuje za hráče (VE-03.9).

| Existing artifact / claim | Exact path + locator |
|---|---|
| Requirements, scenarios and acceptance conditions | `docs/specification.md` §4 OP-03 (REQ-04, REQ-05, REQ-07, VE-03.1…VE-03.10); BR-06, BR-11, BR-12 v §3 |
| Use case, activity and state views; business rules/invariants | `docs/specification.md` §5.1 (use case), §5.2 (stavový diagram), §5.3 (aktivitní diagramy); §3 BR-02, BR-06, BR-09, BR-11, BR-12 |
| Architecture (ownership, interfaces, static/runtime view), relevant ADR | `docs/architecture-and-decisions.md` § „C03 Part A“ (AS-IS trace Confirm, A1–A8 — historický stav), § „C03 — Architecture“ B (drivery), G1 kontext, G2 TO-BE statický pohled, G3 vlastnictví přechodů, G4 runtime/deployment; **ADR-005** (transakční outbox pro Web Push), ADR-001 (exclusion constraint) |
| Design sequence and class diagram | tamtéž H1 (design sekvence Confirm, TO-BE), H2 (návrhový diagram tříd); C05 § „Focused structural view“, § „Detailed sequence“ |
| Detailed design (unit, contract, significant logic and branches) | `docs/architecture-and-decisions.md` § „C05 Detailed Design“: „Selected architecture unit“, „Design elements and ownership“ (D1–D7), „Key interface(s) / contract(s)“, „Algorithm / decision logic“, „DD decisions intentionally left to code“ |
| Actual implementation and persistent state handling | `backend/src/reservations/api/reservations.py` `confirm_reservation` (zámek řádku `FOR UPDATE`); `backend/src/reservations/lifecycle.py` `ALLOWED_TRANSITIONS`, `GUARDS`, `check_transition`, `transition`; `backend/src/reservations/approval_service.py` `submit_for_approval`; `backend/src/reservations/models/reservation.py` (`ExcludeConstraint`, check constrainty); `backend/src/reservations/worker.py` `_expire_stale_holds`, `_expire_stale_approvals`; outbox: `notifications.notify`, `push_delivery.py`; schéma: `backend/src/reservations/migrations/versions/` (Alembic, ADR-006) |
| Verification cases (positive + relevant negative/boundary) | `backend/tests/test_spec_baseline.py` `test_ve_03_1…7`; `backend/tests/test_approval_api.py` `test_ve_03_8`, `_8b`, `_8c`, `_9`, `_10`; `backend/tests/test_lifecycle.py` `test_dd_t1…t9` (DD-T2 rozhodovací tabulka Confirm, DD-T3 hranice termínu, DD-T7 postconditions a all-or-nothing); `backend/tests/test_push_api.py` `test_confirm_commits_before_any_push_is_attempted` (ADR-005); `backend/tests/test_architecture.py` |
| Executed test results / oracle / tested version | Oracle = specifikace, ne kód (`docs/evidence-and-evolution.md` § „Follow-up 2026-10-19 — DD-T1 checks the code against BR-09“). Běhy: § „C03 — Architecture Evidence“ (L1), § „C05 DD Verification Evidence“ (9 DD testů, `c05-detailed-design`), § „Evidence C02“ (živý běh OP-03 na běžícím API); aktuálně CI 520 passed na `d1823b4` (PR #105) |
| Related findings, changes and relevant operational/validation evidence | C06 nález F1 (Approve bez kontroly výchozího stavu) opraven v Lifecycle, `v4.1.1` (§ „C06 Internal Evidence Assessment“); C10 výpadek DB při Confirm → 503 + log (§ „C10“, `docs/operations-trials.md`); C12 úloha A1 ověřuje Create → Confirm s člověkem (`docs/validation-plan.md` § „C12“); R-07 (§ „Follow-up 2026-12-05“) |

- **Známá omezení v tomto rozsahu:** souběh je ověřen v testech na jedné instanci API (`FOR UPDATE` + exclusion constraint), ne pod zátěží; hranice termínů jsou ověřené s injektovaným časem, API testy s okraji v minutách; push notifikace dorazí se zpožděním, pokud řádky přeskakuje `SKIP LOCKED` (riziko R-08, přijaté); C12 (validace s uživatelem) *DOPLNIT po sezení*.

## 4. Index of existing deliverables / Index existujících výstupů

| Assignment | Existing artifact locations, version / evidence / gap |
|---|---|
| C01 — Project Frame, review, engineering spike, walking skeleton | `docs/intent-and-change.md` (Project Frame + „Update after C02“); `docs/evidence-and-evolution.md` § „C01 Engineering Spike“ (varianta A Persistence); `backend/tests/test_persistence_spike.py`; review cyklus PR #5 (non-author review, 2026-09-14); zadání `docs/course/C01.md` |
| C02 — Specification v0.1/v0.2, approval change, behavior verification | `docs/specification-v0.1.md`, `docs/specification-v0.2.md` (zmrazené), dále v0.3 a aktuální v0.4 `docs/specification.md`; analýza dopadu `docs/change-c02-impact.md` (psaná před úpravou spec); testy `test_spec_baseline.py` (VE-01…04), `test_approval_api.py` (VE-05…08); živý běh § „Evidence C02“; schválení týmem 2026-10-12 (§11 každé baseline) |
| C03–C04 — AS-IS, architecture, decisions, design, implementation/conformance | `docs/architecture-and-decisions.md` § „C03 Part A“ (AS-IS), § „C03 — Architecture“ B–L, ADR-005, „Amendment (2026-10-08)“; evidence § „C03 — Architecture Evidence“; tag `c03-architecture`, PR #71. C04 jako samostatné zadání neexistovalo (C03 zabralo jeho místo) |
| C05 — Detailed design, derived tests, execution and DD/code consistency | `docs/architecture-and-decisions.md` § „C05 Detailed Design“; `backend/tests/test_lifecycle.py` DD-T1…T9; evidence § „C05 DD Verification Evidence“ (vč. „Design ↔ implementation mismatch“ a „Resolution“); tag `c05-detailed-design`, PR #91 |
| C06 — Assessment of another team, received findings and owner disposition | Náš posudek týmu danielkodrla/swi: `docs/c06-assessment-of-danielkodrla-swi/` (formulář + důkazy; odevzdáno jako GitLab MR !6, 2026-10-19). Posudek týmu HAH na náš `v4.1.0` a naše dispozice (F1, F2 přijaty a opraveny, F3 zamítnut): evidence § „C06 Internal Evidence Assessment“; opravy v `v4.1.1` (PR #95) |
| C07/C08 (CP1) — A Technical Review, B Risks, C Six-slide Status Report | Původní prezentované soubory beze změny: `docs/cp1-presented-2026-11-01/` (`A-technical-review-C06-findings.pptx`, `B-risk-register.md`, `C-status-report.pptx`, baseline `v4.1.0`). B v repu: evidence § „Risk Assessment“ (R-01…R-06) + „Follow-up 2026-11-02“ + „Follow-up 2026-11-29“ (sloučený registr R-01…R-08, co obhajoba ukázala a stav akčního plánu P1–P4). Reporting baseline `v4.1.2` |
| C08 — Controlled Change, baseline tests, impact/options and decision | Change Card `docs/intent-and-change.md` § „C08 / CR-01“ (Change Request, Impact Matrix, Options Matrix, rozhodnutí ACCEPT A); testy na before baseline TC-C08-01/02 `backend/tests/test_c08_cancel_baseline.py`, evidence § „C08 — Controlled Change evidence“ (PASS); PR #100 |
| C09 — Change outcome, review, integration/regression, build/CI, clean checkout, release | Evidence § „C09 — CR-01 implemented“ (kroky 0–7), „Follow-up 2026-11-29 — clean checkout on a second machine“, „Follow-up 2026-11-30 — review, merge and release `v4.2.0`“; spec v0.4; `backend/tests/test_cancel_cutoff_api.py`; CI `.github/workflows/ci.yml`; `CHANGELOG.md` § [4.2.0]; tag `v4.2.0`; PR #102. Mezera: clean checkout jiným členem než autorem NOT RUN; review bez komentářů (merge non-autorem po zeleném CI) |
| C10 — Four operational situations, observed outcomes and logs | Protokol s předem zapsanými očekáváními `docs/operations-trials.md`; záznam evidence § „C10 — Operational situations and logs (executed)“; nalezená chyba (výpadek DB → visící request bez logu) opravena v PR #103 (connect timeout + logovaná 503). Mezery: `/health` nekontroluje DB; log při graceful shutdown NOT VERIFIED |
| C11 — All four validation plans A–D | `docs/validation-plan.md` § 0 (společný základ), A (pozorované úlohy), B (rozhovor + použití), C (scénářové akceptační posouzení), D (krátký pilot); PR #101 |
| C12 — Executed validation, findings and conclusion | Výběr metody a úpravy protokolu zapsané před provedením: `docs/validation-plan.md` § „C12“; nástroj pro přípravu dat a readback `docs/c12/c12_kit.py`. *DOPLNIT po sezení s účastníkem: záznam, zjištění, rozhodnutí, omezení.* Zatím **NOT RUN** |

## 5. Final engineering conclusion / Závěrečné technické zhodnocení

- **Co lze skutečně dodat a předvést:** čtyři základní operace (Create, Check Availability, Confirm, Cancel) a schvalovací proces (Approve, Reject, expirace žádosti) podle specifikace v0.4, včetně storno lhůty CR-01. Opora: 520 automatických testů v CI proti skutečnému PostgreSQL s orákly ze specifikace (VE-xx, DD-Txx), živé běhy v evidenci (C02, C03, C10) a release `v4.2.0`; jeho kandidát (`9ae1d79`) prošel i čistým klonem na druhém stroji (Windows, 515 passed).
- **Nejdůležitější technické rozhodnutí a jeho cena:** invariant „kurt nesmí být dvakrát obsazený“ vynucuje databáze (ADR-001, exclusion constraint) a stav rezervace mění jediná jednotka, Lifecycle (C05). Díky tomu souběžné požadavky nemohou vytvořit překryv ani přepsat terminální stav, a to i u cest přidaných později (waitlist, schvalování). Cena: vazba na PostgreSQL (GiST, `tstzrange`) a nutnost zamykat řádek před každým přechodem; to je kontrakt, který kód zatím jen dodržuje, nevynucuje (`lifecycle.transition` docstring). Na to navazuje ADR-005 (outbox): Confirm nikdy nečeká na push službu, za cenu zpožděného doručení.
- **Co je neúplné, neověřené nebo blokované a co z toho plyne:**
  - C12 validace s uživatelem: *DOPLNIT*.
  - Clean checkout jiným členem než autorem (C09 krok 5, riziko R-01, akce P3): NOT RUN → tvrzení „reprodukovatelné z README pro kohokoli z týmu“ je doložené jen jedním člověkem na dvou strojích.
  - Review změn bylo jen merge non-autorem po zeleném CI, bez zaznamenaných komentářů; schválení spec v0.4 dvěma členy je slovní.
  - `/health` nekontroluje databázi; log při graceful shutdown neověřen (C10).
  - Několik testů porovnává čas databáze s časem aplikace; při posunu hodin Docker VM vůči hostiteli (Windows) padají 4 testy push notifikací a 1 test chatu (CI na Linuxu prochází) — evidence § „Follow-up 2026-12-05“.
- **Release decision:** **CONDITIONAL** pro rozsah ve §2. Chování je implementované a ověřené testy i živými běhy (výše); podmínky, které zbývají, se týkají nezávislosti ověření (clean checkout jiným členem, záznam review) a validace s uživatelem, ne funkčnosti. Evidence: § „C09“ Step 7 a „Follow-up 2026-11-30“.
