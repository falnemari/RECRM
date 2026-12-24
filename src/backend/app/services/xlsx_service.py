"""
Pure-Python OOXML (.xlsx) workbook generator for localized RTL Arabic enterprise reports.
Generates multi-sheet styled workbooks without external dependencies:
  - Sheet 1: الملخص التنفيذي (Executive Summary KPIs)
  - Sheet 2: البيانات التفصيلية (Detailed Tabular Dataset with AutoFilter)
"""
from __future__ import annotations

import io
import re
import zipfile
from datetime import datetime, timezone, timedelta
from typing import Any, Dict, List, Optional, Tuple
from xml.sax.saxutils import escape

_INVALID_XML_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def _xml_clean(val: Any) -> str:
    if val is None:
        return ""
    s = _INVALID_XML_RE.sub("", str(val))
    return escape(s)


def _col_letter(idx_1based: int) -> str:
    res = []
    n = idx_1based
    while n > 0:
        n, rem = divmod(n - 1, 26)
        res.append(chr(65 + rem))
    return "".join(reversed(res))


def _is_numeric(val: Any) -> bool:
    return isinstance(val, (int, float)) and not isinstance(val, bool)


def _cell_xml(col_idx: int, row_idx: int, val: Any, style_id: int) -> str:
    ref = f"{_col_letter(col_idx)}{row_idx}"
    if _is_numeric(val):
        return f'<c r="{ref}" s="{style_id}" t="n"><v>{val}</v></c>'
    txt = _xml_clean(val)
    return f'<c r="{ref}" s="{style_id}" t="inlineStr"><is><t xml:space="preserve">{txt}</t></is></c>'


def _build_styles_xml() -> str:
    return """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
  <numFmts count="1">
    <numFmt numFmtId="164" formatCode="#,##0.00"/>
  </numFmts>
  <fonts count="4">
    <font><sz val="11"/><color rgb="FF0F172A"/><name val="Arial"/></font>
    <font><b/><sz val="13"/><color rgb="FFFFFFFF"/><name val="Arial"/></font>
    <font><b/><sz val="11"/><color rgb="FFFFFFFF"/><name val="Arial"/></font>
    <font><b/><sz val="11"/><color rgb="FF1E293B"/><name val="Arial"/></font>
  </fonts>
  <fills count="6">
    <fill><patternFill patternType="none"/></fill>
    <fill><patternFill patternType="gray125"/></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FF0F172A"/></patternFill></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FF1E3A8A"/></patternFill></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FFF8FAFC"/></patternFill></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FFF1F5F9"/></patternFill></fill>
  </fills>
  <borders count="2">
    <border><left/><right/><top/><bottom/><diagonal/></border>
    <border>
      <left style="thin"><color rgb="FFCBD5E1"/></left>
      <right style="thin"><color rgb="FFCBD5E1"/></right>
      <top style="thin"><color rgb="FFCBD5E1"/></top>
      <bottom style="thin"><color rgb="FFCBD5E1"/></bottom>
      <diagonal/>
    </border>
  </borders>
  <cellStyleXfs count="1">
    <xf numFmtId="0" fontId="0" fillId="0" borderId="0"/>
  </cellStyleXfs>
  <cellXfs count="8">
    <xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>
    <xf numFmtId="0" fontId="1" fillId="2" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="right" vertical="center" readingOrder="2"/></xf>
    <xf numFmtId="0" fontId="2" fillId="3" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center" wrapText="1" readingOrder="2"/></xf>
    <xf numFmtId="0" fontId="0" fillId="0" borderId="1" xfId="0" applyFont="1" applyBorder="1" applyAlignment="1"><alignment horizontal="right" vertical="center" readingOrder="2"/></xf>
    <xf numFmtId="0" fontId="0" fillId="4" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="right" vertical="center" readingOrder="2"/></xf>
    <xf numFmtId="164" fontId="0" fillId="0" borderId="1" xfId="0" applyNumberFormat="1" applyFont="1" applyBorder="1" applyAlignment="1"><alignment horizontal="left" vertical="center"/></xf>
    <xf numFmtId="164" fontId="0" fillId="4" borderId="1" xfId="0" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="left" vertical="center"/></xf>
    <xf numFmtId="0" fontId="3" fillId="5" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="right" vertical="center" readingOrder="2"/></xf>
  </cellXfs>
</styleSheet>"""


def _build_summary_sheet_xml(
    title_ar: str,
    summary_items: List[Tuple[str, Any]],
    total_rows_count: int,
) -> str:
    ksa_now = datetime.now(timezone(timedelta(hours=3))).strftime("%Y-%m-%d %H:%M KSA")
    rows_xml: List[str] = []
    # Row 1: Title banner
    rows_xml.append(
        f'<row r="1" ht="28" customHeight="1">'
        f'{_cell_xml(1, 1, title_ar, 1)}{_cell_xml(2, 1, "", 1)}'
        f"</row>"
    )
    # Row 2: Subtitle / timestamp
    rows_xml.append(
        f'<row r="2" ht="20" customHeight="1">'
        f'{_cell_xml(1, 2, "تاريخ وتوقيت الإصدار", 7)}{_cell_xml(2, 2, ksa_now, 3)}'
        f"</row>"
    )
    rows_xml.append(
        f'<row r="3" ht="20" customHeight="1">'
        f'{_cell_xml(1, 3, "إجمالي السجلات المصدّرة", 7)}{_cell_xml(2, 3, total_rows_count, 5)}'
        f"</row>"
    )
    # Row 4: Table headers
    rows_xml.append(
        f'<row r="5" ht="24" customHeight="1">'
        f'{_cell_xml(1, 5, "المؤشر التنفيذي", 2)}{_cell_xml(2, 5, "القيمة", 2)}'
        f"</row>"
    )
    r_idx = 6
    for idx, (label, val) in enumerate(summary_items):
        is_odd = (idx % 2) == 1
        lbl_style = 4 if is_odd else 3
        val_style = (6 if is_odd else 5) if _is_numeric(val) else lbl_style
        rows_xml.append(
            f'<row r="{r_idx}" ht="20" customHeight="1">'
            f'{_cell_xml(1, r_idx, label, lbl_style)}{_cell_xml(2, r_idx, val, val_style)}'
            f"</row>"
        )
        r_idx += 1

    return f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
  <sheetViews><sheetView workbookViewId="0" rightToLeft="1"/></sheetViews>
  <sheetFormatPr defaultRowHeight="20"/>
  <cols>
    <col min="1" max="1" width="38" customWidth="1"/>
    <col min="2" max="2" width="28" customWidth="1"/>
  </cols>
  <sheetData>{"".join(rows_xml)}</sheetData>
  <mergeCells count="1"><mergeCell ref="A1:B1"/></mergeCells>
</worksheet>"""


def _build_data_sheet_xml(
    title_ar: str,
    headers: List[str],
    data_rows: List[List[Any]],
) -> str:
    ncols = max(1, len(headers))
    last_col = _col_letter(ncols)

    # Calculate adaptive column widths (capped between 14 and 42)
    widths = [max(14, len(str(h)) + 6) for h in headers]
    for row in data_rows[:250]:
        for i, val in enumerate(row):
            if i < len(widths):
                widths[i] = min(44, max(widths[i], len(str(val or "")) + 4))

    cols_xml = "".join(
        f'<col min="{i + 1}" max="{i + 1}" width="{w}" customWidth="1"/>'
        for i, w in enumerate(widths)
    )

    rows_xml: List[str] = []
    # Row 1: Title banner across all columns
    banner_cells = [_cell_xml(1, 1, f"{title_ar} — البيانات التفصيلية ({len(data_rows)} سجل)", 1)]
    for c in range(2, ncols + 1):
        banner_cells.append(_cell_xml(c, 1, "", 1))
    rows_xml.append(f'<row r="1" ht="26" customHeight="1">{"".join(banner_cells)}</row>')

    # Row 2: Column Headers
    hdr_cells = [_cell_xml(c + 1, 2, h, 2) for c, h in enumerate(headers)]
    rows_xml.append(f'<row r="2" ht="24" customHeight="1">{"".join(hdr_cells)}</row>')

    # Rows 3+: Data rows
    for r_offset, row in enumerate(data_rows):
        r_idx = r_offset + 3
        is_odd = (r_offset % 2) == 1
        row_cells = []
        for c_idx, val in enumerate(row):
            if _is_numeric(val):
                style = 6 if is_odd else 5
            else:
                style = 4 if is_odd else 3
            row_cells.append(_cell_xml(c_idx + 1, r_idx, val, style))
        rows_xml.append(f'<row r="{r_idx}" ht="19" customHeight="1">{"".join(row_cells)}</row>')

    last_row = max(2, len(data_rows) + 2)
    merge_xml = f'<mergeCells count="1"><mergeCell ref="A1:{last_col}1"/></mergeCells>' if ncols > 1 else ""
    autofilter_xml = f'<autoFilter ref="A2:{last_col}{last_row}"/>'

    return f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
  <sheetViews><sheetView workbookViewId="0" rightToLeft="1"/></sheetViews>
  <sheetFormatPr defaultRowHeight="19"/>
  <cols>{cols_xml}</cols>
  <sheetData>{"".join(rows_xml)}</sheetData>
  {autofilter_xml}
  {merge_xml}
</worksheet>"""


def build_report_xlsx(
    title_ar: str,
    summary_items: List[Tuple[str, Any]],
    headers: List[str],
    data_rows: List[List[Any]],
) -> bytes:
    """Assemble a complete multi-sheet OOXML .xlsx file in memory."""
    buf = io.BytesIO()
    content_types = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>
  <Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>
  <Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>
  <Override PartName="/xl/worksheets/sheet2.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>
</Types>"""

    root_rels = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>
</Relationships>"""

    workbook_xml = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
  <sheets>
    <sheet name="الملخص التنفيذي" sheetId="1" r:id="rId1"/>
    <sheet name="البيانات التفصيلية" sheetId="2" r:id="rId2"/>
  </sheets>
</workbook>"""

    workbook_rels = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>
  <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet2.xml"/>
  <Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>
</Relationships>"""

    styles_xml = _build_styles_xml()
    sheet1_xml = _build_summary_sheet_xml(title_ar, summary_items, len(data_rows))
    eff_headers = headers if headers else ["المؤشر التنفيذي", "القيمة"]
    eff_rows = data_rows if data_rows else [[lbl, val] for lbl, val in summary_items]
    sheet2_xml = _build_data_sheet_xml(title_ar, eff_headers, eff_rows)

    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types.encode("utf-8"))
        zf.writestr("_rels/.rels", root_rels.encode("utf-8"))
        zf.writestr("xl/workbook.xml", workbook_xml.encode("utf-8"))
        zf.writestr("xl/_rels/workbook.xml.rels", workbook_rels.encode("utf-8"))
        zf.writestr("xl/styles.xml", styles_xml.encode("utf-8"))
        zf.writestr("xl/worksheets/sheet1.xml", sheet1_xml.encode("utf-8"))
        zf.writestr("xl/worksheets/sheet2.xml", sheet2_xml.encode("utf-8"))

    return buf.getvalue()
