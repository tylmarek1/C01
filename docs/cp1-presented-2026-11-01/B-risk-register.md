## Registr rizik — C07/C08

### R-01
- **Popis rizika:** API endpointy (např. Approve) nekontrolují výchozí stav a spoléhají jen na plošné Lifecycle guardy → při přidání nových operací nebo úpravě stavů se může stát, že guard propustí nevalidní požadavek → dojde k porušení byznys pravidel (např. falešná schválení rezervace) a k nekonzistenci dat.
- **Kategorie:** Technical / Quality
- **Počáteční riziko (L/I/priorita/důvod):** L=2, I=3 → HIGH (6). Kód aktuálně obsahuje logickou díru (Nález F1) a guardy v lifecycle.py nejsou stavěné na to, aby plně suplovaly chybějící validaci v API vrstvě.
- **Strategie ošetření a zdůvodnění:** MITIGATE – Riziko nelze zcela eliminovat (kód se bude měnit), ale lze výrazně snížit pravděpodobnost chyby doplněním explicitní validace co nejblíže uživatelskému vstupu.
- **Opatření, vlastník, termín:** Přidat explicitní validaci výchozího stavu (PENDING_APPROVAL) přímo do funkce approve_reservation() v API. Vlastník: Adam Vrána. Termín: Před CP2.
- **Důkaz účinnosti a stav ověření:** Pull Request s opravou API a nový test rozšiřující baseline VE-05.3 o scénář běžného kurtu (assert 409 Conflict). Stav: Čeká na implementaci.
- **Očekávané reziduální riziko:** L=1, I=3 → MEDIUM (3)
- **Skutečné reziduální riziko / NOT VERIFIED:** NOT VERIFIED
- **Přijetí reziduálního rizika, vlastník, zdůvodnění:** Přijme Team Lead, důvodem je že stavy se můžou měnit, pokusí se ale mitigovat možné dopady.
- **Monitoring, trigger, contingency, další review:** Indikátor / Trigger: Jakákoliv budoucí úprava tabulky povolených přechodů v lifecycle.py nebo přidání nového endpointu měnícího stav.; ; Contingency (Záložní plán): Pokud by validace v API selhávala, vynutíme kontrolu flagu approval_decision=True natvrdo přímo ve stavové mašině pro každý přechod.

### R-02
- **Popis rizika:** Testy spoléhají na fixní UTC posun vzhledem k letnímu času → po přechodu na zimní čas začne test selhávat kvůli odlišnému lokálnímu času kurtu → zablokování CI/CD buildů a falešný poplach při ověřování funkčnosti produktu před CP2.
- **Kategorie:** Verification & Testing
- **Počáteční riziko (L/I/priorita/důvod):** L=3, I=2 → HIGH (6). Událost může reálně nastat, testy prokazatelně padají.
- **Strategie ošetření a zdůvodnění:** MITIGATE – Odstranit závislost testu na statickém offsetu, aby test nezávisel na ročním období.
- **Opatření, vlastník, termín:** Úprava testu test_create_reservation_uses_venue_local_time_not_utc tak, aby UTC čas odvozoval dynamicky z lokálního času 07:00 Europe/Prague pro daný testovaný den. Vlastník: Marek Tyl. Termín: Před CP2.
- **Důkaz účinnosti a stav ověření:** Úspěšný běh celé testovací sady (487/487 passed) v zimním čase. Stav: Čeká na implementaci.
- **Očekávané reziduální riziko:** L=1, I=2 → LOW (2)
- **Skutečné reziduální riziko / NOT VERIFIED:** NOT VERIFIED
- **Přijetí reziduálního rizika, vlastník, zdůvodnění:** Přijme Marek Tyl, důvodem je, že tím zcela odstraníme křehkost časových testů.
- **Monitoring, trigger, contingency, další review:** Indikátor / Trigger: Selhání testu v zimním období.; ; Contingency (Záložní plán): Dočasné zakomentování nebo úprava testu na pevné zimní datum před odevzdáním.; ; Další review: Při každém přechodu mezi letním a zimním časem dokud se neopraví.

### R-03
- **Popis rizika:** Architektura připouští teoretické rozpojení přechodu do PENDING_APPROVAL a nastavení deadlinu do dvou kroků → pokud by budoucí vývojář volal transition() přímo namísto submit_for_approval(), vznikla by žádost bez expiračního času → kurt by zůstal zablokovaný natrvalo (porušení BR-12).
- **Kategorie:** Technical / Quality
- **Počáteční riziko (L/I/priorita/důvod):** L=1, I=3 → LOW (3). Hodnotitelé ověřili, že v současné baseline tato cesta neexistuje (riziko je pouze designové/budoucí a tým ho sám transparentně přiznal v dokumentaci).
- **Strategie ošetření a zdůvodnění:** ACCEPT – V hodnocené verzi kód neobsahuje žádnou nechráněnou cestu a architektonické testy přímé volání hlídají. Riziko je plně pod kontrolou.
- **Opatření, vlastník, termín:** Žádné aktivní dodatečné opatření není nutné (kód již prochází přes submit_for_approval()). Vlastník: Josef Glogar. Termín: N/A.
- **Důkaz účinnosti a stav ověření:** Prošlo architektonickým skenem v test_architecture.py a testy DD-T8. Stav: Verified v baseline.
- **Očekávané reziduální riziko:** L=1, I=3 → LOW (3)
- **Skutečné reziduální riziko / NOT VERIFIED:** L=1, I=3 → LOW (3)
- **Přijetí reziduálního rizika, vlastník, zdůvodnění:** Přijato týmem; riziko je akceptováno s vědomím, že stávající architektonické testy preventivně brání zneužití přímého volání.
- **Monitoring, trigger, contingency, další review:** Indikátor / Trigger: Selhání architektonických testů při pokusu obcházet submit_for_approval().; ; Contingency (Záložní plán): Přidání vynuceného databázového constraintu nebo validace přímo do lifecycle.py pro status PENDING_APPROVAL.; ; Další review: Při code review refaktoringu stavového automatu.

### R-04
- **Popis rizika:** Pozadí (worker) vybírá zprávy k odeslání dávkově pomocí SELECT … FOR UPDATE SKIP LOCKED → při spuštění vícero instancí workeru současně nebo při vysokém zatížení databáze může dojít k prodlevám ve frontě nebo přehlédnutí zpráv → notifikace o rezervacích se uživatelům doručí se zpožděním nebo vůbec.
- **Kategorie:** Concurrency & Background Processing
- **Počáteční riziko (L/I/priorita/důvod):** L=2, I=2 → MEDIUM (4). Mechanismus SKIP LOCKED je robustní, ale spoléhá na správné nastavení transakčních izolací a běh na reálném PostgreSQL.
- **Strategie ošetření a zdůvodnění:** MITIGATE – Ošetřit běh workeru tak, aby byl bezpečný a deterministický, což je již částečně podchyceno v ADR-005.
- **Opatření, vlastník, termín:** Pravidelně monitorovat logy worker.py a ověřit chování dispatcher loop při souběžném spuštění. Vlastník: Adam Mikoláš. Termín: Před CP2.
- **Důkaz účinnosti a stav ověření:** Implementovaný mechanismus FOR UPDATE SKIP LOCKED v push_delivery.py a testy prokazující zpracování outboxu. Stav: Implementováno, probíhá ověření.
- **Očekávané reziduální riziko:** L=1, I=2 → LOW (2)
- **Skutečné reziduální riziko / NOT VERIFIED:** NOT VERIFIED
- **Přijetí reziduálního rizika, vlastník, zdůvodnění:** Přijato týmem; zvolená architektura s transakčním outboxem a SKIP LOCKED je průmyslový standard pro řešení tohoto typu konkurence.
- **Monitoring, trigger, contingency, další review:** Indikátor / Trigger: Hromadné hromadění záznamů ve stavu PENDING v tabulce PushDelivery.; ; Contingency (Záložní plán): Ruční restart background workera, případně dočasné navýšení frekvence dispatch loop.; ; Další review: Při zátěžovém testu notifikací.
