# C10 — Provozní situace a logy: protokol

Zadání: `docs/course/C10.md`. Připraveno 2026-11-29 (Marek Tyl): **očekávané výsledky
jsou zapsané předem**, ze specifikace a z kódu. Skutečné výsledky a ukázky logů
se doplní po provedení a výsledný krátký záznam patří do
`docs/evidence-and-evolution.md` (§ „C10“). Dokud situace neproběhne, je **NOT RUN**.
Pokud ji nejde bezpečně provést, je **BLOCKED** s důvodem, nikdy PASS.

## Prostředí

- **Commit:** zapsat při spuštění (`git rev-parse --short HEAD`). Plánovaná verze je ta se storno lhůtou CR-01 (PR #102), jinak `v4.1.2`.
- **Spuštění** podle root `README.md` § „Run“, s logy do souboru:
  ```bash
  docker compose up -d --wait db
  cd backend && uv run python -m reservations.seed
  LOG_FORMAT=json uv run fastapi run src/reservations/main.py --port 8000 2>&1 | tee ../c10-app.log
  ```
  Soubor `c10-app.log` se necommituje; do evidence jdou jen relevantní výňatky. `LOG_FORMAT=json` dá každému řádku čas, logger (komponentu), `request_id` a `user_id` (ADR-007).
- **Data:** jen testovací. Hráč `player@courtly.app`, kurt *Tennis Court 1* (bez schválení), datum `D` = dnes + 3 dny.
- **Nezávislé ověření stavu** (autoritativní persistence, ne log ani odpověď API):
  ```bash
  docker compose exec db psql -U reservations -c "SELECT r.id, r.status, r.start_time, r.end_time FROM reservations r JOIN courts c ON c.id = r.court_id WHERE c.name = 'Tennis Court 1' ORDER BY r.start_time;"
  ```
- **API klient:** `curl` s tokenem z `POST /auth/login`. Každý požadavek nese hlavičku `X-Request-ID: c10-<situace>-<n>`, aby šel najít v logu.

## Situace, očekávání předem a co hledat v logu

| # | Situace a kroky | Očekávaný výsledek (předem) | Ověření stavu | Co čekáme v logu / je log potřeba? |
|---|---|---|---|---|
| 1 | **Úspěšné potvrzení.** `POST /reservations` (Tennis Court 1, `D` 18:00–19:00 místního času) → `POST /reservations/{id}/confirm` | 201 `PENDING`, pak 200 `CONFIRMED` | `psql`: řádek `CONFIRMED`; `GET /reservations/{id}/history`: `CREATED`, `CONFIRMED` | Jen řádky access logu (`reservations.access`, status 201/200, request id). Doménový log úspěchu **není potřeba**: stav je v DB a v auditní historii |
| 2 | **Zamítnutí kolize.** Druhý uživatel `POST /reservations` na tentýž kurt `D` 18:30–19:30 | 409 (BR-02: `PENDING`/`CONFIRMED` blokují už od Create, D-01). Druhá rezervace nevznikne. Potvrdit překrývající se rezervaci tedy ani nejde: kolize se odmítá už při vytvoření a zaručuje to exclusion constraint | `psql`: na intervalu dál jen jedna blokující rezervace (z kroku 1) | Access log s 409. **Rozhodnutí:** běžné doménové zamítnutí je očekávaný výsledek, ne chyba, takže ho nelogujeme zvlášť; stačí odpověď 409 a access log. Výjimka by byla kvůli auditu, ten ale BR nevyžaduje |
| 3 | **Technická porucha a obnova.** `docker compose stop db` → `POST /reservations` (nový interval `D` 20:00–21:00) → `docker compose start db` → stejný požadavek znovu, ale **až po kontrole stavu** (zápis se naslepo neopakuje) | Během výpadku 500 `{"detail":"Internal server error"}`: výpadek DB padne do obecného handleru, nemá vlastní 503. Po obnově 201. `GET /health` vrací `ok` i během výpadku, protože DB nekontroluje | Po obnově `psql`: během výpadku nevznikl žádný řádek, po obnově právě jeden `PENDING` | `ERROR` „Unhandled exception on POST /reservations“ s tracebackem psycopg `OperationalError` (čas, logger `reservations.api`, request id). Worker po dobu výpadku každý cyklus (30 s) loguje „Background worker tick failed“. **Předpokládané mezery:** (a) 500 místo 503 a log jako „bug“, ne jako výpadek závislosti; (b) `/health` výpadek neodhalí. Pokud se potvrdí, doplní se minimální úprava (viz níže) a pokus se zopakuje |
| 4 | **Restart aplikace.** Zastavit proces (Ctrl+C), znovu spustit stejným příkazem → `GET /reservations` (seznam vlastních rezervací) a `psql`: rezervace z kroku 1 → nová operace (zrušení rezervace z kroku 3, `D` je za 3 dny, takže storno lhůta nebrání) | Rezervace z kroku 1 je dál `CONFIRMED`; zrušení vrátí 200 `CANCELLED` | `psql` před a po restartu: stejné řádky; po zrušení `CANCELLED` | Od uvicornu „Shutting down“ / „Application startup complete“. **Předpokládaná mezera:** aplikace sama start a stop workeru neloguje |

## Možné minimální doplnění logů (jen pokud situace 3/4 mezeru potvrdí)

- **Výpadek DB:** handler pro `sqlalchemy.exc.OperationalError` → 503 „Database unavailable“ a jeden řádek `ERROR` s typem chyby, operací a request id, bez hesel a bez DSN.
- **`/health`:** volitelně `SELECT 1`; při chybě 503.
- **Start a stop:** jeden řádek `INFO` v `lifespan` při startu a při ukončení (worker, push dispatcher).

Každé doplnění = malý PR s testem (`test_logging.py`, `test_error_handling.py`) a opakovaný pokus. Nelogovat tokeny, hesla ani osobní údaje.

## Záznam

**Provedeno 2026-11-29.** Skutečné výsledky, logy a oprava jsou v `docs/evidence-and-evolution.md` § „C10 — Operational situations and logs (executed)“. Situace 3 dopadla jinak, než se čekalo: požadavek během výpadku visel a nenechal žádný log. Opraveno a zopakováno.

**Opakování.** Situace 4 (log řádného zastavení; datová část nezopakována) zopakována 2026-12-05 na Windows (`docs/logs/c10-restart-windows-2026-12-05.log`, evidence § „Follow-up 2026-12-05 (2) — one clock per comparison, the C10 restart re-run, CI history“). Situace 3 zopakována 2026-12-08 na kódu `v4.2.6` (chování shodné s odevzdanou verzí `v4.2.7`, která po `v4.2.6` změnila jen docstringy a testy) (`docs/logs/c10-situation3-v4.2.6-2026-12-08.txt`, evidence § „Follow-up 2026-12-08 (3) — C10 situation 3 re-run on `v4.2.6`“); kontrola stavu před opakováním zápisu selhala (chybný klíč JSON ve skriptu), zápis byl zopakován bez ní.
