import asyncio
import asyncpg
import json
import os
import sys
from datetime import datetime, timezone, timedelta

sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'src', 'backend'))
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

DB_NAME = os.getenv("TEST_DB_NAME", os.getenv("DB_NAME", "redb"))
DB_URI = f"postgresql://postgres:fAlnemari%401392@localhost:5432/{DB_NAME}"

async def take_entity_snapshot(conn, lead_id, customer_id):
    """
    Captures complete state of the 18 tracked entities for this lead and customer.
    """
    snapshot = {}
    
    # 1. Lead
    lead = await conn.fetchrow("""
        SELECT lead_id, organization_id, customer_id, branch_id, inquiry_type,
               status, priority, budget_min, budget_max, area_min_sqm, bedrooms_min,
               lead_source_id, assigned_user_id, first_contact_at, first_contact_due_at,
               preferred_city_id, preferred_property_type_id, unit_id, created_at, updated_at
        FROM leads WHERE lead_id = $1
    """, lead_id)
    snapshot['lead'] = dict(lead) if lead else None
    
    # 2. Activities
    acts = await conn.fetch("""
        SELECT activity_id, customer_id, lead_id, opportunity_id,
               task_id, user_id, activity_type_id, template_id, subject, description,
               status, outcome, scheduled_at, completed_at, created_at
        FROM activities WHERE lead_id = $1 ORDER BY created_at ASC, activity_id ASC
    """, lead_id)
    snapshot['activities'] = [dict(a) for a in acts]
    
    # 3. Tasks
    tasks = await conn.fetch("""
        SELECT task_id, customer_id, lead_id, opportunity_id, parent_task_id,
               template_id, title, priority, status, assigned_user_id, escalation_level,
               escalated_to_user_id, due_at, completed_at, retry_count, created_at
        FROM tasks WHERE lead_id = $1 ORDER BY created_at ASC, task_id ASC
    """, lead_id)
    snapshot['tasks'] = [dict(t) for t in tasks]
    
    # 4. Opportunity
    opp = await conn.fetchrow("""
        SELECT opportunity_id, customer_id, lead_id, assigned_user_id, stage,
               expected_value, loss_reason_id, expected_close_date, created_at, updated_at
        FROM opportunities WHERE lead_id = $1 ORDER BY created_at DESC LIMIT 1
    """, lead_id)
    snapshot['opportunity'] = dict(opp) if opp else None
    
    opp_id = opp['opportunity_id'] if opp else None
    
    # 5. Opportunity Units
    if opp_id:
        opp_units = await conn.fetch("""
            SELECT opportunity_id, unit_id, is_primary, offered_price
            FROM opportunity_units WHERE opportunity_id = $1
        """, opp_id)
        snapshot['opportunity_units'] = [dict(u) for u in opp_units]
    else:
        snapshot['opportunity_units'] = []
        
    # 6. Communications
    comms = await conn.fetch("""
        SELECT communication_id, customer_id, lead_id,
               channel, direction, delivery_status, subject, body, sent_at, template_id, created_at
        FROM communications WHERE lead_id = $1 ORDER BY created_at ASC
    """, lead_id)
    snapshot['communications'] = [dict(c) for c in comms]
    
    # 7. Viewings
    views = await conn.fetch("""
        SELECT viewing_id, lead_id, opportunity_id, unit_id, customer_id, agent_user_id,
               scheduled_start, scheduled_end, status, notes, outcome, created_at, updated_at
        FROM viewings WHERE lead_id = $1 ORDER BY created_at ASC
    """, lead_id)
    snapshot['viewings'] = [dict(v) for v in views]
    
    # 8. Offers
    if opp_id:
        offers = await conn.fetch("""
            SELECT offer_id, opportunity_id, unit_id, offer_amount,
                   submitted_at, valid_until, status, concession_types, concessions_details,
                   approval_justification, installments_schedule, deposit_extension_days,
                   proposed_commission_rate, proposed_commission_amount
            FROM offers WHERE opportunity_id = $1 ORDER BY submitted_at ASC
        """, opp_id)
        snapshot['offers'] = [dict(o) for o in offers]
    else:
        snapshot['offers'] = []
    
    # 9. Documents
    docs = await conn.fetch("""
        SELECT document_id, organization_id, customer_id, lead_id, opportunity_id,
               unit_id, contract_id, document_type_id, file_name, file_hash,
               storage_uri, version_no, issued_at, expires_at, status, notes,
               metadata, created_at
        FROM documents WHERE lead_id = $1 OR opportunity_id = $2 ORDER BY created_at ASC
    """, lead_id, opp_id)
    snapshot['documents'] = [dict(d) for d in docs]
    
    # 10. Document Access Logs
    doc_ids = [d['document_id'] for d in docs]
    if doc_ids:
        logs = await conn.fetch("""
            SELECT document_access_id, document_id, user_id, action, ip_address, accessed_at
            FROM document_access_log WHERE document_id = ANY($1) ORDER BY accessed_at ASC
        """, doc_ids)
        snapshot['document_access_log'] = [dict(l) for l in logs]
    else:
        snapshot['document_access_log'] = []
        
    # 11. Reservations
    if opp_id:
        res_list = await conn.fetch("""
            SELECT reservation_id, reservation_number, customer_id, opportunity_id,
                   unit_id, deposit_amount, status, reserved_at, expires_at,
                   deposit_paid_at, payment_method, payment_ref, receipt_number
            FROM reservations WHERE opportunity_id = $1 ORDER BY reserved_at DESC
        """, opp_id)
        snapshot['reservations'] = [dict(r) for r in res_list]
    else:
        snapshot['reservations'] = []
    
    # 12. Contracts
    contracts = await conn.fetch("""
        SELECT contract_id, contract_number, contract_type, reservation_id,
               lead_id, opportunity_id, contract_value, start_date, end_date,
               signed_at, status
        FROM contracts WHERE lead_id = $1 OR opportunity_id = $2 ORDER BY contract_id DESC
    """, lead_id, opp_id)
    snapshot['contracts'] = [dict(c) for c in contracts]
    
    # 13. Payments
    contract_ids = [c['contract_id'] for c in contracts]
    if contract_ids:
        pays = await conn.fetch("""
            SELECT payment_id, contract_id, payment_reference, amount_due,
               amount_paid, due_date, paid_at, status, method
            FROM payments WHERE contract_id = ANY($1) ORDER BY payment_id ASC
        """, contract_ids)
        snapshot['payments'] = [dict(p) for p in pays]
    else:
        snapshot['payments'] = []
        
    # 14. Commissions
    if contract_ids:
        comms_list = await conn.fetch("""
            SELECT commission_id, contract_id, user_id, commission_type,
                   compensation_type, gross_deal_value, gross_brokerage_amount,
                   gov_fees_deducted, net_commission_base, rate, amount,
                   status, approved_at, paid_at, calculation_notes
            FROM commissions WHERE contract_id = ANY($1) ORDER BY commission_id ASC
        """, contract_ids)
        snapshot['commissions'] = [dict(c) for c in comms_list]
    else:
        snapshot['commissions'] = []
        
    # 15. Invoices
    invs = await conn.fetch("""
        SELECT invoice_id, invoice_number, invoice_type, transaction_type,
               payer_type, payer_customer_id, contract_id, opportunity_id,
               unit_id, lead_id, subtotal, vat_rate, vat_amount, total_amount,
               amount_paid, status, due_date, paid_at, payment_method,
               payment_reference, notes, line_items
        FROM invoices WHERE lead_id = $1 OR opportunity_id = $2 ORDER BY invoice_id ASC
    """, lead_id, opp_id)
    snapshot['invoices'] = [dict(i) for i in invs]
    
    # 16. Unit Status History
    unit_id = lead['unit_id'] if lead and lead.get('unit_id') else None
    if not unit_id and opp_id:
        u_row = await conn.fetchrow("SELECT unit_id FROM opportunity_units WHERE opportunity_id = $1 ORDER BY is_primary DESC LIMIT 1", opp_id)
        if u_row:
            unit_id = u_row['unit_id']
    if unit_id:
        ush = await conn.fetch("""
            SELECT unit_status_history_id, unit_id, old_status, new_status,
                   changed_by_user_id, reason, changed_at
            FROM unit_status_history WHERE unit_id = $1 ORDER BY changed_at ASC
        """, unit_id)
        snapshot['unit_status_history'] = [dict(u) for u in ush]
    else:
        snapshot['unit_status_history'] = []
    
    return snapshot

print("field_test_orchestrator module ready.")
