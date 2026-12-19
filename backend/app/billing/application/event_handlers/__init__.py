"""Billing outbox event handlers."""

from app.billing.application.event_handlers.on_invoice_notification import (
    OnInvoiceNotificationHandler,
)

__all__ = ["OnInvoiceNotificationHandler"]
