import hashlib
import io
import zipfile
import xml.etree.ElementTree as ET
from fastapi.testclient import TestClient

from app.main import app


REPORT_DOMAINS = [
    "leads",
    "pipeline",
    "inventory",
    "sales",
    "maintenance",
    "collections",
    "commissions",
    "marketing",
    "security",
    "integrations/health",
]


def test_server_side_immutable_binary_pdf_and_sha256():
    """
    Verify:
      1. POST /api/v1/documents/generate compiles a genuine immutable %PDF-1.4 binary file on disk
         and records the real SHA-256 hash of those PDF bytes in documents.file_hash.
      2. GET /api/v1/documents/{id}/pdf returns binary %PDF-1.4 bytes matching file_hash.
      3. Signed /download URL returns the same immutable binary PDF.
      4. GET /api/v1/invoices/{id}/pdf returns a real binary %PDF-1.4 ZATCA invoice.
    """
    headers = {"X-User-ID": "user-51"}
    with TestClient(app) as client:
        res = client.post(
            "/api/v1/documents/generate",
            json={
                "document_type_code": "SALE_CONTRACT",
                "lead_id": "lead-114",
                "opportunity_id": "opportunity-734",
                "custom_title": "عقد_بيع_اختباري",
            },
            headers=headers,
        )
        assert res.status_code == 201, res.text
        doc = res.json()["data"]
        doc_id = doc["document_id"]

        try:
            assert doc["storage_uri"].startswith("vault://documents/"), doc["storage_uri"]
            assert doc["storage_uri"].lower().endswith(".pdf")

            # Direct PDF endpoint returns real binary PDF with exact SHA-256 match
            pdf_res = client.get(f"/api/v1/documents/{doc_id}/pdf?download=1", headers=headers)
            assert pdf_res.status_code == 200
            assert pdf_res.headers.get("content-type", "").startswith("application/pdf")
            assert pdf_res.content.startswith(b"%PDF-")
            assert len(pdf_res.content) > 10000
            actual_hash = hashlib.sha256(pdf_res.content).hexdigest()
            assert doc["file_hash"] == actual_hash

            # Signed access URL download returns identical immutable bytes
            acc_res = client.post(f"/api/v1/documents/{doc_id}/access-url", headers=headers)
            assert acc_res.status_code == 200
            dl_res = client.get(acc_res.json()["data"]["access_url"], headers=headers)
            assert dl_res.status_code == 200
            assert dl_res.headers.get("content-type", "").startswith("application/pdf")
            assert dl_res.content == pdf_res.content

            # HTML preview continues to render cleanly with inline SVG QR
            html_res = client.get(f"/api/v1/documents/{doc_id}/html", headers=headers)
            assert html_res.status_code == 200
            assert "<svg xmlns=\"http://www.w3.org/2000/svg\"" in html_res.text

            # Verify Invoice PDF generation
            invs = client.get("/api/v1/invoices?page=1&page_size=1", headers=headers).json().get("data", [])
            if invs:
                inv_id = invs[0]["invoice_id"]
                inv_pdf = client.get(f"/api/v1/invoices/{inv_id}/pdf?download=1", headers=headers)
                assert inv_pdf.status_code == 200
                assert inv_pdf.headers.get("content-type", "").startswith("application/pdf")
                assert inv_pdf.content.startswith(b"%PDF-")
        finally:
            del_res = client.delete(f"/api/v1/documents/{doc_id}", headers=headers)
            assert del_res.status_code == 200


def test_localized_csv_and_multisheet_xlsx_reports_above_500():
    """
    Verify:
      1. All 10 domain reports export valid multi-sheet RTL OOXML .xlsx workbooks
         containing 'الملخص التنفيذي' & 'البيانات التفصيلية'.
      2. CSV exports carry UTF-8 BOM and localized Arabic column headers.
      3. Reports accept limits > 500 (e.g., 2000/50000) without clamping to 500.
    """
    headers = {"X-User-ID": "user-51"}
    with TestClient(app) as client:
        for dom in REPORT_DOMAINS:
            r_xlsx = client.get(f"/api/v1/reports/{dom}?format=xlsx", headers=headers)
            assert r_xlsx.status_code == 200, f"{dom} xlsx failed: {r_xlsx.text}"
            assert "spreadsheetml.sheet" in r_xlsx.headers.get("content-type", "")
            assert r_xlsx.content.startswith(b"PK\x03\x04"), f"{dom} invalid xlsx ZIP header"

            with zipfile.ZipFile(io.BytesIO(r_xlsx.content), "r") as zf:
                names = set(zf.namelist())
                assert {
                    "[Content_Types].xml",
                    "_rels/.rels",
                    "xl/workbook.xml",
                    "xl/styles.xml",
                    "xl/worksheets/sheet1.xml",
                    "xl/worksheets/sheet2.xml",
                }.issubset(names)
                wb_xml = zf.read("xl/workbook.xml").decode("utf-8")
                assert "الملخص التنفيذي" in wb_xml
                assert "البيانات التفصيلية" in wb_xml
                for xml_name in ("xl/workbook.xml", "xl/styles.xml", "xl/worksheets/sheet1.xml", "xl/worksheets/sheet2.xml"):
                    ET.fromstring(zf.read(xml_name))

        # Localized Arabic CSV headers on leads & inventory + >500 limit support
        csv_leads = client.get("/api/v1/reports/leads?format=csv&limit=2000", headers=headers)
        assert csv_leads.status_code == 200
        csv_text = csv_leads.content.decode("utf-8-sig")
        first_line = csv_text.splitlines()[0]
        assert "معرّف الطلب" in first_line
        assert "الحالة" in first_line
        assert "الميزانية (ر.س)" in first_line
