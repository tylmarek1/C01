# C12 — poznámky ze sezení metodou A, 2026-12-07 (surový zápis)

Zápis vznikl během sezení: Marek Tyl (facilitátor) diktoval průběh do Claude Code, ten ho
zapisoval do souboru. **Čas = čas přijetí zprávy, ne čas akce**; kroky A2 Marek nadiktoval
najednou, proto mají všechny čas 21:54. Nic nebylo doplněno ani upraveno po sezení, kromě
údajů o účastníkovi, které Marek doplnil hned po skončení (21:58–22:05). Vyhodnocení je
v `docs/validation-plan.md` § „C12“, tabulka „Záznam“.

- Datum a čas začátku: 2026-12-07 21:48. Commit `d23d625` (kód = `v4.2.4`, `git diff v4.2.4 d23d625 -- backend/src frontend/src` je prázdný)
- Prostředí: notebook Marka Tyla, Windows 11; PostgreSQL 16 v Dockeru (port 55432), API `fastapi run` :8000, frontend `npm run dev` :5173. Čistá DB (`docker compose down -v`), seed a `c12_kit.py prepare 1` ve 21:23 (`docs/logs/c12-prepare-2026-12-07.txt`). Ve 21:23 proběhl i zkušební readback (jen čtení) na ověření skriptu; od té doby do sezení DB nikdo neměnil
- Účastník: **P1**, kamarád Marka Tyla, mimo tým, bez jména
- Courtly předtím viděl: **ne**
- Souhlas (ústně): ano
- Osobně / na dálku: osobně, na Markově notebooku
- Karta: text „Účastnická karta A“ z `docs/validation-plan.md` § A s D = 2026-12-09 (středa), účet `ucastnik1@courtly.app`; zobrazená v prohlížeči jako HTML stránka

## Průběžný zápis

- 21:48 souhlas ano; start A1
- 21:48 přihlásil se zadaným e-mailem a heslem bez problému
- 21:49 klikl na záložku Courts, pak na Tennis Court 1, bez problému
- 21:50 vybral středu a slot 18:00; trochu ho překvapila náhlá změna obrazovky (zaváhání)
- 21:51 klikl na „Reserve slot“ (nadiktováno „reserve code“), v potvrzovacím dialogu klikl na Confirm; skončil na přehledu (Overview); řekl **„hotovo“** → **konec A1 21:51:01**
- 21:51 **start A2**
- 21:54 v přehledu (Overview) klikl na správnou rezervaci (volejbal), vyjel boční panel; **nevěděl, jak pokračovat**, chvíli hledal (zaváhání)
- 21:54 v panelu klikl na „View card“ → přešel na kartu kurtu, nic ke zrušení tam nenašel → vrátil se do přehledu (slepá cesta)
- 21:54 napodruhé si všiml tří teček (More actions), klikl → Cancel; řekl **„hotovo“** → **konec A2 21:54:06**
  - (doplněno 21:55 na dotaz zapisovatele) po Cancel se objevil potvrzovací dialog; klikl na „Yes, cancel it“
- 21:56 **B2** „Co potřebuješ vidět, abys mohl kamarádům napsat, že se hraje?“ — podle Marka, **parafráze, ne doslova**: potřeboval by vědět, že je rezervace potvrzená
- 21:56 **B3** „Co bys čekal, kdyby o tvé rezervaci musel ještě někdo rozhodnout?“ — podle Marka, **parafráze**: čekal by, že to tam bude někde jasně zobrazeno
- Pomoc: žádná nebyla nadiktována ani v A1, ani v A2
- 21:57 **readback** (6 min po konci A1), výstup beze změn v `docs/logs/c12-readback-2026-12-07.txt`:
  - A1: `cbec0e0b…` Tennis Court 1, 2026-12-09 18:00–19:00, **CONFIRMED**, historie CREATED → CONFIRMED
  - A2: `caff8266…` Volleyball Court, 2026-12-09 20:00–21:00, **CANCELLED**, historie CREATED → CONFIRMED → CANCELLED; dostupnost Volleyball Court 2026-12-09 `busy: []`
