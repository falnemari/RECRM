"""
Migration for Full Marketing, Advertising Contracting, Financial/Accounting (AR & AP),
Guided Sequential Campaign Workflow (6 Templates + SOP Guidance), and Agency P&L Integration.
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


MARKETING_VENDORS = [
    ("ven-mkt-aqar", "شركة منصة عقار للتسويق الإلكتروني (AQAR)", "+966920000101", "billing@aqar.fm", "300145890100003"),
    ("ven-mkt-bayut", "شركة بيوت ودبيزل للإعلانات العقارية (BAYUT)", "+966920000102", "finance@bayut.sa", "300145890200003"),
    ("ven-mkt-sahem", "منصة سهم العقارية (SAHEM)", "+966920000103", "billing@sahem.sa", "300145890300003"),
    ("ven-mkt-meta", "منصة ميتا وإنستغرام للأعمال (META Ads)", "+966920000104", "ads-ar@support.facebook.com", "300145890400003"),
    ("ven-mkt-whatsapp", "خدمات حملات واتساب للأعمال الموثقة (WhatsApp Business)", "+966920000105", "whatsapp-bsp@meta.com", "300145890500003"),
    ("ven-mkt-google", "شركة قوقل للخدمات الإعلانية (Google Ads)", "+966920000106", "collections-mena@google.com", "300145890600003"),
    ("ven-mkt-snapchat", "شركة سناب شات للإعلانات (Snap Inc. KSA)", "+966920000107", "ar-billing@snap.com", "300145890700003"),
    ("ven-mkt-tiktok", "منصة تيك توك للأعمال (TikTok For Business)", "+966920000108", "billing-mena@tiktok.com", "300145890800003"),
]


WORKFLOW_TEMPLATES = [
    {
        "template_id": "ACT_CAMPAIGN_STEP_COMPLETED",
        "template_type": "ACTIVITY",
        "standard_title_ar": "التسويق — توثيق إجراء مرحلة الحملة الإعلانية",
        "standard_title_en": "Marketing — Campaign Workflow Step Recorded",
        "owner_role": "MARKETING",
        "default_sla_minutes": 60,
        "escalation_role": "SALES_MANAGER",
        "escalation_sla_minutes": 120,
        "next_template_id": None,
        "outcome_transitions": None,
        "completion_criteria_ar": "توثيق تنفيذ إجراء الحملة التسويقية في السجل الزمني.",
        "completion_criteria_en": "Record campaign workflow execution milestone in activity log.",
    },
    {
        "template_id": "TASK_MKT_DEFINE_SCOPE",
        "template_type": "TASK",
        "standard_title_ar": "الحملة التسويقية (1/6) — تحديد النطاق العقاري والوسائط",
        "standard_title_en": "Marketing Campaign (1/6) — Define Asset Scope & Media",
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
    {
        "template_id": "TASK_MKT_OWNER_AD_AUTH",
        "template_type": "TASK",
        "standard_title_ar": "الحملة التسويقية (2/6) — تفويض المالك وتصريح ترخيص الإعلان (فال)",
        "standard_title_en": "Marketing Campaign (2/6) — Owner Authorization & REGA FAL Ad Permit",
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
        "template_id": "TASK_MKT_BUDGET_APPROVAL",
        "template_type": "TASK",
        "standard_title_ar": "الحملة التسويقية (3/6) — اعتماد الميزانية والتمويل وإصدار عقد الدعاية والفواتير",
        "standard_title_en": "Marketing Campaign (3/6) — Approve Budget, Ad Contract & Billing Invoices",
        "owner_role": "SALES_MANAGER",
        "default_sla_minutes": 480,
        "escalation_role": "FINANCE",
        "escalation_sla_minutes": 960,
        "next_template_id": "TASK_MKT_LAUNCH_LISTINGS",
        "outcome_transitions": {
            "BUDGET_APPROVED": {
                "next_template_id": "TASK_MKT_LAUNCH_LISTINGS",
                "label_ar": "💰 اعتماد الميزانية وإصدار عقد الدعاية وأمر التشغيل والفواتير",
                "label_en": "💰 Approve Budget, Generate Ad Contract & Billing Invoices",
                "description_ar": "تحديد مصدر التمويل والمورد وإصدار عقد خدمات الدعاية وأمر التشغيل وفواتير التحصيل/السداد آلياً",
                "description_en": "Confirm funding source & vendor, auto-generate ad contract, execution order, and AR/AP invoices",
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
        "completion_criteria_ar": "اعتماد الميزانية ومصدر التمويل (المكتب / المالك / مشترك) والمورد الإعلاني وإصدار عقد الدعاية والفواتير المحاسبية.",
        "completion_criteria_en": "Approve budget, funding source (Agency/Owner/Shared), ad vendor, and issue ad contract & financial invoices.",
    },
    {
        "template_id": "TASK_MKT_LAUNCH_LISTINGS",
        "template_type": "TASK",
        "standard_title_ar": "الحملة التسويقية (4/6) — نشر العروض الإعلانية وتفعيل روابط UTM",
        "standard_title_en": "Marketing Campaign (4/6) — Publish Listings & Activate UTM Tracking",
        "owner_role": "MARKETING",
        "default_sla_minutes": 360,
        "escalation_role": "SALES_MANAGER",
        "escalation_sla_minutes": 720,
        "next_template_id": "TASK_MKT_MID_REVIEW",
        "outcome_transitions": {
            "LAUNCHED": {
                "next_template_id": "TASK_MKT_MID_REVIEW",
                "label_ar": "🚀 تأكيد نشر الإعلانات وتفعيل الحملة على القناة",
                "label_en": "🚀 Confirm Listings Published & Campaign Live",
                "description_ar": "تحويل حالة الحملة إلى نشطة (ACTIVE) ونشر العروض المرتبطة وجدولة مراجعة منتصف المدة",
                "description_en": "Set campaign status to ACTIVE, publish draft campaign listings, and schedule mid-campaign review",
                "style": "success",
                "requires_fields": "mkt_launch",
            }
        },
        "completion_criteria_ar": "نشر العروض الإعلانية المرتبطة بالحملة وتفعيل روابط التتبع الذكية (UTM) وإطلاق الحملة رسمياً.",
        "completion_criteria_en": "Publish linked property listings, verify UTM tracking links, and set campaign live.",
    },
    {
        "template_id": "TASK_MKT_MID_REVIEW",
        "template_type": "TASK",
        "standard_title_ar": "الحملة التسويقية (5/6) — مراجعة منتصف المدة ومؤشرات المشاهدات والنقرات",
        "standard_title_en": "Marketing Campaign (5/6) — Mid-Campaign Performance & CTR Review",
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
        "template_id": "TASK_MKT_CLOSE_SETTLE",
        "template_type": "TASK",
        "standard_title_ar": "الحملة التسويقية (6/6) — إغلاق الحملة وإيقاف الإعلانات والمطابقة المالية",
        "standard_title_en": "Marketing Campaign (6/6) — Close Campaign, Pause Ads & Financial Settlement",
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
]


SOP_GUIDANCE_ITEMS = [
    (
        "sop-mkt-01-scope",
        "MKT_SCOPE",
        "TASK_MKT_DEFINE_SCOPE",
        "تحديد النطاق العقاري والوسائط التسويقية للحملة",
        "Define Campaign Asset Scope & Media",
        "ربط الحملة بالمشروع أو المبنى والمالك وعقد إدارة الأملاك والتأكد من توفر الصور والكروكيات",
        "Bind campaign to project/building, owner, and PMC contract, and verify media assets",
        "تجهيز ملف تفويض المالك واستخراج رقم ترخيص الإعلان العقاري (فال)",
        "Prepare owner authorization and obtain REGA FAL ad license number",
        "ضمان دقة بيانات العقار والمالك والصك قبل إصدار أي عقود أو منشورات إعلانية.",
        "Ensure accurate property, owner, and title deed metadata before issuing contracts or ads.",
        "وجود صك ملكية موثق أو عقد إدارة أملاك/وساطة سارٍ مع المالك.",
        "Valid title deed or active property management / brokerage contract with the owner.",
        "اعتماد بيانات العقار والمالك تلقائياً في كافة عقود ومستندات الحملة اللاحقة.",
        "Auto-populates real owner, building, and deed details across all campaign documents.",
        90,
        "CAMPAIGN",
        "PROC_MKT_SCOPE",
        "MARKETING",
        [
            {"step_no": 1, "title": "تحديد الأصل العقاري والمالك", "description": "اختيار المشروع أو المبنى والمالك وعقد إدارة الأملاك المرتبط بالحملة."},
            {"step_no": 2, "title": "فحص معرض الصور والكروكيات", "description": "التأكد من رفع الصور التسويقية ومخططات الأدوار على المشروع أو المبنى أو الوحدات."},
            {"step_no": 3, "title": "تأكيد القناة الإعلانية المستهدفة", "description": "مراجعة ملائمة القناة المختارة (عقار، بيوت، واتساب، سناب، قوقل) لشريحة المستأجرين أو المشترين."},
        ],
        [
            {"step_no": 1, "title": "Select Target Asset & Owner", "description": "Link project/building, property owner, and management contract to the campaign."},
            {"step_no": 2, "title": "Verify Media & Floor Plans", "description": "Confirm marketing photos and floor plans are uploaded on the building or units."},
            {"step_no": 3, "title": "Confirm Advertising Channel", "description": "Validate target digital channel alignment with target buyer/tenant segment."},
        ],
        "تم ربط الحملة بمبنى المكاتب والعيادات وعقد إدارة الأملاك والتأكد من جاهزية الصور والمخططات.",
        "Linked campaign to commercial building and PMC contract; media assets and floor plans verified.",
    ),
    (
        "sop-mkt-02-auth",
        "MKT_AUTH",
        "TASK_MKT_OWNER_AD_AUTH",
        "تفويض المالك وتوثيق تصريح ترخيص الإعلان (فال)",
        "Owner Ad Authorization & REGA FAL Permit",
        "إدخال رقم ترخيص الإعلان العقاري (فال) وإصدار وثيقة تفويض وتصريح الإعلان النظامية",
        "Record REGA ad license number and generate official REGA ad authorization document",
        "إحالة الحملة لمدير المبيعات والمالية لاعتماد الميزانية وإصدار عقد الدعاية والفواتير",
        "Route campaign to Sales Manager & Finance for budget approval, ad contract, and invoicing",
        "الامتثال الكامل لضوابط الإعلانات العقارية الصادرة عن الهيئة العامة للعقار قبل النشر.",
        "Full compliance with REGA real estate advertising regulations prior to publication.",
        "مطابقة رقم الصك وهوية المالك ورقم رخصة فال للوساطة والتسويق (1200050420).",
        "Match title deed number, owner ID, and brokerage FAL license (1200050420).",
        "توليد وأرشفة وثيقة (تفويض وتصريح إعلان عقاري — فال) رسمياً في خزينة المستندات.",
        "Auto-generates and archives REGA_AD_AUTHORIZATION PDF in the document vault.",
        91,
        "CAMPAIGN",
        "PROC_MKT_AUTH",
        "MARKETING",
        [
            {"step_no": 1, "title": "استخراج ترخيص الإعلان من منصة الهيئة", "description": "تسجيل بيانات الصك والمفوض عبر منصة الهيئة العامة للعقار والحصول على رقم ترخيص الإعلان."},
            {"step_no": 2, "title": "تدوين رقم الترخيص في المهمة", "description": "إدخال رقم ترخيص الإعلان المعتمد في حقل الترخيص المخصص داخل نافذة تنفيذ المهمة."},
            {"step_no": 3, "title": "إصدار وثيقة التفويض النظامية", "description": "عند الإنجاز يصدر النظام تلقائياً وثيقة تفويض وتصريح الإعلان العقاري ويحفظها في ملف الحملة."},
        ],
        [
            {"step_no": 1, "title": "Obtain REGA Ad Permit", "description": "Register deed and brokerage details on REGA portal to obtain ad permit number."},
            {"step_no": 2, "title": "Enter Permit Number", "description": "Input official REGA ad license number in the task completion form."},
            {"step_no": 3, "title": "Auto-Generate Authorization PDF", "description": "System automatically generates and seals REGA_AD_AUTHORIZATION in the vault."},
        ],
        "تم استيفاء تفويض المالك وتوثيق رقم ترخيص الإعلان العقاري من منصة الهيئة العامة للعقار.",
        "Owner authorization verified and REGA real estate ad license number recorded.",
    ),
    (
        "sop-mkt-03-budget",
        "MKT_BUDGET",
        "TASK_MKT_BUDGET_APPROVAL",
        "اعتماد الميزانية والتمويل وإصدار عقد الدعاية والفواتير",
        "Approve Budget, Funding, Ad Contract & Invoices",
        "تحديد مصدر تمويل الحملة (المكتب / المالك / مشترك) واختيار المورد الإعلاني واعتماد الميزانية",
        "Confirm funding source (Agency/Owner/Shared), select ad vendor, and approve campaign budget",
        "إصدار عقد الدعاية وأمر التشغيل والفواتير المحاسبية آلياً والانتقال لنشر العروض",
        "Auto-issue ad contract, execution order, and AR/AP invoices, then advance to listing launch",
        "ضبط حوكمة المصروفات الإعلانية وربطها آلياً بشاشة المالية والعقود وحسابات الملاك والموردين.",
        "Enforce financial governance by linking campaign budgets directly to AR/AP invoices in Finance.",
        "تحديد الميزانية المعتمدة والمورد الإعلاني ونسبة مشاركة المالك إن وجدت.",
        "Specify approved budget, advertising platform vendor, and owner share percentage if applicable.",
        "إصدار عقد الدعاية وأمر التشغيل وفاتورة المالك الضريبية (AR) ومستند استحقاق المورد (AP) دون تكرار.",
        "Idempotently issues ADVERTISING_MEDIA_CONTRACT, CAMPAIGN_EXECUTION_ORDER, and AR/AP invoices.",
        92,
        "CAMPAIGN",
        "PROC_MKT_BUDGET",
        "SALES_MANAGER",
        [
            {"step_no": 1, "title": "تحديد هيكل التمويل", "description": "اختيار هل الحملة ممولة من ميزانية المكتب (AGENCY) أو على حساب المالك (OWNER) أو مشتركة (SHARED)."},
            {"step_no": 2, "title": "تحديد المورد / المنصة الإعلانية", "description": "اختيار المنصة أو وكالة الدعاية المستحقة للسداد لإدراج فاتورتها ضمن مستحقات الموردين للفريق المالي."},
            {"step_no": 3, "title": "الإصدار المالي والتعاقدي الآلي", "description": "يُصدر النظام عقد خدمات الدعاية وأمر التشغيل والفواتير الضريبية ومطالبات السداد في المالية والعقود."},
        ],
        [
            {"step_no": 1, "title": "Set Funding Structure", "description": "Choose AGENCY, OWNER, or SHARED funding and owner contribution percentage."},
            {"step_no": 2, "title": "Assign Ad Platform Vendor", "description": "Select the advertising vendor so Finance receives an official AP payable voucher."},
            {"step_no": 3, "title": "Auto-Generate Contracts & Invoices", "description": "System issues ad contract, execution order, and AR/AP invoices automatically."},
        ],
        "تم اعتماد ميزانية الحملة ومصدر التمويل والمورد الإعلاني وإصدار عقد الدعاية والفواتير المالية.",
        "Approved campaign budget, funding split, and vendor; ad contract and AR/AP invoices generated.",
    ),
    (
        "sop-mkt-04-launch",
        "MKT_LAUNCH",
        "TASK_MKT_LAUNCH_LISTINGS",
        "نشر العروض الإعلانية وفحص FAL وتفعيل الحملة",
        "Publish Campaign Listings & Activate UTM Links",
        "مراجعة مسودات الإعلانات المرتبطة بالحملة ونشرها وتفعيل روابط التتبع الذكية (UTM)",
        "Verify and publish campaign listings and activate smart UTM tracking links",
        "متابعة تدفق الطلبات المستقطبة وجدولة مراجعة الأداء في منتصف مدة الحملة",
        "Monitor inbound attributed leads and schedule mid-campaign performance review",
        "إطلاق الحملة الإعلانية رسمياً مع ضمان ربط كل استفسار وارد بالحملة والإعلان الصحيح.",
        "Launch campaign live with full UTM & single-entry lead attribution readiness.",
        "وجود إعلان واحد على الأقل مرتبط بالحملة ومستوفٍ لبيانات السعر والصور والترخيص.",
        "At least one compliant listing linked to the campaign with pricing, media, and FAL license.",
        "تتحول الحملة إلى نشطة (ACTIVE) وتُنشر مسودات الإعلانات المرتبطة بها تلقائياً.",
        "Sets campaign status to ACTIVE and publishes draft listings linked to the campaign.",
        93,
        "CAMPAIGN",
        "PROC_MKT_LAUNCH",
        "MARKETING",
        [
            {"step_no": 1, "title": "فحص المنشورات الإعلانية المرتبطة", "description": "التأكد من ربط العروض الإعلانية (وحدة / باقة وحدات / مبنى) بالحملة واكتمال الصور."},
            {"step_no": 2, "title": "نسخ وتفعيل رابط التتبع UTM", "description": "تضمين رابط التتبع الذكي في المنصة الإعلانية وحملات واتساب لضمان دقة نسب الاستقطاب."},
            {"step_no": 3, "title": "تفعيل النشر الرسمي", "description": "اعتماد الإطلاق لتنشيط الحملة ونشر العروض المسودة المرتبطة بها."},
        ],
        [
            {"step_no": 1, "title": "Verify Linked Listings", "description": "Confirm unit/multi-unit/building listings are attached to the campaign with photos."},
            {"step_no": 2, "title": "Deploy UTM Tracking Link", "description": "Attach campaign UTM URL to ad creatives and WhatsApp CTAs."},
            {"step_no": 3, "title": "Activate Campaign & Publish", "description": "Mark task launched to activate campaign and publish linked draft listings."},
        ],
        "تم نشر الإعلانات المرتبطة وتفعيل روابط UTM وتحويل الحملة إلى سارية (ACTIVE).",
        "Published linked listings, deployed UTM tracking URLs, and activated campaign.",
    ),
    (
        "sop-mkt-05-review",
        "MKT_REVIEW",
        "TASK_MKT_MID_REVIEW",
        "مراجعة منتصف المدة وتحديث المشاهدات والنقرات",
        "Mid-Campaign Impressions, Clicks & Lead Quality Review",
        "إدخال إحصائيات مرات الظهور (Impressions) والنقرات (Clicks) ومراجعة معدل التحويل",
        "Enter platform impressions and clicks and evaluate CTR, CPC, and lead qualification rate",
        "استكمال التشغيل حتى نهاية الفترة ثم الانتقال لإغلاق الحملة والمطابقة المالية",
        "Continue optimized run until end date, then proceed to closure and financial settlement",
        "تحسين كفاءة الإنفاق الإعلاني عبر قياس تكلفة النقرة (CPC) وتكلفة العميل المؤهل (CPQL).",
        "Optimize ad spend efficiency by tracking CTR%, CPC, and Cost Per Qualified Lead (CPQL).",
        "تحديث قراءات المشاهدات والنقرات الفعلية من لوحة تحكم المنصة الإعلانية.",
        "Enter actual impressions and clicks from the advertising platform dashboard.",
        "تحديث مؤشرات الأداء الرقمية للحملة فوراً في لوحة التسويق وتقارير الربحية.",
        "Updates live CTR%, CPC, and CPQL indicators across marketing dashboards and P&L reports.",
        94,
        "CAMPAIGN",
        "PROC_MKT_REVIEW",
        "MARKETING",
        [
            {"step_no": 1, "title": "سحب قراءات المنصة الإعلانية", "description": "قراءة إجمالي مرات الظهور والنقرات الفريدة من حساب الإعلانات في عقار أو ميتا أو قوقل."},
            {"step_no": 2, "title": "مراجعة جودة الطلبات المستقطبة", "description": "مقارنة عدد الطلبات الواردة بعدد الطلبات المؤهلة فعلياً لدى فريق المبيعات والتأجير."},
            {"step_no": 3, "title": "تحديث المؤشرات أو تمديد المراجعة", "description": "حفظ القراءات للانتقال لمرحلة الإغلاق أو جدولة مراجعة دورية إضافية."},
        ],
        [
            {"step_no": 1, "title": "Fetch Platform Analytics", "description": "Pull total impressions and clicks from Aqar, Bayut, Meta, or Google Ads console."},
            {"step_no": 2, "title": "Audit Inbound Lead Quality", "description": "Compare total captured leads against qualified leads in the sales/leasing pipeline."},
            {"step_no": 3, "title": "Log Metrics & Decide Next Step", "description": "Save metrics and advance to final settlement or schedule another review cycle."},
        ],
        "تم تحديث قراءات المشاهدات والنقرات ومراجعة كفاءة الاستقطاب وتكلفة العميل المؤهل.",
        "Updated impressions and clicks readings and audited lead conversion efficiency.",
    ),
    (
        "sop-mkt-06-close",
        "MKT_CLOSE",
        "TASK_MKT_CLOSE_SETTLE",
        "إغلاق الحملة وإيقاف الإعلانات والمطابقة المالية الختامية",
        "Campaign Closure, Listing Pause & Financial Reconciliation",
        "تثبيت القراءات الختامية وإغلاق الحملة وإيقاف الإعلانات النشطة ومراجعة سداد الفواتير",
        "Lock final metrics, complete campaign, pause dedicated listings, and verify AR/AP settlement",
        "اكتمال دورة حياة الحملة التسويقية وإصدار تقرير صافي الربحية (Net Agency P&L)",
        "Campaign lifecycle completed; Net Agency Marketing P&L finalized in reports",
        "إزالة الإعلانات المنتهية التزاماً بضوابط الهيئة العامة للعقار وإقفال حساب الحملة محاسبياً.",
        "Remove expired ads per REGA compliance rules and close campaign financial accounting.",
        "تأكيد القراءات النهائية للمشاهدات والنقرات ومراجعة حالة الفواتير المرتبطة بالحملة.",
        "Confirm final impressions/clicks and verify linked AR/AP invoice statuses.",
        "تتحول الحملة إلى مكتملة (COMPLETED) وتتوقف الإعلانات النشطة المرتبطة بها تلقائياً.",
        "Marks campaign COMPLETED and automatically pauses its active listings.",
        95,
        "CAMPAIGN",
        "PROC_MKT_CLOSE",
        "MARKETING",
        [
            {"step_no": 1, "title": "تثبيت الإحصائيات الختامية", "description": "إدخال القراءة النهائية للمشاهدات والنقرات حتى لحظة إيقاف البث الإعلاني."},
            {"step_no": 2, "title": "إيقاف المنشورات الإعلانية", "description": "يقوم النظام تلقائياً بإيقاف العروض المنشورة المرتبطة بالحملة منعاً لبقاء إعلانات منتهية."},
            {"step_no": 3, "title": "المطابقة مع المالية وتقرير الربحية", "description": "مراجعة صافي ربح أو خسارة المكتب من الحملة بعد احتساب السعي وأتعاب الإدارة ومصروفات المورد."},
        ],
        [
            {"step_no": 1, "title": "Lock Final Campaign Analytics", "description": "Record final cumulative impressions and clicks at campaign end."},
            {"step_no": 2, "title": "Auto-Pause Published Listings", "description": "System pauses published listings tied to the closed campaign for REGA compliance."},
            {"step_no": 3, "title": "Review Net Agency P&L", "description": "Inspect final agency net profit/loss across brokerage, PMC fees, ad spend, and commissions."},
        ],
        "تم إغلاق الحملة رسمياً وإيقاف الإعلانات المرتبطة بها واعتماد القراءات والتسوية المالية.",
        "Campaign officially closed, linked listings paused, and final P&L metrics locked.",
    ),
]


async def migrate_single_db(db_name: str):
    print(f"[{db_name}] Connecting...")
    conn = await asyncpg.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", "5432")),
        user=os.getenv("DB_USER", "postgres"),
        password=os.getenv("DB_PASSWORD", ""),
        database=db_name,
    )
    try:
        async with conn.transaction():
            # 1. Expand campaigns table
            await conn.execute("""
                ALTER TABLE campaigns
                    ADD COLUMN IF NOT EXISTS owner_customer_id VARCHAR REFERENCES customers(customer_id) ON UPDATE CASCADE ON DELETE SET NULL,
                    ADD COLUMN IF NOT EXISTS management_contract_id VARCHAR REFERENCES management_contracts(management_contract_id) ON UPDATE CASCADE ON DELETE SET NULL,
                    ADD COLUMN IF NOT EXISTS project_id VARCHAR REFERENCES projects(project_id) ON UPDATE CASCADE ON DELETE SET NULL,
                    ADD COLUMN IF NOT EXISTS building_id VARCHAR REFERENCES buildings(building_id) ON UPDATE CASCADE ON DELETE SET NULL,
                    ADD COLUMN IF NOT EXISTS vendor_id VARCHAR REFERENCES vendors(vendor_id) ON UPDATE CASCADE ON DELETE SET NULL,
                    ADD COLUMN IF NOT EXISTS funding_source VARCHAR(20) NOT NULL DEFAULT 'AGENCY',
                    ADD COLUMN IF NOT EXISTS owner_share_percent NUMERIC(5,2) NOT NULL DEFAULT 0.00,
                    ADD COLUMN IF NOT EXISTS actual_spend NUMERIC(14,2) NOT NULL DEFAULT 0.00,
                    ADD COLUMN IF NOT EXISTS rega_ad_license_number VARCHAR(64);
            """)

            await conn.execute("""
                DO $$
                BEGIN
                    IF NOT EXISTS (
                        SELECT 1 FROM pg_constraint WHERE conname = 'campaigns_funding_source_check'
                    ) THEN
                        ALTER TABLE campaigns
                            ADD CONSTRAINT campaigns_funding_source_check
                            CHECK (funding_source IN ('AGENCY', 'OWNER', 'SHARED'));
                    END IF;
                END$$;
            """)

            # 2. Expand invoices table for Campaign AR & Vendor AP billing
            await conn.execute("""
                ALTER TABLE invoices
                    ALTER COLUMN payer_customer_id DROP NOT NULL,
                    ADD COLUMN IF NOT EXISTS campaign_id VARCHAR REFERENCES campaigns(campaign_id) ON UPDATE CASCADE ON DELETE SET NULL,
                    ADD COLUMN IF NOT EXISTS vendor_id VARCHAR REFERENCES vendors(vendor_id) ON UPDATE CASCADE ON DELETE SET NULL,
                    ADD COLUMN IF NOT EXISTS direction VARCHAR(10) NOT NULL DEFAULT 'AR';
            """)

            await conn.execute("""
                DO $$
                BEGIN
                    IF NOT EXISTS (
                        SELECT 1 FROM pg_constraint WHERE conname = 'invoices_direction_check'
                    ) THEN
                        ALTER TABLE invoices
                            ADD CONSTRAINT invoices_direction_check
                            CHECK (direction IN ('AR', 'AP'));
                    END IF;
                END$$;
            """)

            await conn.execute("CREATE INDEX IF NOT EXISTS idx_invoices_campaign_id ON invoices(campaign_id);")
            await conn.execute("CREATE INDEX IF NOT EXISTS idx_invoices_direction ON invoices(direction);")

            # 3. Expand tasks & activities with campaign_id
            await conn.execute("""
                ALTER TABLE tasks
                    ADD COLUMN IF NOT EXISTS campaign_id VARCHAR REFERENCES campaigns(campaign_id) ON UPDATE CASCADE ON DELETE SET NULL;
                ALTER TABLE activities
                    ADD COLUMN IF NOT EXISTS campaign_id VARCHAR REFERENCES campaigns(campaign_id) ON UPDATE CASCADE ON DELETE SET NULL;
                CREATE INDEX IF NOT EXISTS idx_tasks_campaign_id ON tasks(campaign_id);
                CREATE INDEX IF NOT EXISTS idx_activities_campaign_id ON activities(campaign_id);
            """)

            # 4. Seed standard Saudi advertising platform vendors
            org_id = await conn.fetchval("SELECT organization_id FROM organizations ORDER BY created_at ASC LIMIT 1")
            if org_id:
                for vid, vname, vphone, vemail, vtax in MARKETING_VENDORS:
                    await conn.execute(
                        """
                        INSERT INTO vendors (vendor_id, organization_id, vendor_name, phone, email, tax_number, status)
                        VALUES ($1, $2, $3, $4, $5, $6, 'ACTIVE')
                        ON CONFLICT (vendor_id) DO UPDATE SET
                            vendor_name = EXCLUDED.vendor_name,
                            tax_number = COALESCE(vendors.tax_number, EXCLUDED.tax_number)
                        """,
                        vid, org_id, vname, vphone, vemail, vtax
                    )

            # 5. Backfill campaign asset/owner/vendor links cleanly where linked listings exist
            await conn.execute("""
                WITH camp_resolved AS (
                    SELECT DISTINCT ON (c.campaign_id)
                        c.campaign_id,
                        COALESCE(lst.building_id, u.building_id) AS bld_id,
                        COALESCE(lst.project_id, b.project_id, u.project_id) AS prj_id,
                        COALESCE(b.owner_customer_id, p.owner_customer_id, u.owner_customer_id) AS own_id,
                        mc.management_contract_id AS pmc_id,
                        lst.external_listing_id AS fal_ad_no
                    FROM campaigns c
                    JOIN listings lst ON lst.campaign_id = c.campaign_id
                    LEFT JOIN units u ON u.unit_id = COALESCE(
                        lst.unit_id,
                        (SELECT lu.unit_id FROM listing_units lu WHERE lu.listing_id = lst.listing_id LIMIT 1)
                    )
                    LEFT JOIN buildings b ON b.building_id = COALESCE(lst.building_id, u.building_id)
                    LEFT JOIN projects p ON p.project_id = COALESCE(lst.project_id, b.project_id, u.project_id)
                    LEFT JOIN management_contracts mc ON mc.status = 'ACTIVE' AND (
                        EXISTS (SELECT 1 FROM managed_buildings mb WHERE mb.management_contract_id = mc.management_contract_id AND mb.building_id = COALESCE(lst.building_id, u.building_id))
                        OR EXISTS (SELECT 1 FROM managed_projects mp WHERE mp.management_contract_id = mc.management_contract_id AND mp.project_id = COALESCE(lst.project_id, b.project_id, u.project_id))
                        OR EXISTS (SELECT 1 FROM managed_units mu WHERE mu.management_contract_id = mc.management_contract_id AND mu.unit_id = u.unit_id)
                    )
                    ORDER BY c.campaign_id, lst.listing_id ASC
                )
                UPDATE campaigns c
                SET building_id = COALESCE(c.building_id, cr.bld_id),
                    project_id = COALESCE(c.project_id, cr.prj_id),
                    owner_customer_id = COALESCE(c.owner_customer_id, cr.own_id),
                    management_contract_id = COALESCE(c.management_contract_id, cr.pmc_id),
                    rega_ad_license_number = COALESCE(c.rega_ad_license_number, cr.fal_ad_no)
                FROM camp_resolved cr
                WHERE c.campaign_id = cr.campaign_id;
            """)

            # Auto-map default ad vendor by channel where vendor_id is NULL
            await conn.execute("""
                UPDATE campaigns
                SET vendor_id = CASE UPPER(COALESCE(channel, ''))
                    WHEN 'AQAR' THEN 'ven-mkt-aqar'
                    WHEN 'BAYUT' THEN 'ven-mkt-bayut'
                    WHEN 'SAHEM' THEN 'ven-mkt-sahem'
                    WHEN 'META_INSTAGRAM' THEN 'ven-mkt-meta'
                    WHEN 'WHATSAPP_CAMPAIGN' THEN 'ven-mkt-whatsapp'
                    WHEN 'GOOGLE_SEARCH' THEN 'ven-mkt-google'
                    WHEN 'SNAPCHAT_ADS' THEN 'ven-mkt-snapchat'
                    WHEN 'TIKTOK_ADS' THEN 'ven-mkt-tiktok'
                    ELSE vendor_id
                END
                WHERE vendor_id IS NULL AND EXISTS (SELECT 1 FROM vendors WHERE vendor_id = 'ven-mkt-aqar');
            """)

            # 6. Deduplicate existing duplicate active campaign documents (keep latest or earliest single ACTIVE per campaign+type, archive redundant duplicates)
            await conn.execute("""
                WITH ranked_camp_docs AS (
                    SELECT
                        d.document_id,
                        ROW_NUMBER() OVER (
                            PARTITION BY d.document_type_id, (d.metadata->>'campaign_id')
                            ORDER BY d.created_at ASC, d.document_id ASC
                        ) AS rn
                    FROM documents d
                    JOIN document_types dt ON d.document_type_id = dt.document_type_id
                    WHERE d.status = 'ACTIVE'
                      AND (d.metadata->>'campaign_id') IS NOT NULL
                      AND dt.code IN ('ADVERTISING_MEDIA_CONTRACT', 'REGA_AD_AUTHORIZATION', 'CAMPAIGN_EXECUTION_ORDER')
                )
                UPDATE documents d
                SET status = 'ARCHIVED',
                    notes = COALESCE(d.notes, '') || ' [أرشفة تلقائية لمنع ازدواجية عقود الحملة]'
                FROM ranked_camp_docs r
                WHERE d.document_id = r.document_id AND r.rn > 1;
            """)

            # 7. Seed 6 sequential Marketing Workflow Templates + Activity template
            # Insert in reverse chain order (or upsert with next_template_id deferred) in case of FK on next_template_id
            for tmpl in reversed(WORKFLOW_TEMPLATES):
                outcomes_json = json.dumps(tmpl["outcome_transitions"], ensure_ascii=False) if tmpl["outcome_transitions"] else None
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

            # 8. Seed SOP step-by-step guidance in workflow_sop_guidance
            for item in SOP_GUIDANCE_ITEMS:
                (
                    gid, stage_code, tmpl_id, name_ar, name_en,
                    req_ar, req_en, next_ar, next_en, goal_ar, goal_en,
                    cond_ar, cond_en, cons_ar, cons_en, disp_ord,
                    ent_type, proc_code, role_code, steps_ar, steps_en,
                    notes_ar, notes_en,
                ) = item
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
                        stage_code = EXCLUDED.stage_code,
                        template_id = EXCLUDED.template_id,
                        stage_name_ar = EXCLUDED.stage_name_ar,
                        stage_name_en = EXCLUDED.stage_name_en,
                        required_now_ar = EXCLUDED.required_now_ar,
                        required_now_en = EXCLUDED.required_now_en,
                        next_action_ar = EXCLUDED.next_action_ar,
                        next_action_en = EXCLUDED.next_action_en,
                        step_goal_ar = EXCLUDED.step_goal_ar,
                        step_goal_en = EXCLUDED.step_goal_en,
                        mandatory_conditions_ar = EXCLUDED.mandatory_conditions_ar,
                        mandatory_conditions_en = EXCLUDED.mandatory_conditions_en,
                        consequence_ar = EXCLUDED.consequence_ar,
                        consequence_en = EXCLUDED.consequence_en,
                        display_order = EXCLUDED.display_order,
                        entity_type = EXCLUDED.entity_type,
                        procedure_code = EXCLUDED.procedure_code,
                        responsible_role_code = EXCLUDED.responsible_role_code,
                        execution_steps_ar = EXCLUDED.execution_steps_ar,
                        execution_steps_en = EXCLUDED.execution_steps_en,
                        sample_notes_ar = EXCLUDED.sample_notes_ar,
                        sample_notes_en = EXCLUDED.sample_notes_en,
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

        print(f"[{db_name}] Migration completed successfully.")
    finally:
        await conn.close()


async def main():
    for db in ("re_db", "redb"):
        await migrate_single_db(db)


if __name__ == "__main__":
    asyncio.run(main())
