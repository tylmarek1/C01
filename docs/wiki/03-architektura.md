# Architektura na jedné stránce

[← Domů](README.md)

Úplná architektura a všechna rozhodnutí jsou v
[`architecture-and-decisions.md`](../architecture-and-decisions.md), mapa modulů v
[`codebase-map.md`](../codebase-map.md). Tato stránka vysvětluje jen **proč** je systém postavený
tak, jak je, a odkazuje na diagramy, které už existují. Nové diagramy kvůli odevzdání
nevznikají.

## Tvar systému

- **Frontend:** React 19 SPA (`frontend/`) volá REST API s JWT tokenem (ADR-003).
- **Backend:** FastAPI (`backend/src/reservations/`). Tenké routery v `api/` jen parsují vstup a
  volají servisní moduly. Business logika je v `rules.py`, `booking_validation.py`, `lifecycle.py`,
  `approval_service.py` a dalších modulech.
- **Databáze:** PostgreSQL 16. Některá pravidla vynucuje sama, ne aplikace (viz níže). Schéma mění
  jen Alembic migrace (ADR-006).
- **Worker:** smyčka ve stejném procesu jako API. Vyřizuje vše, co závisí na čase: vypršení holdu
  a žádosti, připomínky, automatické dokončení nebo no-show po skončení slotu, vypršení nabídek
  z čekací listiny, vrácení plateb a odesílání push notifikací z outboxu.

Diagramy: kontext [G1](../architecture-and-decisions.md#g1-system-context), statický pohled
[G2](../architecture-and-decisions.md#g2-to-be-static-architecture), runtime a nasazení
[G4](../architecture-and-decisions.md#g4-runtime--deployment-mapping), stavový diagram
[spec §5.2](../specification.md#52-state-diagram--changed).

## Tři rozhodnutí, která drží invarianty

### 1. „Kurt nesmí být dvakrát obsazený“ vynucuje databáze (BR-02, ADR-001)

Kontrola v aplikaci (SELECT a pak INSERT) mezi souběžnými transakcemi závodí. Proto má tabulka
`reservations` exclusion constraint `no_overlapping_active_reservations` nad
`tstzrange(start_time, end_time, '[)')` pro všechny stavy, které kurt blokují. Engineering spike v C01 to ověřil: z 10 souběžných potvrzení stejného slotu prošlo 1.

- **Cena:** vazba na PostgreSQL (GiST, `btree_gist`). Testy proto běží proti skutečné databázi,
  ne proti SQLite nebo mocku.
- **Pojistka proti zastarání:** test selže, pokud se množina stavů v constraintu a v kódu
  (`ACTIVE_RESERVATION_STATUSES`) rozejdou.
- Zdroj: [ADR-001](../architecture-and-decisions.md#adr-001-enforce-no-overlapping-confirmed-reservations-with-a-postgresql-exclusion-constraint)
  včetně dodatku z C02, [BR-02](../specification.md#br-02--exclusive-resource-invariant--changed-blocking-set-1).

### 2. Stav rezervace mění jediná jednotka: Reservation Lifecycle (BR-09, C05)

Do `CONFIRMED` vede víc cest: Confirm, Approve, čekací listina a správce za hráče. Kdyby každá
cesta kontrolovala pravidla po svém, dřív nebo později by se rozešly (driver AD-4). Proto
`lifecycle.py` obsahuje tabulku povolených přechodů `ALLOWED_TRANSITIONS` (kopie BR-09), tabulku
podmínek `GUARDS` a jediný zapisovatel stavu `transition()`. Ten v jednom kroku změní stav,
upraví termíny, zapíše auditní událost a případně zařadí refundaci.

- **Cena:** volající musí před přechodem zamknout řádek (`FOR UPDATE`). Kód tento kontrakt zatím
  jen dodržuje, nevynucuje ho (riziko R-04, přijaté).
- **Pojistka:** [`test_architecture.py`](../../backend/tests/test_architecture.py) selže, pokud
  `status` změní cokoli jiného než Lifecycle. DD-T1 porovnává tabulku přechodů se specifikací, ne
  s kódem.
- Zdroj: [C05 Detailed Design](../architecture-and-decisions.md#c05-detailed-design),
  [G3 vlastnictví přechodů](../architecture-and-decisions.md#g3-transition-ownership-v02-statechart-52).

### 3. Push notifikace přes transakční outbox (ADR-005, C03)

AS-IS trace v C03 ukázal, že Confirm volal push službu synchronně uvnitř transakce a se zamčeným
řádkem: pomalá push služba tak blokovala rezervaci a notifikace mohla oznámit změnu, která se
nakonec necommitla. Teď `notify()` jen zapíše řádek do tabulky `push_deliveries` ve stejné
transakci a worker ho odešle po commitu (s opakováním a backoffem).

- **Cena:** push dorazí až o pár sekund později a doručení je „alespoň jednou“. Notifikace
  v aplikaci je okamžitá.
- **Pojistka:** `test_confirm_commits_before_any_push_is_attempted`; `pywebpush` smí importovat
  jen `push_delivery.py` (hlídá `test_architecture.py`).
- Zdroj: [ADR-005](../architecture-and-decisions.md#adr-005-deliver-web-push-through-a-transactional-outbox-drained-by-a-background-dispatcher),
  dvě alternativy a jejich porovnání: [C03 E1–E3](../architecture-and-decisions.md#e1-two-materially-different-alternatives).

### A k tomu: žádost má vždy termín (BR-12, riziko R-07)

Původně jen konvence. Od `v4.2.1` ji hlídá check constraint
`reservation_pending_approval_has_deadline` (migrace `0007`), takže žádost bez termínu
rozhodnutí databáze neuloží.

## Přehled ADR

| ADR | Rozhodnutí |
|---|---|
| [000](../architecture-and-decisions.md#adr-000-pythonfastapi-instead-of-the-javaspring-stack) | Python/FastAPI místo Java/Spring |
| [001](../architecture-and-decisions.md#adr-001-enforce-no-overlapping-confirmed-reservations-with-a-postgresql-exclusion-constraint) | Nepřekrývání rezervací vynucuje exclusion constraint v PostgreSQL |
| [002](../architecture-and-decisions.md#adr-002-split-the-repository-into-backend-and-frontend) | Repozitář rozdělený na `backend/` a `frontend/` |
| [003](../architecture-and-decisions.md#adr-003-stateless-jwt-bearer-auth-instead-of-server-side-sessions) | Bezstavové JWT místo serverových session |
| [004](../architecture-and-decisions.md#adr-004-in-process-websocket-registry-for-chat-not-a-message-broker) | Chat přes WebSocket registr v procesu, bez brokeru |
| [005](../architecture-and-decisions.md#adr-005-deliver-web-push-through-a-transactional-outbox-drained-by-a-background-dispatcher) | Web Push přes transakční outbox |
| [006](../architecture-and-decisions.md#adr-006-alembic-migrations-instead-of-create_all) | Alembic migrace místo `create_all` |
| [007](../architecture-and-decisions.md#adr-007-structured-logs-with-a-request-id-and-an-audit-log-written-by-a-flush-listener) | Strukturované logy s request id, audit log |
| [008](../architecture-and-decisions.md#adr-008-venues-own-courts-venue-managers-are-scoped-to-their-venues) | Areály vlastní kurty, správce vidí jen své areály |
| [009](../architecture-and-decisions.md#adr-009-opening-hours-and-court-rates-are-data-in-the-database) | Otevírací doba a ceny jsou data v databázi |
| [010](../architecture-and-decisions.md#adr-010-payments-behind-a-gateway-boundary-charged-between-two-commits-refunded-by-the-worker) | Platby za hranicí brány, refundace přes worker |

## Vědomá omezení architektury

- Jeden proces: worker, chat i rate limiting předpokládají jednu instanci (ADR-004, ADR-005, AD-1).
- `/health` nekontroluje databázi (C10, přijato, otevřený bod I-5).
- `SECRET_KEY` má nebezpečnou výchozí hodnotu pro lokální vývoj (ADR-003). Pro cokoli jiného než
  lokální běh se musí nastavit.
