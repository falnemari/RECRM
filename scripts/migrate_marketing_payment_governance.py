"""
Migration to add Marketing Campaign Payment Governance:
- campaigns.payment_terms (PREPAID / POSTPAID / WALLET) & payment_terms_notes
- TASK_MKT_FINANCE_SETTLEMENT workflow template & SOP guidance (between Budget Approval and Launch)
- Updated 7-step numbering across TASK_MKT_* templates
Applies idempotently to both re_db and redb.
"""
import asyncio
import json
import os
from pathlib import Path
import asyncpg
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")


UPDATED_TEMPLATES = [
    {
        "template_id": "TASK_MKT_CLOSE_SETTLE",
        "template_type": "TASK",
        "standard_title_ar": "الحملة التسويقية (7/7) — إغلاق الحملة وإيقاف الإعلانات والمطابقة المالية",
        "standard_title_en": "Marketing Campaign (7/7) — Close Campaign, Pause Ads & Financial Settlement",
        "owner_role": "MARKETING",
        "default_sla_minutes": 1440,
        "escalation_role": "FINANCE",
        "escalation_sla_minutes": 2880,
        "next_template_id": None,
        "outcome_transitions": {
            "CLOSED_SETTLED": {
                "next_template_id": None,
                "label_ar": "🏁 إغلاق الحملة رسمياً وإيقاف الإعلانات واعتماد صافي الربحية",
                "label_en": "🏁 Officially Close Campaign, Pause Listings & Finalize P&L",
                "description_ar": "تحويل حالة الحملة إلى مكتملة (COMPLETED) وإيقاف الإعلانات النشطة المرتبطة بها وتثبيت القراءات الختامية",
                "description_en": "Mark campaign COMPLETED, pause active campaign listings per REGA compliance, and lock final metrics",
                "style": "success",
                "requires_fields": "mkt_close",
            }
        },
        "completion_criteria_ar": "تثبيت القراءات النهائية للمشاهدات والنقرات، وإيقاف الإعلانات النشطة التزاماً بضوابط الهيئة، ومطابقة المصروفات والفواتير.",
        "completion_criteria_en": "Lock final impressions/clicks, pause published campaign listings per REGA rules, and reconcile AP/AR invoices.",
    },
    {
        "template_id": "TASK_MKT_MID_REVIEW",
        "template_type": "TASK",
        "standard_title_ar": "الحملة التسويقية (6/7) — مراجعة منتصف المدة ومؤشرات المشاهدات والنقرات",
        "standard_title_en": "Marketing Campaign (6/7) — Mid-Campaign Performance & CTR Review",
        "owner_role": "MARKETING",
        "default_sla_minutes": 4320,
        "escalation_role": "SALES_MANAGER",
        "escalation_sla_minutes": 5760,
        "next_template_id": "TASK_MKT_CLOSE_SETTLE",
        "outcome_transitions": {
            "PERFORMANCE_LOGGED": {
                "next_template_id": "TASK_MKT_CLOSE_SETTLE",
                "label_ar": "📊 تسجيل قراءات المشاهدات والنقرات والانتقال لمرحلة الإغلاق",
                "label_en": "📊 Log Impressions & Clicks and Proceed to Closure",
                "description_ar": "تحديث عدد مرات الظهور والنقرات واحتساب CTR وCPC وجدولة مهمة الإغلاق والتسوية النهائية",
                "description_en": "Update impressions & clicks, compute CTR/CPC, and advance to final closure & settlement",
                "style": "success",
                "requires_fields": "mkt_metrics",
            },
            "EXTEND_REVIEW": {
                "next_template_id": "TASK_MKT_MID_REVIEW",
                "label_ar": "🔄 تحديث المؤشرات وجدولة مراجعة دورية إضافية",
                "label_en": "🔄 Update Metrics & Schedule Another Periodic Review",
                "description_ar": "حفظ القراءات الحالية مع إبقاء الحملة قيد المراجعة الدورية قبل الإغلاق",
                "description_en": "Save current performance readings and spawn another periodic review task",
                "style": "primary",
                "requires_fields": "mkt_metrics",
            },
        },
        "completion_criteria_ar": "إدخال إحصائيات المنصة الإعلانية (عدد المشاهدات والنقرات) ومراجعة تكلفة النقرة وجودة الطلبات المستقطبة.",
        "completion_criteria_en": "Record ad platform impressions and clicks, and evaluate CTR, CPC, and inbound lead quality.",
    },
    {
        "template_id": "TASK_MKT_LAUNCH_LISTINGS",
        "template_type": "TASK",
        "standard_title_ar": "الحملة التسويقية (5/7) — نشر العروض الإعلانية وتفعيل روابط UTM",
        "standard_title_en": "Marketing Campaign (5/7) — Publish Listings & Activate UTM Tracking",
        "owner_role": "MARKETING",
        "default_sla_minutes": 360,
        "escalation_role": "SALES_MANAGER",
        "escalation_sla_minutes": 720,
        "next_template_id": "TASK_MKT_MID_REVIEW",
        "outcome_transitions": {
            "LAUNCHED": {
                "next_template_id": "TASK_MKT_MID_REVIEW",
                "label_ar": "🚀 تأكيد نشر الإعلانات وتفعيل الحملة على القناة (بعد التحقق المالي)",
                "label_en": "🚀 Confirm Listings Published & Campaign Live (Payment Cleared)",
                "description_ar": "التحقق من سداد فواتير البث (أو اعتماد الدفع الآجل/المحفظة) ثم تحويل الحملة إلى ACTIVE ونشر العروض",
                "description_en": "Verify invoice clearance (or approved Postpaid/Wallet terms), activate campaign, and publish listings",
                "style": "success",
                "requires_fields": "mkt_launch",
            },
            "RETURN_TO_FINANCE": {
                "next_template_id": "TASK_MKT_FINANCE_SETTLEMENT",
                "label_ar": "🏦 إحالة لفريق المالية لتسوية وسداد الفواتير المعلقة أولاً",
                "label_en": "🏦 Route to Finance Team for Invoice Settlement First",
                "description_ar": "توجيه مهمة مالية فورية للمحاسب لسداد فاتورة المورد أو تأكيد الدفع قبل إعادة النشر",
                "description_en": "Spawn immediate Finance settlement task for Accountant before launching campaign",
                "style": "warning",
                "requires_fields": None,
            },
        },
        "completion_criteria_ar": "التحقق من سداد فاتورة المنصة الإعلانية (أو اعتماد الدفع الآجل من المالية) ثم نشر العروض الإعلانية وتفعيل روابط UTM.",
        "completion_criteria_en": "Verify vendor invoice payment (or Finance postpaid approval), publish linked listings, and activate UTM links.",
    },
    {
        "template_id": "TASK_MKT_FINANCE_SETTLEMENT",
        "template_type": "TASK",
        "standard_title_ar": "الحملة التسويقية (4/7) — المالية: سداد مستحق المورد الإعلاني وتأكيد التمويل",
        "standard_title_en": "Marketing Campaign (4/7) — Finance: Settle Ad Vendor Payable & Confirm Funding",
        "owner_role": "ACCOUNTANT",
        "default_sla_minutes": 480,
        "escalation_role": "FINANCE",
        "escalation_sla_minutes": 960,
        "next_template_id": "TASK_MKT_LAUNCH_LISTINGS",
        "outcome_transitions": {
            "PAYMENT_CONFIRMED": {
                "next_template_id": "TASK_MKT_LAUNCH_LISTINGS",
                "label_ar": "💳 تأكيد سداد الفواتير المعلقة والترخيص بنشر الحملة",
                "label_en": "💳 Confirm Invoices Paid & Authorize Campaign Launch",
                "description_ar": "تسجيل/تأكيد سداد فواتير المورد والمالك وتحديث actual_spend ثم فتح مهمة النشر للتسويق",
                "description_en": "Confirm vendor & owner invoices are PAID, sync actual_spend, and unlock Marketing Launch",
                "style": "success",
                "requires_fields": "mkt_finance",
            },
            "APPROVED_POSTPAID": {
                "next_template_id": "TASK_MKT_LAUNCH_LISTINGS",
                "label_ar": "⏳ اعتماد الدفع الآجل / الرصيد المسبق (POSTPAID/WALLET) والسماح بالنشر",
                "label_en": "⏳ Approve Postpaid Credit / Prepaid Wallet & Unlock Launch",
                "description_ar": "منح موافقة مالية موثقة للنشر قبل استحقاق السداد وتوجيه المسار لفريق التسويق للبدء بالبث",
                "description_en": "Grant documented Finance credit/wallet exception and route to Marketing launch step",
                "style": "primary",
                "requires_fields": "mkt_postpaid",
            },
        },
        "completion_criteria_ar": "سداد فاتورة المنصة الإعلانية المستحقة (AP) وتحصيل حصة المالك إن وجدت، أو اعتماد الدفع الآجل / المحفظة للسماح بالنشر.",
        "completion_criteria_en": "Settle pending ad vendor AP voucher and owner AR invoice if any, or approve credit/wallet terms to allow launch.",
    },
    {
        "template_id": "TASK_MKT_BUDGET_APPROVAL",
        "template_type": "TASK",
        "standard_title_ar": "الحملة التسويقية (3/7) — اعتماد الميزانية والتمويل وإصدار عقد الدعاية والفواتير",
        "standard_title_en": "Marketing Campaign (3/7) — Approve Budget, Ad Contract & Billing Invoices",
        "owner_role": "SALES_MANAGER",
        "default_sla_minutes": 480,
        "escalation_role": "FINANCE",
        "escalation_sla_minutes": 960,
        "next_template_id": "TASK_MKT_FINANCE_SETTLEMENT",
        "outcome_transitions": {
            "BUDGET_APPROVED": {
                "next_template_id": "TASK_MKT_FINANCE_SETTLEMENT",
                "label_ar": "💰 اعتماد الميزانية وإصدار عقد الدعاية وأمر التشغيل والفواتير",
                "label_en": "💰 Approve Budget, Generate Ad Contract & Billing Invoices",
                "description_ar": "تحديد مصدر التمويل وآلية السداد والمورد وإصدار العقد والفواتير وإحالة المسار للمالية/النشر",
                "description_en": "Confirm funding, payment terms, and vendor; issue contracts & invoices and route to Finance/Launch",
                "style": "success",
                "requires_fields": "mkt_budget",
            },
            "REVISE_SCOPE": {
                "next_template_id": "TASK_MKT_DEFINE_SCOPE",
                "label_ar": "↩️ إعادة لمراجعة النطاق والميزانية",
                "label_en": "↩️ Return for Scope & Budget Revision",
                "description_ar": "إعادة الحملة لفريق التسويق لتعديل النطاق أو تخفيض التكلفة المقترحة",
                "description_en": "Return campaign to marketing team to adjust scope or budget",
                "style": "warning",
                "requires_fields": None,
            },
        },
        "completion_criteria_ar": "اعتماد الميزانية ومصدر التمويل وآلية السداد (مسبق / آجل / محفظة) والمورد وإصدار عقد الدعاية والفواتير المحاسبية.",
        "completion_criteria_en": "Approve budget, funding source, payment terms (Prepaid/Postpaid/Wallet), and vendor; issue ad contract & invoices.",
    },
    {
        "template_id": "TASK_MKT_OWNER_AD_AUTH",
        "template_type": "TASK",
        "standard_title_ar": "الحملة التسويقية (2/7) — تفويض المالك وتصريح ترخيص الإعلان (فال)",
        "standard_title_en": "Marketing Campaign (2/7) — Owner Authorization & REGA FAL Ad Permit",
        "owner_role": "MARKETING",
        "default_sla_minutes": 480,
        "escalation_role": "SALES_MANAGER",
        "escalation_sla_minutes": 960,
        "next_template_id": "TASK_MKT_BUDGET_APPROVAL",
        "outcome_transitions": {
            "AUTHORIZED": {
                "next_template_id": "TASK_MKT_BUDGET_APPROVAL",
                "label_ar": "🪪 توثيق رقم ترخيص الإعلان (فال) وإصدار نموذج التفويض",
                "label_en": "🪪 Record REGA Ad Permit & Issue Authorization Doc",
                "description_ar": "تثبيت رقم ترخيص الإعلان وإصدار وثيقة تفويض وتصريح الإعلان آلياً وإحالتها لاعتماد الميزانية",
                "description_en": "Save REGA ad license, auto-generate REGA authorization document, and route to budget approval",
                "style": "success",
                "requires_fields": "mkt_auth",
            }
        },
        "completion_criteria_ar": "التحقق من صك الملكية وإدخال رقم ترخيص الإعلان العقاري من منصة الهيئة العامة للعقار وإصدار وثيقة التفويض.",
        "completion_criteria_en": "Verify title deed, enter REGA ad permit number, and issue official REGA ad authorization document.",
    },
    {
        "template_id": "TASK_MKT_DEFINE_SCOPE",
        "template_type": "TASK",
        "standard_title_ar": "الحملة التسويقية (1/7) — تحديد النطاق العقاري والوسائط",
        "standard_title_en": "Marketing Campaign (1/7) — Define Asset Scope & Media",
        "owner_role": "MARKETING",
        "default_sla_minutes": 240,
        "escalation_role": "SALES_MANAGER",
        "escalation_sla_minutes": 480,
        "next_template_id": "TASK_MKT_OWNER_AD_AUTH",
        "outcome_transitions": {
            "SCOPE_DEFINED": {
                "next_template_id": "TASK_MKT_OWNER_AD_AUTH",
                "label_ar": "✅ اعتماد النطاق العقاري والوسائط التسويقية",
                "label_en": "✅ Approve Asset Scope & Media Assets",
                "description_ar": "ربط المشروع/المبنى والمالك وتجهيز الصور والكروكيات والانتقال لتفويض وترخيص الإعلان",
                "description_en": "Link project/building/owner, verify media, and proceed to owner authorization & REGA permit",
                "style": "success",
                "requires_fields": "mkt_scope",
            }
        },
        "completion_criteria_ar": "تحديد الأصل العقاري (المشروع/المبنى) والمالك وعقد إدارة الأملاك والتأكد من جاهزية الصور والمخططات.",
        "completion_criteria_en": "Specify target project/building, property owner, management contract, and verify media readiness.",
    },
]


FINANCE_SETTLEMENT_SOP = (
    "sop-mkt-04-finance",
    "MKT_FINANCE",
    "TASK_MKT_FINANCE_SETTLEMENT",
    "المالية: سداد مستحق المورد الإعلاني وتأكيد تمويل الحملة",
    "Finance: Settle Ad Vendor Payable & Confirm Funding",
    "التحقق من سداد فاتورة المنصة الإعلانية (AP) وتحصيل حصة المالك (AR) إن وجدت قبل السماح ببث الإعلانات",
    "Verify or settle pending ad vendor AP voucher and owner AR invoice before authorizing campaign launch",
    "انتقال الحملة تلقائياً لفريق التسويق لنشر العروض وتفعيل روابط التتبع الذكية (UTM)",
    "Automatically unlock and route campaign to Marketing team for listing launch & UTM activation",
    "حماية التدفقات النقدية ومنع إطلاق حملات مدفوعة مسبقاً دون تغطية مالية ومطابقة محاسبية.",
    "Protect cash flow and prevent launching prepaid digital campaigns before vendor settlement.",
    "سداد كافة الفواتير المعلقة عبر المرجع البنكي، أو توثيق موافقة ائتمان مالي للدفع الآجل / المحفظة.",
    "All pending campaign invoices marked PAID with bank reference, or Finance approves POSTPAID/WALLET exception.",
    "يتم تحديث المصروف الفعلي للحملة (actual_spend) وتفتح مهمة النشر والإطلاق فوراً.",
    "Updates campaign actual_spend and automatically spawns TASK_MKT_LAUNCH_LISTINGS.",
    93,
    "CAMPAIGN",
    "PROC_MKT_FINANCE",
    "ACCOUNTANT",
    [
        {"step_no": 1, "title": "مراجعة فاتورة المورد الإعلاني", "description": "التحقق من رقم الفاتورة الضريبية/أمر الصرف والمبلغ شامل 15% ضريبة القيمة المضافة وبيانات المنصة."},
        {"step_no": 2, "title": "تأكيد التحويل البنكي أو موافقة الآجل", "description": "تنفيذ السداد وإدخال رقم المرجع البنكي لتحديث المصروف الفعلي، أو توثيق موافقة الدفع الآجل/المحفظة."},
        {"step_no": 3, "title": "إطلاق الإشارة لفريق التسويق", "description": "بمجرد التأكيد، يُفتح مسار النشر (TASK_MKT_LAUNCH_LISTINGS) لفريق التسويق لتشغيل الحملة."},
    ],
    [
        {"step_no": 1, "title": "Review Ad Vendor Payable", "description": "Verify invoice number, vendor details, and VAT-inclusive amount."},
        {"step_no": 2, "title": "Confirm Bank Transfer or Credit Terms", "description": "Record payment reference to update actual_spend, or document POSTPAID/WALLET approval."},
        {"step_no": 3, "title": "Unlock Marketing Launch", "description": "Spawns TASK_MKT_LAUNCH_LISTINGS so Marketing can activate the campaign."},
    ],
    "تم سداد مستحق المنصة الإعلانية وتأكيد المرجع البنكي والترخيص لفريق التسويق ببدء النشر.",
    "Settled advertising vendor payable with bank reference and authorized campaign launch.",
)


async def migrate_single_db(db_name: str):
    print(f"[{db_name}] Applying payment governance migration...")
    conn = await asyncpg.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", "5432")),
        user=os.getenv("DB_USER", "postgres"),
        password=os.getenv("DB_PASSWORD", ""),
        database=db_name,
    )
    try:
        async with conn.transaction():
            await conn.execute("""
                ALTER TABLE campaigns
                    ADD COLUMN IF NOT EXISTS payment_terms VARCHAR(20) NOT NULL DEFAULT 'PREPAID',
                    ADD COLUMN IF NOT EXISTS payment_terms_notes TEXT;
            """)
            await conn.execute("""
                DO $$
                BEGIN
                    IF NOT EXISTS (
                        SELECT 1 FROM pg_constraint WHERE conname = 'campaigns_payment_terms_check'
                    ) THEN
                        ALTER TABLE campaigns
                            ADD CONSTRAINT campaigns_payment_terms_check
                            CHECK (payment_terms IN ('PREPAID', 'POSTPAID', 'WALLET'));
                    END IF;
                END$$;
            """)

            for tmpl in UPDATED_TEMPLATES:
                outcomes_json = json.dumps(tmpl["outcome_transitions"], ensure_ascii=False)
                await conn.execute(
                    """
                    INSERT INTO workflow_templates (
                        template_id, template_type, standard_title_ar, standard_title_en,
                        owner_role, default_sla_minutes, escalation_role, escalation_sla_minutes,
                        next_template_id, outcome_transitions, completion_criteria_ar, completion_criteria_en,
                        created_at
                    ) VALUES (
                        $1, $2, $3, $4,
                        $5, $6, $7, $8,
                        $9, $10::json, $11, $12,
                        NOW()
                    )
                    ON CONFLICT (template_id) DO UPDATE SET
                        standard_title_ar = EXCLUDED.standard_title_ar,
                        standard_title_en = EXCLUDED.standard_title_en,
                        owner_role = EXCLUDED.owner_role,
                        default_sla_minutes = EXCLUDED.default_sla_minutes,
                        escalation_role = EXCLUDED.escalation_role,
                        escalation_sla_minutes = EXCLUDED.escalation_sla_minutes,
                        next_template_id = EXCLUDED.next_template_id,
                        outcome_transitions = EXCLUDED.outcome_transitions,
                        completion_criteria_ar = EXCLUDED.completion_criteria_ar,
                        completion_criteria_en = EXCLUDED.completion_criteria_en;
                    """,
                    tmpl["template_id"],
                    tmpl["template_type"],
                    tmpl["standard_title_ar"],
                    tmpl["standard_title_en"],
                    tmpl["owner_role"],
                    tmpl["default_sla_minutes"],
                    tmpl["escalation_role"],
                    tmpl["escalation_sla_minutes"],
                    tmpl["next_template_id"],
                    outcomes_json,
                    tmpl["completion_criteria_ar"],
                    tmpl["completion_criteria_en"],
                )

            (
                gid, stage_code, tmpl_id, name_ar, name_en,
                req_ar, req_en, next_ar, next_en, goal_ar, goal_en,
                cond_ar, cond_en, cons_ar, cons_en, disp_ord,
                ent_type, proc_code, role_code, steps_ar, steps_en,
                notes_ar, notes_en,
            ) = FINANCE_SETTLEMENT_SOP
            await conn.execute(
                """
                INSERT INTO workflow_sop_guidance (
                    guidance_id, stage_code, template_id, stage_name_ar, stage_name_en,
                    required_now_ar, required_now_en, next_action_ar, next_action_en,
                    step_goal_ar, step_goal_en, mandatory_conditions_ar, mandatory_conditions_en,
                    consequence_ar, consequence_en, display_order, is_active,
                    entity_type, procedure_code, responsible_role_code,
                    execution_steps_ar, execution_steps_en, sample_notes_ar, sample_notes_en,
                    created_at, updated_at
                ) VALUES (
                    $1, $2, $3, $4, $5,
                    $6, $7, $8, $9,
                    $10, $11, $12, $13,
                    $14, $15, $16, TRUE,
                    $17, $18, $19,
                    $20::jsonb, $21::jsonb, $22, $23,
                    NOW(), NOW()
                )
                ON CONFLICT (guidance_id) DO UPDATE SET
                    stage_name_ar = EXCLUDED.stage_name_ar,
                    stage_name_en = EXCLUDED.stage_name_en,
                    required_now_ar = EXCLUDED.required_now_ar,
                    required_now_en = EXCLUDED.required_now_en,
                    next_action_ar = EXCLUDED.next_action_ar,
                    next_action_en = EXCLUDED.next_action_en,
                    execution_steps_ar = EXCLUDED.execution_steps_ar,
                    execution_steps_en = EXCLUDED.execution_steps_en,
                    updated_at = NOW();
                """,
                gid, stage_code, tmpl_id, name_ar, name_en,
                req_ar, req_en, next_ar, next_en,
                goal_ar, goal_en, cond_ar, cond_en,
                cons_ar, cons_en, disp_ord,
                ent_type, proc_code, role_code,
                json.dumps(steps_ar, ensure_ascii=False),
                json.dumps(steps_en, ensure_ascii=False),
                notes_ar, notes_en,
            )
            await conn.execute("UPDATE workflow_sop_guidance SET display_order = 94 WHERE guidance_id = 'sop-mkt-04-launch';")
            await conn.execute("UPDATE workflow_sop_guidance SET display_order = 95 WHERE guidance_id = 'sop-mkt-05-review';")
            await conn.execute("UPDATE workflow_sop_guidance SET display_order = 96 WHERE guidance_id = 'sop-mkt-06-close';")

        print(f"[{db_name}] Payment governance migration completed.")
    finally:
        await conn.close()


async def main():
    for db in ("re_db", "redb"):
        await migrate_single_db(db)


if __name__ == "__main__":
    asyncio.run(main())
