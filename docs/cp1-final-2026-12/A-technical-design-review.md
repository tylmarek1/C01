# CP1 část A — Technical Design Review (písemná podoba, baseline `v4.2.3`)

Zadání: `docs/course/C07-C08.md` § A (5 kroků). CP1 se hodnotí z finálního odevzdání,
ústní obhajoba už nebude (`docs/course/final-submission.md` §3). Proto je část A tady
napsaná jako jedna argumentační linie s odkazy na důkazy v repozitáři. Originál s datem
reportu 2026-11-01 (datum obhajoby není zaznamenané; jen krok 5, baseline `v4.1.0`) zůstává beze změny v `docs/cp1-presented-2026-11-01/`.

**Linie:** Confirm Reservation (OP-03) + BR-02, tedy stejná funkce, jakou deklaruje
`SUBMISSION.md` §3. Přijatý rozsah se měří proti specifikaci v0.2 (`docs/specification-v0.2.md` OP-03,
zadání C02); tato revize cituje aktuální v0.4, v níž je OP-03 beze změny proti v0.2 kromě
venue-scope (v0.3) a výsledku souběhu s Cancel uvnitř storno lhůty (v0.4, VE-03.6b, dodatek CR-01b). Pro ZIP bez `.git` platí, že `v4.2.3` je release backend 0.5.3 /
frontend 4.2.1 / schéma `0007` (`CHANGELOG.md` § [4.2.3]).

**Jak to přehrát:** `README.md` § „Run“, potom z `backend/` spustit:

```bash
uv run pytest -v -k "ve_03 or dd_t or confirm_commits_before or exclusion_constraint_blocks or r07 or one_clock" \
  tests/test_spec_baseline.py tests/test_approval_api.py tests/test_lifecycle.py \
  tests/test_push_api.py tests/test_r07_approval_deadline.py tests/test_one_clock.py
```

Výsledek na kódu `v4.2.3` je **143 passed** (2026-12-05, Windows 11 + PostgreSQL 16). Od `v4.2.6` filtr `ve_03` zachytí i VE-03.6b (odvozený počet 144, samostatně nespuštěno; celá sada zelená v CI na tagu `v4.2.6`, run 47942686737, a `v4.2.7`, run 48049505026). Běh na `v4.2.3` je uložený v
`docs/logs/cp1-confirm-thread-v4.2.3.txt`. Stejný výsledek dal i dřívější běh na `v4.2.2`
(`docs/logs/cp1-confirm-thread-2026-12-05.txt`). Celou sadu pouští CI na každém PR a tagu
(`docs/logs/ci-runs-summary.md`).

## 1. Scope & accepted behavior

- **Doména a hranice:** hráč si rezervuje kurt na čas. Rezervace prochází stavy
  `PENDING` (5min hold) → `CONFIRMED`, nebo na kurtu se schvalováním → `PENDING_APPROVAL`
  → `CONFIRMED`/`REJECTED`/`EXPIRED`. Role jsou hráč, správce sportoviště (venue manager)
  a admin (`docs/specification.md` §1, §2, §5.1). Platby, chat a statistiky jsou mimo
  baseline (§9).
- **Operace:** OP-03 Confirm (`docs/specification.md` § „OP-03 — Confirm Reservation“):
  pre- a postconditions, výsledek závisí na kurtu (REQ-04), vypršelý hold nejde potvrdit
  (REQ-05) a souběh je serializovaný (REQ-07).
- **Invariant:** BR-02 říká, že na jednom kurtu se nepřekrývají dvě blokující rezervace
  (`PENDING`, `PENDING_APPROVAL`, `CONFIRMED`, `CHECKED_IN`). BR-12 říká, že žádost o schválení
  má vždy termín.
- **Změna z C02 (Approval):** Confirm na kurtu s `requires_approval` nepotvrzuje, jen
  podává žádost. Rozhoduje správce (OP-05/OP-06), jinak žádost vyprší
  (`docs/change-c02-impact.md`, spec v0.2 → dnešní v0.4).
- **Statechart a příklady:** `docs/specification.md` §5.2; VE-03.1 – VE-03.10 (§4 OP-03,
  §10 traceability).

## 2. Architecture

- **AS-IS → TO-BE:** `docs/architecture-and-decisions.md` § „C03 Part A“ (A1–A8, trace
  Confirm). AS-IS posílal push notifikaci, zatímco držel zámek řádku. TO-BE je v § „C03 —
  Architecture“: G2 (statický pohled), G3 (kdo vlastní který přechod), H1 (sekvence Confirm),
  J (delta).
- **Drivery:** DR-1 (každá změna stavu jedné rezervace je serializovaná zámkem řádku, takže
  pod zámkem nesmí běžet nic pomalého) a DR-2 (oznámení jsou součást chování, ale push služba
  může být pomalá nebo vypadlá), § „B. Architectural drivers“.
- **Rozhodnutí:** ADR-005 zavádí transakční outbox. Confirm zapíše stav a řádek `push_deliveries`
  v jedné transakci a push odešle až dispatcher po commitu. ADR-001 vynucuje BR-02 v databázi
  přes exclusion constraint, takže kolizi nerozhoduje aplikace.
- **Implementace odpovídající rozhodnutí:** `backend/src/reservations/notifications.py`
  `notify()` jen vloží řádek; `push_delivery.py` `dispatch_due()`; `worker.py`
  `run_push_dispatcher`. Constraint `no_overlapping_active_reservations` je v
  `models/reservation.py`.

## 3. Detailed Design

- **Jednotka:** Reservation Lifecycle z C05, popsaná v `docs/architecture-and-decisions.md`
  § „C05 Detailed Design“ (Selected architecture unit, D1–D7, Key interface(s) /
  contract(s), Algorithm / decision logic).
- **Kontrakt:** `lifecycle.transition(db, reservation, target, actor_id)` je jediný zapisovatel
  `status`. Volající musí držet `FOR UPDATE` zámek řádku. Hrana musí být v
  `ALLOWED_TRANSITIONS` a guard v `GUARDS` musí projít, jinak se vyhodí `TransitionRejected` (409) a nic
  se nezapíše.
- **Klíčová logika pro Confirm:** `api/reservations.py` `confirm_reservation` načte řádek
  `FOR UPDATE`. Pak se větví:
  - běžný kurt → `transition(… CONFIRMED)`;
  - kurt se schvalováním → `approval_service.submit_for_approval` (`PENDING_APPROVAL` + termín
    BR-12 + notifikace správců přes outbox).
- **Failure větve:**
  - hold vypršel → `CONFLICT` (REQ-05);
  - jiný než výchozí stav → `CONFLICT`;
  - neaktivní kurt → `CONFLICT`;
  - cizí uživatel → `FORBIDDEN`;
  - souběh s Cancel skončí vždy `CANCELLED` (REQ-07); uvnitř storno lhůty v0.4 rozhodne, kdo dostane
    zámek první, ale vždy jednoznačně (VE-03.6b, doplněno 2026-12-08).
- **Proč nevzniknou dvě potvrzení téhož slotu:** potvrdit lze jen vlastní `PENDING` hold a hold už
  slot blokuje, takže dva holdy na tentýž interval nemohou existovat (spec v0.1 D-01, D-08;
  souběžné Create má právě jednoho vítěze, `test_ve_01_9_concurrent_creates_of_the_same_slot_yield_exactly_one_winner`).
  Dvojí Confirm téže rezervace serializuje zámek řádku a druhý dostane `CONFLICT` (opakovaný
  Confirm: VE-03.2, D-06; zámek řádku ověřují souběhové testy VE-03.6, VE-03.6b a DD-T9;
  souběžný dvojí Confirm samostatně testován není). Kdyby přesto nějaká cesta překryv vytvořila, odmítne ho exclusion constraint a
  `confirm_reservation` vrátí 409 (`except IntegrityError` v `api/reservations.py`).
- **Pojistka v DB (R-07, `v4.2.1`):** check constraint
  `reservation_pending_approval_has_deadline` odmítne žádost bez termínu, i kdyby nějaká
  budoucí cesta obešla `submit_for_approval` (§ „Amendment (2026-12-05)“).
- **Testy jednotky:** `backend/tests/test_lifecycle.py` DD-T1…DD-T9 (rozhodovací tabulka
  přechodů, hranice termínu, all-or-nothing; DD-T9 je souběh check-in ‖ cancel). Souběh Confirm ‖ Cancel
  ověřují VE-03.6 a VE-03.6b.

## 4. Verification & Evidence

| Případ | Oracle (spec) | Expected | Observed (`docs/logs/cp1-confirm-thread-v4.2.3.txt`) |
|---|---|---|---|
| Pozitivní: VE-03.1 `test_ve_03_1_confirm_keeps_the_slot_blocked_and_records_the_event` | OP-03 postconditions | `CONFIRMED`, slot dál nedostupný, událost v historii | PASSED; test tvrdí: 200, stav `CONFIRMED`, hold zrušen, kontrola dostupnosti vrací `available: false`, historie událostí a notifikace `RESERVATION_CONFIRMED` |
| Pozitivní, kurt se schvalováním: VE-03.8 `test_ve_03_8_confirm_on_an_approval_court_submits_a_request` | OP-03 5b, BR-12 | `PENDING_APPROVAL`, termín ≈ teď + 24 h, notifikováni správci | PASSED; tvrdí: 200, stav `PENDING_APPROVAL`, hold smazán, termín v toleranci kolem teď + 24 h, notifikace správcům |
| Negativní/hraniční: VE-03.3 `test_ve_03_3_expired_hold_cannot_be_confirmed_and_is_then_swept` | REQ-05, BR-06 | `CONFLICT`, worker hold uvolní (`EXPIRED`) | PASSED; tvrdí: 409, stav zůstal `PENDING`, po běhu workeru `EXPIRED` a slot volný |
| Souběh: VE-03.6 `test_ve_03_6_confirm_racing_cancel_always_ends_cancelled` | REQ-07 | konečný stav vždy `CANCELLED`, nikdy dvojí výsledek | PASSED ve 20 kolech; tvrdí: Cancel 200, Confirm 200 nebo 409, konečný stav `CANCELLED`, právě jedna událost `CANCELLED` |
| Invariant: `test_the_exclusion_constraint_blocks_exactly_the_active_statuses` | BR-02 | překryv blokujících stavů DB odmítne | PASSED; tvrdí: množina stavů ve `WHERE` constraintu v DB = `ACTIVE_RESERVATION_STATUSES` = blokující stavy BR-02 (samotné odmítnutí překryvu: VE-01.9 a C01 spike `test_db_rejects_overlapping_confirmed`) |
| Quality (DR-1/DR-2, ADR-005): `test_confirm_commits_before_any_push_is_attempted` | ADR-005 | Confirm je commitnutý dřív, než se zkusí jakýkoli push | PASSED; tvrdí: 200 `CONFIRMED`, samotný požadavek push nevolá; dispatcher pak při každém pokusu vidí už commitnutý stav `CONFIRMED` |

- **Baseline verifikace:** celá sada běží v CI na každém PR, `main` i tagu. Na tagu `v4.2.3` je to
  **526 passed** (CI run 47529237420, `docs/logs/ci-runs-summary.md`; dříve `v4.2.1` 520 a `v4.2.2` 523).
- **Podmínky měření:** testy běží proti skutečnému PostgreSQL 16, ne proti mocku. Každý test má
  prázdnou testovací DB. Hranice termínů se ověřují s injektovaným `now`.
- **Význam quality kritéria:** samostatné C04 v kurzu nebylo. Kvalitativní požadavek pochází
  z C03 (DR-2): výpadek push služby nesmí zdržet ani zrušit potvrzení. Test výše to ověřuje
  na úrovni transakce. Živě to ukázal běh L1 v C03 (`docs/architecture-and-decisions.md` § „L1. Behaviour verification“).
- **Co ověřeno není:** zátěž a víc instancí API (souběh se testuje na jedné instanci). Validace
  s uživatelem (C12) byla k datu této revize (baseline `v4.2.3`) NOT RUN. *Doplněno 2026-12-07:*
  C12 metodou A proběhla na kódu `v4.2.4` s readbackem; úloha A1 (Create → Confirm) uspěla bez
  pomoci a readback ukázal `CONFIRMED` (`SUBMISSION.md` §4, `docs/validation-plan.md` § „C12“).

## 5. C06 Findings & Engineering Decision

- **Nejdůležitější nález:** F1 od týmu HAH na `v4.1.0`. Approve na běžném kurtu potvrdil
  i pouhý `PENDING` hold, tedy obešel Confirm i guard holdu.
- **Ověření:** nález jsme reprodukovali, VE-05.3 `[False-PENDING]` vrátil 200 místo 409
  (`docs/evidence-and-evolution.md` § „C06 Internal Evidence Assessment“, Owner disposition).
- **Rozhodnutí:** oprava v Lifecycle (rozhodnutí správce platí jen pro `PENDING_APPROVAL`),
  ne v API. Tak to drží pro každou cestu, ne jen pro jeden endpoint. Navíc jsme rozšířili
  VE-05.3 na oba druhy kurtu, přidali případ do DD-T4 a amendment DD (§ „Amendment
  (2026-11-02)“). Uzavřeno ve `v4.1.1` (PR #95).
- **F2** (test závislý na zimním času) je uzavřený ve stejném release. **F3** zamítl sám
  posuzovatel. Budoucí riziko z F3 (žádost bez termínu) jsme vedli jako R-07 a ošetřili check
  constraintem `reservation_pending_approval_has_deadline` ve `v4.2.1` (§ „Follow-up 2026-12-05 —
  R-07 treated“).
- **Navazující akce:** podobné mezery spec ↔ kód hledal sweep předpokladů OP-01…OP-06
  (riziko R-05, 2026-11-02). Rozšířil 4 testy na oba druhy kurtu a nový defekt nenašel.
- **Co prezentace (report z 2026-11-01) uvedla jinak:** nálezy jako „čeká na opravu“ a „občasné“
  selhání. Rozbor je v § „Follow-up 2026-11-29 — what the CP1 defence actually showed“.
