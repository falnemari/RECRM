"""
اختبارات التحقق من توفر شعار النظام وأيقونة المتصفح (Favicon) على المسار الجذري
وكافة صفحات الواجهة، لضمان عدم ظهور خطأ 404 Not Found لـ /favicon.ico مستقبلاً.
"""
from pathlib import Path
from fastapi.testclient import TestClient
from app.main import app


def test_root_and_ui_favicon_assets_served():
    with TestClient(app) as client:
        r_ico = client.get("/favicon.ico")
        assert r_ico.status_code == 200
        assert r_ico.content[:4] == b"\x00\x00\x01\x00"  # Valid ICO header
        assert "image/x-icon" in r_ico.headers.get("content-type", "")

        r_svg = client.get("/favicon.svg")
        assert r_svg.status_code == 200
        assert "<svg" in r_svg.text

        r_ui_svg = client.get("/ui/favicon.svg")
        assert r_ui_svg.status_code == 200
        assert "<svg" in r_ui_svg.text

        r_touch = client.get("/apple-touch-icon.png")
        assert r_touch.status_code == 200
        assert r_touch.content[:8] == b"\x89PNG\r\n\x1a\n"

        r_ui_ico = client.get("/ui/favicon.ico")
        assert r_ui_ico.status_code == 200


def test_all_ui_html_pages_reference_favicon():
    ui_dir = Path(__file__).resolve().parent.parent / "src" / "ui"
    html_files = sorted(ui_dir.glob("*.html"))
    assert len(html_files) == 12
    for html_file in html_files:
        text = html_file.read_text(encoding="utf-8")
        assert 'rel="icon" type="image/svg+xml" href="/ui/favicon.svg"' in text, html_file.name
        assert 'rel="icon" type="image/x-icon" href="/favicon.ico"' in text, html_file.name
        assert 'rel="apple-touch-icon" sizes="180x180" href="/ui/apple-touch-icon.png"' in text, html_file.name
        assert 'src="/ui/favicon.svg"' in text, f"Missing header logo image in {html_file.name}"
