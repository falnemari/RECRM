"""
اختبار تكاملي شامل ومستقل (Self-Contained) على قاعدة الاختبارات redb لتأجير حزمة من
3 عيادات طبية ضمن عقد إيجار تجاري موحد واحد، والتحقق من:
  1. التوجيه وتعيين الوسيط وتأهيل الطلب ومطابقة الوحدات الثلاث.
  2. جدولة المعاينة الميدانية الجماعية وتقرير المعاينة بالسقف المجمّع (166,500 ر.س).
  3. إبرام العقد التجاري الموحد وتحويل كافة الوحدات الثلاث إلى RENTED ووثيقة العقد.
  4. التوليد التلقائي لمهمة تسليم الوحدات للوسيط (TASK_CONTRACT_HANDOVER) ومهمة العمولة (TASK_COMMISSION_SETTLEMENT).
  5. تحصيل الفواتير النظامية، واعتماد وصرف عمولة الوسيط (تحديث جدول commissions إلى PAID وسند الصرف المفصل).
  6. تنفيذ مهمة تسليم الوحدات والمفاتيح من الوسيط وإصدار محضر التسليم الرسمي (HANDOVER_PROTOCOL).
  7. تحصيل القسط الأول وإخلاء الوحدات الثلاث عند انتهاء العقد.
"""
from fastapi.testclient import TestClient
from app.main import app


def _get_or_create_three_available_units(client: TestClient, headers: dict) -> list[str]:
    units_all = client.get("/api/v1/units?page_size=250", headers=headers).json()["data"]
    avail = [
        u["unit_id"]
        for u in units_all
        if u.get("building_id") == "building-201" and u.get("status") == "AVAILABLE"
    ]
    while len(avail) < 3:
        idx = len(units_all) + len(avail) + 1
        r_u = client.post(
            "/api/v1/units",
            json={
                "project_id": "project-347",
                "building_id": "building-201",
                "property_type_id": "property_type-2",
                "unit_number": f"347-TST-{idx}",
                "floor_no": 2,
                "area_sqm": 100.0,
                "rent_price": 55500.0,
                "status": "AVAILABLE",
            },
            headers=headers,
        )
        assert r_u.status_code in (200, 201), r_u.text
        avail.append(r_u.json()["data"]["unit_id"])
    return avail[:3]


def test_multi_unit_single_contract_tenancy_full_admin_and_financial_lifecycle():
    headers = {"X-User-ID": "user-51"}

    with TestClient(app) as client:
        unit_ids = _get_or_create_three_available_units(client, headers)
        for uid in unit_ids:
            u_res = client.get(f"/api/v1/units/{uid}", headers=headers)
            assert u_res.status_code == 200
            assert u_res.json()["data"]["status"] == "AVAILABLE"

        # 0. Create fresh multi-unit RENT lead routed via TASK_LEAD_ASSIGN -> Broker user-43
        r_lead = client.post(
            "/api/v1/leads",
            json={
                "customer_id": "customer-1798",
                "inquiry_type": "RENT",
                "preferred_city_id": "city-10",
                "project_id": "project-347",
                "building_id": "building-201",
                "unit_id": unit_ids[0],
                "unit_ids": unit_ids,
                "budget_min": 55000.0,
                "budget_max": 167000.0,
                "notes": "اختبار شامل لاستئجار 3 عيادات بالدور الأول بعقد موحد",
            },
            headers=headers,
        )
        assert r_lead.status_code in (200, 201), r_lead.text
        lead_id = r_lead.json()["data"]["lead_id"]

        # Assign to Broker user-43 (Ibrahim Alnemari)
        lead_tasks = client.get(f"/api/v1/tasks?lead_id={lead_id}&page_size=50", headers=headers).json()["data"]
        assign_task = next(t for t in lead_tasks if t["template_id"] == "TASK_LEAD_ASSIGN" and t["status"] in ("PENDING", "OPEN"))
        r_assign = client.post(
            f"/api/v1/tasks/{assign_task['task_id']}/complete",
            json={"outcome": "RENT", "assigned_user_id": "user-43", "branch_id": "branch-4", "notes": "تعيين وسيط التأجير"},
            headers=headers,
        )
        assert r_assign.status_code == 200, r_assign.text

        # Qualify Lead -> Opportunity
        lead_tasks = client.get(f"/api/v1/tasks?lead_id={lead_id}&page_size=50", headers=headers).json()["data"]
        qual_task = next(t for t in lead_tasks if t["template_id"] == "TASK_RENT_LEAD_CONTACT_QUALIFY" and t["status"] in ("PENDING", "OPEN"))
        r_qual = client.post(
            f"/api/v1/tasks/{qual_task['task_id']}/complete",
            json={"outcome": "CONTACTED_QUALIFIED", "inquiry_type": "RENT", "budget_min": 55000.0, "budget_max": 167000.0},
            headers={"X-User-ID": "user-43"},
        )
        assert r_qual.status_code == 200, r_qual.text

        # Match 3 Units
        lead_tasks = client.get(f"/api/v1/tasks?lead_id={lead_id}&page_size=50", headers=headers).json()["data"]
        match_task = next(t for t in lead_tasks if "MATCH" in t["template_id"] and t["status"] in ("PENDING", "OPEN"))
        opp_id = match_task["opportunity_id"]
        r_match = client.post(
            f"/api/v1/tasks/{match_task['task_id']}/complete",
            json={"outcome": "MATCHED", "unit_ids": unit_ids},
            headers={"X-User-ID": "user-43"},
        )
        assert r_match.status_code == 200, r_match.text

        # 1. Schedule Multi-Unit Viewing
        lead_tasks = client.get(f"/api/v1/tasks?lead_id={lead_id}&page_size=50", headers=headers).json()["data"]
        sched_task = next(t for t in lead_tasks if t["template_id"] == "TASK_VIEWING_SCHEDULE" and t["status"] in ("PENDING", "OPEN"))
        r_sched = client.post(
            f"/api/v1/tasks/{sched_task['task_id']}/complete",
            json={
                "outcome": "SCHEDULED",
                "unit_id": unit_ids[0],
                "unit_ids": unit_ids,
                "scheduled_start": "2026-12-26T16:00:00+03:00",
                "viewing_duration_minutes": 60,
                "location_notes": "معاينة جماعية للعيادات الثلاث بالدور الأول",
            },
            headers={"X-User-ID": "user-43"},
        )
        assert r_sched.status_code == 200, r_sched.text
        v_row = client.get(f"/api/v1/viewings?opportunity_id={opp_id}", headers=headers).json()["data"][0]
        assert v_row["units_count"] == 3

        # 2. Viewing Report with Combined Ceiling (166,500 SAR)
        lead_tasks = client.get(f"/api/v1/tasks?lead_id={lead_id}&page_size=50", headers=headers).json()["data"]
        rep_task = next(
            t for t in lead_tasks
            if t["template_id"] in ("TASK_VIEWING_REPORT", "TASK_RENT_VIEWING_FOLLOW_UP") and t["status"] in ("PENDING", "OPEN")
        )
        assert client.post(
            f"/api/v1/tasks/{rep_task['task_id']}/complete",
            json={"outcome": "INTERESTED", "offer_amount": 180000.0},
            headers={"X-User-ID": "user-43"},
        ).status_code == 400

        r_rep = client.post(
            f"/api/v1/tasks/{rep_task['task_id']}/complete",
            json={"outcome": "INTERESTED", "unit_ids": unit_ids, "offer_amount": 166500.0},
            headers={"X-User-ID": "user-43"},
        )
        assert r_rep.status_code == 200, r_rep.text

        # 3. Execute Unified Commercial Tenancy for all 3 units
        lead_tasks = client.get(f"/api/v1/tasks?lead_id={lead_id}&page_size=50", headers=headers).json()["data"]
        ten_task = next(t for t in lead_tasks if t["template_id"] == "TASK_RENT_PREPARE_TENANCY" and t["status"] in ("PENDING", "OPEN"))
        ejar_no = "EJR-202612-9951"
        r_ten = client.post(
            f"/api/v1/tasks/{ten_task['task_id']}/complete",
            json={
                "outcome": "AGREEMENT_EXECUTED",
                "unit_ids": unit_ids,
                "ejar_contract_number": ejar_no,
                "contract_type": "COMMERCIAL",
                "start_date": "2027-01-01",
                "end_date": "2027-12-31",
                "rent_amount": 166500.0,
                "deposit_amount": 5000.0,
                "payment_frequency": "SEMI_ANNUAL",
                "custom_installments": [
                    {"due_date": "2027-01-01", "amount": 83250.0},
                    {"due_date": "2027-07-01", "amount": 83250.0},
                ],
                "installments_count": 2,
            },
            headers={"X-User-ID": "user-43"},
        )
        assert r_ten.status_code == 200, r_ten.text
        tenancy_id = r_ten.json()["data"]["business_transition"]["tenancy_id"]

        # Verify ALL 3 units are RENTED
        for uid in unit_ids:
            assert client.get(f"/api/v1/units/{uid}", headers=headers).json()["data"]["status"] == "RENTED"

        # Verify BOTH TASK_COMMISSION_SETTLEMENT (for Accountant) AND TASK_CONTRACT_HANDOVER (for Broker user-43) spawned!
        lead_tasks = client.get(f"/api/v1/tasks?lead_id={lead_id}&page_size=50", headers=headers).json()["data"]
        comm_task = next(t for t in lead_tasks if t["template_id"] == "TASK_COMMISSION_SETTLEMENT" and t["status"] in ("PENDING", "OPEN"))
        handover_task = next(t for t in lead_tasks if t["template_id"] == "TASK_CONTRACT_HANDOVER" and t["status"] in ("PENDING", "OPEN"))
        assert handover_task["assigned_user_id"] == "user-43"
        assert "3 وحدات" in handover_task["title"]

        # 4. Collect Statutory Fee Invoices
        invs = client.get(f"/api/v1/invoices?opportunity_id={opp_id}", headers=headers).json()["data"]
        for inv in invs:
            assert client.post(
                f"/api/v1/invoices/{inv['invoice_id']}/collect",
                json={"payment_method": "BANK_TRANSFER", "payment_reference": f"REF-{inv['invoice_id']}"},
                headers=headers,
            ).status_code == 200

        # 5. Complete TASK_COMMISSION_SETTLEMENT with full financial payout audit fields
        r_comm = client.post(
            f"/api/v1/tasks/{comm_task['task_id']}/complete",
            json={
                "outcome": "APPROVED",
                "commission_amount": 1040.62,
                "payout_date": "2026-12-26",
                "payment_method": "BANK_TRANSFER",
                "bank_name": "مصرف الراجحي",
                "iban": "SA0380000000608010167519",
                "fal_license_number": "1200018890",
                "journal_reference": "JV-2026-9951",
                "notes": "تم تدقيق المعادلة وتأكيد تحصيل السعي وتحويل عمولة الوسيط",
            },
            headers={"X-User-ID": "user-19"},
        )
        assert r_comm.status_code == 200, r_comm.text

        # Verify commissions table row transitioned to PAID (not stuck on PENDING!)
        comms_list = client.get(f"/api/v1/commissions?opportunity_id={opp_id}", headers=headers).json()["data"]
        assert len(comms_list) == 1
        assert comms_list[0]["status"] == "PAID"
        assert abs(float(comms_list[0]["amount"]) - 1040.62) < 0.01

        # Verify Commission Settlement Voucher HTML contains broker name, journal ref, and deal math
        docs = client.get(f"/api/v1/documents?opportunity_id={opp_id}&page_size=30", headers=headers).json()["data"]
        comm_doc = next(d for d in docs if comms_list[0]["commission_id"] in (d.get("file_name") or ""))
        comm_html = client.get(f"/api/v1/documents/{comm_doc['document_id']}/html", headers=headers).text
        assert "Ibrahim Alnemari" in comm_html
        assert "JV-2026-9951" in comm_html
        assert "166,500.00" in comm_html

        # 6. Complete TASK_CONTRACT_HANDOVER by Broker user-43 and verify HANDOVER_PROTOCOL document
        r_ho = client.post(
            f"/api/v1/tasks/{handover_task['task_id']}/complete",
            json={
                "outcome": "HANDED_OVER",
                "handover_date": "2026-12-26",
                "keys_handed_count": 6,
                "electricity_meter_reading": "ELC-347-F1-01/02/03",
                "water_meter_reading": "WTR-347-F1-MAIN",
                "inspection_condition": "العيادات الثلاث مفحوصة وجاهزة للتشغيل الطبي",
                "notes": "تم تسليم المفاتيح والمخططات للمستأجر",
            },
            headers={"X-User-ID": "user-43"},
        )
        assert r_ho.status_code == 200, r_ho.text

        docs_after = client.get(f"/api/v1/documents?opportunity_id={opp_id}&page_size=30", headers=headers).json()["data"]
        ho_doc = next(d for d in docs_after if "محضر_استلام_وتسليم_الوحدات" in (d.get("file_name") or ""))
        ho_html = client.get(f"/api/v1/documents/{ho_doc['document_id']}/html", headers=headers).text
        assert "6" in ho_html
        assert "ELC-347-F1-01/02/03" in ho_html
        assert "3 وحدات" in ho_html

        # 7. Expire Tenancy -> All 3 units return to AVAILABLE
        assert client.patch(f"/api/v1/tenancies/{tenancy_id}?status=EXPIRED", headers=headers).status_code == 200
        for uid in unit_ids:
            assert client.get(f"/api/v1/units/{uid}", headers=headers).json()["data"]["status"] == "AVAILABLE"


def test_viewing_report_subset_two_of_three_units_recalculates_all_collected_amounts():
    """
    التحقق من سيناريو معاينة 3 وحدات عقارية (166,500 ر.س) ثم رغبة العميل عند مهمة
    (المعاينة — رفع تقرير وتقييم الزيارة TASK_VIEWING_REPORT) في استئجار وحدتين فقط (111,000 ر.س):
      1. الاحتفاظ بسجل المعاينة التاريخي للوحدات الثلاث في viewing_units مع توثيق استبعاد الوحدة الثالثة.
      2. تقليص opportunity_units إلى الوحدتين المختارتين فقط وتحديث expected_value إلى 111,000 ر.س.
      3. تأجير الوحدتين المختارتين فقط (RENTED) وبقاء الوحدة الثالثة متاحة (AVAILABLE).
      4. احتساب كافة المبالغ المحصلة على أساس الوحدتين فقط:
         - الأقساط الإيجارية: 55,500 × 2 = 111,000 ر.س
         - فاتورة السعي النظامية (2.5% + ضريبة 15%): 2,775 + 416.25 = 3,191.25 ر.س
         - عمولة الوسيط (25% من صافي السعي): 693.75 ر.س
    """
    headers = {"X-User-ID": "user-51"}

    with TestClient(app) as client:
        inspected_ids = _get_or_create_three_available_units(client, headers)
        selected_two_ids = inspected_ids[:2]
        excluded_id = inspected_ids[2]
        for uid in inspected_ids:
            assert client.get(f"/api/v1/units/{uid}", headers=headers).json()["data"]["status"] == "AVAILABLE"

        r_lead = client.post(
            "/api/v1/leads",
            json={
                "customer_id": "customer-18",
                "inquiry_type": "RENT",
                "preferred_city_id": "city-10",
                "project_id": "project-347",
                "building_id": "building-201",
                "unit_id": inspected_ids[0],
                "unit_ids": inspected_ids,
                "budget_min": 55500.0,
                "budget_max": 166500.0,
                "notes": "معاينة 3 وحدات واختيار وحدتين فقط بعد الزيارة",
            },
            headers=headers,
        )
        assert r_lead.status_code in (200, 201), r_lead.text
        lead_id = r_lead.json()["data"]["lead_id"]

        # Assign -> Qualify -> Match all 3 -> Schedule Viewing for all 3
        lead_tasks = client.get(f"/api/v1/tasks?lead_id={lead_id}&page_size=50", headers=headers).json()["data"]
        assign_task = next(t for t in lead_tasks if t["template_id"] == "TASK_LEAD_ASSIGN" and t["status"] in ("PENDING", "OPEN"))
        assert client.post(
            f"/api/v1/tasks/{assign_task['task_id']}/complete",
            json={"outcome": "RENT", "assigned_user_id": "user-43", "branch_id": "branch-4"},
            headers=headers,
        ).status_code == 200

        lead_tasks = client.get(f"/api/v1/tasks?lead_id={lead_id}&page_size=50", headers=headers).json()["data"]
        qual_task = next(t for t in lead_tasks if t["template_id"] == "TASK_RENT_LEAD_CONTACT_QUALIFY" and t["status"] in ("PENDING", "OPEN"))
        assert client.post(
            f"/api/v1/tasks/{qual_task['task_id']}/complete",
            json={"outcome": "CONTACTED_QUALIFIED", "inquiry_type": "RENT", "budget_min": 55500.0, "budget_max": 166500.0},
            headers={"X-User-ID": "user-43"},
        ).status_code == 200

        lead_tasks = client.get(f"/api/v1/tasks?lead_id={lead_id}&page_size=50", headers=headers).json()["data"]
        match_task = next(t for t in lead_tasks if "MATCH" in t["template_id"] and t["status"] in ("PENDING", "OPEN"))
        opp_id = match_task["opportunity_id"]
        assert client.post(
            f"/api/v1/tasks/{match_task['task_id']}/complete",
            json={"outcome": "MATCHED", "unit_ids": inspected_ids},
            headers={"X-User-ID": "user-43"},
        ).status_code == 200

        lead_tasks = client.get(f"/api/v1/tasks?lead_id={lead_id}&page_size=50", headers=headers).json()["data"]
        sched_task = next(t for t in lead_tasks if t["template_id"] == "TASK_VIEWING_SCHEDULE" and t["status"] in ("PENDING", "OPEN"))
        assert client.post(
            f"/api/v1/tasks/{sched_task['task_id']}/complete",
            json={
                "outcome": "SCHEDULED",
                "unit_id": inspected_ids[0],
                "unit_ids": inspected_ids,
                "scheduled_start": "2026-12-26T14:00:00+03:00",
                "viewing_duration_minutes": 45,
            },
            headers={"X-User-ID": "user-43"},
        ).status_code == 200

        # At TASK_VIEWING_REPORT: Reject offer > 2 selected units' ceiling (111,000 SAR)
        lead_tasks = client.get(f"/api/v1/tasks?lead_id={lead_id}&page_size=50", headers=headers).json()["data"]
        rep_task = next(
            t for t in lead_tasks
            if t["template_id"] in ("TASK_VIEWING_REPORT", "TASK_RENT_VIEWING_FOLLOW_UP") and t["status"] in ("PENDING", "OPEN")
        )
        assert client.post(
            f"/api/v1/tasks/{rep_task['task_id']}/complete",
            json={"outcome": "INTERESTED", "unit_ids": selected_two_ids, "offer_amount": 166500.0},
            headers={"X-User-ID": "user-43"},
        ).status_code == 400

        # Complete TASK_VIEWING_REPORT selecting ONLY 2 units (111,000 SAR)
        r_rep = client.post(
            f"/api/v1/tasks/{rep_task['task_id']}/complete",
            json={
                "outcome": "INTERESTED",
                "unit_id": selected_two_ids[0],
                "unit_ids": selected_two_ids,
                "selected_unit_ids": selected_two_ids,
                "offer_amount": 111000.0,
                "notes": "العميل رغب في استئجار وحدتين فقط بعد معاينة الثلاث وحدات",
            },
            headers={"X-User-ID": "user-43"},
        )
        assert r_rep.status_code == 200, r_rep.text

        # 1. Historical viewing record still preserves all 3 inspected units + selection audit note
        v_after = client.get(f"/api/v1/viewings?opportunity_id={opp_id}", headers=headers).json()["data"][0]
        assert v_after["units_count"] == 3
        assert "2 من أصل 3" in (v_after.get("notes") or "")

        # 2. Opportunity units narrowed strictly to the 2 selected units & expected_value == 111,000
        opp_units_after = client.get(f"/api/v1/sales/opportunities/{opp_id}/units", headers=headers).json()["data"]
        assert sorted([u["unit_id"] for u in opp_units_after]) == sorted(selected_two_ids)
        opp_after = client.get(f"/api/v1/opportunities/{opp_id}", headers=headers).json()["data"]
        assert abs(float(opp_after["expected_value"]) - 111000.0) < 0.01

        # 3. Complete TASK_RENT_PREPARE_TENANCY relying on the narrowed deal scope (2 units, 111,000 SAR, 2 installments)
        lead_tasks = client.get(f"/api/v1/tasks?lead_id={lead_id}&page_size=50", headers=headers).json()["data"]
        ten_task = next(t for t in lead_tasks if t["template_id"] == "TASK_RENT_PREPARE_TENANCY" and t["status"] in ("PENDING", "OPEN"))
        r_ten = client.post(
            f"/api/v1/tasks/{ten_task['task_id']}/complete",
            json={
                "outcome": "AGREEMENT_EXECUTED",
                "ejar_contract_number": "EJR-202612-2202",
                "contract_type": "COMMERCIAL",
                "start_date": "2027-01-01",
                "end_date": "2027-12-31",
                "payment_frequency": "SEMI_ANNUAL",
                "installments_count": 2,
                "deposit_amount": 0.0,
            },
            headers={"X-User-ID": "user-43"},
        )
        assert r_ten.status_code == 200, r_ten.text
        ten_data = r_ten.json()["data"]["business_transition"]
        tenancy_id = ten_data["tenancy_id"]
        assert ten_data["units_count"] == 2
        assert abs(float(ten_data["tenancy"]["rent_amount"]) - 111000.0) < 0.01
        assert [float(i["amount_due"]) for i in ten_data["installments"]] == [55500.0, 55500.0]

        # Selected 2 units are RENTED, excluded 3rd unit stays AVAILABLE!
        for uid in selected_two_ids:
            assert client.get(f"/api/v1/units/{uid}", headers=headers).json()["data"]["status"] == "RENTED"
        assert client.get(f"/api/v1/units/{excluded_id}", headers=headers).json()["data"]["status"] == "AVAILABLE"

        # 4. Verify all collected amounts (Brokerage Invoice = 3,191.25 SAR, Broker Commission = 693.75 SAR, Handover = 2 units)
        invs = client.get(f"/api/v1/invoices?opportunity_id={opp_id}", headers=headers).json()["data"]
        cust_inv = next(i for i in invs if i["payer_type"] == "CUSTOMER")
        assert abs(float(cust_inv["subtotal"]) - 2775.0) < 0.01
        assert abs(float(cust_inv["vat_amount"]) - 416.25) < 0.01
        assert abs(float(cust_inv["total_amount"]) - 3191.25) < 0.01

        comms = client.get(f"/api/v1/commissions?opportunity_id={opp_id}", headers=headers).json()["data"]
        assert len(comms) == 1
        assert abs(float(comms[0]["gross_deal_value"]) - 111000.0) < 0.01
        assert abs(float(comms[0]["amount"]) - 693.75) < 0.01

        lead_tasks = client.get(f"/api/v1/tasks?lead_id={lead_id}&page_size=50", headers=headers).json()["data"]
        handover_task = next(t for t in lead_tasks if t["template_id"] == "TASK_CONTRACT_HANDOVER" and t["status"] in ("PENDING", "OPEN"))
        assert "2 وحدات" in handover_task["title"]

        # Clean up tenancy back to AVAILABLE on redb
        assert client.patch(f"/api/v1/tenancies/{tenancy_id}?status=EXPIRED", headers=headers).status_code == 200
        for uid in inspected_ids:
            assert client.get(f"/api/v1/units/{uid}", headers=headers).json()["data"]["status"] == "AVAILABLE"
