# Confirm Reservation od cíle po test

[← Domů](README.md)

**Confirm Reservation (OP-03)** je funkce, kterou deklarujeme jako dokončenou
([`SUBMISSION.md` §3](../../SUBMISSION.md#3-declared-completed-functionality--deklarovaná-dokončená-funkcionalita)).
Táhne se celým kurzem: AS-IS a architektura v C03, detailní návrh v C05, technical review v CP1.
Tady ji projdeme vrstvu po vrstvě. Každý krok odkazuje na místo, kde je doložený.

## 1. Cíl uživatele

Hráč chce mít kurt **opravdu zajištěný**. Po vytvoření rezervace drží slot 5 minut (`PENDING`).
Potvrzením se na běžném kurtu stane `CONFIRMED`. Na kurtu se schvalováním vznikne žádost
`PENDING_APPROVAL` s termínem, do kdy musí rozhodnout správce. Kurt přitom blokuje pořád a nic se
nesmí ztratit při souběhu ani při výpadku push služby.

## 2. Požadavky a scénáře

[`specification.md` OP-03](../specification.md#op-03--confirm-reservation--changed):

| | |
|---|---|
| Požadavky | **REQ-04** (kdy je Confirm přijat a co z něj vznikne podle kurtu), **REQ-05** (vypršelý hold nejde potvrdit), **REQ-07** (souběžné změny jedné rezervace proběhnou postupně, terminální stav se nepřepíše) |
| Hlavní scénář | kroky 1–6; 5a běžný kurt → `CONFIRMED`, 5b kurt se schvalováním → `PENDING_APPROVAL` + termín + notifikace správcům |
| Alternativy a chyby | jiný stav než `PENDING`, vypršelý hold, neaktivní kurt, cizí uživatel → stav se nemění; souběh Confirm ‖ Cancel → vždy `CANCELLED` (mimo storno lhůtu; uvnitř ní rozhodne první zápis, VE-03.6b) |
| Akceptační příklady | VE-03.1…VE-03.10 (tabulka přímo pod OP-03) |

## 3. Pravidla a stavový model

| Pravidlo | Co říká pro Confirm | Kde |
|---|---|---|
| BR-02 | blokující rezervace se nepřekrývají; `PENDING` i `PENDING_APPROVAL` blokují | [spec §3](../specification.md#br-02--exclusive-resource-invariant--changed-blocking-set-1) |
| BR-06 | hold platí 5 minut, končí opuštěním `PENDING` | [spec §3](../specification.md#br-06--hold--unchanged) |
| BR-09 | povolené přechody a jejich podmínky; jinak `CONFLICT` | [spec §3](../specification.md#br-09--lifecycle-allowed-transitions-single-definition--changed) |
| BR-11 | do `CONFIRMED` na kurtu se schvalováním vede jen Approve | [spec §3](../specification.md#br-11--approval-invariant--new) |
| BR-12 | žádost má vždy termín rozhodnutí | [spec §3](../specification.md#br-12--approval-deadline--new) |

Pohledy: [use case §5.1](../specification.md#51-use-case-diagram--changed-two-use-cases-for-an-existing-actor),
[stavový diagram §5.2](../specification.md#52-state-diagram--changed),
[aktivitní diagramy §5.3](../specification.md#53-activity-diagrams).

## 4. Architektura

- **Historický stav (AS-IS, před C03):** [C03 Part A](../architecture-and-decisions.md#c03-part-a--as-is-trace-confirm-reservation).
  Trace ukázal, že `notify()` volal push službu se zamčeným řádkem a před commitem
  ([A8](../architecture-and-decisions.md#a8-question-for-the-next-part-of-c03)). Popisuje stav
  před změnou, ne dnešní kód.
- **Drivery a rozhodnutí:** [B](../architecture-and-decisions.md#b-architectural-drivers) →
  [E1–E3](../architecture-and-decisions.md#e1-two-materially-different-alternatives) →
  [ADR-005 (outbox)](../architecture-and-decisions.md#adr-005-deliver-web-push-through-a-transactional-outbox-drained-by-a-background-dispatcher);
  BR-02 drží [ADR-001](../architecture-and-decisions.md#adr-001-enforce-no-overlapping-confirmed-reservations-with-a-postgresql-exclusion-constraint).
- **TO-BE pohledy:** [G2 statický](../architecture-and-decisions.md#g2-to-be-static-architecture),
  [G3 kdo vlastní který přechod](../architecture-and-decisions.md#g3-transition-ownership-v02-statechart-52),
  [G4 runtime](../architecture-and-decisions.md#g4-runtime--deployment-mapping).
- **Návrhová sekvence a třídy:** [H1](../architecture-and-decisions.md#h1-design-sequence-confirm-reservation-to-be),
  [H2](../architecture-and-decisions.md#h2-focused-design-class-diagram) (H2 je historický pohled C03 s `_check_guards`;
  aktuální: C05 § [Focused structural view](../architecture-and-decisions.md#focused-structural-view) + dodatky).

## 5. Detailní návrh (C05)

Jednotka **Reservation Lifecycle** (`lifecycle.py`):
[vybraná jednotka](../architecture-and-decisions.md#selected-architecture-unit) →
[odpovědnosti D1–D7](../architecture-and-decisions.md#detailed-responsibilities) →
[prvky a vlastnictví](../architecture-and-decisions.md#design-elements-and-ownership) →
[kontrakt `check_transition` / `transition`](../architecture-and-decisions.md#key-interfaces--contracts) →
[sekvence](../architecture-and-decisions.md#detailed-sequence) →
[rozhodovací logika](../architecture-and-decisions.md#algorithm--decision-logic).
Co se po C05 změnilo, je zapsané jako dodatky na konci téže sekce, ne přepisem.

## 6. Kód

| Krok scénáře | Kód |
|---|---|
| 1–2 načtení a serializace (`FOR UPDATE`) | `confirm_reservation` v [`api/reservations.py`](../../backend/src/reservations/api/reservations.py) |
| 3–4 kontrola přechodu a podmínek, volba cíle podle kurtu | `ALLOWED_TRANSITIONS`, `GUARDS`, `check_transition`, `transition` v [`lifecycle.py`](../../backend/src/reservations/lifecycle.py) |
| 5b žádost a termín | `submit_for_approval` v [`approval_service.py`](../../backend/src/reservations/approval_service.py) |
| BR-02, BR-12 v databázi | `ExcludeConstraint` a check constrainty v [`models/reservation.py`](../../backend/src/reservations/models/reservation.py); migrace v [`migrations/versions/`](../../backend/src/reservations/migrations/versions/) |
| 6 notifikace (outbox) | `notify` v [`notifications.py`](../../backend/src/reservations/notifications.py), odeslání v [`push_delivery.py`](../../backend/src/reservations/push_delivery.py) |
| vypršení holdu a žádosti | `_expire_stale_holds`, `_expire_stale_approvals` v [`worker.py`](../../backend/src/reservations/worker.py) |

## 7. Testy

| Co ověřují | Testy |
|---|---|
| Hlavní scénář na běžném kurtu, slot zůstává blokovaný | `test_ve_03_1_*` v [`test_spec_baseline.py`](../../backend/tests/test_spec_baseline.py) |
| Chyby: jiný stav, vypršelý hold, neaktivní kurt, cizí uživatel | `test_ve_03_2_*` … `test_ve_03_5_*` (tamtéž) |
| Souběh Confirm ‖ Cancel → vždy `CANCELLED` (REQ-07) | `test_ve_03_6_confirm_racing_cancel_always_ends_cancelled` |
| Týž souběh uvnitř 2h storno lhůty → jeden konzistentní výsledek (VE-03.6b) | `test_ve_03_6b_confirm_racing_cancel_inside_the_cutoff_has_one_consistent_outcome` |
| Vypršení holdu workerem | `test_ve_03_3_*`, `test_ve_03_7_*` |
| Kurt se schvalováním, notifikace jen správcům daného areálu, správce za hráče, Confirm není schválení | `test_ve_03_8*`, `test_ve_03_9_*`, `test_ve_03_10_*` v [`test_approval_api.py`](../../backend/tests/test_approval_api.py) |
| Rozhodovací tabulka Confirm, hranice termínu, postconditions a „vše nebo nic“ | `test_dd_t2_*`, `test_dd_t3_*`, `test_dd_t7_*` v [`test_lifecycle.py`](../../backend/tests/test_lifecycle.py) (DD-T1…T9) |
| Ostatní testy DD: tabulka hran a absorbující stavy (T1), rozhodnutí správce (T4), storno podle stavu a času (T5), odmítnutí jako 409 (T6), schvalování jen na kurtu se schválením (T8), souběh check-in × cancel (T9) | `test_dd_t1_*`, `test_dd_t4_*`, `test_dd_t5_*`, `test_dd_t6_*`, `test_dd_t8_*`, `test_dd_t9_*` v [`test_lifecycle.py`](../../backend/tests/test_lifecycle.py) |
| Commit proběhne dřív než jakýkoli pokus o push (ADR-005) | `test_confirm_commits_before_any_push_is_attempted` v [`test_push_api.py`](../../backend/tests/test_push_api.py) |
| Stav mění jen Lifecycle; push jen z `push_delivery.py` | [`test_architecture.py`](../../backend/tests/test_architecture.py) |
| Žádost bez termínu databáze neuloží (BR-12, R-07) | [`test_r07_approval_deadline.py`](../../backend/tests/test_r07_approval_deadline.py) |

Spuštění jen této linie: [Rychlý start § 2](02-rychly-start.md#2-jen-testy-jedné-linie).

## 8. Provedené běhy a orákulum

- **Orákulum je specifikace, ne kód:** [Follow-up 2026-10-19](../evidence-and-evolution.md#follow-up-2026-10-19--dd-t1-checks-the-code-against-br-09-not-against-itself).
- **Živý běh OP-03 na API:** [Evidence C02](../evidence-and-evolution.md#evidence-c02-specifikace--běžící-aplikace-specification--running-application).
- **Po změně architektury (C03):** [L1](../architecture-and-decisions.md#l1-behaviour-verification-after-the-change-2026-10-05-postgresql-16),
  [C03 evidence](../evidence-and-evolution.md#c03--architecture-evidence).
- **DD testy (C05):** [C05 DD Verification Evidence](../evidence-and-evolution.md#c05-dd-verification-evidence).
- **Na novějších verzích:** běh linie na `v4.2.3` [`docs/logs/cp1-confirm-thread-v4.2.3.txt`](../logs/cp1-confirm-thread-v4.2.3.txt); cesta Confirm se v backendu do `v4.2.6` nezměnila a celá sada běží v CI na každém tagu ([`ci-runs-summary.md`](../logs/ci-runs-summary.md)).

## 9. Související nálezy a změny

- **C06 F1:** Approve nekontroloval výchozí stav. Opraveno v Lifecycle ve `v4.1.1`
  ([C06](../evidence-and-evolution.md#c06-internal-evidence-assessment)).
- **R-07:** žádost bez termínu. Ošetřeno DB constraintem ve `v4.2.1`
  ([Follow-up](../evidence-and-evolution.md#follow-up-2026-12-05--r-07-treated-a-request-without-a-deadline-is-refused-by-the-database)).
- **C10 situace 1 a 3:** úspěšné potvrzení s readbackem; výpadek DB při zápisu rezervace vedl na
  visící request, opraveno na logovanou 503 ([C10](../evidence-and-evolution.md#c10--operational-situations-and-logs-executed)).
- **C12 úloha A1:** Create → Confirm s člověkem mimo tým ([`validation-plan.md` § C12](../validation-plan.md#c12--výběr-metody-a-úpravy-protokolu-zapsáno-před-provedením-2026-11-30)).

## 10. Známá omezení v této linii

- Souběh je ověřený testy na jedné instanci API, ne pod zátěží.
- Hranice termínů jsou ověřené s injektovaným časem. API testy mají okraje v minutách.
- Push může přijít se zpožděním, pokud řádky přeskakuje `SKIP LOCKED` (R-08, přijato).
- Zámek řádku je kontrakt, který volající dodržují. `transition()` ho sám nevynucuje (R-04, přijato).
