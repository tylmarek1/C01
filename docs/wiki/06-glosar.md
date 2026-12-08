# Glosář ID a pojmů

[← Domů](README.md)

Dokumentace používá hodně identifikátorů. Tady je každá řada: co znamená a kde je definovaná.
Definice platí v cílovém dokumentu. Tato stránka ho jen ukazuje.

> **Pozor na podobná ID:** `R-01` je riziko, `R1` je odpovědnost v architektuře C03. `D-01` je
> rozhodnutí ve specifikaci, `D1` je odpovědnost v detailním návrhu C05. `A-01` je předpoklad,
> `A1` je krok AS-IS trace. `P1–P4` jsou ve dvou status reportech různé akce.

## Požadavky a chování (specifikace)

| ID | Význam | Kde je definované |
|---|---|---|
| **OP-01…OP-06** | operace: Create, Check Availability, Confirm, Cancel, Approve, Reject | [`specification.md` §4](../specification.md#4-operations) |
| **REQ-01…REQ-11** | pozorovatelné požadavky, uvedené u své operace | tamtéž, pod každou OP |
| **BR-01…BR-12** | business pravidla a invarianty, definovaná jednou (BR-02 nepřekrývání, BR-03 storno, BR-09 přechody, BR-12 termín žádosti …) | [§3](../specification.md#3-domain-rules-and-invariants-defined-once) |
| **VE-xx.y** | akceptační příklad (Setup → akce → očekávání). Automatický test se jmenuje stejně: VE-03.6 → `test_ve_03_6_*` | tabulky pod každou OP; přehled v [§10](../specification.md#10-verification-traceability) |
| **D-xx** | rozhodnutí ve specifikaci (např. D-01: hold blokuje kurt už od Create) | [§8](../specification.md#8-decisions-assumptions-unknowns) |
| **A-xx**, **U-xx** | předpoklady (např. A-01 hold 5 min) a neznámé | tamtéž |
| **G-01** | mezera zapsaná v C02: denní přehled dostupnosti (mimo baseline) ignoroval blokace areálu; uzavřená PR #52 (2026-09-22), uzavření zapsané dodatečně | [Evidence C02](../evidence-and-evolution.md#zbývající-předpoklad--neznámá-remaining-assumptions--unknowns), [Follow-up 2026-12-06 (2)](../evidence-and-evolution.md#follow-up-2026-12-06-2--g-01-was-closed-in-september-the-closure-was-not-recorded) |
| **Q** | vybraný budoucí tlak z Project Frame (souběžná potvrzení téhož slotu) | [`intent-and-change.md`](../intent-and-change.md#selected-future-pressure) |

## Architektura a návrh

| ID | Význam | Kde |
|---|---|---|
| **AD-1…AD-6** | architektonické drivery ze změny C02, předané do C03 | [`change-c02-impact.md`](../change-c02-impact.md) |
| **DR-1…DR-4** | drivery C03 zpřesněné z AD | [C03 B](../architecture-and-decisions.md#b-architectural-drivers) |
| **R1…R8** | systémové odpovědnosti v C03 (R2 Lifecycle, R3 nepřekrývání, R4 zámek …) | [C03 C2](../architecture-and-decisions.md#c2-system-responsibilities) |
| **A1–A8, E1–E3, G1–G4, H1–H2, I–L** | oddíly C03 (AS-IS, alternativy, pohledy, návrh, kontrola, implementace, ověření) | [C03](../architecture-and-decisions.md#c03--architecture-confirm-reservation-and-the-notification-boundary) |
| **ADR-000…ADR-010** | architektonická rozhodnutí | [`architecture-and-decisions.md`](../architecture-and-decisions.md#decisions), přehled v [Architektura](03-architektura.md#přehled-adr) |
| **D1–D7** | podrobné odpovědnosti jednotky Reservation Lifecycle (C05) | [C05](../architecture-and-decisions.md#detailed-responsibilities) |
| **DD-T1…DD-T9** | testy odvozené z detailního návrhu, `test_dd_t*` | [C05 evidence](../evidence-and-evolution.md#tests-derived-from-dd), [`test_lifecycle.py`](../../backend/tests/test_lifecycle.py) |

## Hodnocení, rizika, změny

| ID | Význam | Kde |
|---|---|---|
| **F1–F3** | nálezy týmu HAH v C06 (F1 Approve bez kontroly stavu, F2 test závislý na UTC posunu, F3 zamítnutý kandidát) | [C06](../evidence-and-evolution.md#c06-internal-evidence-assessment) |
| **R-01…R-10** | rizika projektu s pravděpodobností L a dopadem I (L × I: 1–2 LOW, 3–4 MEDIUM, 6–9 HIGH) | [registr na `v4.2.4`](../evidence-and-evolution.md#risk-register-at-v424-2026-12-07--the-one-current-register) a [změny 2026-12-08 (R-10, I-8, I-9)](../evidence-and-evolution.md#follow-up-2026-12-08--independent-review-of-the-submission-team-walk-through-on-v425-register-changes) |
| **I-1…I-12** | otevřené body: věci, které se už staly (nejsou to rizika); I-8…I-12 přibyly 2026-12-08 | tamtéž, pod tabulkou |
| **P1–P4** | akce ve status reportu. Originál z 2026-11-01 a obnovená verze mají **jiné** P1–P4 | originál: [Follow-up 2026-11-29](../evidence-and-evolution.md#the-presented-action-plan-slide-05-due-2026-11-15); obnovená: slide 05 v [`C-status-report.pptx`](../cp1-final-2026-12/C-status-report.pptx) |
| **CR-01** | řízená změna C08: hráč nesmí zrušit potvrzenou rezervaci méně než 2 h před začátkem | [Change Card](../intent-and-change.md#c08--cr-01--controlled-change-card-cancellation-cutoff) |
| **CR-01a** | dodatek: totéž platí i pro přesun rezervace (matice dopadů ho přehlédla) | [dodatek](../intent-and-change.md#amendment-2026-12-05-cr-01a--the-impact-matrix-missed-reschedule) |
| **AC-01…AC-07** | akceptační kritéria Change Card | tamtéž |
| **TC-C08-01/02** | testy spuštěné na baseline **před** změnou | [C08 evidence](../evidence-and-evolution.md#c08--controlled-change-evidence) |

## Stavy rezervace

Přesná definice: [`specification.md` §2](../specification.md#2-reservation-states--changed-two-states-added),
diagram v [§5.2](../specification.md#52-state-diagram--changed).

| Stav | Česky | Blokuje kurt? |
|---|---|---|
| `PENDING` | hold po vytvoření, čeká na potvrzení (5 min) | ano |
| `PENDING_APPROVAL` | žádost na kurtu se schvalováním, čeká na správce (s termínem) | ano |
| `CONFIRMED` | potvrzená rezervace | ano |
| `CHECKED_IN` | hráč dorazil | ano |
| `REJECTED` | správce žádost zamítl | ne (konečný) |
| `CANCELLED` | zrušeno | ne (konečný) |
| `EXPIRED` | nikdo nezareagoval včas (hold nebo žádost) | ne (konečný) |
| `COMPLETED`, `NO_SHOW` | odehráno / nedostavil se | ne (konečný) |

## Pojmy

| Pojem | Význam zde |
|---|---|
| **baseline** | schválená, zmrazená verze specifikace nebo označená verze kódu (tag), proti které se ověřuje |
| **hold** | dočasná rezervace ve stavu `PENDING`, která kurt už blokuje |
| **exclusion constraint** | omezení v PostgreSQL, které odmítne zápis překrývajícího se intervalu; drží BR-02 |
| **Lifecycle** | modul `lifecycle.py`, jediné místo, kde se mění stav rezervace |
| **outbox** | tabulka `push_deliveries`. Notifikace se do ní zapíše v transakci a odešle se až po commitu |
| **orákulum** | zdroj očekávaného výsledku testu. Tady je to specifikace, ne současné chování kódu |
| **readback** | čtení skutečného stavu z databáze po akci (C10, C12), ne jen z odpovědi API |
| **actual residual** | zbytkové riziko po **ověřeném** ošetření. Dokud ošetření není ověřené, je to NOT VERIFIED |
| **Follow-up** | pozdější zápis v deníku evidence, který opravuje nebo doplňuje dřívější zápis; starý se nemaže |
