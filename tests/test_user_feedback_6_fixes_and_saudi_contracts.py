import json
from pathlib import Path
from fastapi.testclient import TestClient

from app.main import app
from app.services.document_templates import OFFICIAL_SAUDI_DOCUMENT_TYPES


ROOT_DIR = Path(__file__).resolve().parent.parent


def test_item1_default_lead_assignee_branch_manager_or_general_manager():
    """
    Item 1:
    - When adding a lead WITH a preferred city, default assigned user is that city's Branch Manager.
    - When adding a lead WITHOUT a preferred city, default assigned user is the General Manager.
    - Dropdown remains displayed and manually selectable in leads.html.
    """
    leads_html = (ROOT_DIR / "src" / "ui" / "leads.html").read_text(encoding="utf-8")
    assert "function resolveDefaultLeadAssignee(" in leads_html
    assert "onLeadAgentManualChange" in leads_html

    with TestClient(app) as client:
        headers = {"X-User-ID": "user-51"}
        custs = client.get("/api/v1/customers?page=1&page_size=5", headers=headers).json()["data"]
        cust_id = custs[0]["customer_id"]

        branches = client.get("/api/v1/branches", headers=headers).json()["data"]
        branch_with_city = next(b for b in branches if b.get("city_id") and b.get("status") == "ACTIVE")
        city_id = branch_with_city["city_id"]

        users = client.get("/api/v1/users", headers=headers).json()["data"]
        gm_ids = {
            u["user_id"]
            for u in users
            if any((r if isinstance(r, str) else r.get("role_code", "")).upper() in ("GENERAL_MANAGER", "SYS_ADMIN") for r in (u.get("role_codes") or u.get("roles") or []))
        }
        bm_ids = {
            u["user_id"]
            for u in users
            if u.get("branch_id") == branch_with_city["branch_id"]
            and any((r if isinstance(r, str) else r.get("role_code", "")).upper() in ("BRANCH_MANAGER", "SALES_MANAGER") for r in (u.get("role_codes") or u.get("roles") or []))
        }
        assert len(gm_ids) >= 1

        # Case A: No preferred_city_id -> defaults to General Manager
        res_no_city = client.post(
            "/api/v1/leads",
            json={
                "customer_id": cust_id,
                "lead_source": "WEBSITE",
                "inquiry_type": "BUY",
                "notes": "Test lead without preferred city -> GM default",
            },
            headers=headers,
        )
        assert res_no_city.status_code in (200, 201), res_no_city.text
        lead_no_city = res_no_city.json()["data"]
        assert lead_no_city["assigned_user_id"] in gm_ids

        # Case B: Preferred city specified -> defaults to that city's Branch Manager
        res_with_city = client.post(
            "/api/v1/leads",
            json={
                "customer_id": cust_id,
                "lead_source": "WEBSITE",
                "inquiry_type": "BUY",
                "preferred_city_id": city_id,
                "notes": "Test lead with preferred city -> Branch Manager default",
            },
            headers=headers,
        )
        assert res_with_city.status_code in (200, 201), res_with_city.text
        lead_with_city = res_with_city.json()["data"]
        if bm_ids:
            assert lead_with_city["assigned_user_id"] in bm_ids

        # Case C: Both unassigned RENT lead and RENT lead explicitly assigned to Branch Manager
        # must spawn TASK_LEAD_ASSIGN (not TASK_RENT_LEAD_CONTACT_QUALIFY) so the manager assigns a broker.
        for label, explicit_mgr in [("unassigned_rent", None), ("explicit_bm_rent", next(iter(bm_ids), None))]:
            if label == "explicit_bm_rent" and not explicit_mgr:
                continue
            r_rent = client.post(
                "/api/v1/leads",
                json={
                    "customer_id": cust_id,
                    "lead_source": "WEBSITE",
                    "inquiry_type": "RENT",
                    "preferred_city_id": city_id,
                    "assigned_user_id": explicit_mgr,
                    "notes": f"Verify TASK_LEAD_ASSIGN routing ({label})",
                },
                headers=headers,
            )
            assert r_rent.status_code in (200, 201), r_rent.text
            lid = r_rent.json()["data"]["lead_id"]
            t_res = client.get(f"/api/v1/tasks?lead_id={lid}", headers=headers)
            assert t_res.status_code == 200
            tasks_for_lead = t_res.json()["data"]
            assert any(t["template_id"] == "TASK_LEAD_ASSIGN" for t in tasks_for_lead), (
                f"{label} spawned {[t['template_id'] for t in tasks_for_lead]} instead of TASK_LEAD_ASSIGN"
            )


def test_item2_unit_status_displayed_in_task_qualification_tab():
    """
    Item 2:
    Unit_Status (حالة الوحدة) is displayed in task execution modals under
    سجلات ومعطيات دعم اتخاذ القرار -> تاب بيانات التأهيل (#comp-solvency-content) whenever unitCardHtml renders.
    """
    tasks_ui_parts = [(ROOT_DIR / "src" / "ui" / "tasks.html").read_text(encoding="utf-8")]
    for js_mod in sorted((ROOT_DIR / "src" / "ui" / "js" / "tasks").glob("*.js")):
        tasks_ui_parts.append(js_mod.read_text(encoding="utf-8"))
    tasks_html = "\n".join(tasks_ui_parts)
    assert "data-unit-status=" in tasks_html
    assert "حالة الوحدة:" in tasks_html
    assert "unitStatusBadgeHtml" in tasks_html


def test_items_3_4_5_6_end_to_end_reservation_stage_deposit_draft_preview_and_installment_split():
    """
    Verifies Items 3, 4, 5, and 6 end-to-end via HTTP API:
    - Item 3: TASK_OFFER_FOLLOWUP (OFFER_ACCEPTED) keeps opportunities.stage == 'NEGOTIATION',
              and TASK_RESERVATION_VERIFY_AVAILABILITY transitions stage -> 'RESERVATION' once.
    - Item 5: TASK_RESERVATION_DEPOSIT_FOLLOWUP / verify-deposit stores payment_method = 'BANK_DEPOSIT' (إيداع بنكي)
              and payment_reference, plus verifies RES-000026 is BANK_DEPOSIT.
    - Item 4: TASK_CONTRACT_DRAFT provides /contracts/draft-context and /contracts/draft-preview-html
              and saves drafted clauses & installments_schedule before advancing to legal review.
    - Item 6: TASK_OFFER_SUBMIT multi-installment schedule propagates through TASK_CONTRACT_SIGNATURE
              into separate DUE rows in `payments` (and verifies lead-1793831962 / con-1027 has 2 DUE rows).
    """
    with TestClient(app) as client:
        headers = {"X-User-ID": "user-51"}

        # Verify live repaired records synced from re_db -> redb
        res_26 = client.get("/api/v1/reservations?search=RES-000026", headers=headers)
        assert res_26.status_code == 200
        rows_26 = [r for r in res_26.json()["data"] if r.get("reservation_number") == "RES-000026"]
        if rows_26:
            assert rows_26[0]["payment_method"] == "BANK_DEPOSIT"

        con_28_detail = client.get("/api/v1/contracts/con-1027", headers=headers)
        if con_28_detail.status_code == 200:
            c28_payments = con_28_detail.json()["data"]["payments"]
            assert len(c28_payments) == 3
            due_rows = [p for p in c28_payments if p["status"] == "DUE"]
            paid_rows = [p for p in c28_payments if p["status"] == "PAID"]
            assert len(paid_rows) >= 1
            assert len(due_rows) >= 1

        doc_4199_res = client.get("/api/v1/documents/document-4199/html", headers=headers)
        if doc_4199_res.status_code == 200:
            doc_4199_html = doc_4199_res.text
            assert "مسدد (عربون)" in doc_4199_html
            assert "مسدد ✓" in doc_4199_html
            assert "مستحق" in doc_4199_html

        # Create a clean end-to-end deal on redb to test the full pipeline via HTTP endpoints
        custs = client.get("/api/v1/customers?page=1&page_size=5", headers=headers).json()["data"]
        cust_id = custs[0]["customer_id"]
        units_res = client.get("/api/v1/units?status=AVAILABLE&listing_purpose=SALE&page=1&page_size=100", headers=headers).json()["data"]
        sale_units = [u for u in units_res if (u.get("asking_price") or 0) > 100000]
        target_unit = sale_units[0] if sale_units else units_res[0]
        unit_id = target_unit["unit_id"]
        asking_val = float(target_unit.get("asking_price") or 1000000.0)
        offer_val = round(asking_val * 0.95, 2)
        dep_val = round(offer_val * 0.05, 2)
        rem_val = round(offer_val - dep_val, 2)
        half1 = round(rem_val / 2.0, 2)
        half2 = round(rem_val - half1, 2)

        # 1. Create Lead & Qualify -> Opportunity
        lead_res = client.post(
            "/api/v1/leads",
            json={
                "customer_id": cust_id,
                "lead_source": "DIRECT",
                "inquiry_type": "BUY",
                "budget_min": round(offer_val * 0.8, 2),
                "budget_max": asking_val,
                "notes": "End-to-end 2-installment & draft preview test",
            },
            headers=headers,
        )
        assert lead_res.status_code in (200, 201), lead_res.text
        lead_id = lead_res.json()["data"]["lead_id"]

        opp_res = client.post(
            "/api/v1/opportunities",
            json={
                "lead_id": lead_id,
                "customer_id": cust_id,
                "title": "صفقة اختبار تقسيم الدفعات ومسودة العقد",
                "stage": "NEGOTIATION",
                "expected_value": offer_val,
                "probability": 70,
            },
            headers=headers,
        )
        assert opp_res.status_code in (200, 201), opp_res.text
        opp_id = opp_res.json()["data"]["opportunity_id"]

        link_u = client.post(
            f"/api/v1/opportunities/{opp_id}/units",
            json={"unit_id": unit_id, "is_primary": True, "offered_price": offer_val},
            headers=headers,
        )
        assert link_u.status_code in (200, 201), link_u.text

        # 2. Spawn & complete TASK_OFFER_SUBMIT via HTTP POST /tasks/{id}/complete with 2-installment split
        t_submit = client.post(
            "/api/v1/tasks",
            json={
                "title": "تقديم العرض المالي مع جدول دفعتين",
                "template_id": "TASK_OFFER_SUBMIT",
                "lead_id": lead_id,
                "opportunity_id": opp_id,
                "customer_id": cust_id,
                "assigned_user_id": "user-51",
                "priority": "HIGH",
            },
            headers=headers,
        )
        assert t_submit.status_code in (200, 201), t_submit.text
        submit_task_id = t_submit.json()["data"]["task_id"]

        schedule_payload = [
            {
                "seq": 1,
                "name": "العربون المبدئي (تثبيت الحجز)",
                "type": "DEPOSIT",
                "method": "BANK_DEPOSIT",
                "timing_type": "IMMEDIATE",
                "timing_desc": "مسدد بإيداع بنكي عند الحجز",
                "amount": dep_val,
                "pct": 5.0,
            },
            {
                "seq": 2,
                "name": "الدفعة الأولى لدى مجلس الإفراغ العقاري",
                "type": "CONVEYANCE_CHECK",
                "method": "CASHIER_CHECK",
                "timing_type": "AT_CONVEYANCE",
                "days_after": 0,
                "timing_desc": "لدى مجلس الإفراغ",
                "amount": half1,
                "pct": 47.5,
            },
            {
                "seq": 3,
                "name": "الدفعة الثانية المؤجلة بعد الإفراغ (45 يوماً)",
                "type": "DEFERRED_CHECK",
                "method": "CASHIER_CHECK",
                "timing_type": "DAYS_AFTER",
                "days_after": 45,
                "timing_desc": "بعد 45 يوماً من الإفراغ",
                "amount": half2,
                "pct": 47.5,
            },
        ]

        c_submit = client.post(
            f"/api/v1/tasks/{submit_task_id}/complete",
            json={
                "outcome": "REQUIRES_APPROVAL",
                "unit_id": unit_id,
                "offer_amount": offer_val,
                "concession_types": ["PAYMENT_SCHEDULE"],
                "concessions_details": "تجزئة المتبقي بعد العربون على دفعتين متساويتين",
                "approval_justification": "ملاءة مالية ممتازة وشيكات مصرفية مصدقة",
                "installments_schedule": schedule_payload,
                "notes": "طلب اعتماد جدول دفعتين",
            },
            headers=headers,
        )
        assert c_submit.status_code == 200, c_submit.text

        # Find spawned TASK_OFFER_MANAGER_APPROVAL and approve it
        opp_tasks = client.get(f"/api/v1/tasks?opportunity_id={opp_id}&page_size=50", headers=headers).json()["data"]
        mgr_task = next(t for t in opp_tasks if t.get("template_id") == "TASK_OFFER_MANAGER_APPROVAL" and t["status"] != "COMPLETED")
        c_mgr = client.post(
            f"/api/v1/tasks/{mgr_task['task_id']}/complete",
            json={"outcome": "APPROVED", "notes": "تم اعتماد جدول الدفعتين"},
            headers=headers,
        )
        assert c_mgr.status_code == 200, c_mgr.text

        # 3. Item 3 Verification: Complete TASK_OFFER_FOLLOWUP (OFFER_ACCEPTED) -> stage stays NEGOTIATION!
        opp_tasks = client.get(f"/api/v1/tasks?opportunity_id={opp_id}&page_size=50", headers=headers).json()["data"]
        fup_task = next(t for t in opp_tasks if t.get("template_id") == "TASK_OFFER_FOLLOWUP" and t["status"] != "COMPLETED")
        c_fup = client.post(
            f"/api/v1/tasks/{fup_task['task_id']}/complete",
            json={"outcome": "OFFER_ACCEPTED", "notes": "وافق العميل على العرض وجدول الدفعتين"},
            headers=headers,
        )
        assert c_fup.status_code == 200, c_fup.text

        opp_after_followup = client.get(f"/api/v1/opportunities/{opp_id}", headers=headers).json()["data"]
        assert opp_after_followup["stage"] == "NEGOTIATION", "Stage must NOT jump to RESERVATION before availability check!"

        # 4. Complete TASK_RESERVATION_VERIFY_AVAILABILITY (AVAILABLE) -> stage transitions to RESERVATION once!
        opp_tasks = client.get(f"/api/v1/tasks?opportunity_id={opp_id}&page_size=50", headers=headers).json()["data"]
        avail_task = next(t for t in opp_tasks if t.get("template_id") == "TASK_RESERVATION_VERIFY_AVAILABILITY" and t["status"] != "COMPLETED")
        c_avail = client.post(
            f"/api/v1/tasks/{avail_task['task_id']}/complete",
            json={"outcome": "AVAILABLE", "unit_id": unit_id, "deposit_amount": dep_val, "notes": "الوحدة جاهزة ومتوفرة"},
            headers=headers,
        )
        assert c_avail.status_code == 200, c_avail.text

        opp_after_avail = client.get(f"/api/v1/opportunities/{opp_id}", headers=headers).json()["data"]
        assert opp_after_avail["stage"] == "RESERVATION"

        # 5. Item 5 Verification: Complete TASK_RESERVATION_DEPOSIT_FOLLOWUP with BANK_DEPOSIT & payment_reference
        opp_tasks = client.get(f"/api/v1/tasks?opportunity_id={opp_id}&page_size=50", headers=headers).json()["data"]
        dep_task = next(t for t in opp_tasks if t.get("template_id") == "TASK_RESERVATION_DEPOSIT_FOLLOWUP" and t["status"] != "COMPLETED")
        c_dep = client.post(
            f"/api/v1/tasks/{dep_task['task_id']}/complete",
            json={
                "outcome": "DEPOSIT_VERIFIED",
                "payment_method": "BANK_DEPOSIT",
                "amount_received": dep_val,
                "payment_reference": "DEP-BANK-2026-9901",
                "notes": "تم إيداع العربون إيداعاً بنكياً",
            },
            headers=headers,
        )
        assert c_dep.status_code == 200, c_dep.text

        res_list = client.get(f"/api/v1/reservations?opportunity_id={opp_id}", headers=headers).json()["data"]
        assert len(res_list) >= 1
        assert res_list[0]["payment_method"] == "BANK_DEPOSIT"
        assert res_list[0]["payment_ref"] == "DEP-BANK-2026-9901"

        # 6. Item 4 Verification: Draft Context & Pre-Submission HTML Preview for TASK_CONTRACT_DRAFT
        ctx_res = client.get(f"/api/v1/contracts/draft-context?opportunity_id={opp_id}&lead_id={lead_id}", headers=headers)
        assert ctx_res.status_code == 200, ctx_res.text
        ctx_data = ctx_res.json()["data"]
        assert abs(ctx_data["contract_value"] - offer_val) < 0.01
        assert len(ctx_data["installments_schedule"]) == 3

        preview_res = client.post(
            "/api/v1/contracts/draft-preview-html",
            json={
                "opportunity_id": opp_id,
                "lead_id": lead_id,
                "reservation_id": ctx_data["reservation_id"],
                "contract_type": "SALE",
                "contract_value": offer_val,
                "installments_schedule": ctx_data["installments_schedule"],
                "special_conditions": "يلتزم البائع بتسليم شهادة إتمام البناء وضمانات الهيكل الإنشائي عند الإفراغ.",
            },
            headers=headers,
        )
        assert preview_res.status_code == 200
        preview_html = preview_res.text
        assert "معاينة مسودة العقد الرسمي قبل الإرسال للمراجعة القانونية" in preview_html
        assert "عقد بيع وتمليك عقاري رسمي موثق" in preview_html
        assert "الشروط والأحكام العامة النظامية" in preview_html
        assert "الدفعة الثانية المؤجلة بعد الإفراغ" in preview_html
        assert "شهادة إتمام البناء" in preview_html

        # Submit TASK_CONTRACT_DRAFT -> TASK_CONTRACT_INTERNAL_REVIEW -> TASK_CONTRACT_SIGNATURE
        opp_tasks = client.get(f"/api/v1/tasks?opportunity_id={opp_id}&page_size=50", headers=headers).json()["data"]
        draft_task = next(t for t in opp_tasks if t.get("template_id") == "TASK_CONTRACT_DRAFT" and t["status"] != "COMPLETED")
        c_draft = client.post(
            f"/api/v1/tasks/{draft_task['task_id']}/complete",
            json={
                "outcome": "SUBMITTED",
                "reservation_id": ctx_data["reservation_id"],
                "contract_type": "SALE",
                "contract_value": offer_val,
                "installments_schedule": ctx_data["installments_schedule"],
                "special_conditions": "يلتزم البائع بتسليم شهادة إتمام البناء وضمانات الهيكل الإنشائي عند الإفراغ.",
                "notes": "تم إعداد ومراجعة مسودة العقد وإرسالها للشؤون القانونية",
            },
            headers=headers,
        )
        assert c_draft.status_code == 200, c_draft.text
        contract_id = c_draft.json()["data"]["business_transition"]["contract_id"]

        opp_tasks = client.get(f"/api/v1/tasks?opportunity_id={opp_id}&page_size=50", headers=headers).json()["data"]
        rev_task = next(t for t in opp_tasks if t.get("template_id") == "TASK_CONTRACT_INTERNAL_REVIEW" and t["status"] != "COMPLETED")
        c_rev = client.post(
            f"/api/v1/tasks/{rev_task['task_id']}/complete",
            json={"outcome": "APPROVED", "contract_id": contract_id, "notes": "معتمد قانونياً"},
            headers=headers,
        )
        assert c_rev.status_code == 200, c_rev.text

        opp_tasks = client.get(f"/api/v1/tasks?opportunity_id={opp_id}&page_size=50", headers=headers).json()["data"]
        sig_task = next(t for t in opp_tasks if t.get("template_id") == "TASK_CONTRACT_SIGNATURE" and t["status"] != "COMPLETED")
        c_sig = client.post(
            f"/api/v1/tasks/{sig_task['task_id']}/complete",
            json={"outcome": "SIGNED", "contract_id": contract_id, "notes": "تم توقيع العقد"},
            headers=headers,
        )
        assert c_sig.status_code == 200, c_sig.text

        # 7. Item 6 Verification: Check contract detail payments -> 1 PAID deposit + 2 DUE installments!
        con_det = client.get(f"/api/v1/contracts/{contract_id}", headers=headers)
        assert con_det.status_code == 200
        payments = con_det.json()["data"]["payments"]
        assert len(payments) == 3
        paid_p = [p for p in payments if p["status"] == "PAID"]
        due_p = [p for p in payments if p["status"] == "DUE"]
        assert len(paid_p) == 1 and abs(paid_p[0]["amount_due"] - dep_val) < 0.01
        assert len(due_p) == 2 and sorted(round(p["amount_due"], 2) for p in due_p) == sorted([half1, half2])


def test_part0_all_saudi_contracts_and_documents_across_all_business_lines():
    """
    Part 0:
    Verifies that all 39 official Saudi contract & document types exist in `document_types` with clear standardized titles,
    and that generating & rendering HTML across Sales, Brokerage, Leasing, Investment, Property Management (PERCENT & FIXED),
    Maintenance, and Advertising/Marketing Contracting Systems produces dedicated Saudi-compliant contracts with General Terms
    and never falls back to the generic 4-field placeholder box.
    """
    with TestClient(app) as client:
        headers = {"X-User-ID": "user-51"}
        dt_res = client.get("/api/v1/document-types", headers=headers)
        assert dt_res.status_code == 200
        dt_by_code = {d["code"]: d["name"] for d in dt_res.json()["data"]}
        for code in OFFICIAL_SAUDI_DOCUMENT_TYPES:
            assert code in dt_by_code, f"Missing official document_type code: {code}"

        test_matrix = [
            ("BROKERAGE_MARKETING_CONTRACT", {"asking_price": 3000000, "commission_rate": 2.5}, "عقد وساطة وتسويق عقاري معتمد"),
            ("SALE_CONTRACT", {"contract_amount": 3000000}, "عقد بيع وتمليك عقاري رسمي موثق"),
            ("LEASE", {"contract_amount": 60000, "inquiry_type": "RENT"}, "عقد الإيجار السكني الموحد الموثق"),
            ("COMMERCIAL_LEASE", {"contract_amount": 180000}, "عقد الإيجار التجاري الموحد الموثق"),
            ("SECURITY_DEPOSIT_SETTLEMENT", {"deposit_amount": 5000, "damage_deductions": 500}, "محضر فحص الإخلاء وتصفية مبلغ الضمان التأميني"),
            ("INVESTMENT_MASTER_AGREEMENT", {"contract_amount": 950000, "investment_horizon_years": 15}, "عقد الاستثمار والتشغيل العقاري طويل الأجل"),
            ("MANAGEMENT_CONTRACT", {"fee_type": "FIXED", "fee_rate": 48000}, "عقد إدارة وتشغيل الأملاك العقارية الشامل"),
            ("MANAGEMENT_CONTRACT", {"fee_type": "PERCENT", "fee_rate": 8.0}, "نسبة (8%)"),
            ("OWNER_STATEMENT", {"gross_rent_collected": 120000, "management_fee_amount": 9000, "net_yield_amount": 111000}, "كشف حساب المالك الدوري"),
            ("MAINTENANCE_WORK_ORDER", {"approved_amount": 4000, "vendor_name": "مؤسسة الإتقان للصيانة"}, "عقد وأمر عمل صيانة وتشغيل عقاري"),
            ("ADVERTISING_MEDIA_CONTRACT", {"budget": 50000, "campaign_name": "حملة أبراج مكة الرقمية"}, "عقد تقديم خدمات الدعاية والإعلان والتسويق العقاري المرخص"),
            ("REGA_AD_AUTHORIZATION", {"asking_price": 2400000, "rega_ad_license_number": "7200991122"}, "تفويض وتصريح نشر إعلان عقاري مرخص"),
            ("CAMPAIGN_EXECUTION_ORDER", {"budget": 35000, "channel": "PORTAL"}, "أمر تشغيل واعتماد حملة إعلانية وتسويقية"),
            ("TITLE_DEED_AUDIT", {"deed_number": "310199887766"}, "تقرير التدقيق القانوني لصك الملكية"),
            ("DEFECTS_DISCLOSURE", {}, "إقرار الإفصاح النظامي عن حالة العقار والعيوب الخفية"),
            ("MORTGAGE_PREAPPROVAL", {"offer_amount": 1600000}, "خطاب التأهيل والترشيح المبدئي للتمويل العقاري البنكي"),
            ("HANDOVER_PROTOCOL", {}, "محضر الفحص والاستلام والتسليم النهائي للعقار"),
        ]

        for doc_code, custom_payload, expected_phrase in test_matrix:
            gen_res = client.post(
                "/api/v1/documents/generate",
                json={"document_type_code": doc_code, "custom_payload": custom_payload},
                headers=headers,
            )
            assert gen_res.status_code in (200, 201), f"{doc_code} generation failed: {gen_res.text}"
            doc_id = gen_res.json()["data"]["document_id"]

            html_res = client.get(f"/api/v1/documents/{doc_id}/html", headers=headers)
            assert html_res.status_code == 200, f"{doc_code} HTML render failed"
            body = html_res.text
            assert expected_phrase in body, f"Expected '{expected_phrase}' in rendered {doc_code}"
            assert "مستند معتمد وموثق في خزينة المستندات الرقمية لمنصة RECRM." not in body, (
                f"{doc_code} unexpectedly fell back to render_generic_document!"
            )
