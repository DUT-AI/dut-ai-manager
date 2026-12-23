"""VietQR URL generator for billing invoices (pure utility)."""

from __future__ import annotations

import re
import unicodedata
import urllib.parse

from app.billing.domain.entity import Invoice, InvoiceItemType
from app.core.config import settings


class QRGenerator:
    """Generate SePay VietQR URLs from invoice metadata."""

    @staticmethod
    def _remove_accents(text: str) -> str:
        if not text:
            return ""
        nfkd = unicodedata.normalize("NFKD", text)
        ascii_text = "".join(c for c in nfkd if not unicodedata.combining(c))
        ascii_text = ascii_text.replace("đ", "d").replace("Đ", "D")
        return ascii_text.upper().strip()

    @staticmethod
    def _format_user_name(user_name: str | None) -> str:
        if not user_name:
            return ""
        user_name = re.sub(r"\(.*?\)", "", user_name)
        clean_name = QRGenerator._remove_accents(user_name)
        clean_name = re.sub(r"[^A-Z\s]", "", clean_name)
        clean_name = re.sub(r"\s+", " ", clean_name).strip()
        if not clean_name:
            return ""
        if len(clean_name) <= 22:
            return clean_name
        words = clean_name.split()
        if len(words) >= 2:
            short_name = f"{words[-2]} {words[-1]}"
            if len(short_name) <= 22:
                return short_name
            return words[-1][:22]
        return words[0][:22]

    @staticmethod
    def _format_description_or_type(invoice: Invoice) -> str:
        desc = invoice.description or ""
        clean_desc = QRGenerator._remove_accents(desc)
        match = re.search(
            r"HOA\s+DON\s+THANG\s*(\d{1,2})[/_-](\d{4})", clean_desc
        )
        if match:
            month = match.group(1)
            year = match.group(2)
            return f"HD T{month}/{year}"
        match_month_only = re.search(r"HOA\s+DON\s+THANG\s*(\d{1,2})", clean_desc)
        if match_month_only and invoice.billing_period:
            month = match_month_only.group(1)
            return f"HD T{month}/{invoice.billing_period.year}"
        type_mapping = {
            InvoiceItemType.VIOLATION: "VI PHAM",
            InvoiceItemType.FUND: "TIEN QUY",
            InvoiceItemType.DINING: "AN UONG",
            InvoiceItemType.OTHER: "KHAC",
        }
        if invoice.items:
            seen_types: list[str] = []
            for item in invoice.items:
                mapped = type_mapping.get(item.item_type, "KHAC")
                if mapped not in seen_types:
                    seen_types.append(mapped)
            return " ".join(seen_types)
        return "KHAC"

    @classmethod
    def get_transfer_description(cls, invoice: Invoice) -> str:
        ref_code = (invoice.reference_code or "").strip()
        user_name_part = cls._format_user_name(invoice.user_name)
        desc_part = cls._format_description_or_type(invoice)
        parts: list[str] = [ref_code]
        if user_name_part:
            parts.append(user_name_part)
        if desc_part:
            parts.append(desc_part)
        return " ".join(parts).strip()[:48].strip()

    @classmethod
    def get_url(cls, invoice: Invoice) -> str:
        base_url = "https://qr.sepay.vn/img"
        transfer_des = cls.get_transfer_description(invoice)
        params = {
            "bank": settings.SEPAY_BANK_CODE,
            "acc": settings.SEPAY_ACCOUNT_NO,
            "amount": invoice.amount,
            "des": transfer_des,
        }
        query_str = urllib.parse.urlencode(
            params,
            quote_via=lambda s, *args, **kwargs: urllib.parse.quote(
                str(s), safe="/"
            ),
        )
        return f"{base_url}?{query_str}"


__all__ = ["QRGenerator"]
