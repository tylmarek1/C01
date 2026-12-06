# Courtly — wiki projektu

Courtly je rezervační systém sportovních kurtů (tenis, volejbal, badminton) týmu **VTG Courts**
(Marek Tyl, Adam Mikoláš, Adam Vrána, Josef Glogar), který vznikl v předmětu SWI (VŠB-TUO, 2026/27).
Hráč si zarezervuje kurt, krátce ho drží (hold) a potvrdí ho. Na kurtu se schvalováním
potvrzením podá žádost, o které rozhodne správce. Databáze zaručuje, že dvě
rezervace, které kurt blokují, se nikdy nepřekryjí.

Tato wiki slouží k **orientaci**. Nic v ní není jediný zdroj pravdy: každá stránka odkazuje do
dokumentu, kde daná věc skutečně je (specifikace, ADR, evidence, kód, testy). Pokud se wiki
s odkazovaným dokumentem rozchází, platí dokument.

Na webu je stejná wiki jako [GitHub Wiki](https://github.com/tylmarek1/C01/wiki). Generuje se
z této složky skriptem [`to-github-wiki.py`](to-github-wiki.py), takže zdroj je jen jeden.

## Kudy začít

| Máte… | Čtěte |
|---|---|
| **5 minut**, chcete vědět, co a kde je | [Pro hodnotitele: kritéria → důkazy](01-pro-hodnotitele.md) |
| **15 minut**, chcete to spustit a ověřit sami | [Rychlý start a ověření](02-rychly-start.md) |
| **30 minut**, chcete pochopit návrh | [Architektura na jedné stránce](03-architektura.md), pak [Confirm Reservation od cíle po test](04-confirm-od-cile-po-test.md) |
| konkrétní cvičení C01–C12 | [Cvičení C01–C12](05-cviceni.md) |
| ID, kterému nerozumíte (BR-02, VE-03.6, DD-T7, R-09 …) | [Glosář ID a pojmů](06-glosar.md) |
| konkrétní endpoint, funkci, metodu nebo komponentu | [API](07-api.md), [Backend](08-backend.md), [Frontend](09-frontend.md) |

## Stránky

1. [Pro hodnotitele: kritéria → důkazy](01-pro-hodnotitele.md): každé kritérium závěrečného
   hodnocení (CP1 20 b., CP2 25 b.) s odkazy na důkazy a s mezerami, které přiznáváme.
2. [Rychlý start a ověření](02-rychly-start.md): spuštění, testy, demo data a co má vyjít.
3. [Architektura na jedné stránce](03-architektura.md): tři rozhodnutí, která drží invarianty, a
   kde jsou diagramy.
4. [Confirm Reservation od cíle po test](04-confirm-od-cile-po-test.md): deklarovaná dokončená
   funkce prošlá vrstvu po vrstvě s klikacími odkazy.
5. [Cvičení C01–C12](05-cviceni.md): co zadání chtělo, co jsme odevzdali, kde je důkaz a co chybí.
6. [Glosář ID a pojmů](06-glosar.md): všechny řady identifikátorů a kde je která definovaná.

**Referenční příručka kódu.** Tyto stránky jsou generované z docstringů a JSDoc v kódu
skriptem [`gen-code-reference.py`](gen-code-reference.py). Dokumentace tedy žije u kódu a
stránky ji jen sbírají. CI selže, pokud v kódu přibude nezdokumentovaná funkce, metoda, třída
nebo komponenta.

7. [API: všechny endpointy](07-api.md): metoda, cesta, obsluhující funkce a popis. Totéž
   ukazuje běžící backend na `/docs` (Swagger UI).
8. [Backend: moduly, třídy a funkce](08-backend.md): každý modul `backend/src/reservations/` s
   docstringy a odkazem na řádek.
9. [Frontend: stránky, komponenty, hooky a funkce](09-frontend.md): každý soubor `frontend/src/`.

## Hlavní dokumenty (zdroje pravdy)

| Dokument | Co vlastní |
|---|---|
| [`SUBMISSION.md`](../../SUBMISSION.md) | závěrečné odevzdání podle šablony kurzu: verze, stav produktu, deklarovaná funkce, index C01–C12, závěr |
| [`docs/course/`](../course/) | zadání kurzu doslovně (C01–C12, závěrečné odevzdání) |
| [`docs/specification.md`](../specification.md) | aktuální specifikace v0.4: stavy, pravidla BR-xx, operace OP-xx, požadavky REQ-xx, ověření VE-xx, diagramy |
| [`docs/architecture-and-decisions.md`](../architecture-and-decisions.md) | ADR-000…010, architektura C03, detailní návrh C05 |
| [`docs/evidence-and-evolution.md`](../evidence-and-evolution.md) | co se skutečně spustilo a s jakým výsledkem; append-only deník s daty |
| [`docs/intent-and-change.md`](../intent-and-change.md) | Project Frame (C01) a Change Card CR-01 (C08) |
| [`docs/project-state.md`](../project-state.md) | aktuální stav každého cvičení a otevřené brány |
| [`docs/validation-plan.md`](../validation-plan.md) | validační plány A–D (C11) a C12 |
| [`docs/operations-trials.md`](../operations-trials.md) | protokol provozních situací (C10) |
| [`CHANGELOG.md`](../../CHANGELOG.md) | co přinesla která verze |
| [`README.md`](../../README.md) | produkt a spuštění (anglicky) |

## Jak číst historii

Některé dokumenty jsou **snímky**, které se zpětně nepřepisují, aby bylo vidět, co tým věděl
v daném okamžiku: specifikace v0.1–v0.3, C03 Part A (AS-IS), originály CP1 z 2026-11-01. Deník
evidence se jen doplňuje. Když se pozdější zjištění liší od dřívějšího zápisu, je to zapsané
jako nový „Follow-up“ s tím, který zdroj se mýlil. Starý zápis se nemaže. Proto evidence občas
obsahuje dvě různá čísla pro stejnou věc: každé platí pro svůj tag a datum.
