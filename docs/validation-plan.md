# C11 — Plán validace (metody A–D)

Zadání: `docs/course/C11.md`. Připraveno 2026-11-29 (Marek Tyl). **Jen příprava:**
všechny sloupce s výsledky zůstávají prázdné / **NOT RUN** až do skutečného provedení
v C12. Kterou metodu (nebo kombinaci) v C12 provedeme, vybírá tým podle otázky (`docs/course/C12.md` §1); výběr je v § „C12“.

Karty označené „předat účastníkovi“ se tisknou samostatně. Všechno ostatní je interní
protokol týmu a účastník ho nevidí: správný postup, dotazy do DB, očekávané stavy.

## 0. Společný základ (platí pro A–D)

| Položka | Náš údaj |
|---|---|
| **Produkt a verze** | Courtly, repozitář `tylmarek1/C01`. Verzi zapíšeme den před C12: tag + commit, které poběží. Plánovaná je release s C08/C09 změnou CR-01 (storno lhůta); bez ní je to `v4.1.2` (`d80ddfd`). Úlohy jsou navržené tak, aby platily pro obě verze, kromě scénáře C2, který CR-01 přímo ověřuje |
| **Běžný postup spuštění** | Root `README.md` § „Run“: `docker compose up -d --wait db`, `cd backend && uv run python -m reservations.seed`, `uv run fastapi dev src/reservations/main.py`, `cd frontend && npm run dev`. Aplikace na `http://localhost:5173`. Spouští tým na svém notebooku, účastník dostane jen prohlížeč |
| **Zamýšlený uživatel a použití** | *Hráč*: chce si zajistit kurt na konkrétní čas (trénink, zápas s kamarády), případně ho zrušit. *Správce sportoviště*: schvaluje žádosti na kurtech, které schválení vyžadují, a řeší storna |
| **Hlavní uživatelský cíl** | Mít kurt **skutečně zajištěný**, tedy rezervaci ve stavu `CONFIRMED` (nebo na kurtu se schvalováním vědomě čekající `PENDING_APPROVAL`). Nestačí kliknout na „Rezervovat“: `PENDING` je jen 5minutová blokace (BR-06), která bez potvrzení sama vyprší |
| **Prostředí a data** | Lokální instance s demo daty ze `seed.py`: sportoviště *Courtly Sports Club*; *Tennis Court 1* (bez schválení), *Tennis Court 2* (vyžaduje schválení), volejbalové a badmintonové kurty; ceník. Účty: pro každého účastníka předem zaregistrovaný hráčský účet `ucastnik<N>@courtly.app` (heslo na kartě); tým obsluhuje `manager@courtly.app` (správce). Konkrétní **datum `D`** = den C12 + 2 dny (uvnitř 14denního okna BR-05); časy níže jsou místní (Europe/Prague) |
| **Reset** | Před každým účastníkem: `docker compose down -v && docker compose up -d --wait db`, pak `uv run python -m reservations.seed` a založení účtu účastníka a seed-rezervací (příkazy v příloze). Během úlohy se nic neresetuje ani neopravuje |
| **Ověření skutečnosti** | Nezávisle na tom, co ukáže UI („Rezervace vytvořena“ není důkaz): read-only dotaz do PostgreSQL `docker compose exec db psql -U reservations -c "SELECT id, status, start_time, end_time FROM reservations r JOIN courts c ON c.id = r.court_id WHERE c.name = '<kurt>' AND r.start_time::date = '<D>' ORDER BY start_time;"` a historie `GET /reservations/{id}/history` (auditní události). Readback až **po 6 minutách** od konce úlohy, aby se ukázalo, zda nezůstal jen vypršelý hold |
| **Hranice studie** | Účastník je student z jiného týmu, tedy **proxy** hráče nebo správce, ne reprezentativní zákazník. Jeden nebo dva účastníci nedovolují zobecnění na všechny hráče. Prostředí je lokální, ne provoz |

## A — Pozorované uživatelské úlohy

**Validační otázka:** Dokáže člověk, který Courtly nezná, bez technické nápovědy
skutečně zajistit kurt a zrušit rezervaci, a pozná správně, kdy je hotovo?

### Účastnická karta A (předat účastníkovi)

> **Role:** Hrajete tenis s kamarády a kurty si rezervujete přes Courtly. Přihlaste se
> účtem z této karty. Můžete používat vše, co aplikace nabízí, včetně stránky Nápověda.
>
> **Úloha A1:** Zajistěte si **Tennis Court 1** na **[D] od 18:00 do 19:00**. Až budete
> přesvědčeni, že máte kurt zajištěný, řekněte „hotovo“.
>
> **Úloha A2 (nezávislá na A1):** Máte rezervaci na **Volleyball Court [D] od 20:00 do 21:00**.
> Hra se ruší. Zařiďte, aby vám kurt už neblokoval. Pak řekněte „hotovo“.

### Interní protokol A (nepředávat)

| Co | Návrh |
|---|---|
| Start A1 | Tennis Court 1 je [D] 18:00–19:00 volný; účet účastníka nemá žádnou rezervaci |
| Start A2 | Seed-rezervace `A2` účastníka: Volleyball Court [D] 20:00–21:00, `CONFIRMED`, vložená přes API (create + confirm) před příchodem účastníka; začátek je > 2 h v budoucnosti, takže storno lhůta CR-01 nehraje roli |
| Pozorování | Zapisovat klíčové akce, zaváhání, chyby, nápovědu, čas od začátku do „hotovo“ a **přesná slova**, kterými účastník popíše stav („mám to rezervované“, „čeká to“…) |
| Pravidla pomoci | Vysvětlit zadání ano. Ukázat konkrétní tlačítko nebo krok = **pomoc**, zapíše se. Na „je to hotové?“ odpovídáme „co si myslíte vy?“ |
| Předem daný úspěch A1 | V DB existuje rezervace účastníka, Tennis Court 1, [D] 18:00–19:00, stav `CONFIRMED`; účastník řekl „hotovo“ bez navádějící pomoci. Čas je jen doplňková metrika |
| Neúspěch A1, který hledáme | Účastník řekne „hotovo“, ale v DB je `PENDING` (a po 6 min `EXPIRED`): nepochopil, že hold je potřeba potvrdit. To je **rozdíl mezi přesvědčením a skutečným stavem** |
| Předem daný úspěch A2 | Rezervace `A2` je `CANCELLED` a interval [D] 20:00–21:00 je na Volleyball Court znovu dostupný (`GET /courts/{id}/availability`) |
| Oracle | Readback dotazem ze společného základu, podle ID a atributů (kurt, čas, stav), ne podle hlášky v UI |
| Co metoda neprokáže | Úspěšnost skutečných hráčů obecně; proč účastník zaváhal (to se ptáme až v B) |

### Formulář záznamu (vyplní se v C12)

| Úloha | Čas / pozorované akce | Nápověda | Co si účastník myslí | Skutečný readback | Interpretace |
|---|---|---|---|---|---|
| A1 | provedeno 2026-12-07, viz § „C12“ → „Záznam“ | žádná | „hotovo“ | `CONFIRMED` | úspěch |
| A2 | provedeno 2026-12-07, viz § „C12“ → „Záznam“ | žádná | „hotovo“ | `CANCELLED`, slot volný | úspěch, se zaváháním |

## B — Strukturovaný rozhovor + použití produktu

**Validační otázka:** Co pro hráče znamená „kurt mám zajištěný“, co čeká u kurtu,
který schvaluje správce, a odpovídá tomu, jak Courtly stavy ukazuje?

### Otázky (otevřené, nevodící; pokládat v tomto pořadí)

1. „Jak si dnes zajišťujete sportoviště a podle čeho poznáte, že ho opravdu máte?“
2. „Co potřebujete vidět, abyste mohl(a) kamarádům napsat, že se hraje?“
3. „Co byste čekal(a), kdyby o vaší rezervaci musel ještě někdo rozhodnout?“
4. „Když hru zrušíte, co od sportoviště očekáváte, třeba ohledně termínu nebo peněz?“
5. „Kdy byste v podobné aplikaci to rezervování vzdal(a) a zavolal(a) raději na recepci?“

**Navazující sonda s produktem:** „Zkuste si na [D] od 17:00 zajistit **Tennis Court 2**
a řekněte, kdy podle vás je hotovo a co se bude dít dál.“ Tennis Court 2 vyžaduje
schválení: po potvrzení bude žádost `PENDING_APPROVAL`, ne `CONFIRMED`. Předem nic
nevysvětlujeme a nepoužíváme slova „schválení“ ani „čeká“.

**Pravidlo záznamu:** ke každé otázce krátký doslovný výrok a jedna věta, jaké
očekávání z něj plyne. **Odděleně** zapisujeme pozorování ze sondy a readback stavu
žádosti z DB. Názor nepřevádíme na PASS/FAIL. Neptáme se sugestivně („Nematlo vás, že…?“).

**Co porovnáme:** očekávání z otázek 2–3 ↔ co účastník při sondě řekl o stavu ↔ skutečný stav (`PENDING_APPROVAL`, termín vypršení `approval_expires_at`).

**Co lze / nelze zjistit:** Lze zjistit slovník a očekávání účastníka a rozpor s tím,
jak aplikace stav ukazuje. Nelze tím dokázat, že produkt funguje, ani že názor sdílí
víc lidí.

| Otázka / sonda | Doslovný výrok | Plynoucí očekávání | Readback (jen sonda) |
|---|---|---|---|
| 2, 3 | viz § „C12 — výběr metody a úpravy protokolu“: položeny po A1/A2 u P1, P4–P7 (u P1, P6, P7 jen parafráze) | viz tamtéž | — |
| 1, 4, 5 | *nezjištěno* (metoda B jako celek neprovedena) | — | — |
| Sonda TC2 | *nezjištěno* | *nezjištěno* | **NOT RUN** |

## C — Scénářové akceptační posouzení

**Validační otázka:** Jsou dva důležité scénáře přijatelné pro toho, kdo za produkt
odpovídá (proxy správce sportoviště), a ukazuje běžící systém, že je opravdu zvládá?

Účastník v roli **proxy správce sportoviště** dostane popis scénáře a akceptační
podmínky (stanovené předem, níže), sleduje provedení na běžícím systému a posoudí ho.

| Scénář a účel | Akceptační podmínka (předem) | Jak ověříme na běžícím systému |
|---|---|---|
| **C1 — Hráč si zajistí a zaplatí kurt.** Sportoviště chce mít obsazený a zaplacený kurt bez telefonování | Po dokončení existuje `CONFIRMED` rezervace s cenou podle ceníku kurtu a platba je `PAID`; hráč vidí rezervaci v přehledu i s cenou | Tým jako hráč provede: rezervace Tennis Court 1 [D] 18:00–19:00, potvrzení, platba online (mock brána). Readback: stav rezervace, `price_total`, stav platby v tabulce `payments` |
| **C2 — Pozdní storno (CR-01).** Sportoviště nechce, aby hráč zrušil kurt těsně před hrou a odešel s plnou refundací | Hráč **nemůže** zrušit `CONFIRMED` rezervaci méně než 2 h před začátkem; správce ji zrušit **může** (např. nemoc), a pak se refunduje. Dřív než 2 h před začátkem hráč zrušit může | Rezervace hráče začínající za ~1,5 h (dnes, v otevírací době): pokus o storno hráčem → odmítnuto, stav zůstává `CONFIRMED`/`PAID`; storno správcem → `CANCELLED`, platba `REFUND_PENDING`. Na verzi bez CR-01 se scénář nespouští (podmínka by neplatila z definice) a zapíše se jako **BLOCKED** s důvodem |

**Otázky pro proxy zadavatele (po každém scénáři):** „Je tohle výsledek, který byste
pro své sportoviště považoval(a) za úspěch?“, „Chybí vám podstatná podmínka nebo
informace, třeba co hráč uvidí, proč storno nejde?“, „Který předpoklad vám není
jasný, třeba proč zrovna 2 hodiny?“

**Interní evidence:** souhlas, námitka nebo nezodpovězený předpoklad se zapisuje
**odděleně** od záznamu provedení (očekávaný výsledek ↔ readback). Výrok studenta
z jiného týmu **není** oficiální převzetí zákazníkem. Dva scénáře nepokrývají celý systém.

| Scénář | Očekávaný výsledek | Readback | Výrok proxy (souhlas/námitka) | Verdikt |
|---|---|---|---|---|
| C1 | viz podmínka | **NOT RUN** | *nezjištěno* | *až po provedení* |
| C2 | viz podmínka | **NOT RUN** | *nezjištěno* | *až po provedení* |

## D — Krátký realistický pilot

**Validační otázka:** Zvládne hráč s Courtly navazující situaci, kdy o kurtu
rozhoduje správce a plán se pak změní, ne jen jeden izolovaný krok?

### Účastnická karta D (předat účastníkovi)

> Organizujete čtyřhru na **[D] od 18:00 do 19:30** a chcete hrát na **Tennis Court 2**,
> který máte nejradši. Zajistěte kurt. Dejte vědět, až budete mít jistotu, že se hraje.
> Mezitím sledujte, co vám aplikace hlásí. *(Po chvíli dostanete další zprávu.)*
>
> *Druhá zpráva (předá tým po rozhodnutí správce):* Jeden spoluhráč onemocněl, hra se
> nekoná. Zařiďte vše potřebné v Courtly.

### Interní protokol D (nepředávat)

| Fáze | Co sledujeme | Ověření |
|---|---|---|
| Příprava (≈5 min) | Najde účastník kurt a čas a dotáhne rezervaci až do žádosti o schválení (90 min je platná délka, BR-04)? Pochopí, že jde o žádost, ne o potvrzení? | Readback: rezervace účastníka, Tennis Court 2, [D] 18:00–19:30, `PENDING_APPROVAL` |
| Událost 1: rozhodnutí správce | Tým (účet `manager@courtly.app`) žádost **schválí** po ~3 minutách. Všimne si účastník in-app notifikace a pochopí ji? | `CONFIRMED`; v historii `SUBMITTED → CONFIRMED` (aktér = správce); notifikace v tabulce `notifications` |
| Událost 2: změna plánu | Zruší účastník rezervaci sám a bez pomoci vývojáře? (Začátek je za > 2 h, storno lhůta nebrání) | `CANCELLED`; kurt [D] 18:00–19:30 znovu dostupný |
| Debrief | „Kdy jste si byl(a) jistý(á), že se hraje, a podle čeho?“, „Kde jste si musel(a) něco domyslet?“, „Co by vám v běžném týdnu chybělo?“ | Výrok držet odděleně od ověřeného výsledku |

**Předpoklady:** připravená instance, volný Tennis Court 2 v daném čase, člen týmu
u účtu správce, 15–20 minut. **Limit:** krátká simulace jednoho večera, ne provoz;
neříká nic o spolehlivosti, zátěži ani o tom, jak se produkt používá týdny. Rozhodnutí
správce dělá tým, takže D ověřuje stranu hráče, ne práci správce.

| Fáze | Pozorování | Readback | Interpretace |
|---|---|---|---|
| Příprava | *nezjištěno* | **NOT RUN** | *až po provedení* |
| Událost 1 | *nezjištěno* | **NOT RUN** | *až po provedení* |
| Událost 2 | *nezjištěno* | **NOT RUN** | *až po provedení* |
| Debrief | *nezjištěno* | — | *až po provedení* |

## Příloha — příprava dat před každým účastníkem

Spouští tým, z `backend/` (API na `localhost:8000`):

1. Reset a demo data: viz „Reset“ v oddílu 0.
2. Účet účastníka: `POST /auth/register` s `ucastnik<N>@courtly.app` a heslem z karty.
3. Seed-rezervace pro A2: jako účastník `POST /reservations` (Volleyball Court, [D] 20:00–21:00) a `POST /reservations/{id}/confirm`; zapsat ID.
4. Pro C2: rezervace hráče na dnešek, začátek za ~1,5 h v otevírací době (07:00–22:00), potvrzená a zaplacená. Pokud je C12 tak pozdě, že se to do otevírací doby nevejde, zapsat **BLOCKED** a přesunout C2 na začátek sezení.
5. Zkontrolovat readback dotazem z oddílu 0, že výchozí stav odpovídá protokolu.

**Před C12 zkontrolovat:** že postup spuštění funguje na notebooku, na kterém se bude
validovat (clean run podle README; souvisí s rizikem R-01), a zapsat verzi
(tag/commit) do oddílu 0.

---

## C12 — výběr metody a úpravy protokolu (zapsáno PŘED provedením, 2026-11-30)

Zadání: `docs/course/C12.md`.

**Vybraná metoda: A (pozorované úlohy A1 + A2)** a po ní dvě otázky z B (č. 2 a 3).
- *Proč:* otázka, kterou potřebujeme zodpovědět, je: „Dokáže člověk, který Courtly nezná, opravdu zajistit kurt a zase ho zrušit, a pozná, kdy je hotovo?“
- *Vazba na odevzdání:* `SUBMISSION.md` §3 deklaruje jako dokončenou funkcionalitu Confirm Reservation; úloha A1 ji ověřuje i s Create (hold → potvrzení), A2 ověřuje Cancel.
- *Proč právě A:* nejvíc ukazuje rozdíl mezi přesvědčením uživatele a skutečným stavem (hold `PENDING` vs. `CONFIRMED`) a jde provést s jedním účastníkem za 15 minut.
- *Proč ne ostatní:* C2 (storno lhůta) by potřebovalo rezervaci začínající za ~1,5 h v otevírací době a účastníka v roli správce. D potřebuje člena týmu u účtu správce. Obě zůstávají připravené v C11, ale v C12 se neprovádějí.

**Úpravy protokolu A oproti C11** (všechny zapsané před během):

| Položka | C11 | C12 | Proč |
|---|---|---|---|
| Verze | doplnit den předem | tag `v4.2.0` (zapsat i `git rev-parse --short HEAD`) | release z C09 |
| Spuštění | README | README; pokud je port 5432 obsazený: `POSTGRES_PORT=55432` + `DATABASE_URL` (README § „Port 5432 already taken“) | na notebooku týmu běží jiný Postgres |
| Účastník | proxy hráče | **P1**: student z jiného týmu nebo jiný člověk mimo tým, který aplikaci neviděl; ústní souhlas; nic jiného o něm nezapisujeme | `docs/course/C12.md` §1 |
| Datum `D` | den C12 + 2 dny | den provedení + 2 dny (uvnitř 14denního okna BR-05) | C12 se dělá mimo cvičení |
| A2 | Volleyball Court [D] 20:00–21:00 | beze změny; začátek je > 2 h v budoucnosti, storno lhůta CR-01 tedy nebrání | v4.2.0 má storno lhůtu |
| Po A1+A2 | — | otázky B2 a B3 („Co potřebujete vidět, abyste mohl(a) kamarádům napsat, že se hraje?“, „Co byste čekal(a), kdyby o vaší rezervaci musel ještě někdo rozhodnout?“) | kontext k tomu, co účastník považuje za „hotovo“ |
| Readback | `psql` dotaz | beze změny; navíc `GET /reservations/{id}/history` | nezávislý důkaz stavu |

*Úprava 2026-12-05, zapsaná před sezením:* verze pro sezení je **`v4.2.2`** místo `v4.2.0` (zapsat i
`git rev-parse --short HEAD`). Rozdíl proti `v4.2.0` je jen v backendu a nemění kroky ani očekávané
výsledky úloh A1/A2: databázová pojistka R-07 (`v4.2.1`), jeden zdroj času pro push a chat a log
startu/zastavení workeru (`v4.2.2`). Frontend je stejný (4.2.0).

*Úprava 2026-12-05 (2), zapsaná před sezením:* verze pro sezení je **`v4.2.3`**. Proti `v4.2.2` přibyla
jen změna CR-01a: přesun rezervace podléhá storno lhůtě a karta rezervace v posledních 2 h před
začátkem schová „Reschedule“ stejně jako „Cancel“. Úlohy A1/A2 rezervaci nepřesouvají a A2 ruší
rezervaci 2 dny předem, takže kroky ani očekávané výsledky se nemění.

*Úprava 2026-12-07 (commit `22cc8ce`, 00:43), zapsaná **během** průzkumného sezení 2026-12-06
(to běželo na `v4.2.3`, viz níže) a **před** sezením metodou A 2026-12-07:* verze pro sezení je **`v4.2.4`** (opravy z auditu kódu,
`CHANGELOG.md` § 4.2.4). Create, Confirm a Cancel se nemění; v kartě rezervace se změnilo jen to,
kdy se zobrazí menu „More actions“ (nově se počítá i položka check-in) a že „dnes“ bere sdílené
hodiny. A2 vede přes „More actions → Cancel“ na rezervaci 2 dny předem, kde menu bylo i dřív, takže
kroky ani očekávané výsledky A1/A2 se nemění. Text v patičce už neuvádí pevnou otevírací dobu.

**Záznam (vyplněno po provedení 2026-12-07):**

Surový zápis ze sezení: `docs/logs/c12-session-notes-2026-12-07.md`. Výchozí stav:
`docs/logs/c12-prepare-2026-12-07.txt`. Readback beze změn: `docs/logs/c12-readback-2026-12-07.txt`.

| Položka | Hodnota |
|---|---|
| Datum, commit/tag | 2026-12-07 21:48–21:57 (Europe/Prague), osobně. Commit `d23d625` = kód `v4.2.4` (`git diff v4.2.4 d23d625 -- backend/src frontend/src` je prázdný). Notebook Marka Tyla, Windows 11, PostgreSQL 16 v Dockeru (port 55432); čistá DB, seed a `c12_kit.py prepare 1` ve 21:23; D = 2026-12-09 |
| Účastník a role | **P1** (číslo podle `c12_kit.py prepare 1`; jiná osoba než P1 ze sezení 2026-12-06), proxy hráče: kamarád Marka Tyla, mimo tým, Courtly předtím **nikdy neviděl**; ústní souhlas. Facilitátor Marek Tyl; průběh diktoval do Claude Code, který ho zapisoval s časem přijetí zprávy |
| A1: akce, chyby, pomoc, čas, co si P1 myslí | Přihlášení z karty bez problému → Courts → Tennis Court 1 → středa, slot 18:00 → „Reserve slot“ → v dialogu „Confirm“ → přehled. **Zaváhání:** překvapila ho náhlá změna obrazovky po výběru slotu. Chyby žádné, **pomoc žádná**. Čas: start 21:48, „hotovo“ 21:51 (~3 min včetně přihlášení). Přesvědčení: řekl „hotovo“ na přehledu, další výrok o stavu nezaznamenán |
| A1: readback (stav, kurt, čas) | `cbec0e0b…` Tennis Court 1, 2026-12-09 18:00–19:00, **`CONFIRMED`**, historie CREATED → CONFIRMED; readback 21:57:11, 6 min po „hotovo“ → **úspěch A1** podle předem daného kritéria (přesvědčení = skutečný stav) |
| A2: akce, chyby, pomoc, čas, co si P1 myslí | Přehled → klik na volejbalovou rezervaci → boční panel; **nevěděl, jak pokračovat**, hledal; „View card“ ho poslalo na kartu kurtu, kde nic ke zrušení nenašel (**slepá cesta**) → zpět do přehledu → napodruhé si všiml tří teček (More actions) → Cancel → v dialogu „Yes, cancel it“. **Pomoc žádná.** Čas: start 21:51, „hotovo“ 21:54 (~3 min) |
| A2: readback (stav, dostupnost) | `caff8266…` Volleyball Court 2026-12-09 20:00–21:00, **`CANCELLED`**, historie CREATED → CONFIRMED → CANCELLED; `GET /courts/{id}/availability?date=2026-12-09` → `busy: []` → **úspěch A2** |
| B2, B3: doslovně | **Není doslovně** (odchylka, viz Omezení), parafráze facilitátora: B2 — potřeboval by vědět, že je rezervace potvrzená. B3 — čekal by, že to tam bude někde jasně zobrazeno |
| Zjištění: co fungovalo, co ne, které tvrzení to podporuje / zpochybňuje | **Podporuje** tvrzení `SUBMISSION.md` §3: člověk, který Courtly neviděl, zajistil kurt (Create → Confirm) a rezervaci zrušil bez pomoci a jeho „hotovo“ odpovídá uloženému stavu. Hledaný neúspěch A1 (hotovo jen s holdem) **nenastal**: potvrzovací dialog po „Reserve slot“ ho dovedl k Confirm. **Zpochybňuje** objevitelnost zrušení: akce je jen v menu „More actions“ (tři tečky), boční panel a „View card“ ji nenabízejí; stejné místo jako v pilotu. B2 a B3 potvrzují, že účastník čeká výslovně zobrazený stav „potvrzeno“ / „čeká na rozhodnutí“, což aplikace ukazuje štítkem stavu (u B3 v tomto sezení neověřeno, kurt se schválením nebyl součástí úloh) |
| Rozhodnutí: ponechat / změnit / dál ověřit | **Ponechat** Create → Confirm (bez nálezu). **Zrušení: dál ověřit, neměnit teď**: jeden účastník, jedna slepá cesta, úloha splněna bez pomoci; kandidát na změnu (akce „Cancel“ přímo v bočním panelu rezervace) se zapisuje jako UX nález, ne jako vada. Před odevzdáním se kód nemění |
| Omezení | jeden proxy účastník, kamarád člena týmu (možné zkreslení ve prospěch aplikace); lokální instance; B2/B3 jen jako parafráze, ne doslovně; časy = čas přijetí diktátu, ne přesné časy akcí; výroky účastníka během úloh kromě „hotovo“ nezaznamenány; nic o kapacitě, souběhu ani dlouhodobém používání |

**Další sezení metodou A, 2026-12-07 večer (P4, P5), stejný protokol:**

Dva další účastníci mimo tým po sobě, osobně u notebooku Adama Vrány (Linux), commit `d23d625`
(kód `v4.2.4`; `v4.2.5` z PR #122 byla mergnuta ve 22:41 během sezení P4, běžící instance ji
nenačetla a testována **nebyla**). Před každým účastníkem čistá DB (`docker compose down -v`), seed
a `c12_kit.py prepare` (P5 účet `ucastnik1`, P4 `ucastnik2`), D = 2026-12-09. Facilitátor Adam
Vrána průběžně psal průběh do Claude Code, který ho zapisoval; výroky jsou doslova tak, jak je
facilitátor předal. Readback beze změn (jen záhlaví s commitem a označením účastníka):
`docs/logs/c12-readback-2026-12-07-p4-p5.txt`; výstup `prepare`: `docs/logs/c12-prepare-2026-12-07-p4-p5.txt`;
surový zápis: `docs/logs/c12-session-notes-2026-12-07-p4-p5.md`.

*Označení účastníků:* P1–P3 sezení 2026-12-06 a P1 sezení metodou A 2026-12-07 jsou různí lidé
(sada čísluje účty v každém sezení znovu); P5 je P1 z 2026-12-06.

*Odchylky* (známé před sezením, zapsané po něm): (1) **P5 aplikaci znal**: je to P1 ze sezení
2026-12-06, takže nesplňuje „dosud nezná vaši aplikaci“; proto přibyl P4. (2) Úlohu A2 dostal P5
ústně („zrušit rezervaci“), kartu nedočetl. (3) Otázky B2/B3 položil facilitátor P4 hovorově
(„Co bys musel vidět, abys kámošům napsal, že se hraje?“), se stejným významem.

| Položka | P4 (aplikaci dosud neviděl) | P5 (= P1 z 2026-12-06, aplikaci znal) |
|---|---|---|
| Účastník a role | student jiného týmu, proxy hráče, ústní souhlas | student jiného týmu, proxy hráče, ústní souhlas |
| A1: průběh, pomoc, čas | bez chyby a bez pomoci; start i „hotovo“ 22:37 (< 1 min); během úlohy si sám otevřel menu „⋯“ (More actions), protože čekal, že tam akce budou | bez chyby a bez pomoci; start i „hotovo“ 22:27 (< 1 min) |
| A1: co si myslí (doslova) | „jo mám to rezervovaný, vidím to v přehledu, všechno je v pořádku, nikdo mi ji nemůže sebrat, maximálně já ji můžu zrušit atd., vidím to krásně přehledně v … nabídce“ | „beru to jako hotové, určitě mám potvrzený termín … Tennis Court 1 rezervován – stav potvrzeno, 18–19, 1 h, 450 Kč“ |
| A1: readback | `65171bb5…` Tennis Court 1, 2026-12-09 18:00–19:00, **`CONFIRMED`**, CREATED → CONFIRMED (22:44, 7 min po A1) → **úspěch**, shoda | `99be3b61…` Tennis Court 1, 2026-12-09 18:00–19:00, **`CONFIRMED`**, CREATED → CONFIRMED (22:34, 7 min po A1) → **úspěch**, shoda |
| A2: průběh, pomoc, čas | „⋯“ → Cancel během několika sekund, 22:40, bez pomoci | zeptal se „mám zrušit tu aktuální, nebo tu druhou na volejbal?“ a sám zvolil volejbal (facilitátor neodpověděl); „zrušeno!“ 22:29 |
| A2: co si myslí (doslova) | „je to zrušené, už to v přehledu nevidím“ | „určitě je rezervace zrušená a mám jen rezervaci na tenisový kurt, který jde krásně vidět jak v přehledu, tak i v samotném kalendáři“ |
| A2: readback | `f8a4f21a…` **`CANCELLED`**, CREATED → CONFIRMED → CANCELLED, `busy: []` → **úspěch**, shoda | `75af02fb…` **`CANCELLED`**, CREATED → CONFIRMED → CANCELLED, `busy: []` → **úspěch**, shoda |
| B2 (doslova) | „musím vidět potvrzenou rezervaci v přehledu“ | „Rezervaci se zeleným štítkem CONFIRMED u správného kurtu, dne a času, třeba v přehledu nebo v detailu, kde je v historii ‚Confirmed‘. Žlutý HELD s odpočtem nestačí, to je jen pětiminutová blokace a sama propadne. Platba není podmínkou: CONFIRMED platí i bez zaplacení.“ |
| B3 (doslova) | „čekal bych, že to bude čekat na schválení“ | „Po potvrzení by rezervace neměla být CONFIRMED, ale ve stavu čeká na schválení (AWAITING APPROVAL), s termínem, do kdy správce rozhodne. Pak bych čekal notifikaci, jestli to schválil, nebo zamítl. Hrát můžu až po schválení, kdy se stav změní na CONFIRMED.“ (slovník odpovídá znalosti aplikace, odchylka 1; jako důkaz objevitelnosti se nepočítá) |

Poznámka k záznamu: při prvním předání výroku P4 po A1 přišel text téměř shodný s B2 od P5; nebyl
zapsán, otázka byla položena znovu a výše je odpověď P4.

**Zjištění (P4, P5):** ve 4 ze 4 úloh se přesvědčení účastníka shoduje s readbackem; hold zaměněný
za rezervaci se nevyskytl. P4, který aplikaci neviděl, našel zrušení bez slepé cesty, protože menu
„⋯“ prozkoumal už během A1 — slepá cesta P1 (I-7) se tedy neopakovala, ale nevyvrací ji: P4 objevil
akci zvědavostí, ne z bočního panelu. B2/B3 u P4 odpovídají návrhu (potvrzená rezervace v přehledu;
stav „čeká na schválení“ = `PENDING_APPROVAL`). Formulace karty A2 při dvou rezervacích vyvolala u P5
dotaz, kterou zrušit. P4 označil formulaci otázek B2/B3 za strojovou (připomínka k protokolu).
Oba aplikaci chválili (názor, ne důkaz). **Rozhodnutí:** beze změny; I-7 zůstává UX nálezem.
**Omezení:** oba studenti stejného předmětu a známí facilitátora; P5 aplikaci znal; časy na minuty
od facilitátora.

**Po sezení se aplikace změnila** (C12 „Hotovo“: identifikovat testovanou verzi a co zůstává
neověřeno). Testováno bylo `d23d625` (kód `v4.2.4`); odevzdává se `v4.2.7` (chování shodné s `v4.2.6`; po `v4.2.6` přibyly jen docstringy a testy). *(Oprava 2026-12-08: původně zde stálo „odevzdává se `v4.2.6`“, napsáno před vydáním `v4.2.7`.)* `v4.2.5` změnila
`BookCourtPage.tsx` (kontrola `?start=`), `confirm-dialog.tsx` (dialog zrušení), `auth-context.tsx`,
`protected-route.tsx` a stránky přihlášení, tedy obrazovky úloh A1/A2. Tým úlohy A1/A2 na `v4.2.5`
prošel sám (kontrola, ne validace): obě prošly, ale po potvrzení se objevila zavádějící hláška
„That time is no longer available“, opravená ve `v4.2.6` a znovu prošlá v prohlížeči (evidence
§ „Follow-up 2026-12-08“, `docs/logs/teamcheck-a1a2-v4.2.5-2026-12-07.txt`). **Neověřeno
uživatelem:** A1/A2 na `v4.2.5`/`v4.2.6`. *(Doplněno 2026-12-08: A1/A2 na `v4.2.6` ověřeno s P6, níže.)*

**Sezení metodou A na `v4.2.6`, 2026-12-08 (P6), stejný protokol:**

Účastník **P6**: žák 7. třídy základní školy, mimo tým, Courtly předtím **neviděl**; proxy hráče
(netechnický uživatel). Nezletilý: ústní souhlas účastníka samotného; ústní souhlas zákonného zástupce oznámil facilitátor (Adam Vrána) 2026-12-08, písemný záznam neexistuje, nic identifikujícího se nezapisuje. Osobně
u notebooku Adama Vrány (Linux), anonymní okno, commit `4025479` = kód **`v4.2.6`**, tedy
odevzdávaná verze (tag `final-submission` v době sezení). Čistá DB, seed, `c12_kit.py prepare 6`,
D = 2026-12-10. Facilitátor Adam Vrána psal průběh do Claude Code. Výstupy beze změn:
`docs/logs/c12-prepare-2026-12-08-p6.txt`, `docs/logs/c12-readback-2026-12-08-p6.txt`; surový zápis
`docs/logs/c12-session-notes-2026-12-08-p6.md`. Odchylky od protokolu: žádné v úlohách; tři výroky
o stavu jsou parafráze facilitátora, ne doslova (označeno).

| Položka | P6 |
|---|---|
| A1: průběh, pomoc, čas | Karta přečtená samostatně; „Reserve slot“ → „Confirm booking“; bez pomoci, bez chyby; 00:36–00:37 (~20 s) |
| A1: co si myslí | *parafráze:* rezervace je hotová, platí jen pro něj, nikdo mu ji nemůže sebrat |
| A1: readback | `1f377053…` Tennis Court 1, 2026-12-10 18:00–19:00, **`CONFIRMED`**, CREATED → CONFIRMED (00:43, 6 min po A1) → **úspěch**, shoda |
| A2: průběh, pomoc, čas | hned „⋯“ (More actions) → Cancel; „zrušeno“; bez pomoci; 00:40 |
| A2: co si myslí (doslova) | „teď jsem zrušil rezervaci, už není v mém přehledu, tudíž někdo jiný si ji bude moct rezervovat, klidně i já, ale teď je v tom daném čase ten daný kurt volný“ |
| A2: readback | `7dec06eb…` Volleyball Court 20:00–21:00, **`CANCELLED`**, CREATED → CONFIRMED → CANCELLED; dostupnost 2026-12-10 `busy: []` → **úspěch**, shoda (včetně jeho tvrzení, že je termín volný) |
| B2, B3 | *parafráze:* B2 musí vidět potvrzenou rezervaci v přehledu; B3 čekal by schválení správcem nebo adminem a v přehledu stav jako „waiting / čeká na potvrzení / approving“ (odpovídá `PENDING_APPROVAL`, štítek „Awaiting approval“) |
| Zjištění | **Podporuje** tvrzení `SUBMISSION.md` §3 na odevzdávané verzi: člověk, který aplikaci neviděl a není z IT, zajistil kurt a zrušil rezervaci bez pomoci a jeho přesvědčení se v obou úlohách shoduje s uloženým stavem; hledaný neúspěch A1 nenastal. Slepá cesta P1 u zrušení (I-7) se u P6 neobjevila. Očekávání u schvalování (B3) odpovídá návrhu. Názor: aplikace se mu líbí (ne důkaz) |
| Rozhodnutí | **Ponechat** Create/Confirm/Cancel beze změny; I-7 zůstává UX nálezem (1 ze 3 nových uživatelů: P1, P4, P6; později i P7) |
| Omezení | doplňkový účastník (hlavní doklad C12 jsou P1, P4, P5; *po sezení s P7 2026-12-08: P1, P4, P5 a P7*; P5 aplikaci znal, takže u něj se počítá jen shoda přesvědčení s uloženým stavem, ne objevitelnost — o tu se opírají P1, P4 a P7): jeden účastník na `v4.2.6`, dítě, ne typický zákazník sportoviště, souhlas zákonného zástupce jen ústní, oznámený facilitátorem (bez písemného záznamu); známý facilitátora; tři výroky jen v parafrázi; časy na minuty; schvalovací cesta (Tennis Court 2) neprobírána |

**Sezení metodou A na `v4.2.6`, 2026-12-08 (P7), stejný protokol:**

Účastník **P7**: vysokoškolský student jiného oboru, mimo tým, předmět SWI nemá; s facilitátorem
se předtím **neznali** (oslovený spolužák, viděli se poprvé), Courtly předtím **neviděl**. Jediný
účastník C12, který není známý žádného člena týmu. Ústní souhlas se zápisem, anonymně; nic
identifikujícího se nezapisuje. Osobně u notebooku Adama Vrány (Linux), anonymní okno, commit
`9d45f82` = kód **`v4.2.6`** (odevzdávaná verze). Čistá DB, seed, `c12_kit.py prepare 7`,
D = 2026-12-10. Facilitátor Adam Vrána psal průběh do Claude Code. Výstupy beze změn:
`docs/logs/c12-prepare-2026-12-08-p7.txt`, `docs/logs/c12-readback-2026-12-08-p7.txt`; surový zápis
`docs/logs/c12-session-notes-2026-12-08-p7.md`. Odchylky od protokolu: žádné v úlohách; výroky
o stavu jsou parafráze facilitátora (kromě „zrušeno“).

| Položka | P7 |
|---|---|
| A1: průběh, pomoc, čas | Karta přečtená samostatně; „Reserve slot“ → „Confirm booking“; bez pomoci, bez chyby; 09:47 (asi 17 s) |
| A1: co si myslí | *parafráze:* má kurt rezervovaný |
| A1: readback | `0ed537ca…` Tennis Court 1, 2026-12-10 18:00–19:00, **`CONFIRMED`**, CREATED → CONFIRMED (09:54, 7 min po A1) → **úspěch**, shoda |
| A2: průběh, pomoc, čas | hned „⋯“ (More actions) → Cancel; „zrušeno“; bez pomoci; 09:50 |
| A2: co si myslí | *parafráze:* rezervace je zrušená a kurt je volný |
| A2: readback | `2c65b79f…` Volleyball Court 20:00–21:00, **`CANCELLED`**, CREATED → CONFIRMED → CANCELLED; dostupnost 2026-12-10 `busy: []` → **úspěch**, shoda (včetně tvrzení, že je kurt volný) |
| B2, B3 | *parafráze:* B2 musí vidět potvrzenou rezervaci; B3 čekal by stav „čeká na schválení“ (odpovídá `PENDING_APPROVAL`, štítek „Awaiting approval“) |
| Zjištění | **Podporuje** tvrzení `SUBMISSION.md` §3 na odevzdávané verzi i u člověka, který není známý týmu: zajistil kurt a zrušil rezervaci bez pomoci a jeho přesvědčení se v obou úlohách shoduje s uloženým stavem; hledaný neúspěch A1 nenastal. Slepá cesta P1 u zrušení (I-7) se neobjevila |
| Rozhodnutí | **Ponechat** Create/Confirm/Cancel beze změny; I-7 zůstává UX nálezem (1 ze 4 nových uživatelů: P1, P4, P6, P7) |
| Omezení | jeden cizí účastník; student VŠ, ne typický zákazník sportoviště; výroky jen v parafrázi; časy na minuty; schvalovací cesta (Tennis Court 2) neprobírána |

*(Oprava 2026-12-08, záznamy výše beze změny:)* (1) **Odchylka u readbacku A2:** protokol žádá
readback až po 6 minutách od konce úlohy, readback A2 ale proběhl stejným dotazem jako A1, tedy
3–5 min po konci A2 (P1 21:54 → 21:57, P5 22:29 → 22:34, P4 22:40 → 22:44, P6 00:40 → 00:43,
P7 09:50 → 09:54). Výsledek to nemění: pravidlo má odhalit vypršelý hold v A1 (readbacky A1 jsou
všechny ≥ 6 min po A1) a cílový stav A2 `CANCELLED` je konečný. (2) **Verze pro P6/P7** (`v4.2.6`,
commity `4025479` a `9d45f82`, `git diff v4.2.6 <commit> -- backend/src frontend/src` je prázdný)
byla určena při sezení a zapsána až po něm, ne jako „Úprava … zapsaná před sezením“ jako dřívější
změny verze; kroky ani kritéria úspěchu se nezměnily. „Odevzdávaná verze“ u P6/P7 platila v době
sezení; odevzdává se `v4.2.7`, chováním shodná s `v4.2.6` (po ní jen docstringy a testy).

### Provedené sezení 2026-12-06 — průzkumné, **odchylka od protokolu** (zapsáno 2026-12-07)

Zdroj: dva nezávislé zápisy z hovoru (Adam Vrána, Adam Mikoláš), shodné. Zapsáno tak, jak je
tým předal; nic nepřidáno. Tabulka „Záznam“ výše (metoda A, úlohy A1/A2) tímto **není**
vyplněná: plánované sezení metodou A zatím neproběhlo. *(Doplněno 2026-12-07: sezení metodou A
s readbackem proběhlo 2026-12-07 s jiným účastníkem, tabulka „Záznam“ výše je vyplněná; bod (2)
rozhodnutí níže je tím splněný, bod (1) ne: readback z instance P1 neproběhl.)*

| Položka (C12 §3) | Hodnota |
|---|---|
| Metoda a otázka | Plánována metoda A (`§ C12` výše). Provedeno bylo **volné průzkumné použití ve více rolích**, nejblíž metodě D bez připraveného příběhu. Otázka zůstává stejná: dosáhne člověk mimo tým zamýšleného cíle (rezervace, potvrzení, zrušení) bez pomoci? **Odchylka nebyla zapsána před provedením**, jak C12 §2 žádá; zapisuje se zde, dodatečně |
| Provedení | 2026-12-06 23:00 – 2026-12-07 cca 01:10, hlasový hovor na Discordu se sdílením obrazovek. Verze: `main` v době hovoru = `a6422f5` (kód `v4.2.3`; opravy `v4.2.4` přibyly až po začátku sezení, testovány nebyly). Lokální instance u P1, Windows 11, Docker + PostgreSQL 16. Účastníci mimo tým: **P1** a **P2** v roli zákazníka (hráče), **P3** v roli správce sportoviště; všichni studenti jiných týmů, tedy proxy uživatelů. Z týmu Josef Glogar v roli administrátora, Marek Tyl dohled nad sdílenými obrazovkami, Adam Vrána a Adam Mikoláš zápis. Souhlas účastníků ústně |
| Výsledky | **P1 sám stáhl repozitář a rozběhl aplikaci podle README** (DB v Dockeru, seed, backend, frontend), bez pomoci a bez chyby. P1 a P2 se zaregistrovali, prošli kurty (detail, ceník, otevírací doba) a vytvořili dohromady přes 10 rezervací (hold → potvrzení); rezervace kurtu se schválením čekala ve stavu „čeká na schválení“, dokud ji P3 neschválil, a zákazník změnu viděl; několik rezervací zrušili přes „More actions → Cancel“. Dále týmy a týmový chat, přímé zprávy, chat k rezervaci, hodnocení kurtů, sdílení hry a připojení druhého hráče, notifikace. P3 schvaloval žádosti a procházel rezervace svých kurtů; admin vytvořil kurt a ověřil, že je u zákazníka vidět a jde rezervovat. Zápisy uvádějí u každého úkonu „OK“, žádnou chybu a žádnou pomoc. P1 na závěr: náš projekt je podle něj „brutální“ (názor, ne důkaz). **Readback uloženého stavu: NOT RUN** — stav je doložen jen tím, co účastníci viděli na obrazovce. Časy jednotlivých úkonů, zaváhání a doslovné výroky účastníků o stavu zápis nezachytil. „Testovací e-maily“ ze zápisu: Courtly e-maily neposílá (žádný kód pro odeslání v `backend/src`); P1 zkoušel vlastní dočasný mail sender na svém serveru, mimo produkt, proto se nezapočítává |
| Zjištění | **Podporuje:** že README stačí člověku mimo tým k samostatnému spuštění na Windows 11 (dosud doloženo jen běhy autorů); že hlavní cesty hráče (Create → Confirm, Cancel) a schvalovací cesta (Confirm na kurtu se schválením → Approve správcem) jsou pro proxy uživatele zvládnutelné bez pomoci, tak jak je viděli na obrazovce. **Nepodporuje ani nevyvrací:** že uložený stav odpovídá tomu, co účastníci viděli (bez readbacku C12 §2 tvrzení o dokončení nepřijímá); jak dlouho úlohy trvaly a kde lidé váhali. Žádný pozorovaný nesoulad |
| Rozhodnutí | Produkt neměnit kvůli tomuto sezení (nic nezjištěno). **Dál ověřit:** (1) readback uloženého stavu z instance P1, pokud ještě existuje (stavy rezervací a jejich historie); (2) plánované krátké sezení metodou A (úlohy A1/A2 s readbackem, `docs/c12/README.md`), ideálně s člověkem, který aplikaci ještě neviděl, na `v4.2.4` |
| Omezení | Volný průběh místo připravených úloh; na dálku přes sdílené obrazovky; bez readbacku; zápis hrubý (bez časů, zaváhání a doslovných výroků); účastníci jsou známí člena týmu, možné zkreslení ve prospěch aplikace; kód `v4.2.3`, ne `v4.2.4`; jedna lokální instance, nic o kapacitě, souběhu mezi stroji ani dlouhodobém používání |

### Pilotní běh protokolu s AI agentem (2026-12-05) — **není to C12**

**Účel:** ověřit před sezením s člověkem, že příprava dat, karta A a readback fungují,
a najít místa, kde se úlohy mohou zaseknout. Agent **není** účastník podle
`docs/course/C12.md` (tam je potřeba člověk mimo tým) a výsledky se do C12 nezapočítávají.

| Položka | Hodnota |
|---|---|
| Datum, verze | 2026-12-05 13:19 (Europe/Prague), `main` `d1823b4` = `v4.2.0` + R-07 (DB constraint, chování úloh A1/A2 beze změny) |
| Prostředí | Windows 11, PostgreSQL 16 v Dockeru na portu 55432, API `fastapi run` :8000, frontend `npm run dev` :5173; čerstvý `down -v` + seed; `docs/c12/c12_kit.py prepare 1` |
| „Účastník“ | Claude subagent jen s prohlížečem (výpis textu a prvků stránky, klik, psaní); bez přístupu ke kódu a repozitáři; dostal jen kartu A (D = po 7. 12. 2026) |
| A1: průběh | Book a court → Tennis Court 1 → MON 7 → 18:00 (1 h) → „Reserve slot“ → dialog „SLOT HELD FOR YOU … HOLD EXPIRES IN 4:59“ → „Confirm booking“ → „Reservation confirmed“. 7 akcí, bez pomoci. Zaváhání: cena 350 Kč/h na kartě kurtu vs. „PRICE 450 Kč“; „Reserve slot“ zní jako hotová rezervace; „ON HOLD“ u 17:30, 18:00 i 18:30 |
| A1: přesvědčení | „Mám to rezervované a potvrzené … v pondělí v 18 se hraje.“ (podle štítku CONFIRMED, hlášky a notifikace); pochybnost: položka „Pay 300 Kč“ v menu |
| A1: readback | `aed97a33…` Tennis Court 1, 2026-12-07 18:00–19:00, **CONFIRMED**; historie CREATED → CONFIRMED |
| A2: průběh | More actions → Cancel → dialog „CANCEL THIS RESERVATION? … released to other players immediately“ → „Yes, cancel it“ → „Reservation cancelled“. 5 akcí, bez pomoci. Zaváhání: tlačítko „Cancel“ v dialogu o zrušení je dvojznačné |
| A2: přesvědčení | „Volejbal je zrušený, kurt už mi neblokuje.“ |
| A2: readback | `8eecd28f…` Volleyball Court 20:00–21:00 **CANCELLED**; historie CREATED → CONFIRMED → CANCELLED; availability 2026-12-07 `busy: []` |
| B2, B3 (agent) | B2: chce vidět „CONFIRMED“ s kurtem, dnem, časem a vědět, zda se musí platit předem. B3: čekal by odlišený stav „čeká na schválení“, kdo a dokdy rozhodne, a notifikaci o výsledku |

**Co pilot ukázal o protokolu:** příprava dat (`c12_kit.py prepare`), karta A a readback
(`c12_kit.py readback`) fungují; úlohy jsou proveditelné bez nápovědy; přesvědčení i
readback se dají zapsat tak, jak protokol chce. Protokol pro C12 se **nemění**.

**UX pozorování, na která se u člověka zaměřit (nejsou to zjištění C12):**
1. Cena: karta kurtu ukazuje základní sazbu 350 Kč/h, rezervace v 18:00 stojí 450 Kč (večerní sazba z ceníku kurtu, ADR-009). Cena je správná, chybí vysvětlení sazby.
2. Hold vs. potvrzení: „Reserve slot“ vytvoří jen 5minutový hold (BR-06); přes „Confirm later“/„Close“ lze odejít s dojmem hotové rezervace. To je přesně neúspěch, který A1 hledá.
3. Mřížka ukazuje „ON HOLD“ u sousedních půlhodin (17:30, 18:30): nejasné, zda je blokováno víc.
4. Dialog zrušení: „Cancel“ (= nerušit) vedle „Yes, cancel it“.
5. „Pay 300 Kč“ u potvrzené rezervace: nejasné, zda je platba podmínkou platnosti (podle spec není, ADR-010).

**Omezení:** AI agent čte DOM, ne obrazovku; nemá lidské návyky ani časový tlak; čas a počet
akcí nejsou srovnatelné s člověkem. Pilot nic nedokazuje o použitelnosti pro hráče.
