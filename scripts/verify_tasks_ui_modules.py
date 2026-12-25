#!/usr/bin/env python3
"""
أداة الفحص والتدقيق البنيوي لمنظومة وحدات شاشة المهام (Tasks UI Modules Verifier).
تتحقق في أقل من ثانية من:
  1. وجود وترتيب الملفات الثمانية في src/ui/js/tasks/ وتوثيقها البرمجي.
  2. صحة ربط وسوم <script> داخل src/ui/tasks.html وعدم بقاء كتل ضخمة مدمجة.
  3. عدم تكرار تعريف أي متغير معجمي (let / const) أو دالة عامة عبر الملفات الثمانية.
  4. تغطية كافة الدوال المستدعاة من خصائص HTML (onclick / onchange / oninput / onsubmit).
"""
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent.parent
TASKS_HTML = ROOT / "src/ui/tasks.html"
MODULES_DIR = ROOT / "src/ui/js/tasks"
COMMON_JS = ROOT / "src/ui/common.js"
USER_SESSION_JS = ROOT / "src/ui/user_session.js"

EXPECTED_MODULES = [
    "01-state-and-table.js",
    "02-catalogs-sop-and-outcomes.js",
    "03-unit-matching.js",
    "04-decision-support-and-docs.js",
    "05-marketing-workflow.js",
    "06-investment-underwriting.js",
    "07-completion-engine.js",
    "08-activities-comms-and-modals.js",
]

BUILTIN_OR_DOM_IDENTIFIERS = {
    "if", "for", "while", "switch", "catch", "event", "document", "window",
    "parseInt", "parseFloat", "encodeURIComponent", "decodeURIComponent",
    "confirm", "alert", "console", "setTimeout", "clearTimeout", "Number",
    "String", "Boolean", "Array", "Object", "JSON", "Math", "Date",
    "preventDefault", "stopPropagation",
}


def verify_tasks_modules() -> tuple[bool, list[str], dict]:
    errors: list[str] = []
    html_text = TASKS_HTML.read_text(encoding="utf-8")
    html_lines = html_text.splitlines()

    # 1. Verify tasks.html size and absence of inline <script> blocks
    inline_scripts = re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", html_text, re.S | re.I)
    if inline_scripts:
        errors.append(f"tasks.html still contains {len(inline_scripts)} inline <script> block(s)!")

    # 2. Verify <script src="..."> order in tasks.html
    script_srcs = re.findall(r'<script[^>]+src="([^"]+)"', html_text, re.I)
    stripped_srcs = [s.split("?")[0] for s in script_srcs]
    expected_srcs = (
        ["common.js"]
        + [f"js/tasks/{m}" for m in EXPECTED_MODULES]
        + ["user_session.js"]
    )
    if stripped_srcs != expected_srcs:
        errors.append(f"Script load order mismatch!\n  Expected: {expected_srcs}\n  Actual:   {stripped_srcs}")

    # 3. Scan each module for documentation, registration, top-level vars & functions
    lexical_vars: dict[str, str] = {}
    top_functions: dict[str, str] = {}
    jsdoc_count = 0

    for mod_name in EXPECTED_MODULES:
        mod_path = MODULES_DIR / mod_name
        if not mod_path.exists():
            errors.append(f"Missing module file: {mod_path}")
            continue
        content = mod_path.read_text(encoding="utf-8")
        if not content.lstrip().startswith("/**"):
            errors.append(f"Module {mod_name} is missing top JSDoc architectural header!")
        stem = mod_name[:-3]
        if f"window.registerTasksModule('{stem}')" not in content:
            errors.append(f"Module {mod_name} is missing window.registerTasksModule('{stem}')!")

        jsdoc_count += len(re.findall(r"/\*\*", content))

        for lineno, line in enumerate(content.splitlines(), 1):
            # Top-level declarations are at column 0
            m_var = re.match(r"^(let|const)\s+([A-Za-z_$][A-Za-z0-9_$]*)\b", line)
            if m_var:
                vname = m_var.group(2)
                if vname in lexical_vars:
                    errors.append(
                        f"Duplicate top-level '{m_var.group(1)} {vname}' in {mod_name}:{lineno} "
                        f"(already declared in {lexical_vars[vname]})"
                    )
                else:
                    lexical_vars[vname] = f"{mod_name}:{lineno}"

            m_fn = re.match(r"^(?:async\s+)?function\s+([A-Za-z_$][A-Za-z0-9_$]*)\s*\(", line)
            if m_fn:
                fname = m_fn.group(1)
                if fname in top_functions:
                    errors.append(
                        f"Duplicate top-level function '{fname}()' in {mod_name}:{lineno} "
                        f"(already declared in {top_functions[fname]})"
                    )
                else:
                    top_functions[fname] = f"{mod_name}:{lineno}"

    # 4. Collect shared helper functions exported in common.js & user_session.js
    shared_text = COMMON_JS.read_text(encoding="utf-8") + "\n" + USER_SESSION_JS.read_text(encoding="utf-8")
    shared_fns = set(re.findall(r"function\s+([A-Za-z_$][A-Za-z0-9_$]*)\s*\(", shared_text))
    shared_fns.update(re.findall(r"window\.([A-Za-z_$][A-Za-z0-9_$]*)\s*=", shared_text))

    # 5. Verify every HTML inline event handler target exists
    handlers = re.findall(r'\bon(?:click|change|input|submit|keyup|keydown)\s*=\s*"([^"]+)"', html_text)
    called_from_html = set()
    for h in handlers:
        # Ignore property calls like event.preventDefault() or document.getElementById(...)
        cleaned = re.sub(r"\b[A-Za-z_$][A-Za-z0-9_$]*\.([A-Za-z_$][A-Za-z0-9_$]*)\s*\(", "(", h)
        for m in re.finditer(r"\b([A-Za-z_$][A-Za-z0-9_$]*)\s*\(", cleaned):
            fn = m.group(1)
            if fn not in BUILTIN_OR_DOM_IDENTIFIERS:
                called_from_html.add(fn)

    all_available_fns = set(top_functions.keys()) | shared_fns
    missing_html_fns = sorted(called_from_html - all_available_fns)
    if missing_html_fns:
        errors.append(f"HTML inline handlers reference undefined function(s): {missing_html_fns}")

    stats = {
        "tasks_html_lines": len(html_lines),
        "modules_count": len(EXPECTED_MODULES),
        "top_level_vars": len(lexical_vars),
        "top_level_functions": len(top_functions),
        "jsdoc_blocks": jsdoc_count,
        "html_event_attributes": len(handlers),
        "html_distinct_functions_verified": len(called_from_html),
    }
    return len(errors) == 0, errors, stats


def main() -> int:
    ok, errors, stats = verify_tasks_modules()
    print("=== RECRM Tasks UI Modular Architecture Audit ===")
    for k, v in stats.items():
        print(f"  {k}: {v}")
    if not ok:
        print("\nFAILED with errors:")
        for e in errors:
            print(f"  [ERROR] {e}")
        return 1
    print("\nPASSED: All 8 modules, lexical scopes, JSDoc headers, and HTML handlers verified cleanly.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
