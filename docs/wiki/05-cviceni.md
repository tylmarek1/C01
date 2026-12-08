# Cvičení C01–C12

[← Domů](README.md)

Ke každému cvičení: odkaz na doslovné zadání, co jsme odevzdali a kde je důkaz. Aktuální stav
každého cvičení (DONE / PENDING / NOT RUN) vede jen [`project-state.md`](../project-state.md#current-phase).
Úřední index pro hodnocení je [`SUBMISSION.md` §4](../../SUBMISSION.md#4-index-of-existing-deliverables--index-existujících-výstupů).

| | Téma | Zadání |
|---|---|---|
| [C01](#c01--projekt-spike-walking-skeleton) | Project Frame, engineering spike, walking skeleton | [C01.md](../course/C01.md) |
| [C02](#c02--požadavky-a-změna-schvalování) | Specifikace v0.1, změna „schvalování“ v0.2 | [C02.md](../course/C02.md) |
| [C03](#c03--architektura) | AS-IS trace, architektura, ADR | [C03.md](../course/C03.md) |
| C04 | samostatné zadání neexistovalo, nahradilo ho C03 | — |
| [C05](#c05--detailní-návrh) | Detailní návrh, testy odvozené z návrhu | [C05.md](../course/C05.md) |
| [C06](#c06--verification-and-evidence) | Posudek jiného týmu a dispozice nálezů | [C06.md](../course/C06.md) |
| [C07–C08 (CP1)](#c07c08-cp1--technical-review-rizika-status-report) | Technical review, rizika, status report | [C07-C08.md](../course/C07-C08.md) |
| [C08](#c08--řízená-změna) | Řízená změna (Change Card) | [C08.md](../course/C08.md) |
| [C09](#c09--konfigurační-management-a-release) | Integrace, CI, clean checkout, release | [C09.md](../course/C09.md) |
| [C10](#c10--provoz) | Čtyři provozní situace a logy | [C10.md](../course/C10.md) |
| [C11](#c11--plány-validace) | Plány validace A–D | [C11.md](../course/C11.md) |
| [C12](#c12--provedená-validace) | Provedená validace s uživatelem | [C12.md](../course/C12.md) |
| [Závěr](#závěrečné-odevzdání) | Závěrečné odevzdání (45 b.) | [final-submission.md](../course/final-submission.md) |

---

## C01 — Projekt, spike, walking skeleton

- **Project Frame:** [`intent-and-change.md`](../intent-and-change.md): doména, aktéři, stavy,
  společné a doménové pravidlo, předpoklad, neznámá, vybraný budoucí tlak (Q).
- **Engineering spike (varianta A Persistence):** [C01 Engineering Spike](../evidence-and-evolution.md#c01-engineering-spike),
  test [`test_persistence_spike.py`](../../backend/tests/test_persistence_spike.py). Vedl k ADR-001.
- **Walking skeleton:** [`README.md` § CP1 walking skeleton](../../README.md#cp1-walking-skeleton-c01-9).
- **Review cyklus:** PR #5, review jiným členem týmu.

## C02 — Požadavky a změna „schvalování“

- **Baseline v0.1:** [`specification-v0.1.md`](../specification-v0.1.md): OP-01…04, REQ, VE,
  diagramy, review přijatelnosti a konzistence.
- **Změna:** nejdřív [analýza dopadu](../change-c02-impact.md) (před úpravou specifikace, s
  drivery AD-1…AD-6 pro C03), potom [`specification-v0.2.md`](../specification-v0.2.md) (OP-05
  Approve, OP-06 Reject, REQ-10/11, BR-11/12).
- **Verifikace:** [`test_spec_baseline.py`](../../backend/tests/test_spec_baseline.py) (VE-01…04),
  [`test_approval_api.py`](../../backend/tests/test_approval_api.py) (VE-05…08), živý běh
  [Evidence C02](../evidence-and-evolution.md#evidence-c02-specifikace--běžící-aplikace-specification--running-application).
- **Další vývoj:** v0.3 (správci omezení na své areály, ADR-008), v0.4 (storno lhůta, C08).
  Aktuální je [`specification.md`](../specification.md).

## C03 — Architektura

- **Part A (AS-IS):** [C03 Part A](../architecture-and-decisions.md#c03-part-a--as-is-trace-confirm-reservation).
- **B–L (drivery → alternativy → ADR-005 → pohledy G1–G4 → H1/H2 → implementace → ověření):**
  [C03 — Architecture](../architecture-and-decisions.md#c03--architecture-confirm-reservation-and-the-notification-boundary).
- **Evidence:** [C03 — Architecture Evidence](../evidence-and-evolution.md#c03--architecture-evidence); tag `c03-architecture`, PR #71.
- Výklad na jedné stránce: [Architektura](03-architektura.md).

## C05 — Detailní návrh

- **Návrh Reservation Lifecycle:** [C05 Detailed Design](../architecture-and-decisions.md#c05-detailed-design).
- **Testy DD-T1…T9:** [`test_lifecycle.py`](../../backend/tests/test_lifecycle.py).
- **Porovnání návrh ↔ kód, nalezený nesoulad a jeho vyřešení:** [C05 DD Verification Evidence](../evidence-and-evolution.md#c05-dd-verification-evidence).
- Tag `c05-detailed-design`, PR #91.

## C06 — Verification and Evidence

- **Náš posudek týmu danielkodrla/swi:** [`c06-assessment-of-danielkodrla-swi/`](../c06-assessment-of-danielkodrla-swi/)
  (formulář a důkazy; odevzdáno jako GitLab MR).
- **Posudek týmu HAH na náš `v4.1.0` a naše dispozice:** [C06 Internal Evidence Assessment](../evidence-and-evolution.md#c06-internal-evidence-assessment).
  F1 a F2 jsme přijali a opravili ve `v4.1.1` (PR #95). F3 zamítl sám HAH.

## C07–C08 (CP1) — Technical review, rizika, status report

- **Verze pro hodnocení (na `v4.2.3`):** [`cp1-final-2026-12/`](../cp1-final-2026-12/): A písemné
  review, C šest slidů. B = [registr na `v4.2.3`](../evidence-and-evolution.md#risk-register-at-v423-2026-12-05--the-one-current-register), ke kterému jsou A a C psané; aktuální je [registr na `v4.2.4`](../evidence-and-evolution.md#risk-register-at-v424-2026-12-07--the-one-current-register).
- **Prezentované originály s datem reportu 2026-11-01 (datum obhajoby není zaznamenané; beze změny):** [`cp1-presented-2026-11-01/`](../cp1-presented-2026-11-01/).
- **Co v nich nesedělo:** [Follow-up 2026-11-29](../evidence-and-evolution.md#follow-up-2026-11-29--what-the-cp1-defence-actually-showed-and-one-register).
- **Historie registru:** [Risk Assessment](../evidence-and-evolution.md#risk-assessment) →
  [Follow-up 2026-11-02](../evidence-and-evolution.md#follow-up-2026-11-02--risk-treatments-carried-out-reporting-baseline-v412) →
  [Follow-up 2026-11-29](../evidence-and-evolution.md#follow-up-2026-11-29--what-the-cp1-defence-actually-showed-and-one-register) (R-07, R-08) →
  [registr na `v4.2.2`](../evidence-and-evolution.md#risk-register-at-v422-2026-12-05--the-one-current-register) →
  [`v4.2.3`](../evidence-and-evolution.md#risk-register-at-v423-2026-12-05--the-one-current-register) →
  [`v4.2.4`](../evidence-and-evolution.md#risk-register-at-v424-2026-12-07--the-one-current-register) +
  [Follow-up 2026-12-08](../evidence-and-evolution.md#follow-up-2026-12-08--independent-review-of-the-submission-team-walk-through-on-v425-register-changes) a
  [(10)](../evidence-and-evolution.md#follow-up-2026-12-08-10--logged-clean-checkout-by-josef-glogar-r-01).

## C08 — Řízená změna

- **Change Card CR-01 (storno lhůta 2 h):** [`intent-and-change.md` § C08 / CR-01](../intent-and-change.md#c08--cr-01--controlled-change-card-cancellation-cutoff).
- **Testy na baseline před změnou:** [C08 evidence](../evidence-and-evolution.md#c08--controlled-change-evidence), [`test_c08_cancel_baseline.py`](../../backend/tests/test_c08_cancel_baseline.py).
- **Dodatek CR-01a:** matice dopadů přehlédla přesun rezervace, opraveno ve `v4.2.3`
  ([dodatek](../intent-and-change.md#amendment-2026-12-05-cr-01a--the-impact-matrix-missed-reschedule)).
- **Peer review:** Adam Mikoláš v PR #100 (2026-12-07, po implementaci), zpochybňuje A-07; odpověď týmu 2026-12-08 ([komentář](https://github.com/tylmarek1/C01/pull/100#issuecomment-7500501816), 2 h ponecháno); [záznam](../intent-and-change.md#peer-review-2026-12-07-cr-01-challenged-by-adam-mikoláš--after-implementation).

## C09 — Konfigurační management a release

- **Kroky 0–7:** [C09](../evidence-and-evolution.md#c09--cr-01-implemented-integration-ci-and-release-candidate).
- **Clean checkout na druhém stroji:** [Follow-up 2026-11-29](../evidence-and-evolution.md#follow-up-2026-11-29--clean-checkout-on-a-second-machine-c09-step-5).
- **Release:** [Follow-up 2026-11-30 — `v4.2.0`](../evidence-and-evolution.md#follow-up-2026-11-30--review-merge-and-release-v420-c09-step-7),
  dále [`v4.2.1`](../evidence-and-evolution.md#release-v421-2026-12-05), [`v4.2.2`](../evidence-and-evolution.md#release-v422-2026-12-05), [`v4.2.3`](../evidence-and-evolution.md#release-v423-2026-12-05), [`v4.2.4`](../evidence-and-evolution.md#release-v424-2026-12-07) (opravy z auditu kódu), [`v4.2.5`](../evidence-and-evolution.md#release-v425-2026-12-07) (opravy ze simulace souběžných uživatelů v prohlížeči), [`v4.2.6`](../evidence-and-evolution.md#release-v426-2026-12-08) (oprava rezervační stránky, VE-03.6b), [`v4.2.7`](../evidence-and-evolution.md#release-v427-2026-12-08) (odevzdaná; jen docstringy a testy, chování shodné s `v4.2.6`); [`CHANGELOG.md`](../../CHANGELOG.md).
- **CI:** [`.github/workflows/ci.yml`](../../.github/workflows/ci.yml), výpisy [`docs/logs/ci-runs-summary.md`](../logs/ci-runs-summary.md).
- **Clean checkout jiným členem než autorem:** Josef Glogar, macOS, 558 passed na `v4.2.4` ([Follow-up 2026-12-07 (3)](../evidence-and-evolution.md#follow-up-2026-12-07-3--clean-checkout-by-a-member-other-than-the-author-c09-step-5-r-01-i-3)); s logem znovu 2026-12-08 na `v4.2.6`, 562 passed ([log](../logs/clean-checkout-josef-2026-12-08.txt), [Follow-up 2026-12-08 (10)](../evidence-and-evolution.md#follow-up-2026-12-08-10--logged-clean-checkout-by-josef-glogar-r-01)).

## C10 — Provoz

- **Protokol s očekáváním zapsaným předem:** [`operations-trials.md`](../operations-trials.md).
- **Záznam:** [C10](../evidence-and-evolution.md#c10--operational-situations-and-logs-executed).
  Výpadek databáze vedl na visící request bez logu. Opraveno v PR #103 (connect timeout +
  logovaná 503) a znovu ověřeno.
- **Restart s logem:** [`docs/logs/c10-restart-windows-2026-12-05.log`](../logs/c10-restart-windows-2026-12-05.log).

## C11 — Plány validace

[`validation-plan.md`](../validation-plan.md): společný základ (§0) a metody A (pozorované úlohy),
B (rozhovor), C (scénářové akceptační posouzení), D (krátký pilot). PR #101.

## C12 — Provedená validace

- **Výběr metody a úpravy protokolu zapsané před provedením:** [`validation-plan.md` § C12](../validation-plan.md#c12--výběr-metody-a-úpravy-protokolu-zapsáno-před-provedením-2026-11-30).
- **Postup sezení pro tým a nástroj na data a readback:** [`docs/c12/`](../c12/).
- **Pilot s AI agentem (není to validace):** tamtéž a [`docs/logs/c12-pilot-readback-2026-12-05.txt`](../logs/c12-pilot-readback-2026-12-05.txt).
- **Provedené sezení 2026-12-06** (průzkumné, tři účastníci mimo tým, odchylka od protokolu, bez readbacku): [`validation-plan.md`](../validation-plan.md#provedené-sezení-2026-12-06--průzkumné-odchylka-od-protokolu-zapsáno-2026-12-07).
- **Sezení metodou A 2026-12-07** (P1 od Marka Tyla, aplikaci neviděl; A1 a A2 úspěšné bez pomoci, potvrzené readbackem): tabulka „Záznam“ v [`validation-plan.md` § C12](../validation-plan.md#c12--výběr-metody-a-úpravy-protokolu-zapsáno-před-provedením-2026-11-30); surový zápis, výchozí stav a readback v [`docs/logs/`](../logs/) (`c12-*-2026-12-07.*`). Další dva účastníci téhož večera (P4, P5) hned pod tabulkou, readback [`c12-readback-2026-12-07-p4-p5.txt`](../logs/c12-readback-2026-12-07-p4-p5.txt). Čtvrtý účastník P6 na `v4.2.6` (2026-12-08; chování shodné s odevzdanou `v4.2.7`): readback [`c12-readback-2026-12-08-p6.txt`](../logs/c12-readback-2026-12-08-p6.txt).
- **Sezení metodou A 2026-12-08 na `v4.2.6`** (chování shodné s odevzdaným `v4.2.7`) (P6 a P7; P7 se s týmem předtím neznal; A1 a A2 úspěšné bez pomoci, potvrzené readbackem): [`validation-plan.md` § C12](../validation-plan.md#c12--výběr-metody-a-úpravy-protokolu-zapsáno-před-provedením-2026-11-30), logy `docs/logs/c12-*-2026-12-08-p6.*` a `-p7.*`.

## Závěrečné odevzdání

[`SUBMISSION.md`](../../SUBMISSION.md) podle šablony kurzu. ZIP se vytváří z tagu
`final-submission` (postup v §1), ne z pracovní kopie.
