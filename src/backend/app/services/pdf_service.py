"""
Server-side immutable PDF rendering service using headless Chromium/Google Chrome.
Produces genuine %PDF-1.4 binary documents preserving Arabic RTL typography, CSS Grid/Flexbox,
and inline SVG QR codes (ZATCA Phase 1/2 & verification QRs).
"""
from __future__ import annotations

import asyncio
import logging
import os
import re
import shutil
import subprocess
import tempfile
import urllib.parse
from pathlib import Path
from typing import Optional

logger = logging.getLogger("recrm.pdf_service")


def find_chrome_binary() -> Optional[str]:
    """Locate an installed Chromium / Google Chrome binary for headless PDF printing."""
    for candidate in (
        os.environ.get("RECRM_CHROME_BIN"),
        "/usr/bin/google-chrome",
        "/usr/bin/chromium",
        "/usr/bin/chromium-browser",
        shutil.which("google-chrome"),
        shutil.which("chromium"),
        shutil.which("chromium-browser"),
    ):
        if candidate and os.path.isfile(candidate) and os.access(candidate, os.X_OK):
            return candidate
    return None


def safe_content_disposition(disposition: str, filename: str, fallback_ascii: str = "document.pdf") -> str:
    """Build an ASCII-safe RFC 5987 Content-Disposition header supporting Arabic filenames."""
    clean_ascii = re.sub(r"[^A-Za-z0-9_.-]+", "_", fallback_ascii).strip("_") or "document.pdf"
    encoded_utf8 = urllib.parse.quote(filename or clean_ascii, safe="")
    return f"{disposition}; filename=\"{clean_ascii}\"; filename*=UTF-8''{encoded_utf8}"


def render_html_to_pdf_bytes(html_content: str, timeout_seconds: int = 30) -> Optional[bytes]:
    """Render an HTML string into binary PDF bytes via headless Chrome."""
    chrome_bin = find_chrome_binary()
    if not chrome_bin:
        logger.warning("Headless Chrome binary not found; cannot render binary PDF.")
        return None

    try:
        with tempfile.TemporaryDirectory(prefix="recrm_pdf_") as tmpdir:
            html_path = Path(tmpdir) / "document.html"
            pdf_path = Path(tmpdir) / "document.pdf"
            html_path.write_text(html_content, encoding="utf-8")

            cmd = [
                chrome_bin,
                "--headless",
                "--disable-gpu",
                "--no-sandbox",
                "--disable-dev-shm-usage",
                "--disable-software-rasterizer",
                "--no-pdf-header-footer",
                "--print-to-pdf-no-header",
                f"--print-to-pdf={pdf_path}",
                html_path.as_uri(),
            ]
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=timeout_seconds,
            )
            if proc.returncode != 0 or not pdf_path.is_file():
                logger.warning(
                    "Chrome headless PDF failed (rc=%s): %s",
                    proc.returncode,
                    (proc.stderr or "")[:300],
                )
                return None

            pdf_bytes = pdf_path.read_bytes()
            if not pdf_bytes.startswith(b"%PDF"):
                logger.warning("Chrome output did not begin with %%PDF signature.")
                return None
            return pdf_bytes
    except Exception as exc:
        logger.error("Unexpected error generating PDF bytes: %s", exc, exc_info=True)
        return None


async def async_render_html_to_pdf_bytes(html_content: str, timeout_seconds: int = 30) -> Optional[bytes]:
    """Non-blocking async wrapper for headless Chrome PDF generation."""
    return await asyncio.to_thread(render_html_to_pdf_bytes, html_content, timeout_seconds)
