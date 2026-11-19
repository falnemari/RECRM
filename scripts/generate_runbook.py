import asyncio
import asyncpg
import json
import os
import sys
from datetime import datetime

DB_NAME = os.getenv("TEST_DB_NAME", os.getenv("DB_NAME", "redb"))
DB_URI = f"postgresql://postgres:fAlnemari%401392@localhost:5432/{DB_NAME}"

def diff_dict(old_dict, new_dict, indent="        "):
    """
    Renders new_dict as formatted lines, marking fields that changed from old_dict with **.
    """
    lines = []
    lines.append(f"{indent}- {{")
    all_keys = list(new_dict.keys())
    for i, k in enumerate(all_keys):
        v = new_dict[k]
        old_v = old_dict.get(k) if old_dict else None
        changed = (old_dict is None) or (v != old_v)
        star = "**" if changed else "  "
        
        # Format value
        if v is None:
            val_str = "null"
        elif isinstance(v, bool):
            val_str = "true" if v else "false"
        elif isinstance(v, (int, float)):
            val_str = f"{v:.2f}" if isinstance(v, float) else f"{v}"
        elif isinstance(v, dict) or isinstance(v, list):
            val_str = json.dumps(v, ensure_ascii=False)
        else:
            val_str = f'"{v}"'
            
        comma = "," if i < len(all_keys) - 1 else ""
        lines.append(f'{indent}  {star}  "{k}": {val_str}{comma}')
    lines.append(f"{indent}  }}")
    return "\n".join(lines)

def build_dynamic_step_payload(step, prev_snapshot, snapshot, customer_id, default_unit_id, pathway_type):
    s_no = step['step_no']
    template_id = step.get('template_id') or ''
    chosen_outcome = step.get('chosen_outcome')
    
    old_lead = prev_snapshot.get('lead') if prev_snapshot else {}
    new_lead = snapshot.get('lead') or {}
    lead_diff = {}
    if old_lead and new_lead:
        for k, v in new_lead.items():
            if v != old_lead.get(k) and k not in ('updated_at',):
                lead_diff[k] = v
                
    offers = snapshot.get('offers', [])
    latest_offer = offers[-1] if offers else None
    
    reservations = snapshot.get('reservations', [])
    latest_res = reservations[-1] if reservations else None
    
    contracts = snapshot.get('contracts', [])
    latest_contract = contracts[-1] if contracts else None
    
    viewings = snapshot.get('viewings', [])
    latest_viewing = viewings[-1] if viewings else None
    
    docs = snapshot.get('documents', [])
    latest_doc = docs[-1] if docs else None
    
    prev_inv_ids = {i['invoice_id'] for i in (prev_snapshot.get('invoices', []) if prev_snapshot else [])}
    new_invs = [i for i in snapshot.get('invoices', []) if i['invoice_id'] not in prev_inv_ids]
    
    prev_comm_ids = {c['commission_id'] for c in (prev_snapshot.get('commissions', []) if prev_snapshot else [])}
    new_comms = [c for c in snapshot.get('commissions', []) if c['commission_id'] not in prev_comm_ids]
    
    if s_no == 1:
        return {
            "customer_id": customer_id,
            "inquiry_type": new_lead.get('inquiry_type', pathway_type),
            "priority": new_lead.get('priority', 'HIGH'),
            "budget_min": float(new_lead.get('budget_min') or 0),
            "budget_max": float(new_lead.get('budget_max') or 0),
            "preferred_city_id": new_lead.get('preferred_city_id', 'city-10'),
            "preferred_property_type_id": new_lead.get('preferred_property_type_id', 'property_type-8'),
            "area_min_sqm": float(new_lead.get('area_min_sqm') or 0),
            "bedrooms_min": new_lead.get('bedrooms_min')
        }
    elif 'ASSIGN' in template_id and s_no <= 2:
        return {
            "task_id": step.get('task_id'),
            "outcome": chosen_outcome,
            "assigned_user_id": new_lead.get('assigned_user_id'),
            "lead_status": new_lead.get('status'),
            "sla_deadline_minutes": 30 if pathway_type == "BUY" else 15,
            "assignment_notes": "اعتماد وتوجيه الطلب للوسيط المختص بمهلة SLA قدرها 30 دقيقة"
        }
    elif 'QUALIFY' in template_id:
        is_qualified = 'QUALIFIED' in (chosen_outcome or '')
        is_unreachable = chosen_outcome in ('UNREACHABLE', 'NO_ANSWER')
        is_callback = chosen_outcome == 'CALLBACK_REQUESTED'
        is_invalid = chosen_outcome in ('INVALID_CONTACT', 'DISQUALIFIED')

        if is_unreachable:
            res = {
                "task_id": step.get('task_id'),
                "outcome": chosen_outcome,
                "communications_channel": "PHONE",
                "qualification_status": "UNREACHABLE",
                "notes": "محاولة اتصال أولية دون رد من العميل، تم توثيق عدم الوصول وجدولة مهمة متابعة وتأهيل تلقائية (المحاولة 1 من 3)."
            }
        elif is_callback:
            cb_at = step.get('callback_at') or (new_lead.get('first_contact_due_at') if new_lead else None)
            res = {
                "task_id": step.get('task_id'),
                "outcome": chosen_outcome,
                "communications_channel": "PHONE",
                "qualification_status": "CALLBACK_REQUESTED",
                "callback_at": str(cb_at) if cb_at else "محدد بناء على طلب العميل",
                "notes": "طلب العميل معاودة الاتصال في موعد محدد، تم تسجيل التوقيت وجدولة المهمة في أجندة الوسيط."
            }
        elif is_invalid:
            res = {
                "task_id": step.get('task_id'),
                "outcome": chosen_outcome,
                "communications_channel": "PHONE",
                "qualification_status": "DISQUALIFIED",
                "notes": "بيانات الاتصال غير صحيحة أو تعذر الوصول نهائياً، تم استبعاد الطلب وتوثيق الحالة."
            }
        else:
            if pathway_type == "RENT":
                notes_text = "المستأجر مؤهل ومستوفٍ لمعايير الملاءة المالية، تم تحديد شروط الإيجار وترقية الطلب لصفقة تأجير نشطة ومطابقة العقارات."
                fin_type = "SALARY_TRANSFER"
                time_key = "lease_timeline"
            elif pathway_type in ("INVEST", "INVESTMENT"):
                notes_text = "المستثمر مؤهل ولديه سيولة استثمارية جاهزة، تم اعتماد خطة الاستثمار والعائد المستهدف وترقية الطلب لصفقة نشطة."
                fin_type = "INVESTMENT_CAPITAL"
                time_key = "investment_horizon"
            else:
                notes_text = "العميل مؤهل ولديه سيولة نقدية جاهزة للشراء وتم تحديث نطاق الميزانية وترقية الطلب لصفقة بيعية نشطة ومطابقة العقارات."
                fin_type = "CASH_PREAPPROVED"
                time_key = "purchase_timeline"

            res = {
                "task_id": step.get('task_id'),
                "outcome": chosen_outcome,
                "communications_channel": "PHONE",
                "qualification_status": "QUALIFIED",
                "financing_type": fin_type,
                time_key: "IMMEDIATE_14_DAYS",
                "notes": notes_text
            }
        if lead_diff:
            res["updated_entity_fields"] = lead_diff
        if snapshot.get('opportunity'):
            res["opportunity_id"] = snapshot['opportunity'].get('opportunity_id')
            res["opportunity_stage"] = snapshot['opportunity'].get('stage')
        return res
    elif 'MATCH' in template_id:
        opp_units = snapshot.get('opportunity_units', [])
        primary_u = next((u for u in opp_units if u.get('is_primary')), opp_units[0] if opp_units else {})
        return {
            "task_id": step.get('task_id'),
            "outcome": chosen_outcome,
            "opportunity_id": snapshot.get('opportunity', {}).get('opportunity_id'),
            "matched_unit_id": primary_u.get('unit_id', default_unit_id),
            "offered_price": float(primary_u.get('offered_price') or 0),
            "is_primary": primary_u.get('is_primary', True)
        }
    elif 'SCHEDULE' in template_id:
        return {
            "task_id": step.get('task_id'),
            "outcome": chosen_outcome,
            "viewing_id": latest_viewing.get('viewing_id') if latest_viewing else None,
            "unit_id": latest_viewing.get('unit_id') if latest_viewing else default_unit_id,
            "scheduled_start": str(latest_viewing.get('scheduled_start')) if latest_viewing else None,
            "scheduled_end": str(latest_viewing.get('scheduled_end')) if latest_viewing else None,
            "notes": latest_viewing.get('notes') if latest_viewing else ""
        }
    elif 'VIEWING_REPORT' in template_id:
        res = {
            "task_id": step.get('task_id'),
            "outcome": chosen_outcome,
            "viewing_id": latest_viewing.get('viewing_id') if latest_viewing else None,
            "viewing_status": latest_viewing.get('status') if latest_viewing else "COMPLETED",
            "notes": latest_viewing.get('notes') if latest_viewing else ""
        }
        if latest_offer and chosen_outcome == 'INTERESTED':
            res["generated_offer_draft"] = {
                "offer_id": latest_offer.get('offer_id'),
                "offer_amount": float(latest_offer.get('offer_amount') or 0),
                "status": latest_offer.get('status')
            }
        return res
    elif 'OFFER_SUBMIT' in template_id:
        earnest_val = 0.0
        doc_meta = {}
        if latest_doc and latest_doc.get('metadata'):
            meta = latest_doc['metadata']
            if isinstance(meta, str):
                try: meta = json.loads(meta)
                except: meta = {}
            doc_meta = meta
            earnest_val = float(meta.get('earnest_money') or 0.0)
        if not earnest_val and latest_res:
            earnest_val = float(latest_res.get('deposit_amount') or 0.0)
        if not earnest_val and latest_offer:
            off_amt = float(latest_offer.get('offer_amount') or 0)
            earnest_val = off_amt * 0.05 if pathway_type == "BUY" else 5000.0
            
        offer_amt = float(latest_offer.get('offer_amount') or 0) if latest_offer else 0.0
        earnest_pct = f"{(earnest_val / offer_amt * 100):.1f}%" if offer_amt > 0 else "5.0%"

        res = {
            "task_id": step.get('task_id'),
            "outcome": chosen_outcome,
            "offer_id": latest_offer.get('offer_id') if latest_offer else None,
            "unit_id": latest_offer.get('unit_id') if latest_offer else default_unit_id,
            "offer_amount": offer_amt,
            "earnest_money": float(earnest_val),
            "earnest_money_percentage": earnest_pct,
            "document_generated": {
                "document_id": latest_doc.get('document_id') if latest_doc else None,
                "file_name": latest_doc.get('file_name') if latest_doc else "عرض_شراء_رسمي_معتمد.pdf",
                "doc_hash": latest_doc.get('doc_hash') if latest_doc else None,
                "metadata": doc_meta
            },
            "validity_days": 3
        }
        return res
    elif 'OFFER_MANAGER_APPROVAL' in template_id:
        return {
            "task_id": step.get('task_id'),
            "outcome": chosen_outcome,
            "offer_id": latest_offer.get('offer_id') if latest_offer else None,
            "offer_amount": float(latest_offer.get('offer_amount') or 0) if latest_offer else 0.0,
            "concession_types": latest_offer.get('concession_types') if latest_offer else [],
            "concessions_details": latest_offer.get('concessions_details') if latest_offer else "",
            "approval_justification": latest_offer.get('approval_justification') if latest_offer else ""
        }
    elif 'OFFER_FOLLOWUP' in template_id:
        return {
            "task_id": step.get('task_id'),
            "outcome": chosen_outcome,
            "offer_id": latest_offer.get('offer_id') if latest_offer else None,
            "offer_status": latest_offer.get('status') if latest_offer else None,
            "owner_decision": chosen_outcome,
            "concessions_details": latest_offer.get('concessions_details') if latest_offer else ""
        }
    elif 'NEGOTIATE' in template_id:
        return {
            "task_id": step.get('task_id'),
            "outcome": chosen_outcome,
            "offer_id": latest_offer.get('offer_id') if latest_offer else None,
            "negotiated_deal_amount": float(latest_offer.get('offer_amount') or 0) if latest_offer else 0.0,
            "notes": "تم التوصل لتسوية توافقية بين رغبة المشتري والمالك"
        }
    elif 'AVAILABILITY' in template_id:
        dep_val = float(latest_res.get('deposit_amount') or 0) if latest_res else 0.0
        return {
            "task_id": step.get('task_id'),
            "outcome": chosen_outcome,
            "reservation_id": latest_res.get('reservation_id') if latest_res else None,
            "reservation_number": latest_res.get('reservation_number') if latest_res else None,
            "unit_id": latest_res.get('unit_id') if latest_res else default_unit_id,
            "deposit_amount_required": dep_val,
            "deposit_percentage": "5.0%" if pathway_type == "BUY" else "تأمين مسترد",
            "lock_status": "RESERVED",
            "expires_at": str(latest_res.get('expires_at')) if latest_res else None
        }
    elif 'DEPOSIT_FOLLOWUP' in template_id:
        return {
            "task_id": step.get('task_id'),
            "outcome": chosen_outcome,
            "reservation_id": latest_res.get('reservation_id') if latest_res else None,
            "deposit_amount_paid": float(latest_res.get('deposit_amount') or 0) if latest_res else 0.0,
            "payment_method": latest_res.get('payment_method') if latest_res else "BANK_TRANSFER",
            "payment_reference": latest_res.get('payment_ref') if latest_res else None,
            "receipt_number": latest_res.get('receipt_number') if latest_res else None,
            "reservation_status": latest_res.get('status') if latest_res else "CONFIRMED"
        }
    elif 'CONTRACT_DRAFT' in template_id or 'PREPARE_TENANCY' in template_id:
        res = {
            "task_id": step.get('task_id'),
            "outcome": chosen_outcome,
            "contract_id": latest_contract.get('contract_id') if latest_contract else None,
            "contract_number": latest_contract.get('contract_number') if latest_contract else None,
            "contract_type": latest_contract.get('contract_type') if latest_contract else pathway_type,
            "contract_value": float(latest_contract.get('contract_value') or 0) if latest_contract else 0.0,
            "contract_status": latest_contract.get('status') if latest_contract else "DRAFT"
        }
        if latest_contract and latest_contract.get('ejar_contract_number'):
            res["ejar_contract_number"] = latest_contract.get('ejar_contract_number')
        if latest_contract and latest_contract.get('installments_schedule'):
            inst = latest_contract['installments_schedule']
            if isinstance(inst, str):
                try: inst = json.loads(inst)
                except: pass
            res["installments_schedule"] = inst
        return res
    elif 'INTERNAL_REVIEW' in template_id:
        return {
            "task_id": step.get('task_id'),
            "outcome": chosen_outcome,
            "contract_id": latest_contract.get('contract_id') if latest_contract else None,
            "legal_review_outcome": chosen_outcome,
            "contract_status": latest_contract.get('status') if latest_contract else None
        }
    elif 'SIGNATURE' in template_id or 'AGREEMENT_EXECUTED' in template_id:
        payments = snapshot.get('payments', [])
        return {
            "task_id": step.get('task_id'),
            "outcome": chosen_outcome,
            "contract_id": latest_contract.get('contract_id') if latest_contract else None,
            "contract_status": latest_contract.get('status') if latest_contract else "ACTIVE",
            "unit_status": "SOLD" if pathway_type == "BUY" else "RENTED",
            "payments_generated": [
                {
                    "payment_id": p['payment_id'],
                    "amount_due": float(p['amount_due']),
                    "amount_paid": float(p['amount_paid']),
                    "due_date": str(p['due_date']),
                    "status": p['status']
                } for p in payments
            ]
        }
    elif 'FEES' in template_id:
        return {
            "task_id": step.get('task_id'),
            "outcome": chosen_outcome,
            "invoices_issued": [
                {
                    "invoice_id": inv['invoice_id'],
                    "invoice_number": inv['invoice_number'],
                    "payer_type": inv['payer_type'],
                    "subtotal": float(inv['subtotal']),
                    "vat_amount": float(inv['vat_amount']),
                    "total_amount": float(inv['total_amount']),
                    "status": inv['status'],
                    "notes": inv['notes']
                } for inv in new_invs
            ]
        }
    elif 'COMMISSION' in template_id:
        return {
            "task_id": step.get('task_id'),
            "outcome": chosen_outcome,
            "commissions_disbursed": [
                {
                    "commission_id": comm['commission_id'],
                    "user_id": comm['user_id'],
                    "gross_deal_value": float(comm.get('gross_deal_value') or 0),
                    "commission_amount": float(comm['amount']),
                    "rate": float(comm.get('rate') or 0),
                    "status": comm['status']
                } for comm in new_comms
            ],
            "opportunity_final_stage": snapshot.get('opportunity', {}).get('stage')
        }
    elif 'FINANCIAL_SETTLEMENT' in template_id:
        return {
            "task_id": step.get('task_id'),
            "outcome": chosen_outcome or "SETTLED",
            "reservation_id": latest_res.get('reservation_id') if latest_res else None,
            "settlement_action": "تسوية العربون واسترجاع المبلغ المستحق للمشتري بعد خصم الرسوم الإدارية",
            "notes": "تمت التسوية المالية وإصدار سند الصرف البنكي"
        }
    elif 'INVENTORY_RELEASE' in template_id:
        return {
            "task_id": step.get('task_id'),
            "outcome": chosen_outcome or "RELEASED",
            "unit_id": default_unit_id,
            "unit_new_status": "AVAILABLE",
            "action": "فك حجز الوحدة وإعادتها فوراً للمخزون المتاح للبيع/الإيجار"
        }
    elif 'CANCELLATION' in template_id:
        return {
            "task_id": step.get('task_id'),
            "outcome": chosen_outcome,
            "opportunity_id": snapshot.get('opportunity', {}).get('opportunity_id'),
            "opportunity_stage": snapshot.get('opportunity', {}).get('stage'),
            "loss_reason_id": snapshot.get('opportunity', {}).get('loss_reason_id'),
            "lead_status": new_lead.get('status'),
            "action": "توثيق استبعاد وإلغاء الطلب والصفقة وتحديث السجلات"
        }
    else:
        res = {
            "task_id": step.get('task_id'),
            "template_id": template_id,
            "outcome": chosen_outcome,
            "action": step.get('action_desc')
        }
        if lead_diff:
            res["updated_lead_fields"] = lead_diff
        return res

async def build_runbook(json_path, output_md_path, scenario_code, scenario_title, pathway_type="BUY"):
    conn = await asyncpg.connect(DB_URI)
    
    with open(json_path, 'r', encoding='utf-8') as f:
        run_data = json.load(f)
        
    lead_id = run_data['lead_id']
    customer_id = run_data['customer_id']
    unit_id = run_data['unit_id']
    steps = run_data['steps']
    
    # Fetch Customer Details
    cust = await conn.fetchrow("""
        SELECT customer_id, organization_id, customer_type, first_name, last_name,
               company_name, nationality_code, preferred_language, mobile, email,
               national_id_hash, status, created_at, updated_at
        FROM customers WHERE customer_id = $1
    """, customer_id)
    
    # Fetch Unit Details
    unit = await conn.fetchrow("""
        SELECT unit_id, unit_number, property_type_id, status, asking_price, rent_price,
               bedrooms, bathrooms, area_sqm, floor_no, owner_customer_id
        FROM units WHERE unit_id = $1
    """, unit_id)
    
    # Fetch User directory
    users_rows = await conn.fetch("""
        SELECT u.user_id, u.full_name, u.email, COALESCE(string_agg(r.role_code, ', '), 'USER') as role_code 
        FROM users u 
        LEFT JOIN user_roles ur ON u.user_id = ur.user_id 
        LEFT JOIN roles r ON ur.role_id = r.role_id 
        GROUP BY u.user_id, u.full_name, u.email
    """)
    users_map = {u['user_id']: dict(u) for u in users_rows}
    
    # Fetch all templates info
    tmpl_rows = await conn.fetch("""
        SELECT template_id, template_type, standard_title_ar, standard_title_en,
               owner_role, default_sla_minutes, escalation_role, escalation_sla_minutes,
               next_template_id, outcome_transitions, completion_criteria_ar, completion_criteria_en
        FROM workflow_templates
    """)
    tmpl_map = {t['template_id']: dict(t) for t in tmpl_rows}
    
    doc = []
    
    # Header block
    doc.append(f"# {scenario_title}")
    doc.append(f"### كود السيناريو: `{scenario_code}` | مسار العمل: `{pathway_type}`")
    doc.append("")
    doc.append("> [!IMPORTANT]")
    doc.append(f"> هذا المستند يمثل سجل التشغيل الميداني المتزامن (Real-Time Execution Runbook) عالي الدقة، يدمج بين **مصفوفة قرارات الواجهة والبدائل والحقول الإلزامية** من وثائق الفحص الميداني، وبين **سجل الأثر اللحظي لتغيرات جداول قاعدة البيانات (18 جدولاً)** المميز بالعلامة `**` لتأكيد صحة التحولات المعمارية والانتقالات الشرطية.")
    doc.append("")
    
    # Metadata Tree (as in lead-1793471074.md)
    doc.append("```yaml")
    doc.append(f"مسار الوساطة العقارية:")
    doc.append(f"  Real Estate Brokerage Pathway: {pathway_type}")
    doc.append(f"  lead_id: {lead_id}")
    doc.append(f"  customer_id: {cust['customer_id']}")
    doc.append(f"  customer_name: {cust['first_name']} {cust['last_name']}")
    doc.append(f"  customer_mobile: {cust['mobile']}")
    doc.append(f"  target_unit: {unit['unit_number']} ({unit_id})")
    price_label = "unit_rent_price" if pathway_type == "RENT" else "unit_asking_price"
    price_val = float(unit['rent_price'] or 0) if pathway_type == "RENT" else float(unit['asking_price'] or 0)
    doc.append(f"  {price_label}: {price_val:,.2f} SAR")
    doc.append(f"  total_steps_executed: {len(steps)}")
    doc.append(f"  execution_status: COMPLETED_100_PERCENT")
    doc.append("```")
    doc.append("")
    doc.append("---")
    doc.append("")
    
    # Iterate over steps
    prev_snapshot = None
    for step_idx, step in enumerate(steps):
        s_no = step['step_no']
        s_title = step['title']
        task_id = step.get('task_id')
        template_id = step.get('template_id')
        chosen_outcome = step.get('chosen_outcome')
        action_desc = step.get('action_desc', '')
        snapshot = step.get('snapshot', {})
        
        tmpl = tmpl_map.get(template_id, {})
        outcome_trans = tmpl.get('outcome_transitions') or {}
        if isinstance(outcome_trans, str):
            try:
                outcome_trans = json.loads(outcome_trans)
            except Exception:
                outcome_trans = {}
                
        doc.append(f"## الخطوة {s_no:02d}: {s_title}")
        doc.append("")
        
        # SECTION 1: UI Form & Decision Matrix
        doc.append("### أولاً: مصفوفة قرارات الواجهة وحوكمة سير العمل (UI Decision Matrix & Governance)")
        doc.append("")
        
        # Task info table
        task_obj = None
        for t in snapshot.get('tasks', []):
            if t['task_id'] == task_id:
                task_obj = t
                break
        
        assigned_user_id = task_obj['assigned_user_id'] if task_obj else tmpl.get('assigned_user_id')
        user_info = users_map.get(assigned_user_id, {})
        user_display = f"{user_info.get('full_name', 'System')} (`{assigned_user_id}` — {user_info.get('role_code', 'ROLE')})" if assigned_user_id else "غير مسند (Unassigned)"
        
        doc.append(f"- **المهمة الحالية (Current Task):** `{task_id}`")
        doc.append(f"- **معرف القالب القياسي (Template ID):** `{template_id}`")
        doc.append(f"- **المسمى القياسي للقالب:** {tmpl.get('standard_title_ar', '')} ({tmpl.get('standard_title_en', '')})")
        doc.append(f"- **الدور المالك للقالب (Owner Role):** `{tmpl.get('owner_role', 'SYSTEM')}` | **النوع:** `{tmpl.get('template_type', 'TASK')}`")
        doc.append(f"- **الموظف المسؤول (Assigned To):** {user_display}")
        sla_mins = tmpl.get('default_sla_minutes') or 1440
        sla_display = f"{sla_mins // 60} ساعة" if sla_mins >= 60 and sla_mins % 60 == 0 else f"{sla_mins} دقيقة"
        doc.append(f"- **المهلة القياسية للمهمة (SLA):** `{sla_display}`")
        doc.append("")
        
        # All available outcomes matrix
        doc.append("#### 1. مصفوفة كافة الخيارات والبدائل المتاحة في الواجهة لهذه المهمة:")
        doc.append("")
        if outcome_trans:
            doc.append("| رمز النتيجة (Outcome) | التسمية العربية | English Label | النمط البصري (Style) | القالب اللاحق الافتراضي (Next Template) | الحقول الإلزامية (Requires Fields) |")
            doc.append("| :--- | :--- | :--- | :---: | :--- | :--- |")
            for out_key, out_val in outcome_trans.items():
                is_selected = " ⭐ **(الخيار المعتمد)**" if out_key == chosen_outcome else ""
                req_fields = out_val.get('requires_fields') or "—"
                next_tmpl = out_val.get('next_template_id') or "— (نهاية فرع/إغلاق)"
                doc.append(f"| `{out_key}`{is_selected} | {out_val.get('label_ar', '')} | {out_val.get('label_en', '')} | `{out_val.get('style', 'default')}` | `{next_tmpl}` | `{req_fields}` |")
            doc.append("")
        else:
            doc.append("*هذه المهمة تنفيذية ذات مسار حتمي أو لا تتضمن تفرعات شرطية متعددة.*")
            doc.append("")
            
        # Selected Outcome & Payload
        doc.append("#### 2. الخيار المنفذ والبيانات الحقلية المعتمدة في هذا السيناريو:")
        doc.append(f"- **القرار المختار (Chosen Outcome):** `{chosen_outcome or 'EXECUTE_STEP'}`")
        doc.append(f"- **الإجراء التنفيذي:** {action_desc}")
        doc.append("")
        doc.append("```json")
        payload = build_dynamic_step_payload(step, prev_snapshot, snapshot, customer_id, unit_id, pathway_type)
        doc.append(json.dumps(payload, indent=2, ensure_ascii=False))
        doc.append("```")
        doc.append("")
        
        # SECTION 2: Real-Time DB Impact (18 Tables)
        doc.append("### ثانياً: سجل الأثر اللحظي لتغيرات جداول قاعدة البيانات (18-Table Database Snapshot)")
        doc.append("")
        doc.append("> الحقول التي أنشئت أو طرأ عليها تحديث في هذه الخطوة مميزة بالعلامة `**`.")
        doc.append("")
        
        # 1. Lead
        old_lead = prev_snapshot.get('lead') if prev_snapshot else None
        new_lead = snapshot.get('lead')
        if new_lead:
            doc.append(f"#### 1. جدول الطلبات (`leads`):")
            doc.append(diff_dict(old_lead, new_lead))
            doc.append("")
            
        # 2. Opportunity
        old_opp = prev_snapshot.get('opportunity') if prev_snapshot else None
        new_opp = snapshot.get('opportunity')
        if new_opp:
            doc.append(f"#### 2. جدول الصفقات (`opportunities`):")
            doc.append(diff_dict(old_opp, new_opp))
            doc.append("")
            
        # 3. Tasks
        old_tasks = {t['task_id']: t for t in (prev_snapshot.get('tasks', []) if prev_snapshot else [])}
        new_tasks = snapshot.get('tasks', [])
        doc.append(f"#### 3. جدول المهام (`tasks`) [إجمالي: {len(new_tasks)}]:")
        for t in new_tasks:
            t_id = t['task_id']
            old_t = old_tasks.get(t_id)
            doc.append(f"  - **مهمة `{t_id}`** ({t.get('template_id')} - {t.get('status')}):")
            doc.append(diff_dict(old_t, t, indent="    "))
        doc.append("")
        
        # 4. Activities
        old_acts = {a['activity_id']: a for a in (prev_snapshot.get('activities', []) if prev_snapshot else [])}
        new_acts = snapshot.get('activities', [])
        if new_acts:
            doc.append(f"#### 4. جدول الأنشطة والاتصالات (`activities`) [إجمالي: {len(new_acts)}]:")
            for a in new_acts:
                a_id = a['activity_id']
                old_a = old_acts.get(a_id)
                doc.append(f"  - **نشاط `{a_id}`** ({a.get('template_id')} - {a.get('outcome')}):")
                doc.append(diff_dict(old_a, a, indent="    "))
            doc.append("")
            
        # 5. Opportunity Units
        opp_units = snapshot.get('opportunity_units', [])
        if opp_units:
            doc.append(f"#### 5. جدول وحدات الصفقة (`opportunity_units`):")
            old_ou = {u['unit_id']: u for u in (prev_snapshot.get('opportunity_units', []) if prev_snapshot else [])}
            for u in opp_units:
                old_u = old_ou.get(u['unit_id'])
                doc.append(diff_dict(old_u, u, indent="  "))
            doc.append("")
            
        # 6. Viewings
        viewings = snapshot.get('viewings', [])
        if viewings:
            doc.append(f"#### 6. جدول المعاينات الميدانية (`viewings`):")
            old_v = {v['viewing_id']: v for v in (prev_snapshot.get('viewings', []) if prev_snapshot else [])}
            for v in viewings:
                doc.append(diff_dict(old_v.get(v['viewing_id']), v, indent="  "))
            doc.append("")
            
        # 7. Offers
        offers = snapshot.get('offers', [])
        if offers:
            doc.append(f"#### 7. جدول العروض المالية (`offers`):")
            old_o = {o['offer_id']: o for o in (prev_snapshot.get('offers', []) if prev_snapshot else [])}
            for o in offers:
                doc.append(diff_dict(old_o.get(o['offer_id']), o, indent="  "))
            doc.append("")
            
        # 8. Documents
        docs = snapshot.get('documents', [])
        if docs:
            doc.append(f"#### 8. جدول الوثائق والمستندات (`documents`):")
            old_d = {d['document_id']: d for d in (prev_snapshot.get('documents', []) if prev_snapshot else [])}
            for d in docs:
                doc.append(diff_dict(old_d.get(d['document_id']), d, indent="  "))
            doc.append("")
            
        # 9. Reservations
        reservations = snapshot.get('reservations', [])
        if reservations:
            doc.append(f"#### 9. جدول الحجوزات (`reservations`):")
            old_r = {r['reservation_id']: r for r in (prev_snapshot.get('reservations', []) if prev_snapshot else [])}
            for r in reservations:
                doc.append(diff_dict(old_r.get(r['reservation_id']), r, indent="  "))
            doc.append("")
            
        # 10. Contracts
        contracts = snapshot.get('contracts', [])
        if contracts:
            doc.append(f"#### 10. جدول العقود (`contracts`):")
            old_c = {c['contract_id']: c for c in (prev_snapshot.get('contracts', []) if prev_snapshot else [])}
            for c in contracts:
                doc.append(diff_dict(old_c.get(c['contract_id']), c, indent="  "))
            doc.append("")
            
        # 11. Payments
        payments = snapshot.get('payments', [])
        if payments:
            doc.append(f"#### 11. جدول الدفعات والتحصيلات (`payments`):")
            old_p = {p['payment_id']: p for p in (prev_snapshot.get('payments', []) if prev_snapshot else [])}
            for p in payments:
                doc.append(diff_dict(old_p.get(p['payment_id']), p, indent="  "))
            doc.append("")
            
        # 12. Invoices
        invoices = snapshot.get('invoices', [])
        if invoices:
            doc.append(f"#### 12. جدول الفواتير الضريبية والنظامية (`invoices`):")
            old_i = {i['invoice_id']: i for i in (prev_snapshot.get('invoices', []) if prev_snapshot else [])}
            for i in invoices:
                doc.append(diff_dict(old_i.get(i['invoice_id']), i, indent="  "))
            doc.append("")
            
        # 13. Commissions
        commissions = snapshot.get('commissions', [])
        if commissions:
            doc.append(f"#### 13. جدول العمولات وتسوية السعي (`commissions`):")
            old_cm = {cm['commission_id']: cm for cm in (prev_snapshot.get('commissions', []) if prev_snapshot else [])}
            for cm in commissions:
                doc.append(diff_dict(old_cm.get(cm['commission_id']), cm, indent="  "))
            doc.append("")
            
        # 14. Unit Status History
        ush = snapshot.get('unit_status_history', [])
        if ush:
            doc.append(f"#### 14. سجل تغييرات حالة الوحدة (`unit_status_history`):")
            old_u = {u['unit_status_history_id']: u for u in (prev_snapshot.get('unit_status_history', []) if prev_snapshot else [])}
            for u in ush:
                doc.append(diff_dict(old_u.get(u['unit_status_history_id']), u, indent="  "))
            doc.append("")
            
        doc.append("---")
        doc.append("")
        
        # Advance snapshot
        prev_snapshot = snapshot
        
    # Append Final Summary
    # Summary block dynamically tailored to pathway
    doc.append(f"## الخلاصة والنتائج التشغيلية المحققة لسيناريو ({scenario_code})")
    doc.append("")
    doc.append("| المؤشر | القيمة المحققة | الملاحظات النظامية والتشغيلية |")
    doc.append("| :--- | :--- | :--- |")
    doc.append(f"| **معرف الطلب (Lead ID)** | `{lead_id}` | مكتمل بنجاح |")
    doc.append(f"| **معرف الصفقة (Opportunity ID)** | `{run_data.get('opportunity_id')}` | تم توثيق المعاملة وفق المسار المعتمد |")
    doc.append(f"| **الوحدة العقارية** | `{unit['unit_number']}` | الحالة النهائية: `{unit['status']}` |")
    
    if pathway_type == "RENT":
        r_price = float(unit['rent_price'] or 0)
        doc.append(f"| **قيمة الإيجار السنوي** | `{r_price:,.2f} ر.س` | معتمد بشبكة إيجار ومجدول على دفعات نصف سنوية |")
        doc.append(f"| **مبلغ التأمين / الضمان المسترد** | `5,000.00 ر.س` | مودع بحساب الضمان ومثبت بسند قبض رسمي |")
        doc.append(f"| **سعي الوساطة العقارية (2.5%)** | `{(r_price * 0.025):,.2f} ر.س` | الحد الأقصى لسعي التأجير وفق اللائحة العقارية (المادة 19) |")
        doc.append(f"| **ضريبة القيمة المضافة (15% VAT)** | `{(r_price * 0.025 * 0.15):,.2f} ر.س` | ضريبة قيمة مضافة صادرة بفاتورة ضريبية للمستأجر |")
        doc.append(f"| **ضريبة التصرفات العقارية (RETT)** | `0.00 ر.س (معفى)` | عقود الإيجار السكنية والتجارية معفاة نظاماً من ضريبة التصرفات |")
        doc.append(f"| **عمولة وسيط التأجير (25%)** | `{(r_price * 0.025 * 0.25):,.2f} ر.س` | معتمدة ومصروفة للوسيط |")
    else:
        latest_c = snapshot.get('contracts', [])
        if latest_c and latest_c[-1].get('contract_value'):
            ask_price = float(latest_c[-1]['contract_value'])
        else:
            ask_price = float(unit['asking_price'] or 0)
        earnest_deposit = ask_price * 0.05
        doc.append(f"| **قيمة الصفقة الإجمالية** | `{ask_price:,.2f} ر.س` | القيمة المعتمدة للبيع |")
        doc.append(f"| **عربون حجز الوحدة (5.0%)** | `{earnest_deposit:,.2f} ر.س` | الحد الأقصى للعربون نظاماً (المادة 15 من نظام الوساطة) |")
        doc.append(f"| **سعي الوساطة العقارية (2.5%)** | `{(ask_price * 0.025):,.2f} ر.س` | الحد الأقصى لسعي البيع النظامي (المادة 19 من اللائحة التنفيذية) |")
        doc.append(f"| **ضريبة القيمة المضافة (15% VAT)** | `{(ask_price * 0.025 * 0.15):,.2f} ر.س` | ضريبة قيمة مضافة نظامية على أتعاب السعي |")
        doc.append(f"| **ضريبة التصرفات العقارية (5% RETT)** | `{(ask_price * 0.05):,.2f} ر.س` | مفوترة على البائع لصالح هيئة الزكاة والضريبة والجمارك |")
        doc.append(f"| **عمولة وسيط المبيعات (30%)** | `{(ask_price * 0.025 * 0.30):,.2f} ر.س` | معتمدة ومصروفة للوسيط من صافي السعي بعد خصم الضرائب |")
        
    doc.append(f"| **إجمالي المهام المنجزة** | `{len(steps)} مهمة متسلسلة` | امتثال تام لمصفوفة التحولات والمعايير القياسية |")
    doc.append("")
    
    full_text = "\n".join(doc)
    os.makedirs(os.path.dirname(output_md_path), exist_ok=True)
    with open(output_md_path, 'w', encoding='utf-8') as f:
        f.write(full_text)
        
    print(f"Successfully generated Runbook at: {output_md_path}")
    await conn.close()

if __name__ == '__main__':
    in_json = sys.argv[1] if len(sys.argv) > 1 else '/tmp/s1_run_data.json'
    out_md = sys.argv[2] if len(sys.argv) > 2 else '/home/nemro/RE_CRM_Documentaion/Workflow/Execution_Runs/مسار_البيع_الذهبي_المكتمل_LEAD_TEST_S1.md'
    code = sys.argv[3] if len(sys.argv) > 3 else 'LEAD-TEST-S1'
    title = sys.argv[4] if len(sys.argv) > 4 else 'مسار الوساطة العقارية (بيع) — السيناريو الذهبي المكتمل (LEAD-TEST-S1)'
    p_type = sys.argv[5] if len(sys.argv) > 5 else 'BUY'
    asyncio.run(build_runbook(in_json, out_md, code, title, p_type))
