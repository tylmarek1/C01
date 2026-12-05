"""AC-07 UI check (C08 CR-01 + CR-01a): the reservation card hides Cancel and
Reschedule for a CONFIRMED booking inside the 2 h cutoff, and offers both
outside it. Creates one throwaway player with two bookings through the API,
then reads the card menus in a headless browser.

usage: python ac07_check.py OUT_DIR
"""

import json
import sys
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

from playwright.sync_api import sync_playwright

API = "http://localhost:8000"
WEB = "http://localhost:5173"
out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)
log = []


def say(line: str) -> None:
    print(line)
    log.append(line)


def call(method, path, body=None, token=None):
    req = urllib.request.Request(API + path, method=method)
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    data = json.dumps(body).encode() if body is not None else None
    try:
        with urllib.request.urlopen(req, data) as r:
            return r.status, json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"null")


stamp = int(time.time())
email = f"ac07-{stamp}@courtly.app"
st, body = call("POST", "/auth/register", {"name": "AC07 check", "email": email, "password": "Ac07-check-pass"})
assert st in (200, 201), (st, body)
token = body["access_token"]
st, courts = call("GET", "/courts", None, token)
courts = courts if isinstance(courts, list) else courts.get("items", [])
candidates = [c for c in courts if not c.get("requires_approval") and c.get("active", True)]
court = candidates[0]

now = datetime.now(timezone.utc)


def book(first_start: datetime, label: str, limit=None):
    start = first_start
    for _ in range(12):
        if limit and start > limit:
            break
        st, res = call("POST", "/reservations", {
            "court_id": court["id"],
            "start_time": start.isoformat(),
            "end_time": (start + timedelta(hours=1)).isoformat(),
        }, token)
        if st in (200, 201):
            st2, res2 = call("POST", f"/reservations/{res['id']}/confirm", None, token)
            assert st2 == 200 and res2["status"] == "CONFIRMED", (st2, res2)
            mins = (start - datetime.now(timezone.utc)).total_seconds() / 60
            say(f"{label}: {res['id']} start {start.isoformat()} ({mins:.0f} min from now), CONFIRMED")
            return res["id"], start
        start += timedelta(minutes=30)
    raise SystemExit(f"no free slot for {label}: {st} {res}")


half = (now + timedelta(minutes=15)).replace(second=0, microsecond=0)
half = half.replace(minute=0 if half.minute < 30 else 30) + timedelta(minutes=30)
for court in candidates:
    try:
        inside_id, inside_start = book(half, "inside cutoff", limit=now + timedelta(minutes=110))
        break
    except SystemExit as e:
        print("busy on", court["name"], e)
say(f"court: {court['name']}")
outside_id, outside_start = book((now + timedelta(days=1)).replace(hour=16, minute=0, second=0, microsecond=0), "outside cutoff")
assert inside_start - datetime.now(timezone.utc) < timedelta(hours=2)

with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome", headless=True)
    page = browser.new_page(viewport={"width": 1400, "height": 1000}, locale="en-US")
    page.goto(WEB + "/")
    page.evaluate("t => { localStorage.setItem('courtly.token', t); localStorage.setItem('courtly.lang', 'en'); }", token)
    page.goto(WEB + "/app")
    page.wait_for_timeout(2500)
    cards = page.locator("article")
    say(f"/app shows {cards.count()} reservation card(s)")
    page.screenshot(path=str(out / "ac07-app.png"), full_page=True)
    for i in range(cards.count()):
        card = cards.nth(i)
        if card.get_by_role("button", name="More actions").count() == 0:
            say(f"card {i + 1}: no menu (summary card): {' '.join(card.inner_text().split())[:80]}")
            continue
        text = " ".join(card.inner_text().split())[:120]
        card.get_by_role("button", name="More actions").click()
        page.wait_for_timeout(500)
        items = [" ".join(t.split()) for t in page.get_by_role("menuitem").all_inner_texts()]
        page.screenshot(path=str(out / f"ac07-card-{i + 1}.png"))
        say(f"card {i + 1}: {text}")
        say(f"  menu: {items}")
        page.keyboard.press("Escape")
        page.wait_for_timeout(300)
    browser.close()

(out / "ac07-log.txt").write_text("\n".join(log) + "\n", encoding="utf-8")
