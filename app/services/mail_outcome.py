"""SMTP submission outcomes shared by the outbox and mail transport."""

from contextvars import ContextVar

delivery_id: ContextVar[str | None] = ContextVar("delivery_id", default=None)


class RetryDelivery(Exception):
    """The relay could not have accepted this submission."""


class RejectDelivery(Exception):
    """Local preparation or a permanent relay rejection prevented acceptance."""
