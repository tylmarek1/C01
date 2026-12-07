# C12 — postup sezení s účastníkem (pro tým)

Protokol: `docs/validation-plan.md` § 0, A a § „C12“ (metoda A + otázky B2, B3).
Vyzkoušeno pilotním během 2026-12-05 (tamtéž, „Pilotní běh … není to C12“).

Kit se spouští přes `uv run --project backend` z kořene repa: potřebuje `tzdata` z prostředí
backendu (na Windows ho systémový Python nemá a `python docs/c12/c12_kit.py` skončí chybou
`No module named 'tzdata'`). Pokud localhost odpovídá pomalu (IPv6), nastav `API=http://127.0.0.1:8000`.

## Před příchodem účastníka (~10 min)

1. `git checkout <verze>` a zapsat `git rev-parse --short HEAD`.
2. Spuštění podle `README.md` § „Run“, s čistou databází:
   ```bash
   docker compose down -v && docker compose up -d --wait db   # případně POSTGRES_PORT=55432 + DATABASE_URL
   cd backend && uv run python -m reservations.seed
   uv run fastapi run src/reservations/main.py --port 8000     # nechat běžet
   cd ../frontend && npm run dev                               # nechat běžet, http://localhost:5173
   ```
3. Z kořene repa: `uv run --project backend python docs/c12/c12_kit.py prepare 1 --password <heslo z karty>`.
   Vypíše datum D (dnes + 2 dny), že je Tennis Court 1 v D 18:00–19:00 volný, a ID výchozí
   rezervace pro A2 (Volleyball Court D 20:00–21:00, CONFIRMED).
4. Otevřít http://localhost:5173 v čistém okně prohlížeče (nepřihlášené).
5. Vytisknout nebo ukázat kartu A z `docs/validation-plan.md` § A („Účastnická karta A“),
   s doplněným datem D, e-mailem `ucastnik1@courtly.app` a heslem.

## Během sezení (~15 min)

- Souhlas účastníka (ústně); zapisuje se jen „P1“ a role (např. „student jiného týmu, proxy hráče“).
- Zapisovat: kroky, zaváhání, chyby, každou pomoc (co přesně jsme řekli), čas od začátku do „hotovo“,
  **doslova** co účastník řekne o stavu („mám to rezervované“, „čeká to“…).
- Nenapovídat. Na „je to hotové?“ odpovědět „co myslíte vy?“.
- Po A1 a A2 položit otázky B2 a B3 (text v § „C12“) a zapsat doslova.

## Po sezení

1. Počkat 6 minut od konce A1 (aby se ukázal případný jen vypršelý hold).
2. `uv run --project backend python docs/c12/c12_kit.py readback 1 --password <heslo>` a výstup uložit.
3. Doplnit tabulku „Záznam“ v `docs/validation-plan.md` § „C12“ (nebo poslat poznámky + výstup
   readbacku a doplní se to). Neúspěch nebo pomoc se zapisuje tak, jak se stal.
