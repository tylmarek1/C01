# Pro hodnotitele: kritéria → důkazy

[← Domů](README.md)

Závěrečné odevzdání hodnotí CP1 (20 b.) a CP2 (25 b.) najednou podle tabulek v
[`docs/course/final-submission.md`](../course/final-submission.md#3-za-co-získáte-body). Úřední
navigace pro hodnocení je [`SUBMISSION.md`](../../SUBMISSION.md) ve tvaru šablony kurzu. Tato
stránka ho nenahrazuje. Řadí stejné důkazy podle **kritérií**, aby se ke každému dalo
dojít jedním klikem, a u každého uvádí, co zatím chybí.

Odevzdávaná verze, testy a čísla běhů: [`SUBMISSION.md` §1](../../SUBMISSION.md#1-identification--identifikace)
a [§2](../../SUBMISSION.md#2-product-status--stav-produktu). Čísla tu záměrně neopakujeme, aby se
nerozešla se zdrojem.

---

## CP1 — Engineering foundations (20 b.)

### Scope & Requirements (5 b.)

| Co ukazujeme | Kde |
|---|---|
| Doména, aktéři, stavy, pravidla, předpoklad, neznámá, budoucí tlak | [`intent-and-change.md`](../intent-and-change.md) (Project Frame, C01) |
| Baseline v0.1: čtyři operace OP-01…04 s požadavky REQ, hranicemi a ověřením VE | [`specification-v0.1.md`](../specification-v0.1.md) (zmrazená) |
| Změna „schvalování“: analýza dopadu **před** úpravou specifikace | [`change-c02-impact.md`](../change-c02-impact.md), pak [`specification-v0.2.md`](../specification-v0.2.md) |
| Aktuální baseline v0.4 se značkami *Changed / New / Unchanged* u každé části | [`specification.md`](../specification.md) |
| Review přijatelnosti požadavků a review konzistence | [`specification.md` §6](../specification.md#6-requirement-acceptance-review), [§7](../specification.md#7-consistency-review) |
| Rozhodnutí D-xx, předpoklady A-xx, neznámé U-xx, co je mimo baseline | [§8](../specification.md#8-decisions-assumptions-unknowns), [§9](../specification.md#9-outside-this-baseline) |
| Schválení baseline týmem | §11 každé verze specifikace |

**Uzavřeno:** původně slovní souhlasy Josefa Glogara a Adama Mikoláše s v0.4 oba potvrdili 2026-12-08 písemně v PR #100 (bod I-2,
[Follow-up 2026-12-08 (7)](../evidence-and-evolution.md#follow-up-2026-12-08-7--written-approvals-of-spec-v04-i-2-closed-pr-102-review-posted)).

### Architecture & Detailed Design (5 b.)

| Co ukazujeme | Kde |
|---|---|
| AS-IS trace Confirm Reservation (historický stav před změnou) | [C03 Part A](../architecture-and-decisions.md#c03-part-a--as-is-trace-confirm-reservation) |
| Drivery DR-1…4, dvě alternativy, porovnání, rozhodnutí | [C03 B–E](../architecture-and-decisions.md#b-architectural-drivers), [ADR-005](../architecture-and-decisions.md#adr-005-deliver-web-push-through-a-transactional-outbox-drained-by-a-background-dispatcher) |
| TO-BE pohledy: kontext, statický, vlastnictví přechodů, runtime/nasazení | [G1](../architecture-and-decisions.md#g1-system-context), [G2](../architecture-and-decisions.md#g2-to-be-static-architecture), [G3](../architecture-and-decisions.md#g3-transition-ownership-v02-statechart-52), [G4](../architecture-and-decisions.md#g4-runtime--deployment-mapping) |
| Návrhová sekvence a diagram tříd | [H1](../architecture-and-decisions.md#h1-design-sequence-confirm-reservation-to-be), [H2](../architecture-and-decisions.md#h2-focused-design-class-diagram) (H2 je historický pohled C03 s `_check_guards`; aktuální: C05 § [Focused structural view](../architecture-and-decisions.md#focused-structural-view) + dodatky) |
| Detailní návrh Reservation Lifecycle: kontrakt, algoritmus, rozhodovací tabulka | [C05 Detailed Design](../architecture-and-decisions.md#c05-detailed-design) |
| Testy odvozené z DD a porovnání návrh ↔ kód | [C05 DD Verification Evidence](../evidence-and-evolution.md#c05-dd-verification-evidence), [`test_lifecycle.py`](../../backend/tests/test_lifecycle.py) |
| Ostatní rozhodnutí (DB constraint, JWT, migrace, logy, platby …) | [ADR-000…010](../architecture-and-decisions.md#decisions) |

Shrnutí na jedné stránce: [Architektura](03-architektura.md).

### Working Solution & Evidence (5 b.)

| Co ukazujeme | Kde |
|---|---|
| Walking skeleton (C01 §9) a jak běží dnes | [`README.md` § CP1 walking skeleton](../../README.md#cp1-walking-skeleton-c01-9) |
| Živý běh všech operací na běžícím API (úspěch i chyby) | [Evidence C02](../evidence-and-evolution.md#evidence-c02-specifikace--běžící-aplikace-specification--running-application) |
| Engineering spike (varianta A Persistence) | [C01 Engineering Spike](../evidence-and-evolution.md#c01-engineering-spike), [`test_persistence_spike.py`](../../backend/tests/test_persistence_spike.py) |
| Testy, jejichž název začíná ID ze specifikace (VE-xx) | [`test_spec_baseline.py`](../../backend/tests/test_spec_baseline.py), [`test_approval_api.py`](../../backend/tests/test_approval_api.py) |
| CI na každém PR, pushi do `main` a tagu (PostgreSQL 16) | [`.github/workflows/ci.yml`](../../.github/workflows/ci.yml), výpisy [`docs/logs/ci-runs-summary.md`](../logs/ci-runs-summary.md) |

### Engineering Review & Defence (5 b.)

Ústní obhajoba se v závěrečném odevzdání nekoná. Nahrazuje ji písemné zhodnocení
([`SUBMISSION.md` §5](../../SUBMISSION.md#5-final-engineering-conclusion--závěrečné-technické-zhodnocení)).

| Co ukazujeme | Kde |
|---|---|
| CP1 A — Technical Design Review, pět kroků, linie Confirm + BR-02, na `v4.2.3` | [`cp1-final-2026-12/A-technical-design-review.md`](../cp1-final-2026-12/A-technical-design-review.md) |
| CP1 B — registr rizik: k datu A a C [na `v4.2.3`](../evidence-and-evolution.md#risk-register-at-v423-2026-12-05--the-one-current-register); aktuální [na `v4.2.4`](../evidence-and-evolution.md#risk-register-at-v424-2026-12-07--the-one-current-register) + [změny 2026-12-08](../evidence-and-evolution.md#follow-up-2026-12-08--independent-review-of-the-submission-team-walk-through-on-v425-register-changes) (R-01…R-10, I-1…I-12); konsolidovaný [registr k odevzdání](../evidence-and-evolution.md#risk-register-at-final-submission-2026-12-08--consolidation-no-new-facts) |
| CP1 C — status report, šest slidů šablony kurzu, na `v4.2.3` | [`cp1-final-2026-12/C-status-report.pptx`](../cp1-final-2026-12/C-status-report.pptx) |
| Prezentované originály s datem reportu 2026-11-01 (datum obhajoby není zaznamenané; beze změny, jak žádá §4 zadání) | [`cp1-presented-2026-11-01/`](../cp1-presented-2026-11-01/) |
| Co v prezentaci (report z 2026-11-01) nesedělo a jak jsme to opravili | [Follow-up 2026-11-29](../evidence-and-evolution.md#follow-up-2026-11-29--what-the-cp1-defence-actually-showed-and-one-register) |
| C06: náš posudek cizího týmu; posudek týmu HAH na nás a naše dispozice F1–F3 | [`c06-assessment-of-danielkodrla-swi/`](../c06-assessment-of-danielkodrla-swi/), [C06 Internal Evidence Assessment](../evidence-and-evolution.md#c06-internal-evidence-assessment) |

**Poučení z prezentace CP1.** Prezentované materiály popisují `v4.1.0` (datum reportu 2026-11-01),
tedy stav před opravou F1/F2 ve `v4.1.1`; datum obhajoby není zaznamenané. Slidy
zamlčely jeden padající test, zlehčily dvě chyby na „občasné“, uvedly datum CP2 bez zdroje a
tým měl dva různé registry rizik. Všechno je rozepsané v odkazovaném Follow-upu. Obnovené A a C
proto vycházejí jen z repozitáře, mají jeden registr a u každého tvrzení důkaz.

---

## CP2 — Final product (25 b.)

### Funkční rozsah a implementace (7 b.)

| Co ukazujeme | Kde |
|---|---|
| Stav všech čtyř základních operací, schvalování a pravidel (Specified / Designed / Implemented / Verified) | [`SUBMISSION.md` §2](../../SUBMISSION.md#2-product-status--stav-produktu) |
| Operace OP-01…OP-06, expirace žádosti REQ-10 | [`specification.md` §4](../specification.md#4-operations) |
| Kód: routery `api/`, pravidla `rules.py`, stavový automat `lifecycle.py`, schvalování `approval_service.py`, worker | [`backend/src/reservations/`](../../backend/src/reservations/), mapa: [`codebase-map.md`](../codebase-map.md) |
| Funkce nad rámec baseline (platby, čekací listina, chat, notifikace …), mimo hodnocený rozsah | [`README.md` § What it does](../../README.md#what-it-does), [`specification.md` §9](../specification.md#9-outside-this-baseline) |

### Konzistence požadavků, architektury a DD (4 b.)

| Co ukazujeme | Kde |
|---|---|
| Sledovatelnost REQ → VE → test | [`specification.md` §10](../specification.md#10-verification-traceability); název každého testu začíná svým VE ID |
| Jedna funkce prošlá všemi vrstvami | [Confirm Reservation od cíle po test](04-confirm-od-cile-po-test.md), [`SUBMISSION.md` §3](../../SUBMISSION.md#3-declared-completed-functionality--deklarovaná-dokončená-funkcionalita) |
| Nalezené nesoulady a který zdroj se mýlil (spec, kód, nebo dokumentace) | [Evidence C02 – Nalezený nesoulad](../evidence-and-evolution.md#nalezený-nesoulad-a-způsob-vyřešení-mismatches-found-and-which-source-was-wrong), [C05 Design ↔ implementation mismatch](../evidence-and-evolution.md#design--implementation-mismatch) |
| Architektonická pravidla hlídaná testem (stav mění jen Lifecycle, push jen z outboxu, brána plateb) | [`test_architecture.py`](../../backend/tests/test_architecture.py) |
| Množina blokujících stavů v DB odpovídá kódu | `test_the_exclusion_constraint_blocks_exactly_the_active_statuses` v [`test_approval_api.py`](../../backend/tests/test_approval_api.py) |
| Pozdější změny návrhu jako dodatky, ne přepis | Amendments na konci [C05](../architecture-and-decisions.md#c05-detailed-design) |
| Schválení specifikace v0.4 a errata CR-01b: co je doloženo písemně a co ne | [`specification.md` §11](../specification.md#11-approval) |

### Verifikace, validace a rizika (5 b.)

| Co ukazujeme | Kde |
|---|---|
| Testy proti skutečnému PostgreSQL 16, v CI na každém PR a tagu | [`backend/tests/`](../../backend/tests/), [`docs/logs/`](../logs/) |
| Orákulum je specifikace, ne kód | [Follow-up 2026-10-19](../evidence-and-evolution.md#follow-up-2026-10-19--dd-t1-checks-the-code-against-br-09-not-against-itself) |
| C10: čtyři provozní situace s očekáváním zapsaným předem, logy, nalezená a opravená chyba | [`operations-trials.md`](../operations-trials.md), [C10 záznam](../evidence-and-evolution.md#c10--operational-situations-and-logs-executed) |
| C11: plány A–D | [`validation-plan.md`](../validation-plan.md) |
| C12: výběr metody a protokol zapsané předem, sada pro data a readback, pilot | [`validation-plan.md` § C12](../validation-plan.md#c12--výběr-metody-a-úpravy-protokolu-zapsáno-před-provedením-2026-11-30), [`docs/c12/`](../c12/) |
| C12: sezení metodou A 2026-12-07 a 2026-12-08 s readbackem (A1, A2 úspěšné), zjištění, rozhodnutí, omezení | [`validation-plan.md` § C12, tabulka „Záznam“](../validation-plan.md#c12--výběr-metody-a-úpravy-protokolu-zapsáno-před-provedením-2026-11-30), [`docs/logs/c12-readback-2026-12-07.txt`](../logs/c12-readback-2026-12-07.txt), další účastníci P4 a P5: [`c12-readback-2026-12-07-p4-p5.txt`](../logs/c12-readback-2026-12-07-p4-p5.txt); P6 na `v4.2.6` (chování shodné s odevzdanou `v4.2.7`): [`c12-readback-2026-12-08-p6.txt`](../logs/c12-readback-2026-12-08-p6.txt); P7 (s týmem se neznal) na `v4.2.6`: [`c12-readback-2026-12-08-p7.txt`](../logs/c12-readback-2026-12-08-p7.txt) |
| C12: provedené průzkumné sezení 2026-12-06 se zjištěními, rozhodnutím a omezeními | [`validation-plan.md` § Provedené sezení](../validation-plan.md#provedené-sezení-2026-12-06--průzkumné-odchylka-od-protokolu-zapsáno-2026-12-07) |
| Registr rizik se skutečným zbytkovým rizikem (NOT VERIFIED tam, kde ošetření nebylo ověřeno) | [Registr k odevzdání (`final-submission`, 2026-12-08)](../evidence-and-evolution.md#risk-register-at-final-submission-2026-12-08--consolidation-no-new-facts) (aktuální, R-01 LOW (2)); dříve [Risk register at `v4.2.4`](../evidence-and-evolution.md#risk-register-at-v424-2026-12-07--the-one-current-register) + [změny 2026-12-08](../evidence-and-evolution.md#follow-up-2026-12-08--independent-review-of-the-submission-team-walk-through-on-v425-register-changes) |

**Stav C12** je v [`project-state.md`](../project-state.md#current-phase) a v
[`SUBMISSION.md` §4](../../SUBMISSION.md#4-index-of-existing-deliverables--index-existujících-výstupů).
Pilot s AI agentem **není** validace a tak ho také nevydáváme.

### Řízená změna (3 b.)

| Co ukazujeme | Kde |
|---|---|
| Change Card CR-01 (storno lhůta 2 h): požadavek, matice dopadů, matice možností, rozhodnutí ACCEPT A | [`intent-and-change.md` § C08 / CR-01](../intent-and-change.md#c08--cr-01--controlled-change-card-cancellation-cutoff) |
| Testy na baseline **před** změnou (TC-C08-01/02) | [C08 evidence](../evidence-and-evolution.md#c08--controlled-change-evidence), [`test_c08_cancel_baseline.py`](../../backend/tests/test_c08_cancel_baseline.py) |
| Implementace, regrese, release `v4.2.0` | [C09](../evidence-and-evolution.md#c09--cr-01-implemented-integration-ci-and-release-candidate), [`test_cancel_cutoff_api.py`](../../backend/tests/test_cancel_cutoff_api.py) |
| Co matice dopadů přehlédla (přesun rezervace obcházel lhůtu) a oprava ve `v4.2.3` | [Dodatek CR-01a](../intent-and-change.md#amendment-2026-12-05-cr-01a--the-impact-matrix-missed-reschedule), [`test_reschedule_cutoff.py`](../../backend/tests/test_reschedule_cutoff.py) |
| Druhý přehlédnutý dopad: souboj Confirm/Approve ‖ Cancel uvnitř lhůty (REQ-07), errata specifikace, test VE-03.6b | [Dodatek CR-01b](../intent-and-change.md#amendment-2026-12-08-cr-01b--the-impact-matrix-missed-the-race-outcomes-req-07), `test_ve_03_6b_*` v [`test_spec_baseline.py`](../../backend/tests/test_spec_baseline.py) |
| Odpověď týmu na peer review (A-07 = 2 h ponecháno) | [Team response](../intent-and-change.md#team-response-to-the-peer-review-2026-12-08-a-07-kept-at-2-h) |

**Mezera:** peer review Change Card ([PR #100](https://github.com/tylmarek1/C01/pull/100#pullrequestreview-6227259529), Adam Mikoláš) proběhlo až po implementaci; tým námitky k A-07 zodpověděl 2026-12-08 ([komentář](https://github.com/tylmarek1/C01/pull/100#issuecomment-7500501816), 2 h ponecháno s triggerem). PR #102 (implementace) bylo sloučeno po zeleném CI bez code review; zpětné review až 2026-12-08, po merge, od člena, který PR sloučil ([`pr102-retrospective-review-2026-12-08.md`](../logs/pr102-retrospective-review-2026-12-08.md), [Follow-up 2026-12-08 (5)](../evidence-and-evolution.md#follow-up-2026-12-08-5--retrospective-code-review-of-pr-102-c09-step-3)). Spec v0.4 byla commitnuta tři minuty po implementaci, ne před ní ([Follow-up 2026-12-08 (11)](../evidence-and-evolution.md#follow-up-2026-12-08-11--corrections-after-the-final-review-of-the-submission)).

### Reprodukovatelný build a release (3 b.)

| Co ukazujeme | Kde |
|---|---|
| Přesný postup spuštění a testů | [Rychlý start](02-rychly-start.md), [`README.md` § Run](../../README.md#run) |
| CI: backend na PostgreSQL 16, frontend build + lint, kontrola dokumentace kódu (job `docs`) | [`.github/workflows/ci.yml`](../../.github/workflows/ci.yml) |
| Čistý klon na druhém stroji (Windows), dvě nalezené a opravené chyby přenositelnosti | [Follow-up 2026-11-29 — clean checkout](../evidence-and-evolution.md#follow-up-2026-11-29--clean-checkout-on-a-second-machine-c09-step-5) |
| Identita release včetně sha256 buildů | [Release `v4.2.7`](../evidence-and-evolution.md#release-v427-2026-12-08) (odevzdaná; chování shodné s [`v4.2.6`](../evidence-and-evolution.md#release-v426-2026-12-08)), [`v4.2.5`](../evidence-and-evolution.md#release-v425-2026-12-07), [`v4.2.4`](../evidence-and-evolution.md#release-v424-2026-12-07), [`release-build.sh`](../release-build.sh) |
| Tagy historických baseline (pro ZIP bez `.git`) | [`git-history.txt`](../git-history.txt), [`CHANGELOG.md`](../../CHANGELOG.md) |

**Uzavřeno 2026-12-08:** Josef Glogar zopakoval čistý checkout, commit `cedf11a` (kód `v4.2.6`), 562 passed, frontend build prošel ([výtah z výstupu](../logs/clean-checkout-josef-2026-12-08.txt): commit + poslední řádky pytest a buildu; platforma macOS podle jeho sdělení, v souboru není). Dříve: běh 2026-12-07 (558 passed) jen nahlášený bez logu a commitu ([Follow-up 2026-12-07 (3)](../evidence-and-evolution.md#follow-up-2026-12-07-3--clean-checkout-by-a-member-other-than-the-author-c09-step-5-r-01-i-3)); s úplným logem pak Adam Vrána (není autor CR-01) na commitu `f611852` s kódem `v4.2.6`, 562 passed ([log](../logs/clean-checkout-final-submission-2026-12-08.txt)). R-01 (soustředění znalostí) LOW (2) na základě Josefova logovaného běhu (běh Adama Vrány, hlavního autora, R-01 nesnižuje), viz [Follow-up 2026-12-08 (10)](../evidence-and-evolution.md#follow-up-2026-12-08-10--logged-clean-checkout-by-josef-glogar-r-01).

### Technická argumentace a zbývající omezení (3 b.)

| Co ukazujeme | Kde |
|---|---|
| Závěrečné technické zhodnocení a rozhodnutí o release | [`SUBMISSION.md` §5](../../SUBMISSION.md#5-final-engineering-conclusion--závěrečné-technické-zhodnocení) |
| ADR-005 má zamítnutou alternativu, přijaté negativní důsledky a podmínky znovuotevření (vzor); ADR-006–010 uvádějí zvažované alternativy a důsledky; ADR-000–004 (C01) jen kontext, rozhodnutí a důsledky | [ADR-005](../architecture-and-decisions.md#adr-005-deliver-web-push-through-a-transactional-outbox-drained-by-a-background-dispatcher) jako vzor |
| Zbývající riziko návrhu po C05 | [Remaining design risk](../evidence-and-evolution.md#remaining-design-risk) (historický seznam k C05; bod 2 uzavřen R-07 ve `v4.2.1`, bod 1 je aktuální riziko R-04) |
| Přijaté mezery (`/health` nekontroluje DB, push se zpožděním) | [registr k odevzdání](../evidence-and-evolution.md#risk-register-at-final-submission-2026-12-08--consolidation-no-new-facts): I-5, R-08 |
