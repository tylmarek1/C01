"""C12 validation kit: prepares one participant's starting state and reads the
persisted state back afterwards (docs/validation-plan.md § Příloha, § "C12").

Standard library only. Run it from the repository root while the API runs on
localhost:8000 (README § "Run") after a fresh `docker compose down -v`, `up`
and `python -m reservations.seed`:

    uv run --project backend python docs/c12/c12_kit.py prepare 1 --password <karta>
    uv run --project backend python docs/c12/c12_kit.py readback 1 --password <karta>

`prepare` registers `ucastnik<N>@courtly.app`, checks that Tennis Court 1 is
free on D 18:00-19:00 (task A1) and creates + confirms the participant's
Volleyball Court booking D 20:00-21:00 (task A2). D = today + 2 days, local
time Europe/Prague. Both commands print what they found; `readback` takes the
state from PostgreSQL (`docker compose exec db psql`), not from the UI.
Set POSTGRES_SERVICE / API if yours differ. Run it through `uv run --project
backend`: it needs `tzdata` from the backend environment (missing on Windows).
"""

import argparse
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

API = os.environ.get("API", "http://localhost:8000")
PRAGUE = ZoneInfo("Europe/Prague")


def day_d() -> date:
    return datetime.now(PRAGUE).date() + timedelta(days=2)


def at(d: date, hour: int) -> str:
    return datetime(d.year, d.month, d.day, hour, tzinfo=PRAGUE).isoformat()


def call(method: str, path: str, body=None, token: str | None = None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(API + path, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.status, json.loads(resp.read() or b"null")
    except urllib.error.HTTPError as err:
        return err.code, json.loads(err.read() or b"null")


def court_id(name: str) -> str:
    status, courts = call("GET", "/courts?limit=200")
    for court in courts:
        if court["name"] == name:
            return court["id"]
    sys.exit(f"court {name!r} not found (status {status}); was the seed run?")


def login(email: str, password: str) -> str:
    status, body = call("POST", "/auth/login", {"email": email, "password": password})
    if status != 200:
        sys.exit(f"login {email} failed: {status} {body}")
    return body["access_token"]


def prepare(n: int, password: str) -> None:
    d = day_d()
    email = f"ucastnik{n}@courtly.app"
    status, body = call(
        "POST", "/auth/register", {"name": f"Ucastnik {n}", "email": email, "password": password}
    )
    if status == 409:
        sys.exit(f"{email} already exists: reset the database first (protocol § 0 Reset)")
    if status != 201:
        sys.exit(f"register failed: {status} {body}")
    token = body["access_token"]

    tc1 = court_id("Tennis Court 1")
    status, avail = call("GET", f"/courts/{tc1}/availability?date={d.isoformat()}")
    print(f"D = {d} (Europe/Prague)")
    print(f"A1 start state: Tennis Court 1 availability on D -> HTTP {status}")
    print(json.dumps(avail, ensure_ascii=False)[:600])

    vc = court_id("Volleyball Court")
    status, res = call(
        "POST", "/reservations",
        {"court_id": vc, "start_time": at(d, 20), "end_time": at(d, 21)}, token,
    )
    if status != 201:
        sys.exit(f"A2 seed create failed: {status} {res}")
    status, res = call("POST", f"/reservations/{res['id']}/confirm", None, token)
    if status != 200 or res["status"] != "CONFIRMED":
        sys.exit(f"A2 seed confirm failed: {status} {res}")
    print(f"A2 seed reservation: {res['id']} Volleyball Court {res['start_time']} {res['status']}")
    print(f"Participant login: {email} / (password from the card)")


def readback(n: int, password: str) -> None:
    email = f"ucastnik{n}@courtly.app"
    sql = (
        "SELECT r.id, c.name AS court, "
        "to_char(r.start_time AT TIME ZONE 'Europe/Prague', 'YYYY-MM-DD HH24:MI') AS start_local, "
        "to_char(r.end_time AT TIME ZONE 'Europe/Prague', 'HH24:MI') AS end_local, "
        "r.status, r.hold_expires_at, r.approval_expires_at "
        "FROM reservations r JOIN courts c ON c.id = r.court_id "
        f"JOIN users u ON u.id = r.user_id WHERE u.email = '{email}' "
        "ORDER BY r.start_time;"
    )
    service = os.environ.get("POSTGRES_SERVICE", "db")
    print(f"-- psql readback for {email} at {datetime.now(PRAGUE):%Y-%m-%d %H:%M:%S}", flush=True)
    subprocess.run(
        ["docker", "compose", "exec", "-T", service, "psql", "-U", "reservations", "-c", sql],
        check=False,
    )
    token = login(email, password)
    status, mine = call("GET", "/reservations", None, token)
    for r in mine or []:
        _, history = call("GET", f"/reservations/{r['id']}/history", None, token)
        events = " -> ".join(e["event_type"] for e in history or [])
        print(f"history {r['id']} {r['court']['name']}: {events}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=["prepare", "readback"])
    parser.add_argument("n", type=int, help="participant number (P<N>)")
    parser.add_argument("--password", required=True)
    args = parser.parse_args()
    (prepare if args.command == "prepare" else readback)(args.n, args.password)


if __name__ == "__main__":
    main()
