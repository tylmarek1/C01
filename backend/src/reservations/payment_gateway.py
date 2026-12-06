"""The payment gateway boundary (ADR-010).

No real provider is integrated yet: `MockGateway` approves every charge
(unless asked to decline one) and every refund, without any network I/O.
A real provider (Stripe, GoPay, ...) would implement the same two calls.
Only `payments.py` may import this module — `tests/test_architecture.py`
enforces it — so the vendor never leaks into a route or a business
transaction, the same rule ADR-005 set for Web Push."""

import uuid
from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol


@dataclass(frozen=True)
class ChargeResult:
    """Outcome of `PaymentGateway.charge`: `ok`, the provider's reference for a
    successful charge (needed to refund it later), or an `error` message."""

    ok: bool
    provider_ref: str | None = None
    error: str | None = None


@dataclass(frozen=True)
class RefundResult:
    """Outcome of `PaymentGateway.refund`: `ok`, or an `error` message."""

    ok: bool
    error: str | None = None


class PaymentGateway(Protocol):
    """The two calls `payments.py` needs from a payment provider; `name`
    identifies the provider. Implementations do network I/O, so they are only
    called outside a database transaction (ADR-010)."""

    name: str

    def charge(
        self,
        payment_id: uuid.UUID,
        amount: Decimal,
        currency: str,
        *,
        decline: bool = False,
    ) -> ChargeResult:
        """Charge `amount` in `currency` for our payment `payment_id`
        (usable as an idempotency key). `decline` asks a test gateway to
        refuse; a real provider may ignore it. Must not raise for a declined
        card — report it as `ok=False`."""
        ...

    def refund(self, provider_ref: str, amount: Decimal, currency: str) -> RefundResult:
        """Refund `amount` in `currency` of the charge identified by
        `provider_ref`; a failure is reported as `ok=False`."""
        ...


class MockGateway:
    """Stands in for a provider until one is chosen. `decline=True` lets a
    client (and the tests) exercise the failure path on purpose."""

    name = "mock"

    def charge(
        self,
        payment_id: uuid.UUID,
        amount: Decimal,
        currency: str,
        *,
        decline: bool = False,
    ) -> ChargeResult:
        """Approve the charge with reference `mock_<payment id hex>`, or decline
        it when `decline=True`. No I/O."""
        if decline:
            return ChargeResult(ok=False, error="Card declined (simulated)")
        return ChargeResult(ok=True, provider_ref=f"mock_{payment_id.hex}")

    def refund(self, provider_ref: str, amount: Decimal, currency: str) -> RefundResult:
        """Always succeed. No I/O."""
        return RefundResult(ok=True)


_gateway: PaymentGateway = MockGateway()


def get_gateway() -> PaymentGateway:
    """The gateway currently in use (MockGateway unless a test swapped it with
    `set_gateway`)."""
    return _gateway


def set_gateway(gateway: PaymentGateway) -> None:
    """Test-only: swap in a gateway that fails or records calls (never called
    by the app, which always uses the default mock gateway)."""
    global _gateway
    _gateway = gateway
