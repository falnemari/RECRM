/**
 * ============================================================================
 * وحدة شاشة المهام (01): الحالة العامة، الجدول الرئيسي، الفلاتر، والإقلاع الآمن
 * File: src/ui/js/tasks/01-state-and-table.js
 * ============================================================================
 * الهدف المعماري (Architectural Purpose):
 *   يمثل هذا الملف النواة الأساسية المستقلة لشاشة المهام والاتصالات (tasks.html).
 *   تم فصل هذا الملف مع مشغّل الإقلاع (DOMContentLoaded) وحارس صحة الوحدات بحيث
 *   يضمن تحميل وعرض جدول المهام الرئيسي والمؤشرات بنسبة 100% دائماً، حتى لو حدث
 *   أي خطأ نحوي أو برمجي مستقبلاً في أي من ملفات النوافذ الفرعية (02 إلى 08).
 *
 * الأقسام الداخلية:
 *   1. سجل فحص صحة الوحدات وحارس تشخيص الأخطاء (RECRM_TASKS_MODULES).
 *   2. الثوابت والمتغيرات العامة المشتركة والقاموس اللغوي (i18nData).
 *   3. إدارة الخطوط، اللغة (عربي/إنجليزي)، والتنقل بين التبويبات.
 *   4. مؤشرات الأداء، فلاتر الموظفين (مهامي)، البحث، والترقيم الصفحي.
 *   5. تحميل ورسم جدول المهام الرئيسي (loadTasks / renderTasks).
 *   6. مشغّل الإقلاع المحمي (DOMContentLoaded Bootstrap).
 *
 * المسارات الخلفية المرتبطة (Backend Endpoints):
 *   - GET /api/v1/workflow-templates
 *   - GET /api/v1/communications/summary
 *   - GET /api/v1/tasks
 * ============================================================================
 */

// --- 1. حارس عزل الأعطال وسجل صحة وحدات شاشة المهام (Fault-Isolation & Health Registry) ---
window.RECRM_TASKS_MODULES = {
    expected: [
        '01-state-and-table',
        '02-catalogs-sop-and-outcomes',
        '03-unit-matching',
        '04-decision-support-and-docs',
        '05-marketing-workflow',
        '06-investment-underwriting',
        '07-completion-engine',
        '08-activities-comms-and-modals'
    ],
    loaded: [],
    errors: []
};

/**
 * registerTasksModule: تسجيل نجاح تحميل كل وحدة جافاسكربت فرعية لأغراض الفحص والتشخيص.
 */
window.registerTasksModule = function(moduleName) {
    if (!window.RECRM_TASKS_MODULES.loaded.includes(moduleName)) {
        window.RECRM_TASKS_MODULES.loaded.push(moduleName);
    }
};

// رصد أي خطأ نحوي أو تشغيلي في الملفات الفرعية دون إيقاف الجدول الرئيسي
window.addEventListener('error', function(evt) {
    const src = (evt && evt.filename) ? evt.filename : '';
    if (src.includes('/js/tasks/')) {
        const shortFile = src.split('/js/tasks/')[1]?.split('?')[0] || src;
        const errInfo = `${shortFile}:${evt.lineno || '?'} — ${evt.message || 'Script Error'}`;
        window.RECRM_TASKS_MODULES.errors.push(errInfo);
        console.error('[RECRM Tasks Module Guard]', errInfo);
    }
});

const API_BASE = (() => {
    if (window.location.protocol === 'file:') return 'http://localhost:8000';
    if (window.location.port === '8000' || window.location.port === '') return '';
    const host = window.location.hostname || 'localhost';
    return `${window.location.protocol}//${host}:8000`;
})();

const i18nData = {
    en: {
        office_title_header: "Al-Nemari Real Estate Services",
        office_banner_title: "Muath Khidr Al-Nemari Real Estate Services Office",
        office_banner_subtitle: "Muath Khidr Al-Nemari Real Estate Services Office",
        lbl_font_prefix: "🔤 Font:",
        badge_tasks: "Tasks & Communications",
        nav_dashboard: "Dashboard", nav_customers: "Customers 360", nav_leads: "Leads",
        nav_properties: "Properties", nav_sales: "Sales Pipeline", nav_finance: "Finance & Contracts",
        nav_management: "Property Management", nav_tasks: "Tasks & Activities",
        nav_documents: "Documents & Files", nav_marketing: "Marketing & Campaigns", nav_listings: "Property Listings", nav_admin: "Admin & Governance", nav_api: "API Docs",
        kpi_open_tasks: "Open Agent Tasks", kpi_open_tasks_sub: "Tasks requiring follow-up",
        kpi_overdue_tasks: "Overdue Tasks", kpi_overdue_tasks_sub: "Past SLA deadline",
        kpi_completed_tasks: "Completed Tasks", kpi_completed_tasks_sub: "Finished to-dos & actions",
        kpi_viewings: "Property Viewings", kpi_viewings_sub: "Scheduled & Completed tours",
        kpi_activities: "Activities & Comms", kpi_activities_sub: "Calls, meetings & messages",
        tab_tasks: "Tasks & To-Dos", tab_activities: "Activities & Log", tab_comms: "Communications Feed",
        opt_all_status: "All Statuses", opt_open: "Open & In Progress", opt_completed: "Completed", opt_cancelled: "Cancelled",
        opt_sort_created_desc: "⏱️ Newest Created First", opt_sort_due_asc: "📅 Due Date", opt_sort_priority: "⚡ Priority Order", opt_sort_created_asc: "⏳ Oldest Created First",
        lbl_rows_per_page: "Rows per page:", ph_task_search: "Search task ID, title, lead, opp, agent...",
        opt_all_priority: "All Priorities", opt_urgent: "Urgent", opt_high: "High", opt_normal: "Normal", opt_low: "Low",
        opt_all_types: "All Types", opt_all_channels: "All Channels", opt_all_dirs: "All Directions",
        opt_all_agents: "All Staff & Assignees",
        opt_act_call: "Phone Call", opt_act_whatsapp: "WhatsApp", opt_act_email: "Email",
        opt_act_meeting: "Meeting", opt_act_viewing: "Property Viewing", opt_act_followup: "Follow-up",
        opt_act_note: "Internal Note", opt_dir_outbound: "Outbound", opt_dir_inbound: "Inbound",
        opt_chan_whatsapp: "WhatsApp", opt_chan_email: "Email", opt_chan_phone: "Phone", opt_chan_sms: "SMS",
        opt_select_agent: "Select agent", opt_select_customer: "Select customer", opt_select_lead_optional: "Select lead (optional)", opt_select_opp_optional: "Select opportunity (optional)",
        opt_act_completed: "Completed", opt_act_planned: "Planned",
        lbl_act_datetime: "Appointment / Execution Time",
        lbl_overdue_only: "Show Overdue Only",
        btn_new_task: "+ New Task", btn_new_act: "+ Log Activity", btn_new_comm: "+ Log Communication",
        th_task_title: "Task Title", th_priority: "Priority", th_created_at: "Created Date", th_due_date: "Due Date",
        th_assigned_to: "Assigned Agent", th_related_to: "Related Customer", th_status: "Status", th_actions: "Action",
        th_type: "Type", th_lead_id: "Lead ID", th_subject: "Subject", th_description: "Details", th_agent: "Agent", th_customer: "Customer",
        th_date: "Date / Time", th_channel: "Channel", th_direction: "Direction", th_comm_business: "Business Context", th_body: "Message Preview",
        th_sent_at: "Sent At", th_delivery: "Status",
        modal_task_title: "Create New Task", modal_act_title: "Log Agent Activity", modal_comm_title: "Log Message / Communication",
        lbl_task_title: "Task Title *", lbl_due_date: "Due Date & Time *", lbl_priority: "Priority *",
        lbl_assigned_agent: "Assign Agent", lbl_related_customer: "Related Customer",
        lbl_related_lead: "Related Lead", lbl_related_opp: "Related Opportunity",
        lbl_act_type: "Activity Type *", lbl_subject: "Subject *", lbl_details: "Description / Outcome Notes",
        lbl_agent: "Agent", lbl_customer: "Customer", lbl_channel: "Channel *", lbl_direction: "Direction *",
        lbl_body: "Message Body *",
        btn_cancel: "Cancel", btn_save_task: "Create Task", btn_save_act: "Log Activity", btn_save_comm: "Log Communication",
        comp_modal_title: "Record Task Outcome",
        lbl_comp_outcome: "Task Outcome *",
        lbl_comp_assign_title: "Direct & Assign Sales Broker for Lead",
        lbl_comp_assign_branch: "Branch in Charge of Lead *",
        lbl_comp_assign_agent: "Assign Broker from Branch *",
        lbl_comp_qual_header: "⭐ Lead Qualification Criteria & Pipeline Promotion:",
        lbl_budget_min: "Minimum Budget (SAR)", lbl_budget_max: "Maximum Budget (SAR)",
        lbl_pref_city: "Preferred City", lbl_pref_prop_type: "Preferred Property Type",
        lbl_comp_callback_header: "⏰ Required Callback Date & Time *",
        lbl_comp_matching_header: "🏢 Matching Properties Recommended for WhatsApp:",
        lbl_comp_viewing_header: "Site Visit Scheduling:",
        lbl_comp_viewing_unit: "Selected Unit *",
        lbl_comp_viewing_datetime: "Viewing Date & Time *",
        lbl_comp_viewing_duration: "Duration",
        dur_30: "30 Minutes", dur_45: "45 Minutes (Default)", dur_60: "60 Minutes (1 Hour)", dur_90: "90 Minutes (1.5 Hours)",
        lbl_comp_viewing_location: "Location & Key Arrangements",
        lbl_comp_offer_header: "💰 Proposed Offer Amount (Optional):",
        lbl_comp_offer_amount: "Proposed Offer Amount (SAR)",
        lbl_comp_notes: "Additional Notes & Attempt Details",
        btn_confirm_outcome: "Confirm & Save Outcome",
        font_cairo: "Cairo", font_tajawal: "Tajawal", font_almarai: "Almarai", font_sakkal: "Sakkal Majalla",
        lang_label: "عربي"
    },
    ar: {
        office_title_header: "مكتب معاذ خضر النمري للخدمات العقارية",
        office_banner_title: "مكتب معاذ خضر النمري للخدمات العقارية",
        office_banner_subtitle: "خدمات وتسويق وإدارة العقارات المتكاملة",
        font_cairo: "كايرو", font_tajawal: "تجوال", font_almarai: "المراعي", font_sakkal: "صقال مجلة",
        lbl_font_prefix: "🔤 الخط:",
        badge_tasks: "المهام والاتصالات اليومية",
        nav_dashboard: "لوحة التحكم", nav_customers: "ملف العميل 360", nav_leads: "الطلبات",
        nav_properties: "المخزون", nav_sales: "مسار المبيعات", nav_finance: "المالية والعقود",
        nav_management: "إدارة الأملاك", nav_tasks: "المهام والأنشطة",
        nav_documents: "المستندات والملفات", nav_marketing: "التسويق والحملات", nav_listings: "العروض والإعلانات", nav_admin: "الإدارة والأمان", nav_api: "توثيق API",
        kpi_open_tasks: "المهام الجارية", kpi_open_tasks_sub: "تتطلب متابعة من الوكلاء",
        kpi_overdue_tasks: "المهام المتأخرة", kpi_overdue_tasks_sub: "تجاوزت الموعد المحدد",
        kpi_completed_tasks: "المهام المنجزة", kpi_completed_tasks_sub: "متابعات تمت بنجاح",
        kpi_viewings: "المعاينات العقارية", kpi_viewings_sub: "معاينات ميدانية مجدولة ومنفذة",
        kpi_activities: "الأنشطة والاتصالات", kpi_activities_sub: "مكالمات واجتماعات ومراسلات",
        tab_tasks: "المهام والمتابعات", tab_activities: "سجل الأنشطة والمكالمات", tab_comms: "سجل المراسلات والرسائل",
        opt_all_status: "جميع الحالات", opt_open: "جارية وقيد الانتظار", opt_completed: "مكتملة", opt_cancelled: "ملغاة",
        opt_sort_created_desc: "⏱️ الأحدث إنشاءً أولاً", opt_sort_due_asc: "📅 حسب موعد الاستحقاق", opt_sort_priority: "⚡ حسب الأولوية", opt_sort_created_asc: "⏳ الأقدم إنشاءً أولاً",
        lbl_rows_per_page: "عدد السجلات في الصفحة:", ph_task_search: "بحث برقم المهمة، العنوان، الطلب، العميل...",
        opt_all_priority: "جميع الأولويات", opt_urgent: "عاجل", opt_high: "هام", opt_normal: "عادي", opt_low: "منخفض",
        opt_all_types: "جميع الأنواع", opt_all_channels: "جميع القنوات", opt_all_dirs: "جميع الاتجاهات",
        opt_all_agents: "جميع الموظفين والمسؤولين",
        opt_act_call: "مكالمة هاتفية", opt_act_whatsapp: "واتساب", opt_act_email: "بريد إلكتروني",
        opt_act_meeting: "اجتماع", opt_act_viewing: "معاينة عقار", opt_act_followup: "متابعة",
        opt_act_note: "ملاحظة داخلية", opt_dir_outbound: "صادر", opt_dir_inbound: "وارد",
        opt_chan_whatsapp: "واتساب", opt_chan_email: "بريد إلكتروني", opt_chan_phone: "هاتف", opt_chan_sms: "رسالة نصية SMS",
        opt_select_agent: "-- اختيار الوسيط --", opt_select_customer: "-- اختيار العميل --", opt_select_lead_optional: "-- اختيار الطلب (اختياري) --", opt_select_opp_optional: "-- اختيار الفرصة البيعية (اختياري) --",
        opt_act_completed: "منجز", opt_act_planned: "مجدول",
        lbl_act_datetime: "الموعد / تاريخ التنفيذ",
        lbl_overdue_only: "عرض المتأخرات فقط",
        btn_new_task: "+ مهمة جديدة", btn_new_act: "+ تسجيل نشاط", btn_new_comm: "+ تسجيل مراسلة",
        th_task_title: "عنوان المهمة", th_priority: "الأولوية", th_created_at: "تاريخ الإنشاء", th_due_date: "تاريخ الاستحقاق",
        th_assigned_to: "الوكيل المكلف", th_related_to: "العميل المرتبط", th_status: "الحالة", th_actions: "الإجراء",
        th_type: "النوع", th_lead_id: "رقم الطلب", th_subject: "الموضوع", th_description: "التفاصيل", th_agent: "الوكيل", th_customer: "العميل",
        th_date: "التاريخ / الوقت", th_channel: "القناة", th_direction: "الاتجاه", th_comm_business: "سياق المعاملة والطلب", th_body: "نص الرسالة",
        th_sent_at: "تاريخ الإرسال", th_delivery: "الحالة",
        modal_task_title: "تسجيل مهمة جديدة", modal_act_title: "تسجيل نشاط أو مكالمة", modal_comm_title: "تسجيل رسالة أو مراسلة",
        lbl_task_title: "عنوان المهمة *", lbl_due_date: "تاريخ ووقت الاستحقاق *", lbl_priority: "الأولوية *",
        lbl_assigned_agent: "الموظف المكلف", lbl_related_customer: "العميل المعني",
        lbl_related_lead: "الطلب / الاستفسار المرتبط", lbl_related_opp: "الفرصة البيعية المرتبطة",
        lbl_act_type: "نوع النشاط *", lbl_subject: "الموضوع *", lbl_details: "ملاحظات وتفاصيل التفاعل",
        lbl_agent: "الموظف / الوكيل", lbl_customer: "العميل", lbl_channel: "القناة *", lbl_direction: "الاتجاه *",
        lbl_body: "نص الرسالة *",
        btn_cancel: "إلغاء", btn_save_task: "حفظ المهمة", btn_save_act: "تسجيل النشاط", btn_save_comm: "تسجيل المراسلة",
        comp_modal_title: "تسجيل إنجاز المهمة والنتيجة",
        lbl_comp_outcome: "النتيجة المعتمدة للمهمة *",
        lbl_comp_assign_title: "توجيه وتعيين وسيط مبيعات للطلب",
        lbl_comp_assign_branch: "الفرع المسؤول عن الطلب *",
        lbl_comp_assign_agent: "اختيار الوسيط المكلف من الفرع *",
        lbl_comp_qual_header: "⭐ استيفاء معايير تأهيل الطلب والترقية لفرصة بيعية:",
        lbl_budget_min: "الحد الأدنى للميزانية (SAR)", lbl_budget_max: "الحد الأعلى للميزانية (SAR)",
        lbl_pref_city: "المدينة المفضلة", lbl_pref_prop_type: "نوع العقار المفضل",
        lbl_comp_callback_header: "⏰ موعد معاودة الاتصال المطلوب *",
        lbl_comp_matching_header: "🏢 الوحدات العقارية المطابقة والمقترح إرسالها للعميل عبر الواتساب:",
        lbl_comp_viewing_header: "جدولة وتأكيد موعد المعاينة الميدانية:",
        lbl_comp_viewing_unit: "الوحدة العقارية المعاينة *",
        lbl_comp_viewing_datetime: "تاريخ ووقت المعاينة *",
        lbl_comp_viewing_duration: "المدة المتوقعة",
        dur_30: "30 دقيقة", dur_45: "45 دقيقة (افتراضي)", dur_60: "ساعة واحدة", dur_90: "ساعة ونصف",
        lbl_comp_viewing_location: "موقع اللقاء وترتيبات المفاتيح",
        lbl_comp_offer_header: "💰 بيانات العرض المالي المقترح من العميل (اختياري):",
        lbl_comp_offer_amount: "مبلغ العرض المقترح (SAR)",
        lbl_comp_notes: "ملاحظات إضافية وتفاصيل المحاولة",
        btn_confirm_outcome: "تأكيد وحفظ النتيجة",
        lang_label: "English"
    }
};

let currentLang = localStorage.getItem('recrm_lang') || 'ar';
let tasksData = [];
let activitiesData = [];
let commsData = [];

let currentTasksPage = 1;
let currentTasksPageSize = 200;
let totalTasksRecords = 0;
let lastTasksMeta = null;
let taskSearchDebounceTimer = null;
let actSearchDebounceTimer = null;

/**
 * setGlobalArabicFont: تغيير الخط العربي العام المعتمد في الواجهة وحفظ اختيار المستخدم في التخزين المحلي (localStorage).
 */
function setGlobalArabicFont(fontVal) {
    localStorage.setItem('recrm_ar_font', fontVal);
    document.documentElement.style.setProperty('--ar-font', fontVal);
    document.querySelectorAll('.arabic-font-select, #arabicFontSelect').forEach(el => el.value = fontVal);
}

/**
 * initTypography: تهيئة الخط العربي الافتراضي واستعادة تفضيل المستخدم عند بدء تحميل الصفحة.
 */
function initTypography() {
    const savedFont = localStorage.getItem('recrm_ar_font') || "'Cairo', 'Tajawal', 'Almarai', sans-serif";
    document.documentElement.style.setProperty('--ar-font', savedFont);
    document.querySelectorAll('.arabic-font-select, #arabicFontSelect').forEach(el => {
        for (let i = 0; i < el.options.length; i++) {
            if (el.options[i].value === savedFont) {
                el.selectedIndex = i;
                break;
            }
        }
    });
}

let WORKFLOW_TASK_TITLES = {
    'TASK_SALES_LEAD_CONTACT_QUALIFY': { ar: 'الطلب — الاتصال الأولي واستكمال التأهيل', en: 'Lead — First Contact & Qualification' },
    'TASK_RENT_LEAD_CONTACT_QUALIFY': { ar: 'طلب الإيجار — الاتصال الأولي واستيفاء التأهيل', en: 'Rental Lead — First Contact & Qualification' },
    'TASK_INVEST_LEAD_CONTACT_QUALIFY': { ar: 'طلب استثماري — الاتصال الأولي واستيفاء التأهيل', en: 'Investment Lead — First Contact & Qualification' },
    'TASK_INVEST_FOLLOWUP_QUALIFY': { ar: 'طلب الاستثمار — متابعة الاتصال والتأهيل', en: 'Investment Lead — Follow-up & Qualification' },
    'TASK_LEAD_FOLLOWUP_QUALIFY': { ar: 'الطلب — متابعة الاتصال والتأهيل', en: 'Lead — Follow-up & Qualification' },
    'TASK_MATCH_PROPERTIES': { ar: 'الفرصة — مطابقة وترشيح العقارات', en: 'Opportunity — Match Properties' },
    'TASK_LEAD_FIRST_CONTACT': { ar: 'الطلب — الاتصال الأولي', en: 'Lead — First Contact' },
    'TASK_RENT_LEAD_FIRST_CONTACT': { ar: 'طلب الإيجار — الاتصال الأولي واستيفاء المتطلبات', en: 'Rental Lead — First Contact & Needs Analysis' },
    'TASK_INVEST_LEAD_FIRST_CONTACT': { ar: 'طلب استثماري — الاتصال الأولي وتأكيد الرغبة', en: 'Investment Lead — First Contact & Goals' },
    'TASK_LEAD_ASSIGN': { ar: 'الطلب — توجيه وتعيين وسيط', en: 'Lead — Assign Sales Agent' },
    'TASK_LEAD_FOLLOWUP': { ar: 'الطلب — اتصال متابعة', en: 'Lead — Follow-up Contact' },
    'TASK_LEAD_QUALIFY': { ar: 'الطلب — استكمال معايير التأهيل', en: 'Lead — Complete Qualification' },
    'TASK_LEAD_COMPLETE_INFO': { ar: 'الطلب — استكمال البيانات الناقصة', en: 'Lead — Complete Missing Information' },
    'TASK_OPPORTUNITY_MATCH_PROPERTIES': { ar: 'الفرصة — مطابقة وترشيح العقارات', en: 'Opportunity — Match Properties' },
    'TASK_RENT_MATCH_PROPERTIES': { ar: 'الإيجار — مطابقة وترشيح الوحدات الشاغرة', en: 'Rent — Match & Recommend Properties' },
    'TASK_VIEWING_SCHEDULE': { ar: 'المعاينة — جدولة الزيارة الميدانية', en: 'Viewing — Schedule Site Visit' },
    'TASK_VIEWING_RESCHEDULE': { ar: 'المعاينة — إعادة جدولة موعد الزيارة', en: 'Viewing — Reschedule Site Visit' },
    'TASK_VIEWING_REPORT': { ar: 'المعاينة — رفع تقرير وتقييم الزيارة', en: 'Viewing — Submit Inspection Report' },
    'TASK_RENT_VIEWING_FOLLOW_UP': { ar: 'المعاينة التأجيرية — متابعة المعاينة ورغبة المستأجر', en: 'Rental Viewing — Follow-up & Interest Check' },
    'TASK_OFFER_SUBMIT': { ar: 'العرض — تقديم العرض المالي للوحدة', en: 'Offer — Submit Formal Offer' },
    'TASK_OFFER_MANAGER_APPROVAL': { ar: 'العرض — مراجعة واعتماد مدير المبيعات', en: 'Offer — Manager Approval' },
    'TASK_OFFER_FOLLOWUP': { ar: 'العرض — متابعة رد العميل والتفاوض', en: 'Offer — Follow-up & Negotiation' },
    'TASK_RESERVATION_VERIFY_AVAILABILITY': { ar: 'الحجز — التحقق من توفر الوحدة وتثبيت القفل', en: 'Reservation — Verify Availability & Lock' },
    'TASK_RESERVATION_DEPOSIT_FOLLOWUP': { ar: 'الحجز — متابعة تحصيل العربون وتأكيد السداد', en: 'Reservation — Deposit Collection Follow-up' },
    'TASK_CONTRACT_DRAFT': { ar: 'العقد — إعداد وتجهيز مسودة العقد', en: 'Contract — Prepare Draft' },
    'TASK_CONTRACT_INTERNAL_REVIEW': { ar: 'العقد — المراجعة والاعتماد القانوني', en: 'Contract — Legal Review' },
    'TASK_CONTRACT_SIGNATURE': { ar: 'العقد — متابعة توقيع العقد من العميل والأطراف', en: 'Contract — Signature Follow-up' },
    'TASK_CONTRACT_HANDOVER': { ar: 'العقد — الفحص الفني وتسليم الوحدة للعميل', en: 'Contract — Handover & Inspection' },
    'TASK_CONTRACT_RECONCILIATION': { ar: 'العقد — المطابقة المالية وتسوية جدول الدفعات', en: 'Contract — Financial Reconciliation' },
    'TASK_RENT_PREPARE_TENANCY': { ar: 'عقد الإيجار — صياغة وإعداد اتفاقية الإيجار', en: 'Tenancy — Draft Rental Agreement' },
    'TASK_RENT_COLLECTION_MONITORING': { ar: 'الإيجار — متابعة وتحصيل الإيجارات', en: 'Tenancy — Rental Collection Monitoring' },
    'TASK_INVEST_CONFIRM_OBJECTIVES': { ar: 'الاستثمار — تأكيد وتحديد الأهداف الاستثمارية', en: 'Investment — Confirm Investment Objectives' },
    'TASK_INVEST_COMPARE_RETURNS': { ar: 'الاستثمار — مقارنة العوائد الاستثمارية للوحدات المرشحة', en: 'Investment — Compare Property Returns' },
    'TASK_INVEST_SCHEDULE_INSPECTION': { ar: 'الاستثمار — جدولة المعاينة والفحص الفني والاستثماري', en: 'Investment — Schedule Due Diligence Inspection' },
    'TASK_INVEST_INSPECTION_REPORT': { ar: 'الاستثمار — إعداد ورفع تقرير الفحص الفني والاستثماري النافي للجهالة', en: 'Investment — Submit Due Diligence Inspection Report' },
    'TASK_INVEST_VALIDATE_FINANCIALS': { ar: 'الاستثمار — تدقيق والتحقق من الافتراضات المالية', en: 'Investment — Validate Financial Assumptions' },
    'TASK_INVEST_PREPARE_ACQUISITION_OFFER': { ar: 'الاستثمار — إعداد وتقديم عرض الاستحواذ', en: 'Investment — Prepare Acquisition Offer' },
    'TASK_INVEST_BASELINE_PERFORMANCE': { ar: 'الاستثمار — تأسيس خط الأساس لأداء الاستثمار', en: 'Investment — Establish Performance Baseline' },
    'TASK_INVEST_MONITOR_ACTUAL_RETURNS': { ar: 'الاستثمار — مراقبة ومقارنة العوائد الفعلية', en: 'Investment — Monitor Actual Returns' },
    'TASK_INVEST_PORTFOLIO_REVIEW': { ar: 'الاستثمار — مراجعة أداء المحفظة الاستثمارية', en: 'Investment — Review Portfolio Performance' },
    // Best Practice Ad-Hoc & Negotiation Tasks
    'TASK_INVEST_NEGOTIATE_PRICE_DISCOUNT': { ar: 'الاستثمار — التفاوض على التعديل السعري وعيوب الفحص (CapEx)', en: 'Investment — Price Discount & CapEx Defect Negotiation' },
    'TASK_INVEST_LEGAL_TITLE_AUDIT': { ar: 'الاستثمار — التدقيق القانوني والتأكد من سلامة الصك والملكية', en: 'Investment — Title Deed Legal Due Diligence & Audit' },
    'TASK_INVEST_TAX_ZAKAT_ADVISORY': { ar: 'الاستثمار — الاستشارة الضريبية وضريبة التصرفات العقارية (RETT)', en: 'Investment — Real Estate Transaction Tax (RETT) & Zakat Advisory' },
    'TASK_INVEST_TAQEEM_VALUATION': { ar: 'الاستثمار — طلب تقرير تقييم عقاري معتمد (مقيم Taqeem)', en: 'Investment — Certified Valuation Report (Taqeem Standard)' },
    'TASK_INVEST_ENVIRONMENTAL_SOIL_CHECK': { ar: 'الاستثمار — الفحص المساحي وميكانيكا التربة والسلامة البيئية', en: 'Investment — Boundary Survey, Soil Mechanics & Environmental Safety' },
    'TASK_SALE_NEGOTIATE_CONCESSIONS': { ar: 'البيع — التفاوض على التخفيض وشروط السداد الإضافية', en: 'Sale — Price Concession & Extended Payment Negotiation' },
    'TASK_SALE_TITLE_DEED_VERIFICATION': { ar: 'البيع — التحقق من سلامة الصك والرهن العقاري والفرز', en: 'Sale — Title Deed, Mortgage Release & Subdivision Verification' },
    'TASK_SALE_MORTGAGE_PREQUALIFICATION': { ar: 'البيع — التنسيق مع جهات التمويل العقاري والتأهيل البنكي', en: 'Sale — Mortgage Facilitation & Bank Prequalification' },
    'TASK_SALE_DEFECTS_DISCLOSURE': { ar: 'البيع — إعداد وتوقيع إقرار الإفصاح عن عيوب العقار', en: 'Sale — Property Condition & Defects Disclosure Statement' },
    'TASK_RENT_TENANT_SCREENING_CREDIT': { ar: 'الإيجار — الاستعلام عن السلوك الإيجاري والتعثر المالي للمستأجر', en: 'Rental — Tenant Screening & Ejar / Credit History Check' },
    'TASK_RENT_SPECIAL_CONDITIONS_NEGOTIATION': { ar: 'الإيجار — التفاوض على فترات السماح والشروط الاستثنائية', en: 'Rental — Grace Period & Custom Lease Conditions Negotiation' },
    'TASK_RENT_COMMERCIAL_LICENSING_CHECK': { ar: 'الإيجار — التحقق من مطابقة اشتراطات الرخص والنشاط التجاري', en: 'Rental — Municipal Commercial Licensing & Zoning Compatibility' },
    'TASK_RENT_SECURITY_DEPOSIT_RECEIPT': { ar: 'الإيجار — توثيق واستلام مبلغ تأمين الأضرار والضمان', en: 'Rental — Security & Damage Deposit Receipt & Safeguarding' }
};

let WORKFLOW_ACT_TITLES = {
    'ACT_LEAD_CREATED': { ar: 'الطلب — إنشاء وتعيين الطلب', en: 'Lead — Created & Assigned' },
    'ACT_LEAD_ROUTED': { ar: 'الطلب — توجيه لمدير الفرع', en: 'Lead — Routed to Branch Manager' },
    'ACT_LEAD_ASSIGNED': { ar: 'الطلب — تعيين وتوجيه الوسيط', en: 'Lead — Assigned to Agent' },
    'ACT_LEAD_FIRST_CONTACT': { ar: 'الطلب — تسجيل الاتصال الأولي', en: 'Lead — First Contact Recorded' },
    'ACT_LEAD_FOLLOWUP': { ar: 'الطلب — تسجيل اتصال متابعة', en: 'Lead — Follow-up Recorded' },
    'ACT_LEAD_QUALIFIED': { ar: 'الطلب — اكتمال التأهيل والترقية لفرصة', en: 'Lead — Qualified & Converted' },
    'ACT_OPPORTUNITY_PROPERTIES_PRESENTED': { ar: 'الفرصة — استعراض وترشيح العقارات للعميل', en: 'Opportunity — Properties Presented' },
    'ACT_VIEWING_SCHEDULED': { ar: 'المعاينة — تأكيد موعد الزيارة الميدانية', en: 'Viewing — Site Visit Scheduled' },
    'ACT_VIEWING_REPORT_SUBMITTED': { ar: 'المعاينة — توثيق تقرير وتقييم الزيارة', en: 'Viewing — Inspection Report Documented' },
    'ACT_OFFER_SUBMITTED': { ar: 'العرض — تقديم العرض المالي المعتمد', en: 'Offer — Formal Offer Submitted' },
    'ACT_TASK_REOPENED': { ar: 'المهمة — إعادة فتح وتراجع ذكي', en: 'Task — Reopened & Smart Undo' }
};

let WORKFLOW_COMM_TITLES = {
    'COMM_LEAD_INITIAL_CONTACT': { ar: 'الطلب — إشعار استلام الطلب والترحيب', en: 'Lead — Welcome Notification' },
    'COMM_OPPORTUNITY_RECOMMENDATIONS': { ar: 'الفرصة — إرسال توصيات الوحدات المقترحة', en: 'Opportunity — Property Recommendations' },
    'COMM_VIEWING_CONFIRMATION': { ar: 'المعاينة — تأكيد موعد وموقع المعاينة', en: 'Viewing — Confirmation & Location' },
    'COMM_VIEWING_REMINDER': { ar: 'المعاينة — تذكير بموعد الزيارة الميدانية', en: 'Viewing — Customer Reminder' }
};

let workflowTemplatesLoaded = false;
window.workflowTemplatesCatalog = [];
/**
 * loadWorkflowTemplates: جلب كتالوج قوالب سير العمل (workflow_templates) من الخادم لتغذية العناوين ثنائية اللغة ومسارات النتائج.
 */
async function loadWorkflowTemplates() {
    if (workflowTemplatesLoaded) return;
    try {
        const res = await apiRequest(`${API_BASE}/api/v1/workflow-templates`);
        if (res && res.data && Array.isArray(res.data)) {
            window.workflowTemplatesCatalog = res.data;
            res.data.forEach(t => {
                const item = { 
                    ar: t.standard_title_ar || t.template_id, 
                    en: t.standard_title_en || t.template_id 
                };
                if (t.template_type === 'TASK') {
                    WORKFLOW_TASK_TITLES[t.template_id] = item;
                } else if (t.template_type === 'ACTIVITY') {
                    WORKFLOW_ACT_TITLES[t.template_id] = item;
                } else if (t.template_type === 'COMMUNICATION') {
                    WORKFLOW_COMM_TITLES[t.template_id] = item;
                }
            });
            workflowTemplatesLoaded = true;
        }
    } catch (e) {
        console.warn('Could not load dynamic workflow templates, using fallback', e);
    }
}

/**
 * getLocalizedTaskTitle: إرجاع مسمى المهمة باللغة النشطة (العربية أو الإنجليزية) استناداً إلى معرف القالب وخريطة العناوين.
 */
function getLocalizedTaskTitle(title, templateId) {
    const isAr = currentLang === 'ar';
    if (templateId && WORKFLOW_TASK_TITLES[templateId]) {
        return isAr ? WORKFLOW_TASK_TITLES[templateId].ar : WORKFLOW_TASK_TITLES[templateId].en;
    }
    if (isAr && title) return title;
    for (const k in WORKFLOW_TASK_TITLES) {
        if (title === WORKFLOW_TASK_TITLES[k].ar) return isAr ? WORKFLOW_TASK_TITLES[k].ar : WORKFLOW_TASK_TITLES[k].en;
        if (title === WORKFLOW_TASK_TITLES[k].en) return isAr ? WORKFLOW_TASK_TITLES[k].ar : WORKFLOW_TASK_TITLES[k].en;
    }
    return title || (isAr ? 'مهمة' : 'Task');
}

/**
 * formatPropertyTypeDisplay: تنسيق اسم نوع العقار للعرض ثنائي اللغة في البطاقات والجداول.
 */
function formatPropertyTypeDisplay(rawName) {
    if (!rawName) return { clean: '', desc: '' };
    const m = rawName.match(/^([^(]+)(?:\s*\((.*?)\))?/);
    if (!m) return { clean: rawName.trim(), desc: '' };
    return { clean: m[1].trim(), desc: m[2] ? m[2].trim() : '' };
}

/**
 * getLocalizedActSubject: ترجمة وتنسيق عنوان النشاط التشغيلي حسب رمز النشاط واللغة المختارة.
 */
function getLocalizedActSubject(subject, templateId) {
    const isAr = currentLang === 'ar';
    if (templateId && WORKFLOW_ACT_TITLES[templateId]) {
        return isAr ? WORKFLOW_ACT_TITLES[templateId].ar : WORKFLOW_ACT_TITLES[templateId].en;
    }
    for (const k in WORKFLOW_ACT_TITLES) {
        if (subject === WORKFLOW_ACT_TITLES[k].ar) return isAr ? WORKFLOW_ACT_TITLES[k].ar : WORKFLOW_ACT_TITLES[k].en;
        if (subject === WORKFLOW_ACT_TITLES[k].en) return isAr ? WORKFLOW_ACT_TITLES[k].ar : WORKFLOW_ACT_TITLES[k].en;
    }
    if (!subject) return isAr ? 'نشاط' : 'Activity';
    if (!isAr) {
        if (subject.startsWith('معاينة عقار مع العميل (')) return subject.replace('معاينة عقار مع العميل (', 'Property viewing with client (');
        if (subject === 'معاينة عقار مع العميل') return 'Property viewing with client';
        if (subject.startsWith('اجتماع ومناقشة تفاصيل العرض مع (')) return subject.replace('اجتماع ومناقشة تفاصيل العرض مع (', 'Meeting & offer discussion with (');
        if (subject === 'اجتماع ومناقشة تفاصيل العرض') return 'Meeting & offer discussion';
        if (subject.startsWith('متابعة مجريات الصفقة مع (')) return subject.replace('متابعة مجريات الصفقة مع (', 'Deal follow-up with (');
        if (subject === 'متابعة مجريات الصفقة') return 'Deal follow-up';
        if (subject === 'الاتصال الأولي بالعميل') return 'First Contact with Client';
        if (subject === 'اتصال متابعة') return 'Follow-up Call';
        if (subject === 'مكالمة هاتفية') return 'Phone Call';
        if (subject === 'محاولة اتصال لم يتم الرد عليها') return 'Unanswered Call Attempt';
    }
    return subject;
}

/**
 * getLocalizedCommSubject: ترجمة وتنسيق موضوع المراسلة (واتساب / بريد / رسالة نصية) حسب اللغة النشطة.
 */
function getLocalizedCommSubject(subject, templateId) {
    const isAr = currentLang === 'ar';
    if (templateId && WORKFLOW_COMM_TITLES[templateId]) {
        return isAr ? WORKFLOW_COMM_TITLES[templateId].ar : WORKFLOW_COMM_TITLES[templateId].en;
    }
    for (const k in WORKFLOW_COMM_TITLES) {
        if (subject === WORKFLOW_COMM_TITLES[k].ar) return isAr ? WORKFLOW_COMM_TITLES[k].ar : WORKFLOW_COMM_TITLES[k].en;
        if (subject === WORKFLOW_COMM_TITLES[k].en) return isAr ? WORKFLOW_COMM_TITLES[k].ar : WORKFLOW_COMM_TITLES[k].en;
    }
    if (!subject) return isAr ? 'مراسلة' : 'Message';
    if (!isAr) {
        if (subject.startsWith('تأكيد موعد المعاينة الميدانية للوحدة #')) {
            return subject.replace('تأكيد موعد المعاينة الميدانية للوحدة #', 'Site viewing confirmation for Unit #');
        }
        if (subject === 'توصيات عقارية مقترحة لطلبك العقاري') {
            return 'Property recommendations for your inquiry';
        }
    }
    return subject;
}

/**
 * getLocalizedActTypeName: تحويل رمز نوع النشاط (CALL / VIEWING / MEETING...) إلى تسمية مقروءة للمستخدم.
 */
function getLocalizedActTypeName(name, code) {
    const isAr = currentLang === 'ar';
    const c = code || name || '';
    if (c === 'CALL') return isAr ? 'مكالمة هاتفية' : 'Phone Call';
    if (c === 'WHATSAPP') return isAr ? 'واتساب' : 'WhatsApp';
    if (c === 'EMAIL') return isAr ? 'بريد إلكتروني' : 'Email';
    if (c === 'MEETING') return isAr ? 'اجتماع' : 'Meeting';
    if (c === 'VIEWING') return isAr ? 'معاينة عقار' : 'Property Viewing';
    if (c === 'FOLLOW_UP') return isAr ? 'متابعة' : 'Follow-up';
    if (c === 'NOTE') return isAr ? 'ملاحظة داخلية' : 'Internal Note';
    if (c === 'SYSTEM') return isAr ? 'نشاط نظام' : 'System Activity';
    return name || code || '';
}

/**
 * getLocalizedActDesc: تعريب أو ترجمة وصف سجل النشاط الآلي وتنسيق مخرجاته للعرض.
 */
function getLocalizedActDesc(desc, templateId) {
    if (!desc) return '--';
    const isAr = currentLang === 'ar';
    if (isAr) return desc;

    let s = desc;
    s = s.replace('تم استيفاء معايير التأهيل بنجاح وترقية الطلب لفرصة بيعية نشطة.', 'Qualification criteria met. Lead converted to active sales opportunity.')
         .replace('تم استفاء معايير التأهيل بنجاح وترقية الطلب لفرصة بيعية نشطة.', 'Qualification criteria met. Lead converted to active sales opportunity.')
         .replace('تم استلام وتعيين الطلب بنجاح للوسيط. مهلة الاتصال بالعميل: 30 دقيقة.', 'Lead received and assigned to agent. 30-min first contact SLA task created.')
         .replace('تم استلام وتعيين الطلب بنجاح. مهلة الاتصال بالعميل: 30 دقيقة.', 'Lead received and assigned. 30-min first contact SLA task created.')
         .replace('طلب جديد وارد بدون وسيط. تم توجيهه تلقائياً إلى مدير الفرع المعني لتعيين وسيط مبيعات خلال 15 دقيقة.', 'Unassigned inbound lead auto-routed to branch manager for agent assignment (15 min SLA).')
         .replace(/تم تعيين الطلب للوسيط \((.*?)\)\. تم إسناد مهمة الاتصال الأولي \(مهلة 30 دقيقة\)\./g, 'Lead assigned to agent ($1). First contact SLA task assigned (30 minutes).')
         .replace('الإنجاز قبل إنشاء زيارة ميدانية', 'Completed before scheduling site visit.')
         .replace('تم ترشيح وعرض الوحدات التالية على العميل:', 'Recommended and presented the following units to the client:')
         .replace('تم تسجيل عدم الرد وجدولة اتصال متابعة تلقائي بعد 3 ساعات.', 'No answer logged. Automatic follow-up scheduled after 3 hours.')
         .replace('تم التواصل مع العميل بنجاح وترقية حالة الطلب لـ CONTACTED وتوليد مهمة التأهيل!', 'Client contacted successfully. Lead moved to CONTACTED and qualification task generated.')
         .replace('تم استبعاد الطلب لعدم صحة بيانات الاتصال.', 'Lead disqualified due to invalid contact details.')
         .replace('تم استبعاد الطلب لعدم الجدية أو عدم مناسبة المعايير.', 'Lead disqualified due to lack of interest or unmatched criteria.')
         .replace('تم استبعاد الطلب لعدم توافر معايير التأهيل أو رغبة العميل.', 'Lead disqualified: qualification criteria not met or customer not interested.')
         .replace('طلب متابعة إضافية لاستكمال معايير التأهيل.', 'Additional follow-up requested to complete qualification criteria.')
         .replace('تم استكمال وتحديث بيانات الطلب بنجاح.', 'Lead data successfully completed and updated.')
         .replace('تم تسجيل محاولة التواصل مع العميل.', 'Contact attempt logged.')
         .replace('تم التواصل مع العميل وتحديث الحالة إلى متصل (CONTACTED).', 'Client contacted and status updated to CONTACTED.')
         .replace('محاولة اتصال لم يتم الرد عليها.', 'Contact attempt: No answer.')
         .replace('العميل غير مهتم بالعرض.', 'Client not interested in offer.')
         .replace('العميل مهتم جداً ومستعجل خلال يومين', 'Client is very interested and urgent within 2 days.')
         .replace(/تم تحديد موعد معاينة ميدانية للوحدة #([^\s]+) بتاريخ ([^\.]+)\./g, 'Scheduled property viewing for Unit #$1 on $2.')
         .replace(/تم توثيق تقرير المعاينة بنتيجة: (.*)/g, 'Viewing report documented with outcome: $1')
         .replace(/تم التراجع عن إكمال المهمة \x27(.*?)\x27 وإعادة فتحها وتصحيح المسار\./g, 'Task \x27$1\x27 reopened and downstream actions undone.')
         .replace(/تم العثور على ملف عميل قائم مطابق عبر (.*?) \((.*?) - (.*?)\) وتم ربط الطلب بملفه بدلاً من تكراره\./g, 'Existing customer profile found via $1 ($2 - $3). Lead linked to existing profile.')
         .replace('رقم الهوية / السجل (National ID / CR)', 'National ID / CR')
         .replace('رقم الجوال (Mobile Number)', 'Mobile Number')
         .replace('البريد الإلكتروني (Email Address)', 'Email Address')
         .replace('بيانات الاتصال', 'Contact details')
         .replace('تراجع من جدول المهام', 'Reopened from task list')
         .replace('تراجع فوري عبر شريط التراجع', 'Quick undo from action banner');
    return s;
}

/**
 * getLocalizedCommBody: تنسيق نص المراسلة المسجلة وعرضه بالاتجاه واللغة المناسبين.
 */
function getLocalizedCommBody(body, templateId) {
    if (!body) return '--';
    const isAr = currentLang === 'ar';
    if (isAr) return body;

    let b = body;
    b = b.replace('مرحباً بك، يسعدنا ترشيح هذه الوحدات العقارية المطابقة لمتطلباتك:', 'Welcome! We are pleased to recommend these matching properties for your inquiry:')
         .replace('يسعدنا تحديد موعد للمعاينة الميدانية في الوقت الذي يناسبك.', 'We would be pleased to schedule a property viewing at your convenience.')
         .replace(/مرحباً بك، نود تأكيد موعد المعاينة الميدانية للوحدة #([^\s]+) بمشروع \((.*?)\)\. الموعد: ([^\.]+)\./g, 'Welcome! Confirming site visit for Unit #$1 at ($2). Time: $3.')
         .replace(/تأكيد موعد المعاينة الميدانية للوحدة #([^\s]+)/g, 'Site viewing confirmation for Unit #$1')
         .replace('توصيات عقارية مقترحة لطلبك العقاري', 'Property recommendations for your inquiry');
    return b;
}

/**
 * setLanguage: تطبيق اللغة المختارة (ar/en) على اتجاه الصفحة (RTL/LTR) وكافة عناصر data-i18n وإعادة رسم الجداول.
 */
function setLanguage(lang) {
    currentLang = lang;
    localStorage.setItem('recrm_lang', lang);
    document.documentElement.setAttribute('dir', lang === 'ar' ? 'rtl' : 'ltr');
    document.documentElement.setAttribute('lang', lang);

    document.querySelectorAll('[data-i18n]').forEach(el => {
        const key = el.getAttribute('data-i18n');
        if (i18nData[currentLang] && i18nData[currentLang][key]) {
            el.textContent = i18nData[currentLang][key];
        }
    });
    document.querySelectorAll('[data-i18n-placeholder]').forEach(el => {
        const key = el.getAttribute('data-i18n-placeholder');
        if (i18nData[currentLang] && i18nData[currentLang][key]) {
            el.placeholder = i18nData[currentLang][key];
        }
    });
    const langLbl = document.getElementById('lang-label');
    if (langLbl) langLbl.textContent = i18nData[currentLang].lang_label;

    // Update Task Completion Modal localized elements
    const sopGuideTitle = document.getElementById('comp-sop-guide-title');
    if (sopGuideTitle) sopGuideTitle.textContent = lang === 'ar' ? 'دليل خطوات تنفيذ المهمة خطوة بخطوة' : 'Task Step-by-Step Execution Guide';
    const sopBadge = document.getElementById('comp-sop-badge');
    if (sopBadge) sopBadge.textContent = lang === 'ar' ? 'دليل الصنعة المعتمد' : 'Standard Operating Procedure (SOP)';
    const issueDocBtn = document.getElementById('btn-comp-issue-doc');
    if (issueDocBtn) issueDocBtn.textContent = lang === 'ar' ? '+ إصدار وتوثيق مستند' : '+ Issue & Archive Document';

    const tabDocs = document.getElementById('txt-tab-docs');
    if (tabDocs) tabDocs.textContent = lang === 'ar' ? 'الوثائق المؤرشفة' : 'Archived Documents';
    const tabDep = document.getElementById('txt-tab-deposits');
    if (tabDep) tabDep.textContent = lang === 'ar' ? 'العربون والودائع' : 'Earnest & Deposits';
    const tabView = document.getElementById('txt-tab-viewings');
    if (tabView) tabView.textContent = lang === 'ar' ? 'المعاينة والفحص' : 'Inspection & Viewings';
    const tabSolv = document.getElementById('txt-tab-solvency');
    if (tabSolv) tabSolv.textContent = lang === 'ar' ? 'بيانات التأهيل' : 'Qualification Data';
    const tabFin = document.getElementById('txt-tab-finance');
    if (tabFin) tabFin.textContent = lang === 'ar' ? 'الفواتير والمحاسبة' : 'Invoices & Accounting';

    populateTaskAgentFilter();
    if (tasksData && tasksData.length > 0) renderTasks(tasksData);
    if (lastTasksMeta) updateTasksPagination(lastTasksMeta);
    if (activitiesData && activitiesData.length > 0) renderActivities(activitiesData);
    if (commsData && commsData.length > 0) renderComms(commsData);
}

/**
 * toggleLanguage: التبديل الفوري بين الواجهة العربية والإنجليزية.
 */
function toggleLanguage() {
    setLanguage(currentLang === 'en' ? 'ar' : 'en');
}

/**
 * switchTab: التنقل بين التبويبات الرئيسية الثلاثة للشاشة: المهام (tasks)، الأنشطة (activities)، والمراسلات (comms).
 */
function switchTab(tabId) {
    document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
    document.querySelectorAll('.tab-pane').forEach(p => p.classList.remove('active'));

    const btn = Array.from(document.querySelectorAll('.tab-btn')).find(b => b.getAttribute('onclick').includes(tabId));
    if (btn) btn.classList.add('active');

    const pane = document.getElementById(`pane-${tabId}`);
    if (pane) pane.classList.add('active');

    if (tabId === 'tasks') loadTasks();
    else if (tabId === 'activities') loadActivities();
    else if (tabId === 'comms') loadComms();
    loadSummary();
}

// --- Summary KPIs ---
/**
 * loadSummary: جلب مؤشرات الأداء العلوية (إجمالي المهام المفتوحة، المتأخرة، المنجزة اليوم، الأنشطة، والمراسلات).
 */
async function loadSummary() {
    try {
        const ag = document.getElementById('task-agent-filter')?.value || '';
        let url = `${API_BASE}/api/v1/tasks/summary`;
        if (ag) url += `?assigned_user_id=${encodeURIComponent(ag)}`;
        const res = await apiRequest(url);
        const d = res ? res.data : null;
        if (!d) return;
        document.getElementById('kpi-open-tasks').textContent = d.open_tasks ?? 0;
        document.getElementById('kpi-overdue-tasks').textContent = d.overdue_tasks ?? 0;
        document.getElementById('kpi-completed-tasks').textContent = d.completed_tasks ?? 0;
        const viewingsEl = document.getElementById('kpi-viewings');
        if (viewingsEl) viewingsEl.textContent = d.total_viewings || 0;
        document.getElementById('kpi-activities').textContent = `${(d.total_activities || 0) + (d.total_communications || 0)}`;
    } catch (err) {
        console.error("Summary load error:", err);
    }
}

/**
 * filterActivitiesToViewing: اختصار سريع للانتقال إلى تبويب الأنشطة مع تصفية المعاينات الميدانية فقط.
 */
function filterActivitiesToViewing() {
    switchTab('activities');
    const typeFilter = document.getElementById('act-type-filter');
    if (typeFilter) {
        typeFilter.value = 'VIEWING';
        loadActivities();
    }
}

/**
 * onTaskAgentFilterChange: تحديث جدول المهام عند تغيير فلتر الوسيط/الموظف المكلف ومزامنة حالة زر (مهامي).
 */
function onTaskAgentFilterChange() {
    const ag = document.getElementById('task-agent-filter')?.value || '';
    const badge = document.getElementById('task-agent-scope-badge');
    const badgeText = document.getElementById('task-agent-scope-text');
    const isAr = currentLang === 'ar';

    if (ag) {
        if (badge && badgeText) {
            const selUser = taskModalUsers.find(u => u.user_id === ag);
            const agName = selUser ? selUser.full_name : ag;
            badgeText.textContent = isAr 
                ? `عرض مهام (${agName}) فقط - تم حجب باقي المستخدمين`
                : `Showing tasks for (${agName}) only - others hidden`;
            badge.style.display = 'inline-flex';
        }
    } else {
        if (badge) badge.style.display = 'none';
    }
    updateMyTasksButtonState();
    currentTasksPage = 1;
    loadTasks();
    loadActivities();
    loadSummary();
}

/**
 * clearTaskAgentScope: إلغاء تصفية الموظف المحدد والعودة لعرض كافة المهام المسموح بها حسب الصلاحية.
 */
function clearTaskAgentScope() {
    const agSelect = document.getElementById('task-agent-filter');
    if (agSelect) {
        agSelect.value = '';
        onTaskAgentFilterChange();
    }
}

/**
 * filterToMyTasksOnly: حصر العرض في المهام المسندة للمستخدم النشط حالياً في الجلسة.
 */
function filterToMyTasksOnly(uid) {
    const agSelect = document.getElementById('task-agent-filter');
    if (!agSelect) return;
    const userProfile = window.getCurrentUserProfile ? window.getCurrentUserProfile() : null;
    const targetUid = uid || (userProfile ? userProfile.user_id : (localStorage.getItem('recrm_user_id') || ''));
    if (!targetUid) return;
    agSelect.value = targetUid;
    onTaskAgentFilterChange();
}

/**
 * toggleMyTasksFilter: تفعيل أو إلغاء وضع (مهامي فقط) بضغطة واحدة وتحديث الجدول فوراً.
 */
function toggleMyTasksFilter() {
    const agSelect = document.getElementById('task-agent-filter');
    if (!agSelect) return;
    const userProfile = window.getCurrentUserProfile ? window.getCurrentUserProfile() : null;
    const myUid = userProfile ? userProfile.user_id : (localStorage.getItem('recrm_user_id') || '');
    if (!myUid) {
        if (window.openUserProfileModal) window.openUserProfileModal();
        return;
    }
    if (agSelect.value === myUid) {
        agSelect.value = '';
    } else {
        agSelect.value = myUid;
    }
    onTaskAgentFilterChange();
}

/**
 * updateMyTasksButtonState: تحديث المظهر البصري لزر (مهامي) ليعكس ما إذا كان الفلتر مفعلاً للمستخدم الحالي.
 */
function updateMyTasksButtonState() {
    const btn = document.getElementById('btn-my-tasks-toggle');
    const lbl = document.getElementById('lbl-my-tasks');
    const agSelect = document.getElementById('task-agent-filter');
    if (!btn || !agSelect) return;
    const userProfile = window.getCurrentUserProfile ? window.getCurrentUserProfile() : null;
    const myUid = userProfile ? userProfile.user_id : (localStorage.getItem('recrm_user_id') || '');
    const isAr = currentLang === 'ar';

    if (myUid && agSelect.value === myUid) {
        btn.style.background = '#2563eb';
        btn.style.color = '#ffffff';
        btn.style.borderColor = '#1d4ed8';
        if (lbl) lbl.textContent = isAr ? 'عرض جميع الموظفين' : 'Show All Staff';
    } else {
        btn.style.background = '#ffffff';
        btn.style.color = '#1e3a8a';
        btn.style.borderColor = '#93c5fd';
        if (lbl) lbl.textContent = isAr ? 'مهامي فقط' : 'My Tasks Only';
    }
}

/**
 * checkActiveUserPendingTasksBanner: فحص عدد المهام المفتوحة المسندة للمستخدم الحالي وعرض شريط التنبيه السريع أعلى الجدول.
 */
async function checkActiveUserPendingTasksBanner() {
    const userProfile = window.getCurrentUserProfile ? window.getCurrentUserProfile() : null;
    const myUid = userProfile ? userProfile.user_id : (localStorage.getItem('recrm_user_id') || '');
    if (!myUid) return;
    const bannerContainer = document.getElementById('task-personal-reminder-banner');
    if (!bannerContainer) return;

    const isAr = currentLang === 'ar';
    try {
        const res = await apiRequest(`${API_BASE}/api/v1/tasks?assigned_user_id=${encodeURIComponent(myUid)}&status=OPEN`);
        const myOpenTasks = res ? (res.data || []) : [];
        if (myOpenTasks.length > 0) {
            bannerContainer.style.display = 'block';
            const activeName = userProfile ? userProfile.full_name : myUid;
            const roleName = (userProfile && userProfile.roles && userProfile.roles[0]) ? (userProfile.roles[0].name || userProfile.roles[0].role_code) : '';
            bannerContainer.innerHTML = `
                <div style="background: linear-gradient(135deg, #eff6ff 0%, #dbeafe 100%); border: 1.5px solid #93c5fd; border-radius: 8px; padding: 12px 18px; margin-bottom: 18px; display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 12px; box-shadow: 0 2px 4px rgba(37,99,235,0.06);">
                    <div style="display: flex; align-items: center; gap: 10px;">
                        <span style="font-size: 1.6em;">💼</span>
                        <div>
                            <div style="font-weight: 700; color: #1e3a8a; font-size: 0.95em;">
                                ${isAr ? `مرحباً ${activeName} ${roleName ? '(' + roleName + ')' : ''}: لديك (${myOpenTasks.length}) مهمة تشغيلية معلقة بانتظار إنجازك` : `Welcome ${activeName} ${roleName ? '(' + roleName + ')' : ''}: You have (${myOpenTasks.length}) pending task(s) awaiting action`}
                            </div>
                            <div style="font-size: 0.82em; color: #1d4ed8; margin-top: 2px;">
                                ${isAr ? `المهمة الحالية: ${myOpenTasks[0].title} [${myOpenTasks[0].task_id}]` : `Current Task: ${myOpenTasks[0].title} [${myOpenTasks[0].task_id}]`}
                            </div>
                        </div>
                    </div>
                    <div style="display: flex; gap: 8px; align-items: center;">
                        <button type="button" class="btn btn-sm" onclick="filterToMyTasksOnly('${myUid}')" style="background: #2563eb; color: white; border: none; font-weight: 700; padding: 7px 16px; border-radius: 6px; cursor: pointer; display: inline-flex; align-items: center; gap: 6px; box-shadow: 0 1px 2px rgba(0,0,0,0.1);">
                            <span>🔍</span> <span>${isAr ? 'عرض وتصفية مهامي الآن' : 'Filter My Tasks Now'}</span>
                        </button>
                    </div>
                </div>
            `;
        } else {
            bannerContainer.style.display = 'none';
        }
    } catch (e) {
        console.warn('Failed to check personal pending tasks:', e);
    }
}

/**
 * populateTaskAgentFilter: تعبئة قائمة تصفية الوسطاء والموظفين في شريط أدوات جدول المهام.
 */
function populateTaskAgentFilter() {
    const agSelect = document.getElementById('task-agent-filter');
    if (!agSelect || taskModalUsers.length === 0) return;
    if (agSelect.disabled) return;
    const urlParams = new URLSearchParams(window.location.search);
    const urlAgent = urlParams.get('assigned_user_id') || urlParams.get('agent_id');
    const curVal = agSelect.value || urlAgent || '';
    const isAr = currentLang === 'ar';
    const userProfile = window.getCurrentUserProfile ? window.getCurrentUserProfile() : null;
    const myUid = userProfile ? userProfile.user_id : (localStorage.getItem('recrm_user_id') || '');
    const myName = userProfile ? userProfile.full_name : '';

    let myTasksOption = '';
    if (myUid && myName) {
        myTasksOption = `<option value="${myUid}">⭐ ${isAr ? 'مهامي فقط' : 'My Tasks Only'} (${myName})</option>`;
    }

    agSelect.innerHTML = `<option value="">${isAr ? 'جميع الموظفين والمسؤولين' : 'All Staff & Assignees'}</option>` +
        myTasksOption +
        taskModalUsers.map(u => `<option value="${u.user_id}">👤 ${u.full_name} (${u.user_id})</option>`).join('');
    if (curVal) {
        agSelect.value = curVal;
        onTaskAgentFilterChange();
    } else {
        updateMyTasksButtonState();
    }
}

// --- Tab 1: Tasks ---
/**
 * onTaskSearchInput: تشغيل البحث النصي المؤجل (Debounce 300ms) عند الكتابة في خانة البحث لتجنب إغراق الخادم.
 */
function onTaskSearchInput() {
    clearTimeout(taskSearchDebounceTimer);
    taskSearchDebounceTimer = setTimeout(() => {
        currentTasksPage = 1;
        loadTasks();
    }, 300);
}

/**
 * changeTasksPageSize: تغيير عدد الصفوف المعروضة في الصفحة الواحدة وإعادة التحميل من الصفحة الأولى.
 */
function changeTasksPageSize(val) {
    currentTasksPageSize = parseInt(val, 10) || 50;
    currentTasksPage = 1;
    loadTasks();
}

/**
 * prevTasksPage: الانتقال إلى الصفحة السابقة في ترقيم جدول المهام.
 */
function prevTasksPage() {
    if (currentTasksPage > 1) {
        currentTasksPage--;
        loadTasks();
    }
}

/**
 * nextTasksPage: الانتقال إلى الصفحة التالية في ترقيم جدول المهام.
 */
function nextTasksPage() {
    const totalPages = Math.max(1, Math.ceil(totalTasksRecords / currentTasksPageSize));
    if (currentTasksPage < totalPages) {
        currentTasksPage++;
        loadTasks();
    }
}

/**
 * updateTasksPagination: تحديث أزرار وعناصر عداد الصفحات وإجمالي السجلات أسفل جدول المهام.
 */
function updateTasksPagination(meta) {
    const isAr = currentLang === 'ar';
    const total = meta && meta.total != null ? meta.total : totalTasksRecords;
    const pageSize = meta && meta.page_size ? meta.page_size : currentTasksPageSize;
    const page = meta && meta.page ? meta.page : currentTasksPage;
    const totalPages = Math.max(1, Math.ceil(total / pageSize));

    const startIdx = total === 0 ? 0 : (page - 1) * pageSize + 1;
    const endIdx = Math.min(page * pageSize, total);

    const infoEl = document.getElementById('tasks-pagination-info');
    if (infoEl) {
        infoEl.textContent = isAr 
            ? `عرض ${startIdx} - ${endIdx} من إجمالي ${total} مهمة`
            : `Showing ${startIdx} - ${endIdx} of ${total} tasks`;
    }

    const dispEl = document.getElementById('tasks-page-display');
    if (dispEl) {
        dispEl.textContent = isAr 
            ? `صفحة ${page} من ${totalPages}`
            : `Page ${page} of ${totalPages}`;
    }

    const prevBtn = document.getElementById('tasks-btn-prev');
    if (prevBtn) prevBtn.disabled = page <= 1;

    const nextBtn = document.getElementById('tasks-btn-next');
    if (nextBtn) nextBtn.disabled = page >= totalPages;

    const sizeSelect = document.getElementById('tasks-page-size');
    if (sizeSelect && sizeSelect.value !== String(pageSize)) {
        sizeSelect.value = String(pageSize);
    }
}

/**
 * loadTasks: الدالة المركزية لجلب قائمة المهام من (/api/v1/tasks) وفق الفلاتر والبحث والترقيم النشط.
 */
async function loadTasks() {
    const status = document.getElementById('task-status')?.value || '';
    const priority = document.getElementById('task-priority')?.value || '';
    const overdue = document.getElementById('task-overdue-only')?.checked || false;
    const agent = document.getElementById('task-agent-filter')?.value || '';
    const sortBy = document.getElementById('task-sort-by')?.value || 'created_desc';
    const search = (document.getElementById('task-search')?.value || '').trim();
    const urlCamp = new URLSearchParams(window.location.search).get('campaign_id');

    let url = `${API_BASE}/api/v1/tasks?page=${currentTasksPage}&page_size=${currentTasksPageSize}&sort_by=${encodeURIComponent(sortBy)}`;
    if (status) url += `&status=${encodeURIComponent(status)}`;
    if (priority) url += `&priority=${encodeURIComponent(priority)}`;
    if (overdue) url += `&is_overdue=true`;
    if (agent) url += `&assigned_user_id=${encodeURIComponent(agent)}`;
    if (urlCamp) url += `&campaign_id=${encodeURIComponent(urlCamp)}`;
    if (search) url += `&search=${encodeURIComponent(search)}`;

    const tbody = document.getElementById('tasks-tbody');
    if (tbody) {
        tbody.innerHTML = `<tr><td colspan="8" style="text-align: center; padding: 24px;">${currentLang === 'ar' ? 'جاري تحميل المهام...' : 'Loading tasks...'}</td></tr>`;
    }

    try {
        const res = await apiRequest(url);
        tasksData = res.data || [];
        const meta = res.meta || { page: currentTasksPage, page_size: currentTasksPageSize, total: tasksData.length };
        totalTasksRecords = meta.total != null ? meta.total : tasksData.length;
        lastTasksMeta = meta;
        renderTasks(tasksData);
        updateTasksPagination(meta);
    } catch (err) {
        console.error("loadTasks error:", err);
        if (tbody) {
            tbody.innerHTML = `<tr><td colspan="8" style="color:red; text-align:center;">${currentLang === 'ar' ? 'فشل تحميل المهام.' : 'Failed to load tasks.'}</td></tr>`;
        }
    }
}

/**
 * renderTasks: رسم صفوف جدول المهام الرئيسي، وشارات الأولوية وحالة SLA، والروابط المرجعية (طلب/فرصة/حملة/عقد)، وأزرار الإجراءات.
 */
function renderTasks(items) {
    const tbody = document.getElementById('tasks-tbody');
    if (!tbody) return;
    const isAr = currentLang === 'ar';
    if (items.length === 0) {
        tbody.innerHTML = `<tr><td colspan="8" style="text-align:center; padding: 24px;">${isAr ? 'لا توجد مهام مطابقة.' : 'No tasks found.'}</td></tr>`;
        return;
    }
    tbody.innerHTML = items.map(t => {
        const pCls = t.priority === 'URGENT' ? 'badge-urgent' : (t.priority === 'HIGH' ? 'badge-high' : 'badge-normal');
        const sCls = t.status === 'COMPLETED' ? 'badge-completed' : (t.status === 'CANCELLED' ? 'badge-low' : (t.is_overdue ? 'badge-overdue' : 'badge-open'));
        const dueDate = t.due_at ? new Date(t.due_at).toLocaleDateString() + ' ' + new Date(t.due_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : (isAr ? 'بدون موعد' : 'No date');
        const isActionable = (t.status === 'OPEN' || t.status === 'PENDING' || t.status === 'IN_PROGRESS');
        const displayTitle = getLocalizedTaskTitle(t.title, t.template_id);
        const assignedName = t.assigned_user_name || (isAr ? 'غير مسند' : 'Unassigned');
        const statusText = isAr ? (t.status === 'COMPLETED' ? 'مكتمل' : (t.status === 'PENDING' ? 'قيد الانتظار' : (t.status === 'OPEN' ? 'جارية' : (t.status === 'CANCELLED' ? 'ملغاة' : t.status)))) : t.status;
        
        // Inquiry & Preferred Property Type Badge for decision support (Line 2)
        let inqSublineHtml = '';
        let rawInq = (t.inquiry_type || '').toUpperCase();
        if (!rawInq) {
            if ((t.template_id && t.template_id.includes('_RENT_')) || (t.title && t.title.includes('إيجار'))) {
                rawInq = 'RENT';
            } else if ((t.template_id && (t.template_id.includes('_SALE_') || t.template_id.includes('_OFFER_'))) || (t.title && (t.title.includes('شراء') || t.title.includes('بيع') || t.title.includes('العرض')))) {
                rawInq = 'BUY';
            } else if ((t.template_id && t.template_id.includes('_INVEST_')) || (t.title && t.title.includes('استثمار'))) {
                rawInq = 'INVEST';
            }
        }

        if (rawInq || t.preferred_property_type_name_ar || t.preferred_property_type_name) {
            let inqLabel = isAr ? 'طلب عقاري' : 'Inquiry';
            let inqBg = '#eff6ff';
            let inqColor = '#1d4ed8';
            let inqBorder = '#bfdbfe';
            let inqIcon = '🎯';

            if (rawInq === 'RENT') {
                inqLabel = isAr ? 'إيجار' : 'Rent';
                inqBg = '#f0fdf4';
                inqColor = '#15803d';
                inqBorder = '#bbf7d0';
                inqIcon = '🔑';
            } else if (rawInq === 'INVEST' || rawInq === 'INVESTMENT') {
                inqLabel = isAr ? 'استثمار' : 'Invest';
                inqBg = '#f5f3ff';
                inqColor = '#6d28d9';
                inqBorder = '#ddd6fe';
                inqIcon = '💼';
            } else if (rawInq === 'BUY') {
                inqLabel = isAr ? 'شراء' : 'Buy';
                inqBg = '#eff6ff';
                inqColor = '#1d4ed8';
                inqBorder = '#bfdbfe';
                inqIcon = '🏠';
            }

            const rawPt = isAr 
                ? (t.preferred_property_type_name_ar || t.preferred_property_type_name || '') 
                : (t.preferred_property_type_name || t.preferred_property_type_name_ar || '');
            const pt = formatPropertyTypeDisplay(rawPt);
            const ptTooltip = pt.desc ? `title="${pt.desc.replace(/"/g, '&quot;')}" style="cursor:help; border-bottom:1px dotted #94a3b8;"` : '';

            inqSublineHtml = `
                <div style="margin-top: 4px; display: flex; align-items: center; gap: 6px; flex-wrap: nowrap; font-size: 0.78em;">
                    <span style="display: inline-flex; align-items: center; gap: 4px; background: ${inqBg}; color: ${inqColor}; border: 1px solid ${inqBorder}; border-radius: 4px; padding: 2px 7px; font-weight: 700; white-space: nowrap;">
                        <span class="icon-glyph">${inqIcon}</span>
                        <span>${inqLabel}${pt.clean ? ` <span ${ptTooltip}>${pt.clean}</span>` : ''}</span>
                        ${pt.desc ? `<span title="${pt.desc.replace(/"/g, '&quot;')}" style="cursor:help; opacity:0.8; font-size:0.9em; margin-inline-start:2px;">ℹ️</span>` : ''}
                    </span>
                    ${t.template_id ? `<span style="font-size:0.7em; color:#64748b; font-family:monospace; background:#f8fafc; border:1px solid #e2e8f0; padding:1px 5px; border-radius:4px;" title="Template ID: ${t.template_id}">[${t.template_id}]</span>` : ''}
                </div>
            `;
        } else if (t.template_id) {
            inqSublineHtml = `
                <div style="margin-top: 3px; font-size: 0.7em; color: #64748b; font-family: monospace;">[${t.template_id}]</div>
            `;
        }

        const titleTooltip = (displayTitle || '').replace(/"/g, '&quot;');
        const overdueTag = t.is_overdue ? (isAr ? '<span style="color:#b91c1c; background:#fee2e2; border:1px solid #fca5a5; font-size:0.7em; padding:1px 5px; border-radius:4px; font-weight:700; flex-shrink:0;">متأخر</span>' : '<span style="color:#b91c1c; background:#fee2e2; border:1px solid #fca5a5; font-size:0.7em; padding:1px 5px; border-radius:4px; font-weight:700; flex-shrink:0;">OVERDUE</span>') : '';
        const escalatedTag = t.escalation_level > 1 ? (isAr ? '<span style="color:#991b1b; background:#fef2f2; border:1px solid #f87171; font-size:0.68em; padding:1px 5px; border-radius:4px; font-weight:700; flex-shrink:0;">🚨 مصعد</span>' : '<span style="color:#991b1b; background:#fef2f2; border:1px solid #f87171; font-size:0.68em; padding:1px 5px; border-radius:4px; font-weight:700; flex-shrink:0;">🚨 Escalated</span>') : '';
        const contractNum = t.contract_number || (t.title && t.title.match(/عقد\s+([A-Za-z0-9\-_]+)/)?.[1]);
        const unitNum = t.unit_number || (t.title && t.title.match(/للوحدة\s+#?([A-Za-z0-9\-_]+)/)?.[1]);

        return `
            <tr id="task-row-${t.task_id}" class="task-row ${window.selectedTaskId === t.task_id ? 'selected-task-row' : ''}" onclick="selectTaskRow('${t.task_id}', event)">
                <td><span class="id-badge">${t.task_id}</span></td>
                <td class="tasks-title-cell">
                    <div style="display: flex; align-items: center; gap: 6px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; width: 100%;" title="${titleTooltip}">
                        <span style="font-weight: 700; font-size: 0.94em; color: #0f172a; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;">${displayTitle}</span>
                        ${overdueTag}
                        ${escalatedTag}
                    </div>
                    ${inqSublineHtml}
                </td>
                <td style="text-align: center;"><span class="badge ${pCls}">${isAr ? (t.priority === 'URGENT' ? 'عاجل' : (t.priority === 'HIGH' ? 'هام' : (t.priority === 'NORMAL' ? 'عادي' : (t.priority === 'LOW' ? 'منخفض' : t.priority)))) : t.priority}</span></td>
                <td style="text-align: center;"><span style="${t.is_overdue ? 'color:var(--danger); font-weight:700;' : ''}">${dueDate}</span></td>
                <td>${assignedName}</td>
                <td class="tasks-rel-cell">
                    <div style="font-weight:700; color:#1e293b; margin-bottom:4px; font-size:0.92em; display:flex; align-items:center; gap:5px;">
                        <span style="font-size:0.95em;">👤</span>
                        ${t.customer_name ? `
                            <a href="customers.html?search=${encodeURIComponent(t.customer_id || t.customer_name)}" onclick="event.stopPropagation();" style="color:#0f172a; text-decoration:none;" onmouseover="this.style.color='#0284c7'" onmouseout="this.style.color='#0f172a'" title="${isAr ? 'عرض ملف العميل وسجل 360: ' : 'View Customer 360: '}${t.customer_name}">
                                ${t.customer_name}
                            </a>
                        ` : (isAr ? 'غير محدد' : 'N/A')}
                    </div>
                    <div class="tasks-rel-box">
                        ${t.lead_id ? `
                            <a href="javascript:void(0)" class="tasks-rel-chip chip-lead" onclick="event.stopPropagation(); openEditLeadModal('${t.lead_id}');" title="${isAr ? 'عرض وتعديل بيانات واختيارات الطلب: ' : 'View & Edit Lead Choices: '}${t.lead_id}">
                                <span>📋</span> <span style="font-weight:600;">${isAr ? 'طلب' : 'Lead'}:</span> <span>#${t.lead_id}</span> <span style="font-size:0.85em; opacity:0.8;">✏️</span>
                            </a>
                        ` : ''}
                        ${t.opportunity_id ? `
                            <a href="sales.html?opportunity_id=${encodeURIComponent(t.opportunity_id)}" class="tasks-rel-chip chip-opp" onclick="event.stopPropagation();" title="${isAr ? 'ملف الصفقة: ' : 'Opp: '}${t.opportunity_id}">
                                <span>💼</span> <span style="font-weight:600;">${isAr ? 'فرصة' : 'Opp'}:</span> <span>#${t.opportunity_id}</span>
                            </a>
                        ` : ''}
                        ${t.campaign_id ? `
                            <a href="campaigns.html?campaign_id=${encodeURIComponent(t.campaign_id)}" class="tasks-rel-chip" style="background:#faf5ff; color:#6b21a8; border:1px solid #d8b4fe;" onclick="event.stopPropagation();" title="${isAr ? 'الحملة الإعلانية: ' : 'Campaign: '}${t.campaign_name || t.campaign_id}">
                                <span>📣</span> <span style="font-weight:600;">${isAr ? 'حملة' : 'Camp'}:</span> <span>${t.campaign_name || ('#' + t.campaign_id)}</span>
                            </a>
                        ` : ''}
                        ${contractNum ? `
                            <a href="documents.html?search=${encodeURIComponent(contractNum)}" class="tasks-rel-chip" style="background:#fef3c7; color:#92400e; border:1px solid #fde68a; text-decoration:none;" onclick="event.stopPropagation();" title="${isAr ? 'وثائق ومستندات العقد في الخزينة: ' : 'Contract Documents in Vault: '}${contractNum}">
                                <span>📜</span> <span style="font-weight:600;">${isAr ? 'عقد' : 'Contract'}:</span> <span>#${contractNum}</span>
                            </a>
                        ` : ''}
                        ${unitNum ? `
                            <span class="tasks-rel-chip" style="background:#f1f5f9; color:#334155; border:1px solid #cbd5e1;" title="${isAr ? 'رقم الوحدة: ' : 'Unit: '}${unitNum}">
                                <span>🏢</span> <span>#${unitNum}</span>
                            </span>
                        ` : ''}
                        ${(t.lead_id || t.opportunity_id) ? `
                            <button type="button" class="tasks-rel-chip chip-situation" onclick="event.stopPropagation(); openSituationModal({ leadId: '${t.lead_id || ''}', oppId: '${t.opportunity_id || ''}' })" title="${isAr ? 'مسار المعاملة التشغيلي' : 'Workflow Situation'}">
                                <span>📍</span> <span>${isAr ? 'مسار المعاملة' : 'Situation'}</span>
                            </button>
                        ` : (contractNum ? `
                            <a href="documents.html?search=${encodeURIComponent(contractNum)}" class="tasks-rel-chip chip-situation" style="text-decoration:none;" onclick="event.stopPropagation();" title="${isAr ? 'سجل وثائق العقد' : 'Contract Vault'}">
                                <span>📂</span> <span>${isAr ? 'سجل العقد' : 'Vault'}</span>
                            </a>
                        ` : `
                            <a href="customers.html?search=${encodeURIComponent(t.customer_id || '')}" class="tasks-rel-chip chip-situation" style="text-decoration:none;" onclick="event.stopPropagation();" title="${isAr ? 'سجل العميل 360' : 'Customer 360'}">
                                <span>👤</span> <span>${isAr ? 'ملف العميل' : 'Profile'}</span>
                            </a>
                        `)}
                    </div>
                </td>
                <td style="text-align: center; vertical-align: middle;">
                    <div class="tasks-status-col-box">
                        <span class="badge ${sCls} tasks-status-badge">
                            ${statusText}
                        </span>
                        <button type="button" class="tasks-sop-btn" onclick="event.stopPropagation(); openSopHelpModal('${t.template_id || t.task_id}', '${(displayTitle || '').replace(/'/g, "\\'")}')" title="${isAr ? 'دليل خطوات تنفيذ المهمة' : 'SOP Steps Guide'}">
                            <span>💡</span> <span>${isAr ? 'مساعدة' : 'Help'}</span>
                        </button>
                    </div>
                </td>
                <td style="text-align: center; vertical-align: middle;">
                    <div class="tasks-actions-col-box">
                    ${isActionable ? `
                        <button type="button" class="btn btn-success tasks-action-btn" onclick="event.stopPropagation(); completeTask('${t.task_id}', '${t.template_id || ''}')" title="${isAr ? 'إنجاز المهمة وتسجيل النتيجة المعتمدة' : 'Complete Task'}">
                            ✓ ${isAr ? 'إنجاز النتيجة' : 'Complete'}
                        </button>
                        <button type="button" class="btn btn-outline tasks-action-btn" onclick="event.stopPropagation(); insertTaskForSelectedRow('${t.task_id}')" style="border-color: #0284c7; color: #0284c7;" title="${isAr ? 'إدراج مهمة في مسار هذه المعاملة' : 'Insert task in this workflow'}">
                            ➕ ${isAr ? 'إدراج بالمسار' : 'Insert Task'}
                        </button>
                        <button type="button" class="btn btn-outline tasks-action-btn" onclick="event.stopPropagation(); openCancelTaskModal('${t.task_id}', '${(displayTitle || '').replace(/'/g, "\\'")}', '${t.opportunity_id || ''}')" style="border-color: #ef4444; color: #dc2626;" title="${isAr ? 'إلغاء المهمة مع رسالة تحذيرية وتأكيد' : 'Cancel task with warning confirmation'}">
                            🚫 ${isAr ? 'إلغاء المهمة' : 'Cancel'}
                        </button>
                    ` : `
                        <button type="button" class="tasks-action-btn" onclick="event.stopPropagation(); viewTaskCompletionDetails('${t.task_id}')" style="background: #f0fdf4; color: #166534; border: 1px solid #bbf7d0;" title="${isAr ? 'عرض كافة المدخلات والبيانات المعتمدة للمهمة' : 'View Approved Task Inputs'}">
                            👁️ ${isAr ? 'بيانات الإنجاز' : 'Inputs'}
                        </button>
                        <button type="button" class="tasks-action-btn" onclick="event.stopPropagation(); promptReopenTask('${t.task_id}', '${(displayTitle || '').replace(/'/g, "\\'")}')" style="background: #f8fafc; color: #475569; border: 1px solid #cbd5e1;" title="${isAr ? 'إعادة فتح المهمة والتراجع الذكي عن العمليات التابعة' : 'Reopen task and smartly undo downstream actions'}">
                            ↩️ ${isAr ? 'تراجع / فتح' : 'Reopen'}
                        </button>
                        <button type="button" class="btn btn-outline tasks-action-btn" onclick="event.stopPropagation(); insertTaskForSelectedRow('${t.task_id}')" style="border-color: #0284c7; color: #0284c7;" title="${isAr ? 'إدراج مهمة في مسار هذه المعاملة' : 'Insert task in this workflow'}">
                            ➕ ${isAr ? 'إدراج بالمسار' : 'Insert Task'}
                        </button>
                    `}
                    </div>
                </td>
            </tr>
        `;
    }).join('');
}

/**
 * filterTasks: إعادة تطبيق فلاتر الحالة والأولوية والبحث على جدول المهام.
 */
function filterTasks() {
    onTaskSearchInput();
}

// ============================================================================
// مشغّل الإقلاع المحمي للصفحة (Fault-Isolated DOMContentLoaded Bootstrap)
// يعمل دائماً لتحميل جدول المهام الرئيسي حتى في حال تعطل أي وحدة نافذة فرعية.
// ============================================================================
document.addEventListener('DOMContentLoaded', () => {
    initTypography();
    setLanguage(currentLang);

    const urlParams = new URLSearchParams(window.location.search);
    const preTaskId = urlParams.get('task_id');
    const preLead = urlParams.get('lead_id');
    const preOpp = urlParams.get('opportunity_id') || urlParams.get('opp_id');
    const preCust = urlParams.get('customer_id');
    const preAgent = urlParams.get('assigned_user_id') || urlParams.get('agent_id');
    const preAction = urlParams.get('action');
    const preTab = urlParams.get('tab');
    const preSearch = urlParams.get('search');
    const preStatus = urlParams.get('status');

    if (preTab) {
        switchTab(preTab);
    }

    if (preStatus && document.getElementById('task-status')) {
        document.getElementById('task-status').value = preStatus.toUpperCase();
    }

    const searchInput = document.getElementById('task-search');
    if (searchInput) {
        if (preSearch) {
            searchInput.value = preSearch;
        } else if (preTaskId) {
            searchInput.value = preTaskId;
        } else if (preLead && preAction !== 'new_task' && preAction !== 'new_activity' && preAction !== 'new_viewing') {
            searchInput.value = preLead;
        } else if (preOpp && preAction !== 'new_task' && preAction !== 'new_activity' && preAction !== 'new_viewing') {
            searchInput.value = preOpp;
        }
    }

    // التحميل الأساسي غير القابل للتعطيل لجدول المهام والمؤشرات وقوالب العناوين
    loadWorkflowTemplates().then(() => {
        if (typeof currentTasks !== 'undefined' && currentTasks && currentTasks.length > 0) {
            renderTasks(currentTasks);
        }
    });
    loadSummary();
    loadTasks();

    // تحميل بيانات الموظفين المرجعية لفلتر الوسيط (مع حماية دفاعية في حال عدم تحميل الوحدة 08)
    if (typeof ensureReferenceDataLoaded === 'function') {
        ensureReferenceDataLoaded().then(() => {
            populateTaskAgentFilter();
            if (preAgent && document.getElementById('task-agent-filter')) {
                document.getElementById('task-agent-filter').value = preAgent;
                onTaskAgentFilterChange();
            }
            checkActiveUserPendingTasksBanner();
        }).catch(err => console.warn('Reference data init warning:', err));
    }

    window.addEventListener('recrm:user-ready', () => {
        populateTaskAgentFilter();
        updateMyTasksButtonState();
        checkActiveUserPendingTasksBanner();
    });

    // معالجة الإجراءات الممررة عبر الرابط (URL Deep-Link Actions) مع فحص توفر دوال النوافذ الفرعية
    if (preAction === 'new_activity' || preAction === 'activity' || preAction === 'new_viewing' || preAction === 'viewing') {
        switchTab('activities');
        const isViewing = preAction === 'new_viewing' || preAction === 'viewing' || (urlParams.get('type') || '').toUpperCase() === 'VIEWING';
        setTimeout(() => {
            if (typeof openNewActivityModal === 'function') {
                openNewActivityModal({
                    leadId: preLead,
                    opportunityId: preOpp,
                    customerId: preCust,
                    agentId: preAgent,
                    activityType: isViewing ? 'VIEWING' : (urlParams.get('type') || null),
                    status: isViewing ? 'PLANNED' : null
                });
            }
        }, 350);
    } else if (preAction === 'new_comm' || preAction === 'communication') {
        switchTab('comms');
        setTimeout(() => {
            if (typeof openNewCommModal === 'function') {
                openNewCommModal({
                    customerId: preCust,
                    agentId: preAgent
                });
            }
        }, 350);
    } else if (preAction === 'new_task') {
        setTimeout(() => {
            if (typeof openNewTaskModal === 'function') {
                openNewTaskModal({
                    leadId: preLead,
                    opportunityId: preOpp,
                    customerId: preCust,
                    agentId: preAgent
                });
            }
        }, 350);
    } else if (preAction === 'complete' && preTaskId) {
        setTimeout(() => {
            if (typeof completeTask === 'function') {
                completeTask(preTaskId);
            }
        }, 1200);
    }
});

window.registerTasksModule('01-state-and-table');
