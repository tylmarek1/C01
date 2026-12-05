# SWI — Závěrečné odevzdání (final submission)

> Source: course package files `Final_Project_Submission_CZ_EN.md` and
> `SUBMISSION.md` (in `SWI_Final_Submission_Students.zip`, received
> 2026-11-30). Copied verbatim (Czech part, with its SUBMISSION.md template)
> as the permanent source of truth. CP1 and CP2 are graded from this
> submission; there is no further checkpoint. Do not edit the text below to
> match later work — see root `CLAUDE.md` §0.

# Závěrečné odevzdání projektu — 45 bodů

Odevzdáváte **celý dosavadní projekt Reservation System** včetně výsledků C01–C12. Nezakládáte nový projekt, neměníte adresářovou strukturu a nevytváříte nové diagramy jen pro odevzdání. Zápočtový týden je určen pouze pro odevzdání; samostatnou ústní obhajobu nahrazuje krátké technické zhodnocení v odevzdání.

## 1. Co odevzdat

Jeden ZIP za tým do příslušného úkolu v LMS v termínu uvedeném v LMS. Doporučený název: `SWI_<tym>.zip`. V archivu ponechte existující strukturu projektu. Musí obsahovat zdrojový kód, testy, modely a dokumentaci, potřebné build/konfigurační soubory, testovací data a relevantní důkazy z dosavadních zadání.

Do kořene projektu přidejte jediný společný soubor **`SUBMISSION.md`** podle šablony níže (vyplňte česky nebo anglicky). Je to navigace k existujícím artefaktům, nikoli další technická zpráva. Uvádějte relativní cesty a konkrétní sekce, čísla stran, ID, názvy diagramů, tříd, metod a testů. Jeden soubor může pokrývat více cvičení.

Důkazy, které jsou jen v issues, PR/review, commitech nebo CI, musí být pro hodnocení dostupné; potřebné výpisy či exporty přiložte do ZIPu, pokud nejsou dostupné jinak. Zachovejte identifikaci historických baseline a finální verze. Celá historie `.git` není povinná. Vynechte zbytečné cache, stažené závislosti a regenerovatelné soubory, pokud nejsou potřebné pro důkaz nebo spuštění. Neodevzdávejte skutečná hesla, tokeny ani osobní údaje účastníků validace.

## 2. Alespoň jedna dokončená funkcionalita

Vyberte a deklarujte **alespoň jednu významnou dokončenou funkcionalitu** (např. Confirm Reservation). Ideálně využijte stejnou inženýrskou linii, kterou jste řešili v C03/C05 a technickém review C07.

Ukažte na existujících artefaktech souvislost: uživatelský cíl → požadavky a scénáře → pravidla a stavový model → architektura a její rozhodnutí → detailní návrh → skutečný kód → provedené verifikační testy a jejich výsledky. Souvislost musí platit pro hlavní i relevantní alternativní/chybový průchod. Pokud existuje související validace, provozní evidence, finding nebo změna, odkažte i na ně. Rozlišujte aktuální návrh od historického AS-IS a předchozí baseline.

**Vybraná funkce je hloubkový vzorek, nikoliv náhrada celého projektu.** Stále hodnotíme všechny čtyři základní operace z C02, změnu schvalování, ostatní dohodnutý rozsah a výsledky jednotlivých zadání. Nemusíte uměle propojit každý historický úkol právě s touto funkcí. Pokud nemáte žádnou plně dokončenou funkcionalitu, uveďte nejlépe doloženou a přesně popište, co chybí; nevydávejte ji za hotovou.

## 3. Za co získáte body

Dosavadní CP1 a CP2 budou vyhodnoceny společně z tohoto odevzdání, bez dalšího checkpointu.

| CP1 – Engineering foundations | Body |
|---|---:|
| Scope & Requirements | 5 |
| Architecture & Detailed Design | 5 |
| Working Solution & Evidence | 5 |
| Engineering Review & Defence | 5 |
| **CP1 celkem** | **20** |

| CP2 – Final product | Body |
|---|---:|
| Funkční rozsah a implementace | 7 |
| Konzistence požadavků, architektury a DD | 4 |
| Verifikace, validace a rizika | 5 |
| Řízená změna | 3 |
| Reprodukovatelný build a release | 3 |
| Technická argumentace a zbývající omezení | 3 |
| **CP2 celkem** | **25** |

Posuzujeme skutečnou technickou kvalitu, úplnost vzhledem k původním zadáním a vzájemnou konzistenci. Samostatnou C04 Quality & Measurement nevyžadujeme. Použití AI, zvolený technologický stack, počet stran nebo estetika nejsou kritérii. Doložený neúspěšný test či NO_CHANGE může být kvalitní inženýrský výsledek. Nedoložené tvrzení není důkaz.

## 4. Před odevzdáním

- ZIP lze rozbalit a najít v něm `SUBMISSION.md`; všechny podstatné artefakty jsou dostupné.
- Je identifikována odevzdávaná verze a existují přesné instrukce pro spuštění a testování.
- Je jasné, kterou funkci deklarujete jako dokončenou, a kde jsou její navazující důkazy.
- Jsou dohledatelné výstupy C01–C12, včetně původního C07 status reportu a dokončené validace C12.
- Stav produktu a zbývající mezery jsou popsány pravdivě; neoznačujte neprovedené testy jako PASS.

## Šablona SUBMISSION.md

Zkopírujte následující text do souboru `SUBMISSION.md` v kořeni projektu. Vyplňte jej ve zvoleném jazyce; nemusíte zachovávat dvojjazyčné názvy položek. Šablona je také k dispozici jako samostatný Markdown soubor. Neopisujte celé původní dokumenty.

```markdown
# Final project submission / Závěrečné odevzdání

<!-- Fill in CZ or EN. Use paths relative to this project, with sections, pages, IDs or methods as needed. Refer to actual artifacts. Replace ...; mark missing or unverified items honestly. Do not copy entire documents into this file. -->

## 1. Identification / Identifikace

- Project / reservation domain:
- Team / exercise group:
- Members (name, student ID):
- Repository URL:
- Final submitted commit/tag (note any differences from ZIP):
- Build, run, test instructions (path and section):
- Test data/configuration instructions:

## 2. Product status / Stav produktu

<!-- YES / PARTLY / NO; justified N/A only where genuinely applicable. Add Approve if separate; include other agreed functions. The four core operations are not optional. -->

| Function / rule | Specified | Designed | Implemented | Verified | Evidence or known gap |
|---|---|---|---|---|---|
| Create Reservation | ... | ... | ... | ... | ... |
| Check Availability | ... | ... | ... | ... | ... |
| Confirm Reservation | ... | ... | ... | ... | ... |
| Cancel Reservation | ... | ... | ... | ... | ... |
| Approval workflow (C02 v0.2) | ... | ... | ... | ... | ... |
| Relevant business rules / invariant | ... | ... | ... | ... | ... |

## 3. Declared completed functionality / Deklarovaná dokončená funkcionalita

- Selected functionality (at least one; ideally the C03/C05/C07 thread):
- User goal, scope and success outcome (1–3 sentences):
- Relevant main and alternative/failure scenario IDs:

| Existing artifact / claim | Exact path + locator (section, ID, diagram, class, method, test) |
|---|---|
| Requirements, scenarios and acceptance conditions | ... |
| Use case, activity and state views; business rules/invariants | ... |
| Architecture (ownership, interfaces, static/runtime view), relevant ADR | ... |
| Design sequence and class diagram | ... |
| Detailed design (unit, contract, significant logic and branches) | ... |
| Actual implementation and persistent state handling | ... |
| Verification cases (positive + relevant negative/boundary) | ... |
| Executed test results / oracle / tested version | ... |
| Related findings, changes and relevant operational/validation evidence (if applicable) | ... |

- Known limitations / unverified claims within this scope:

## 4. Index of existing deliverables / Index existujících výstupů

<!-- A file or section may cover multiple exercises. Preserve actual historical baselines; give a relevant included extract if an issue, PR or CI log is otherwise private/unavailable. No new standalone report is required. -->

| Assignment | Existing artifact locations, version / evidence / gap |
|---|---|
| C01 — Project Frame, review, engineering spike, walking skeleton | ... |
| C02 — Specification v0.1/v0.2, approval change, behavior verification | ... |
| C03–C04 — AS-IS, architecture, decisions, design, implementation/conformance | ... |
| C05 — Detailed design, derived tests, execution and DD/code consistency | ... |
| C06 — Assessment of another team, received findings and owner disposition | ... |
| C07/C08 (CP1) — A Technical Review, B Risks, C Six-slide Status Report | ... |
| C08 — Controlled Change, baseline tests, impact/options and decision | ... |
| C09 — Change outcome, review, integration/regression, build/CI, clean checkout, release | ... |
| C10 — Four operational situations, observed outcomes and logs | ... |
| C11 — All four validation plans A–D | ... |
| C12 — Executed validation, findings and conclusion | ... |

## 5. Final engineering conclusion / Závěrečné technické zhodnocení

<!-- Keep concise. Refer to existing decisions/evidence instead of repeating them. This replaces the oral defence for this submission. -->

- What can actually be delivered and demonstrated? Which evidence supports that claim?
- Most important engineering decision and its trade-off (link to existing ADR/decision):
- What is still incomplete, failed, blocked or not verified? What risk or practical limitation follows?
- Release decision (READY / CONDITIONAL / HOLD) for the stated scope, with reasons and evidence references:
```
