# PR #102 — zpětné code review (C09 krok 3)

**Recenzent:** Adam Vrána, 2026-12-08, tedy **až po merge a po release `v4.2.0`**. PR (autor Marek Tyl)
jsem 2026-11-30 sloučil po zeleném CI bez review. Tohle review to dohání; jako komentář v PR #100/#102
na GitHubu zatím zveřejněné není (text je zde; zveřejnit: `gh pr review 102 --comment --body-file
docs/logs/pr102-retrospective-review-2026-12-08.md`).
*Doplněno 2026-12-08: zveřejněno jako review v PR #102 (https://github.com/tylmarek1/C01/pull/102#pullrequestreview-6236047363), text beze změny.*

Prošel jsem zdrojový diff (`lifecycle.py`, `rules.py`, `api/reservations.py`, `db.py`, `main.py`,
`reservation-card.tsx`, `slots.ts`, lokalizace) proti BR-03 v0.4 a Change Card CR-01.

## V pořádku

- `check_cancellable(..., by_manager=...)`: hranice `now >= start - CANCEL_CUTOFF` → odmítnutí, tedy
  povoleno jen striktně před `start − 2 h`, přesně podle BR-03 bodu 4; výchozí hodnota je přísnější
  hráčské pravidlo. Lhůta se týká jen `CONFIRMED`, stažení holdu nebo žádosti ne (VE-04.12).
- `by_manager` počítá `manages_venue` (správce sportoviště nebo admin), stejně jako zbytek autorizace
  (BR-10).
- Frontend: `insideCancelCutoff` (`start - now <= 2 h`) je přesný doplněk backendové podmínky, takže UI
  neskryje zrušení, které by backend povolil, ani naopak; texty v obou jazycích.
- `connect_timeout` + handler `OperationalError` → 503 a jeden řádek `ERROR` bez hesla (nález C10,
  situace 3).

## Nálezy a co se s nimi stalo

1. **Reschedule lhůtu obchází:** `canReschedule` ani `reschedule_reservation` lhůtu nekontrolují;
   přesun 1 h před začátkem a pak zrušení obejde CR-01. *Opraveno později jako CR-01a ve `v4.2.3`.*
2. **Souběh Confirm/Approve ‖ Cancel uvnitř lhůty:** specifikace po v0.4 dál tvrdila „vždy
   `CANCELLED`“, ale s touto změnou může vyhrát `CONFIRMED` a hráčův Cancel dostane 409. Kód je
   v pořádku, nesedí specifikace. *Zapsáno jako CR-01b, VE-03.6b ve `v4.2.6`.*
3. **Konstanta 2 h je ve frontendu zkopírovaná** (`slots.ts` `CANCEL_CUTOFF_HOURS`): riziko driftu
   (pitfall #3). Backend zůstává jediným vynucením, drift by vedl jen ke špatnému zobrazení. Ponecháno.
4. **`REMINDER_LEAD` = 2 h = lhůta:** připomínka přijde, když už zrušit nejde. *Navazující I-10.*
5. **Hláška odkazuje na sportoviště bez kontaktu.** *Navazující I-11.*

**Závěr:** změna dělá, co Change Card požaduje. Nálezy 1 a 2 měly zachytit review a matice dopadů
před merge; proto je toto review vedeno jako zpětné a nenahrazuje review před implementací.
