"""C06: drive the running app over HTTP like a user (register, login, create, confirm, approve, cancel, availability)."""
import datetime as dt
import http.cookiejar
import json
import re
import urllib.error
import urllib.parse
import urllib.request

BASE = "http://127.0.0.1:8765"
TOMORROW = (dt.date.today() + dt.timedelta(days=2)).isoformat()
log = []


def out(msg):
    print(msg)
    log.append(msg)


class Client:
    def __init__(self):
        self.jar = http.cookiejar.CookieJar()
        self.op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar))

    def csrf(self):
        return next((c.value for c in self.jar if c.name == "csrftoken"), "")

    def get(self, path):
        try:
            r = self.op.open(BASE + path)
            return r.status, r.geturl(), r.read().decode()
        except urllib.error.HTTPError as e:
            return e.code, path, e.read().decode()

    def post(self, path, data, referer=None):
        body = urllib.parse.urlencode({**data, "csrfmiddlewaretoken": self.csrf()}).encode()
        req = urllib.request.Request(BASE + path, data=body, headers={"Referer": BASE + (referer or path)})
        try:
            r = self.op.open(req)
            return r.status, r.geturl(), r.read().decode()
        except urllib.error.HTTPError as e:
            return e.code, path, e.read().decode()


def text(html):
    html = re.sub(r"(?s)<(script|style)[^>]*>.*?</\1>", "", html)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).strip()


def messages(html):
    m = re.findall(r'class="[^"]*(?:alert|message|error|errorlist|success)[^"]*"[^>]*>(.*?)</', html, re.S)
    return [text(x) for x in m if text(x)]


def register(username, role):
    c = Client()
    c.get("/register/")
    c.post("/register/", {"username": username, "role": role,
                          "password1": "Very-long-pass-123", "password2": "Very-long-pass-123"})
    return c


def login(username, password):
    c = Client()
    c.get("/login/")
    c.post("/login/", {"username": username, "password": password})
    return c


def create(c, room, start, end, attendees=5, label=""):
    c.get("/reservations/new/")
    st, url, html = c.post("/reservations/new/", {"classroom": room, "starts_at": start,
                                                  "ends_at": end, "attendees": attendees})
    m = re.search(r"/reservations/(\d+)/", url)
    status = re.search(r"\b(DRAFT|PENDING|CONFIRMED|CANCELED)\b", text(html))
    if m:
        out(f"{label}: HTTP {st} → rezervace #{m.group(1)} vytvořena, stav={status.group(1) if status else '?'}")
        return int(m.group(1))
    out(f"{label}: HTTP {st} → NEVYTVOŘENO, hlášky={messages(html) or text(html)[:200]}")
    return None


def detail_status(c, rid):
    _, _, html = c.get(f"/reservations/{rid}/")
    s = re.search(r"\b(DRAFT|PENDING|CONFIRMED|CANCELED)\b", text(html))
    return s.group(1) if s else "?"


def action(c, rid, verb, label):
    st, url, html = c.post(f"/reservations/{rid}/{verb}/", {}, referer=f"/reservations/{rid}/")
    out(f"{label}: HTTP {st} → url={url.replace(BASE, '')} hlášky={messages(html)} stav nyní={detail_status(admin, rid)}")


out(f"# C06 E2E běh proti běžící aplikaci {BASE} — datum rezervací {TOMORROW} (Europe/Prague)")
st, _, html = Client().get("/")
out(f"GET / → HTTP {st}")

student = register("e2e_student", "STUDENT")
teacher = register("e2e_teacher", "TEACHER")
admin = login("admin1", "Admin-pass-123")
out(f"registrace student/teacher a login admin → student přihlášen: {'Odhlásit' in student.get('/')[2] or 'logout' in student.get('/')[2]}")

_, _, form_html = teacher.get("/reservations/new/")
out(f"formulář create obsahuje pole: {sorted(set(re.findall(r'name=\"(\\w+)\"', form_html)) - {'csrfmiddlewaretoken'})}")

out("\n## OP-1 Create")
s1 = create(student, 1, f"{TOMORROW}T10:00", f"{TOMORROW}T11:30", label="student EC3 10:00-11:30 (spec: DRAFT→PENDING)")
t1 = create(teacher, 1, f"{TOMORROW}T10:00", f"{TOMORROW}T11:00", label="teacher EC3 10:00-11:00 (spec OP-1: DRAFT)")
create(teacher, 1, f"{TOMORROW}T10:30", f"{TOMORROW}T11:30", label="teacher EC3 10:30-11:30 překryv s CONFIRMED (spec A5: zamítnout)")
t2 = create(teacher, 1, f"{TOMORROW}T11:00", f"{TOMORROW}T12:00", label="teacher EC3 11:00-12:00 navazující BR-01 (spec: vytvořit)")
create(teacher, 1, f"{TOMORROW}T10:00", f"{TOMORROW}T09:30", label="teacher konec před začátkem (spec A1: zamítnout)")
create(teacher, 2, f"{TOMORROW}T13:00", f"{TOMORROW}T14:00", attendees=11, label="teacher EC4 kapacita 10, 11 osob (spec A4: zamítnout)")
create(teacher, 1, f"{TOMORROW}T23:00", f"{TOMORROW}T23:45", label="teacher EC3 23:00-23:45 mimo provozní dobu 6-22 (spec DP-3/A3: zamítnout)")
past = (dt.date.today() - dt.timedelta(days=1)).isoformat()
create(teacher, 1, f"{past}T10:00", f"{past}T11:00", label="teacher včera (spec A2: zamítnout)")

out("\n## OP-2 Check Availability (GET /availability/)")
for label, s, e in [("10:30-11:30 překryv s CONFIRMED", "10:30", "11:30"),
                    ("12:00-13:00 navazující", "12:00", "13:00"),
                    ("14:00-12:00 neplatný interval", "14:00", "12:00")]:
    q = urllib.parse.urlencode({"classroom_id": 1, "starts_at": f"{TOMORROW}T{s}:00+02:00", "ends_at": f"{TOMORROW}T{e}:00+02:00"})
    st, _, body = Client().get(f"/availability/?{q}")
    out(f"{label}: HTTP {st} {body}")
st, _, body = Client().get("/")
out(f"odkaz na dostupnost v UI (hledám 'availability'/'dostupnost' na home): {'availability' in body.lower() or 'dostupnost' in body.lower()}")

out("\n## OP-3 Confirm")
_, _, d = teacher.get(f"/reservations/{t1}/")
out(f"detail #{t1} (CONFIRMED) nabízí tlačítko confirm: {'/confirm/' in d}")
action(teacher, t1, "confirm", f"teacher confirm #{t1} (už CONFIRMED)")
out("Pozn.: přes UI ani API nevznikne DRAFT, takže úspěšný confirm DRAFT→CONFIRMED nejde v aplikaci předvést.")

out("\n## OP-5 Approve")
_, url, _ = student.get("/reservations/pending/")
out(f"student GET /reservations/pending/ → přesměrován na {url.replace(BASE, '')}")
st, url, _ = student.post(f"/reservations/{s1}/approve/", {})
out(f"student POST approve #{s1} → HTTP {st} url={url.replace(BASE, '')} stav={detail_status(admin, s1)}")
action(admin, s1, "approve", f"admin approve #{s1} (PENDING, koliduje s CONFIRMED #{t1}; spec A3: zamítnout, zůstane PENDING)")
s2 = create(student, 1, f"{TOMORROW}T14:00", f"{TOMORROW}T15:00", label="student EC3 14:00-15:00")
action(admin, s2, "approve", f"admin approve #{s2} (bez kolize; spec: CONFIRMED)")

out("\n## OP-4 Cancel")
other = register("e2e_other", "STUDENT")
action(other, t2, "cancel", f"cizí student cancel #{t2} (spec A2: zamítnout)")
action(teacher, t2, "cancel", f"teacher cancel #{t2} CONFIRMED (spec: CANCELED)")
action(teacher, t2, "cancel", f"teacher cancel #{t2} znovu (spec A3: idempotentní úspěch)")
t3 = create(teacher, 1, f"{TOMORROW}T11:00", f"{TOMORROW}T12:00", label="teacher EC3 11:00-12:00 po zrušení (spec: termín je volný)")

out("\n## JSON API POST /api/reservations/")
req = urllib.request.Request(BASE + "/api/reservations/", data=json.dumps({
    "user_id": 1, "classroom_id": 1, "starts_at": f"{TOMORROW}T16:00:00+02:00",
    "ends_at": f"{TOMORROW}T17:00:00+02:00", "attendees": 3}).encode(), headers={"Content-Type": "application/json"})
try:
    r = urllib.request.urlopen(req)
    out(f"anonymní POST bez CSRF → HTTP {r.status} {r.read().decode()}")
except urllib.error.HTTPError as e:
    out(f"anonymní POST bez CSRF → HTTP {e.code}")

with open(__file__.replace("e2e_run.py", "e2e_run_output.txt"), "w") as f:
    f.write("\n".join(log) + "\n")
