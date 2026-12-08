# Rychlý start a ověření

[← Domů](README.md)

Kanonický postup je v [`README.md` § Run](../../README.md#run) a v
[`backend/README.md`](../../backend/README.md#run). Tato stránka ho shrnuje v pořadí, ve kterém
ho potřebuje někdo, kdo chce **ověřit** odevzdání, ne vyvíjet.

## Co je potřeba

- Docker s Compose (PostgreSQL 16; testy běží proti skutečné databázi, ne proti mocku)
- [uv](https://docs.astral.sh/uv/) (sám nainstaluje Python 3.12)
- Node.js 20.19+ nebo 22.12+ a npm

## 1. Testy (asi 5 minut)

```bash
docker compose up -d --wait db      # z kořene projektu, PostgreSQL na localhost:5432

cd backend
uv sync
uv run pytest -q                    # vlastní databáze reservations_test, dev data nemaže

cd ../frontend
npm ci                              # přesně podle package-lock.json, stejně jako CI
npm run build
npm run lint                        # jen známá varování only-export-components
```

Očekávaný výsledek: všechny testy projdou. Počet pro odevzdávanou verzi a čísla CI běhů jsou v
[`SUBMISSION.md` §2](../../SUBMISSION.md#2-product-status--stav-produktu), výpisy běhů v
[`docs/logs/ci-runs-summary.md`](../logs/ci-runs-summary.md).

**Port 5432 je obsazený?** Návod je v [`README.md` § Run](../../README.md#run), odstavec „Port
5432 already taken“ (`POSTGRES_PORT=55432` + `DATABASE_URL`).

## 2. Jen testy jedné linie

Testy deklarované funkce Confirm Reservation a jejích pravidel:

```bash
cd backend
uv run pytest -q tests/test_lifecycle.py tests/test_spec_baseline.py tests/test_approval_api.py \
  tests/test_push_api.py tests/test_architecture.py
```

Záznam téhož běhu na `v4.2.3`: [`docs/logs/cp1-confirm-thread-v4.2.3.txt`](../logs/cp1-confirm-thread-v4.2.3.txt).

Jednotlivý požadavek podle ID ze specifikace (název testu začíná svým VE ID):

```bash
uv run pytest -q -k "ve_03"     # všechny testy OP-03 Confirm
uv run pytest -q -k "dd_t"      # testy odvozené z detailního návrhu C05
uv run pytest -q tests/test_c08_cancel_baseline.py tests/test_cancel_cutoff_api.py tests/test_reschedule_cutoff.py   # řízená změna CR-01
```

## 3. Spuštění aplikace

```bash
cd backend
uv run python -m reservations.seed            # idempotentní demo data; na konci vypíše demo účty a hesla
uv run fastapi dev src/reservations/main.py   # API na http://localhost:8000, dokumentace /docs

cd ../frontend
npm run dev                                   # aplikace na http://localhost:5173 (Vite vypíše skutečný port)
```

Demo účty (správce, správce areálu, hráč, spoluhráč) jsou definované v `DEMO_ACCOUNTS` v
[`backend/src/reservations/seed.py`](../../backend/src/reservations/seed.py) a seed je vypíše.
Jsou to vývojové hodnoty, ne skutečná hesla.

## 4. Co si vyzkoušet v UI (5 minut)

1. Jako hráč vyberte kurt a volný termín → vznikne rezervace `PENDING` (5minutový hold).
2. Potvrďte ji → `CONFIRMED`. Na kurtu se schvalováním vznikne `PENDING_APPROVAL`.
3. Jako správce v administraci žádost schvalte nebo zamítněte (OP-05 / OP-06).
4. Zkuste zrušit potvrzenou rezervaci méně než 2 h před začátkem. Hráč to nesmí (BR-03, CR-01),
   UI tlačítka Zrušit a Přesunout nenabízí. Snímky obrazovky:
   [`ac07-inside-cutoff.png`](../logs/ac07-inside-cutoff.png),
   [`ac07-outside-cutoff.png`](../logs/ac07-outside-cutoff.png).
5. Druhý hráč se pokusí zarezervovat tentýž čas → odmítnuto (BR-02, vynucuje databáze).

## 5. Ověření identity verze

```bash
git describe --tags                               # odevzdávaná verze, viz SUBMISSION.md §1
sh docs/release-build.sh v4.2.7 /tmp/courtly-rel   # sestaví z tagu backend wheel + frontend dist a vypíše sha256
```

Skript staví z obsahu tagu v gitu, ne z pracovní kopie, takže potřebuje klon s `.git` (ze ZIPu bez
`.git` nepůjde). Backend wheel je doložené reprodukovatelný bajt po bajtu na jednom stroji (dva běhy na `v4.2.3`, `v4.2.6` i `v4.2.7`); na jiném stroji neověřeno.
Reprodukovatelnost frontendu `dist/` evidence netvrdí. Hashe:
[Release `v4.2.7`](../evidence-and-evolution.md#release-v427-2026-12-08) a
[`docs/logs/release-build-v4.2.7.txt`](../logs/release-build-v4.2.7.txt) (build přímo z tagu `v4.2.7`, commit `0eb7da9`); předchozí release
[`v4.2.6`](../evidence-and-evolution.md#release-v426-2026-12-08) (hashe pro commit kandidáta `bfed292`), [`v4.2.5`](../evidence-and-evolution.md#release-v425-2026-12-07) a [`v4.2.4`](../evidence-and-evolution.md#release-v424-2026-12-07).
