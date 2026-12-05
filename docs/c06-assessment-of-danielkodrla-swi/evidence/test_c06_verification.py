"""C06 temporary verification tests (reviewing team). Not part of the assessed baseline."""
import threading
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection, transaction
from django.test import TestCase, TransactionTestCase
from django.utils import timezone

from .models import Classroom, Reservation
from .services import ReservationService

User = get_user_model()


class F1ConfirmationGateTimeRules(TestCase):
    """Spec: States-and-invariants 'Potvrzovací kontrola' bod 2 (DP-1, DP-2, DP-3);
    OP-3 A5, OP-5 A7: interval už začal -> zamítnuto, stav beze změny."""

    def setUp(self):
        self.teacher = User.objects.create_user("t", password="x", role=User.Role.TEACHER)
        self.student = User.objects.create_user("s", password="x", role=User.Role.STUDENT)
        self.room = Classroom.objects.create(name="R1", capacity=30)

    def _res(self, user, status, starts_at, ends_at):
        return Reservation.objects.create(user=user, classroom=self.room, starts_at=starts_at,
                                          ends_at=ends_at, attendees=5, status=status)

    def test_confirm_draft_that_already_started(self):
        start = timezone.now() - timedelta(hours=1)
        r = self._res(self.teacher, Reservation.Status.DRAFT, start, start + timedelta(hours=2))
        try:
            ReservationService.confirm(r.pk)
        except ValidationError as e:
            print(f"\n[F1a] confirm rejected: {e}")
        r.refresh_from_db()
        print(f"\n[F1a] DRAFT started 1h ago -> confirm -> status={r.status}")

    def test_approve_pending_that_already_started(self):
        start = timezone.now() - timedelta(minutes=30)
        r = self._res(self.student, Reservation.Status.PENDING, start, start + timedelta(hours=1))
        try:
            ReservationService.approve(r.pk)
        except ValidationError as e:
            print(f"\n[F1b] approve rejected: {e}")
        r.refresh_from_db()
        print(f"\n[F1b] PENDING started 30min ago -> approve -> status={r.status}")

    def test_create_outside_operating_hours(self):
        day = (timezone.localtime() + timedelta(days=2)).replace(hour=23, minute=0, second=0, microsecond=0)
        try:
            r = ReservationService.create(user=self.teacher, classroom=self.room,
                                          starts_at=day, ends_at=day + timedelta(hours=1), attendees=5)
            print(f"\n[F1c] create 23:00-24:00 (DP-3 6:00-22:00) -> status={r.status}")
        except ValidationError as e:
            print(f"\n[F1c] create rejected: {e}")


class F2CreateBypassesDraftAndConfirm(TestCase):
    """Spec: OP-1 REQ-01 (vytvoří DRAFT), změna stavu NONE->DRAFT[->PENDING];
    States-and-invariants: do CONFIRMED jen OP-3 (z DRAFT) nebo OP-5 (z PENDING)."""

    def setUp(self):
        self.room = Classroom.objects.create(name="R2", capacity=30)
        self.start = timezone.now() + timedelta(days=1)

    def test_create_status_per_role(self):
        for role in (User.Role.TEACHER, User.Role.OTHER, User.Role.STUDENT):
            u = User.objects.create_user(f"u-{role}", password="x", role=role)
            with patch.object(ReservationService.notifier, "reservation_confirmed") as notify, \
                 patch.object(ReservationService, "confirm") as confirm:
                r = ReservationService.create(user=u, classroom=self.room,
                                              starts_at=self.start + timedelta(hours=3 * len(role)),
                                              ends_at=self.start + timedelta(hours=3 * len(role), minutes=30),
                                              attendees=5)
                print(f"\n[F2] role={role}: create -> status={r.status}; "
                      f"confirm() called={confirm.called}; notify_confirmed called={notify.called}")

    def test_registration_role_is_self_selected(self):
        from .forms import RegistrationForm
        f = RegistrationForm(data={"username": "selfteacher", "role": "TEACHER",
                                   "password1": "Very-long-pass-123", "password2": "Very-long-pass-123"})
        print(f"\n[F2-note] self-registration as TEACHER valid={f.is_valid()}")


class D4UntestedDDBranches(TestCase):
    """DD rozhodovací tabulka: Učebna/kapacita -> chyba; PENDING approve failure -> zůstane PENDING."""

    def setUp(self):
        self.teacher = User.objects.create_user("t2", password="x", role=User.Role.TEACHER)
        self.student = User.objects.create_user("s2", password="x", role=User.Role.STUDENT)
        self.room = Classroom.objects.create(name="R3", capacity=10)
        self.start = timezone.now() + timedelta(days=1)

    def test_branches_behave_per_dd(self):
        r = Reservation.objects.create(user=self.teacher, classroom=self.room, starts_at=self.start,
                                       ends_at=self.start + timedelta(hours=1), attendees=5,
                                       status=Reservation.Status.DRAFT)
        self.room.is_available = False
        self.room.save()
        with self.assertRaises(ValidationError):
            ReservationService.confirm(r.pk)
        self.room.is_available = True
        self.room.save()
        Reservation.objects.filter(pk=r.pk).update(attendees=11)
        with self.assertRaises(ValidationError):
            ReservationService.confirm(r.pk)
        # approve conflict keeps PENDING (OP-5 A3)
        Reservation.objects.filter(pk=r.pk).update(attendees=5)
        ReservationService.confirm(r.pk)
        p = ReservationService.create(user=self.student, classroom=self.room, starts_at=self.start,
                                      ends_at=self.start + timedelta(hours=1), attendees=5)
        with self.assertRaises(ValidationError):
            ReservationService.approve(p.pk)
        p.refresh_from_db()
        self.assertEqual(p.status, Reservation.Status.PENDING)
        print("\n[D4] inactive room / capacity / approve-conflict branches behave per DD (but no team test covers them)")


class A4RealConcurrency(TransactionTestCase):
    """ADR-01 / REQ-10: two truly parallel confirms of overlapping DRAFTs -> at most one CONFIRMED."""

    def _pair(self, name):
        teacher = User.objects.create_user("tc"+name, password="x", role=User.Role.TEACHER)
        room = Classroom.objects.create(name=name, capacity=30)
        start = timezone.now() + timedelta(days=3)
        a = Reservation.objects.create(user=teacher, classroom=room, starts_at=start,
                                       ends_at=start + timedelta(hours=2), attendees=5)
        b = Reservation.objects.create(user=teacher, classroom=room, starts_at=start + timedelta(hours=1),
                                       ends_at=start + timedelta(hours=3), attendees=5)
        return room, a, b

    def _run_parallel(self, room, ids):
        results = {}
        go = threading.Event()
        def run(pk):
            go.wait()
            try:
                ReservationService.confirm(pk)
                results[pk] = "CONFIRMED"
            except ValidationError as e:
                results[pk] = "rejected: " + e.messages[0]
            finally:
                connection.close()
        threads = [threading.Thread(target=run, args=(pk,)) for pk in ids]
        [t.start() for t in threads]; go.set(); [t.join(30) for t in threads]
        return results, Reservation.objects.filter(classroom=room, status="CONFIRMED").count()

    def test_parallel_confirms(self):
        room, a, b = self._pair("R4")
        res, n = self._run_parallel(room, (a.pk, b.pk))
        print(f"\n[A4] parallel confirm results={res}; CONFIRMED count={n}")
        self.assertEqual(n, 1)

    def test_parallel_confirms_app_check_bypassed(self):
        room, a, b = self._pair("R6")
        with patch.object(ReservationService, "check_availability", return_value=True):
            res, n = self._run_parallel(room, (a.pk, b.pk))
        print(f"\n[A4c] parallel confirm, app check bypassed results={res}; CONFIRMED count={n}")
        self.assertEqual(n, 1)

    def test_raw_update_bypassing_service(self):
        teacher = User.objects.create_user("tr", password="x", role=User.Role.TEACHER)
        room = Classroom.objects.create(name="R5", capacity=30)
        start = timezone.now() + timedelta(days=4)
        Reservation.objects.create(user=teacher, classroom=room, starts_at=start,
                                   ends_at=start + timedelta(hours=2), attendees=5, status="CONFIRMED")
        b = Reservation.objects.create(user=teacher, classroom=room, starts_at=start + timedelta(hours=1),
                                       ends_at=start + timedelta(hours=3), attendees=5)
        try:
            with transaction.atomic():
                Reservation.objects.filter(pk=b.pk).update(status="CONFIRMED")
            print("\n[A4b] raw ORM update to CONFIRMED overlap SUCCEEDED (constraint missing!)")
        except IntegrityError as e:
            print(f"\n[A4b] raw ORM update rejected by DB: {type(e.__cause__).__name__}")


class D2NotifyAfterCommit(TransactionTestCase):
    """DD postcondition + H1: notifier called only after successful commit."""

    def test_notifier_called_inside_open_transaction(self):
        teacher = User.objects.create_user("tn", password="x", role=User.Role.TEACHER)
        room = Classroom.objects.create(name="R7", capacity=30)
        start = timezone.now() + timedelta(days=5)
        r = Reservation.objects.create(user=teacher, classroom=room, starts_at=start,
                                       ends_at=start + timedelta(hours=1), attendees=5)
        seen = {}
        def spy(res):
            seen["in_atomic_block"] = connection.in_atomic_block
        with patch.object(ReservationService.notifier, "reservation_confirmed", side_effect=spy):
            ReservationService.confirm(r.pk)
        print(f"\n[D2] notifier called while transaction still open: {seen}")
