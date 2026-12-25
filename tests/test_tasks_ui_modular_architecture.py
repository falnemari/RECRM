"""
اختبار معماري آلي يضمن سلامة تفكيك شاشة المهام (src/ui/tasks.html) إلى وحدات
جافاسكربت مفصولة وموثقة داخل (src/ui/js/tasks/)، ويمنع عودة التضخم أو تضارب المتغيرات
أو فقدان أي دالة مستدعاة من الواجهة، كما يختبر تقديم الملفات عبر خادم FastAPI.
"""
from fastapi.testclient import TestClient
from app.main import app
import importlib.util
from pathlib import Path


def _load_verifier():
    script_path = Path(__file__).resolve().parent.parent / "scripts/verify_tasks_ui_modules.py"
    spec = importlib.util.spec_from_file_location("verify_tasks_ui_modules", script_path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_tasks_ui_modular_structure_and_handlers():
    verifier = _load_verifier()
    ok, errors, stats = verifier.verify_tasks_modules()
    assert ok, f"Tasks UI modular verification failed: {errors}"
    assert stats["tasks_html_lines"] < 4000
    assert stats["modules_count"] == 8
    assert stats["top_level_functions"] >= 185
    assert stats["jsdoc_blocks"] >= 180


def test_tasks_ui_modules_served_with_nocache_headers():
    verifier = _load_verifier()
    client = TestClient(app)

    r_html = client.get("/ui/tasks.html")
    assert r_html.status_code == 200
    assert "no-store" in r_html.headers.get("cache-control", "")

    for mod_name in verifier.EXPECTED_MODULES:
        r_js = client.get(f"/ui/js/tasks/{mod_name}")
        assert r_js.status_code == 200, f"Failed to serve /ui/js/tasks/{mod_name}"
        assert "no-store" in r_js.headers.get("cache-control", "")
        assert "window.registerTasksModule" in r_js.text
