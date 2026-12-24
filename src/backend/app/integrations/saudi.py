import base64
import hashlib
from datetime import datetime, timezone
from typing import Any, Dict, Optional
import xml.sax.saxutils as saxutils

import asyncpg
from app.integrations.base import IntegrationAdapter
from app.services.audit_service import AuditService


def _encode_zatca_tlv(seller_name: str, vat_no: str, timestamp_iso: str, total_with_vat: str, vat_total: str) -> str:
    """
    Encodes ZATCA Fatoora Phase 1/2 mandatory 5 TLV fields into Base64 QR payload:
      Tag 1: Seller Name (UTF-8)
      Tag 2: Seller VAT Registration Number (15 digits)
      Tag 3: Invoice Timestamp (ISO-8601 UTC)
      Tag 4: Invoice Total (with VAT)
      Tag 5: VAT Total
    """
    fields = [
        (1, seller_name.encode("utf-8")),
        (2, vat_no.encode("utf-8")),
        (3, timestamp_iso.encode("utf-8")),
        (4, total_with_vat.encode("utf-8")),
        (5, vat_total.encode("utf-8")),
    ]
    buf = bytearray()
    for tag, val in fields:
        buf.append(tag)
        buf.append(len(val))
        buf.extend(val)
    return base64.b64encode(bytes(buf)).decode("ascii")


class ZatcaFatooraAdapter(IntegrationAdapter):
    """Deterministic Sandbox Adapter for ZATCA Fatoora Phase 2 (UBL 2.1 XML + TLV QR + SHA-256 Clearance)."""

    adapter_name = "zatca_fatoora_phase2_sandbox"
    SELLER_NAME = "مكتب معاذ خضر النمري للخدمات العقارية"
    SELLER_VAT_NO = "310122393500003"

    async def generate_clearance_payload(self, conn: asyncpg.Connection, invoice_id: str, actor_id: Optional[str] = None) -> Dict[str, Any]:
        inv = await conn.fetchrow(
            """
            SELECT inv.invoice_id, inv.invoice_number, inv.invoice_type, inv.subtotal,
                   inv.vat_rate, inv.vat_amount, inv.total_amount, inv.status, inv.created_at,
                   COALESCE(CASE WHEN c.customer_type = 'COMPANY' AND COALESCE(TRIM(c.company_name), '') <> '' THEN c.company_name ELSE COALESCE(NULLIF(TRIM(CONCAT(COALESCE(c.first_name, ''), ' ', COALESCE(c.last_name, ''))), ''), c.company_name) END, 'Customer') AS buyer_name
            FROM invoices inv
            LEFT JOIN customers c ON inv.payer_customer_id = c.customer_id
            WHERE inv.invoice_id = $1
            """,
            invoice_id,
        )
        if not inv:
            raise ValueError("Invoice not found")

        ts_dt = inv["created_at"] or datetime.now(timezone.utc)
        if ts_dt.tzinfo is None:
            ts_dt = ts_dt.replace(tzinfo=timezone.utc)
        ts_iso = ts_dt.strftime("%Y-%m-%dT%H:%M:%SZ")

        subtotal_str = f"{float(inv['subtotal'] or 0.0):.2f}"
        vat_str = f"{float(inv['vat_amount'] or 0.0):.2f}"
        total_str = f"{float(inv['total_amount'] or 0.0):.2f}"

        qr_tlv_b64 = _encode_zatca_tlv(
            seller_name=self.SELLER_NAME,
            vat_no=self.SELLER_VAT_NO,
            timestamp_iso=ts_iso,
            total_with_vat=total_str,
            vat_total=vat_str,
        )

        ubl_xml = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<Invoice xmlns="urn:oasis:names:specification:ubl:schema:xsd:Invoice-2" '
            'xmlns:cac="urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2" '
            'xmlns:cbc="urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2">\n'
            f"  <cbc:ProfileID>reporting:1.0</cbc:ProfileID>\n"
            f"  <cbc:ID>{saxutils.escape(str(inv['invoice_number']))}</cbc:ID>\n"
            f"  <cbc:IssueDate>{ts_iso[:10]}</cbc:IssueDate>\n"
            f"  <cbc:InvoiceTypeCode name=\"0200000\">388</cbc:InvoiceTypeCode>\n"
            f"  <cbc:DocumentCurrencyCode>SAR</cbc:DocumentCurrencyCode>\n"
            f"  <cac:AccountingSupplierParty><cac:Party><cac:PartyTaxScheme>"
            f"<cbc:CompanyID>{self.SELLER_VAT_NO}</cbc:CompanyID>"
            f"</cac:PartyTaxScheme><cac:PartyLegalEntity>"
            f"<cbc:RegistrationName>{saxutils.escape(self.SELLER_NAME)}</cbc:RegistrationName>"
            f"</cac:PartyLegalEntity></cac:Party></cac:AccountingSupplierParty>\n"
            f"  <cac:AccountingCustomerParty><cac:Party><cac:PartyLegalEntity>"
            f"<cbc:RegistrationName>{saxutils.escape(str(inv['buyer_name']))}</cbc:RegistrationName>"
            f"</cac:PartyLegalEntity></cac:Party></cac:AccountingCustomerParty>\n"
            f"  <cac:TaxTotal><cbc:TaxAmount currencyID=\"SAR\">{vat_str}</cbc:TaxAmount></cac:TaxTotal>\n"
            f"  <cac:LegalMonetaryTotal>"
            f"<cbc:TaxExclusiveAmount currencyID=\"SAR\">{subtotal_str}</cbc:TaxExclusiveAmount>"
            f"<cbc:TaxInclusiveAmount currencyID=\"SAR\">{total_str}</cbc:TaxInclusiveAmount>"
            f"<cbc:PayableAmount currencyID=\"SAR\">{total_str}</cbc:PayableAmount>"
            f"</cac:LegalMonetaryTotal>\n"
            f"</Invoice>"
        )
        xml_hash = hashlib.sha256(ubl_xml.encode("utf-8")).hexdigest()

        await AuditService.record(
            conn, "INVOICE", invoice_id, "ZATCA_CLEARANCE_SANDBOX", user_id=actor_id,
            new_val={"invoice_number": inv["invoice_number"], "xml_sha256": xml_hash},
        )
        return {
            "invoice_id": invoice_id,
            "invoice_number": inv["invoice_number"],
            "clearance_status": "CLEARED_SANDBOX",
            "seller_vat_number": self.SELLER_VAT_NO,
            "issue_timestamp": ts_iso,
            "qr_tlv_base64": qr_tlv_b64,
            "xml_sha256": xml_hash,
            "ubl_xml": ubl_xml,
        }


class EjarPlatformAdapter(IntegrationAdapter):
    """Deterministic Sandbox Adapter for Saudi Ejar Unified Lease Network."""

    adapter_name = "ejar_unified_lease_sandbox"

    async def sync_tenancy(self, conn: asyncpg.Connection, tenancy_id: str, actor_id: Optional[str] = None) -> Dict[str, Any]:
        ten = await conn.fetchrow(
            """
            SELECT t.tenancy_id, t.contract_number, t.ejar_contract_number, t.ejar_status,
                   t.contract_type, t.start_date, t.end_date, t.rent_amount, t.payment_frequency,
                   u.unit_number, CASE WHEN c.customer_type = 'COMPANY' AND COALESCE(TRIM(c.company_name), '') <> '' THEN c.company_name ELSE COALESCE(NULLIF(TRIM(CONCAT(COALESCE(c.first_name, ''), ' ', COALESCE(c.last_name, ''))), ''), c.company_name) END AS tenant_name
            FROM tenancies t
            LEFT JOIN units u ON t.unit_id = u.unit_id
            LEFT JOIN customers c ON t.tenant_customer_id = c.customer_id
            WHERE t.tenancy_id = $1
            """,
            tenancy_id,
        )
        if not ten:
            raise ValueError("Tenancy not found")

        digest_num = int(hashlib.sha256(tenancy_id.encode()).hexdigest()[:8], 16) % 90000000 + 10000000
        ejar_no = ten["ejar_contract_number"] or f"EJAR-2026-{digest_num}"

        await conn.execute(
            "UPDATE tenancies SET ejar_contract_number = $1, ejar_status = 'REGISTERED' WHERE tenancy_id = $2",
            ejar_no, tenancy_id,
        )
        await AuditService.record(
            conn, "TENANCY", tenancy_id, "EJAR_SYNC_SANDBOX", user_id=actor_id,
            new_val={"ejar_contract_number": ejar_no, "ejar_status": "REGISTERED"},
        )
        return {
            "tenancy_id": tenancy_id,
            "contract_number": ten["contract_number"],
            "ejar_contract_number": ejar_no,
            "ejar_status": "REGISTERED",
            "contract_type": ten["contract_type"] or "RESIDENTIAL",
            "annual_rent_sar": float(ten["rent_amount"] or 0.0),
            "rett_exempt": True,
            "synced_at": datetime.now(timezone.utc).isoformat(),
        }


class RegaWathqAdapter(IntegrationAdapter):
    """Deterministic Sandbox Adapter for REGA (FAL Advertising Permit) & Wathq Electronic Deed Verification."""

    adapter_name = "rega_wathq_fal_registry"
    OFFICE_FAL_LICENSE = "1200018890"

    async def verify_listing_compliance(
        self,
        conn: asyncpg.Connection,
        listing_id: str,
        fal_license: Optional[str] = None,
        deed_number: Optional[str] = None,
        actor_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        lst = await conn.fetchrow(
            """
            SELECT l.listing_id, l.target_scope, l.unit_id, l.building_id, l.project_id,
                   l.listing_source, l.external_listing_id, l.status, u.unit_number
            FROM listings l
            LEFT JOIN units u ON l.unit_id = u.unit_id
            WHERE l.listing_id = $1
            """,
            listing_id,
        )
        if not lst:
            raise ValueError("Listing not found")

        eff_fal = fal_license or self.OFFICE_FAL_LICENSE
        digest_num = int(hashlib.sha256(listing_id.encode()).hexdigest()[:7], 16) % 9000000 + 1000000
        ad_permit_no = f"7200{digest_num}"
        real_deed = deed_number
        if not real_deed:
            real_deed = await conn.fetchval(
                """
                SELECT ad.deed_number
                FROM asset_deeds ad
                WHERE ad.status = 'ACTIVE' AND (
                    (ad.unit_id IS NOT NULL AND ad.unit_id = $1)
                    OR (ad.building_id IS NOT NULL AND ad.building_id = $2)
                    OR (ad.project_id IS NOT NULL AND ad.project_id = $3)
                )
                ORDER BY ad.is_primary DESC,
                         CASE WHEN ad.unit_id IS NOT NULL THEN 0 WHEN ad.building_id IS NOT NULL THEN 1 ELSE 2 END ASC,
                         ad.created_at DESC
                LIMIT 1
                """,
                lst["unit_id"], lst["building_id"], lst["project_id"],
            )
            if not real_deed and lst["building_id"]:
                real_deed = await conn.fetchval(
                    "SELECT title_deed_number FROM buildings WHERE building_id = $1",
                    lst["building_id"],
                )
        eff_deed = real_deed or f"3100{digest_num}9"

        ext_ref = lst["external_listing_id"] or f"REGA-{ad_permit_no}"
        await conn.execute(
            "UPDATE listings SET external_listing_id = $1 WHERE listing_id = $2",
            ext_ref, listing_id,
        )
        await AuditService.record(
            conn, "LISTING", listing_id, "REGA_WATHQ_VERIFY", user_id=actor_id,
            new_val={"fal_license": eff_fal, "ad_permit_number": ad_permit_no, "deed_number": eff_deed},
        )
        return {
            "listing_id": listing_id,
            "unit_id": lst["unit_id"],
            "fal_brokerage_license": eff_fal,
            "rega_ad_permit_number": ad_permit_no,
            "wathq_deed_number": eff_deed,
            "deed_status": "VALID_UNENCUMBERED_SANDBOX",
            "external_listing_id": ext_ref,
            "verified_at": datetime.now(timezone.utc).isoformat(),
        }
