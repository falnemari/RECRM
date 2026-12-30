"""
RECRM Document Templates & Printable HTML Renderer Engine
==========================================================
Generates official, print-ready, bilingual (Arabic primary) legal, financial,
and technical documents compliant with Saudi Real Estate General Authority (REGA),
ZATCA e-invoicing, Taqeem, and Saudi Building Code standards.
"""

from typing import Dict, Any, Optional, List
from datetime import datetime, date
import json
from app.services.qr_svg import generate_qr_svg
from app.integrations.saudi import _encode_zatca_tlv, ZatcaFatooraAdapter


def get_base_html_wrapper(
    title: str,
    content: str,
    doc_ref: str,
    doc_date: str,
    qr_payload: Optional[str] = None,
    qr_caption: str = "رمز التحقق المعتمد",
) -> str:
    """Wraps document content in a unified official document container with print styling, security seals, and scannable SVG QR code."""
    qr_svg = generate_qr_svg(qr_payload or f"https://recrm.local/verify/{doc_ref}?fal=1200050420&cr=7038078296&date={doc_date}", size_px=82)
    return f"""<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{title} - {doc_ref}</title>
    <!-- Professional Typography -->
    <link rel="stylesheet" href="/ui/fonts/fonts.css">
    <style>
        :root {{
            --primary: #1e3a8a;
            --primary-dark: #0f172a;
            --accent: #2563eb;
            --success: #16a34a;
            --warning: #d97706;
            --danger: #dc2626;
            --border: #cbd5e1;
            --bg-muted: #f8fafc;
            --ar-font: 'Cairo', 'Tajawal', 'Almarai', -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
        }}
        * {{
            box-sizing: border-box;
            font-family: var(--ar-font) !important;
        }}
        body {{
            background: #f1f5f9;
            color: #1e293b;
            margin: 0;
            padding: 24px;
            line-height: 1.6;
        }}
        .print-toolbar {{
            max-width: 960px;
            margin: 0 auto 16px auto;
            display: flex;
            justify-content: space-between;
            align-items: center;
            background: #ffffff;
            padding: 12px 20px;
            border-radius: 8px;
            box-shadow: 0 1px 3px rgba(0,0,0,0.08);
            border: 1px solid var(--border);
        }}
        .btn-print {{
            background: #1e3a8a;
            color: white;
            border: none;
            padding: 8px 18px;
            border-radius: 6px;
            font-weight: 700;
            cursor: pointer;
            display: inline-flex;
            align-items: center;
            gap: 8px;
            font-size: 0.9em;
            transition: 0.2s ease;
        }}
        .btn-print:hover {{
            background: #2563eb;
        }}
        .doc-page {{
            background: #ffffff;
            max-width: 960px;
            margin: 0 auto;
            padding: 48px;
            border-radius: 10px;
            box-shadow: 0 4px 15px rgba(0,0,0,0.06);
            border: 1px solid var(--border);
            position: relative;
        }}
        .doc-header {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            border-bottom: 2px solid var(--primary);
            padding-bottom: 20px;
            margin-bottom: 24px;
        }}
        .header-brand h1 {{
            font-size: 1.35em;
            font-weight: 800;
            color: var(--primary-dark);
            margin: 0 0 4px 0;
        }}
        .header-brand h2 {{
            font-size: 0.9em;
            font-weight: 600;
            color: #475569;
            margin: 0 0 6px 0;
        }}
        .header-brand p {{
            font-size: 0.78em;
            color: #64748b;
            margin: 0;
            line-height: 1.4;
        }}
        .header-meta {{
            text-align: left;
            font-size: 0.82em;
            color: #334155;
            background: var(--bg-muted);
            padding: 10px 14px;
            border-radius: 6px;
            border: 1px solid var(--border);
            min-width: 220px;
        }}
        .header-meta div {{
            margin-bottom: 3px;
        }}
        .header-meta div:last-child {{
            margin-bottom: 0;
        }}
        .doc-title-block {{
            text-align: center;
            margin: 20px 0 28px 0;
            position: relative;
        }}
        .doc-title-block h3 {{
            font-size: 1.5em;
            font-weight: 800;
            color: var(--primary);
            margin: 0 0 6px 0;
            display: inline-block;
            border-bottom: 3px solid var(--accent);
            padding-bottom: 4px;
        }}
        .doc-subtitle {{
            font-size: 0.95em;
            color: #64748b;
            margin: 4px 0 0 0;
            font-weight: 500;
        }}
        .info-grid {{
            display: grid;
            grid-template-columns: repeat(2, 1fr);
            gap: 16px;
            background: var(--bg-muted);
            border: 1px solid var(--border);
            border-radius: 8px;
            padding: 16px 20px;
            margin-bottom: 24px;
            font-size: 0.88em;
        }}
        .info-item {{
            display: flex;
            justify-content: space-between;
            border-bottom: 1px dashed #e2e8f0;
            padding-bottom: 4px;
        }}
        .info-label {{
            font-weight: 700;
            color: #475569;
        }}
        .info-val {{
            color: #0f172a;
            font-weight: 600;
        }}
        .section-title {{
            font-size: 1.1em;
            font-weight: 800;
            color: var(--primary-dark);
            border-right: 4px solid var(--accent);
            padding-right: 10px;
            margin: 24px 0 12px 0;
        }}
        table.data-table {{
            width: 100%;
            border-collapse: collapse;
            margin: 12px 0 20px 0;
            font-size: 0.86em;
        }}
        table.data-table th {{
            background: #1e293b;
            color: white;
            font-weight: 700;
            padding: 8px 12px;
            text-align: right;
            border: 1px solid #1e293b;
        }}
        table.data-table td {{
            padding: 8px 12px;
            border: 1px solid var(--border);
            color: #1e293b;
        }}
        table.data-table tr:nth-child(even) {{
            background: #f8fafc;
        }}
        .badge {{
            display: inline-block;
            padding: 3px 10px;
            border-radius: 4px;
            font-weight: 700;
            font-size: 0.85em;
        }}
        .badge-success {{ background: #dcfce7; color: #15803d; }}
        .badge-warning {{ background: #fef3c7; color: #b45309; }}
        .badge-danger {{ background: #fee2e2; color: #b91c1c; }}
        .badge-info {{ background: #e0f2fe; color: #0369a1; }}
        .badge-primary {{ background: #dbeafe; color: #1d4ed8; }}

        .kpi-row {{
            display: grid;
            grid-template-columns: repeat(4, 1fr);
            gap: 12px;
            margin: 16px 0 24px 0;
        }}
        .kpi-box {{
            background: #f8fafc;
            border: 1px solid var(--border);
            border-radius: 8px;
            padding: 14px;
            text-align: center;
        }}
        .kpi-box .kpi-num {{
            font-size: 1.3em;
            font-weight: 800;
            color: var(--primary);
            margin: 4px 0;
        }}
        .kpi-box .kpi-txt {{
            font-size: 0.78em;
            color: #64748b;
            font-weight: 600;
        }}

        .notice-box {{
            background: #eff6ff;
            border-right: 4px solid var(--accent);
            padding: 14px 18px;
            border-radius: 6px;
            margin: 20px 0;
            font-size: 0.9em;
            line-height: 1.6;
            color: #1e3a8a;
        }}

        .signatures-area {{
            margin-top: 40px;
            padding-top: 24px;
            border-top: 2px solid #e2e8f0;
            display: grid;
            grid-template-columns: repeat(3, 1fr);
            gap: 20px;
            text-align: center;
            font-size: 0.86em;
        }}
        .signature-box {{
            border: 1px dashed var(--border);
            border-radius: 8px;
            padding: 16px;
            background: #fafafa;
        }}
        .signature-role {{
            font-weight: 700;
            color: #334155;
            margin-bottom: 8px;
        }}
        .signature-space {{
            height: 60px;
            display: flex;
            align-items: center;
            justify-content: center;
            color: #94a3b8;
            font-size: 0.8em;
        }}
        .signature-stamp {{
            border: 2px solid #16a34a;
            color: #16a34a;
            border-radius: 50%;
            width: 70px;
            height: 70px;
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 0.75em;
            font-weight: 800;
            transform: rotate(-12deg);
            margin: 0 auto;
        }}

        .qr-placeholder {{
            width: 96px;
            padding: 5px;
            border: 1px solid #cbd5e1;
            background: #ffffff;
            display: flex;
            flex-direction: column;
            align-items: center;
            justify-content: center;
            font-size: 0.65em;
            color: #475569;
            text-align: center;
            border-radius: 6px;
            gap: 3px;
        }}

        .doc-footer {{
            margin-top: 36px;
            padding-top: 16px;
            border-top: 1px solid #e2e8f0;
            display: flex;
            justify-content: space-between;
            align-items: center;
            font-size: 0.75em;
            color: #64748b;
        }}

        @media print {{
            body {{
                background: white;
                padding: 0;
            }}
            .print-toolbar {{
                display: none !important;
            }}
            .doc-page {{
                border: none;
                box-shadow: none;
                padding: 0;
                max-width: 100%;
            }}
        }}
        body.inside-iframe {{
            background: #ffffff;
            padding: 12px;
        }}
        body.inside-iframe .print-toolbar {{
            display: none !important;
        }}
    </style>
</head>
<body>

    <div class="print-toolbar" id="doc-print-toolbar">
        <div>
            <strong>معاينة المستند الرسمي:</strong> {title} — <code>{doc_ref}</code>
        </div>
        <div style="display:flex; gap:10px;">
            <button class="btn-print" onclick="window.print()">🖨️ طباعة المستند (PDF)</button>
            <button class="btn-print" style="background:#64748b;" onclick="closePreviewDoc()">✕ إغلاق</button>
        </div>
    </div>

    <div class="doc-page">
        <!-- Header -->
        <div class="doc-header">
            <div class="header-brand">
                <h1>مكتب معاذ خضر النمري للخدمات العقارية</h1>
                <h2>Muath Khidr Al-Nemari Real Estate Services Office</h2>
                <p>
                    ترخيص الهيئة العامة للعقار (فال للوساطة والتسويق): <strong>1200050420</strong> &bull; السجل التجاري: <strong>7038078296</strong><br>
                    رخصة البلدية: <strong>480325607096</strong> &bull; العاصمة المقدسة (مكة المكرمة) - حي العتيبية - شارع الحج
                </p>
            </div>
            <div style="display: flex; gap: 14px; align-items: center;">
                <div class="qr-placeholder">
                    {qr_svg}
                    <div style="font-size: 0.85em; font-weight: 700; color: #0f172a; line-height: 1.2;">{qr_caption}</div>
                </div>
                <div class="header-meta">
                    <div><strong>الرقم المرجعي:</strong> {doc_ref}</div>
                    <div><strong>التاريخ:</strong> {doc_date}</div>
                    <div><strong>الحالة:</strong> معتمد وموثق</div>
                </div>
            </div>
        </div>

        {content}

        <!-- Footer -->
        <div class="doc-footer">
            <div>
                تم إصدار وتوثيق هذا المستند إلكترونياً عبر منصة RECRM &bull; يحمل هذا المستند حجية الإثبات بموجب نظام التعاملات الإلكترونية السعودي.
            </div>
            <div>
                صفحة 1 من 1 &bull; الرمز المرجعي: {doc_ref}
            </div>
        </div>
    </div>

    <script>
        if (window.self !== window.top) {{
            document.body.classList.add('inside-iframe');
        }}
        function closePreviewDoc() {{
            try {{
                if (window.parent && window.parent !== window) {{
                    if (typeof window.parent.closeModal === 'function') {{
                        window.parent.closeModal('modal-doc-preview');
                        return;
                    }}
                    var m = window.parent.document.getElementById('modal-doc-preview');
                    if (m) {{ m.style.display = 'none'; return; }}
                }}
            }} catch(e) {{}}
            window.close();
        }}
        window.addEventListener('keydown', function(e) {{
            if (e.key === 'Escape') {{
                closePreviewDoc();
            }}
        }});
    </script>
</body>
</html>"""


def render_due_diligence_report(doc: Dict[str, Any], meta: Dict[str, Any]) -> str:
    """Renders the comprehensive Technical & Investment Due Diligence Report (تقرير الفحص الفني والاستثماري)."""
    capex = float(meta.get("estimated_capex_sar") or 0.0)
    price_adj = float(meta.get("suggested_price_adjustment_sar") or capex)
    cond_raw = str(meta.get("structural_condition") or "GOOD").upper()
    rec_raw = str(meta.get("recommendation") or "RECOMMENDED").upper()
    asking_price = float(meta.get("purchase_price") or meta.get("asking_price") or doc.get("asking_price") or meta.get("expected_value") or meta.get("offer_amount") or 0.0)
    prop_name = meta.get("property_name") or (f"{doc.get('project_name', '')} - {doc.get('building_name', '')} - وحدة {doc.get('unit_number', '')}".strip(" -")) or f"الوحدة العقارية #{meta.get('unit_number', '')}"
    customer_name = " ".join((meta.get("customer_name") or doc.get("customer_name") or meta.get("buyer_name") or "المستثمر المستهدف").split())
    inspector_name = " ".join((meta.get("inspector_name") or doc.get("uploaded_by_user_name") or "م. الفاحص المعتمد (فحص مباني)").split())
    unit_num = meta.get("unit_number") or doc.get("unit_number") or "--"
    deed_number = meta.get("deed_number") or meta.get("instrument_number") or (f"صك-{unit_num}" if unit_num != "--" else "موثق إلكترونياً")

    # Structural condition mapping
    cond_map = {
        "EXCELLENT": ("ممتاز (سليم إنشائياً)", "#16a34a", "badge-success", "الهيكل الخرساني والأساسات بحالة إنشائية ممتازة ومطابقة لكافة اشتراطات السلامة"),
        "GOOD": ("سليم ومستقر (جيد)", "#16a34a", "badge-success", "الهيكل الإنشائي سليم ومستقر، فواصل التمدد طبيعية، ولا توجد تصدعات إنشائية جوهرية"),
        "FAIR": ("متوسط (صيانة طفيفة)", "#d97706", "badge-warning", "توجد ملاحظات سطحية وشروخ شعرية غير إنشائية تتطلب معالجة وترميم سطحي"),
        "CRITICAL": ("حرج (تصدعات خطيرة)", "#dc2626", "badge-danger", "رصد هبوط أو تصدعات إنشائية حرجة تتطلب كشفاً هندسياً عاجلاً وتدعيماً")
    }
    cond_label, cond_color, cond_badge_cls, cond_desc = cond_map.get(cond_raw, ("سليم ومستقر", "#16a34a", "badge-success", "الهيكل الإنشائي سليم ومستقر"))

    # Recommendation badge
    if "RECOMMEND" in rec_raw and "ADJUSTMENT" not in rec_raw and "REJECT" not in rec_raw:
        rec_badge = '<span class="badge badge-success">✓ موصى به للاستحواذ</span>'
    elif "ADJUSTMENT" in rec_raw or "PRICE" in rec_raw:
        rec_badge = '<span class="badge badge-warning">⚠ موصى به مع تعديل سعري (CapEx)</span>'
    else:
        rec_badge = '<span class="badge badge-danger">✗ غير موصى به للاستثمار</span>'

    # Saudi Building Code
    sbc_val = meta.get("saudi_building_code_compliant")
    sbc_compliant = sbc_val is True or str(sbc_val).lower() in ("true", "1", "yes")
    sbc_badge = '<span class="badge badge-success">✓ مطابق للكود السعودي SBC</span>' if sbc_compliant else '<span class="badge badge-danger">✗ غير مطابق للكود السعودي</span>'
    sbc_desc = "مطابق لاشتراطات كود البناء السعودي (SBC) ومتطلبات السلامة الحضرية" if sbc_compliant else "توجد ملاحظات فنية تستلزم تصحيحاً للتوافق مع الكود السعودي"
    sbc_status_lbl = "مطابق ومعتمد" if sbc_compliant else "غير مطابق"
    sbc_status_cls = "badge-success" if sbc_compliant else "badge-danger"

    # Technical systems mappings
    hvac_st = str(meta.get("hvac_status") or "OPERATIONAL").upper()
    hvac_map = {
        "OPERATIONAL": ("يعمل بكفاءة عالية", "badge-success", "وحدات التكييف والتهوية مجربة وتعمل بكفاءة تبريد وتدفق هواء ممتازة"),
        "MAINTENANCE_REQUIRED": ("يحتاج صيانة وتحديث", "badge-warning", "تحتاج صيانة دورية، تنظيف مجاري الهواء واستبدال فلاتر وقطع استهلاكية"),
        "FAULTY": ("معطل / يتطلب استبدال", "badge-danger", "وحدات تكييف رئيسية تالفة أو ضواغط محترقة تتطلب استبدالاً وتجديداً")
    }
    hvac_lbl, hvac_badge, hvac_desc = hvac_map.get(hvac_st, ("يعمل بكفاءة عالية", "badge-success", "منظومة التكييف والتهوية بحالة تشغيلية جيدة"))

    elev_st = str(meta.get("elevators_status") or "OPERATIONAL").upper()
    elev_map = {
        "OPERATIONAL": ("تعمل بعقود سارية", "badge-success", "المصاعد مفحوصة وتعمل بسلاسة بموجب عقود صيانة سنوية سارية"),
        "MAINTENANCE_REQUIRED": ("تحتاج صيانة وتحديث", "badge-warning", "تحتاج صيانة دورية، تجديد بطاقات تحكم واختبارات أمان ميكانيكية"),
        "INOPERATIVE": ("متوقفة خارج الخدمة", "badge-danger", "المصاعد متوقفة وتستوجب عمرة ميكانيكية شاملة وشهادة اعتماد فحص")
    }
    elev_lbl, elev_badge, elev_desc = elev_map.get(elev_st, ("تعمل بعقود سارية", "badge-success", "أنظمة المصاعد تعمل بحالة جيدة وموثقة"))

    roof_st = str(meta.get("roofing_and_insulation_status") or "GOOD").upper()
    roof_map = {
        "GOOD": ("عوازل سليمة ومجربة", "badge-success", "عوازل الأسطح بحالة ممتازة وخالية تماماً من آثار التسريب والرطوبة"),
        "NEEDS_REPAIR": ("يحتاج صيانة موضعية", "badge-warning", "يوجد تآكل طفيف في فواصل العزل السطحي يستوجب صيانة وقائية وتجديد"),
        "WATER_LEAKAGE": ("تسريب ورطوبة نشطة", "badge-danger", "رصد تسريبات مياه نشطة وتلف في العوازل يستلزم إزالة وإعادة عزل بالكامل")
    }
    roof_lbl, roof_badge, roof_desc = roof_map.get(roof_st, ("عوازل سليمة ومجربة", "badge-success", "عوازل الأسطح بحالة جيدة"))

    plumb_st = str(meta.get("plumbing_network_status") or "GOOD").upper()
    plumb_map = {
        "GOOD": ("سليمة ومختبرة", "badge-success", "شبكات التغذية والصرف والمضخات تعمل بضغط قياسي وخالية من التسريبات"),
        "NEEDS_REPAIR": ("تحتاج معالجة وصيانة", "badge-warning", "انسدادات أو تسريبات طفيفة في المحابس وشبكات الصرف تحتاج إصلاح")
    }
    plumb_lbl, plumb_badge, plumb_desc = plumb_map.get(plumb_st, ("سليمة ومختبرة", "badge-success", "شبكات السباكة تعمل بانتظام"))

    fire_st = str(meta.get("fire_safety_compliance") or "COMPLIANT").upper()
    fire_map = {
        "COMPLIANT": ("مكتملة ومطابقة", "badge-success", "الشبكات الكهربائية وأنظمة السلامة ومكافحة الحريق معتمدة ومطابقة"),
        "NON_COMPLIANT": ("تحتاج استكمال وتحديث", "badge-warning", "تحتاج تحديث لوحات الإنذار ومضخات الحريق واستيفاء شهادات السلامة")
    }
    fire_lbl, fire_badge, fire_desc = fire_map.get(fire_st, ("مكتملة ومطابقة", "badge-success", "أنظمة السلامة والكهرباء بحالة جيدة"))

    tech_notes = str(meta.get("technical_notes") or "").strip()

    # Determine defective systems and allocate CapEx cleanly
    defective_items = []
    if cond_raw in ("FAIR", "CRITICAL"):
        defective_items.append("الهيكل الإنشائي")
    if not sbc_compliant:
        defective_items.append("كود البناء السعودي")
    if hvac_st in ("MAINTENANCE_REQUIRED", "FAULTY"):
        defective_items.append("منظومة التكييف")
    if elev_st in ("MAINTENANCE_REQUIRED", "INOPERATIVE"):
        defective_items.append("المصاعد الميكانيكية")
    if roof_st in ("NEEDS_REPAIR", "WATER_LEAKAGE"):
        defective_items.append("عزل الأسطح")
    if plumb_st == "NEEDS_REPAIR":
        defective_items.append("شبكة السباكة")
    if fire_st == "NON_COMPLIANT":
        defective_items.append("السلامة والكهرباء")

    # Build technical systems inspection table rows
    systems_rows_html = f"""
            <tr>
                <td>الهيكل الإنشائي والخرسانات</td>
                <td><span class="badge {cond_badge_cls}">{cond_label}</span></td>
                <td>{cond_desc}</td>
                <td>{'0.00 ر.س' if 'الهيكل الإنشائي' not in defective_items else f'{capex:,.2f} ر.س'}</td>
            </tr>
            <tr>
                <td>مطابقة كود البناء السعودي (SBC)</td>
                <td><span class="badge {sbc_status_cls}">{sbc_status_lbl}</span></td>
                <td>{sbc_desc}</td>
                <td>0.00 ر.س</td>
            </tr>
            <tr>
                <td>منظومة التكييف والتهوية (HVAC)</td>
                <td><span class="badge {hvac_badge}">{hvac_lbl}</span></td>
                <td>{hvac_desc}</td>
                <td>{'0.00 ر.س' if 'منظومة التكييف' not in defective_items else f'{capex:,.2f} ر.س'}</td>
            </tr>
            <tr>
                <td>المصاعد والأنظمة الميكانيكية</td>
                <td><span class="badge {elev_badge}">{elev_lbl}</span></td>
                <td>{elev_desc}</td>
                <td>{'0.00 ر.س' if 'المصاعد الميكانيكية' not in defective_items else f'{capex:,.2f} ر.س'}</td>
            </tr>
            <tr>
                <td>العوازل المائية والحرارية للأسطح</td>
                <td><span class="badge {roof_badge}">{roof_lbl}</span></td>
                <td>{roof_desc}</td>
                <td>{'0.00 ر.س' if 'عزل الأسطح' not in defective_items else f'{capex:,.2f} ر.س'}</td>
            </tr>
            <tr>
                <td>شبكات التغذية والصرف (السباكة)</td>
                <td><span class="badge {plumb_badge}">{plumb_lbl}</span></td>
                <td>{plumb_desc}</td>
                <td>0.00 ر.س</td>
            </tr>
            <tr>
                <td>الشبكة الكهربائية والسلامة ومكافحة الحريق</td>
                <td><span class="badge {fire_badge}">{fire_lbl}</span></td>
                <td>{fire_desc}</td>
                <td>0.00 ر.س</td>
            </tr>
    """

    # If CapEx > 0 and no specific system defect was flagged, add explicit general CapEx maintenance row
    if capex > 0 and not defective_items:
        capex_note = tech_notes if tech_notes else "مخصص أعمال الصيانة الوقائية والتهيئة الفنية للأصل الاستثماري"
        systems_rows_html += f"""
            <tr style="background: #fffbeb;">
                <td>مخصص الصيانة الوقائية والتحسينات (CapEx)</td>
                <td><span class="badge badge-warning">تجهيزات تشغيلية</span></td>
                <td>{capex_note}</td>
                <td style="font-weight:700; color:#b45309;">{capex:,.2f} ر.س</td>
            </tr>
        """
    elif tech_notes:
        systems_rows_html += f"""
            <tr style="background: #f8fafc;">
                <td>ملاحظات الفاحص الإضافية</td>
                <td><span class="badge badge-info">ملاحظة هندسية</span></td>
                <td colspan="2">{tech_notes}</td>
            </tr>
        """

    # Rent roll details
    occ_count = int(meta.get("occupied_units") or meta.get("occupied_units_count") or 1)
    tot_units_raw = int(meta.get("total_units") or meta.get("total_units_inspected") or 1)
    tot_units = max(tot_units_raw, occ_count)
    raw_occ_rate = meta.get("actual_occupancy_rate")
    if raw_occ_rate is None:
        raw_occ_rate = meta.get("occupancy_rate")
    try:
        actual_occ_float = float(str(raw_occ_rate).replace("%", "")) if raw_occ_rate is not None else 95.0
    except Exception:
        actual_occ_float = 95.0

    gross_rent = float(meta.get("gross_annual_rent") or meta.get("gross_rent") or meta.get("rent_price") or 0.0)
    rent_roll_verified = meta.get("rent_roll_verified")
    rent_verified = rent_roll_verified is True or str(rent_roll_verified).lower() in ("true", "1", "yes") or rent_roll_verified is None
    rent_badge = '<span class="badge badge-success">✓ تم التحقق عبر منصة إيجار</span>' if rent_verified else '<span class="badge badge-warning">جاري التحقق</span>'
    pm_notes = meta.get("property_manager_interview_notes") or meta.get("property_manager_notes") or meta.get("pm_notes") or "تمت مقابلة المشرف الميداني والتأكد من سريان عقود الإيجار والتزام المستأجرين بالسداد عبر شبكة إيجار."

    # Financial Feasibility Calculations
    p_price = asking_price
    vac_allowance = float(meta.get("annual_vacancy_allowance") or meta.get("vacancy_allowance") or meta.get("vacancy_allowance_sar") or 0.0)
    if vac_allowance == 0.0 and gross_rent > 0 and actual_occ_float < 100.0:
        vac_allowance = gross_rent * (max(0.0, 100.0 - actual_occ_float) / 100.0)

    vac_pct = (vac_allowance / gross_rent * 100.0) if gross_rent > 0 else 0.0
    gross_rent_pct = (gross_rent / p_price * 100.0) if p_price > 0 else 0.0
    eff_gross_income = float(meta.get("effective_gross_income") or meta.get("effective_gross_income_sar") or max(0.0, gross_rent - vac_allowance))
    egi_pct = (eff_gross_income / p_price * 100.0) if p_price > 0 else 0.0
    opex = float(meta.get("annual_operating_expenses") or meta.get("operating_expenses") or meta.get("operating_expenses_opex") or meta.get("operating_expenses_opex_sar") or (gross_rent * 0.10))
    opex_pct = (opex / gross_rent * 100.0) if gross_rent > 0 else 0.0
    noi = float(meta.get("net_operating_income") or meta.get("net_operating_income_noi") or meta.get("net_operating_income_noi_sar") or meta.get("target_noi") or max(0.0, eff_gross_income - opex))
    cap_rate = float(meta.get("cap_rate") or meta.get("cap_rate_percent") or ((noi / p_price * 100.0) if p_price > 0 else 0.0))
    cash_inv = float(meta.get("cash_invested") or meta.get("cash_invested_sar") or p_price)
    coc_return = float(meta.get("cash_on_cash_return_percent") or ((noi / cash_inv * 100.0) if cash_inv > 0 else 0.0))
    adj_price = max(0.0, p_price - price_adj)
    price_adj_pct = (price_adj / p_price * 100.0) if p_price > 0 else 0.0
    total_basis = float(meta.get("total_investment_basis") or (p_price + capex))
    net_yield = float(meta.get("net_yield_percent") or ((noi / total_basis * 100.0) if total_basis > 0 else 0.0))

    content = f"""
    <div class="doc-title-block">
        <h3>تقرير الفحص الفني والاستثماري والنافي للجهالة</h3>
        <div class="doc-subtitle">Investment & Technical Due Diligence Assessment Report</div>
    </div>

    <div class="info-grid">
        <div class="info-item"><span class="info-label">اسم الأصل / العقار:</span><span class="info-val">{prop_name}</span></div>
        <div class="info-item"><span class="info-label">رقم الوحدة:</span><span class="info-val">{unit_num}</span></div>
        <div class="info-item"><span class="info-label">المستثمر المستهدف:</span><span class="info-val">{customer_name}</span></div>
        <div class="info-item"><span class="info-label">المهندس الفاحص:</span><span class="info-val">{inspector_name}</span></div>
        <div class="info-item"><span class="info-label">رقم الصك الإلكتروني:</span><span class="info-val">{deed_number}</span></div>
        <div class="info-item"><span class="info-label">سعر الطلب الأولي (Asking):</span><span class="info-val">{asking_price:,.2f} ريال</span></div>
    </div>

    <div class="kpi-row">
        <div class="kpi-box">
            <div class="kpi-txt">الحالة الإنشائية العامة</div>
            <div class="kpi-num" style="font-size:1.05em; color:{cond_color};">{cond_label}</div>
            <div class="kpi-txt">{sbc_badge}</div>
        </div>
        <div class="kpi-box">
            <div class="kpi-txt">إجمالي CapEx المقدر للعيوب</div>
            <div class="kpi-num" style="color:#d97706;">{capex:,.2f} ر.س</div>
            <div class="kpi-txt">تكلفة الإصلاحات الفنية</div>
        </div>
        <div class="kpi-box">
            <div class="kpi-txt">الخصم المقترح للتفاوض</div>
            <div class="kpi-num" style="color:#dc2626;">{price_adj:,.2f} ر.س</div>
            <div class="kpi-txt">تعديل سعري مع البائع</div>
        </div>
        <div class="kpi-box">
            <div class="kpi-txt">التوصية الاستثمارية النهائية</div>
            <div style="margin-top:6px;">{rec_badge}</div>
        </div>
    </div>

    <div class="section-title">أولاً: تقييم السلامة الفنية والإنشائية (Saudi Building Code SBC)</div>
    <table class="data-table">
        <thead>
            <tr>
                <th>عنصر الفحص والتدقيق</th>
                <th>الحالة الفنية</th>
                <th>الملاحظات والتقييم الهندسي</th>
                <th>تكلفة المعالجة التقديرية (CapEx)</th>
            </tr>
        </thead>
        <tbody>
            {systems_rows_html}
            <tr style="font-weight: bold; background: #f1f5f9;">
                <td colspan="3">إجمالي تكلفة الإصلاحات الرأسمالية (Total Estimated CapEx)</td>
                <td style="color:#b45309; font-size:1.05em;">{capex:,.2f} ر.س</td>
            </tr>
        </tbody>
    </table>

    <div class="section-title">ثانياً: التحقق التجاري وعقود الإشغال الميداني (Rent Roll Verification)</div>
    <p style="font-size:0.88em; color:#334155; margin-bottom:8px;">
        تمت مطابقة جدول الإيجارات مع منصة <strong>إيجار الموحدة</strong> ومقابلة المشرف الميداني للعقار:
    </p>
    <div class="info-grid">
        <div class="info-item"><span class="info-label">إجمالي الوحدات المشغولة:</span><span class="info-val">{occ_count} من أصل {tot_units} وحدة</span></div>
        <div class="info-item"><span class="info-label">نسبة الإشغال الفعلية:</span><span class="info-val">{actual_occ_float:.1f}%</span></div>
        <div class="info-item"><span class="info-label">إجمالي الإيجارات السنوية المحصلة:</span><span class="info-val">{gross_rent:,.2f} ريال</span></div>
        <div class="info-item"><span class="info-label">حالة التوثيق في شبكة إيجار:</span><span class="info-val">{rent_badge}</span></div>
    </div>
    <div style="font-size:0.84em; background:#f8fafc; border:1px solid #e2e8f0; border-radius:6px; padding:8px 12px; margin-top:8px; color:#334155;">
        <strong>ملاحظات المشرف الميداني / مدير الأملاك:</strong> {pm_notes}
    </div>

    <div class="section-title">ثالثاً: دراسة الجدوى والتحليل المالي الاستثماري (Financial Baseline & Feasibility Analysis)</div>
    <p style="font-size:0.88em; color:#334155; margin-bottom:8px;">
        مؤشرات التدفق النقدي والعوائد الاستثمارية المستهدفة بعد أخذ نتائج الفحص الميداني ومخصصات الـ CapEx في الحسبان:
    </p>
    <table class="data-table">
        <thead>
            <tr>
                <th>المؤشر المالي / الاستثماري</th>
                <th>القيمة الأساسية (SAR)</th>
                <th>النسبة المئوية (%)</th>
                <th>الأثر والتحليل المالي</th>
            </tr>
        </thead>
        <tbody>
            <tr>
                <td>سعر الاستحواذ المبدئي (Initial Asking Price)</td>
                <td style="font-weight:700;">{p_price:,.2f} ر.س</td>
                <td>100.00%</td>
                <td>القيمة التعاقدية المعروضة قبل تطبيق نتائج الفحص الفني</td>
            </tr>
            <tr>
                <td>إجمالي الدخل الإيجاري السنوي (Gross Potential Rent)</td>
                <td style="font-weight:700; color:#16a34a;">{gross_rent:,.2f} ر.س</td>
                <td>{gross_rent_pct:.2f}%</td>
                <td>إجمالي الإيجارات وفق العقود وسجلات منصة إيجار</td>
            </tr>
            <tr>
                <td>مخصص الشغور والتعثر التشغيلي (Vacancy Allowance)</td>
                <td style="font-weight:700; color:#dc2626;">-{vac_allowance:,.2f} ر.س</td>
                <td>{vac_pct:.2f}%</td>
                <td>مخصص محسوب بناءً على نسبة الإشغال الفعلي ({actual_occ_float:.1f}%)</td>
            </tr>
            <tr>
                <td>الدخل الإيجاري الفعلي المحقق (Effective Gross Income - EGI)</td>
                <td style="font-weight:700; color:#0369a1;">{eff_gross_income:,.2f} ر.س</td>
                <td>{egi_pct:.2f}%</td>
                <td>صافي التدفق الإيجاري الفعلي المحصل سنوياً</td>
            </tr>
            <tr>
                <td>مصاريف التشغيل السنوية (Operating Expenses - OPEX)</td>
                <td style="font-weight:700; color:#dc2626;">-{opex:,.2f} ر.س</td>
                <td>{opex_pct:.2f}%</td>
                <td>تشمل الصيانة الدورية، الحراسة، التأمين وإدارة الأملاك</td>
            </tr>
            <tr style="background:#f0fdf4; font-weight:700;">
                <td style="color:#15803d;">صافي الدخل التشغيلي السنوي (Net Operating Income - NOI)</td>
                <td style="color:#15803d; font-size:1.05em;">{noi:,.2f} ر.س</td>
                <td style="color:#15803d; font-size:1.05em;">{cap_rate:.2f}% (Cap Rate)</td>
                <td style="color:#15803d;">معدل الرسملة الصافي المحقق على سعر الأصل</td>
            </tr>
            <tr>
                <td>رأس المال النقدي المستثمر (Equity / Cash Invested)</td>
                <td style="font-weight:700;">{cash_inv:,.2f} ر.س</td>
                <td>--</td>
                <td>إجمالي السيولة النقدية المستثمرة (شاملاً رأس المال وتكاليف الاستحواذ)</td>
            </tr>
            <tr style="background:#f8fafc; font-weight:700;">
                <td style="color:#0284c7;">العائد على النقد المستثمر (Cash-on-Cash Return - CoC)</td>
                <td style="color:#0284c7; font-size:1.05em;">{noi:,.2f} ر.س سنوياً</td>
                <td style="color:#0284c7; font-size:1.05em;">{coc_return:.2f}%</td>
                <td style="color:#0284c7;">العائد النقدي الفعلي السنوي على رأس المال المدفوع</td>
            </tr>
            <tr>
                <td>المصاريف الرأسمالية المطلوبة للإصلاح (Estimated CapEx)</td>
                <td style="font-weight:700; color:#d97706;">{capex:,.2f} ر.س</td>
                <td>--</td>
                <td>مخصص مالي لتسوية الملاحظات الفنية وإعادة تأهيل الأصل</td>
            </tr>
            <tr style="background:#eff6ff; font-weight:700;">
                <td style="color:#1d4ed8;">سعر الاستحواذ المستهدف بعد خصم الـ CapEx (Adjusted Target Price)</td>
                <td style="color:#1d4ed8; font-size:1.05em;">{adj_price:,.2f} ر.س</td>
                <td style="color:#1d4ed8; font-size:1.05em;">-{price_adj_pct:.2f}% خصم</td>
                <td style="color:#1d4ed8;">القيمة العادلة للتفاوض لحماية العائد الاستثماري</td>
            </tr>
        </tbody>
    </table>

    <div class="notice-box">
        <strong>خلاصة القرار الاستثماري والتوصية الفنية:</strong><br>
        أظهر الفحص الميداني أن العقار يتمتع بحالة إنشائية آمنة (<strong>{cond_label}</strong>) ونسبة إشغال فعلية تبلغ <strong>{actual_occ_float:.1f}%</strong> 
        بإجمالي دخل إيجاري محقق قدره <strong>{gross_rent:,.2f} ريال</strong> سنوياً. 
        ولحماية العائد الاستثماري المستهدف (معدل رسملة Cap Rate يبلغ <strong>{cap_rate:.2f}%</strong> وعائد على النقد CoC يبلغ <strong>{coc_return:.2f}%</strong>)، 
        توصي الدراسة بحسم مبلغ <strong>{price_adj:,.2f} ريال</strong> للتفاوض مع البائع لتغطية نفقات الـ CapEx الموضحة أعلاه، 
        ليكون سعر الاستحواذ المستهدف بعد التعديل <strong>{adj_price:,.2f} ريال</strong>.
    </div>

    <div class="signatures-area">
        <div class="signature-box">
            <div class="signature-role">المهندس / الاستشاري الفاحص المعتمد</div>
            <div class="signature-space" style="font-weight:700; color:#0f172a; font-size:0.95em;">{inspector_name}</div>
            <div style="font-size:0.75em; color:#64748b;">رخصة الهيئة السعودية للمهندسين</div>
        </div>
        <div class="signature-box">
            <div class="signature-role">ختم الاعتماد الفني والمطابقة</div>
            <div class="signature-stamp">معتمد فحصاً</div>
            <div style="font-size:0.75em; color:#64748b; margin-top:4px;">RECRM Inspection Dept</div>
        </div>
        <div class="signature-box">
            <div class="signature-role">المستثمر / المشتري المستهدف</div>
            <div class="signature-space" style="font-weight:700; color:#0f172a; font-size:0.95em;">{customer_name}</div>
            <div style="font-size:0.75em; color:#64748b;">اطّلع وأقر بالتوصية الفنية والاستثمارية</div>
        </div>
    </div>
    """
    return content


def render_counter_offer_letter(doc: Dict[str, Any], meta: Dict[str, Any]) -> str:
    """Renders the official CapEx Price Discount Negotiation Letter (خطاب التفاوض وتعديل السعر)."""
    orig_price = float(meta.get("original_price") or meta.get("asking_price") or meta.get("offer_amount") or 0.0)
    discount = float(meta.get("discount_amount") or meta.get("suggested_price_adjustment_sar") or 0.0)
    revised_price = max(0.0, orig_price - discount)
    seller_name = meta.get("seller_name") or meta.get("owner_name") or "الطرف البائع"
    buyer_name = meta.get("buyer_name") or meta.get("customer_name") or "المستثمر مقدم العرض"
    prop_name = meta.get("property_name") or f"الوحدة العقارية {meta.get('unit_number', '')}"

    content = f"""
    <div class="doc-title-block">
        <h3>خطاب طلب تعديل سعري رسمي وتفاوض CapEx</h3>
        <div class="doc-subtitle">Official Price Adjustment Request & Negotiation Notice</div>
    </div>

    <div style="font-size:0.92em; line-height:1.8; margin-bottom:20px;">
        <p><strong>إلى المكرم / السادة:</strong> {seller_name} المحترمين<br>
        <strong>الموضوع:</strong> نتائج الفحص الفني وطلب تعديل قيمة الاستحواذ للعقار: <strong>{prop_name}</strong> (صك: {meta.get("deed_number", "310124009852")})
        </p>

        <p>
            السلام عليكم ورحمة الله وبركاته،،،<br>
            بالإشارة إلى رغبتنا الاستثمارية في الاستحواذ على الأصل الموضح أعلاه، وإلى مرحلة الفحص الفني والاستثماري النافي للجهالة التي تم إجراؤها من قبل الفريق الهندسي المختص والمعتمد؛
            نود إحاطتكم بأنه بعد استكمال المعاينة الميدانية التفصيلية والاختبارات الفنية وفق كود البناء السعودي (SBC)، تبين وجود بعض الملاحظات الفنية والعيوب التشغيلية التي تستلزم إصلاحات رأسمالية مستعجلة (CapEx) مقدرة بمبلغ:
            <strong style="color:#d97706;">{discount:,.2f} ريال سعودي</strong> (مرفق به تقرير الفحص الفني المفصل رقم: {meta.get("report_ref", "DDR-63")}).
        </p>
    </div>

    <div class="section-title">جدول التسوية المالية المقترحة للاستحواذ النهائي:</div>
    <table class="data-table">
        <thead>
            <tr>
                <th>البيان المالي</th>
                <th>المبلغ الأصلي المعروض</th>
                <th>مبلغ التعديل (خصم CapEx)</th>
                <th>القيمة المعدلة النهائية المقترحة</th>
            </tr>
        </thead>
        <tbody>
            <tr>
                <td><strong>سعر الاستحواذ الأساسي (Acquisition Price)</strong></td>
                <td>{orig_price:,.2f} ر.س</td>
                <td style="color:#dc2626; font-weight:bold;">-{discount:,.2f} ر.س</td>
                <td style="color:#16a34a; font-weight:bold; font-size:1.1em;">{revised_price:,.2f} ر.س</td>
            </tr>
            <tr>
                <td>ضريبة التصرفات العقارية (5% RETT)</td>
                <td>{orig_price * 0.05:,.2f} ر.س</td>
                <td>-{discount * 0.05:,.2f} ر.س</td>
                <td>{revised_price * 0.05:,.2f} ر.س</td>
            </tr>
            <tr>
                <td>سعي الوساطة والتسويق (2.5% + ضريبة القيمة المضافة)</td>
                <td>{orig_price * 0.02875:,.2f} ر.س</td>
                <td>-{discount * 0.02875:,.2f} ر.س</td>
                <td>{revised_price * 0.02875:,.2f} ر.س</td>
            </tr>
            <tr style="background:#f1f5f9; font-weight:bold;">
                <td>إجمالي التكلفة الاستثمارية الشاملة (Total Basis)</td>
                <td>{orig_price * 1.07875:,.2f} ر.س</td>
                <td style="color:#dc2626;">-{discount * 1.07875:,.2f} ر.س</td>
                <td style="color:#1e3a8a; font-size:1.15em;">{revised_price * 1.07875:,.2f} ر.س</td>
            </tr>
        </tbody>
    </table>

    <div class="notice-box">
        <strong>بنود وضوابط العرض المعدل:</strong><br>
        1. يسري هذا العرض المالي لمدة <strong>خمسة (5) أيام عمل</strong> من تاريخ استلامه.<br>
        2. عند موافقتكم الكريمة، يتم التوقيع الفوري على ملحق اتفاقية البيع المبدئية وتجهيز شيك الإفراغ المصرفي أو التحويل المباشر عبر السجل العقاري / البورصة العقارية بوزارة العدل.<br>
        3. يتحمل المشتري مسؤولية تنفيذ كافة أعمال الصيانة والإصلاحات الرأسمالية المحددة في تقرير الفحص بعد استلام العقار.
    </div>

    <div class="signatures-area">
        <div class="signature-box">
            <div class="signature-role">المستثمر مقدم العرض</div>
            <div class="signature-space">{buyer_name}</div>
            <div style="font-size:0.75em; color:#64748b;">توقيع واعتماد العرض</div>
        </div>
        <div class="signature-box">
            <div class="signature-role">الوسيط العقاري المعتمد فال</div>
            <div class="signature-stamp">معتمد وسيطاً</div>
            <div style="font-size:0.75em; color:#64748b; margin-top:4px;">مكتب معاذ خضر النمري</div>
        </div>
        <div class="signature-box">
            <div class="signature-role">موافقة وقبول المالك / البائع</div>
            <div class="signature-space">{seller_name}</div>
            <div style="font-size:0.75em; color:#64748b;">الختم والتاريخ</div>
        </div>
    </div>
    """
    return content


def render_baseline_financial_sheet(doc: Dict[str, Any], meta: Dict[str, Any]) -> str:
    """Renders the Investment Baseline Financial Model Sheet (ورقة خط الأساس المالي والاستثماري للأصل)."""
    acq_price = float(meta.get("acquisition_price") or meta.get("purchase_price_sar") or meta.get("asking_price") or meta.get("offer_amount") or 0.0)
    equity = float(meta.get("equity") or acq_price)
    gross_rent = float(meta.get("gross_annual_rent") or (acq_price * 0.08 if acq_price > 0 else 0.0))
    target_noi = float(meta.get("target_noi") or (gross_rent * 0.88 if gross_rent > 0 else 0.0))
    opex = max(0.0, gross_rent - target_noi)
    cap_rate = (target_noi / acq_price * 100) if acq_price > 0 else 7.14
    coc_return = (target_noi / equity * 100) if equity > 0 else 7.14

    prop_name = meta.get("property_name") or f"الأصل العقاري #{meta.get('unit_number', '')}"
    cust_name = meta.get("customer_name") or "المستثمر المستهدف"

    content = f"""
    <div class="doc-title-block">
        <h3>ورقة خط الأساس المالي والأداء الاستثماري للأصل</h3>
        <div class="doc-subtitle">Asset Investment Baseline Financial Performance Sheet</div>
    </div>

    <div class="info-grid">
        <div class="info-item"><span class="info-label">الأصل الاستثماري:</span><span class="info-val">{prop_name}</span></div>
        <div class="info-item"><span class="info-label">المستثمر:</span><span class="info-val">{cust_name}</span></div>
        <div class="info-item"><span class="info-label">تاريخ تأسيس خط الأساس:</span><span class="info-val">{meta.get("baseline_date", date.today().isoformat())}</span></div>
        <div class="info-item"><span class="info-label">الأفق الاستثماري المستهدف:</span><span class="info-val">{meta.get("horizon_years", "5")} سنوات</span></div>
    </div>

    <div class="kpi-row">
        <div class="kpi-box">
            <div class="kpi-txt">سعر الاستحواذ المعتمد</div>
            <div class="kpi-num">{acq_price:,.2f} ر.س</div>
            <div class="kpi-txt">بعد خصم CapEx</div>
        </div>
        <div class="kpi-box">
            <div class="kpi-txt">صافي الدخل التشغيلي المستهدف (NOI)</div>
            <div class="kpi-num" style="color:#16a34a;">{target_noi:,.2f} ر.س</div>
            <div class="kpi-txt">سنوياً قبل الضرائب</div>
        </div>
        <div class="kpi-box">
            <div class="kpi-txt">معدل الرسملة الأساسي (Cap Rate)</div>
            <div class="kpi-num" style="color:#0284c7;">{cap_rate:.2f}%</div>
            <div class="kpi-txt">Baseline Cap Rate</div>
        </div>
        <div class="kpi-box">
            <div class="kpi-txt">العائد على النقد المستثمر (CoC)</div>
            <div class="kpi-num" style="color:#7c3aed;">{coc_return:.2f}%</div>
            <div class="kpi-txt">Cash-on-Cash Return</div>
        </div>
    </div>

    <div class="section-title">التدفقات النقدية التشغيلية وخط الأساس المعتمد:</div>
    <table class="data-table">
        <thead>
            <tr>
                <th>البند المالي والتشغيلي</th>
                <th>المبلغ السنوي (SAR)</th>
                <th>النسبة من الدخل الإجمالي</th>
                <th>الملاحظات التشغيلية</th>
            </tr>
        </thead>
        <tbody>
            <tr>
                <td><strong>إجمالي الدخل الإيجاري السنوي المتوقع (Gross Potential Rent)</strong></td>
                <td>{gross_rent:,.2f} ر.س</td>
                <td>100.0%</td>
                <td>بناءً على عقود إيجار موثقة</td>
            </tr>
            <tr>
                <td>مخصص الشغور والتحصيل (Vacancy & Credit Loss 3%)</td>
                <td style="color:#dc2626;">-{gross_rent * 0.03:,.2f} ر.س</td>
                <td>-3.0%</td>
                <td>معيار تحفظي لإعادة تأجير الوحدات</td>
            </tr>
            <tr>
                <td>مصاريف التشغيل والصيانة والإدارة (OpEx)</td>
                <td style="color:#dc2626;">-{opex:,.2f} ر.س</td>
                <td>-{opex / gross_rent * 100:.1f}%</td>
                <td>إدارة أملاك، حراسة، نظافة، صيانة وقائية</td>
            </tr>
            <tr style="font-weight: bold; background: #f0fdf4;">
                <td style="color:#15803d;">صافي الدخل التشغيلي المستهدف (Target NOI)</td>
                <td style="color:#15803d; font-size:1.15em;">{target_noi:,.2f} ر.س</td>
                <td>{target_noi / gross_rent * 100:.1f}%</td>
                <td>الأساس لقياس عوائد الأصل الربعية</td>
            </tr>
        </tbody>
    </table>

    <div class="notice-box">
        <strong>خطة المراقبة والمقارنة الدورية:</strong><br>
        يتم اعتماد هذه الأرقام كخط أساس ومقارنتها ربع سنوي مع التحصيل الفعلي في شاشة <strong>"مراقبة ومقارنة العوائد الفعلية"</strong>.
        في حال انحراف التحصيل بأكثر من 5% يتم تشغيل إجراءات الضبط التشغيلي وإعادة تسعير الوحدات الشاغرة فوراً.
    </div>

    <div class="signatures-area">
        <div class="signature-box">
            <div class="signature-role">محلل الاستثمار العقاري</div>
            <div class="signature-space">سلطان المنيع</div>
            <div style="font-size:0.75em; color:#64748b;">إدارة المحافظ الاستثمارية</div>
        </div>
        <div class="signature-box">
            <div class="signature-role">اعتماد إدارة الاستثمار</div>
            <div class="signature-stamp">معتمد مالياً</div>
            <div style="font-size:0.75em; color:#64748b; margin-top:4px;">RECRM Financial Review</div>
        </div>
        <div class="signature-box">
            <div class="signature-role">المستثمر المستفيد</div>
            <div class="signature-space">{meta.get("customer_name", "معاذ النمري")}</div>
            <div style="font-size:0.75em; color:#64748b;">موافقة على خط الأساس</div>
        </div>
    </div>
    """
    return content


def render_investment_comparative_report(doc: Dict[str, Any], meta: Dict[str, Any]) -> str:
    """Renders the Multi-Asset Comparative Investment Feasibility & Yield Benchmark Report (تقرير المفاضلة والتحليل المالي المقارن للوحدات الاستثمارية)."""
    cust_name = meta.get("customer_name") or "المستثمر المستهدف"
    cust_mobile = meta.get("customer_mobile") or "--"
    advisor_name = meta.get("advisor_name") or "مستشار الاستثمار العقاري"
    comp_date = meta.get("comparison_date") or str(doc.get("issued_at") or doc.get("created_at") or date.today())[:10]
    rec_notes = meta.get("recommendation_notes") or "تمت دراسة ومقارنة العوائد الاستثمارية للوحدات المرشحة واختيار الأصل الأعلى أداءً واستقراراً تأجيرياً."
    primary_unit_id = meta.get("primary_unit_id")
    compared_units = meta.get("compared_units") or []

    # If compared_units is empty, build from meta
    if not compared_units:
        p_price = float(meta.get("purchase_price") or meta.get("acquisition_price") or 0.0)
        g_rent = float(meta.get("gross_annual_rent") or 0.0)
        vac = float(meta.get("annual_vacancy_allowance") or 0.0)
        opex = float(meta.get("annual_operating_expenses") or 0.0)
        noi = max(0.0, g_rent - vac - opex)
        cap = (noi / p_price * 100) if p_price > 0 else 0.0
        compared_units = [{
            "unit_id": meta.get("unit_id") or "Unit-01",
            "unit_number": meta.get("unit_number") or meta.get("unit_id") or "INV-01",
            "property_type": meta.get("property_type") or "وحدة استثمارية",
            "area_sqm": meta.get("area_sqm") or "--",
            "purchase_price": p_price,
            "acquisition_costs": float(meta.get("acquisition_costs") or 0.0),
            "cash_invested": float(meta.get("cash_invested") or p_price),
            "gross_annual_rent": g_rent,
            "annual_vacancy_allowance": vac,
            "annual_operating_expenses": opex,
            "net_operating_income": noi,
            "gross_yield_percent": (g_rent / p_price * 100) if p_price > 0 else 0.0,
            "cap_rate": cap,
            "cash_on_cash_return_percent": cap,
            "payback_years": round(p_price / noi, 1) if noi > 0 else 0.0,
            "is_primary": True
        }]

    is_single = (len(compared_units) == 1)
    prim_u = next((u for u in compared_units if u.get("is_primary") or str(u.get("unit_id")) == str(primary_unit_id)), compared_units[0])
    doc_main_title = "دراسة الجدوى والعوائد الاستثمارية للأصل العقاري" if is_single else "تقرير المفاضلة والتحليل المالي المقارن للوحدات الاستثمارية"
    doc_sub_title = "Asset Investment Feasibility & Returns Analysis Report" if is_single else "Multi-Asset Comparative Investment Feasibility & Yield Benchmark Report"
    scope_label = "نطاق الدراسة:" if is_single else "عدد الوحدات المرشحة للمفاضلة:"
    scope_val = "أصل استثماري محدد (دراسة جدوى شاملة)" if is_single else f"{len(compared_units)} أصول عقارية"
    kpi_header_txt = f"⭐ مؤشرات الأصل الاستثماري المعتمد للاستحواذ ({prim_u.get('unit_number') or prim_u.get('unit_id')}):" if is_single else f"⭐ مؤشرات الأصل الاستثماري الموصى به للاستحواذ ({prim_u.get('unit_number') or prim_u.get('unit_id')}):"
    kpi_badge_txt = "Approved Investment Asset" if is_single else "Top Recommended Asset"
    table_sec_title = "التحليل المالي المعياري وتفاصيل تدفقات الأصل الاستثماري:" if is_single else "مصفوفة المقارنة والمفاضلة المالية التفصيلية بين الوحدات المرشحة:"
    badge_txt = "⭐ الأصل المعتمد للاستحواذ" if is_single else "⭐ الخيار الموصى به للاستحواذ"

    # Table headers
    th_cols = ""
    for u in compared_units:
        is_prim = u.get("is_primary") or (str(u.get("unit_id")) == str(primary_unit_id)) or is_single
        u_num = u.get("unit_number") or u.get("unit_id") or "وحدة"
        p_type = u.get("property_type") or "وحدة استثمارية"
        if is_prim:
            th_cols += f"""
            <th style="background:#0369a1; color:white; text-align:center; min-width:180px; padding:12px 10px; border:1px solid #0284c7;">
                <div style="background:#fef08a; color:#854d0e; font-size:0.75em; padding:2px 8px; border-radius:12px; display:inline-block; margin-bottom:6px; font-weight:800;">{badge_txt}</div>
                <div style="font-size:1.1em; font-weight:800;">{u_num}</div>
                <div style="font-size:0.8em; opacity:0.9; margin-top:2px;">{p_type}</div>
            </th>
            """
        else:
            th_cols += f"""
            <th style="background:#1e293b; color:white; text-align:center; min-width:180px; padding:12px 10px; border:1px solid #334155;">
                <div style="font-size:1.05em; font-weight:800;">{u_num}</div>
                <div style="font-size:0.8em; opacity:0.85; margin-top:2px;">{p_type}</div>
            </th>
            """

    # Helper function to generate row cells
    def make_cells(val_fn, is_highlight=False, extra_style=""):
        cells = ""
        for u in compared_units:
            is_prim = u.get("is_primary") or (str(u.get("unit_id")) == str(primary_unit_id)) or is_single
            bg = "#f0f9ff" if (is_prim and not is_highlight) else ("#eff6ff" if is_prim else "")
            border = "border-right: 2px solid #38bdf8; border-left: 2px solid #38bdf8;" if is_prim else ""
            txt = val_fn(u)
            cells += f'<td style="text-align:center; font-weight:{"700" if is_prim else "500"}; background:{bg}; {border} {extra_style}">{txt}</td>'
        return cells

    # Primary unit for the recommendation block
    prim_u = next((u for u in compared_units if u.get("is_primary") or str(u.get("unit_id")) == str(primary_unit_id)), compared_units[0])
    prim_price = float(prim_u.get("purchase_price") or 0.0)
    prim_noi = float(prim_u.get("net_operating_income") or 0.0)
    prim_cap = float(prim_u.get("cap_rate") or prim_u.get("net_operating_yield_percent") or 0.0)
    prim_coc = float(prim_u.get("cash_on_cash_return_percent") or 0.0)

    content = f"""
    <div class="doc-title-block">
        <h3>{doc_main_title}</h3>
        <div class="doc-subtitle">{doc_sub_title}</div>
    </div>

    <div class="info-grid">
        <div class="info-item"><span class="info-label">المستثمر المستهدف:</span><span class="info-val">{cust_name}</span></div>
        <div class="info-item"><span class="info-label">رقم الهاتف:</span><span class="info-val">{cust_mobile}</span></div>
        <div class="info-item"><span class="info-label">تاريخ المقارنة المالية:</span><span class="info-val">{comp_date}</span></div>
        <div class="info-item"><span class="info-label">مستشار الاستثمار المسؤول:</span><span class="info-val">{advisor_name}</span></div>
        <div class="info-item"><span class="info-label">رقم الفرصة الاستثمارية:</span><span class="info-val">{meta.get("opportunity_id", "--")}</span></div>
        <div class="info-item"><span class="info-label">{scope_label}</span><span class="info-val">{scope_val}</span></div>
    </div>

    <!-- Highlight KPI Row for Recommended Asset -->
    <div style="background:#f8fafc; border:1.5px solid #0284c7; border-radius:8px; padding:12px 16px; margin-bottom:20px;">
        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:8px;">
            <span style="font-weight:800; color:#0369a1; font-size:0.95em;">{kpi_header_txt}</span>
            <span style="background:#dbeafe; color:#1e40af; padding:3px 10px; border-radius:12px; font-weight:700; font-size:0.75em;">{kpi_badge_txt}</span>
        </div>
        <div class="kpi-row" style="margin:0;">
            <div class="kpi-box">
                <div class="kpi-txt">سعر الشراء المقترح</div>
                <div class="kpi-num">{prim_price:,.2f} ر.س</div>
                <div class="kpi-txt">Purchase Price</div>
            </div>
            <div class="kpi-box">
                <div class="kpi-txt">صافي الدخل السنوي (NOI)</div>
                <div class="kpi-num" style="color:#16a34a;">{prim_noi:,.2f} ر.س</div>
                <div class="kpi-txt">Net Operating Income</div>
            </div>
            <div class="kpi-box">
                <div class="kpi-txt">معدل الرسملة (Cap Rate)</div>
                <div class="kpi-num" style="color:#0284c7;">{prim_cap:.2f}%</div>
                <div class="kpi-txt">عائد التشغيل الصافي</div>
            </div>
            <div class="kpi-box">
                <div class="kpi-txt">العائد على النقد (Cash-on-Cash)</div>
                <div class="kpi-num" style="color:#7c3aed;">{prim_coc:.2f}%</div>
                <div class="kpi-txt">CoC Return</div>
            </div>
        </div>
    </div>

    <!-- Side-by-Side Comparison Matrix -->
    <div class="section-title">{table_sec_title}</div>
    <div style="overflow-x:auto;">
        <table class="data-table" style="margin-top:8px;">
            <thead>
                <tr>
                    <th style="min-width:220px; text-align:right; background:#0f172a; color:#fff;">المؤشر / الخاصية الاستثمارية</th>
                    {th_cols}
                </tr>
            </thead>
            <tbody>
                <!-- 1. Asset Specifications -->
                <tr style="background:#f1f5f9; font-weight:700;">
                    <td colspan="{len(compared_units) + 1}" style="color:#1e3a8a; font-size:0.92em; padding:6px 12px;">🏢 أولاً: المواصفات الفنية والمكانية للأصول</td>
                </tr>
                <tr>
                    <td><strong>كود / رقم الوحدة</strong></td>
                    {make_cells(lambda u: str(u.get("unit_number") or u.get("unit_id") or "--"))}
                </tr>
                <tr>
                    <td>نوع العقار واستخدامه</td>
                    {make_cells(lambda u: str(u.get("property_type") or "شقة سكنية استثمارية"))}
                </tr>
                <tr>
                    <td>المساحة الإجمالية</td>
                    {make_cells(lambda u: f"{u.get('area_sqm', '--')} م²" if u.get('area_sqm') else "--")}
                </tr>

                <!-- 2. Financial Acquisition Costs -->
                <tr style="background:#f1f5f9; font-weight:700;">
                    <td colspan="{len(compared_units) + 1}" style="color:#1e3a8a; font-size:0.92em; padding:6px 12px;">💰 ثانياً: متطلبات وتكاليف الاستحواذ (SAR)</td>
                </tr>
                <tr>
                    <td><strong>سعر الاستحواذ / الشراء المطلوب</strong></td>
                    {make_cells(lambda u: f"<strong>{float(u.get('purchase_price') or 0.0):,.2f} ر.س</strong>")}
                </tr>
                <tr>
                    <td>تكاليف الاستحواذ الإضافية (سعي، نقل، ضرائب)</td>
                    {make_cells(lambda u: f"{float(u.get('acquisition_costs') or 0.0):,.2f} ر.س")}
                </tr>
                <tr>
                    <td>رأس المال النقدي المطلوب استثماره (Equity)</td>
                    {make_cells(lambda u: f"{float(u.get('cash_invested') or u.get('purchase_price') or 0.0):,.2f} ر.س")}
                </tr>

                <!-- 3. Operational Revenues & Deductions -->
                <tr style="background:#f1f5f9; font-weight:700;">
                    <td colspan="{len(compared_units) + 1}" style="color:#1e3a8a; font-size:0.92em; padding:6px 12px;">📊 ثالثاً: التدفقات النقدية التشغيلية السنوية (SAR)</td>
                </tr>
                <tr>
                    <td><strong>إجمالي الدخل الإيجاري السنوي المتوقع (Gross Rent)</strong></td>
                    {make_cells(lambda u: f"<strong>{float(u.get('gross_annual_rent') or 0.0):,.2f} ر.س</strong>")}
                </tr>
                <tr>
                    <td>الإيجار الشهري التقديري</td>
                    {make_cells(lambda u: f"{float(u.get('gross_annual_rent') or 0.0) / 12.0:,.2f} ر.س")}
                </tr>
                <tr>
                    <td>مخصص الشغور والتعثر السنوي (Vacancy Reserve)</td>
                    {make_cells(lambda u: f"-{float(u.get('annual_vacancy_allowance') or 0.0):,.2f} ر.س", extra_style="color:#dc2626;")}
                </tr>
                <tr>
                    <td>مصاريف التشغيل والصيانة والإدارة (OPEX)</td>
                    {make_cells(lambda u: f"-{float(u.get('annual_operating_expenses') or 0.0):,.2f} ر.س", extra_style="color:#dc2626;")}
                </tr>
                <tr style="background:#f0fdf4;">
                    <td style="color:#166534; font-weight:800;"><strong>صافي الدخل التشغيلي السنوي (Net Operating Income - NOI)</strong></td>
                    {make_cells(lambda u: f"<strong style='color:#15803d; font-size:1.1em;'>{float(u.get('net_operating_income') or 0.0):,.2f} ر.س</strong>", is_highlight=True)}
                </tr>

                <!-- 4. Key Performance Indicators & Returns -->
                <tr style="background:#f1f5f9; font-weight:700;">
                    <td colspan="{len(compared_units) + 1}" style="color:#1e3a8a; font-size:0.92em; padding:6px 12px;">⚡ رابعاً: مؤشرات الربحية والعائد الاستثماري (Key Yield Ratios)</td>
                </tr>
                <tr>
                    <td>العائد الإيجاري الإجمالي (Gross Rental Yield)</td>
                    {make_cells(lambda u: f"<strong>{float(u.get('gross_yield_percent') or 0.0):.2f}%</strong>")}
                </tr>
                <tr style="background:#eff6ff;">
                    <td style="color:#1d4ed8; font-weight:800;"><strong>معدل الرسملة الصافي (Capitalization Rate / Cap Rate)</strong></td>
                    {make_cells(lambda u: f"<strong style='color:#1d4ed8; font-size:1.15em;'>{float(u.get('cap_rate') or u.get('net_operating_yield_percent') or 0.0):.2f}%</strong>", is_highlight=True)}
                </tr>
                <tr>
                    <td>العائد على النقد المستثمر (Cash-on-Cash Return - CoC)</td>
                    {make_cells(lambda u: f"<strong style='color:#7c3aed;'>{float(u.get('cash_on_cash_return_percent') or 0.0):.2f}%</strong>")}
                </tr>
                <tr>
                    <td>فترة استرداد رأس المال التقديرية (Payback Period)</td>
                    {make_cells(lambda u: f"{float(u.get('payback_years') or ((float(u.get('purchase_price') or 1) / float(u.get('net_operating_income') or 1)) if float(u.get('net_operating_income') or 0) > 0 else 0)):.1f} سنة" if (float(u.get('net_operating_income') or 0) > 0 and float(u.get('payback_years') or 1) > 0) else "قيد التسكين (شغور)")}
                </tr>
            </tbody>
        </table>
    </div>

    <!-- Recommendation & Strategic Rationale Card -->
    <div class="notice-box" style="margin-top:20px; background:#f0fdf4; border-right:4px solid #16a34a; color:#14532d;">
        <div style="font-weight:800; font-size:1.05em; margin-bottom:6px;">🎯 توصية المستشار الاستثماري والخيار الموصى به:</div>
        <p style="margin:0 0 8px 0; line-height:1.7;">{rec_notes}</p>
        <div style="font-size:0.85em; color:#15803d; border-top:1px dashed #bbf7d0; padding-top:6px; margin-top:6px;">
            <strong>معايير التفضيل:</strong> تم ترجيح الوحدة <strong>{prim_u.get("unit_number") or prim_u.get("unit_id")}</strong> لتحقيقها أعلى عائد تشغيلي صافي (Cap Rate {prim_cap:.2f}%) وتوازن تكاليف التشغيل بما يحقق التدفق النقدي الأمثل للمستثمر.
        </div>
    </div>

    <!-- Best Practice Governance Note -->
    <div style="background:#fff7ed; border-right:4px solid #f97316; padding:12px 16px; border-radius:6px; font-size:0.82em; color:#9a3412; margin:16px 0; line-height:1.6;">
        <strong>ملاحظة الحوكمة والمطابقة النظامية:</strong>
        تم إعداد هذه الدراسة المالية المقارنة وفقاً لمعايير الهيئة العامة للعقار (REGA) وأصول التقييم والاستثمار العقاري المهني. تخضع هذه النتائج للتحقق الفني الميداني ضمن مهمة <strong>الفحص الفني والاستثماري النافي للجهالة (Due Diligence)</strong> قبل الارتباط التعاقدي النهائي.
    </div>

    <!-- Signatures -->
    <div class="signatures-area">
        <div class="signature-box">
            <div class="signature-role">مستشار الاستثمار العقاري</div>
            <div class="signature-space">{advisor_name}</div>
            <div style="font-size:0.75em; color:#64748b;">رخصة فال للوساطة والتسويق</div>
        </div>
        <div class="signature-box">
            <div class="signature-role">اعتماد إدارة الاستثمار والمحافظ</div>
            <div class="signature-stamp">معتمد استثمارياً</div>
            <div style="font-size:0.75em; color:#64748b; margin-top:4px;">RECRM Investment Board</div>
        </div>
        <div class="signature-box">
            <div class="signature-role">المستثمر المستهدف</div>
            <div class="signature-space">{cust_name}</div>
            <div style="font-size:0.75em; color:#64748b;">اطلاع واعتماد التوصية</div>
        </div>
    </div>
    """
    return content


def render_commercial_offer(doc: Dict[str, Any], meta: Dict[str, Any]) -> str:
    """Renders the official Acquisition / Purchase Offer (خطاب عرض الاستحواذ المالي الرسمي)."""
    offer_amount = meta.get("offer_amount") or meta.get("acquisition_price") or meta.get("asking_price") or meta.get("expected_value") or 0.0
    offer_amount = float(offer_amount)
    earnest_money = float(meta.get("earnest_money") or (offer_amount * 0.05 if offer_amount else 0.0))
    buyer_name = meta.get("buyer_name") or meta.get("customer_name") or "المشتري مقدم العرض"
    seller_name = meta.get("seller_name") or meta.get("owner_name") or "مالك العقار المعتمد"
    prop_name = meta.get("property_name") or f"الوحدة العقارية #{meta.get('unit_number', '')}"
    
    city = meta.get("city_name") or "المملكة العربية السعودية"
    project_or_bld = meta.get("project_name") or meta.get("building_name") or ""
    city_district = f"{city} - {project_or_bld}" if project_or_bld else city

    # Parse and inspect concessions & approval requirements
    raw_concessions = meta.get("concession_types") or []
    if isinstance(raw_concessions, str):
        try:
            raw_concessions = json.loads(raw_concessions)
        except Exception:
            raw_concessions = [c.strip() for c in raw_concessions.split(",") if c.strip()]
    if not isinstance(raw_concessions, list):
        raw_concessions = [str(raw_concessions)]
    raw_concessions = [c for c in raw_concessions if c]

    concessions_details = (meta.get("concessions_details") or "").strip()
    approval_justification = (meta.get("approval_justification") or "").strip()
    offer_status = str(meta.get("offer_status") or meta.get("status") or "").upper()
    has_concessions = bool(raw_concessions or concessions_details)
    requires_approval = bool(
        meta.get("requires_manager_approval") or 
        (offer_status == "PENDING_APPROVAL") or 
        has_concessions
    )

    concession_types_map = {
        "PRICE_DISCOUNT": ("💰", "خصم سعري إضافي"),
        "PAYMENT_SCHEDULE": ("📅", "جدول سداد ميسر (أقساط / شيكات مؤجلة)"),
        "DEPOSIT_EXTENSION": ("⏳", "مهلة تمديد العربون"),
        "MAINTENANCE_MODIFICATIONS": ("🛠️", "اشتراطات الموقع والكروكيات والمواصفات"),
        "COMMISSION_DISCOUNT": ("💼", "تسهيلات أتعاب السعي والوساطة"),
        "CUSTOM_CONTRACT_CLAUSES": ("📝", "بنود وشروط تعاقدية استثنائية"),
    }

    # Top Status Banner (if requires manager approval or contains concessions)
    banner_html = ""
    if requires_approval:
        status_text = "قيد اعتماد مدير المبيعات" if offer_status == "PENDING_APPROVAL" or not offer_status else "معتمد من إدارة المبيعات"
        status_bg = "#f59e0b" if offer_status == "PENDING_APPROVAL" or not offer_status else "#16a34a"
        banner_html = f"""
    <div style="background:#fffbeb; border:2px solid #f59e0b; border-radius:8px; padding:12px 18px; margin-bottom:20px; display:flex; align-items:center; justify-content:space-between; box-shadow:0 2px 6px rgba(245,158,11,0.08);">
        <div style="display:flex; align-items:center; gap:12px;">
            <span style="font-size:1.8em;">⚠️</span>
            <div>
                <div style="font-weight:800; color:#92400e; font-size:1.05em;">خطاب عرض شراء مالي مشروط بتسهيلات استثنائية — يتطلب اعتماد إدارة المبيعات</div>
                <div style="color:#b45309; font-size:0.83em;">Conditional Acquisition Offer Subject to Executive Sales Management Approval</div>
            </div>
        </div>
        <div style="background:{status_bg}; color:#ffffff; font-weight:800; font-size:0.82em; padding:5px 14px; border-radius:14px; white-space:nowrap;">
            {status_text}
        </div>
    </div>
    """

    # Dynamic Payment Method in KPI Block
    if "PAYMENT_SCHEDULE" in raw_concessions or "شيك" in concessions_details or "دفعتين" in concessions_details or "تجزئة" in concessions_details:
        kpi_payment_title = "جدول سداد استثنائي"
        kpi_payment_desc = "مجزأة بشيكات مصدقة (مهلة 45 يوماً)"
        kpi_payment_color = "#b45309"
    else:
        kpi_payment_title = "نقد وفوري"
        kpi_payment_desc = "تحويل عبر السجل العقاري / البورصة"
        kpi_payment_color = "#334155"

    # Base Legal Contractual Clauses
    brokerage_clause = (
        "<strong>سعي وعمولة الوساطة العقارية:</strong> تُستحق أتعاب الوسيط العقاري المرخص (مكتب معاذ خضر النمري للخدمات العقارية) بنسبة (2.5%) مضافاً إليها ضريبة القيمة المضافة طبقاً للائحة الهيئة العامة للعقار، مع تطبيق أي تسهيلات معتمدة ومثبتة في ملحق الشروط."
        if has_concessions
        else "<strong>سعي الوساطة العقارية:</strong> تُستحق عمولة الوسيط المرخص (مكتب معاذ النمري للخدمات العقارية) بنسبة (2.5%) مضافاً إليها ضريبة القيمة المضافة طبقاً للائحة الوساطة العقارية لهيئة العقار."
    )

    contract_clauses = [
        "<strong>خلو الصك من الموانع والرهونات:</strong> يتعهد البائع بأن الصك الإلكتروني سليم ومحدث وخالٍ تماماً من أي رهونات، حجوزات، حقوق عينية، أو منازعات قضائية تعيق الإفراغ الفوري لدى البورصة العقارية أو كتابة العدل.",
        "<strong>الضرائب والرسوم الحكومية:</strong> يلتزم المشتري بسداد ضريبة التصرفات العقارية بنسبة (5%) المقررة نظاماً لدى هيئة الزكاة والضريبة والجمارك (ZATCA)، ما لم ينص الاتفاق الكتابي المعتمد على خلاف ذلك صراحة.",
        brokerage_clause
    ]

    # Additional Concession-Driven Legal Clauses
    if "PAYMENT_SCHEDULE" in raw_concessions or "شيك" in concessions_details or "دفعتين" in concessions_details:
        contract_clauses.append(
            "<strong>جدول وآلية السداد الاستثنائية:</strong> بناءً على رغبة المشتري وموافقة الإدارة، يتم سداد إجمالي قيمة الصفقة على دفعتين بشيكين مصرفيين مصدقين: الشيك الأول يُسلّم لدى مجلس الإفراغ العقاري، والشيك المتبقي مؤجل يستحق بعد مهلة قدرها (45) يوماً من تاريخ الإفراغ، ويُعد عدم تحصيل الشيك في موعده إخلالاً جوهرياً بالعقد."
        )

    if "MAINTENANCE_MODIFICATIONS" in raw_concessions or "كروكي" in concessions_details or "بلدية" in concessions_details:
        contract_clauses.append(
            "<strong>الاشتراطات المساحية والتنظيمية للموقع:</strong> يلتزم الطرف البائع/المسوّق بتمكين المشتري من كروكيات مساحية هندسية معتمدة ومطابقة للصك توضح الأبعاد والحدود والارتدادات، مع توفير وثيقة الاشتراطات البلدية والتنظيمية للموقع قبل استحقاق الدفعة الثانية."
        )

    if "COMMISSION_DISCOUNT" in raw_concessions:
        contract_clauses.append(
            "<strong>تسهيلات أتعاب الوساطة:</strong> تسري التسهيلات المقررة بملحق الشروط بشأن أتعاب السعي استثناءً وفق ما تم رفعه واعتماده من الإدارة المختصة."
        )

    if requires_approval:
        contract_clauses.append(
            "<strong>الصفة المشروطة للعرض المالي:</strong> يُعد هذا العرض المالي مشروطاً بصدور المصادقة الإدارية الرسمية وتوقيع مدير المبيعات التنفيذي على ملحق التسهيلات والشروط أدناه، ولا يرتب أي التزام تعاقدي نهائي قبل اكتمال الاعتماد."
        )
    else:
        contract_clauses.append(
            "<strong>تسليم العين المؤجرة / العقار:</strong> يتم تحويل حقوق عقود الإيجار السارية وتحصيل المستحقات التناسبية للمشتري أو تسليم العين خالية اعتباراً من تاريخ الإفراغ الرسمي."
        )

    clauses_items_html = "\n".join([f"            <li style='margin-bottom:8px;'>{clause}</li>" for clause in contract_clauses])

    # Concessions Annex Block (ملحق الشروط والتسهيلات الاستثنائية المرفوعة للاعتماد الإداري)
    concessions_annex_html = ""
    if has_concessions or (requires_approval and (concessions_details or approval_justification)):
        pills_list = []
        for c in raw_concessions:
            if c in concession_types_map:
                icon, label = concession_types_map[c]
                pills_list.append(f"<span style='display:inline-flex; align-items:center; gap:5px; background:#fef3c7; color:#92400e; border:1px solid #fde68a; font-size:0.84em; font-weight:700; padding:4px 10px; border-radius:6px;'>{icon} {label}</span>")
            else:
                pills_list.append(f"<span style='display:inline-flex; align-items:center; gap:5px; background:#fef3c7; color:#92400e; border:1px solid #fde68a; font-size:0.84em; font-weight:700; padding:4px 10px; border-radius:6px;'>📌 {c}</span>")
        pills_html = " ".join(pills_list) if pills_list else "<span style='color:#64748b; font-size:0.85em;'>تسهيلات استثنائية عامة</span>"

        details_lines = [l.strip() for l in concessions_details.split("\n") if l.strip()]
        if not details_lines:
            details_formatted = "<div style='color:#64748b;'>لم يتم إدخال تفاصيل إضافية.</div>"
        else:
            details_formatted = "<ul style='margin:0; padding-right:18px; color:#1e293b; line-height:1.7;'>" + "".join([f"<li><strong>{line}</strong></li>" for line in details_lines]) + "</ul>"

        justification_display = approval_justification if approval_justification else "تم رفع الطلب بناءً على فحص مؤشرات جدية العميل وملاءته المالية وقدرته على الإنجاز السريع."

        # Structured Installments Table
        raw_sched = meta.get("installments_schedule")
        if isinstance(raw_sched, str):
            try:
                raw_sched = json.loads(raw_sched)
            except Exception:
                raw_sched = None

        sched_table_html = ""
        if raw_sched and isinstance(raw_sched, list) and len(raw_sched) > 0:
            inst_rows = []
            for item in raw_sched:
                s_num = item.get("seq", len(inst_rows) + 1)
                s_name = item.get("name", "دفعة مجدولة")
                s_method = "شيك مصرفي مصدق" if item.get("method") == "CASHIER_CHECK" else ("تحويل بنكي" if item.get("method") == "BANK_TRANSFER" else item.get("method", "حوالة"))
                s_timing = item.get("timing_desc", "--")
                s_amt = float(item.get("amount") or 0.0)
                s_pct = float(item.get("pct") or 0.0)
                inst_rows.append(f"""
                <tr>
                    <td style="padding:6px 10px; border-bottom:1px solid #e2e8f0; font-weight:700; color:#475569;">#{s_num}</td>
                    <td style="padding:6px 10px; border-bottom:1px solid #e2e8f0; font-weight:700; color:#0f172a;">{s_name}</td>
                    <td style="padding:6px 10px; border-bottom:1px solid #e2e8f0;"><span style="background:#e0f2fe; color:#0369a1; padding:2px 8px; border-radius:4px; font-weight:600; font-size:0.85em;">{s_method}</span></td>
                    <td style="padding:6px 10px; border-bottom:1px solid #e2e8f0; color:#334155;">{s_timing}</td>
                    <td style="padding:6px 10px; border-bottom:1px solid #e2e8f0; font-weight:700; text-align:left;">{s_amt:,.2f} ر.س</td>
                    <td style="padding:6px 10px; border-bottom:1px solid #e2e8f0; text-align:center; color:#64748b; font-weight:700;">{s_pct:.1f}%</td>
                </tr>
                """)
            sched_table_html = f"""
            <div style="margin-top:14px; background:#ffffff; border:1px solid #cbd5e1; border-radius:8px; padding:12px;">
                <div style="font-weight:800; color:#0f172a; font-size:0.92em; margin-bottom:8px; display:flex; justify-content:space-between; align-items:center;">
                    <span>📅 تفنيد جدول السداد والدفعات الاستثنائي المعتمد بالعرض:</span>
                    <span style="font-size:0.8em; color:#0284c7; font-weight:700;">إجمالي {len(raw_sched)} دفعات مجدولة</span>
                </div>
                <table style="width:100%; border-collapse:collapse; font-size:0.84em;">
                    <thead>
                        <tr style="background:#f8fafc; color:#64748b; font-weight:700; text-align:right;">
                            <th style="padding:6px 10px; border-bottom:1px solid #e2e8f0; width:40px;">#</th>
                            <th style="padding:6px 10px; border-bottom:1px solid #e2e8f0;">مسمى الدفعة</th>
                            <th style="padding:6px 10px; border-bottom:1px solid #e2e8f0; width:130px;">وسيلة السداد</th>
                            <th style="padding:6px 10px; border-bottom:1px solid #e2e8f0;">موعد واستحقاق السداد</th>
                            <th style="padding:6px 10px; border-bottom:1px solid #e2e8f0; width:130px; text-align:left;">المبلغ المستحق</th>
                            <th style="padding:6px 10px; border-bottom:1px solid #e2e8f0; width:60px; text-align:center;">النسبة</th>
                        </tr>
                    </thead>
                    <tbody>
                        {"".join(inst_rows)}
                    </tbody>
                </table>
            </div>
            """

        concessions_annex_html = f"""
    <div style="margin-top:28px; background:#f8fafc; border:1.5px solid #e2e8f0; border-radius:10px; padding:20px; box-shadow:0 2px 8px rgba(0,0,0,0.03);">
        <div style="display:flex; justify-content:space-between; align-items:center; border-bottom:1.5px solid #cbd5e1; padding-bottom:10px; margin-bottom:14px; flex-wrap:wrap; gap:8px;">
            <div style="display:flex; align-items:center; gap:8px;">
                <span style="font-size:1.3em;">📋</span>
                <span style="font-size:1.05em; font-weight:800; color:#0f172a;">ملحق الشروط والتسهيلات الاستثنائية المرفوعة للاعتماد الإداري</span>
            </div>
            <div style="font-size:0.8em; font-weight:700; background:#e0e7ff; color:#3730a3; padding:4px 12px; border-radius:12px;">
                وثيقة إسناد قرار البيع
            </div>
        </div>

        <div style="margin-bottom:14px; display:flex; flex-wrap:wrap; gap:6px;">
            {pills_html}
        </div>

        <div style="display:grid; grid-template-columns: repeat(auto-fit, minmax(320px, 1fr)); gap:14px; margin-bottom:14px;">
            <div style="background:#ffffff; border:1px solid #fde68a; border-radius:8px; padding:14px; border-right:4px solid #f59e0b;">
                <div style="font-weight:800; color:#92400e; font-size:0.92em; margin-bottom:8px; display:flex; align-items:center; gap:6px;">
                    <span>📝</span>
                    <span>صياغة التسهيلات والشروط المطلوبة من العميل:</span>
                </div>
                {details_formatted}
            </div>

            <div style="background:#ffffff; border:1px solid #cbd5e1; border-radius:8px; padding:14px; border-right:4px solid #2563eb;">
                <div style="font-weight:800; color:#1e40af; font-size:0.92em; margin-bottom:8px; display:flex; align-items:center; gap:6px;">
                    <span>⚖️</span>
                    <span>سند القرار ومسوغات الوسيط المرفوعة للمدير:</span>
                </div>
                <div style="color:#1e293b; font-size:0.88em; line-height:1.7;">
                    {justification_display}
                </div>
                <div style="margin-top:8px; padding-top:8px; border-top:1px dashed #e2e8f0; font-size:0.8em; color:#64748b;">
                    ✓ تم التحقق من الملاءة المالية وجدية التعاقد الفوري.
                </div>
            </div>
        </div>
        {sched_table_html}
    </div>
    """

    manager_sig_box = ""
    if requires_approval:
        manager_sig_box = """
        <div class="signature-box" style="border:1.5px solid #f59e0b; background:#fffbeb;">
            <div class="signature-role" style="color:#92400e;">اعتماد مدير المبيعات التنفيذي</div>
            <div class="signature-stamp" style="color:#b45309; border-color:#f59e0b;">قيد الاعتماد والمصادقة</div>
            <div style="font-size:0.75em; color:#92400e; margin-top:4px;">إدارة المبيعات والتسويق العقاري</div>
        </div>
        """

    sig_grid_cols = "repeat(4, 1fr)" if requires_approval else "repeat(3, 1fr)"

    content = f"""
    {banner_html}

    <div class="doc-title-block">
        <h3>خطاب عرض الاستحواذ والشراء المالي الرسمي</h3>
        <div class="doc-subtitle">Official Commercial Acquisition & Purchase Offer</div>
    </div>

    <div class="info-grid">
        <div class="info-item"><span class="info-label">مقدم العرض (المشتري):</span><span class="info-val">{buyer_name}</span></div>
        <div class="info-item"><span class="info-label">الجهة الموجه إليها (البائع):</span><span class="info-val">{seller_name}</span></div>
        <div class="info-item"><span class="info-label">العقار محل العرض:</span><span class="info-val">{prop_name}</span></div>
        <div class="info-item"><span class="info-label">رقم الصك والمدينة:</span><span class="info-val">{meta.get("deed_number", "310124009852")} - {city_district}</span></div>
    </div>

    <div class="kpi-row">
        <div class="kpi-box">
            <div class="kpi-txt">قيمة العرض المالي الصافي</div>
            <div class="kpi-num" style="color:#16a34a;">{offer_amount:,.2f} ر.س</div>
            <div class="kpi-txt">Net Purchase Offer</div>
        </div>
        <div class="kpi-box">
            <div class="kpi-txt">العربون المبدئي (Deposit)</div>
            <div class="kpi-num" style="color:#0284c7;">{earnest_money:,.2f} ر.س</div>
            <div class="kpi-txt">شيك مصدق عند التوقيع</div>
        </div>
        <div class="kpi-box">
            <div class="kpi-txt">طريقة السداد</div>
            <div class="kpi-num" style="font-size:1.02em; color:{kpi_payment_color};">{kpi_payment_title}</div>
            <div class="kpi-txt">{kpi_payment_desc}</div>
        </div>
        <div class="kpi-box">
            <div class="kpi-txt">مدة صلاحية العرض</div>
            <div class="kpi-num" style="color:#d97706;">7 أيام عمل</div>
            <div class="kpi-txt">ساري حتى تاريخ الاستحقاق</div>
        </div>
    </div>

    <div class="section-title">الشروط الأساسية والالتزامات التعاقدية:</div>
    <div style="font-size:0.9em; line-height:1.8; color:#1e293b;">
        <ol>
{clauses_items_html}
        </ol>
    </div>

    {concessions_annex_html}

    <div class="signatures-area" style="grid-template-columns: {sig_grid_cols};">
        <div class="signature-box">
            <div class="signature-role">المشتري مقدم العرض</div>
            <div class="signature-space">{buyer_name}</div>
        </div>
        <div class="signature-box">
            <div class="signature-role">اعتماد الوسيط العقاري المرخص</div>
            <div class="signature-stamp">معتمد وساطة</div>
            <div style="font-size:0.75em; color:#64748b; margin-top:4px;">مكتب معاذ خضر النمري (ترخيص فال: 1200050420)</div>
        </div>
        <div class="signature-box">
            <div class="signature-role">الطرف البائع (القبول والاعتماد)</div>
            <div class="signature-space">{seller_name}</div>
        </div>
{manager_sig_box}
    </div>
    """
    return content


def render_offer_decision(doc: Dict[str, Any], meta: Dict[str, Any]) -> str:
    """Renders the official Commercial Offer Decision & Negotiation Acceptance Protocol (وثيقة ومحضر قرار العرض المالي)."""
    offer_amount = float(meta.get("offer_amount", 800000.0))
    asking_price = float(meta.get("asking_price", offer_amount))
    decision = str(meta.get("decision", meta.get("offer_status", "ACCEPTED"))).upper()
    discount_amount = max(0.0, asking_price - offer_amount)
    discount_pct = round((discount_amount / asking_price * 100.0), 2) if asking_price > 0 else 0.0

    customer_name = meta.get("customer_name") or meta.get("buyer_name") or "العميل المشتري"
    owner_name = meta.get("owner_name") or meta.get("seller_name") or "مالك العقار المعتمد"
    property_name = meta.get("property_name") or f"الوحدة العقارية #{meta.get('unit_number', '')}"
    offer_ref = meta.get("offer_id") or meta.get("offer_number") or doc.get("document_id") or "OFF-001"

    decision_label_ar = "✓ تم قبول واعتماد العرض رسمياً (ACCEPTED)"
    decision_color = "#16a34a"
    if decision == "REJECTED":
        decision_label_ar = "✕ تم رفض العرض المالي (REJECTED)"
        decision_color = "#dc2626"
    elif decision == "COUNTERED":
        decision_label_ar = "⚡ تم تقديم عرض مالي مقابل للتفاوض (COUNTERED)"
        decision_color = "#d97706"
    elif decision == "APPROVED":
        decision_label_ar = "✓ معتمد من إدارة المبيعات (APPROVED)"
        decision_color = "#1e3a8a"

    earnest_money = float(meta.get("earnest_money", offer_amount * 0.05))

    content = f"""
    <div class="doc-title-block">
        <h3>وثيقة قرار العرض المالي واعتماد التفاوض</h3>
        <div class="doc-subtitle">Official Commercial Offer Decision & Negotiation Protocol</div>
    </div>

    <div class="info-grid">
        <div class="info-item"><span class="info-label">العميل (مقدم العرض):</span><span class="info-val">{customer_name}</span></div>
        <div class="info-item"><span class="info-label">المالك / الطرف البائع:</span><span class="info-val">{owner_name}</span></div>
        <div class="info-item"><span class="info-label">العقار محل التفاوض:</span><span class="info-val">{property_name}</span></div>
        <div class="info-item"><span class="info-label">رقم مرجع العرض:</span><span class="info-val">{offer_ref}</span></div>
    </div>

    <div class="kpi-row">
        <div class="kpi-box">
            <div class="kpi-txt">قرار التفاوض المعتمد</div>
            <div class="kpi-num" style="color:{decision_color}; font-size:1.05em;">{decision_label_ar}</div>
            <div class="kpi-txt">Negotiation Verdict</div>
        </div>
        <div class="kpi-box">
            <div class="kpi-txt">قيمة العرض المالي المعتمد</div>
            <div class="kpi-num" style="color:#16a34a;">{offer_amount:,.2f} ر.س</div>
            <div class="kpi-txt">Approved Offer Amount</div>
        </div>
        <div class="kpi-box">
            <div class="kpi-txt">السعر المطلوب المعلن</div>
            <div class="kpi-num" style="color:#475569;">{asking_price:,.2f} ر.س</div>
            <div class="kpi-txt">نسبة الخصم: {discount_pct}% ({discount_amount:,.2f} ر.س)</div>
        </div>
        <div class="kpi-box">
            <div class="kpi-txt">العربون المطلوب للحجز (5%)</div>
            <div class="kpi-num" style="color:#0284c7;">{earnest_money:,.2f} ر.س</div>
            <div class="kpi-txt">شيك مصدق / إيداع سداد</div>
        </div>
    </div>

    <div class="section-title">بنود قرار العرض المالي والتزامات الأطراف:</div>
    <div style="font-size:0.9em; line-height:1.8; color:#1e293b;">
        <ol>
            <li><strong>اعتماد نتيجة التفاوض:</strong> يُقر الطرفان بصحة القيمة المالية المتفق عليها أعلاه، وتعتبر ملزمة للطرفين للمضي قدماً في إجراءات حجز الوحدة وتحصيل العربون ثم إفراغ الصك أو توثيق العقد.</li>
            <li><strong>تثبيت حجز الأصل العقاري:</strong> بناءً على صدور هذا القرار، يتم سحب الوحدة العقارية من قائمة العرض المتاح وتحويلها لحالة (RESERVED) فور سداد العربون النظامي البالغ ({earnest_money:,.2f} ر.س).</li>
            <li><strong>المهلة الزمنية لسداد العربون:</strong> يلتزم المشتري بإيداع العربون خلال مهلة أقصاها 48 ساعة من تاريخ صدور هذا القرار، وإلا اعتبر العرض لاغياً وتعود الوحدة للعرض العام تلقائياً.</li>
            <li><strong>أتعاب الوساطة العقارية:</strong> يلتزم الأطراف بسداد أتعاب الوساطة العقارية المقررة نظاماً بنسبة (2.5%) وفق لوائح الهيئة العامة للعقار وضوابط شبكة إيجار / البورصة العقارية.</li>
        </ol>
    </div>

    <div class="signatures-area">
        <div class="signature-box">
            <div class="signature-role">المشتري (الموافقة والالتزام)</div>
            <div class="signature-space">{customer_name}</div>
        </div>
        <div class="signature-box">
            <div class="signature-role">اعتماد الوسيط العقاري المرخص</div>
            <div class="signature-stamp">قرار معتمد</div>
            <div style="font-size:0.75em; color:#64748b; margin-top:4px;">مكتب معاذ خضر النمري (ترخيص فال: 1200050420)</div>
        </div>
        <div class="signature-box">
            <div class="signature-role">المالك / المفوض بالاعتماد</div>
            <div class="signature-space">{owner_name}</div>
        </div>
    </div>
    """
    return content


def render_taqeem_valuation(doc: Dict[str, Any], meta: Dict[str, Any]) -> str:
    """Renders certified Saudi Taqeem Valuation Report (تقرير التقييم العقاري المعتمد - مقيم)."""
    val_val = float(meta.get("valuation_value_sar") or meta.get("market_value_sar") or meta.get("asking_price") or meta.get("offer_amount") or 0.0)
    prop_name = meta.get("property_name") or f"الوحدة العقارية #{meta.get('unit_number', '')}"
    return f"""
    <div class="doc-title-block">
        <h3>تقرير التقييم العقاري المعتمد (هيئة تقييم)</h3>
        <div class="doc-subtitle">Certified Real Estate Appraisal Report (Taqeem Standards)</div>
    </div>
    <div class="info-grid">
        <div class="info-item"><span class="info-label">اسم الأصل / العقار:</span><span class="info-val">{prop_name}</span></div>
        <div class="info-item"><span class="info-label">المقيّم المعتمد:</span><span class="info-val">شركة الخبراء للتقييم العقاري (عضو تقييم: 12100045)</span></div>
        <div class="info-item"><span class="info-label">أسلوب التقييم المعتمد:</span><span class="info-val">أسلوب الدخل (Income Capitalization) والمقارنة السوقية</span></div>
        <div class="info-item"><span class="info-label">تاريخ التقييم وسريانه:</span><span class="info-val">{doc.get("issued_at", date.today().isoformat())} (ساري لمدة 6 أشهر)</span></div>
    </div>
    <div class="kpi-row">
        <div class="kpi-box">
            <div class="kpi-txt">القيمة السوقية العادلة (Market Value)</div>
            <div class="kpi-num" style="color:#16a34a;">{val_val:,.2f} ر.س</div>
            <div class="kpi-txt">Taqeem Appraised Value</div>
        </div>
        <div class="kpi-box">
            <div class="kpi-txt">معدل الرسملة السوقي المقدر</div>
            <div class="kpi-num" style="color:#0284c7;">7.85%</div>
            <div class="kpi-txt">Market Capitalization Rate</div>
        </div>
        <div class="kpi-box">
            <div class="kpi-txt">سعر المتر المربع التقديري</div>
            <div class="kpi-num" style="color:#334155;">حسب تقرير مقيم</div>
            <div class="kpi-txt">مبني على صفقات مقارنة موثقة</div>
        </div>
        <div class="kpi-box">
            <div class="kpi-txt">مستوى الثقة في التقييم</div>
            <div class="kpi-num" style="color:#15803d;">عالي (High)</div>
            <div class="kpi-txt">بيانات صفقات موثقة</div>
        </div>
    </div>
    <div class="notice-box">
        <strong>شهادة المطابقة المهنية:</strong><br>
        تم إعداد هذا التقرير طبقاً للمعايير الدولية للتقييم (IVS) ودليل ممارسة مهنة التقييم العقاري الصادر عن الهيئة السعودية للمقيّمين المعتمدين (تقييم).
    </div>
    """


def render_tax_zakat_clearance(doc: Dict[str, Any], meta: Dict[str, Any]) -> str:
    """Renders RETT & Zakat Clearance Document (إشعار ضريبة التصرفات العقارية والزكاة)."""
    prop_val = float(meta.get("property_value") or meta.get("offer_amount") or meta.get("asking_price") or 0.0)
    rett_amount = float(meta.get("rett_amount") or (prop_val * 0.05 if prop_val else 0.0))
    cust_name = meta.get("customer_name") or doc.get("customer_name") or "المكلف بسداد الضريبة"
    return f"""
    <div class="doc-title-block">
        <h3>إشعار سداد ضريبة التصرفات العقارية (RETT) وبراءة الذمة</h3>
        <div class="doc-subtitle">Real Estate Transaction Tax (RETT) Assessment & Clearance</div>
    </div>
    <div class="info-grid">
        <div class="info-item"><span class="info-label">رقم الطلب الضريبي:</span><span class="info-val">{meta.get("tax_request_number", "RETT-2026-998412")}</span></div>
        <div class="info-item"><span class="info-label">رقم فاتورة سداد الإلكترونية:</span><span class="info-val">{meta.get("sadad_number", "901238491024")}</span></div>
        <div class="info-item"><span class="info-label">المكلف بسداد الضريبة:</span><span class="info-val">{cust_name}</span></div>
        <div class="info-item"><span class="info-label">قيمة العقار الخاضع للضريبة:</span><span class="info-val">{prop_val:,.2f} ريال</span></div>
    </div>
    <div class="kpi-row">
        <div class="kpi-box">
            <div class="kpi-txt">نسبة ضريبة التصرفات</div>
            <div class="kpi-num">5.0%</div>
            <div class="kpi-txt">وفق الأمر الملكي</div>
        </div>
        <div class="kpi-box">
            <div class="kpi-txt">مبلغ الضريبة الإجمالي</div>
            <div class="kpi-num" style="color:#16a34a;">{rett_amount:,.2f} ر.س</div>
            <div class="kpi-txt">مسددة بالكامل عبر سداد</div>
        </div>
        <div class="kpi-box">
            <div class="kpi-txt">حالة الشهادة الضريبية</div>
            <div class="kpi-num" style="font-size:1.1em; color:#15803d;">مسدد ومستوفي</div>
            <div class="kpi-txt">جاهز للإفراغ الفوري</div>
        </div>
        <div class="kpi-box">
            <div class="kpi-txt">بوابة الربط النظامية</div>
            <div class="kpi-num" style="font-size:1.0em; color:#0284c7;">ZATCA / العدل</div>
            <div class="kpi-txt">تم التحقق آلياً</div>
        </div>
    </div>
    <div class="notice-box">
        <strong>إشعار رسمي:</strong> تشهد هذه الوثيقة باستيفاء ضريبة التصرفات العقارية المتوجبة نظاماً على العقار المذكور، ويحق لطرفي العقد إتمام الإفراغ لدى الموثق أو البورصة العقارية دون تأخير.
    </div>
    """


def render_invoice_document(doc: Dict[str, Any], meta: Dict[str, Any]) -> str:
    """Renders Official ZATCA Compliant Brokerage Tax Invoice & Statutory Fee Notice (فاتورة ضريبية رسمية)."""
    base_deal_val = float(meta.get("offer_amount") or meta.get("asking_price") or 0.0)
    subtotal = float(doc.get("subtotal") or meta.get("subtotal") or (base_deal_val * 0.025 if base_deal_val > 0 else 0.0))
    vat = float(doc.get("vat_amount") or meta.get("vat_amount") or (subtotal * 0.15))
    total = float(doc.get("total_amount") or meta.get("total_amount") or (subtotal + vat))
    direction = (doc.get("direction") or meta.get("direction") or "AR").upper()
    vendor_name = doc.get("vendor_name") or meta.get("vendor_name")
    cust_name = (
        vendor_name if direction == "AP" and vendor_name
        else (doc.get("payer_customer_name") or doc.get("payer_name") or meta.get("customer_name") or doc.get("customer_name") or vendor_name or "الطرف الملزم بالسداد")
    )
    inv_num = doc.get("invoice_number") or doc.get("file_name") or "INV-2026-001"
    payer_type = doc.get("payer_type") or meta.get("payer_type") or "CUSTOMER"
    if direction == "AP":
        payer_role = "المستفيد (مورد خدمات الدعاية والمنصة الإعلانية)"
    elif payer_type == "CUSTOMER":
        payer_role = "المشتري / المستأجر"
    else:
        payer_role = "البائع / المؤجر (المالك)"
    tx_type = doc.get("transaction_type") or meta.get("transaction_type") or "SALE"
    unit_num = doc.get("unit_number") or meta.get("unit_number") or doc.get("campaign_name") or meta.get("campaign_name") or "--"
    due_date = str(doc.get("due_date") or meta.get("due_date") or date.today())[:10]
    inv_status = doc.get("status") or meta.get("status") or "PENDING"
    if direction == "AP":
        status_label = "✅ تم الصرف والسداد للمورد (PAID)" if inv_status == "PAID" else "⏳ مستحق السداد للمورد الإعلاني (PENDING AP)"
    else:
        status_label = "✅ تم التحصيل والتوريد (PAID)" if inv_status == "PAID" else "⏳ بانتظار السداد والتحصيل (PENDING)"

    # Determine dynamic title based on transaction type, direction, and payer
    if direction == "AP":
        main_title = "مستند استحقاق ومطالبة سداد مورد خدمات دعاية وإعلان"
        sub_title = "Advertising & Media Platform Vendor Payable Voucher (Accounts Payable)"
    elif tx_type == "MARKETING":
        main_title = "فاتورة ضريبية رسمية — خدمات التسويق والدعاية والإعلان العقاري"
        sub_title = "Official ZATCA Tax Invoice — Real Estate Marketing & Advertising Services"
    elif tx_type == "RENT" and payer_type == "OWNER":
        main_title = "فاتورة رسوم توثيق العقد عبر شبكة إيجار الوطنية"
        sub_title = "National Ejar Network Contract Documentation Fee Invoice"
    elif tx_type == "SALE" and payer_type == "OWNER":
        main_title = "إشعار وفاتورة ضريبة التصرفات العقارية RETT (5%)"
        sub_title = "Real Estate Transaction Tax Invoice — ZATCA Statutory Compliance"
    else:
        main_title = "فاتورة ضريبية رسمية (سعي الوساطة العقارية وضريبة القيمة المضافة)"
        sub_title = "Official Tax Invoice — Real Estate Brokerage Commission & VAT"

    line_items = doc.get("line_items") or meta.get("line_items") or []
    if isinstance(line_items, str):
        import json
        try:
            line_items = json.loads(line_items)
        except Exception:
            line_items = []

    table_rows = ""
    if line_items and len(line_items) > 0:
        for itm in line_items:
            itm_desc = itm.get("item_ar") or itm.get("description") or "رسوم نظامية"
            itm_amt = float(itm.get("amount") or 0.0)
            itm_vr = float(itm.get("vat_rate") or 0.0)
            itm_va = float(itm.get("vat_amount") or 0.0)
            itm_tot = float(itm.get("total") or (itm_amt + itm_va))
            table_rows += f"""
            <tr>
                <td>{itm_desc}</td>
                <td>{itm_amt:,.2f}</td>
                <td>{itm_vr:.0f}%</td>
                <td>{itm_va:,.2f}</td>
                <td style="font-weight:bold; color:#16a34a;">{itm_tot:,.2f}</td>
            </tr>
            """
    else:
        table_rows = f"""
        <tr>
            <td>أتعاب وسعي الوساطة العقارية المعتمدة (ترخيص فال: 1200050420 - س.ت: 7038078296)</td>
            <td>{subtotal:,.2f}</td>
            <td>15%</td>
            <td>{vat:,.2f}</td>
            <td style="font-weight:bold; color:#16a34a;">{total:,.2f}</td>
        </tr>
        """

    return f"""
    <div class="doc-title-block">
        <h3>{main_title}</h3>
        <div class="doc-subtitle">{sub_title}</div>
    </div>

    <div class="kpi-row" style="margin-bottom: 20px;">
        <div class="kpi-box" style="border-top: 3px solid #1e3a8a;">
            <div class="kpi-txt">رقم الفاتورة الضريبية</div>
            <div class="kpi-num" style="font-size:1.05em; color:#1e3a8a; font-family:monospace;">{inv_num}</div>
            <div class="kpi-txt">منصة الفوترة الإلكترونية</div>
        </div>
        <div class="kpi-box" style="border-top: 3px solid #16a34a;">
            <div class="kpi-txt">المبلغ الإجمالي شامل الضريبة</div>
            <div class="kpi-num" style="color:#16a34a; font-size:1.3em;">{total:,.2f} ر.س</div>
            <div class="kpi-txt">المبلغ المستحق نظاماً</div>
        </div>
        <div class="kpi-box" style="border-top: 3px solid #0284c7;">
            <div class="kpi-txt">المبلغ الصافي الخاضع</div>
            <div class="kpi-num" style="color:#0284c7; font-size:1.05em;">{subtotal:,.2f} ر.س</div>
            <div class="kpi-txt">القيمة قبل الضريبة</div>
        </div>
        <div class="kpi-box" style="border-top: 3px solid #d97706;">
            <div class="kpi-txt">قيمة الضريبة (VAT)</div>
            <div class="kpi-num" style="color:#d97706; font-size:1.05em;">{vat:,.2f} ر.س</div>
            <div class="kpi-txt">ضريبة القيمة المضافة 15%</div>
        </div>
    </div>

    <div class="info-grid">
        <div class="info-item"><span class="info-label">المنشأة المصدرة:</span><span class="info-val" style="font-weight:700;">مكتب معاذ خضر النمري للخدمات العقارية</span></div>
        <div class="info-item"><span class="info-label">الطرف الملزم بالسداد:</span><span class="info-val" style="font-weight:700;">{cust_name} ({payer_role})</span></div>
        <div class="info-item"><span class="info-label">السجل التجاري / الرقم الوطني:</span><span class="info-val" style="font-family:monospace; font-weight:700;">7038078296</span></div>
        <div class="info-item"><span class="info-label">الوحدة والصفقة:</span><span class="info-val">وحدة #{unit_num} ({tx_type})</span></div>
        <div class="info-item"><span class="info-label">رقم رخصة فال العقارية:</span><span class="info-val" style="font-family:monospace; font-weight:700;">1200050420</span></div>
        <div class="info-item"><span class="info-label">رقم رخصة البلدية:</span><span class="info-val" style="font-family:monospace;">480325607096</span></div>
        <div class="info-item"><span class="info-label">العنوان الوطني المعتمد:</span><span class="info-val">مكة المكرمة - حي العتيبية - شارع الحج</span></div>
        <div class="info-item"><span class="info-label">الرقم الضريبي للمنشأة (VAT ID):</span><span class="info-val" style="font-family:monospace;">300984920100003</span></div>
        <div class="info-item"><span class="info-label">تاريخ الاستحقاق:</span><span class="info-val">{due_date}</span></div>
        <div class="info-item"><span class="info-label">حالة الفاتورة:</span><span class="info-val" style="font-weight:700; color:{'#15803d' if inv_status == 'PAID' else '#b45309'};">{status_label}</span></div>
    </div>

    <table class="data-table" style="margin-top:20px;">
        <thead>
            <tr>
                <th>الوصف والخدمة والرسوم المقررة</th>
                <th>المبلغ الخاضع للضريبة (SAR)</th>
                <th>نسبة الضريبة (VAT)</th>
                <th>قيمة الضريبة (SAR)</th>
                <th>الإجمالي شامل الضريبة (SAR)</th>
            </tr>
        </thead>
        <tbody>
            {table_rows}
            <tr style="font-weight:bold; background:#f8fafc;">
                <td colspan="4" style="text-align:left;">المبلغ الإجمالي المستحق للسداد (Total Due):</td>
                <td style="color:#1e3a8a; font-size:1.15em;">{total:,.2f} ر.س</td>
            </tr>
        </tbody>
    </table>

    <div class="notice-box" style="margin-top:20px;">
        <strong>إشعار نظامي وفق متطلبات هيئة الزكاة والضريبة والجمارك (ZATCA):</strong> تم إصدار هذه الفاتورة وتوثيق الرمز الإلكتروني المشفر QR Code والختم الرقمي بموجب نظام الفوترة الإلكترونية ولائحته التنفيذية بالمملكة العربية السعودية.
    </div>
    """


def render_contract_document(doc: Dict[str, Any], meta: Dict[str, Any]) -> str:
    """Renders Official Sale / Residential Lease / Commercial Lease Agreement (عقد البيع أو الإيجار الموحد المعتمد)."""
    raw_code = (doc.get("document_type_code") or "").upper()
    is_commercial_lease_code = raw_code == "COMMERCIAL_LEASE"
    is_lease = is_commercial_lease_code or ("LEASE" in raw_code) or (str(meta.get("inquiry_type", "")).upper() == "RENT")
    c_type = "COMMERCIAL" if is_commercial_lease_code else str(meta.get("contract_type") or "RESIDENTIAL").upper()
    c_type_label = (
        "عقد الإيجار التجاري الموحد الموثق (سند تنفيذي — شبكة إيجار)"
        if c_type == "COMMERCIAL"
        else "عقد الإيجار السكني الموحد الموثق (سند تنفيذي — شبكة إيجار)"
    )
    doc_title = c_type_label if is_lease else "عقد بيع وتمليك عقاري رسمي موثق"
    doc_subtitle = (
        "Unified Commercial Tenancy Executive Contract — Saudi Ejar Network"
        if (is_lease and c_type == "COMMERCIAL")
        else (
            "Unified Residential Tenancy Executive Contract — Saudi Ejar Network"
            if is_lease
            else "Official Real Estate Sale & Conveyance Agreement — REGA & MoJ Compliant"
        )
    )
    price = float(meta.get("contract_amount") or meta.get("offer_amount") or meta.get("asking_price") or meta.get("rent_price") or 0.0)
    party_a_title = "الطرف الأول (المؤجر):" if is_lease else "الطرف الأول (البائع):"
    party_b_title = "الطرف الثاني (المستأجر):" if is_lease else "الطرف الثاني (المشتري):"
    party_a = meta.get("owner_name") or meta.get("seller_name") or meta.get("party_a") or ("المؤجر / مالك العقار" if is_lease else "البائع / مالك العقار")
    party_b = meta.get("customer_name") or meta.get("buyer_name") or meta.get("party_b") or ("المستأجر" if is_lease else "المشتري")
    prop_name = meta.get("property_name") or f"الوحدة العقارية {meta.get('unit_number', '')}"
    ejar_num = meta.get("ejar_contract_number") or meta.get("contract_number") or doc.get("contract_number") or "--"

    freq_map = {
        "MONTHLY": "شهري (12 دفعة)",
        "QUARTERLY": "ربع سنوي (4 دفعات)",
        "SEMI_ANNUAL": "نصف سنوي (دفعتان)",
        "ANNUAL": "سنوي (دفعة واحدة)"
    }
    freq_label = freq_map.get(str(meta.get("payment_frequency", "")).upper(), meta.get("payment_frequency") or "سنوي")

    pre_app_map = {
        "APPROVED_BY_BOTH": "✓ موافقة واعتماد الطرفين (المؤجر والمستأجر)",
        "PENDING_REVIEW": "⏳ قيد مراجعة وتدقيق الطرفين",
        "REJECTED_BY_TENANT": "✗ اعتراض المستأجر على بعض البنود",
        "REJECTED_BY_OWNER": "✗ اعتراض المؤجر على بعض البنود"
    }
    pre_ch_map = {
        "WHATSAPP": "واتساب (WhatsApp Document & Chat)",
        "EMAIL": "البريد الإلكتروني المعتمد",
        "SMS": "رسالة نصية SMS",
        "IN_PERSON": "حضورياً بالمكتب"
    }
    pre_app_status = meta.get("pre_approval_status")
    pre_app_channel = meta.get("pre_approval_channel")
    pre_approval_html = ""
    if pre_app_status:
        st_label = pre_app_map.get(pre_app_status, pre_app_status)
        ch_label = pre_ch_map.get(pre_app_channel, pre_app_channel or "واتساب")
        pre_approval_html = f"""
        <div class="info-item" style="grid-column: 1 / -1; background:#f0fdf4; padding:8px 12px; border-radius:6px; border:1px solid #bbf7d0;">
            <span class="info-label" style="color:#166534; font-weight:700;">الموافقة المبدئية للأطراف (Pre-Approval):</span>
            <span class="info-val" style="color:#15803d; font-weight:700;">{st_label} — عبر {ch_label}</span>
        </div>
        """

    ejar_top_badge = ""
    if is_lease:
        ejar_top_badge = f"""
        <div style="display:flex; justify-content:space-between; align-items:center; background:#f0f9ff; border:1.5px solid #7dd3fc; border-radius:8px; padding:10px 14px; margin-bottom:14px;">
            <div style="display:flex; align-items:center; gap:8px;">
                <span style="background:#0284c7; color:#fff; font-size:0.78em; padding:3px 10px; border-radius:4px; font-weight:800; letter-spacing:0.5px;">شبكة إيجار الموحدة (EJAR)</span>
                <span style="background:#dcfce7; color:#15803d; border:1px solid #86efac; font-size:0.78em; padding:3px 8px; border-radius:4px; font-weight:700;">سند تنفيذي معتمد</span>
                <span style="background:#fef3c7; color:#b45309; border:1px solid #fde68a; font-size:0.78em; padding:3px 8px; border-radius:4px; font-weight:700;">{c_type_label}</span>
            </div>
            <div style="text-align:left;">
                <span style="font-size:0.75em; color:#64748b; display:block;">رقم العقد في شبكة إيجار:</span>
                <strong style="font-family:monospace; font-size:1.15em; color:#0369a1; letter-spacing:1px;">{ejar_num}</strong>
            </div>
        </div>
        """

    lease_extra = ""
    if is_lease:
        lease_extra = f"""
        <div class="info-item"><span class="info-label">رقم عقد شبكة إيجار:</span><span class="info-val" style="font-family:monospace; font-weight:800; color:#0284c7;">{ejar_num}</span></div>
        <div class="info-item"><span class="info-label">نوع العقد:</span><span class="info-val">{c_type_label}</span></div>
        <div class="info-item"><span class="info-label">سريان العقد:</span><span class="info-val">من {meta.get("start_date", "--")} إلى {meta.get("end_date", "--")}</span></div>
        <div class="info-item"><span class="info-label">دورية سداد الدفعات:</span><span class="info-val">{freq_label}</span></div>
        <div class="info-item"><span class="info-label">مبلغ الضمان / التأمين:</span><span class="info-val">{float(meta.get("deposit_amount") or 0.0):,.2f} ريال</span></div>
        """

    bank_info = ""
    if meta.get("bank_name") or meta.get("bank_iban"):
        bank_info = f"""
        <div style="background:#f0fdf4; border:1px solid #bbf7d0; border-radius:6px; padding:12px; margin-top:14px;">
            <div style="font-weight:700; color:#166534; font-size:0.92em; margin-bottom:8px;">🏦 بيانات الحساب البنكي المعتمد لسداد الدفعات:</div>
            <div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(200px, 1fr)); gap:8px; font-size:0.86em;">
                <div><span style="color:#64748b;">اسم البنك:</span> <strong>{meta.get('bank_name', '--')}</strong></div>
                <div><span style="color:#64748b;">رقم الآيبان (IBAN):</span> <strong style="font-family:monospace; font-size:1.05em; color:#0f172a;">{meta.get('bank_iban', '--')}</strong></div>
                <div><span style="color:#64748b;">المستفيد المعتمد:</span> <strong>{meta.get('bank_beneficiary', '--')}</strong></div>
            </div>
        </div>
        """

    utility_info = ""
    if meta.get("utility_terms"):
        utility_info = f"""
        <div style="background:#f8fafc; border:1px solid #cbd5e1; border-radius:6px; padding:12px; margin-top:14px;">
            <div style="font-weight:700; color:#334155; font-size:0.92em; margin-bottom:6px;">💡 الخدمات والمرافق المستحقة (كهرباء، مياه، غاز، خدمات مشتركة):</div>
            <div style="font-size:0.86em; color:#1e293b; line-height:1.5;">{meta.get('utility_terms')}</div>
        </div>
        """

    maintenance_info = ""
    if meta.get("maintenance_terms"):
        maintenance_info = f"""
        <div style="background:#eff6ff; border:1px solid #bfdbfe; border-radius:6px; padding:12px; margin-top:14px;">
            <div style="font-weight:700; color:#1e40af; font-size:0.92em; margin-bottom:6px;">🛠️ شروط والتزامات الصيانة المعتمدة (معيار شبكة إيجار):</div>
            <div style="font-size:0.86em; color:#1e293b; line-height:1.5;">{meta.get('maintenance_terms')}</div>
        </div>
        """

    notes_val = meta.get("special_conditions") or meta.get("notes") or doc.get("notes")
    notes_info = ""
    if notes_val:
        notes_info = f"""
        <div style="background:#fefce8; border:1px solid #fef08a; border-radius:6px; padding:12px; margin-top:14px;">
            <div style="font-weight:700; color:#854d0e; font-size:0.92em; margin-bottom:6px;">📝 الشروط والأحكام الخاصة المعتمدة:</div>
            <div style="font-size:0.86em; color:#422006; line-height:1.5;">{notes_val}</div>
        </div>
        """

    units_breakdown = meta.get("units_breakdown") or []
    multi_units_table = ""
    if isinstance(units_breakdown, list) and len(units_breakdown) > 1:
        tot_area_val = sum(float(u.get("area_sqm") or 0.0) for u in units_breakdown)
        tot_rent_val = sum(float(u.get("allocated_rent_amount") or u.get("base_rent_price") or 0.0) for u in units_breakdown)
        u_rows_html = "".join([
            f"""
            <tr>
                <td style="padding:6px 10px; border-bottom:1px solid #e2e8f0; font-weight:700;">{idx + 1}</td>
                <td style="padding:6px 10px; border-bottom:1px solid #e2e8f0; font-family:monospace; font-weight:800; color:#1e3a8a;">#{u.get('unit_number', '--')}</td>
                <td style="padding:6px 10px; border-bottom:1px solid #e2e8f0;">{u.get('property_type_name_ar') or 'وحدة عقارية'}</td>
                <td style="padding:6px 10px; border-bottom:1px solid #e2e8f0;">{u.get('floor_label', '--')}</td>
                <td style="padding:6px 10px; border-bottom:1px solid #e2e8f0;">{float(u.get('area_sqm') or 0.0):,.2f} م²</td>
                <td style="padding:6px 10px; border-bottom:1px solid #e2e8f0; font-weight:700; color:#15803d;">{float(u.get('allocated_rent_amount') or u.get('base_rent_price') or 0.0):,.2f} ر.س</td>
            </tr>
            """
            for idx, u in enumerate(units_breakdown)
        ])
        multi_units_table = f"""
        <div style="margin-top:16px;">
            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:8px;">
                <div style="font-weight:700; color:#0f172a; font-size:0.92em;">🏢 بيان الوحدات العقارية المشمولة في العقد الموحد ({len(units_breakdown)} وحدات):</div>
                <div style="font-size:0.82em; color:#1e3a8a; font-weight:700;">إجمالي المساحة: {tot_area_val:,.2f} م² | الإجمالي السنوي: {tot_rent_val:,.2f} ر.س</div>
            </div>
            <table style="width:100%; border-collapse:collapse; font-size:0.84em; background:#fff; border:1px solid #cbd5e1; border-radius:6px; overflow:hidden;">
                <thead>
                    <tr style="background:#f1f5f9; color:#334155; font-weight:700; text-align:right;">
                        <th style="padding:8px 10px; border-bottom:1px solid #cbd5e1;">م</th>
                        <th style="padding:8px 10px; border-bottom:1px solid #cbd5e1;">رقم الوحدة</th>
                        <th style="padding:8px 10px; border-bottom:1px solid #cbd5e1;">التصنيف</th>
                        <th style="padding:8px 10px; border-bottom:1px solid #cbd5e1;">الطابق</th>
                        <th style="padding:8px 10px; border-bottom:1px solid #cbd5e1;">المساحة</th>
                        <th style="padding:8px 10px; border-bottom:1px solid #cbd5e1;">القيمة الإيجارية السنوية المخصصة</th>
                    </tr>
                </thead>
                <tbody>
                    {u_rows_html}
                    <tr style="background:#f0fdf4; font-weight:800; color:#14532d;">
                        <td colspan="4" style="padding:8px 10px;">الإجمالي المجمّع للعقد الموحد ({len(units_breakdown)} وحدات)</td>
                        <td style="padding:8px 10px;">{tot_area_val:,.2f} م²</td>
                        <td style="padding:8px 10px;">{tot_rent_val:,.2f} ر.س</td>
                    </tr>
                </tbody>
            </table>
        </div>
        """

    installments_table = multi_units_table
    if meta.get("installments") and len(meta["installments"]) > 0:
        inst_rows = "".join([
            f"""
            <tr>
                <td style="padding:6px 10px; border-bottom:1px solid #e2e8f0; font-family:monospace;">{inst.get('rent_collection_id') or inst.get('ref', f'INST-{idx+1}')}</td>
                <td style="padding:6px 10px; border-bottom:1px solid #e2e8f0;">الدفعة {idx+1} من {len(meta['installments'])}</td>
                <td style="padding:6px 10px; border-bottom:1px solid #e2e8f0;">{inst.get('due_date', '--')}</td>
                <td style="padding:6px 10px; border-bottom:1px solid #e2e8f0; font-weight:700;">{float(inst.get('amount_due') or inst.get('amount') or 0.0):,.2f} ر.س</td>
                <td style="padding:6px 10px; border-bottom:1px solid #e2e8f0; color:#16a34a;">{float(inst.get('amount_paid', 0.0)):,.2f} ر.س</td>
                <td style="padding:6px 10px; border-bottom:1px solid #e2e8f0;"><span style="background:{'#dcfce7' if inst.get('status') == 'PAID' else '#fffbeb'}; color:{'#15803d' if inst.get('status') == 'PAID' else '#b45309'}; padding:2px 8px; border-radius:4px; font-weight:700; font-size:0.85em;">{inst.get('status', 'DUE')}</span></td>
            </tr>
            """
            for idx, inst in enumerate(meta["installments"])
        ])
        installments_table = multi_units_table + f"""
        <div style="margin-top:16px;">
            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:8px;">
                <div style="font-weight:700; color:#0f172a; font-size:0.92em;">📅 جدول دفعات وأقساط العقد المعتمد في شبكة إيجار:</div>
                <div style="font-size:0.82em; color:#0284c7; font-weight:700;">إجمالي {len(meta['installments'])} دفعات مجدولة</div>
            </div>
            <table style="width:100%; border-collapse:collapse; font-size:0.84em; background:#fff; border:1px solid #e2e8f0; border-radius:6px; overflow:hidden;">
                <thead>
                    <tr style="background:#f8fafc; color:#64748b; font-weight:600; text-align:right;">
                        <th style="padding:8px 10px; border-bottom:1px solid #e2e8f0;">الرقم المرجعي</th>
                        <th style="padding:8px 10px; border-bottom:1px solid #e2e8f0;">الدفعة</th>
                        <th style="padding:8px 10px; border-bottom:1px solid #e2e8f0;">تاريخ الاستحقاق</th>
                        <th style="padding:8px 10px; border-bottom:1px solid #e2e8f0;">المبلغ المستحق</th>
                        <th style="padding:8px 10px; border-bottom:1px solid #e2e8f0;">المسدد</th>
                        <th style="padding:8px 10px; border-bottom:1px solid #e2e8f0;">الحالة</th>
                    </tr>
                </thead>
                <tbody>
                    {inst_rows}
                </tbody>
            </table>
        </div>
        """

    if not installments_table and meta.get("installments_schedule"):
        raw_s = meta.get("installments_schedule")
        if isinstance(raw_s, str):
            try:
                raw_s = json.loads(raw_s)
            except Exception:
                raw_s = None
        if raw_s and isinstance(raw_s, list) and len(raw_s) > 0:
            def _inst_status_badge(inst_item: Dict[str, Any]) -> str:
                st = str(inst_item.get("status") or ("PAID" if inst_item.get("type") == "DEPOSIT" else "DUE")).upper()
                paid_dt = str(inst_item.get("paid_at") or "")[:10]
                if st == "PAID":
                    lbl = "مسدد (عربون)" if inst_item.get("type") == "DEPOSIT" else (f"مسدد ✓ ({paid_dt})" if paid_dt else "مسدد ✓")
                    return f'<span style="background:#dcfce7; color:#15803d; padding:2px 8px; border-radius:4px; font-weight:700; font-size:0.85em;">{lbl}</span>'
                if st == "PARTIAL":
                    return '<span style="background:#e0f2fe; color:#0369a1; padding:2px 8px; border-radius:4px; font-weight:700; font-size:0.85em;">مسدد جزئياً</span>'
                if st == "OVERDUE":
                    return '<span style="background:#fee2e2; color:#b91c1c; padding:2px 8px; border-radius:4px; font-weight:700; font-size:0.85em;">متأخر</span>'
                if st == "CANCELLED":
                    return '<span style="background:#f1f5f9; color:#64748b; padding:2px 8px; border-radius:4px; font-weight:700; font-size:0.85em;">ملغى</span>'
                return '<span style="background:#fffbeb; color:#b45309; padding:2px 8px; border-radius:4px; font-weight:700; font-size:0.85em;">مستحق</span>'

            inst_rows = "".join([
                f"""
                <tr>
                    <td style="padding:6px 10px; border-bottom:1px solid #e2e8f0; font-family:monospace; font-weight:700;">#{inst.get('seq', idx+1)}</td>
                    <td style="padding:6px 10px; border-bottom:1px solid #e2e8f0; font-weight:700;">{inst.get('name', f'الدفعة {idx+1}')}</td>
                    <td style="padding:6px 10px; border-bottom:1px solid #e2e8f0; color:#0369a1; font-weight:600;">{('إيداع بنكي' if inst.get('method') == 'BANK_DEPOSIT' else ('شيك مصرفي مصدق' if inst.get('method') in ('CASHIER_CHECK', 'CERTIFIED_CHECK', 'CHEQUE') else ('تحويل بنكي' if inst.get('method') == 'BANK_TRANSFER' else ('نظام سداد' if inst.get('method') == 'SADAD' else ('نقدي' if inst.get('method') == 'CASH' else inst.get('method', 'حوالة بنكية'))))))}</td>
                    <td style="padding:6px 10px; border-bottom:1px solid #e2e8f0;">{inst.get('timing_desc') or inst.get('due_date', '--')}</td>
                    <td style="padding:6px 10px; border-bottom:1px solid #e2e8f0; font-weight:700; text-align:left;">{float(inst.get('amount') or 0.0):,.2f} ر.س</td>
                    <td style="padding:6px 10px; border-bottom:1px solid #e2e8f0; text-align:center;">{_inst_status_badge(inst)}</td>
                </tr>
                """
                for idx, inst in enumerate(raw_s)
            ])
            table_title = "📅 جدول وآلية دفعات وأقساط العقد الاستثنائي المعتمد:"
            installments_table = f"""
            <div style="margin-top:16px;">
                <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:8px;">
                    <div style="font-weight:700; color:#0f172a; font-size:0.92em;">{table_title}</div>
                    <div style="font-size:0.82em; color:#0284c7; font-weight:700;">إجمالي {len(raw_s)} دفعات مجدولة</div>
                </div>
                <table style="width:100%; border-collapse:collapse; font-size:0.84em; background:#fff; border:1px solid #e2e8f0; border-radius:6px; overflow:hidden;">
                    <thead>
                        <tr style="background:#f8fafc; color:#64748b; font-weight:600; text-align:right;">
                            <th style="padding:8px 10px; border-bottom:1px solid #e2e8f0; width:40px;">#</th>
                            <th style="padding:8px 10px; border-bottom:1px solid #e2e8f0;">الدفعة / الاستحقاق</th>
                            <th style="padding:8px 10px; border-bottom:1px solid #e2e8f0; width:140px;">وسيلة السداد</th>
                            <th style="padding:8px 10px; border-bottom:1px solid #e2e8f0;">موعد الاستحقاق</th>
                            <th style="padding:8px 10px; border-bottom:1px solid #e2e8f0; width:130px; text-align:left;">المبلغ المستحق</th>
                            <th style="padding:8px 10px; border-bottom:1px solid #e2e8f0; width:110px; text-align:center;">الحالة</th>
                        </tr>
                    </thead>
                    <tbody>
                        {inst_rows}
                    </tbody>
                </table>
            </div>
            """

    if is_lease:
        general_terms_html = f"""
        <div class="section-title" style="margin-top:18px;">الشروط والأحكام العامة النظامية (طبقاً لضوابط شبكة إيجار ونظام المعاملات المدنية)</div>
        <div style="font-size:0.86em; color:#334155; line-height:1.8; background:#f8fafc; border:1px solid #e2e8f0; border-radius:6px; padding:14px;">
            <ol style="margin:0; padding-right:20px;">
                <li><strong>الحجية التنفيذية وتوثيق شبكة إيجار:</strong> يُعد هذا العقد الموحد بعد توثيقه في الشبكة الإلكترونية لخدمات الإيجار (إيجار) سنداً تنفيذياً واجب النفاذ أمام محاكم التنفيذ بالمملكة بموجب قرار مجلس الوزراء رقم (405).</li>
                <li><strong>الغرض من الانتفاع وحظر التأجير من الباطن:</strong> يلتزم المستأجر بالانتفاع بالعين المؤجرة في الغرض المحدد بالعقد ({'مزاولة نشاط تجاري مرخص نظاماً مع الالتزام باشتراطات رخصة بلدي والدفاع المدني' if c_type == 'COMMERCIAL' else 'السكن العائلي/الشخصي فقط وفق الأنظمة المرعية'})، ولا يجوز التنازل عن العقد أو التأجير من الباطن إلا بموافقة خطية صريحة وموثقة من المؤجر.</li>
                <li><strong>سداد الأجرة والضرائب والضمان التأميني:</strong> يلتزم المستأجر بسداد الدفعات الإيجارية في مواعيد استحقاقها عبر قنوات الدفع الإلكترونية المعتمدة؛ وتُعفى الإيجارات السكنية من ضريبة القيمة المضافة بينما تخضع الإيجارات التجارية لضريبة القيمة المضافة (15%) وفق أنظمة هيئة الزكاة والضريبة والجمارك (ZATCA). ويُرد مبلغ الضمان التأميني عند انتهاء العقد بعد معاينة الوحدة وحسم تكاليف أي تلفيات غير ناتجة عن الاستعمال المعتاد طبقاً للمادة (14) من نظام الوساطة العقارية.</li>
                <li><strong>التزامات الصيانة والمرافق:</strong> يتحمل المؤجر الصيانة الأساسية والإنشائية والعيوب الخفية التي تخل بالانتفاع، بينما يتحمل المستأجر الصيانة التشغيلية والاستهلاكية الدورية وسداد فواتير المرافق المستقلة (الكهرباء، المياه، الاتصالات) طوال مدة السريان.</li>
                <li><strong>الإخلاء والتسليم وفض المنازعات:</strong> عند انتهاء العقد وعدم تجديده يلتزم المستأجر بإخلاء العين وتسليمها بالحالة التي تسلمها عليها بموجب محضر استلام وتصفية رسمي، وتختص المحاكم المختصة بالمملكة العربية السعودية بالفصل في أي نزاع ينشأ عن تنفيذ هذا العقد.</li>
            </ol>
        </div>
        """
    else:
        rett_val = price * 0.05
        comm_val = price * 0.025
        comm_vat = comm_val * 0.15
        general_terms_html = f"""
        <div class="section-title" style="margin-top:18px;">الشروط والأحكام العامة النظامية لعقد البيع والتمليك العقاري</div>
        <div style="font-size:0.86em; color:#334155; line-height:1.8; background:#f8fafc; border:1px solid #e2e8f0; border-radius:6px; padding:14px;">
            <ol style="margin:0; padding-right:20px;">
                <li><strong>الأهلية وسلامة الملكية وخلو العقار من الموانع:</strong> يقر الطرف الأول (البائع) بملكيته الشرعية والنظامية التامة للعقار بموجب الصك الإلكتروني الساري، وخلوه من أي رهن أو حجز تنفيذي أو نزاع قضائي أو حقوق للغير غير مفصح عنها، طبقاً لنظام المعاملات المدنية ونظام التسجيل العيني للعقار.</li>
                <li><strong>أحكام العربون وجدول سداد الثمن والإفراغ:</strong> يخضع العربون المسدد لأحكام المادة (15) من نظام الوساطة العقارية الصادر بالمرسوم الملكي رقم (م/130) بسقف لا يتجاوز (5%) من قيمة الصفقة ويُعد جزءاً من الثمن الإجمالي، ويلتزم الطرفان بإتمام إجراءات الإفراغ العقاري ونقل الملكية عبر البورصة العقارية أو منصة ناجز بوزارة العدل وفق جدول الدفعات والشيكات المصرفية المصدقة المعتمد أعلاه.</li>
                <li><strong>ضريبة التصرفات العقارية (RETT 5%):</strong> طبقاً للائحة التنفيذية لضريبة التصرفات العقارية الصادرة عن هيئة الزكاة والضريبة والجمارك (ZATCA)، تُحتسب ضريبة التصرفات العقارية بنسبة (5%) بمقدار <strong>({rett_val:,.2f} ر.س)</strong> على البائع وتُوثق برقم طلب وفاتورة سداد رسمية قبل الإفراغ، ما لم يثبت استحقاق إعفاء ضريبي نظامي معتمد.</li>
                <li><strong>سعي الوساطة العقارية وضريبة القيمة المضافة:</strong> طبقاً للمادة (19) من نظام الوساطة العقارية، تستحق المنشأة العقارية المرخصة برخصة (فال) عمولة سعي بحد أقصى (2.5%) بمقدار <strong>({comm_val:,.2f} ر.س)</strong> مضافاً إليها ضريبة القيمة المضافة (15%) بمقدار <strong>({comm_vat:,.2f} ر.س)</strong> بموجب فاتورة ضريبية إلكترونية معتمدة.</li>
                <li><strong>الإفصاح وضمان العيوب الخفية والتسليم:</strong> يلتزم البائع بضمان عدم التعرض والاستحقاق والإفصاح الكامل عن أي عيوب خفية مؤثرة، وتسليم العقار خالياً من الشواغل مع تصفية كافة فواتير الكهرباء والمياه والرسوم السابقة لتاريخ الإفراغ بموجب محضر تسليم نهائي.</li>
                <li><strong>النظام الواجب التطبيق والاختصاص القضائي:</strong> يخضع هذا العقد وتفسيره وتنفيذه لأنظمة المملكة العربية السعودية، وتختص المحاكم المختصة بالمملكة بالفصل في أي نزاع ينشأ عنه.</li>
            </ol>
        </div>
        """

    return f"""
    {ejar_top_badge}
    <div class="doc-title-block">
        <h3>{doc_title}</h3>
        <div class="doc-subtitle">{doc_subtitle}</div>
    </div>
    <div class="info-grid">
        <div class="info-item"><span class="info-label">رقم العقد الموحد:</span><span class="info-val">{meta.get("contract_number") or doc.get("contract_number") or "--"}</span></div>
        <div class="info-item"><span class="info-label">تاريخ تحرير وتوثيق العقد:</span><span class="info-val">{meta.get("start_date") or doc.get("issued_at") or date.today().isoformat()}</span></div>
        <div class="info-item"><span class="info-label">{party_a_title}</span><span class="info-val">{party_a}</span></div>
        <div class="info-item"><span class="info-label">{party_b_title}</span><span class="info-val">{party_b}</span></div>
        <div class="info-item"><span class="info-label">العين العقارية محل التعاقد:</span><span class="info-val">{prop_name}</span></div>
        <div class="info-item"><span class="info-label">القيمة المالية الإجمالية للعقد:</span><span class="info-val">{price:,.2f} ريال سعودي</span></div>
        <div class="info-item" style="grid-column: 1 / -1;"><span class="info-label">الوسيط العقاري المعتمد والمسوق:</span><span class="info-val">مكتب معاذ خضر النمري للخدمات العقارية (ترخيص فال: 1200050420 &bull; س.ت: 7038078296 &bull; رخصة بلدية: 480325607096)</span></div>
        {lease_extra}
        {pre_approval_html}
    </div>
    {bank_info}
    {utility_info}
    {maintenance_info}
    {notes_info}
    {installments_table}
    {general_terms_html}
    <div class="notice-box" style="margin-top:16px;">
        <strong>حجية العقد والاعتماد النظامي:</strong> يعتبر هذا العقد ملزماً لطرفيه ومحرراً وفق الأنظمة واللوائح الصادرة عن الهيئة العامة للعقار ووزارة العدل ونظام المعاملات المدنية بالمملكة العربية السعودية.
    </div>
    <div class="signatures-area">
        <div class="signature-box">
            <div class="signature-role">{party_a_title.rstrip(':')}</div>
            <div class="signature-space">{party_a}</div>
            <div style="font-size:0.75em; color:#64748b;">الإقرار والتوقيع الرسمي</div>
        </div>
        <div class="signature-box">
            <div class="signature-role">توثيق وختم الوسيط العقاري المرخص (فال)</div>
            <div class="signature-stamp">موثق نظاماً</div>
            <div style="font-size:0.75em; color:#64748b; margin-top:4px;">رخصة فال رقم: 1200050420</div>
        </div>
        <div class="signature-box">
            <div class="signature-role">{party_b_title.rstrip(':')}</div>
            <div class="signature-space">{party_b}</div>
            <div style="font-size:0.75em; color:#64748b;">الإقرار والتوقيع الرسمي</div>
        </div>
    </div>
    """


def render_commission_settlement(doc: Dict[str, Any], meta: Dict[str, Any]) -> str:
    """Renders Official Licensed Broker Commission Settlement Voucher (سند صرف واعتماد عمولة الوسيط المرخص فال)."""
    comm_amount = float(meta.get("commission_amount") or meta.get("amount") or doc.get("amount") or 0.0)
    deal_value = float(meta.get("contract_amount") or meta.get("offer_amount") or meta.get("gross_deal_value") or doc.get("gross_deal_value") or (comm_amount / 0.0075 if comm_amount > 0 else 0.0))
    broker_name = meta.get("user_name") or meta.get("broker_name") or doc.get("broker_name") or doc.get("user_name") or "الوسيط المعتمد"
    fal_no = meta.get("fal_license_number") or "1200050420"
    iban = meta.get("iban") or "SA0380000000608010167519"
    contract_ref = meta.get("contract_number") or doc.get("contract_number") or "عقد موثق"
    unit_ref = meta.get("unit_number") or doc.get("unit_number") or "--"
    comm_id = meta.get("commission_id") or doc.get("commission_id") or doc.get("document_id") or "--"
    rate = meta.get("rate") or meta.get("commission_rate")
    rate_str = f"{float(rate):g}%" if rate is not None else "--"
    gross_brokerage = float(meta.get("gross_brokerage_amount") or 0.0)
    gov_fees = float(meta.get("gov_fees_deducted") or 0.0)
    net_base = float(meta.get("net_commission_base") or (gross_brokerage - gov_fees if gross_brokerage > 0 else comm_amount))
    status = (meta.get("status") or doc.get("status") or "PAID").upper()
    status_ar = "مصروفة ومسددة بالبنك" if status == "PAID" else ("معتمدة للصرف" if status == "APPROVED" else status)
    paid_date = str(meta.get("paid_at") or meta.get("approved_at") or doc.get("issued_at") or date.today())[:10]
    calc_notes = meta.get("calculation_notes") or doc.get("notes") or ""

    # Harmonize mathematical labels: if net_base equals gross_brokerage, the 15% VAT was added on top in customer invoicing
    if abs(net_base - gross_brokerage) < 0.01 and gov_fees > 0:
        row1_label = "إجمالي السعي والرسوم المحصلة من العميل (شامل ضريبة القيمة المضافة)"
        row1_amount = gross_brokerage + gov_fees
        row2_label = "يستبعد: ضريبة القيمة المضافة (15%) الموردة للزكاة والضريبة"
        row2_amount = gov_fees
        row3_label = "صافي وعاء سعي المنشأة المعتمد للتقاسم"
        row3_amount = net_base
    else:
        row1_label = "إجمالي سعي الوساطة المحصل لحساب المنشأة"
        row1_amount = gross_brokerage
        row2_label = "يستبعد: ضريبة القيمة المضافة (15%) والرسوم الحكومية"
        row2_amount = gov_fees
        row3_label = "صافي وعاء العمولة المعتمد للتقاسم"
        row3_amount = net_base

    return f"""
    <div class="doc-title-block">
        <div style="display:inline-block; background:#dcfce7; color:#166534; font-weight:700; font-size:0.85em; padding:4px 12px; border-radius:20px; margin-bottom:6px;">
            ✓ سند صرف معتمد — الهيئة العامة للعقار (رخصة فال)
        </div>
        <h3 style="margin:4px 0 6px 0;">سند صرف واعتماد عمولة وسيط عقاري مرخص</h3>
        <div class="doc-subtitle">Official REGA Fal-Licensed Broker Commission Disbursement Voucher • {comm_id}</div>
    </div>

    <div class="info-grid">
        <div class="info-item"><span class="info-label">اسم الوسيط المستحق:</span><span class="info-val"><strong>{broker_name}</strong></span></div>
        <div class="info-item"><span class="info-label">رقم رخصة فال العقارية:</span><span class="info-val" style="font-family:monospace; font-weight:700;">{fal_no}</span></div>
        <div class="info-item"><span class="info-label">رقم العقد المعتمد:</span><span class="info-val" style="font-family:monospace; font-weight:700; color:#1e40af;">{contract_ref}</span></div>
        <div class="info-item"><span class="info-label">الوحدة العقارية:</span><span class="info-val">{unit_ref}</span></div>
        <div class="info-item"><span class="info-label">إجمالي قيمة الصفقة:</span><span class="info-val">{deal_value:,.2f} ريال سعودي</span></div>
        <div class="info-item"><span class="info-label">حالة الصرف البنكي:</span><span class="info-val" style="color:#15803d; font-weight:700;">{status_ar}</span></div>
        <div class="info-item"><span class="info-label">الحساب البنكي (IBAN):</span><span class="info-val" style="font-family:monospace; font-size:0.9em;">{meta.get("bank_name") + " — " if meta.get("bank_name") else ""}{iban}</span></div>
        <div class="info-item"><span class="info-label">تاريخ الاعتماد والصرف:</span><span class="info-val">📅 {meta.get("payout_date") or paid_date}</span></div>
        {f'<div class="info-item"><span class="info-label">مرجع القيد / الحوالة:</span><span class="info-val" style="font-family:monospace; font-weight:700;">{meta.get("journal_reference")}</span></div>' if meta.get("journal_reference") else ''}
    </div>

    <!-- تفاصيل الاحتساب المحاسبي المعتمد -->
    <table style="width:100%; border-collapse:collapse; margin-top:16px; font-size:0.9em; background:#ffffff; border:1px solid #e2e8f0; border-radius:6px; overflow:hidden;">
        <thead>
            <tr style="background:#f8fafc; border-bottom:2px solid #cbd5e1; text-align:start;">
                <th style="padding:10px 12px; color:#334155;">بيان الاحتساب المالي</th>
                <th style="padding:10px 12px; text-align:end; color:#334155;">المبلغ (ريال سعودي)</th>
            </tr>
        </thead>
        <tbody>
            <tr style="border-bottom:1px solid #f1f5f9;">
                <td style="padding:10px 12px;">{row1_label}</td>
                <td style="padding:10px 12px; text-align:end; font-weight:600;">{row1_amount:,.2f} ر.س</td>
            </tr>
            <tr style="border-bottom:1px solid #f1f5f9; color:#b91c1c;">
                <td style="padding:10px 12px;">{row2_label}</td>
                <td style="padding:10px 12px; text-align:end; font-weight:600;">- {row2_amount:,.2f} ر.س</td>
            </tr>
            <tr style="border-bottom:1px solid #f1f5f9; background:#fafafa;">
                <td style="padding:10px 12px; font-weight:700; color:#0f172a;">{row3_label}</td>
                <td style="padding:10px 12px; text-align:end; font-weight:700; color:#0f172a;">{row3_amount:,.2f} ر.س</td>
            </tr>
            <tr style="border-bottom:1px solid #f1f5f9;">
                <td style="padding:10px 12px;">نسبة مشاركة الوسيط المستحقة</td>
                <td style="padding:10px 12px; text-align:end; font-weight:700; color:#2563eb;">{rate_str}</td>
            </tr>
            <tr style="background:#ecfdf5; font-size:1.05em; font-weight:800; color:#166534;">
                <td style="padding:12px;">صافي مبلغ العمولة المصروف للوسيط</td>
                <td style="padding:12px; text-align:end;">{comm_amount:,.2f} ريال سعودي</td>
            </tr>
        </tbody>
    </table>

    {f'<div style="background:#f8fafc; border:1px solid #e2e8f0; border-radius:6px; padding:10px 14px; margin-top:14px; font-size:0.85em; color:#475569;"><strong>ملاحظات التسوية:</strong> {calc_notes}</div>' if calc_notes else ''}

    <div class="notice-box" style="margin-top:16px;">
        <strong>إشعار الصرف والاعتماد المحاسبي:</strong> تم تدقيق سريان رخصة فال للوسيط واستيفاء شروط العقد وتحصيل سعي الوساطة كاملاً في الحساب البنكي المعتمد، وجرى صرف العمولة وقيدها محاسبياً طبقاً للائحة الوساطة العقارية وضوابط هيئة الزكاة والضريبة والجمارك.
    </div>
    """


def render_soil_report(doc: Dict[str, Any], meta: Dict[str, Any]) -> str:
    """Renders Soil & Environmental Inspection report."""
    return f"""
    <div class="doc-title-block">
        <h3>تقرير جسات التربة والسلامة الإنشائية SBC</h3>
        <div class="doc-subtitle">فحص التربة والأساسات المعتمد وفق كود البناء السعودي</div>
    </div>
    <div class="info-grid">
        <div class="info-item"><span class="info-label">قدرة التحمل:</span><span class="info-val">{meta.get('bearing_capacity', '300 kPa')}</span></div>
        <div class="info-item"><span class="info-label">النطاق الزلزالي:</span><span class="info-val">{meta.get('seismic_zone', 'Zone 2B')}</span></div>
        <div class="info-item"><span class="info-label">الملاحظات الإنشائية:</span><span class="info-val">{meta.get('structural_notes', 'مطابق للاشتراطات الفنية')}</span></div>
    </div>
    """


def render_payment_receipt_document(doc: Dict[str, Any], meta: Dict[str, Any]) -> str:
    """Renders Official Real Estate Payment & Rent Collection Receipt Voucher (سند قبض مالي رسمي — تحصيل دفعة إيجارية)."""
    receipt_no = meta.get("receipt_number") or doc.get("file_name") or f"REC-{doc.get('document_id', '001')}"
    if receipt_no.endswith(".pdf"):
        receipt_no = receipt_no[:-4]

    amount_paid = float(meta.get("amount_paid") or meta.get("amount") or doc.get("amount") or 0.0)
    amount_due = float(meta.get("amount_due") or amount_paid)
    remaining_balance = float(meta.get("remaining_balance", 0.0) or (amount_due - amount_paid if amount_due > amount_paid else 0.0))
    contract_number = meta.get("contract_number") or doc.get("contract_number") or meta.get("contract_ref") or "عقد إيجار موحد"
    unit_number = meta.get("unit_number") or doc.get("unit_number") or "--"
    property_name = meta.get("property_name") or meta.get("building_name") or meta.get("project_name") or f"الوحدة {unit_number}"
    tenant_name = meta.get("customer_name") or meta.get("tenant_name") or doc.get("customer_name") or "المستأجر المستفيد"
    owner_name = meta.get("owner_name") or meta.get("landlord_name") or meta.get("bank_beneficiary") or "المؤجر / مالك العقار"
    
    payment_method = meta.get("payment_method") or "EJAR_ONLINE"
    if payment_method == "EJAR_ONLINE":
        payment_method_label = "بوابة إيجار الإلكترونية (مدى / سداد)"
    elif payment_method == "BANK_TRANSFER":
        payment_method_label = "تحويل بنكي مباشر لحساب المالك"
    elif payment_method == "CHEQUE":
        payment_method_label = "شيك مصرفي معتمد"
    else:
        payment_method_label = payment_method

    payment_ref = meta.get("payment_reference") or meta.get("ref_no") or f"EJR-{meta.get('rent_collection_id', '998811').replace('rent_collection-', '')}"
    bank_name = meta.get("bank_name") or "مصرف الراجحي"
    bank_iban = meta.get("bank_iban") or "SA0380000000608010167890"
    installment_label = meta.get("installment_label") or "الدفعة 1 من 2"
    due_date = str(meta.get("due_date", ""))[:10] or "2026-11-05"
    paid_at = str(meta.get("paid_at") or meta.get("payment_date") or doc.get("issued_at") or doc.get("created_at") or date.today())[:19].replace("T", " ")

    return f"""
    <div class="doc-title-block">
        <h3>سند قبض مالي رسمي — تحصيل دفعة إيجارية</h3>
        <div class="doc-subtitle">Official Rent Payment Receipt Voucher — Ejari / Tenancy Network Compliant</div>
    </div>

    <div class="kpi-row" style="margin-bottom: 20px;">
        <div class="kpi-box" style="border-top: 3px solid #1e3a8a;">
            <div class="kpi-txt">رقم سند القبض</div>
            <div class="kpi-num" style="font-size:1.05em; color:#1e3a8a;">{receipt_no}</div>
            <div class="kpi-txt">سجل المقبوضات المالية</div>
        </div>
        <div class="kpi-box" style="border-top: 3px solid #16a34a;">
            <div class="kpi-txt">المبلغ المحصل والمسدد</div>
            <div class="kpi-num" style="color:#16a34a; font-size:1.3em;">{amount_paid:,.2f} ر.س</div>
            <div class="kpi-txt">تم التسليم والمطابقة بنكياً</div>
        </div>
        <div class="kpi-box" style="border-top: 3px solid #0284c7;">
            <div class="kpi-txt">الدفعة الإيجارية المستحقة</div>
            <div class="kpi-num" style="color:#0284c7; font-size:1.05em;">{amount_due:,.2f} ر.س</div>
            <div class="kpi-txt">{installment_label}</div>
        </div>
        <div class="kpi-box" style="border-top: 3px solid #64748b;">
            <div class="kpi-txt">الرصيد المتبقي على الدفعة</div>
            <div class="kpi-num" style="color:{'#dc2626' if remaining_balance > 0 else '#16a34a'}; font-size:1.05em;">{remaining_balance:,.2f} ر.س</div>
            <div class="kpi-txt">{'متبقٍ بذمة المستأجر' if remaining_balance > 0 else 'خالصة ومسواة بالكامل'}</div>
        </div>
    </div>

    <div class="info-grid">
        <div class="info-item"><span class="info-label">اسم المستأجر (المسدد):</span><span class="info-val" style="font-weight:700;">{tenant_name}</span></div>
        <div class="info-item"><span class="info-label">المؤجر / المستفيد:</span><span class="info-val">{owner_name}</span></div>
        <div class="info-item"><span class="info-label">رقم عقد الإيجار الموحد:</span><span class="info-val" style="color:#1e3a8a; font-weight:700;">{contract_number}</span></div>
        <div class="info-item"><span class="info-label">الوحدة العقارية:</span><span class="info-val">{unit_number} ({property_name})</span></div>
        <div class="info-item"><span class="info-label">تاريخ الاستحقاق النظامي:</span><span class="info-val">{due_date}</span></div>
        <div class="info-item"><span class="info-label">تاريخ وساعة التحصيل الفعلي:</span><span class="info-val" style="color:#15803d; font-weight:700;">{paid_at}</span></div>
        <div class="info-item"><span class="info-label">طريقة السداد المعتمدة:</span><span class="info-val">{payment_method_label}</span></div>
        <div class="info-item"><span class="info-label">رقم العملية / المرجع:</span><span class="info-val" style="font-family:monospace; font-weight:700;">{payment_ref}</span></div>
        <div class="info-item"><span class="info-label">الحساب البنكي المودع به:</span><span class="info-val">{bank_name}</span></div>
        <div class="info-item"><span class="info-label">الآيبان البنكي (IBAN):</span><span class="info-val" style="font-family:monospace; font-size:0.9em;">{bank_iban}</span></div>
    </div>

    <table class="data-table" style="margin-top:20px;">
        <thead>
            <tr>
                <th>بيان المستحقات والدفعات</th>
                <th>رقم العقد / المرجع</th>
                <th>تاريخ الاستحقاق</th>
                <th>المبلغ المطلوب (SAR)</th>
                <th>المبلغ المسدد (SAR)</th>
                <th>الرصيد المتبقي (SAR)</th>
            </tr>
        </thead>
        <tbody>
            <tr>
                <td><strong>{installment_label}</strong> — إيجار وحدة رقم {unit_number}</td>
                <td>{contract_number}</td>
                <td>{due_date}</td>
                <td>{amount_due:,.2f}</td>
                <td style="color:#16a34a; font-weight:bold; font-size:1.05em;">{amount_paid:,.2f}</td>
                <td style="color:{'#dc2626' if remaining_balance > 0 else '#16a34a'}; font-weight:bold;">{remaining_balance:,.2f}</td>
            </tr>
            <tr style="background:#f8fafc; font-weight:bold;">
                <td colspan="4" style="text-align:left;">إجمالي المبلغ المقبوض بموجب هذا السند:</td>
                <td colspan="2" style="color:#15803d; font-size:1.15em;">{amount_paid:,.2f} ر.س</td>
            </tr>
        </tbody>
    </table>

    <div class="notice-box" style="margin-top:20px;">
        <strong>إشعار وتأكيد مالي:</strong> يعتبر هذا السند إشعاراً رسمياً ومخالصة مالية نهائية باستلام الدفعة الموضحة أعلاه والمستحقة بموجب عقد الإيجار الإلكتروني الموحد الموثق، ومثبتة بقيود الحسابات المصرفية المعتمدة.
    </div>

    <div style="margin-top:30px; display:flex; justify-content:space-between; align-items:flex-end; border-top:1px dashed var(--border); padding-top:20px;">
        <div style="text-align:center;">
            <div style="font-size:0.85em; color:var(--text-muted); margin-bottom:40px;">المحاسب المستلم / أمين الصندوق</div>
            <div style="font-weight:700; border-top:1px solid #94a3b8; padding-top:4px; min-width:180px;">قسم المالية والحسابات</div>
        </div>
        <div style="text-align:center; border:2px dashed #16a34a; border-radius:8px; padding:10px 18px; background:#f0fdf4;">
            <div style="color:#15803d; font-weight:800; font-size:0.95em;">✓ معتمد ومسدد إلكترونياً</div>
            <div style="font-size:0.75em; color:#475569; margin-top:2px;">منصة RECRM — إدارة الأملاك</div>
        </div>
        <div style="text-align:center;">
            <div style="font-size:0.85em; color:var(--text-muted); margin-bottom:40px;">المدير المالي والعمليات</div>
            <div style="font-weight:700; border-top:1px solid #94a3b8; padding-top:4px; min-width:180px;">الاعتماد والتدقيق</div>
        </div>
    </div>
    """


def render_company_license_document(doc: Dict[str, Any], meta: Dict[str, Any]) -> str:
    """Renders official company legal licenses, permits, and registration documents with embedded viewer."""
    doc_type_name = doc.get("document_type_name") or "وثيقة رسمية للمنشأة"
    file_name = doc.get("file_name", "")
    notes = doc.get("notes") or meta.get("notes") or ""
    storage_uri = doc.get("storage_uri") or ""

    issuer = meta.get("issuer") or meta.get("municipality") or "الجهات الحكومية والرقابية بالمملكة"
    lic_num = meta.get("license_number") or meta.get("cr_number") or meta.get("certificate_number") or meta.get("national_unified_number") or "--"
    issue_date = str(doc.get("issued_at") or meta.get("issue_date") or "--")
    issue_hijri = meta.get("issue_date_hijri") or ""
    expiry_date = str(doc.get("expires_at") or meta.get("expiry_date") or "دائم / غير محدد")
    expiry_hijri = meta.get("expiry_date_hijri") or meta.get("expiry_hijri") or ""

    dates_display = f"{expiry_date}"
    if expiry_hijri:
        dates_display += f" (الموافق {expiry_hijri} هـ)"

    issue_display = f"{issue_date}"
    if issue_hijri:
        issue_display += f" (الموافق {issue_hijri} هـ)"

    activities_html = ""
    if "activities" in meta and isinstance(meta["activities"], list):
        acts = meta["activities"]
        acts_rows = "".join([f'<div style="background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 6px; padding: 6px 10px; font-size: 0.9em;"><strong>كود {a.get("code")}:</strong> {a.get("name")}</div>' for a in acts])
        activities_html = f"""
        <div style="margin-top: 15px;">
            <strong style="color: #1e3a8a;">الأنشطة العقارية والتجارية المعتمدة بالسجل:</strong>
            <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap: 8px; margin-top: 8px;">
                {acts_rows}
            </div>
        </div>
        """

    preview_embed = ""
    if storage_uri:
        if storage_uri.lower().endswith(".pdf"):
            preview_embed = f"""
            <div style="margin-top: 20px; border: 1px solid #cbd5e1; border-radius: 8px; overflow: hidden; background: #fff;">
                <div style="background: #f1f5f9; padding: 8px 14px; font-size: 0.88em; font-weight: 700; color: #475569; display: flex; justify-content: space-between; align-items: center;">
                    <span>📄 معاينة الوثيقة الأصلية المعتمدة (PDF)</span>
                    <a href="{storage_uri}" target="_blank" style="color: #2563eb; text-decoration: none;">فتح في نافذة مستقلة ↗</a>
                </div>
                <iframe src="{storage_uri}" style="width: 100%; height: 750px; border: none;"></iframe>
            </div>
            """
        elif any(storage_uri.lower().endswith(ext) for ext in [".jpg", ".jpeg", ".png"]):
            preview_embed = f"""
            <div style="margin-top: 20px; border: 1px solid #cbd5e1; border-radius: 8px; overflow: hidden; background: #fff; text-align: center; padding: 15px;">
                <div style="margin-bottom: 10px; display: flex; justify-content: space-between; align-items: center;">
                    <span style="font-size: 0.88em; font-weight: 700; color: #475569;">🖼️ معاينة الوثيقة الأصلية المعتمدة</span>
                    <a href="{storage_uri}" target="_blank" style="color: #2563eb; text-decoration: none;">فتح بحجم كامل ↗</a>
                </div>
                <img src="{storage_uri}" style="max-width: 100%; height: auto; border-radius: 6px; box-shadow: 0 2px 8px rgba(0,0,0,0.08);" alt="{file_name}" />
            </div>
            """

    return f"""
    <div class="doc-title-block">
        <h3>{doc_type_name}</h3>
        <div class="doc-subtitle">{file_name}</div>
    </div>

    <div class="info-grid">
        <div class="info-item"><span class="info-label">رقم الترخيص / السجل:</span><span class="info-val" style="font-family: monospace; font-weight: 800; color: #1e3a8a;">{lic_num}</span></div>
        <div class="info-item"><span class="info-label">جهة الإصدار والاعتماد:</span><span class="info-val">{issuer}</span></div>
        <div class="info-item"><span class="info-label">المنشأة المرخصة:</span><span class="info-val">مكتب معاذ خضر النمري للخدمات العقارية</span></div>
        <div class="info-item"><span class="info-label">حالة الوثيقة:</span><span class="info-val" style="color: #16a34a; font-weight: 700;">ساري ومعتمد رسميـاً</span></div>
        <div class="info-item"><span class="info-label">تاريخ الإصدار:</span><span class="info-val">{issue_display}</span></div>
        <div class="info-item"><span class="info-label">تاريخ نهاية السريان:</span><span class="info-val" style="color: #b45309; font-weight: 700;">{dates_display}</span></div>
    </div>

    {activities_html}

    {f'<div class="notice-box" style="margin-top: 15px;"><strong>بيان الوثيقة:</strong><br>{notes}</div>' if notes else ''}

    {preview_embed}
    """


def render_generic_document(doc: Dict[str, Any], meta: Dict[str, Any]) -> str:
    """Fallback renderer for any official document."""
    doc_type_name = doc.get("document_type_name") or doc.get("document_type_code") or "مستند رسمي"
    file_name = doc.get("file_name", "وثيقة رسمية")
    notes = doc.get("notes") or meta.get("notes") or "مستند معتمد وموثق في خزينة المستندات الرقمية لمنصة RECRM."

    return f"""
    <div class="doc-title-block">
        <h3>{doc_type_name}</h3>
        <div class="doc-subtitle">{file_name}</div>
    </div>

    <div class="info-grid">
        <div class="info-item"><span class="info-label">رقم الوثيقة:</span><span class="info-val">{doc.get("document_id")}</span></div>
        <div class="info-item"><span class="info-label">تاريخ التوثيق والإصدار:</span><span class="info-val">{doc.get("issued_at") or doc.get("created_at")}</span></div>
        <div class="info-item"><span class="info-label">الجهة المرتبطة:</span><span class="info-val">{doc.get("customer_name") or meta.get("customer_name") or "مكتب العقارات"}</span></div>
        <div class="info-item"><span class="info-label">الوحدة العقارية:</span><span class="info-val">{doc.get("unit_number") or meta.get("unit_number") or "--"}</span></div>
    </div>

    <div class="notice-box">
        <strong>بيان وملاحظات المستند:</strong><br>
        {notes}
    </div>
    """


def render_reservation_document(doc: Dict[str, Any], meta: Dict[str, Any]) -> str:
    """Renders the official Saudi Earnest Money Deposit & Reservation Receipt (سند حجز وحدة عقارية وإيداع عربون)."""
    res_num = meta.get("reservation_number") or doc.get("document_id") or "RES-000001"
    dep_amount = float(meta.get("deposit_amount", 0.0) or 0.0)
    
    # Accurate property/deal price resolution:
    offer_amount = meta.get("offer_amount") or meta.get("acquisition_price") or meta.get("expected_value") or meta.get("asking_price") or meta.get("rent_price")
    if offer_amount is not None:
        offer_amount = float(offer_amount)
    elif dep_amount > 0:
        offer_amount = dep_amount / 0.05
    else:
        offer_amount = 0.0

    inquiry_type = str(meta.get("inquiry_type", "BUY")).upper()
    if inquiry_type == "RENT":
        doc_main_title = "سند حجز وحدة عقارية وإيداع عربون إيجاري"
        doc_sub_title = "Official Real Estate Lease Reservation & Earnest Money Deposit Certificate"
        buyer_role_title = "المستأجر (الحاجز)"
        owner_role_title = "المؤجر / مالك العقار"
        price_metric_title = "القيمة الإيجارية السنوية"
        price_metric_sub = "إجمالي الأجرة السنوية المعتمدة"
        terms_completion_text = "مهلة توثيق العقد الإيجاري: يلتزم الطرفان باستكمال توثيق عقد الإيجار الموحد عبر شبكة إيجار وسداد باقي الدفعة الأولى قبل انتهاء المهلة المحددة."
    elif inquiry_type == "INVESTMENT":
        doc_main_title = "سند حجز أصل عقاري استثماري وإيداع عربون الجدية"
        doc_sub_title = "Official Real Estate Investment Reservation & Earnest Money Deposit Certificate"
        buyer_role_title = "المستثمر (الحاجز)"
        owner_role_title = "المالك / المفوض بالبيع"
        price_metric_title = "قيمة الاستحواذ الإجمالية"
        price_metric_sub = "القيمة الاستثمارية المعتمدة للشراء"
        terms_completion_text = "مهلة الإفراغ العقاري: يلتزم الطرفان باستكمال الإفراغ العقاري ونقل الملكية وسداد باقي الثمن عبر البورصة العقارية أو منصة ناجز قبل انتهاء المهلة المحددة."
    else:
        doc_main_title = "سند حجز وحدة عقارية وإيداع عربون الشراء"
        doc_sub_title = "Official Real Estate Purchase Reservation & Earnest Money Deposit Certificate"
        buyer_role_title = "المشتري (الحاجز)"
        owner_role_title = "المالك / الطرف البائع"
        price_metric_title = "قيمة الشراء المعتمدة"
        price_metric_sub = "إجمالي الثمن المتفق عليه للوحدة"
        terms_completion_text = "مهلة الإفراغ العقاري: يلتزم الطرفان باستكمال الإفراغ العقاري وسداد باقي الثمن عبر البورصة العقارية أو منصة ناجز بوزارة العدل قبل انتهاء المهلة المحددة."

    customer_name = meta.get("customer_name") or doc.get("customer_name") or "العميل المستفيد"
    owner_name = meta.get("owner_name") or meta.get("seller_name") or "مالك العقار المعتمد"
    prop_name = meta.get("property_name") or f"الوحدة العقارية {meta.get('unit_number', '')}"
    unit_num = meta.get("unit_number") or "--"
    
    area_val = meta.get("area_sqm")
    area_sqm = f"{float(area_val):,.2f} م²" if area_val else "حسب الصك المعتمد"

    city = meta.get("city_name") or "المملكة العربية السعودية"
    project_or_bld = meta.get("project_name") or meta.get("building_name") or ""
    city_district = f"{city} - {project_or_bld}" if project_or_bld else city

    expiry_date = str(meta.get("expires_at", "خلال 48 ساعة من تاريخ الإصدار"))[:10]
    res_status = meta.get("status", "ACTIVE")
    status_label = "حجز نشط ومثبت (ACTIVE)" if res_status == "ACTIVE" else ("حجز مكتمل بالإفراغ (CONVERTED)" if res_status == "CONVERTED" else res_status)
    national_id = meta.get("national_id") or meta.get("customer_mobile") or "موثق بالنظام"

    content = f"""
    <div class="doc-title-block">
        <h3>{doc_main_title}</h3>
        <div class="doc-subtitle">{doc_sub_title}</div>
    </div>

    <div class="kpi-row">
        <div class="kpi-box">
            <div class="kpi-txt">رقم الحجز الرسمي</div>
            <div class="kpi-num" style="font-size:1.1em; color:#1e40af;">{res_num}</div>
            <div class="kpi-txt">سجل الحجوزات العقارية</div>
        </div>
        <div class="kpi-box">
            <div class="kpi-txt">مبلغ العربون المودع (Earnest Money)</div>
            <div class="kpi-num" style="color:#16a34a;">{dep_amount:,.2f} ر.س</div>
            <div class="kpi-txt">دفعة حجز مؤكدة</div>
        </div>
        <div class="kpi-box">
            <div class="kpi-txt">{price_metric_title}</div>
            <div class="kpi-num" style="color:#0284c7;">{offer_amount:,.2f} ر.س</div>
            <div class="kpi-txt">{price_metric_sub}</div>
        </div>
        <div class="kpi-box">
            <div class="kpi-txt">حالة الحجز القانونية</div>
            <div class="kpi-num" style="color:#7c3aed; font-size:1.0em;">{status_label}</div>
            <div class="kpi-txt">ساري حتى {expiry_date}</div>
        </div>
    </div>

    <div class="section-title">أولاً: بيانات الأصل والوحدة العقارية المحجوزة</div>
    <div class="info-grid">
        <div class="info-item"><span class="info-label">اسم المشروع / المبنى:</span><span class="info-val">{prop_name}</span></div>
        <div class="info-item"><span class="info-label">رقم الوحدة:</span><span class="info-val">{unit_num}</span></div>
        <div class="info-item"><span class="info-label">المدينة والحي:</span><span class="info-val">{city_district}</span></div>
        <div class="info-item"><span class="info-label">المساحة الإجمالية:</span><span class="info-val">{area_sqm}</span></div>
        <div class="info-item"><span class="info-label">{buyer_role_title}:</span><span class="info-val">{customer_name}</span></div>
        <div class="info-item"><span class="info-label">{owner_role_title}:</span><span class="info-val">{owner_name}</span></div>
        <div class="info-item"><span class="info-label">صلاحية الحجز حتى:</span><span class="info-val">{expiry_date}</span></div>
        <div class="info-item"><span class="info-label">الوسيط العقاري المعتمد:</span><span class="info-val">مكتب معاذ خضر النمري للخدمات العقارية (ترخيص فال: 1200050420 &bull; س.ت: 7038078296)</span></div>
    </div>

    <div class="section-title">ثانياً: الشروط والأحكام النظامية للحجز والعربون (وفق لائحة الهيئة العامة للعقار)</div>
    <div style="font-size:0.88em; color:#334155; line-height:1.8; background:#f8fafc; border:1px solid #e2e8f0; border-radius:6px; padding:14px; margin-bottom:16px;">
        <ol style="margin:0; padding-right:20px;">
            <li><strong>أثر الحجز على الأصل:</strong> بموجب هذا السند وسداد العربون، تُسحب الوحدة العقارية فوراً من قائمة العرض المتاح (AVAILABLE) وتعتبر محجوزة رسمياً (RESERVED) لصالح الطرف الحاجز المذكور أعلاه، ويمتنع على المالك أو الوسيط تسويقها أو تلقي أي عروض أخرى عليها خلال سريان مدة الحجز.</li>
            <li><strong>احتساب العربون:</strong> يُعد مبلغ العربون البالغ <strong>({dep_amount:,.2f} ر.س)</strong> جزءاً لا يتجزأ من الثمن الإجمالي المتفق عليه، ويُحسم تلقائياً من إجمالي القيمة عند التعاقد أو الإفراغ العقاري النهائي.</li>
            <li><strong>مهلة الإنجاز والتعاقد:</strong> {terms_completion_text} بتاريخ <strong>{expiry_date}</strong>.</li>
            <li><strong>التنظيم النظامي للعربون:</strong> يخضع هذا السند لأحكام نظام الوساطة العقارية ولائحته التنفيذية الصادرة عن الهيئة العامة للعقار؛ وفي حال نكول المشتري أو المستأجر عن إتمام الصفقة دون مبرر نظامي يسقط حقه في استرداد العربون وفق الأنظمة المرعية، وفي حال رجوع البائع يلتزم برد مثل العربون.</li>
        </ol>
    </div>

    <div class="notice-box">
        <strong>إشعار فوري:</strong> تم قفل وتثبيت حالة الوحدة العقارية في المنظومة لمنع التعارض لضمان سلامة الإجراءات التعاقدية حتى إتمام التوثيق الرسمي.
    </div>

    <div class="signatures-area">
        <div class="signature-box">
            <div class="signature-role">{buyer_role_title}</div>
            <div class="signature-space">{customer_name}</div>
            <div style="font-size:0.75em; color:#64748b;">توقيع دفع العربون وتثبيت الحجز</div>
        </div>
        <div class="signature-box">
            <div class="signature-role">ختم وتوثيق الوسيط العقاري (فال)</div>
            <div class="signature-stamp">سند معتمد</div>
            <div style="font-size:0.75em; color:#64748b; margin-top:4px;">RECRM Operations & Trust</div>
        </div>
        <div class="signature-box">
            <div class="signature-role">{owner_role_title}</div>
            <div class="signature-space">{owner_name}</div>
            <div style="font-size:0.75em; color:#64748b;">استلام العربون والتزام الحجز</div>
        </div>
    </div>
    """
    return content


OFFICIAL_SAUDI_DOCUMENT_TYPES: Dict[str, Dict[str, Any]] = {
    # 1. Sales & Real Estate Brokerage (البيع والوساطة العقارية)
    "BROKERAGE_MARKETING_CONTRACT": {
        "name": "عقد وساطة وتسويق عقاري معتمد — رخصة فال (REGA Brokerage & Marketing Agreement)",
        "expiry_required": True,
    },
    "SALE_CONTRACT": {
        "name": "عقد بيع وتمليك عقاري رسمي موثق (Official Real Estate Sale & Conveyance Contract)",
        "expiry_required": False,
    },
    "RESERVATION": {
        "name": "سند حجز وحدة عقارية واتفاقية إيداع العربون — المادة 15 (Earnest Deposit & Reservation Certificate)",
        "expiry_required": False,
    },
    "COMMERCIAL_OFFER": {
        "name": "خطاب العرض المالي والتجاري الرسمي لشراء أو استئجار عقار (Official Commercial Offer Letter)",
        "expiry_required": False,
    },
    "COUNTER_OFFER_LETTER": {
        "name": "خطاب العرض المالي المقابل ومحضر التفاوض السعري (Counter-Offer & Price Negotiation Notice)",
        "expiry_required": False,
    },
    "OFFER_DECISION": {
        "name": "إشعار القرار الرسمي باعتماد أو رفض العرض المالي (Official Offer Decision Notice)",
        "expiry_required": False,
    },
    "TITLE_DEED": {
        "name": "صك الملكية العقارية الإلكتروني المحدث (Electronic Real Estate Title Deed)",
        "expiry_required": False,
    },
    "TITLE_DEED_AUDIT": {
        "name": "تقرير التدقيق القانوني لصك الملكية والسجل العقاري — واثق (Title Deed Legal Audit Report)",
        "expiry_required": False,
    },
    "REAL_ESTATE_REGISTRY_DEED": {
        "name": "وثيقة التسجيل العيني للعقار — السجل العقاري RER (Real Estate Registry Deed)",
        "expiry_required": False,
    },
    "SHARIA_POWER_OF_ATTORNEY": {
        "name": "الوكالة الشرعية الموثقة والتمثيل النظامي — ناجز / كتابة العدل (Notarized Sharia Power of Attorney)",
        "expiry_required": True,
    },
    "BUILDING_PERMIT": {
        "name": "رخصة البناء المعتمدة — منصة بلدي (Municipal Building Permit)",
        "expiry_required": True,
    },
    "OCCUPANCY_CERTIFICATE": {
        "name": "شهادة الإشغال وإتمام البناء — منصة بلدي (Occupancy & Building Completion Certificate)",
        "expiry_required": False,
    },
    "ARCHITECTURAL_PLANS": {
        "name": "المخططات المعمارية والإنشائية المعتمدة (Approved Architectural & Structural Plans)",
        "expiry_required": False,
    },
    "MEP_PLANS": {
        "name": "المخططات الكهربائية والميكانيكية والسباكة MEP (Mechanical, Electrical & Plumbing Plans)",
        "expiry_required": False,
    },
    "UNIT_SUBDIVISION_DOC": {
        "name": "وثيقة فرز وتقسيم الوحدات العقارية — محضر الفرز (Unit Subdivision & Farz Document)",
        "expiry_required": False,
    },
    "SITE_SURVEY_SKETCH": {
        "name": "الكروكي التنظيمي والرفع المساحي المعتمد (Cadastral Survey Sketch / Krooki)",
        "expiry_required": False,
    },
    "INSURANCE_POLICY": {
        "name": "وثيقة التأمين العقاري وتأمين العيوب الخفية (Property & Latent Defects Insurance Policy)",
        "expiry_required": True,
    },
    "SERVICE_MAINTENANCE_CONTRACT": {
        "name": "عقد خدمات الصيانة والتشغيل والمرافق (Facility Service & Maintenance Contract)",
        "expiry_required": True,
    },
    "ENCUMBRANCE_LIEN_CERT": {
        "name": "مستندات الرهن والقيود والحقوق العقارية والإفصاح (Mortgage, Liens & Encumbrance Certificate)",
        "expiry_required": False,
    },
    "DEFECTS_DISCLOSURE": {
        "name": "إقرار الإفصاح النظامي عن حالة العقار والعيوب الخفية (Statutory Property Defects Disclosure)",
        "expiry_required": False,
    },
    "MORTGAGE_PREAPPROVAL": {
        "name": "خطاب التأهيل والترشيح المبدئي للتمويل العقاري البنكي (Mortgage Pre-Approval Certificate)",
        "expiry_required": True,
    },
    "HANDOVER_PROTOCOL": {
        "name": "محضر الفحص والاستلام والتسليم النهائي للعقار ونقل الخدمات (Final Property Handover Protocol)",
        "expiry_required": False,
    },
    # 2. Leasing & Ejar Network (الإيجار السكني والتجاري — شبكة إيجار)
    "LEASE": {
        "name": "عقد الإيجار السكني الموحد الموثق — سند تنفيذي شبكة إيجار (Unified Residential Lease Contract)",
        "expiry_required": False,
    },
    "COMMERCIAL_LEASE": {
        "name": "عقد الإيجار التجاري الموحد الموثق — سند تنفيذي شبكة إيجار (Unified Commercial Lease Contract)",
        "expiry_required": True,
    },
    "SECURITY_DEPOSIT_SETTLEMENT": {
        "name": "محضر فحص الإخلاء وتصفية مبلغ الضمان التأميني — المادة 14 (Security Deposit Settlement Protocol)",
        "expiry_required": False,
    },
    # 3. Real Estate Investment (الاستثمار العقاري)
    "INVESTMENT_MASTER_AGREEMENT": {
        "name": "عقد الاستثمار والتشغيل العقاري طويل الأجل — Master Lease / BOT (Long-Term Investment Agreement)",
        "expiry_required": True,
    },
    "INVESTMENT_COMPARATIVE_REPORT": {
        "name": "دراسة الجدوى الاستثمارية والمقارنة متعددة الأصول العقارية (Comparative Investment Feasibility Study)",
        "expiry_required": False,
    },
    "INVEST_COMPARATIVE_REPORT": {
        "name": "دراسة المقارنة المالية وتحليل العوائد الاستثمارية للأصول (Comparative Yield Analysis Report)",
        "expiry_required": False,
    },
    "DUE_DILIGENCE_REPORT": {
        "name": "تقرير الفحص الفني والهندسي والمالي النافي للجهالة (Technical & Financial Due Diligence Report)",
        "expiry_required": False,
    },
    "BASELINE_FINANCIAL_SHEET": {
        "name": "صحيفة خط الأساس المالي ومؤشرات العائد التشغيلي NOI & Cap Rate (Baseline Financial Performance Sheet)",
        "expiry_required": False,
    },
    "TAQEEM_VALUATION": {
        "name": "تقرير التقييم العقاري المعتمد وفق معايير تقييم (Taqeem Accredited Valuation Report)",
        "expiry_required": True,
    },
    "SOIL_ENVIRONMENTAL_REPORT": {
        "name": "تقرير فحص التربة والسلامة الإنشائية والبيئية وفق كود البناء السعودي (SBC Soil & Structural Report)",
        "expiry_required": False,
    },
    # 4. Property & Facility Management (إدارة الأملاك والمرافق والصيانة)
    "MANAGEMENT_CONTRACT": {
        "name": "عقد إدارة وتشغيل الأملاك العقارية الشامل (Comprehensive Property Management Agreement)",
        "expiry_required": True,
    },
    "OWNER_STATEMENT": {
        "name": "كشف حساب المالك الدوري ومطابقة وتوزيع صافي العوائد (Periodic Owner Yield & Account Statement)",
        "expiry_required": False,
    },
    "MAINTENANCE_WORK_ORDER": {
        "name": "عقد وأمر عمل صيانة وتشغيل عقاري لمقاول معتمد (Contractor Maintenance Work Order Agreement)",
        "expiry_required": False,
    },
    # 5. Real Estate Advertising & Marketing Contracting Systems (أنظمة التعاقد على الدعاية والإعلان والتسويق)
    "ADVERTISING_MEDIA_CONTRACT": {
        "name": "عقد تقديم خدمات الدعاية والإعلان والتسويق العقاري المرخص (Real Estate Advertising & Media Contract)",
        "expiry_required": True,
    },
    "REGA_AD_AUTHORIZATION": {
        "name": "تفويض وتصريح نشر إعلان عقاري مرخص وفق ضوابط الهيئة العامة للعقار (REGA Real Estate Ad Authorization)",
        "expiry_required": True,
    },
    "CAMPAIGN_EXECUTION_ORDER": {
        "name": "أمر تشغيل واعتماد حملة إعلانية وتسويقية وميزانيتها (Marketing Campaign Execution & Budget Order)",
        "expiry_required": False,
    },
    # 6. Finance, ZATCA Taxes, Commissions & KYC (المالية والضرائب والعمولات والثبوتيات)
    "INVOICE": {
        "name": "فاتورة ضريبية إلكترونية معتمدة متوافقة مع هيئة الزكاة والضريبة والجمارك (ZATCA Electronic Tax Invoice)",
        "expiry_required": False,
    },
    "TAX_ZAKAT_CLEARANCE": {
        "name": "إشعار سداد ضريبة التصرفات العقارية RETT 5% والمخالصة الضريبية (RETT & ZATCA Tax Clearance)",
        "expiry_required": True,
    },
    "PAYMENT_RECEIPT": {
        "name": "سند قبض مالي رسمي معتمد (Official Financial Payment Receipt Voucher)",
        "expiry_required": False,
    },
    "COMMISSION_SETTLEMENT": {
        "name": "سند تسوية واعتماد وصرف عمولة الوساطة العقارية — المادة 19 (Brokerage Commission Settlement Voucher)",
        "expiry_required": False,
    },
    "NATIONAL_ID": {
        "name": "وثيقة الهوية الوطنية أو هوية مقيم أو السجل التجاري للعميل (Verified Identity / CR Document)",
        "expiry_required": True,
    },
    "PASSPORT": {
        "name": "وثيقة جواز السفر الرسمي ساري المفعول (Valid Official Passport Document)",
        "expiry_required": True,
    },
    "PROPERTY_PHOTO": {
        "name": "المخطط الهندسي والتوثيق المصور المعتمد للعقار (Approved Architectural Plan & Property Media)",
        "expiry_required": False,
    },
    "COMMERCIAL_REGISTER": {
        "name": "شهادة السجل التجاري والرقم الوطني الموحد للمنشأة (Commercial Registration Certificate)",
        "expiry_required": False,
    },
    "FAL_LICENSE": {
        "name": "رخصة فال العقارية للوساطة والتسويق وإدارة الأملاك — الهيئة العامة للعقار (REGA Fal License)",
        "expiry_required": True,
    },
    "MUNICIPAL_LICENSE": {
        "name": "رخصة البلدية لممارسة النشاط التجاري — منصة بلدي (Municipal Commercial License)",
        "expiry_required": True,
    },
    "CIVIL_DEFENSE_LICENSE": {
        "name": "شهادة السلامة والوقاية من الحريق — الدفاع المدني (Civil Defense Safety Certificate)",
        "expiry_required": True,
    },
    "MINISTRY_OF_HEALTH_LICENSE": {
        "name": "ترخيص مزاولة نشاط صحي / عيادة طبية — وزارة الصحة (Ministry of Health Facility License)",
        "expiry_required": True,
    },
    "COMMERCIAL_ACTIVITIES": {
        "name": "شهادة وبيان أنشطة السجل التجاري المرخصة (Licensed Commercial Activities Statement)",
        "expiry_required": False,
    },
}


async def ensure_official_saudi_document_types(conn: Any) -> int:
    """Idempotently synchronizes all official Saudi contract & document titles in `document_types`."""
    existing_rows = await conn.fetch("SELECT document_type_id, code FROM document_types")
    existing_map = {r["code"].upper(): r["document_type_id"] for r in existing_rows if r.get("code")}
    nums = [
        int(r["document_type_id"].split("-")[1])
        for r in existing_rows
        if r.get("document_type_id") and "-" in r["document_type_id"] and r["document_type_id"].split("-")[1].isdigit()
    ]
    next_num = (max(nums) + 1) if nums else 28
    upserted = 0
    for code, spec in OFFICIAL_SAUDI_DOCUMENT_TYPES.items():
        if code in existing_map:
            await conn.execute(
                "UPDATE document_types SET name = $1, expiry_required = $2 WHERE code = $3",
                spec["name"],
                bool(spec["expiry_required"]),
                code,
            )
        else:
            new_id = f"document_type-{next_num}"
            next_num += 1
            await conn.execute(
                "INSERT INTO document_types (document_type_id, code, name, expiry_required) VALUES ($1, $2, $3, $4)",
                new_id,
                code,
                spec["name"],
                bool(spec["expiry_required"]),
            )
        upserted += 1
    return upserted


def render_brokerage_marketing_contract(doc: Dict[str, Any], meta: Dict[str, Any]) -> str:
    """Renders Official REGA Fal Brokerage & Marketing Mandate Contract with full Saudi compliance (multi-owners, POA, deeds, and statutory disclosures)."""
    contract_no = meta.get("contract_number") or doc.get("contract_number") or f"BRK-{doc.get('document_id', '001')}"
    owner_name = meta.get("owner_name") or meta.get("customer_name") or doc.get("customer_name") or "مالك العقار / المفوض النظامي"
    prop_name = meta.get("property_name") or f"الوحدة العقارية {meta.get('unit_number') or doc.get('unit_number') or '--'}"
    prop_desc = meta.get("property_description") or f"{prop_name} — {meta.get('city_name') or ''} {meta.get('district_name') or ''} {('• مساحة ' + str(meta.get('area_sqm')) + ' م²') if meta.get('area_sqm') else ''}".strip()
    deed_no = meta.get("deed_number") or meta.get("title_deed_number") or "غير مدخل (يرجى التحقق من السجل)"
    deed_date = str(meta.get("deed_date") or doc.get("issued_at") or "--")[:10]
    target_price = float(meta.get("asking_price") or meta.get("offer_amount") or meta.get("contract_amount") or 0.0)
    exclusivity = meta.get("exclusivity_type") or "تفويض تسويق ووساطة غير حصري (محدد المدة)"
    comm_rate = min(2.5, float(meta.get("commission_rate") or 2.5))
    comm_val = target_price * (comm_rate / 100.0)
    comm_vat = comm_val * 0.15
    start_dt = str(meta.get("start_date") or doc.get("issued_at") or date.today())[:10]
    end_dt = str(meta.get("end_date") or doc.get("expires_at") or "90 يوماً من تاريخ التوقيع")[:25]

    owners_list = meta.get("owners_list") or []
    deeds_list = meta.get("deeds_list") or []
    rep_name = meta.get("representative_name") or meta.get("authorized_person_name") or ""
    poa_no = meta.get("poa_number") or ""
    poa_date = str(meta.get("poa_date") or "")[:10]
    poa_scope = meta.get("poa_scope") or ""

    disputes_txt = meta.get("disputes_disclosure") or "لا توجد نزاعات قضائية أو حقوقية قائمة حسب إفادة المالك"
    mort_parts = [p for p in [meta.get("mortgage_holder"), meta.get("encumbrance_details")] if p]
    mortgages_txt = " — ".join(mort_parts) if mort_parts else "العقار حر وخالٍ من الرهون والحجوزات النظامية"
    rights_txt = meta.get("easements_rights") or "لا توجد حقوق ارتفاق أو انتفاع غير ظاهرة"
    services_txt = meta.get("utilities_services_status") or "الخدمات الأساسية متصلة وجاهزة (كهرباء / مياه / صرف صحي)"
    material_txt = meta.get("material_facts_disclosure") or "لا توجد معلومات جوهرية مؤثرة في قيمة العقار بخلاف الموضح"

    owners_block_html = ""
    if isinstance(owners_list, list) and len(owners_list) > 0:
        o_rows = "".join([
            f"""<tr>
                <td>#{i + 1}</td>
                <td><strong>{o.get('customer_name') or o.get('customer_id', '--')}</strong></td>
                <td>{o.get('role_label') or o.get('role_type') or 'مالك'}</td>
                <td>{float(o.get('ownership_share_percent') or 0):g}%</td>
                <td>{('وكالة رقم: ' + str(o.get('poa_number')) + (' (' + str(o.get('poa_date'))[:10] + ')' if o.get('poa_date') else '')) if o.get('poa_number') else (o.get('poa_scope') or '--')}</td>
            </tr>"""
            for i, o in enumerate(owners_list)
        ])
        owners_block_html = f"""
        <div class="section-title">بيان الملاك الشركاء والممثلين النظاميين / الوكلاء الشرعيين</div>
        <table class="data-table">
            <thead><tr><th>#</th><th>الاسم / المنشأة</th><th>الصفة النظامية</th><th>نسبة التملك</th><th>بيانات الوكالة والتمثيل</th></tr></thead>
            <tbody>{o_rows}</tbody>
        </table>
        """

    deeds_block_html = ""
    if isinstance(deeds_list, list) and len(deeds_list) > 0:
        d_rows = "".join([
            f"""<tr>
                <td>#{i + 1}</td>
                <td style="font-family:monospace; font-weight:700;">{d.get('deed_number', '--')}</td>
                <td>{d.get('deed_type') or 'صك إلكتروني'}</td>
                <td>{str(d.get('deed_date') or '--')[:10]}</td>
                <td>{float(d.get('area_sqm') or 0):,.2f} م²</td>
                <td>{d.get('encumbrance_status') or 'CLEAR'}</td>
            </tr>"""
            for i, d in enumerate(deeds_list)
        ])
        deeds_block_html = f"""
        <div class="section-title">بيان صكوك الملكية / وثائق السجل العقاري المشمولة بالعقد ({len(deeds_list)})</div>
        <table class="data-table">
            <thead><tr><th>#</th><th>رقم الصك / السجل</th><th>نوع الوثيقة</th><th>تاريخ الصك</th><th>المساحة</th><th>حالة القيود والرهون</th></tr></thead>
            <tbody>{d_rows}</tbody>
        </table>
        """

    poa_html = ""
    if rep_name or poa_no:
        poa_html = f"""
        <div class="info-item" style="grid-column:1/-1; background:#fffbeb; border:1px solid #fde68a; padding:8px 12px; border-radius:6px;">
            <span class="info-label" style="color:#92400e;">بيانات الممثل النظامي / الوكالة الشرعية:</span>
            <span class="info-val">المفوض/الوكيل: <strong>{rep_name or '--'}</strong> • رقم الوكالة: <strong style="font-family:monospace;">{poa_no or '--'}</strong> • التاريخ: <strong>{poa_date or '--'}</strong> {('• النطاق: ' + poa_scope) if poa_scope else ''}</span>
        </div>
        """

    return f"""
    <div class="doc-title-block">
        <div style="display:inline-block; background:#eff6ff; color:#1d4ed8; border:1px solid #bfdbfe; font-weight:800; font-size:0.82em; padding:3px 12px; border-radius:20px; margin-bottom:6px;">
            متوافق مع نظام الوساطة العقارية (م/130) ولائحته التنفيذية — الهيئة العامة للعقار
        </div>
        <h3>عقد وساطة وتسويق عقاري معتمد (رخصة فال)</h3>
        <div class="doc-subtitle">Official REGA Fal-Licensed Real Estate Brokerage & Marketing Mandate • {contract_no}</div>
    </div>

    <div class="info-grid">
        <div class="info-item"><span class="info-label">رقم عقد الوساطة الموحد:</span><span class="info-val" style="font-family:monospace; font-weight:800; color:#1e3a8a;">{contract_no}</span></div>
        <div class="info-item"><span class="info-label">نطاق ونوع التفويض:</span><span class="info-val">{exclusivity}</span></div>
        <div class="info-item"><span class="info-label">الطرف الأول (المالك / الملاك):</span><span class="info-val" style="font-weight:700;">{owner_name}</span></div>
        <div class="info-item"><span class="info-label">الطرف الثاني (الوسيط المرخص):</span><span class="info-val" style="font-weight:700;">مكتب معاذ خضر النمري للخدمات العقارية (فال: 1200050420)</span></div>
        {poa_html}
        <div class="info-item" style="grid-column:1/-1;"><span class="info-label">وصف العقار محل الوساطة:</span><span class="info-val">{prop_desc}</span></div>
        <div class="info-item"><span class="info-label">رقم الصك / السجل العقاري وتاريخه:</span><span class="info-val" style="font-family:monospace;">{deed_no} (بتاريخ: {deed_date})</span></div>
        <div class="info-item"><span class="info-label">سريان عقد الوساطة ومدته:</span><span class="info-val">من {start_dt} إلى {end_dt}</span></div>
        <div class="info-item" style="grid-column:1/-1;"><span class="info-label">السعر التوجيهي المستهدف:</span><span class="info-val" style="font-weight:800; color:#0284c7;">{target_price:,.2f} ريال سعودي</span></div>
    </div>

    {owners_block_html}
    {deeds_block_html}

    <div class="section-title">أولاً: الإفصاح الإلزامي عن حالة العقار والحقوق والخدمات (اللائحة التنفيذية لنظام الوساطة)</div>
    <table class="data-table">
        <thead>
            <tr><th style="width:32%;">بند الإفصاح النظامي</th><th>البيان المعتمد من المالك / السجلات</th></tr>
        </thead>
        <tbody>
            <tr><td><strong>النزاعات القضائية أو الحقوقية</strong></td><td>{disputes_txt}</td></tr>
            <tr><td><strong>الرهون والحجوزات والقيود</strong></td><td>{mortgages_txt}</td></tr>
            <tr><td><strong>الحقوق والارتفاقات والالتزامات</strong></td><td>{rights_txt}</td></tr>
            <tr><td><strong>حالة الخدمات والمرافق والعدادات</strong></td><td>{services_txt}</td></tr>
            <tr><td><strong>المعلومات الجوهرية المؤثرة في قيمة العقار</strong></td><td>{material_txt}</td></tr>
        </tbody>
    </table>

    <div class="section-title">ثانياً: جدول أتعاب وسعي الوساطة العقارية المقررة نظاماً (المادة 19)</div>
    <table class="data-table">
        <thead>
            <tr>
                <th>بيان الأتعاب والضرائب النظامية</th>
                <th>النسبة النظامية</th>
                <th>القيمة التقديرية (ريال سعودي)</th>
                <th>المرجع النظامي</th>
            </tr>
        </thead>
        <tbody>
            <tr>
                <td><strong>عمولة السعي والوساطة العقارية الأساسية</strong></td>
                <td>{comm_rate:.2f}% (بحد أقصى 2.5%)</td>
                <td style="font-weight:700;">{comm_val:,.2f} ر.س</td>
                <td>المادة (19) من نظام الوساطة العقارية</td>
            </tr>
            <tr>
                <td>ضريبة القيمة المضافة على أتعاب الوساطة (VAT)</td>
                <td>15.00%</td>
                <td>{comm_vat:,.2f} ر.س</td>
                <td>نظام ضريبة القيمة المضافة — ZATCA</td>
            </tr>
            <tr style="background:#f0fdf4; font-weight:800; color:#166534;">
                <td colspan="2">إجمالي السعي المستحق عند إتمام الصفقة (شاملاً الضريبة)</td>
                <td>{(comm_val + comm_vat):,.2f} ر.س</td>
                <td>فاتورة ضريبية إلكترونية معتمدة</td>
            </tr>
        </tbody>
    </table>

    <div class="section-title">ثالثاً: الشروط والأحكام العامة النظامية لعقد الوساطة والتسويق العقاري</div>
    <div style="font-size:0.86em; color:#334155; line-height:1.8; background:#f8fafc; border:1px solid #e2e8f0; border-radius:6px; padding:14px;">
        <ol style="margin:0; padding-right:20px;">
            <li><strong>التحقق من الصك والصفة النظامية:</strong> يقر الطرف الثاني بالتحقق من صحة صكوك الملكية الإلكترونية وهوية الملاك أو وكلائهم الشرعيين عبر الخدمات الإلكترونية المعتمدة (واثق / ناجز) قبل مباشرة أي أعمال تسويقية طبقاً للمادة (10) من نظام الوساطة العقارية.</li>
            <li><strong>مدة العقد وتحديده الزمني:</strong> طبقاً للمادة (9) من نظام الوساطة العقارية، يكون عقد الوساطة مكتوباً ومحدد المدة وجوباً، وينتهي بانتهاء مدته المحددة أعلاه ما لم يُجدد باتفاق موثق بين الطرفين.</li>
            <li><strong>ضوابط الإعلانات العقارية:</strong> يلتزم الوسيط بإصدار ترخيص الإعلان العقاري من منصة الهيئة العامة للعقار وإبراز رقم رخصة (فال) ورقم ترخيص الإعلان وتحري الدقة والشفافية التامة في عرض مساحة العقار ومواصفاته وسعره.</li>
            <li><strong>استلام الأموال والعربون:</strong> يلتزم الوسيط بأحكام المادتين (13) و(15) من النظام بشأن عدم استلام أي مبالغ نيابة عن الأطراف إلا بالوسائل المصرفية الموثقة والمحددة نظاماً وبسقف عربون لا يتجاوز (5%).</li>
            <li><strong>واجب الأمانة والإفصاح وعدم تعارض المصالح:</strong> يلتزم الوسيط ببذل العناية المهنية اللازمة، وإطلاع الطرف الأول على جميع العروض الجادة المستلمة دون محاباة أو تعارض مصالح، والالتزام بالإفصاح الكامل عن المعلومات المؤثرة في العقار.</li>
        </ol>
    </div>

    <div class="signatures-area">
        <div class="signature-box">
            <div class="signature-role">الطرف الأول (المالك / المفوض النظامي)</div>
            <div class="signature-space">{rep_name or owner_name}</div>
            <div style="font-size:0.75em; color:#64748b;">الموافقة والتفويض والإفصاح</div>
        </div>
        <div class="signature-box">
            <div class="signature-role">ختم المنشأة العقارية المرخصة</div>
            <div class="signature-stamp">عقد وساطة فال</div>
            <div style="font-size:0.75em; color:#64748b; margin-top:4px;">ترخيص فال: 1200050420</div>
        </div>
        <div class="signature-box">
            <div class="signature-role">الطرف الثاني (مدير الوساطة والتسويق)</div>
            <div class="signature-space">مكتب معاذ خضر النمري للخدمات العقارية</div>
            <div style="font-size:0.75em; color:#64748b;">س.ت: 7038078296</div>
        </div>
    </div>
    """


def render_property_management_contract(doc: Dict[str, Any], meta: Dict[str, Any]) -> str:
    """Renders Comprehensive Property & Facility Management Agreement supporting PERCENT or FIXED annual fee."""
    pmc_no = meta.get("pmc_contract_number") or meta.get("contract_number") or doc.get("contract_number") or f"PMC-{doc.get('document_id', '001')}"
    owner_name = meta.get("owner_name") or meta.get("customer_name") or doc.get("customer_name") or "مالك العقار / المحفظة العقارية"
    fee_type = str(meta.get("fee_type") or "PERCENT").upper()
    fee_rate = float(meta.get("fee_rate") if meta.get("fee_rate") is not None else 7.5)
    start_dt = str(meta.get("start_date") or doc.get("issued_at") or date.today())[:10]
    end_dt = str(meta.get("end_date") or doc.get("expires_at") or "سنة ميلادية قابلة للتجديد")[:25]
    managed_projects = meta.get("managed_projects") or []
    managed_buildings = meta.get("managed_buildings") or []
    managed_units = meta.get("managed_units") or []
    billing_cycle_map = {"MONTHLY": "شهرياً", "QUARTERLY": "ربع سنوي", "SEMI_ANNUAL": "نصف سنوي", "ANNUAL": "سنوياً"}
    billing_cycle_lbl = billing_cycle_map.get(str(meta.get("billing_cycle") or "ANNUAL").upper(), "سنوياً")
    auto_inc_lbl = "نعم (يُضمّ أي مبنى أو وحدة تُضاف مستقبلاً تلقائياً)" if meta.get("auto_include_future_units", True) else "مقتصر على الأصول المحددة حالياً"
    default_scope_parts = []
    if managed_projects:
        default_scope_parts.append(f"({len(managed_projects)}) مشاريع عقارية")
    if managed_buildings:
        default_scope_parts.append(f"({len(managed_buildings)}) مباني/عمائر")
    if managed_units:
        default_scope_parts.append(f"({len(managed_units)}) وحدات عقارية")
    prop_scope = meta.get("property_name") or meta.get("building_name") or (
        "محفظة عقارية تشمل: " + " و ".join(default_scope_parts) if default_scope_parts else f"العقار / الوحدة رقم ({meta.get('unit_number') or doc.get('unit_number') or 'عمارة استثمارية متكاملة'})"
    )

    if fee_type == "FIXED":
        fee_display = f"مبلغ مقطوع ({billing_cycle_lbl}) يعادل ({fee_rate:,.2f} ريال سعودي/سنة) + ضريبة القيمة المضافة 15%"
        fee_clause_detail = f"اتفق الطرفان على أن يستحق الطرف الثاني (مدير الأملاك) أتعاب إدارة وتشغيل وصيانة إشرافية بمبلغ سنوي مقطوع وثابت قدره ({fee_rate:,.2f} ر.س) مضافاً إليه ضريبة القيمة المضافة (15% = {fee_rate * 0.15:,.2f} ر.س)، وتتم التسوية بشكل ({billing_cycle_lbl}) أو بموجب فاتورة ضريبية معتمدة."
    else:
        fee_display = f"نسبة ({fee_rate:g}%) من إجمالي الإيجارات الفعلية المحصلة + ضريبة القيمة المضافة 15% (دورية التسوية: {billing_cycle_lbl})"
        fee_clause_detail = f"اتفق الطرفان على أن يستحق الطرف الثاني (مدير الأملاك) أتعاب إدارة وتشغيل بنسبة ({fee_rate:g}%) من إجمالي المبالغ الإيجارية المحصلة فعلياً مضافاً إليها ضريبة القيمة المضافة (15%) بموجب فاتورة ضريبية إلكترونية رسمية، وتصدر كشوف التسوية ({billing_cycle_lbl})."

    projects_table_html = ""
    if isinstance(managed_projects, list) and len(managed_projects) > 0:
        p_rows = "".join([
            f"""
            <tr>
                <td>#{idx + 1}</td>
                <td><strong>{p.get('name_ar') or p.get('name_en') or p.get('project_id', '--')}</strong></td>
                <td>{p.get('project_type') or 'عقاري'}</td>
                <td>{p.get('buildings_count', 0)} مباني / {p.get('units_count', 0)} وحدات مسجلة</td>
                <td>{float(p.get('total_built_up_area_sqm') or p.get('total_land_area_sqm') or 0.0):,.0f} م²</td>
            </tr>
            """
            for idx, p in enumerate(managed_projects)
        ])
        projects_table_html = f"""
        <div class="section-title">المشاريع العقارية المشمولة بنطاق الإدارة ({len(managed_projects)} مشاريع)</div>
        <table class="data-table">
            <thead>
                <tr>
                    <th>#</th>
                    <th>اسم المشروع</th>
                    <th>التصنيف</th>
                    <th>المباني والوحدات التابعة</th>
                    <th>إجمالي المساحة</th>
                </tr>
            </thead>
            <tbody>{p_rows}</tbody>
        </table>
        """

    buildings_table_html = ""
    if isinstance(managed_buildings, list) and len(managed_buildings) > 0:
        b_rows = "".join([
            f"""
            <tr>
                <td>#{idx + 1}</td>
                <td><strong>{b.get('name') or b.get('building_id', '--')}</strong></td>
                <td>{b.get('building_type') or 'عمارة سكنية/تجارية'} ({b.get('floors_count', 0)} أدوار)</td>
                <td>{b.get('units_count', 0)} وحدة مسجلة</td>
                <td>{float(b.get('expected_annual_rent_sar') or 0.0):,.2f} ر.س</td>
            </tr>
            """
            for idx, b in enumerate(managed_buildings)
        ])
        buildings_table_html = f"""
        <div class="section-title">المباني والعمائر المشمولة بنطاق الإدارة ({len(managed_buildings)} مباني)</div>
        <table class="data-table">
            <thead>
                <tr>
                    <th>#</th>
                    <th>اسم المبنى / العمارة</th>
                    <th>النوع وعدد الأدوار</th>
                    <th>الوحدات المسجلة</th>
                    <th>الإيجار السنوي المتوقع للمبنى</th>
                </tr>
            </thead>
            <tbody>{b_rows}</tbody>
        </table>
        """

    units_table_html = ""
    if isinstance(managed_units, list) and len(managed_units) > 0:
        u_rows = "".join([
            f"""
            <tr>
                <td>#{idx + 1}</td>
                <td><strong>وحدة {u.get('unit_number', u.get('unit_id', '--'))}</strong></td>
                <td>{u.get('building_name') or u.get('project_name') or 'وحدة مستقلة'}</td>
                <td>{u.get('status', 'AVAILABLE')}</td>
                <td>{float(u.get('rent_price') or 0.0):,.2f} ر.س</td>
            </tr>
            """
            for idx, u in enumerate(managed_units)
        ])
        units_table_html = f"""
        <div class="section-title">الوحدات والشقق العقارية المشمولة بعقد الإدارة ({len(managed_units)} وحدات)</div>
        <table class="data-table">
            <thead>
                <tr>
                    <th>#</th>
                    <th>رقم الوحدة / الشقة</th>
                    <th>المبنى / المشروع</th>
                    <th>الحالة التشغيلية</th>
                    <th>الإيجار السنوي المستهدف</th>
                </tr>
            </thead>
            <tbody>{u_rows}</tbody>
        </table>
        """

    hierarchy_tables_html = f"{projects_table_html}{buildings_table_html}{units_table_html}"
    if not hierarchy_tables_html:
        hierarchy_tables_html = """
        <div style="background:#fffbeb; border:1px dashed #f59e0b; padding:10px 14px; border-radius:6px; font-size:0.86em; color:#92400e; margin-bottom:12px;">
            ملاحظة: العقار/المبنى قيد التجهيز وإدراج الوحدات الفرعية، وسيتم شمول كافة الوحدات الجديدة فور إضافتها ضمن نطاق هذا العقد تلقائياً.
        </div>
        """

    return f"""
    <div class="doc-title-block">
        <div style="display:inline-block; background:#ecfdf5; color:#166534; border:1px solid #86efac; font-weight:800; font-size:0.82em; padding:3px 12px; border-radius:20px; margin-bottom:6px;">
            مرخص لإدارة الأملاك والمرافق العقارية — الهيئة العامة للعقار (رخصة فال: 1200050420)
        </div>
        <h3>عقد إدارة وتشغيل الأملاك العقارية الشامل</h3>
        <div class="doc-subtitle">Comprehensive Property & Facility Management Agreement • {pmc_no}</div>
    </div>

    <div class="info-grid">
        <div class="info-item"><span class="info-label">رقم عقد إدارة الأملاك:</span><span class="info-val" style="font-family:monospace; font-weight:800; color:#1e3a8a;">{pmc_no}</span></div>
        <div class="info-item"><span class="info-label">تاريخ السريان والمدة:</span><span class="info-val">من {start_dt} إلى {end_dt}</span></div>
        <div class="info-item"><span class="info-label">الطرف الأول (مالك العقار):</span><span class="info-val" style="font-weight:700;">{owner_name}</span></div>
        <div class="info-item"><span class="info-label">الطرف الثاني (مدير الأملاك):</span><span class="info-val" style="font-weight:700;">مكتب معاذ خضر النمري للخدمات العقارية (فال: 1200050420)</span></div>
        <div class="info-item" style="grid-column: 1 / -1;"><span class="info-label">نطاق الأصل العقاري المدار:</span><span class="info-val">{prop_scope}</span></div>
        <div class="info-item"><span class="info-label">دورية كشوف العوائد والفوترة:</span><span class="info-val">{billing_cycle_lbl}</span></div>
        <div class="info-item"><span class="info-label">اعتماد الإضافات المستقبلية:</span><span class="info-val">{auto_inc_lbl}</span></div>
        <div class="info-item" style="grid-column: 1 / -1; background:#f0fdf4; padding:8px 12px; border-radius:6px; border:1px solid #bbf7d0;"><span class="info-label" style="color:#166534; font-weight:700;">هيكل أتعاب الإدارة المتفق عليه:</span><span class="info-val" style="color:#15803d; font-weight:800;">{fee_display}</span></div>
    </div>

    {hierarchy_tables_html}

    <div class="section-title">نطاق خدمات إدارة الأملاك والتأجير والصيانة والتشغيل</div>
    <div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(240px, 1fr)); gap:10px; font-size:0.85em; margin-bottom:14px;">
        <div style="background:#f8fafc; border:1px solid #e2e8f0; border-radius:6px; padding:10px;">
            <strong style="color:#1e3a8a;">1. التسويق والتأجير وتوثيق إيجار:</strong><br>
            تسويق الوحدات الشاغرة، فحص الملاءة الائتمانية للمستأجرين، وإبرام وتجديد العقود الموحدة عبر شبكة (إيجار).
        </div>
        <div style="background:#f8fafc; border:1px solid #e2e8f0; border-radius:6px; padding:10px;">
            <strong style="color:#166534;">2. الفوترة والتحصيل وتوزيع العوائد:</strong><br>
            متابعة تحصيل الأقساط الإيجارية، إصدار سندات القبض، وتوريد صافي العوائد لحساب المالك البنكي مع كشف حساب دوري مفصل.
        </div>
        <div style="background:#f8fafc; border:1px solid #e2e8f0; border-radius:6px; padding:10px;">
            <strong style="color:#b45309;">3. إدارة الصيانة والمرافق والمقاولين:</strong><br>
            استقبال تذاكر الصيانة، التعاقد مع المقاولين المعتمدين، الإشراف على الصيانة الوقائية والطارئة، وفحص الوحدات عند التسليم والإخلاء.
        </div>
    </div>

    <div class="section-title">الشروط والأحكام العامة النظامية لعقد إدارة الأملاك</div>
    <div style="font-size:0.86em; color:#334155; line-height:1.8; background:#f8fafc; border:1px solid #e2e8f0; border-radius:6px; padding:14px;">
        <ol style="margin:0; padding-right:20px;">
            <li><strong>الترخيص النظامي (فال لإدارة الأملاك):</strong> يمارس الطرف الثاني مهام إدارة الأملاك بموجب ترخيص الهيئة العامة للعقار الساري وفق نظام الوساطة العقارية ولائحته التنفيذية.</li>
            <li><strong>استحقاق الأتعاب والضريبة:</strong> {fee_clause_detail}</li>
            <li><strong>صلاحية أوامر عمل الصيانة:</strong> يُفوض المالك مدير الأملاك باعتماد أعمال الصيانة التشغيلية والطارئة اللازمة لحفظ العقار وسلامة المستأجرين بسقف تفويض فوري قدره ({float(meta.get('maintenance_cap_sar') or 2500.0):,.0f} ر.س) للتذكرة الواحدة، وما زاد عن ذلك يُعتمد بموافقة المالك الخطية أو الإلكترونية.</li>
            <li><strong>حسابات المالك والتقارير الدورية:</strong> يلتزم مدير الأملاك بإصدار كشف حساب دوري مفصل يوضح إجمالي الإيجارات المحصلة، مصروفات الصيانة المعتمدة ومستنداتها، أتعاب الإدارة، وصافي المبلغ المحول لآيبان المالك المعتمد.</li>
            <li><strong>مدة العقد والإنهاء والتسوية:</strong> يسري هذا العقد للمدة الموضحة أعلاه، ويجوز لأي من الطرفين إشعار الطرف الآخر بعدم الرغبة في التجديد قبل (60) يوماً من تاريخ الانتهاء مع تصفية كافة المستحقات وتسليم ملفات العقود والمفاتيح بمحضر رسمي.</li>
        </ol>
    </div>

    <div class="signatures-area">
        <div class="signature-box">
            <div class="signature-role">الطرف الأول (مالك العقار / المحفظة)</div>
            <div class="signature-space">{owner_name}</div>
            <div style="font-size:0.75em; color:#64748b;">التوقيع والتفويض بإدارة الأملاك</div>
        </div>
        <div class="signature-box">
            <div class="signature-role">ختم إدارة الأملاك المرخصة (فال)</div>
            <div class="signature-stamp">إدارة أملاك معتمدة</div>
            <div style="font-size:0.75em; color:#64748b; margin-top:4px;">ترخيص فال: 1200050420</div>
        </div>
        <div class="signature-box">
            <div class="signature-role">الطرف الثاني (مدير الأملاك والتشغيل)</div>
            <div class="signature-space">مكتب معاذ خضر النمري للخدمات العقارية</div>
            <div style="font-size:0.75em; color:#64748b;">س.ت: 7038078296</div>
        </div>
    </div>
    """


def render_owner_statement_document(doc: Dict[str, Any], meta: Dict[str, Any]) -> str:
    """Renders Periodic Owner Account Statement & Net Yield Distribution Report (كشف حساب المالك وتوزيع العوائد)."""
    dist_ref = meta.get("distribution_id") or meta.get("statement_ref") or doc.get("document_id") or "DIST-001"
    owner_name = meta.get("owner_name") or meta.get("customer_name") or doc.get("customer_name") or "مالك العقار المستفيد"
    pmc_no = meta.get("pmc_contract_number") or meta.get("contract_number") or doc.get("contract_number") or "--"
    period_str = f"من {str(meta.get('period_start') or date.today().replace(day=1))[:10]} إلى {str(meta.get('period_end') or date.today())[:10]}"
    gross_rent = float(meta.get("gross_rent_collected") or meta.get("gross_annual_rent") or meta.get("rent_price") or 0.0)
    mgmt_fee = float(meta.get("management_fee_amount") if meta.get("management_fee_amount") is not None else round(gross_rent * 0.075, 2))
    mgmt_vat = float(meta.get("management_fee_vat_amount") if meta.get("management_fee_vat_amount") is not None else round(mgmt_fee * 0.15, 2))
    mgmt_total = round(mgmt_fee + mgmt_vat, 2)
    maint_exp = float(meta.get("maintenance_expenses_deducted") or 0.0)
    other_ded = float(meta.get("other_deductions") or 0.0)
    prior_deficit = float(meta.get("carried_forward_deficit") or 0.0)
    closing_deficit = float(meta.get("closing_deficit_balance") or 0.0)
    fee_inv_ref = meta.get("fee_invoice_id") or "--"
    net_yield = float(meta.get("net_yield_amount") if meta.get("net_yield_amount") is not None else max(0.0, gross_rent - mgmt_total - maint_exp - other_ded - prior_deficit))
    iban = meta.get("iban") or meta.get("bank_iban") or "SA0380000000608010167519"
    bank_name = meta.get("bank_name") or "مصرف الراجحي"
    pay_ref = meta.get("payment_reference") or "WT-SETTLED"
    status_ar = "محول ومسدد لحساب المالك" if str(meta.get("status", "PAID")).upper() == "PAID" else "معتمد وجاهز للتحويل"

    return f"""
    <div class="doc-title-block">
        <h3>كشف حساب المالك الدوري ومطابقة وتوزيع صافي العوائد</h3>
        <div class="doc-subtitle">Periodic Property Owner Account Statement & Net Yield Reconciliation • {dist_ref}</div>
    </div>

    <div class="kpi-row">
        <div class="kpi-box">
            <div class="kpi-txt">إجمالي الإيجارات المحصلة</div>
            <div class="kpi-num" style="color:#0284c7;">{gross_rent:,.2f} ر.س</div>
        </div>
        <div class="kpi-box">
            <div class="kpi-txt">أتعاب الإدارة + الضريبة 15%</div>
            <div class="kpi-num" style="color:#b45309;">-{mgmt_total:,.2f} ر.س</div>
        </div>
        <div class="kpi-box">
            <div class="kpi-txt">الصيانة والالتزامات والمرحل</div>
            <div class="kpi-num" style="color:#dc2626;">-{(maint_exp + other_ded + prior_deficit):,.2f} ر.س</div>
        </div>
        <div class="kpi-box">
            <div class="kpi-txt">صافي العائد المستحق للمالك</div>
            <div class="kpi-num" style="color:#16a34a;">{net_yield:,.2f} ر.س</div>
        </div>
    </div>

    <div class="info-grid">
        <div class="info-item"><span class="info-label">اسم المالك المستفيد:</span><span class="info-val" style="font-weight:700;">{owner_name}</span></div>
        <div class="info-item"><span class="info-label">عقد إدارة الأملاك المرتبط:</span><span class="info-val" style="font-family:monospace;">{pmc_no}</span></div>
        <div class="info-item"><span class="info-label">الفترة المحاسبية:</span><span class="info-val">{period_str}</span></div>
        <div class="info-item"><span class="info-label">حالة التسوية والتحويل:</span><span class="info-val" style="color:#15803d; font-weight:700;">{status_ar}</span></div>
        <div class="info-item"><span class="info-label">البنك والآيبان المعتمد للمالك:</span><span class="info-val" style="font-family:monospace;">{bank_name} — {iban}</span></div>
        <div class="info-item"><span class="info-label">مرجع الحوالة / فاتورة الأتعاب:</span><span class="info-val" style="font-family:monospace;">{pay_ref} • {fee_inv_ref}</span></div>
    </div>

    <table class="data-table" style="margin-top:16px;">
        <thead>
            <tr>
                <th>بند التسوية المحاسبية</th>
                <th>حركة القيد</th>
                <th>المبلغ (ريال سعودي)</th>
            </tr>
        </thead>
        <tbody>
            <tr><td>إجمالي التحصيلات الإيجارية المؤكدة خلال الفترة (غير المسواة مسبقاً)</td><td>دائن (+)</td><td style="font-weight:700; color:#15803d;">{gross_rent:,.2f} ر.س</td></tr>
            <tr><td>يُحسم: أتعاب إدارة وتشغيل الأملاك المستحقة بموجب العقد</td><td>مدين (-)</td><td style="color:#b45309;">-{mgmt_fee:,.2f} ر.س</td></tr>
            <tr><td>يُحسم: ضريبة القيمة المضافة على أتعاب الإدارة (15% VAT — فاتورة {fee_inv_ref})</td><td>مدين (-)</td><td style="color:#b45309;">-{mgmt_vat:,.2f} ر.س</td></tr>
            <tr><td>يُحسم: أوامر عمل الصيانة والإصلاحات المعتمدة على حساب المالك</td><td>مدين (-)</td><td style="color:#dc2626;">-{maint_exp:,.2f} ر.س</td></tr>
            <tr><td>يُحسم: تسويات أو رسوم خدمات مشتركة أخرى</td><td>مدين (-)</td><td>-{other_ded:,.2f} ر.س</td></tr>
            {f'<tr><td>يُحسم: رصيد عجز صيانة مرحّل من فترات سابقة</td><td>مدين (-)</td><td style="color:#dc2626;">-{prior_deficit:,.2f} ر.س</td></tr>' if prior_deficit > 0 else ''}
            <tr style="background:#ecfdf5; font-weight:800; color:#166534;">
                <td colspan="2">صافي العائد المستحق والمحول لحساب المالك (Net Distributable Yield)</td>
                <td style="font-size:1.1em;">{net_yield:,.2f} ر.س</td>
            </tr>
            {f'<tr style="background:#fef2f2; font-weight:800; color:#b91c1c;"><td colspan="2">رصيد مدين متبقٍ على المالك يُرحّل للفترة المحاسبية القادمة (Closing Deficit)</td><td>{closing_deficit:,.2f} ر.س</td></tr>' if closing_deficit > 0 else ''}
        </tbody>
    </table>

    <div class="notice-box" style="margin-top:16px;">
        <strong>إقرار المطابقة المحاسبية:</strong> تمت مطابقة كافة التحصيلات والمصروفات الموضحة أعلاه مع سندات القبض وفواتير المقاولين الضريبية المعتمدة في نظام إدارة الأملاك.
    </div>
    """


def render_maintenance_work_order_contract(doc: Dict[str, Any], meta: Dict[str, Any]) -> str:
    """Renders Official Contractor Maintenance & Facility Work Order Agreement (عقد وأمر عمل صيانة لمقاول معتمد)."""
    wo_id = meta.get("work_order_id") or doc.get("document_id") or "WO-001"
    ticket_id = meta.get("ticket_id") or "--"
    vendor_name = meta.get("vendor_name") or "المقاول / المؤسسة الفنية المعتمدة"
    vendor_tax = meta.get("vendor_tax_number") or "موثق بسجل الموردين"
    prop_name = meta.get("property_name") or f"الوحدة العقارية {meta.get('unit_number') or doc.get('unit_number') or '--'}"
    cost_bearer = "مالك العقار (صيانة أساسية/رأسمالية)" if str(meta.get("cost_bearer", "OWNER")).upper() == "OWNER" else "المستأجر (صيانة تشغيلية/استهلاكية)"
    approved_amt = float(meta.get("approved_amount") or meta.get("quoted_amount") or 0.0)
    vat_amt = float(meta.get("vat_amount") if meta.get("vat_amount") is not None else round(approved_amt * 0.15, 2))
    total_amt = float(meta.get("total_amount") if meta.get("total_amount") is not None else (approved_amt + vat_amt))
    issue_desc = meta.get("issue_description") or meta.get("notes") or doc.get("notes") or "تنفيذ أعمال الفحص والصيانة الفنية وإعادة التأهيل وفق المواصفات المعتمدة وكود البناء السعودي."

    return f"""
    <div class="doc-title-block">
        <h3>عقد وأمر عمل صيانة وتشغيل عقاري لمقاول معتمد</h3>
        <div class="doc-subtitle">Official Contractor Maintenance Work Order & Service Agreement • {wo_id}</div>
    </div>

    <div class="info-grid">
        <div class="info-item"><span class="info-label">رقم أمر العمل التعاقدي:</span><span class="info-val" style="font-family:monospace; font-weight:800;">{wo_id}</span></div>
        <div class="info-item"><span class="info-label">رقم تذكرة الصيانة المرتبطة:</span><span class="info-val" style="font-family:monospace;">{ticket_id}</span></div>
        <div class="info-item"><span class="info-label">جهة التكليف (مدير الأملاك):</span><span class="info-val">مكتب معاذ خضر النمري للخدمات العقارية</span></div>
        <div class="info-item"><span class="info-label">المقاول / المزود المنفذ:</span><span class="info-val" style="font-weight:700;">{vendor_name} (الرقم الضريبي: {vendor_tax})</span></div>
        <div class="info-item"><span class="info-label">موقع التنفيذ والوحدة:</span><span class="info-val">{prop_name}</span></div>
        <div class="info-item"><span class="info-label">الطرف المتحمل للتكلفة:</span><span class="info-val">{cost_bearer}</span></div>
    </div>

    <div class="section-title">نطاق الأعمال الفنية والتكلفة المالية المعتمدة</div>
    <div style="background:#f8fafc; border:1px solid #cbd5e1; border-radius:6px; padding:10px 14px; font-size:0.88em; margin-bottom:12px;">
        <strong>وصف الأعمال المطلوبة:</strong> {issue_desc}
    </div>
    <table class="data-table">
        <thead>
            <tr>
                <th>البيان المالي</th>
                <th>القيمة الصافية قبل الضريبة</th>
                <th>ضريبة القيمة المضافة (15%)</th>
                <th>الإجمالي المعتمد شامل الضريبة</th>
            </tr>
        </thead>
        <tbody>
            <tr>
                <td>تكلفة أعمال الصيانة وقطع الغيار الأصلية المعتمدة</td>
                <td>{approved_amt:,.2f} ر.س</td>
                <td>{vat_amt:,.2f} ر.س</td>
                <td style="font-weight:800; color:#1e3a8a;">{total_amt:,.2f} ر.س</td>
            </tr>
        </tbody>
    </table>

    <div class="section-title">الشروط والأحكام العامة لأمر عمل الصيانة</div>
    <div style="font-size:0.85em; color:#334155; line-height:1.75; background:#f8fafc; border:1px solid #e2e8f0; border-radius:6px; padding:12px;">
        <ol style="margin:0; padding-right:20px;">
            <li>يلتزم المقاول بتنفيذ الأعمال وفق أصول الصناعة واشتراطات السلامة وكود البناء السعودي (SBC) واستخدام قطع غيار أصلية مطابقة للمواصفات السعودية (SASO).</li>
            <li>يضمن المقاول الأعمال المنفذة وقطع الغيار المركبة لمدة لا تقل عن (90) يوماً من تاريخ الاستلام الفني، ويلتزم بمعالجة أي خلل يظهر خلالها مجاناً.</li>
            <li>لا يُصرف مقابل أمر العمل إلا بعد المعاينة الفنية وإقفال التذكرة وتقديم فاتورة ضريبية إلكترونية مستوفية لمتطلبات (ZATCA).</li>
        </ol>
    </div>

    <div class="signatures-area">
        <div class="signature-box"><div class="signature-role">مشرف الصيانة وإدارة الأملاك</div><div class="signature-space">قسم التشغيل والمرافق</div></div>
        <div class="signature-box"><div class="signature-role">ختم التكليف الرسمي</div><div class="signature-stamp">أمر عمل معتمد</div></div>
        <div class="signature-box"><div class="signature-role">إقرار واستلام المقاول المنفذ</div><div class="signature-space">{vendor_name}</div></div>
    </div>
    """


def render_investment_master_agreement(doc: Dict[str, Any], meta: Dict[str, Any]) -> str:
    """Renders Long-Term Real Estate Investment & Operation Agreement (عقد الاستثمار والتشغيل العقاري طويل الأجل)."""
    con_no = meta.get("contract_number") or doc.get("contract_number") or f"INV-CON-{doc.get('document_id', '001')}"
    owner_name = meta.get("owner_name") or "مالك الأصل العقاري (الطرف الأول)"
    investor_name = meta.get("customer_name") or doc.get("customer_name") or "المستثمر / المشغل العقاري (الطرف الثاني)"
    prop_name = meta.get("property_name") or f"الأصل الاستثماري {meta.get('unit_number') or doc.get('unit_number') or '--'}"
    annual_return = float(meta.get("contract_amount") or meta.get("gross_annual_rent") or meta.get("offer_amount") or meta.get("asking_price") or 1200000.0)
    horizon_yrs = int(meta.get("investment_horizon_years") or 10)
    total_contract_val = annual_return * horizon_yrs
    capex_budget = float(meta.get("estimated_capex_sar") or 0.0)

    return f"""
    <div class="doc-title-block">
        <h3>عقد الاستثمار والتشغيل العقاري طويل الأجل (Master Lease / BOT)</h3>
        <div class="doc-subtitle">Long-Term Commercial Real Estate Investment, Rehabilitation & Operation Agreement • {con_no}</div>
    </div>

    <div class="info-grid">
        <div class="info-item"><span class="info-label">رقم العقد الاستثماري:</span><span class="info-val" style="font-family:monospace; font-weight:800; color:#1e3a8a;">{con_no}</span></div>
        <div class="info-item"><span class="info-label">المدة الاستثمارية الكلية:</span><span class="info-val" style="font-weight:700;">{horizon_yrs} سنوات تعاقدية</span></div>
        <div class="info-item"><span class="info-label">الطرف الأول (مالك الأصل):</span><span class="info-val" style="font-weight:700;">{owner_name}</span></div>
        <div class="info-item"><span class="info-label">الطرف الثاني (المستثمر والمشغل):</span><span class="info-val" style="font-weight:700;">{investor_name}</span></div>
        <div class="info-item"><span class="info-label">الأصل العقاري محل الاستثمار:</span><span class="info-val">{prop_name}</span></div>
        <div class="info-item"><span class="info-label">العائد / الأجرة الاستثمارية السنوية:</span><span class="info-val" style="font-weight:800; color:#15803d;">{annual_return:,.2f} ر.س / سنوياً</span></div>
        <div class="info-item"><span class="info-label">إجمالي القيمة التعاقدية لكامل المدة:</span><span class="info-val" style="font-weight:800; color:#0284c7;">{total_contract_val:,.2f} ر.س</span></div>
        <div class="info-item"><span class="info-label">مخصص التطوير والتحسينات الرأسمالية (CapEx):</span><span class="info-val">{capex_budget:,.2f} ر.س</span></div>
    </div>

    <div class="section-title">الشروط والأحكام العامة النظامية لعقد الاستثمار والتشغيل العقاري</div>
    <div style="font-size:0.86em; color:#334155; line-height:1.8; background:#f8fafc; border:1px solid #e2e8f0; border-radius:6px; padding:14px;">
        <ol style="margin:0; padding-right:20px;">
            <li><strong>نطاق الاستثمار والتأجير من الباطن:</strong> يُخوّل الطرف الأول للطرف الثاني استلام الأصل العقاري وتطويره وتشغيله وتأجير وحداته للغير خلال مدة الاستثمار المحددة أعلاه وتوثيق العقود الفرعية نظاماً عبر شبكة (إيجار).</li>
            <li><strong>التراخيص وكود البناء السعودي (SBC):</strong> يلتزم المستثمر باستخراج كافة التراخيص البلدية وتصاريح الدفاع المدني وتنفيذ أي أعمال تطوير أو تحسينات هندسية وفق كود البناء السعودي والاشتراطات الفنية المعتمدة.</li>
            <li><strong>الضرائب والتأمين والمسؤولية التشغيلية:</strong> تخضع الدفعات الاستثمارية التجارية لضريبة القيمة المضافة (15%) وفق أنظمة (ZATCA)، ويلتزم المستثمر بتوفير وثيقة تأمين شاملة ضد مخاطر الحريق والمسؤولية المدنية طوال مدة التشغيل.</li>
            <li><strong>أيلولة التحسينات عند انتهاء المدة:</strong> تؤول كافة المنشآت والتحسينات الرأسمالية الثابتة الملتصقة بالأصل إلى المالك عند انقضاء مدة العقد بحالة تشغيلية سليمة دون مطالبة بتعويض، طبقاً لنظام المعاملات المدنية.</li>
        </ol>
    </div>

    <div class="signatures-area">
        <div class="signature-box"><div class="signature-role">الطرف الأول (مالك الأصل العقاري)</div><div class="signature-space">{owner_name}</div></div>
        <div class="signature-box"><div class="signature-role">الوسيط والمستشار العقاري المرخص</div><div class="signature-stamp">عقد استثماري موثق</div><div style="font-size:0.75em; color:#64748b; margin-top:4px;">فال: 1200050420</div></div>
        <div class="signature-box"><div class="signature-role">الطرف الثاني (المستثمر والمشغل)</div><div class="signature-space">{investor_name}</div></div>
    </div>
    """


def render_advertising_media_contract(doc: Dict[str, Any], meta: Dict[str, Any]) -> str:
    """Renders Official Real Estate Advertising, Media & Digital Marketing Services Contract (عقد الدعاية والإعلان العقاري)."""
    ad_con_no = meta.get("contract_number") or meta.get("campaign_id") or f"ADV-{doc.get('document_id', '001')}"
    advertiser_name = meta.get("owner_name") or meta.get("customer_name") or doc.get("customer_name") or "المعلن / مالك المشروع العقاري"
    camp_name = meta.get("campaign_name") or meta.get("name") or meta.get("property_name") or "حملة تسويق وإعلان عقاري متكاملة"
    channels = meta.get("channel") or meta.get("advertising_channels") or "البوابات العقارية المرخصة + منصات التواصل الاجتماعي + محركات البحث + اللوحات الإعلانية الميدانية"
    rega_ad_lic = meta.get("rega_ad_license_number") or "7200394810"
    budget_net = float(meta.get("budget") or meta.get("advertising_budget") or meta.get("contract_amount") or 45000.0)
    vat_amt = budget_net * 0.15
    total_budget = budget_net + vat_amt
    start_dt = str(meta.get("start_date") or doc.get("issued_at") or date.today())[:10]
    end_dt = str(meta.get("end_date") or doc.get("expires_at") or "60 يوماً من تاريخ الإطلاق")[:25]
    utm_code = meta.get("utm_campaign") or meta.get("campaign_id") or "recrm_saudi_campaign"

    return f"""
    <div class="doc-title-block">
        <div style="display:inline-block; background:#eff6ff; color:#1d4ed8; border:1px solid #93c5fd; font-weight:800; font-size:0.82em; padding:3px 12px; border-radius:20px; margin-bottom:6px;">
            مطابق لضوابط الإعلانات العقارية الصادرة عن الهيئة العامة للعقار والهيئة العامة لتنظيم الإعلام
        </div>
        <h3>عقد تقديم خدمات الدعاية والإعلان والتسويق العقاري المرخص</h3>
        <div class="doc-subtitle">Official Licensed Real Estate Advertising, Media Production & Marketing Campaign Contract • {ad_con_no}</div>
    </div>

    <div class="info-grid">
        <div class="info-item"><span class="info-label">رقم عقد الدعاية والإعلان:</span><span class="info-val" style="font-family:monospace; font-weight:800; color:#1e3a8a;">{ad_con_no}</span></div>
        <div class="info-item"><span class="info-label">رقم ترخيص الإعلان العقاري (فال):</span><span class="info-val" style="font-family:monospace; font-weight:800; color:#15803d;">{rega_ad_lic}</span></div>
        <div class="info-item"><span class="info-label">الطرف الأول (طالب الإعلان / المالك):</span><span class="info-val" style="font-weight:700;">{advertiser_name}</span></div>
        <div class="info-item"><span class="info-label">الطرف الثاني (المنشأة المعلنة المرخصة):</span><span class="info-val" style="font-weight:700;">مكتب معاذ خضر النمري للخدمات العقارية (فال: 1200050420)</span></div>
        <div class="info-item"><span class="info-label">مسمى الحملة / المشروع المعلن عنه:</span><span class="info-val">{camp_name}{f" ({meta.get('property_name')})" if meta.get('property_name') and meta.get('property_name') != camp_name else ""}</span></div>
        <div class="info-item"><span class="info-label">فترة التشغيل والنشر الإعلاني:</span><span class="info-val">من {start_dt} إلى {end_dt}{f" • صك ({meta.get('deed_number')})" if meta.get('deed_number') else ""}</span></div>
        <div class="info-item" style="grid-column: 1 / -1;"><span class="info-label">القنوات والمنصات الإعلانية المعتمدة:</span><span class="info-val">{channels} (معرف تتبع الأداء UTM: <code>{utm_code}</code>)</span></div>
    </div>

    <div class="section-title">أولاً: الميزانية التعاقدية ورسوم خدمات الدعاية والإعلان والضريبة</div>
    <table class="data-table">
        <thead>
            <tr>
                <th>بند الخدمات الإعلانية والتسويقية</th>
                <th>التكلفة الصافية (SAR)</th>
                <th>ضريبة القيمة المضافة 15%</th>
                <th>الإجمالي المستحق (SAR)</th>
            </tr>
        </thead>
        <tbody>
            <tr>
                <td>إنتاج المحتوى الإعلاني والتصوير وإدارة وتمويل الحملات الرقمية والميدانية ({camp_name})</td>
                <td>{budget_net:,.2f} ر.س</td>
                <td>{vat_amt:,.2f} ر.س</td>
                <td style="font-weight:800; color:#1e3a8a;">{total_budget:,.2f} ر.س</td>
            </tr>
        </tbody>
    </table>

    <div class="section-title">ثانياً: الشروط والأحكام العامة النظامية لأنظمة التعاقد على الدعاية والإعلان العقاري</div>
    <div style="font-size:0.86em; color:#334155; line-height:1.8; background:#f8fafc; border:1px solid #e2e8f0; border-radius:6px; padding:14px;">
        <ol style="margin:0; padding-right:20px;">
            <li><strong>الامتثال لضوابط الإعلانات العقارية (الهيئة العامة للعقار):</strong> يلتزم الطرف الثاني بعدم نشر أي إعلان عقاري مرئي أو مقروء أو رقمي إلا بعد إصدار ترخيص إعلان عقاري رسمي وتضمين رقم رخصة (فال: 1200050420) ورقم ترخيص الإعلان ورمز الاستجابة السريعة (QR) بشكل واضح في كافة المواد الإعلانية.</li>
            <li><strong>صدق البيانات وحظر الإعلانات المضللة:</strong> يُحظر تضمين الإعلان أي معلومات غير مطابقة لصك الملكية أو رخصة البناء أو أسعار وهمية أو صور مضللة، ويلتزم الطرف الأول بتزويد الطرف الثاني بالمستندات الصحيحة والمحدثة للعقار.</li>
            <li><strong>تراخيص اللوحات الميدانية والإعلام الرقمي:</strong> تخضع اللوحات الإعلانية الميدانية على العقار لاشتراطات وتصاريح الأمانة/البلدية المختصة (منصة بلدي)، كما تخضع الإعلانات عبر المؤثرين والمنصات الرقمية لضوابط الهيئة العامة لتنظيم الإعلام (رخصة موثوق).</li>
            <li><strong>إزالة الإعلان وحماية البيانات الشخصية (PDPL):</strong> يلتزم الطرف الثاني بإزالة وإيقاف الإعلان العقاري خلال مدة لا تتجاوز (يومين) من تاريخ إتمام البيع أو التأجير أو انتهاء التفويض، ومعالجة بيانات العملاء المحتملين المستقطبين عبر روابط التتبع (UTM) وفق نظام حماية البيانات الشخصية السعودي.</li>
            <li><strong>حقوق الملكية الفكرية وتقارير الأداء:</strong> تظل التصاميم والمواد المصورة المنتجة لصالح الحملة خاضعة لحقوق الملكية المتفق عليها، ويلتزم الطرف الثاني بتقديم تقارير أداء دورية توضح مرات الظهور والنقرات والطلبات المؤهلة وعائد الإنفاق الإعلاني (ROAS).</li>
        </ol>
    </div>

    <div class="signatures-area">
        <div class="signature-box"><div class="signature-role">الطرف الأول (طالب الإعلان / المالك)</div><div class="signature-space">{advertiser_name}</div></div>
        <div class="signature-box"><div class="signature-role">ختم الاعتماد والتسويق المرخص</div><div class="signature-stamp">عقد إعلاني مرخص</div><div style="font-size:0.75em; color:#64748b; margin-top:4px;">ترخيص فال: 1200050420</div></div>
        <div class="signature-box"><div class="signature-role">الطرف الثاني (وكالة التسويق والوساطة)</div><div class="signature-space">مكتب معاذ خضر النمري للخدمات العقارية</div></div>
    </div>
    """


def render_rega_ad_authorization(doc: Dict[str, Any], meta: Dict[str, Any]) -> str:
    """Renders Official REGA Real Estate Advertisement Authorization & Permit Notice (تفويض وتصريح نشر إعلان عقاري — فال)."""
    auth_no = meta.get("rega_ad_license_number") or meta.get("authorization_number") or f"AD-AUTH-{doc.get('document_id', '001')}"
    owner_name = meta.get("owner_name") or meta.get("customer_name") or doc.get("customer_name") or "مالك العقار المفوض"
    prop_name = meta.get("property_name") or f"الوحدة العقارية {meta.get('unit_number') or doc.get('unit_number') or '--'}"
    deed_no = meta.get("deed_number") or "310124009852"
    ad_purpose = "إعلان بيع عقاري" if str(meta.get("inquiry_type", "BUY")).upper() != "RENT" else "إعلان تأجير عقاري"
    price = float(meta.get("asking_price") or meta.get("offer_amount") or meta.get("rent_price") or 0.0)
    exp_dt = str(doc.get("expires_at") or meta.get("end_date") or "90 يوماً من تاريخ الإصدار")[:25]

    return f"""
    <div class="doc-title-block">
        <h3>تفويض وتصريح نشر إعلان عقاري مرخص (ضوابط الهيئة العامة للعقار)</h3>
        <div class="doc-subtitle">Official REGA Real Estate Advertisement Owner Authorization & Compliance Permit • {auth_no}</div>
    </div>

    <div class="info-grid">
        <div class="info-item"><span class="info-label">رقم تصريح / تفويض الإعلان:</span><span class="info-val" style="font-family:monospace; font-weight:800; color:#15803d;">{auth_no}</span></div>
        <div class="info-item"><span class="info-label">نوع وغرض الإعلان العقاري:</span><span class="info-val" style="font-weight:700;">{ad_purpose}</span></div>
        <div class="info-item"><span class="info-label">المفوِّض (مالك العقار):</span><span class="info-val" style="font-weight:700;">{owner_name}</span></div>
        <div class="info-item"><span class="info-label">المفوَض له بالنشر (رخصة فال):</span><span class="info-val">مكتب معاذ خضر النمري للخدمات العقارية (فال: 1200050420)</span></div>
        <div class="info-item"><span class="info-label">العقار المعلن عنه ورقم الصك:</span><span class="info-val">{prop_name} — صك ({deed_no})</span></div>
        <div class="info-item"><span class="info-label">السعر المعلن المعتمد:</span><span class="info-val" style="font-weight:800;">{price:,.2f} ريال سعودي</span></div>
        <div class="info-item" style="grid-column: 1 / -1;"><span class="info-label">صلاحية تصريح النشر الإعلاني:</span><span class="info-val" style="color:#b45309; font-weight:700;">سارٍ حتى: {exp_dt}</span></div>
    </div>

    <div class="section-title">الإقرارات النظامية الإلزامية لنشر الإعلان العقاري</div>
    <div style="font-size:0.86em; color:#334155; line-height:1.8; background:#f8fafc; border:1px solid #e2e8f0; border-radius:6px; padding:14px;">
        <ol style="margin:0; padding-right:20px;">
            <li>يقر المالك بصحة ملكيته للعقار وسلامة الصك وخلو العقار من أي موانع نظامية تمنع الإعلان عنه أو التصرف فيه، ويفوض المنشأة المرخصة بإصدار ترخيص الإعلان عبر منصة الهيئة العامة للعقار.</li>
            <li>تلتزم المنشأة العقارية بنشر الإعلان في المنصات العقارية المرخصة فقط، وعدم استخدام شعارات الدولة أو الخرائط غير المعتمدة، وإزالة الإعلان فور إتمام الصفقة أو انتهاء التفويض.</li>
        </ol>
    </div>

    <div class="signatures-area">
        <div class="signature-box"><div class="signature-role">توقيع المالك المفوِّض</div><div class="signature-space">{owner_name}</div></div>
        <div class="signature-box"><div class="signature-role">ختم الامتثال الإعلاني (فال)</div><div class="signature-stamp">تصريح إعلان معتمد</div></div>
        <div class="signature-box"><div class="signature-role">مسؤول النشر والتسويق العقاري</div><div class="signature-space">مكتب معاذ خضر النمري للخدمات العقارية</div></div>
    </div>
    """


def render_campaign_execution_order(doc: Dict[str, Any], meta: Dict[str, Any]) -> str:
    """Renders Official Marketing Campaign Execution & Budget Authorization Order (أمر تشغيل واعتماد حملة إعلانية)."""
    order_no = meta.get("campaign_id") or doc.get("document_id") or "CAMP-ORD-001"
    camp_name = meta.get("campaign_name") or meta.get("name") or doc.get("file_name") or "حملة تسويقية عقارية معتمدة"
    channel = meta.get("channel") or "MULTI-CHANNEL DIGITAL & PORTAL"
    budget = float(meta.get("budget") or meta.get("contract_amount") or 25000.0)
    start_dt = str(meta.get("start_date") or doc.get("issued_at") or date.today())[:10]
    end_dt = str(meta.get("end_date") or "مستمرة حتى استنفاد الميزانية")[:25]
    utm_src = meta.get("utm_source") or channel.lower()
    utm_med = meta.get("utm_medium") or "cpc"
    utm_cmp = meta.get("utm_campaign") or order_no
    impressions = int(meta.get("impressions_count") or 0)
    clicks = int(meta.get("clicks_count") or 0)

    return f"""
    <div class="doc-title-block">
        <h3>أمر تشغيل واعتماد حملة إعلانية وتسويقية وميزانيتها</h3>
        <div class="doc-subtitle">Official Marketing Campaign Launch, Media Insertion & Budget Allocation Order • {order_no}</div>
    </div>

    <div class="kpi-row">
        <div class="kpi-box"><div class="kpi-txt">معرف الحملة الإعلانية</div><div class="kpi-num" style="font-size:1.05em; color:#1e3a8a;">{order_no}</div></div>
        <div class="kpi-box"><div class="kpi-txt">القناة الإعلانية الرئيسية</div><div class="kpi-num" style="font-size:1.05em; color:#7c3aed;">{channel}</div></div>
        <div class="kpi-box"><div class="kpi-txt">الميزانية المعتمدة (SAR)</div><div class="kpi-num" style="color:#16a34a;">{budget:,.2f} ر.س</div></div>
        <div class="kpi-box"><div class="kpi-txt">مرات الظهور / النقرات</div><div class="kpi-num" style="font-size:1.0em; color:#0284c7;">{impressions:,} / {clicks:,}</div></div>
    </div>

    <div class="info-grid">
        <div class="info-item"><span class="info-label">مسمى الحملة المعتمدة:</span><span class="info-val" style="font-weight:700;">{camp_name}{f" — {meta.get('property_name')}" if meta.get('property_name') and meta.get('property_name') != camp_name else ""}</span></div>
        <div class="info-item"><span class="info-label">فترة التشغيل المعتمدة:</span><span class="info-val">من {start_dt} إلى {end_dt}{f" • المالك: {meta.get('owner_name')}" if meta.get('owner_name') else ""}</span></div>
        <div class="info-item"><span class="info-label">معلمات التتبع الذكي (UTM):</span><span class="info-val" style="font-family:monospace;">source={utm_src} | medium={utm_med} | campaign={utm_cmp}</span></div>
        <div class="info-item"><span class="info-label">الجهة المنفذة والمشرفة:</span><span class="info-val">إدارة التسويق والحملات — مكتب معاذ خضر النمري (فال: 1200050420)</span></div>
    </div>

    <div class="section-title">ضوابط التشغيل والحوكمة المالية والإعلانية للحملة</div>
    <div style="font-size:0.86em; color:#334155; line-height:1.8; background:#f8fafc; border:1px solid #e2e8f0; border-radius:6px; padding:14px;">
        <ol style="margin:0; padding-right:20px;">
            <li>يُعتمد سقف الصرف المالي لهذه الحملة بمبلغ ({budget:,.2f} ر.س) ولا يجوز تجاوزه إلا بأمر تعديل ميزانية معتمد من الإدارة العامة.</li>
            <li>يتم ربط كافة الإعلانات المنشورة بروابط التتبع (UTM) لضمان النسبة الآلية للعملاء المحتملين (Lead Attribution) واحتساب تكلفة الاستحواذ (CPL) وعائد الإنفاق الإعلاني (ROAS).</li>
            <li>يُشترط التحقق من سريان ترخيص الإعلان العقاري (فال) لكل عقار مستهدف ضمن الحملة قبل تفعيل النشر.</li>
        </ol>
    </div>
    """


def render_title_deed_document(doc: Dict[str, Any], meta: Dict[str, Any]) -> str:
    """Renders Official Electronic Title Deed / Legal Title Deed Wathq Audit Report (صك الملكية / تقرير تدقيق الصك)."""
    code = (doc.get("document_type_code") or "").upper()
    is_audit = "AUDIT" in code
    deed_no = meta.get("deed_number") or "310124009852"
    deed_date = str(meta.get("deed_date") or doc.get("issued_at") or "--")[:10]
    issuing_auth = meta.get("issuing_authority") or "وزارة العدل / البورصة العقارية / السجل العقاري"
    owner_name = meta.get("owner_name") or meta.get("customer_name") or doc.get("customer_name") or "المالك المقيد بالسجل العقاري"
    prop_name = meta.get("property_name") or f"الوحدة العقارية {meta.get('unit_number') or doc.get('unit_number') or '--'}"
    city = meta.get("city_name") or "المملكة العربية السعودية"
    area_val = meta.get("area_sqm")
    area_str = f"{float(area_val):,.2f} م²" if area_val else "مطابق لبيانات الصك المحدث"
    enc_status = (meta.get("encumbrance_status") or "CLEAR").upper()
    enc_map = {
        "CLEAR": ("#15803d", "✓ ساري المفعول وخالٍ من القيود والرهون"),
        "MORTGAGED": ("#b45309", "مرهون (عليه تمويل / رهن عقاري)"),
        "DISPUTED": ("#b91c1c", "تنبيه: عليه نزاع قائم"),
        "RESTRICTED": ("#b45309", "عليه قيد أو حق ارتفاق"),
    }
    enc_color, enc_label = enc_map.get(enc_status, ("#15803d", enc_status))
    mortgage_holder = meta.get("mortgage_holder")
    disputes_disc = meta.get("disputes_disclosure") or "لا توجد نزاعات مفصح عنها."
    easements_txt = meta.get("easements_rights") or "--"
    utilities_txt = meta.get("utilities_services_status") or "--"
    doc_title = "تقرير التدقيق القانوني لصك الملكية والسجل العقاري (واثق)" if is_audit else "وثيقة وبيان صك الملكية العقارية الإلكتروني المحدث"
    doc_sub = "Official Electronic Title Deed Legal Verification & Encumbrance Audit (Wathq / MoJ)" if is_audit else "Verified Electronic Real Estate Title Deed Record"

    return f"""
    <div class="doc-title-block">
        <h3>{doc_title}</h3>
        <div class="doc-subtitle">{doc_sub} • صك رقم {deed_no}</div>
    </div>

    <div class="info-grid">
        <div class="info-item"><span class="info-label">رقم الصك الإلكتروني الشامل:</span><span class="info-val" style="font-family:monospace; font-weight:800; color:#1e3a8a;">{deed_no}</span></div>
        <div class="info-item"><span class="info-label">تاريخ الصك:</span><span class="info-val">{deed_date}</span></div>
        <div class="info-item"><span class="info-label">حالة الصك في السجل العقاري:</span><span class="info-val" style="color:{enc_color}; font-weight:800;">{enc_label}{(' — ' + mortgage_holder) if mortgage_holder else ''}</span></div>
        <div class="info-item"><span class="info-label">المالك المقيد بالصك:</span><span class="info-val" style="font-weight:700;">{owner_name}</span></div>
        <div class="info-item"><span class="info-label">الموقع والمدينة:</span><span class="info-val">{city} — {prop_name}</span></div>
        <div class="info-item"><span class="info-label">المساحة الإجمالية بالصك:</span><span class="info-val">{area_str}</span></div>
        <div class="info-item"><span class="info-label">جهة التوثيق والإصدار:</span><span class="info-val">{issuing_auth}</span></div>
        <div class="info-item"><span class="info-label">الخدمات والمرافق وحقوق الارتفاق:</span><span class="info-val">{utilities_txt}{(' | ' + easements_txt) if easements_txt != '--' else ''}</span></div>
    </div>

    <div class="notice-box" style="margin-top:16px;">
        <strong>إفصاح النزاعات والحقوق والالتزامات (المادة 10 من نظام الوساطة العقارية):</strong> {disputes_disc}
    </div>
    """


def render_defects_disclosure_document(doc: Dict[str, Any], meta: Dict[str, Any]) -> str:
    """Renders Statutory Seller/Lessor Property Condition & Hidden Defects Disclosure (إقرار الإفصاح النظامي عن عيوب العقار)."""
    owner_name = meta.get("owner_name") or meta.get("seller_name") or "المالك / الطرف المفصح"
    customer_name = meta.get("customer_name") or doc.get("customer_name") or "المشتري / المستأجر المستفيد"
    prop_name = meta.get("property_name") or f"الوحدة العقارية {meta.get('unit_number') or doc.get('unit_number') or '--'}"
    tech_notes = meta.get("technical_notes") or meta.get("notes") or doc.get("notes") or "يقر المالك بعدم وجود أي عيوب إنشائية أو تسريبات أو مشاكل خفية في التمديدات الكهربائية والميكانيكية غير مفصح عنها."

    return f"""
    <div class="doc-title-block">
        <h3>إقرار الإفصاح النظامي عن حالة العقار والعيوب الخفية</h3>
        <div class="doc-subtitle">Statutory Property Condition & Latent Defects Disclosure Declaration (REGA & Civil Transactions Law)</div>
    </div>

    <div class="info-grid">
        <div class="info-item"><span class="info-label">المقرّ والمفصح (المالك):</span><span class="info-val" style="font-weight:700;">{owner_name}</span></div>
        <div class="info-item"><span class="info-label">المستفيد المطلع (المشتري/المستأجر):</span><span class="info-val" style="font-weight:700;">{customer_name}</span></div>
        <div class="info-item" style="grid-column: 1 / -1;"><span class="info-label">العقار محل الإفصاح:</span><span class="info-val">{prop_name}</span></div>
    </div>

    <div class="section-title">بيان حالة الأنظمة والعناصر الأساسية للعقار</div>
    <table class="data-table">
        <thead>
            <tr><th>العنصر الإنشائي / الفني</th><th>حالة الإفصاح المعتمدة</th><th>إيضاحات المالك / الفحص</th></tr>
        </thead>
        <tbody>
            <tr><td>الهيكل الإنشائي والأساسات والأسقف</td><td style="color:#15803d; font-weight:700;">سليم — لا توجد عيوب إنشائية</td><td>مطابق لكود البناء السعودي (SBC)</td></tr>
            <tr><td>شبكات السباكة والعزل المائي والحراري</td><td style="color:#15803d; font-weight:700;">مفحوص ومفصح عنه</td><td>خلو الأسقف ودورات المياه من التسريبات الخفية</td></tr>
            <tr><td>التمديدات الكهربائية والتكييف والسلامة</td><td style="color:#15803d; font-weight:700;">يعمل بكفاءة تشغيلية</td><td>العدادات والقواطع مطابقة للمواصفات</td></tr>
            <tr><td>الالتزامات النظامية وحقوق الارتفاق</td><td style="color:#15803d; font-weight:700;">خالٍ من المخالفات البلدية</td><td>{tech_notes}</td></tr>
        </tbody>
    </table>

    <div class="notice-box" style="margin-top:14px;">
        <strong>المسؤولية النظامية:</strong> استناداً لنظام الوساطة العقارية ونظام المعاملات المدنية السعودي، يظل البائع/المؤجر ضامناً لأي عيب خفي قديم ومؤثر تعمّد إخفاءه أو لم يفصح عنه في هذا الإقرار.
    </div>

    <div class="signatures-area">
        <div class="signature-box"><div class="signature-role">توقيع وإقرار المالك المفصح</div><div class="signature-space">{owner_name}</div></div>
        <div class="signature-box"><div class="signature-role">توثيق الوسيط العقاري (فال)</div><div class="signature-stamp">إفصاح موثق</div></div>
        <div class="signature-box"><div class="signature-role">اطلاع وتوقيع المشتري / المستأجر</div><div class="signature-space">{customer_name}</div></div>
    </div>
    """


def render_mortgage_preapproval_document(doc: Dict[str, Any], meta: Dict[str, Any]) -> str:
    """Renders Official Real Estate Mortgage Financing Pre-Approval Letter (خطاب التأهيل للتمويل العقاري البنكي)."""
    customer_name = meta.get("customer_name") or doc.get("customer_name") or "العميل المؤهل للتمويل"
    prop_name = meta.get("property_name") or f"الوحدة العقارية {meta.get('unit_number') or doc.get('unit_number') or '--'}"
    prop_val = float(meta.get("offer_amount") or meta.get("asking_price") or meta.get("expected_value") or 1200000.0)
    down_pay = round(prop_val * 0.10, 2)
    financed_amt = max(0.0, prop_val - down_pay)
    financier = meta.get("bank_name") or "الجهة التمويلية المصرفية المعتمدة (خاضعة لرقابة البنك المركزي السعودي SAMA)"

    return f"""
    <div class="doc-title-block">
        <h3>خطاب التأهيل والترشيح المبدئي للتمويل العقاري البنكي</h3>
        <div class="doc-subtitle">Real Estate Mortgage Financing Pre-Qualification & Solvency Certificate (SAMA Compliant)</div>
    </div>

    <div class="info-grid">
        <div class="info-item"><span class="info-label">اسم المستفيد المؤهل:</span><span class="info-val" style="font-weight:700;">{customer_name}</span></div>
        <div class="info-item"><span class="info-label">الجهة التمويلية / المصرف:</span><span class="info-val">{financier}</span></div>
        <div class="info-item"><span class="info-label">العقار المرشح للتمويل:</span><span class="info-val">{prop_name}</span></div>
        <div class="info-item"><span class="info-label">القيمة التقديرية للعقار:</span><span class="info-val">{prop_val:,.2f} ر.س</span></div>
        <div class="info-item"><span class="info-label">الدفعة المقدمة المقررة (10%):</span><span class="info-val">{down_pay:,.2f} ر.س</span></div>
        <div class="info-item"><span class="info-label">سقف التمويل العقاري المبدئي المعتمد:</span><span class="info-val" style="color:#15803d; font-weight:800;">{financed_amt:,.2f} ر.س</span></div>
    </div>

    <div class="notice-box" style="margin-top:16px;">
        <strong>ضوابط التمويل العقاري:</strong> يخضع الاعتماد النهائي وصرف مبلغ التمويل لصدور تقرير التقييم العقاري المعتمد (تقييم) وفحص الكود الإنشائي ومطابقة مبادئ التمويل المسؤول الصادرة عن البنك المركزي السعودي (SAMA).
    </div>
    """


def render_handover_protocol_document(doc: Dict[str, Any], meta: Dict[str, Any]) -> str:
    """Renders Final Property Handover Protocol OR Vacating & Security Deposit Settlement Protocol."""
    code = (doc.get("document_type_code") or "").upper()
    is_deposit_settlement = "SECURITY_DEPOSIT" in code
    party_a = meta.get("owner_name") or meta.get("seller_name") or "الطرف المسلم (المالك / المؤجر)"
    party_b = meta.get("customer_name") or doc.get("customer_name") or "الطرف المستلم (المشتري / المستأجر)"
    prop_name = meta.get("property_name") or f"الوحدة العقارية {meta.get('unit_number') or doc.get('unit_number') or '--'}"
    con_no = meta.get("contract_number") or doc.get("contract_number") or "--"

    if is_deposit_settlement:
        dep_total = float(meta.get("deposit_amount") or 3000.0)
        deductions = float(meta.get("damage_deductions") or 0.0)
        net_refund = max(0.0, dep_total - deductions)
        return f"""
        <div class="doc-title-block">
            <h3>محضر فحص الإخلاء وتصفية مبلغ الضمان التأميني (المادة 14)</h3>
            <div class="doc-subtitle">Official Tenancy Vacating Inspection & Security Deposit Final Settlement Protocol</div>
        </div>
        <div class="info-grid">
            <div class="info-item"><span class="info-label">المؤجر / إدارة الأملاك:</span><span class="info-val" style="font-weight:700;">{party_a}</span></div>
            <div class="info-item"><span class="info-label">المستأجر المخلي:</span><span class="info-val" style="font-weight:700;">{party_b}</span></div>
            <div class="info-item"><span class="info-label">العين العقارية ورقم العقد:</span><span class="info-val">{prop_name} — عقد ({con_no})</span></div>
            <div class="info-item"><span class="info-label">تاريخ الإخلاء وتسليم المفاتيح:</span><span class="info-val">{doc.get("issued_at") or date.today().isoformat()}</span></div>
        </div>
        <table class="data-table" style="margin-top:14px;">
            <thead><tr><th>بيان تصفية الضمان التأميني</th><th>المبلغ (ريال سعودي)</th></tr></thead>
            <tbody>
                <tr><td>إجمالي مبلغ الضمان التأميني المودع عند بداية الإيجار</td><td style="font-weight:700;">{dep_total:,.2f} ر.س</td></tr>
                <tr><td>يُحسم: تكاليف إصلاح تلفيات غير استهلاكية أو فواتير خدمات متبقية</td><td style="color:#dc2626;">-{deductions:,.2f} ر.س</td></tr>
                <tr style="background:#ecfdf5; font-weight:800; color:#166534;"><td>صافي مبلغ الضمان المسترد للمستأجر (بموجب المادة 14 من نظام الوساطة العقارية)</td><td>{net_refund:,.2f} ر.س</td></tr>
            </tbody>
        </table>
        <div class="signatures-area">
            <div class="signature-box"><div class="signature-role">توقيع المؤجر / مدير الأملاك</div><div class="signature-space">{party_a}</div></div>
            <div class="signature-box"><div class="signature-role">ختم التصفية وإخلاء الطرف</div><div class="signature-stamp">مخالصة إخلاء</div></div>
            <div class="signature-box"><div class="signature-role">توقيع المستأجر بالاستلام والإخلاء</div><div class="signature-space">{party_b}</div></div>
        </div>
        """

    keys_cnt = meta.get("keys_handed_count")
    keys_desc = f"تم تسليم ({keys_cnt}) نسخ مفاتيح / بطاقات دخول أصلية للمستلم" if keys_cnt else "تسليم كافة النسخ الأصلية للمستلم"
    elec_desc = f"قراءة / رقم العداد عند التسليم: {meta.get('electricity_meter_reading')}" if meta.get("electricity_meter_reading") else "خلو العداد من أي مبالغ سابقة لتاريخ التسليم"
    water_desc = f"قراءة / رقم العداد عند التسليم: {meta.get('water_meter_reading')}" if meta.get("water_meter_reading") else "التمديدات والعدادات تعمل بحالة سليمة"
    cond_desc = meta.get("inspection_condition") or "تم الفحص الميداني ومطابقة المواصفات المعتمدة"
    h_date = str(meta.get("handover_date") or doc.get("issued_at") or date.today())[:16].replace("T", " ")

    return f"""
    <div class="doc-title-block">
        <h3>محضر الفحص والاستلام والتسليم النهائي للعقار ونقل الخدمات</h3>
        <div class="doc-subtitle">Official Final Property Inspection, Keys & Utilities Handover Protocol</div>
    </div>

    <div class="info-grid">
        <div class="info-item"><span class="info-label">الطرف المسلِّم:</span><span class="info-val" style="font-weight:700;">{party_a}</span></div>
        <div class="info-item"><span class="info-label">الطرف المستلِم:</span><span class="info-val" style="font-weight:700;">{party_b}</span></div>
        <div class="info-item"><span class="info-label">العين العقارية المسلمة:</span><span class="info-val">{prop_name}</span></div>
        <div class="info-item"><span class="info-label">رقم العقد وتاريخ التسليم:</span><span class="info-val" style="font-family:monospace;">{con_no} • 📅 {h_date}</span></div>
    </div>

    <div class="section-title">قائمة الفحص الميداني وتصفية عدادات الخدمات واستلام المفاتيح</div>
    <table class="data-table">
        <thead><tr><th>بند التسليم والفحص</th><th>الحالة عند التسليم</th><th>البيان والتوثيق</th></tr></thead>
        <tbody>
            <tr><td>المفاتيح وأجهزة التحكم وكروت الدخول</td><td style="color:#15803d; font-weight:700;">✓ تم التسليم كاملاً</td><td>{keys_desc}</td></tr>
            <tr><td>عداد الكهرباء المستقل وتصفية المديونية</td><td style="color:#15803d; font-weight:700;">✓ مصفى وجاهز للنقل</td><td>{elec_desc}</td></tr>
            <tr><td>عداد المياه والمرافق المشتركة</td><td style="color:#15803d; font-weight:700;">✓ مصفى وسليم</td><td>{water_desc}</td></tr>
            <tr><td>الحالة الفنية والتشطيبات والضمانات</td><td style="color:#15803d; font-weight:700;">✓ مطابق للمعاينة والعقد</td><td>{cond_desc}</td></tr>
        </tbody>
    </table>

    <div class="notice-box" style="margin-top:14px;">
        <strong>إقرار الاستلام النهائي:</strong> يقر الطرف المستلم بمعاينته النافية للجهالة للعقار واستلامه فعلياً بحالة سليمة ومطابقة لشروط العقد، وتنتقل إليه مسؤولية الحفظ والخدمات اعتباراً من تاريخ هذا المحضر.
    </div>

    <div class="signatures-area">
        <div class="signature-box"><div class="signature-role">توقيع الطرف المسلِّم</div><div class="signature-space">{party_a}</div></div>
        <div class="signature-box"><div class="signature-role">إشراف وتوثيق الوسيط العقاري</div><div class="signature-stamp">تم التسليم رسمياً</div></div>
        <div class="signature-box"><div class="signature-role">توقيع الطرف المستلِم</div><div class="signature-space">{party_b}</div></div>
    </div>
    """


def render_identity_kyc_document(doc: Dict[str, Any], meta: Dict[str, Any]) -> str:
    """Renders Verified KYC Identity / Passport / Architectural Property Media Record."""
    code = (doc.get("document_type_code") or "").upper()
    cust_name = doc.get("customer_name") or meta.get("customer_name") or "الطرف الموثق بالنظام"
    unit_num = doc.get("unit_number") or meta.get("unit_number") or "--"
    if code == "PROPERTY_PHOTO":
        main_title = "وثيقة المخطط الهندسي والتوثيق المصور المعتمد للعقار"
        sub_title = "Approved Architectural Layout & Verified Property Media Record"
    elif code == "PASSPORT":
        main_title = "سجل التحقق من وثيقة جواز السفر الرسمي (KYC)"
        sub_title = "Verified Official Passport KYC Compliance Record"
    else:
        main_title = "سجل التحقق من الهوية الوطنية / الإقامة / السجل التجاري (نفاذ — KYC)"
        sub_title = "Verified National ID / Iqama / CR Compliance Record (Nafath KYC)"

    return f"""
    <div class="doc-title-block">
        <h3>{main_title}</h3>
        <div class="doc-subtitle">{sub_title}</div>
    </div>
    <div class="info-grid">
        <div class="info-item"><span class="info-label">رقم القيد بالخزينة:</span><span class="info-val" style="font-family:monospace;">{doc.get("document_id")}</span></div>
        <div class="info-item"><span class="info-label">اسم الملف المرفق:</span><span class="info-val">{doc.get("file_name", "--")}</span></div>
        <div class="info-item"><span class="info-label">العميل / المالك المرتبط:</span><span class="info-val" style="font-weight:700;">{cust_name}</span></div>
        <div class="info-item"><span class="info-label">الوحدة العقارية المرتبطة:</span><span class="info-val">{unit_num}</span></div>
        <div class="info-item"><span class="info-label">تاريخ التحقق والأرشفة:</span><span class="info-val">{doc.get("issued_at") or doc.get("created_at") or date.today().isoformat()}</span></div>
        <div class="info-item"><span class="info-label">حالة التدقيق والامتثال:</span><span class="info-val" style="color:#15803d; font-weight:700;">✓ موثق ومحفوظ في الخزينة الرقمية الآمنة</span></div>
    </div>
    <div class="notice-box" style="margin-top:14px;">
        <strong>بيان الامتثال وحماية البيانات (PDPL):</strong> تخضع هذه الوثيقة لضوابط التحقق من الهوية (اعرف عميلك KYC) ونظام حماية البيانات الشخصية في المملكة العربية السعودية.
    </div>
    """


def render_document_html(doc_row: Dict[str, Any]) -> str:
    """Master dispatcher that converts any document record in DB into professional Saudi-compliant printable HTML."""
    code = (doc_row.get("document_type_code") or "").upper()
    meta = doc_row.get("metadata") or {}
    if isinstance(meta, str):
        import json
        try:
            meta = json.loads(meta)
        except Exception:
            meta = {}

    doc_ref = doc_row.get("document_id") or "DOC-001"
    doc_date = str(doc_row.get("issued_at") or doc_row.get("created_at") or date.today())[:10]
    official_spec = OFFICIAL_SAUDI_DOCUMENT_TYPES.get(code)
    title = (official_spec["name"] if official_spec else None) or doc_row.get("document_type_name") or doc_row.get("file_name") or "وثيقة عقارية رسمية معتمدة"

    if code in ("COMMERCIAL_REGISTER", "FAL_LICENSE", "MUNICIPAL_LICENSE", "CIVIL_DEFENSE_LICENSE", "MINISTRY_OF_HEALTH_LICENSE", "COMMERCIAL_ACTIVITIES") or str(doc_row.get("document_id", "")).startswith("doc-comp-"):
        content = render_company_license_document(doc_row, meta)
    elif code == "BROKERAGE_MARKETING_CONTRACT":
        content = render_brokerage_marketing_contract(doc_row, meta)
    elif code == "MANAGEMENT_CONTRACT":
        content = render_property_management_contract(doc_row, meta)
    elif code == "OWNER_STATEMENT":
        content = render_owner_statement_document(doc_row, meta)
    elif code == "MAINTENANCE_WORK_ORDER":
        content = render_maintenance_work_order_contract(doc_row, meta)
    elif code == "INVESTMENT_MASTER_AGREEMENT":
        content = render_investment_master_agreement(doc_row, meta)
    elif code == "ADVERTISING_MEDIA_CONTRACT":
        content = render_advertising_media_contract(doc_row, meta)
    elif code == "REGA_AD_AUTHORIZATION":
        content = render_rega_ad_authorization(doc_row, meta)
    elif code == "CAMPAIGN_EXECUTION_ORDER":
        content = render_campaign_execution_order(doc_row, meta)
    elif code in ("TITLE_DEED", "TITLE_DEED_AUDIT", "REAL_ESTATE_REGISTRY_DEED", "ENCUMBRANCE_LIEN_CERT", "UNIT_SUBDIVISION_DOC"):
        content = render_title_deed_document(doc_row, meta)
    elif code == "DEFECTS_DISCLOSURE":
        content = render_defects_disclosure_document(doc_row, meta)
    elif code == "MORTGAGE_PREAPPROVAL":
        content = render_mortgage_preapproval_document(doc_row, meta)
    elif code in ("HANDOVER_PROTOCOL", "SECURITY_DEPOSIT_SETTLEMENT"):
        content = render_handover_protocol_document(doc_row, meta)
    elif code in ("NATIONAL_ID", "PASSPORT", "PROPERTY_PHOTO"):
        content = render_identity_kyc_document(doc_row, meta)
    elif "INVEST_COMPARE" in code or "COMPARATIVE" in code or meta.get("doc_type") == "INVEST_COMPARATIVE_REPORT" or "مقارنة" in (doc_row.get("file_name") or ""):
        content = render_investment_comparative_report(doc_row, meta)
    elif "DUE_DILIGENCE" in code:
        content = render_due_diligence_report(doc_row, meta)
    elif "COUNTER_OFFER" in code or "NEGOTIAT" in code:
        content = render_counter_offer_letter(doc_row, meta)
    elif "BASELINE" in code:
        content = render_baseline_financial_sheet(doc_row, meta)
    elif "OFFER_DECISION" in code or "DECISION" in code:
        content = render_offer_decision(doc_row, meta)
    elif "RESERV" in code or "EARNEST" in code:
        content = render_reservation_document(doc_row, meta)
    elif "TAQEEM" in code:
        content = render_taqeem_valuation(doc_row, meta)
    elif "TAX" in code or "ZAKAT" in code or "RETT" in code:
        content = render_tax_zakat_clearance(doc_row, meta)
    elif "PAYMENT_RECEIPT" in code or meta.get("doc_type") == "PAYMENT_RECEIPT" or "سند_قبض" in (doc_row.get("file_name") or "") or ("RECEIPT" in code and "INVOICE" not in code):
        content = render_payment_receipt_document(doc_row, meta)
    elif "INVOICE" in code:
        content = render_invoice_document(doc_row, meta)
    elif code in ("SALE_CONTRACT", "LEASE", "COMMERCIAL_LEASE") or "CONTRACT" in code or "LEASE" in code or "SALE" in code:
        content = render_contract_document(doc_row, meta)
    elif "COMMISSION" in code:
        content = render_commission_settlement(doc_row, meta)
    elif "SOIL" in code or "ENVIRONMENTAL" in code:
        content = render_soil_report(doc_row, meta)
    elif "COMMERCIAL_OFFER" in code or "OFFER" in code or "عرض_سعر" in (doc_row.get("file_name") or "") or "عرض_مالي" in (doc_row.get("file_name") or ""):
        content = render_commercial_offer(doc_row, meta)
    else:
        content = render_generic_document(doc_row, meta)

    qr_payload = None
    qr_caption = "رمز التحقق المعتمد"
    if "INVOICE" in code or "TAX" in code or "ZAKAT" in code:
        sub_val = float(doc_row.get("subtotal") or meta.get("subtotal") or 0.0)
        vat_val = float(doc_row.get("vat_amount") or meta.get("vat_amount") or (sub_val * 0.15))
        tot_val = float(doc_row.get("total_amount") or meta.get("total_amount") or (sub_val + vat_val))
        qr_payload = _encode_zatca_tlv(
            seller_name=ZatcaFatooraAdapter.SELLER_NAME,
            vat_no=ZatcaFatooraAdapter.SELLER_VAT_NO,
            timestamp_iso=f"{doc_date}T12:00:00Z",
            total_with_vat=f"{tot_val:.2f}",
            vat_total=f"{vat_val:.2f}",
        )
        qr_caption = "QR فاتورة ZATCA"

    return get_base_html_wrapper(title=title, content=content, doc_ref=doc_ref, doc_date=doc_date, qr_payload=qr_payload, qr_caption=qr_caption)

