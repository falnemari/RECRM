# الدليل المرجعي الشامل لمخرجات مسارات العمل وقوالب المهام (Workflow Outcomes Master Audit & Architecture — الإصدار المحدث V2)

> [!NOTE]
> يوثق هذا المستند المرجع الهندسي والمعماري المحدث والنهائي لكافة قوالب سير العمل (`workflow_templates`) في النظام، ومصفوفة التفرعات الشرطية (`outcome_transitions`)، والمسارات الحتمية (`next_template_id`)، والحقول الإلزامية (`requires_fields`) وتأثيرها المباشر على جداول قاعدة البيانات التشغيلية (`re_db`) وقاعدة الاختبار (`redb`)، مع توثيق مسار البيع السريع والعصري وتكاملات الأنظمة العقارية السعودية (الهيئة العامة للعقار، رخصة فال، شبكة إيجار، والهيئة السعودية للمقيّمين المعتمدين - تقييم).
> 
> **تمت إعادة جمع وتدقيق ومطابقة كافة البيانات ميدانياً وبرمجياً في 16 نوفمبر 2026م** استناداً إلى أحدث فحص لقاعدة البيانات ونواة محرك سير العمل [`WorkflowEngine`](file:///home/nemro/RECRM/src/backend/app/services/workflow_engine.py).

---

## 1. الإحصائيات العامة للفحص والتدقيق الميداني (Audit Overview & System Metrics)

استناداً إلى الفحص المباشر لقاعدة البيانات التشغيلية ومحرك سير العمل [`WorkflowEngine`](file:///home/nemro/RECRM/src/backend/app/services/workflow_engine.py)، تتوزع قوالب ومخرجات سير العمل وفق المؤشرات المعتمدة التالية:

| المؤشر المعماري | القيمة المعتمدة | الوصف والتأثير الهندسي |
| :--- | :---: | :--- |
| **إجمالي قوالب سير العمل في النظام (`workflow_templates`)** | **102** | تشمل كافة قوالب المهام والأنشطة والاتصالات والمهام الإدارية لكافة المسارات |
| **قوالب المهام التشغيلية والقيادية (`template_type = 'TASK'`)** | **57** | المهام المعرفة في كتالوج النظام وموزعة على كافة الإدارات التشغيلية |
| **قوالب الأنشطة الميدانية والاتصالية (`template_type = 'ACTIVITY'`)** | **35** | الأنشطة المجدولة (مكالمات، زيارات، إرسال عروض، معاينات) |
| **قوالب الرسائل والمراسلات (`template_type = 'COMMUNICATION'`)** | **9** | إشعارات SMS والبريد ورسائل الواتساب الآلية |
| **قوالب المهام الإدارية النظامية (`template_type = 'ADMINISTRATIVE'`)** | **1** | مهمة متابعة وتجديد تراخيص المؤسسة الرسمية (`TASK_COMPANY_LICENSE_RENEWAL`) |
| **المهام ذات التفرعات الشرطية (`outcome_transitions`)** | **37** | مهام تشغيلية تتطلب اتخاذ قرار من الوسيط أو تسجيل نتيجة ميدانية لتحديد المسار اللاحق |
| **المهام الخطية الحتمية (بدون تفرع - Deterministic Tasks)** | **21** | 20 مهمة تشغيلية ونظامية + 1 مهمة إدارية تتبع مسارات حتمية واضحة المعالم |
| **إجمالي النتائج المسجلة في جدول القوالب (`Total Outcomes`)** | **120** | مجموع خيارات النتائج المعيارية المعتمدة عبر الـ 37 مهمة تشغيلية |
| **النتائج النهائية بدون خطوة تالية (`next_template_id IS NULL`)** | **29** | نقاط إغلاق نظامية معتمدة (Terminal States) للاستبعاد، الاعتذار، أو التخارج |
| **النتائج المشروطة بحقول إلزامية (`requires_fields`)** | **30** | نتائج تلزم الوسيط بإدخال بيانات هيكلية (عروض، مواعيد معاينة، تأهيل، مطابقة، شروط إيجار، وتنازلات سعرية) |
| **المرادفات والتكرارات المعيارية المنظمة (`Canonical Aliases`)** | **24** | مرادفات قديمة تم توحيدها بقاعدة البيانات ومعالجتها عبر قاموس محرك سير العمل |
| **المسارات الوظيفية المدعومة (Core Pipelines)** | **4 مسارات** | مسار البيع السريع والعصري، مسار البيع الأساسي، مسار الإيجار، مسار الاستثمار المؤسسي |

---

## 2. الشجرة التفرعية الشاملة لمسارات العمل (Workflow Master Tree & Pipelines)

يعتمد النظام على هيكلية معمارية مرنة تفصل مسار العميل حسب الغرض الاستثماري والتعاقدي، مع تفعيل مسار البيع السريع (Streamlined Sales Pipeline) لرفع كفاءة سرعة الاستجابة (Speed-to-Lead) وتحقيق معايير اتفاقيات مستوى الخدمة (SLA):

```mermaid
flowchart TD
    subgraph S_STREAM ["1. مسار البيع السريع والعصري (Streamlined Sales Pipeline)"]
        SS1["TASK_LEAD_ASSIGN<br>توجيه وتعيين وسيط البيع"] -->|SALES| SS2["TASK_SALES_LEAD_CONTACT_QUALIFY<br>الاتصال الأولي واستكمال التأهيل (SLA: 30m)"]
        SS2 -->|CONTACTED_QUALIFIED| SS3["TASK_MATCH_PROPERTIES<br>مطابقة وترشيح العقارات المناسبة (SLA: 4h)"]
        SS2 -->|UNREACHABLE / CALLBACK| SS2_RETRY["TASK_LEAD_FOLLOWUP_QUALIFY<br>متابعة الاتصال والتأهيل (SLA: 3h)"]
        SS2_RETRY -->|CONTACTED_QUALIFIED| SS3
        SS2_RETRY -->|CALLBACK_REQUESTED| SS2_RETRY
        SS3 -->|MATCHED| SS4["TASK_VIEWING_SCHEDULE<br>جدولة المعاينة الميدانية"]
        SS4 --> SS5["TASK_VIEWING_REPORT<br>رفع تقرير وتقييم المعاينة"]
        SS5 -->|INTERESTED| SS6["TASK_OFFER_SUBMIT<br>تقديم العرض المالي للوحدة"]
        SS6 --> SS7["TASK_OFFER_FOLLOWUP<br>متابعة الرد على العرض"]
        SS7 -->|COUNTER_OFFER| SS8["TASK_SALE_NEGOTIATE_CONCESSIONS<br>التفاوض والتسوية السعرية"]
        SS8 -->|CONCESSION_AGREED| SS9["TASK_RESERVATION_VERIFY_AVAILABILITY<br>التحقق من توفر الوحدة للحجز"]
        SS7 -->|OFFER_ACCEPTED| SS9
        SS9 -->|AVAILABLE| SS10["TASK_RESERVATION_DEPOSIT_FOLLOWUP<br>سداد وتدقيق العربون المالي"]
        SS10 -->|DEPOSIT_VERIFIED| SS11["TASK_CONTRACT_DRAFT<br>صياغة مسودة العقد الرسمي"]
        SS11 --> SS12["TASK_CONTRACT_INTERNAL_REVIEW<br>المراجعة القانونية والاعتماد الداخلي"]
        SS12 -->|APPROVED| SS13["TASK_CONTRACT_SIGNATURE<br>توقيع العقد من الأطراف"]
        SS13 --> SS14["TASK_CONTRACT_HANDOVER<br>الفحص الفني وتسليم العقار"]
    end

    subgraph R_PIPE ["2. مسار الإيجار وإدارة الأملاك (Rental Pipeline)"]
        R1["TASK_RENT_LEAD_CONTACT_QUALIFY<br>الاتصال الأولي واستيفاء التأهيل"] --> R2["TASK_MATCH_PROPERTIES<br>ترشيح الوحدات الشاغرة للإيجار"]
        R2 --> R3["TASK_VIEWING_SCHEDULE<br>جدولة معاينة الإيجار"]
        R3 --> R4["TASK_RENT_VIEWING_FOLLOW_UP<br>متابعة رغبة المستأجر"]
        R4 -->|INTERESTED| R5["TASK_RENT_SPECIAL_CONDITIONS_NEGOTIATION<br>التفاوض على فترات السماح والشروط"]
        R5 -->|CONDITIONS_AGREED| R6["TASK_RENT_PREPARE_TENANCY<br>صياغة وتوثيق عقد إيجار الإلكتروني"]
        R6 -->|AGREEMENT_EXECUTED| R7["TASK_RENT_SECURITY_DEPOSIT_RECEIPT<br>توثيق واستلام مبلغ تأمين الأضرار"]
        R7 --> R8["TASK_RENT_COLLECTION_MONITORING<br>متابعة وتحصيل الدفعات الإيجارية الدورية"]
    end

    subgraph I_PIPE ["3. مسار الاستثمار المؤسسي (Institutional Investment Pipeline)"]
        I1["TASK_INVEST_LEAD_CONTACT_QUALIFY<br>الاتصال الأولي واستيفاء التأهيل"] -->|CONTACTED_QUALIFIED| I2["TASK_INVEST_CONFIRM_OBJECTIVES<br>تحديد الأهداف والعائد المستهدف (IRR)"]
        I1 -->|UNREACHABLE / CALLBACK| I1_RETRY["TASK_INVEST_FOLLOWUP_QUALIFY<br>متابعة الاتصال والتأهيل"]
        I1_RETRY -->|CONTACTED_QUALIFIED| I2
        I1_RETRY -->|CALLBACK_REQUESTED| I1_RETRY
        I2 --> I3["TASK_INVEST_COMPARE_RETURNS<br>مقارنة العوائد الاستثمارية (Hurdle Rate)"]
        I3 -->|RETURNS_COMPARED| I4["TASK_INVEST_SCHEDULE_INSPECTION<br>جدولة الفحص الفني والاستثماري"]
        I4 --> I5["TASK_INVEST_INSPECTION_REPORT<br>إعداد تقرير الفحص النافي للجهالة (DD)"]
        I5 -->|RECOMMENDED| I6["TASK_INVEST_VALIDATE_FINANCIALS<br>تدقيق التدفقات النقدية وقوائم الدخل"]
        I6 -->|DISCOUNT_REQUIRED| I7["TASK_INVEST_NEGOTIATE_PRICE_DISCOUNT<br>التفاوض السعري وعيوب الفحص (CapEx)"]
        I7 -->|DISCOUNT_ACCEPTED| I8["TASK_INVEST_PREPARE_ACQUISITION_OFFER<br>تقديم عرض الاستحواذ الرسمي"]
        I6 -->|VALIDATED| I8
        I8 -->|OFFER_ACCEPTED| I9["TASK_INVEST_BASELINE_PERFORMANCE<br>تأسيس خط الأساس لمؤشرات الأصل"]
        I9 --> I10["TASK_INVEST_MONITOR_ACTUAL_RETURNS<br>مراقبة ومقارنة العوائد الفعلية مع الخطة"]
        I10 --> I11["TASK_INVEST_PORTFOLIO_REVIEW<br>المراجعة الاستراتيجية (الاحتفاظ أو التخارج)"]
        I11 -->|HOLD| I10
    end

    subgraph COMPLIANCE ["4. المهام الحتمية والرقابية والمالية (Operational & Compliance Backbone)"]
        C1["TASK_COLLECT_SAUDI_FEES<br>تحصيل رسوم الوساطة وفاتورة الضريبة"]
        C2["TASK_COMMISSION_SETTLEMENT<br>اعتماد وصرف عمولات الوسطاء"]
        C3["TASK_CONTRACT_RECONCILIATION<br>مطابقة الحسابات وتسوية الأقساط"]
        C4["TASK_DEAL_FINANCIAL_SETTLEMENT<br>التسوية المالية للإلغاء والإشعارات الدائنة"]
        C5["TASK_DEAL_INVENTORY_RELEASE<br>فك حجز العقار وإعادته للمخزون (AVAILABLE)"]
        C6["TASK_INVEST_TAQEEM_VALUATION<br>التقييم العقاري المعتمد (معايير تقييم)"]
        C7["TASK_INVEST_LEGAL_TITLE_AUDIT<br>التدقيق القانوني للصك والبورصة العقارية"]
        C8["TASK_SALE_DEFECTS_DISCLOSURE<br>إقرار الإفصاح عن العيوب (متطلبات فال)"]
        C9["TASK_SALE_TITLE_DEED_VERIFICATION<br>التحقق من الصك والرهن العقاري والفرز"]
        C10["TASK_RENT_TENANT_SCREENING_CREDIT<br>الاستعلام الائتماني وسجل إيجار"]
        C11["TASK_COMPANY_LICENSE_RENEWAL<br>متابعة وتجديد التراخيص الرسمية للمنشأة"]
    end
```

---

## 3. الجداول التفصيلية الشاملة لمخرجات قوالب المهام الـ 37 (Exhaustive Task Transitions Tables)

### أ. مسار البيع السريع والأساسي (Streamlined & Core Sales Pipeline — 23 مهمة)

يوثق الجدول التالي كافة قوالب مهام البيع، ونتائج التفرع، والحقول الإلزامية، والشارات اللونية، والتوصيف الوظيفي المستخرج بدقة من قاعدة البيانات:

| كود المهمة (`template_id`) | المسار الافتراضي (`next_template_id`) | نتيجة التفرع (`outcome_key`) | الخطوة اللاحقة (`next_template_id`) | الحقول الإلزامية (`requires_fields`) | شارة العرض (`style`) | المسمى والتوصيف العربي / الإنجليزي |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **TASK_LEAD_ASSIGN**<br>*الطلب — توجيه وتعيين وسيط* | `TASK_SALES_LEAD_CONTACT_QUALIFY` | `SALES` | `TASK_SALES_LEAD_CONTACT_QUALIFY` | `assign` | success | **👤 تعيين وسيط البيع**<br>*👤 Agent Assigned*<br><small style='color:#666;'>إتمام التعيين وتوليد مهمة الاتصال الأولي والتأهيل للوسيط بمهلة SLA قدرها 30 دقيقة</small> |
|  |  | `RENT` | `TASK_RENT_LEAD_CONTACT_QUALIFY` | `assign` | info | **🔑 تعيين وسيط تأجير معتمد**<br>*🔑 Assign to Rental Agent*<br><small style='color:#666;'>إتمام التعيين وتوليد مهمة الاتصال الأولي واستكمال التأهيل لمسؤول الإيجار بمهلة 30 دقيقة</small> |
|  |  | `INVESTMENT` | `TASK_INVEST_LEAD_CONTACT_QUALIFY` | `assign` | primary | **💼 تعيين مستشار استثمار عقاري**<br>*💼 Assign to Investment Advisor*<br><small style='color:#666;'>إتمام التعيين وتوليد مهمة الاتصال الأولي واستكمال التأهيل لمستشار الاستثمار بمهلة 30 دقيقة</small> |
| **TASK_SALES_LEAD_CONTACT_QUALIFY**<br>*طلب الشراء — الاتصال الأولي واستكمال التأهيل* | `TASK_MATCH_PROPERTIES` | `CONTACTED_QUALIFIED` | `TASK_MATCH_PROPERTIES` | `qual` | success | **📞 تم الاتصال واستكمال التأهيل بنجاح**<br>*📞 Successfully Connected & Qualified*<br><small style='color:#666;'>تم التواصل مع العميل واستيفاء كافة معايير التأهيل والميزانية وترقية الطلب لصفقة بيع نشطة</small> |
|  |  | `CALLBACK_REQUESTED` | `TASK_LEAD_FOLLOWUP_QUALIFY` | `callback` | info | **⏰ طلب معاودة الاتصال**<br>*⏰ Callback Requested*<br><small style='color:#666;'>تحديد موعد وتوقيت لإعادة الاتصال بالعميل واستكمال التأهيل</small> |
|  |  | `UNREACHABLE` | `TASK_LEAD_FOLLOWUP_QUALIFY` | `callback` | info | **📵 تعذر الوصول / لا يوجد رد**<br>*📵 Unreachable / No Answer*<br><small style='color:#666;'>تسجيل محاولة اتصال أولية وتوليد مهمة متابعة وتأهيل (بحد أقصى 3 محاولات)</small> |
|  |  | `NOT_INTERESTED` | `null` *(نهائي)* | `null` | danger | **🚫 غير مهتم**<br>*🚫 Not Interested*<br><small style='color:#666;'>إغلاق الطلب واستبعاده بناء على رغبة العميل</small> |
|  |  | `INVALID_CONTACT` | `null` *(نهائي)* | `null` | danger | **📵 رقم خاطئ / بيانات غير صالحة**<br>*📵 Invalid Number / Data*<br><small style='color:#666;'>استبعاد الطلب لعدم صحة بيانات الاتصال نهائياً</small> |
| **TASK_LEAD_FOLLOWUP_QUALIFY**<br>*الطلب — متابعة الاتصال والتأهيل* | `TASK_MATCH_PROPERTIES` | `CONTACTED_QUALIFIED` | `TASK_MATCH_PROPERTIES` | `qual` | success | **📞 تم الاتصال واستكمال التأهيل بنجاح**<br>*📞 Successfully Connected & Qualified*<br><small style='color:#666;'>تم التواصل في المتابعة واستيفاء معايير التأهيل وترقية الطلب لصفقة بيع نشطة</small> |
|  |  | `CALLBACK_REQUESTED` | `TASK_LEAD_FOLLOWUP_QUALIFY` | `callback` | info | **⏰ طلب معاودة الاتصال**<br>*⏰ Callback Requested*<br><small style='color:#666;'>تحديد موعد جديد لمعاودة الاتصال بالعميل</small> |
|  |  | `UNREACHABLE` | `TASK_LEAD_FOLLOWUP_QUALIFY` | `callback` | info | **📵 تعذر الوصول / لا يوجد رد**<br>*📵 Unreachable / No Answer*<br><small style='color:#666;'>تسجيل محاولة متابعة (يغلق الطلب كغير مستجيب تلقائياً بعد 3 محاولات)</small> |
|  |  | `NOT_INTERESTED` | `null` *(نهائي)* | `null` | danger | **🚫 غير مهتم**<br>*🚫 Not Interested*<br><small style='color:#666;'>إغلاق الطلب واستبعاده</small> |
| **TASK_MATCH_PROPERTIES**<br>*الفرصة — مطابقة وترشيح العقارات* | `TASK_VIEWING_SCHEDULE` | `MATCHED` | `TASK_VIEWING_SCHEDULE` | `match` | success | **🏢 ترشيح الوحدات بنجاح**<br>*🏢 Properties Matched & Presented*<br><small style='color:#666;'>توثيق إرسال مقترحات العقارات وتوليد مهمة جدولة المعاينة الميدانية</small> |
|  |  | `REVISE_CRITERIA` | `TASK_LEAD_FOLLOWUP_QUALIFY` | `null` | info | **🔄 تعديل الشروط والمتابعة مع العميل**<br>*🔄 Revise Criteria & Follow-up*<br><small style='color:#666;'>تحديث متطلبات البحث وتوليد مهمة متابعة وتأهيل لاستيفاء الشروط الجديدة مع العميل</small> |
|  |  | `NONE_FOUND` | `null` *(نهائي)* | `null` | warning | **🔍 لا توجد وحدات مطابقة (قائمة الانتظار وتذكير دوري)**<br>*🔍 No Units Found (Waitlist & 48h Reminder)*<br><small style='color:#666;'>إبقاء الطلب مفتوحاً في قائمة الانتظار مع تفعيل تذكيرات دورية كل 48 ساعة للوسيط ومديره لمتابعة جديد المخزون</small> |
| **TASK_LEAD_FIRST_CONTACT**<br>*الطلب — الاتصال الأولي* | `TASK_LEAD_QUALIFY` | `CONNECTED` | `TASK_LEAD_QUALIFY` | `null` | success | **📞 تم التواصل بنجاح**<br>*📞 Connected*<br><small style='color:#666;'>ترقية حالة الطلب إلى (CONTACTED) وتوليد مهمة التأهيل تلقائياً</small> |
|  |  | `NO_ANSWER` | `TASK_LEAD_FOLLOWUP` | `null` | warning | **📵 لم يرد / تعذر الوصول**<br>*📵 No Answer / Busy*<br><small style='color:#666;'>جدولة متابعة تلقائية (سقف 3 محاولات ثم إغلاق كغير مستجيب)</small> |
|  |  | `CALLBACK_REQUESTED` | `TASK_LEAD_FOLLOWUP` | `callback` | warning | **⏰ طلب معاودة الاتصال لاحقاً**<br>*⏰ Callback Requested*<br><small style='color:#666;'>تحديد موعد وتوقيت إعادة الاتصال بالعميل</small> |
|  |  | `INVALID_CONTACT` | `null` *(نهائي)* | `null` | danger | **📵 رقم خاطئ / تعذر الاتصال نهائياً**<br>*📵 Invalid Contact / Wrong Number*<br><small style='color:#666;'>استبعاد الطلب لعدم صحة بيانات الاتصال</small> |
|  |  | `NOT_INTERESTED` | `null` *(نهائي)* | `null` | danger | **🚫 غير مهتم بالطلب**<br>*🚫 Not Interested*<br><small style='color:#666;'>استبعاد الطلب وتحديث حالته إلى ملغى</small> |
|  |  | `BUSY` | `TASK_LEAD_FOLLOWUP` | `null` | warning | **📵 الخط مشغول**<br>*📵 Line Busy*<br><small style='color:#666;'>جدولة إعادة محاولة الاتصال لاحقاً</small> |
|  |  | `QUALIFIED` | `TASK_LEAD_QUALIFY` | `null` | success | **⭐ تم التواصل وتأكيد الرغبة**<br>*⭐ Connected & Interested*<br><small style='color:#666;'>الانتقال مباشرة لمهمة استيفاء معايير التأهيل</small> |
|  |  | `DISQUALIFIED` | `null` *(نهائي)* | `null` | danger | **❌ استبعاد الطلب**<br>*❌ Disqualify Lead*<br><small style='color:#666;'>استبعاد الطلب نهائياً لعدم الأهلية أو رغبة العميل</small> |
|  |  | `UNREACHABLE` | `TASK_LEAD_FOLLOWUP` | `null` | warning | **📵 تعذر الوصول للعميل**<br>*📵 Unreachable*<br><small style='color:#666;'>تسجيل محاولة الاتصال وتوليد مهمة متابعة</small> |
| **TASK_LEAD_FOLLOWUP**<br>*الطلب — اتصال متابعة* | `TASK_LEAD_QUALIFY` | `CONNECTED` | `TASK_LEAD_QUALIFY` | `null` | success | **📞 نجاح التواصل في المتابعة**<br>*📞 Follow-up Connected*<br><small style='color:#666;'>التواصل بنجاح مع العميل وتوليد مهمة استيفاء التأهيل</small> |
|  |  | `NO_ANSWER` | `TASK_LEAD_FOLLOWUP` | `null` | warning | **📵 لم يرد (متابعة أخرى)**<br>*📵 No Answer (Retry)*<br><small style='color:#666;'>جدولة متابعة لاحقة حتى بلوغ الحد الأقصى للمحاولات</small> |
|  |  | `BUSY` | `TASK_LEAD_FOLLOWUP` | `null` | warning | **📵 الخط مشغول**<br>*📵 Line Busy*<br><small style='color:#666;'>إعادة المحاولة في وقت لاحق</small> |
|  |  | `QUALIFIED` | `TASK_LEAD_QUALIFY` | `null` | success | **⭐ مؤهل وجاد**<br>*⭐ Qualified & Ready*<br><small style='color:#666;'>الانتقال فوراً لاستكمال بيانات التأهيل والترقية</small> |
|  |  | `DISQUALIFIED` | `null` *(نهائي)* | `null` | danger | **❌ استبعاد الطلب**<br>*❌ Disqualify Lead*<br><small style='color:#666;'>إغلاق الطلب نهائياً لعدم رغبة العميل</small> |
|  |  | `NOT_INTERESTED` | `null` *(نهائي)* | `null` | danger | **🚫 غير مهتم**<br>*🚫 Not Interested*<br><small style='color:#666;'>اعتذار العميل وإغلاق الطلب</small> |
|  |  | `UNREACHABLE` | `null` *(نهائي)* | `null` | danger | **📵 تعذر الوصول نهائياً (استبعاد تلقائي)**<br>*📵 Permanently Unreachable*<br><small style='color:#666;'>إغلاق الطلب كغير مستجيب بعد استنفاد محاولات الاتصال</small> |
| **TASK_LEAD_QUALIFY**<br>*الطلب — استكمال معايير التأهيل* | `TASK_VIEWING_SCHEDULE` | `QUALIFIED` | `TASK_VIEWING_SCHEDULE` | `qual` | success | **⭐ استكمال التأهيل بنجاح وتحويل لصفقة**<br>*⭐ Lead Qualified & Converted*<br><small style='color:#666;'>استيفاء معايير التأهيل وترقية الطلب لصفقة نشطة وتوليد مهمة ترشيح العقارات أو المعاينة</small> |
|  |  | `QUALIFIED_RENT` | `TASK_RENT_MATCH_PROPERTIES` | `qual` | info | **🔑 مؤهل لطلب إيجار**<br>*🔑 Qualified for Rental*<br><small style='color:#666;'>تحويل لمسار الإيجار وتوليد مهمة ترشيح الوحدات السكنية/التجارية</small> |
|  |  | `QUALIFIED_INVESTMENT` | `TASK_INVEST_CONFIRM_OBJECTIVES` | `qual` | primary | **💼 مؤهل لفرصة استثمارية**<br>*💼 Qualified for Investment*<br><small style='color:#666;'>تحويل لمسار الاستثمار وتوليد مهمة تأكيد الأهداف والعوائد</small> |
|  |  | `FOLLOWUP_NEEDED` | `TASK_LEAD_FOLLOWUP` | `null` | warning | **⏳ يحتاج متابعة إضافية**<br>*⏳ Needs Additional Follow-up*<br><small style='color:#666;'>جدولة اتصال متابعة جديد لاستكمال متطلبات وميزانية العميل</small> |
|  |  | `NO_ANSWER` | `TASK_LEAD_FOLLOWUP` | `null` | warning | **📵 تعذر الاتصال أثناء التأهيل**<br>*📵 No Answer during Qualification*<br><small style='color:#666;'>إعادة محاولة المتابعة لاستكمال التأهيل</small> |
|  |  | `DISQUALIFIED` | `null` *(نهائي)* | `null` | danger | **❌ استبعاد الطلب لعدم الملاءمة**<br>*❌ Disqualified / Opportunity Lost*<br><small style='color:#666;'>استبعاد الطلب لعدم الجدية أو الملاءمة المالية أو انسحاب العميل</small> |
|  |  | `NOT_INTERESTED` | `null` *(نهائي)* | `null` | danger | **🚫 غير مهتم بالخيارات المتاحة**<br>*🚫 Not Interested*<br><small style='color:#666;'>أرشفة الطلب لعدم رغبة العميل بالشراء أو الإيجار</small> |
| **TASK_OPPORTUNITY_MATCH_PROPERTIES**<br>*الفرصة — مطابقة وترشيح العقارات* | `TASK_VIEWING_SCHEDULE` | `MATCHED` | `TASK_VIEWING_SCHEDULE` | `match` | success | **🏢 ترشيح الوحدات بنجاح**<br>*🏢 Properties Matched & Presented*<br><small style='color:#666;'>توثيق إرسال مقترحات العقارات وتوليد مهمة جدولة المعاينة الميدانية</small> |
|  |  | `REVISE_CRITERIA` | `TASK_LEAD_FOLLOWUP_QUALIFY` | `null` | info | **🔄 تعديل الشروط والمتابعة مع العميل**<br>*🔄 Revise Criteria & Follow-up*<br><small style='color:#666;'>تحديث متطلبات البحث وتوليد مهمة متابعة وتأهيل لاستيفاء الشروط الجديدة مع العميل</small> |
|  |  | `NONE_FOUND` | `null` *(نهائي)* | `null` | warning | **🔍 لا توجد وحدات مطابقة (قائمة الانتظار وتذكير دوري)**<br>*🔍 No Units Found (Waitlist & 48h Reminder)*<br><small style='color:#666;'>إبقاء الطلب مفتوحاً في قائمة الانتظار مع تفعيل تذكيرات دورية كل 48 ساعة للوسيط ومديره لمتابعة جديد المخزون</small> |
| **TASK_VIEWING_SCHEDULE**<br>*المعاينة — جدولة الزيارة الميدانية* | `TASK_VIEWING_REPORT` | `SCHEDULED` | `TASK_VIEWING_REPORT` | `viewing_schedule` | success | **👁️ تم الاتفاق وتأكيد موعد المعاينة الميدانية**<br>*👁️ Site Visit Scheduled & Confirmed*<br><small style='color:#666;'>تسجيل موعد المعاينة، وتوليد مهمة تقرير المعاينة وترقية الصفقة لـ (VIEWING)</small> |
|  |  | `RESCHEDULED` | `TASK_VIEWING_RESCHEDULE` | `null` | warning | **⏳ تعذر التنسيق / إعادة الجدولة**<br>*⏳ Reschedule Needed*<br><small style='color:#666;'>جدولة موعد متابعة لاحق للتنسيق مع العميل والمالك</small> |
|  |  | `CANCELLED` | `null` *(نهائي)* | `null` | danger | **🚫 إلغاء المعاينة من طرف العميل**<br>*🚫 Viewing Cancelled by Client*<br><small style='color:#666;'>إلغاء المعاينة وتوثيق أسباب الاعتذار</small> |
| **TASK_VIEWING_RESCHEDULE**<br>*المعاينة — إعادة جدولة موعد الزيارة* | `TASK_VIEWING_REPORT` | `SCHEDULED` | `TASK_VIEWING_REPORT` | `viewing_schedule` | success | **👁️ تم تأكيد الموعد البديل للمعاينة**<br>*👁️ Rescheduled Visit Confirmed*<br><small style='color:#666;'>حجز الموعد الجديد وتوليد مهمة تقرير الزيارة</small> |
|  |  | `CANCELLED` | `null` *(نهائي)* | `null` | danger | **🚫 إلغاء المعاينة نهائياً**<br>*🚫 Permanently Cancelled*<br><small style='color:#666;'>اعتذار العميل وإغلاق موعد الزيارة</small> |
| **TASK_VIEWING_REPORT**<br>*المعاينة — رفع تقرير وتقييم الزيارة* | `TASK_OFFER_SUBMIT` | `NO_SHOW` | `TASK_VIEWING_RESCHEDULE` | `null` | warning | **❌ لم يحضر العميل للموعد (No Show)**<br>*❌ Client No-Show*<br><small style='color:#666;'>توثيق عدم الحضور وتوليد مهمة متابعة لإعادة الجدولة لمرة واحدة</small> |
|  |  | `CANCELLED` | `null` *(نهائي)* | `null` | danger | **🚫 اعتذار وإلغاء الزيارة**<br>*🚫 Visit Cancelled*<br><small style='color:#666;'>إلغاء المعاينة</small> |
|  |  | `INTERESTED` | `TASK_OFFER_SUBMIT` | `offer` | success | **⭐ العميل مهتم ويرغب بتقديم عرض مالي**<br>*⭐ Interested — Ready to Submit Offer*<br><small style='color:#666;'>ترقية الصفقة لمرحلة التفاوض (NEGOTIATION) وتوليد مهمة تقديم العرض المالي بمهلة 12 ساعة وتثبيت قيمة السوم</small> |
|  |  | `NOT_INTERESTED` | `null` *(نهائي)* | `null` | danger | **🚫 لم يعجب العقار العميل (صرف النظر)**<br>*🚫 Not Interested in Property*<br><small style='color:#666;'>تسجيل أسباب عدم الإعجاب وتحديث نتيجة الزيارة</small> |
|  |  | `NEEDS_ANOTHER_UNIT` | `TASK_MATCH_PROPERTIES` | `null` | info | **🔄 العقار لم يناسبه ويرغب بمعاينة وحدة بديلة**<br>*🔄 Needs Alternative Unit*<br><small style='color:#666;'>العودة لقائمة العقارات الشاغرة لترشيح واختيار وحدة بديلة للعميل</small> |
|  |  | `REQUESTS_ANOTHER_VIEWING` | `TASK_VIEWING_RESCHEDULE` | `null` | info | **👁️ يرغب بزيارة إضافية للمعاينة**<br>*👁️ Requests Additional Viewing*<br><small style='color:#666;'>جدولة زيارة إضافية لنفس العقار وتنسيق موعد بديل</small> |
| **TASK_OFFER_PREPARE**<br>*العرض — إعداد وتقديم العرض التجاري* | `TASK_OFFER_FOLLOWUP` | `SUBMITTED` | `TASK_OFFER_FOLLOWUP` | `null` | success | **📤 تقديم العرض مباشرة للمالك**<br>*📤 Submit Directly to Owner*<br><small style='color:#666;'>العرض ضمن الصلاحية وتوليد مهمة متابعة قرار المالك</small> |
|  |  | `REQUIRES_APPROVAL` | `TASK_OFFER_MANAGER_APPROVAL` | `null` | warning | **⚠️ يتطلب موافقة مدير الفرع (خصم سعري كبير)**<br>*⚠️ Requires Manager Approval*<br><small style='color:#666;'>العرض يقل عن السعر المستهدف بأكثر من 5% ويحتاج موافقة إدارية</small> |
| **TASK_OFFER_SUBMIT**<br>*العرض — تقديم العرض المالي للوحدة* | `TASK_OFFER_FOLLOWUP` | `SUBMITTED` | `TASK_OFFER_FOLLOWUP` | `null` | success | **📤 تم تسليم العرض المالي للمالك وتوثيقه**<br>*📤 Offer Submitted to Property Owner*<br><small style='color:#666;'>إرسال العرض وتوليد مهمة متابعة استلام الرد بمهلة 24 ساعة</small> |
|  |  | `REQUIRES_APPROVAL` | `TASK_OFFER_MANAGER_APPROVAL` | `offer_concessions` | warning | **⚠️ العرض مشروط بتسهيلات تتطلب اعتماد المدير**<br>*⚠️ Conditional Offer Needs Approval*<br><small style='color:#666;'>تصعيد العرض لمراجعة المدير لاعتماد الشروط الاستثنائية</small> |
| **TASK_OFFER_MANAGER_APPROVAL**<br>*العرض — اعتماد العرض المالي المخفض* | `TASK_OFFER_FOLLOWUP` | `APPROVED` | `TASK_OFFER_FOLLOWUP` | `null` | success | **✅ اعتماد العرض من المدير وتقديمه للمالك**<br>*✅ Approved by Manager & Submitted*<br><small style='color:#666;'>الموافقة على شروط العرض وتوليد مهمة متابعة قرار المالك</small> |
|  |  | `REJECTED` | `TASK_OFFER_PREPARE` | `null` | danger | **❌ رفض العرض وإعادته للتعديل**<br>*❌ Rejected by Manager — Revise*<br><small style='color:#666;'>رفض التسهيلات وإعادة العرض للوسيط لرفع السعر المقدم</small> |
| **TASK_OFFER_FOLLOWUP**<br>*العرض — متابعة رد العميل قبل انتهاء الصلاحية* | `TASK_RESERVATION_VERIFY_AVAILABILITY` | `OFFER_ACCEPTED` | `TASK_RESERVATION_VERIFY_AVAILABILITY` | `null` | success | **🎉 قبول المالك للعرض وتثبيت الاتفاق**<br>*🎉 Offer Accepted by Owner*<br><small style='color:#666;'>ترقية الصفقة لمرحلة الحجز (RESERVATION) وتوليد مهمة التحقق من جاهزية الوحدة وسداد العربون</small> |
|  |  | `COUNTER_OFFER` | `TASK_SALE_NEGOTIATE_CONCESSIONS` | `null` | warning | **⚖️ تفاوض وعرض مالي مضاد من المالك**<br>*⚖️ Owner Counter Offer Received*<br><small style='color:#666;'>استلام عرض مضاد وتوليد مهمة التفاوض على التخفيض وشروط السداد مع المشتري</small> |
|  |  | `REJECTED` | `TASK_OPPORTUNITY_MATCH_PROPERTIES` | `null` | danger | **❌ رفض المالك للعرض أو انتهاء مهلته**<br>*❌ Offer Rejected or Expired*<br><small style='color:#666;'>إغلاق المفاوضات على هذه الوحدة والعودة لمطابقة وترشيح عقارات بديلة للعميل</small> |
| **TASK_SALE_NEGOTIATE_CONCESSIONS**<br>*البيع — التفاوض على التخفيض وشروط السداد الإضافية* | `TASK_OFFER_PREPARE` | `CONCESSION_AGREED` | `TASK_RESERVATION_VERIFY_AVAILABILITY` | `null` | success | **🤝 التوصل لاتفاق نهائي وسعر توافقي**<br>*🤝 Concessions Mutually Agreed*<br><small style='color:#666;'>موافقة الطرفين على التنازلات وترقية الصفقة لمرحلة الحجز والعربون</small> |
|  |  | `COUNTER_PREPARED` | `TASK_OFFER_PREPARE` | `null` | info | **📝 إعداد مسودة عرض مالي محدث بالاتفاق الجديد**<br>*📝 Prepare Updated Offer Draft*<br><small style='color:#666;'>توثيق التعديل السعري في عرض رسمي جديد</small> |
|  |  | `FAILED` | `TASK_OPPORTUNITY_MATCH_PROPERTIES` | `null` | danger | **❌ تعثر التفاوض والعودة لوحدات بديلة**<br>*❌ Negotiation Failed — Match Alternatives*<br><small style='color:#666;'>إنهاء المفاوضات والبحث عن خيارات أخرى للعميل</small> |
| **TASK_RESERVATION_VERIFY_AVAILABILITY**<br>*الحجز — التحقق من جاهزية وتوفر الوحدة* | `TASK_RESERVATION_DEPOSIT_FOLLOWUP` | `AVAILABLE` | `TASK_RESERVATION_DEPOSIT_FOLLOWUP` | `null` | success | **🟢 الوحدة شاغرة ومتاحة للحجز الفوري**<br>*🟢 Unit Available for Immediate Reservation*<br><small style='color:#666;'>تثبيت حجز الوحدة بالمخزون كـ (RESERVED) وتوليد مهمة سداد وتدقيق العربون بمهلة 48 ساعة</small> |
|  |  | `UNAVAILABLE` | `TASK_OPPORTUNITY_MATCH_PROPERTIES` | `null` | danger | **🔴 الوحدة محجوزة أو مباعة لطرف آخر**<br>*🔴 Unit Unavailable / Already Sold*<br><small style='color:#666;'>تعذر الحجز والعودة لمطابقة وترشيح عقار بديل</small> |
| **TASK_RESERVATION_DEPOSIT_FOLLOWUP**<br>*الحجز — متابعة سداد وتدقيق العربون* | `TASK_CONTRACT_DRAFT` | `DEPOSIT_VERIFIED` | `TASK_CONTRACT_DRAFT` | `null` | success | **💰 سداد وتوثيق العربون بالحساب البنكي**<br>*💰 Earnest Money Deposit Verified*<br><small style='color:#666;'>إصدار سند القبض الرسمي، وتثبيت حجز الوحدة، وتوليد مهمة صياغة مسودة العقد</small> |
|  |  | `EXPIRED` | `TASK_RESERVATION_EXPIRY_REVIEW` | `null` | warning | **⏰ انتهاء مهلة العربون (48 ساعة)**<br>*⏰ Deposit Deadline Expired (48h)*<br><small style='color:#666;'>توليد مهمة مراجعة انتهاء الحجز واتخاذ قرار التمديد أو فك القفل</small> |
|  |  | `CANCELLED` | `null` *(نهائي)* | `null` | danger | **🚫 إلغاء الحجز من طرف العميل**<br>*🚫 Reservation Cancelled by Client*<br><small style='color:#666;'>فك حجز الوحدة وإعادتها لمتاح (AVAILABLE)</small> |
| **TASK_RESERVATION_DOCUMENTS**<br>*الحجز — استكمال المستندات الإلزامية* | `TASK_CONTRACT_DRAFT` | `COMPLETED` | `TASK_CONTRACT_DRAFT` | `null` | success | **📁 استكمال وتدقيق كافة المستندات الإلزامية**<br>*📁 Mandatory Documents Verified*<br><small style='color:#666;'>توثيق الهوية والسجل التجاري وصك الملكية والانتقال لصياغة العقد</small> |
| **TASK_RESERVATION_EXPIRY_REVIEW**<br>*الحجز — مراجعة وإدارة الحجز قبل الانتهاء* | `null` *(إغلاق/دوري)* | `EXTENDED` | `TASK_RESERVATION_DEPOSIT_FOLLOWUP` | `null` | warning | **⏳ تمديد مهلة الحجز 24 ساعة إضافية**<br>*⏳ Extend Reservation 24h*<br><small style='color:#666;'>منح العميل مهلة إضافية بناءً على مبرر مقبول وتوليد مهمة متابعة</small> |
|  |  | `RELEASED` | `null` *(نهائي)* | `null` | danger | **🔴 فك الحجز وإعادة إتاحة الوحدة في المخزون**<br>*🔴 Release Unit to Available Stock*<br><small style='color:#666;'>إلغاء الحجز تلقائياً وإتاحة الوحدة للمشترين الآخرين</small> |
|  |  | `CANCELLED` | `null` *(نهائي)* | `null` | danger | **🚫 إنهاء المعاملة وأرشفة الحجز**<br>*🚫 Cancel & Archive Deal*<br><small style='color:#666;'>إغلاق الحجز المنتهي وإلغاء المعاملة</small> |
| **TASK_CONTRACT_DRAFT**<br>*العقد — صياغة وإعداد مسودة العقد الرسمي* | `TASK_CONTRACT_INTERNAL_REVIEW` | `SUBMITTED` | `TASK_CONTRACT_INTERNAL_REVIEW` | `null` | success | **📤 إرسال المسودة للمراجعة القانونية والاعتماد**<br>*📤 Submit Draft for Legal Review*<br><small style='color:#666;'>إحالة مسودة العقد المكتملة للإدارة القانونية للتدقيق والاعتماد الداخلي</small> |
| **TASK_CONTRACT_INTERNAL_REVIEW**<br>*العقد — المراجعة القانونية والاعتماد الداخلي* | `TASK_CONTRACT_SIGNATURE` | `APPROVED` | `TASK_CONTRACT_SIGNATURE` | `null` | success | **✅ اعتماد مسودة العقد للمطابقة والتوقيع**<br>*✅ Contract Approved for Signature*<br><small style='color:#666;'>اعتماد المسودة وتوليد مهمة توقيع العقد من كافة الأطراف عبر شبكة إيجار أو إلكترونياً</small> |
|  |  | `REVISIONS_NEEDED` | `TASK_CONTRACT_DRAFT` | `null` | warning | **📝 طلب تعديلات قانونية إضافية**<br>*📝 Legal Amendments Requested*<br><small style='color:#666;'>إعادة المسودة للتعديل وفق ملاحظات التدقيق القانوني والشؤون التعاقدية</small> |
| **TASK_CONTRACT_SIGNATURE**<br>*العقد — متابعة توقيع العقد من العميل والأطراف* | `TASK_CONTRACT_HANDOVER` | `SIGNED` | `TASK_CONTRACT_HANDOVER` | `null` | success | **✍️ اكتمال توقيع وتوثيق العقد من كافة الأطراف**<br>*✍️ Contract Signed & Documented by All Parties*<br><small style='color:#666;'>ترقية الصفقة إلى (WON) وتوليد مهمة تسليم الوحدة وإصدار فواتير الرسوم والعمولة</small> |

---

### ب. مسار الإيجار وإدارة الأملاك (Rental Pipeline — 5 مهام)

يوثق الجدول التالي قوالب مهام التأجير، ودورة حياة المستأجر من الاتصال الأولي وحتى التوثيق بشبكة إيجار ومتابعة التحصيل:

| كود المهمة (`template_id`) | المسار الافتراضي (`next_template_id`) | نتيجة التفرع (`outcome_key`) | الخطوة اللاحقة (`next_template_id`) | الحقول الإلزامية (`requires_fields`) | شارة العرض (`style`) | المسمى والتوصيف العربي / الإنجليزي |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **TASK_RENT_LEAD_CONTACT_QUALIFY**<br>*طلب الإيجار — الاتصال الأولي واستكمال التأهيل* | `TASK_MATCH_PROPERTIES` | `UNREACHABLE` | `TASK_LEAD_FOLLOWUP_QUALIFY` | `callback` | info | **📵 تعذر الوصول / لا يوجد رد**<br>*📵 Unreachable / No Answer*<br><small style='color:#666;'>تسجيل محاولة اتصال أولية وتوليد مهمة متابعة وتأهيل (بحد أقصى 3 محاولات)</small> |
|  |  | `NOT_INTERESTED` | `null` *(نهائي)* | `null` | danger | **🚫 غير مهتم بالاستئجار**<br>*🚫 Not Interested in Renting*<br><small style='color:#666;'>إغلاق الطلب واستبعاده بناء على رغبة العميل</small> |
|  |  | `INVALID_CONTACT` | `null` *(نهائي)* | `null` | danger | **📵 رقم خاطئ / بيانات غير صالحة**<br>*📵 Invalid Number / Data*<br><small style='color:#666;'>استبعاد الطلب لعدم صحة بيانات الاتصال نهائياً</small> |
|  |  | `CALLBACK_REQUESTED` | `TASK_LEAD_FOLLOWUP_QUALIFY` | `callback` | info | **⏰ طلب معاودة الاتصال**<br>*⏰ Callback Requested*<br><small style='color:#666;'>تحديد موعد وتوقيت لإعادة الاتصال بالعميل واستكمال التأهيل</small> |
|  |  | `CONTACTED_QUALIFIED` | `TASK_MATCH_PROPERTIES` | `qual` | success | **📞 تم الاتصال واستكمال تأهيل الإيجار بنجاح**<br>*📞 Successfully Connected & Qualified*<br><small style='color:#666;'>تم التواصل مع العميل واستيفاء معايير ميزانية الإيجار والمدينة وترقية الطلب للمطابقة العقارية</small> |
| **TASK_RENT_VIEWING_FOLLOW_UP**<br>*الإيجار — تأكيد المعاينة ومتابعة رغبة العميل* | `TASK_RENT_PREPARE_TENANCY` | `NO_SHOW` | `TASK_VIEWING_RESCHEDULE` | `null` | warning | **❌ تعذر حضور المستأجر للمعاينة**<br>*❌ Tenant No-Show*<br><small style='color:#666;'>جدولة موعد بديل</small> |
|  |  | `INTERESTED` | `TASK_RENT_PREPARE_TENANCY` | `null` | success | **⭐ رغبة المستأجر في استئجار الوحدة**<br>*⭐ Ready to Rent Unit*<br><small style='color:#666;'>الانتقال لمرحلة صياغة وإبرام عقد الإيجار الرسمي</small> |
|  |  | `NOT_INTERESTED` | `null` *(نهائي)* | `null` | danger | **🚫 صرف النظر عن الاستئجار**<br>*🚫 Not Interested in Renting*<br><small style='color:#666;'>إغلاق المعاملة</small> |
|  |  | `NEEDS_ANOTHER_UNIT` | `TASK_MATCH_PROPERTIES` | `null` | info | **🔄 يرغب بعرض وحدات إيجارية بديلة**<br>*🔄 Needs Alternative Rental Unit*<br><small style='color:#666;'>العودة لقائمة الوحدات الشاغرة لترشيح بديل</small> |
|  |  | `REQUESTS_ANOTHER_VIEWING` | `TASK_VIEWING_RESCHEDULE` | `null` | info | **👁️ طلب زيارة إضافية للمستأجر**<br>*👁️ Requests Additional Viewing*<br><small style='color:#666;'>جدولة زيارة إضافية للمستأجر وتنسيق موعد بديل</small> |
| **TASK_RENT_SPECIAL_CONDITIONS_NEGOTIATION**<br>*الإيجار — التفاوض على فترات السماح والشروط الاستثنائية* | `TASK_RENT_PREPARE_TENANCY` | `CONDITIONS_AGREED` | `TASK_RENT_PREPARE_TENANCY` | `null` | success | **🤝 التوصل لاتفاق على الشروط وفترات السماح**<br>*🤝 Special Terms & Grace Period Agreed*<br><small style='color:#666;'>اعتماد بنود عقد الإيجار والانتقال لإبرامه رسمياً</small> |
|  |  | `REJECTED` | `TASK_RENT_MATCH_PROPERTIES` | `null` | danger | **❌ رفض الشروط الاستثنائية**<br>*❌ Special Terms Rejected*<br><small style='color:#666;'>تعذر التوافق والعودة لترشيح وحدات أخرى</small> |
| **TASK_RENT_PREPARE_TENANCY**<br>*الإيجار — صياغة وإبرام عقد الإيجار الرسمي* | `TASK_RENT_COLLECTION_MONITORING` | `AGREEMENT_EXECUTED` | `TASK_RENT_COLLECTION_MONITORING` | `tenancy_terms` | success | **📑 اكتمال إبرام وتوثيق عقد الإيجار الرسمي**<br>*📑 Ejar Tenancy Agreement Executed*<br><small style='color:#666;'>توثيق وتفعيل العقد في شبكة إيجار وتفنيد الدفعات والبنود وتوليد مسار التحصيل الدوري</small> |
|  |  | `TERMS_REJECTED` | `TASK_RENT_MATCH_PROPERTIES` | `null` | danger | **🚫 تعذر الاتفاق على بنود العقد وصرف النظر**<br>*🚫 Tenancy Terms Rejected*<br><small style='color:#666;'>إلغاء المعاملة الإيجارية الحالية والعودة لترشيح وحدات بديلة للعميل</small> |
| **TASK_RENT_SECURITY_DEPOSIT_RECEIPT**<br>*الإيجار — توثيق واستلام مبلغ تأمين الأضرار والضمان* | `TASK_RENT_COLLECTION_MONITORING` | `RECEIVED` | `TASK_RENT_COLLECTION_MONITORING` | `null` | success | **💵 استلام وتوثيق مبلغ تأمين الأضرار والضمان**<br>*💵 Security Deposit Received & Documented*<br><small style='color:#666;'>إيداع مبلغ الضمان في حساب الأمانات وتوليد مهمة متابعة الإيجار</small> |

---

### ج. مسار الاستثمار المؤسسي (Institutional Investment Pipeline — 9 مهام)

يوثق الجدول التالي دورة الاستحواذ الاستثماري، والفحص الفني، وتدقيق النماذج المالية والتدفقات النقدية، وإدارة المحفظة:

| كود المهمة (`template_id`) | المسار الافتراضي (`next_template_id`) | نتيجة التفرع (`outcome_key`) | الخطوة اللاحقة (`next_template_id`) | الحقول الإلزامية (`requires_fields`) | شارة العرض (`style`) | المسمى والتوصيف العربي / الإنجليزي |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **TASK_INVEST_LEAD_CONTACT_QUALIFY**<br>*طلب الاستثمار — الاتصال الأولي واستكمال التأهيل* | `TASK_INVEST_CONFIRM_OBJECTIVES` | `UNREACHABLE` | `TASK_INVEST_FOLLOWUP_QUALIFY` | `callback` | info | **📵 تعذر الوصول / لا يوجد رد**<br>*📵 Unreachable / No Answer*<br><small style='color:#666;'>تسجيل محاولة اتصال أولية وتوليد مهمة متابعة وتأهيل (بحد أقصى 3 محاولات)</small> |
|  |  | `NOT_INTERESTED` | `null` *(نهائي)* | `null` | danger | **🚫 غير مهتم بالاستثمار**<br>*🚫 Not Interested in Investing*<br><small style='color:#666;'>إغلاق الطلب واستبعاده بناء على رغبة المستثمر</small> |
|  |  | `INVALID_CONTACT` | `null` *(نهائي)* | `null` | danger | **📵 رقم خاطئ / بيانات غير صالحة**<br>*📵 Invalid Number / Data*<br><small style='color:#666;'>استبعاد الطلب لعدم صحة بيانات الاتصال نهائياً</small> |
|  |  | `CALLBACK_REQUESTED` | `TASK_INVEST_FOLLOWUP_QUALIFY` | `callback` | info | **⏰ طلب معاودة الاتصال**<br>*⏰ Callback Requested*<br><small style='color:#666;'>تحديد موعد وتوقيت لإعادة الاتصال بالمستثمر واستكمال التأهيل</small> |
|  |  | `CONTACTED_QUALIFIED` | `TASK_INVEST_CONFIRM_OBJECTIVES` | `qual` | success | **📞 تم الاتصال وتأهيل المستثمر بنجاح**<br>*📞 Successfully Connected & Qualified*<br><small style='color:#666;'>تم التواصل مع المستثمر وتأكيد الملاءة المالية والانتقال إلى جلسة تحديد الأهداف والعائد</small> |
| **TASK_INVEST_FOLLOWUP_QUALIFY**<br>*طلب الاستثمار — متابعة الاتصال والتأهيل* | `TASK_INVEST_CONFIRM_OBJECTIVES` | `UNREACHABLE` | `TASK_INVEST_FOLLOWUP_QUALIFY` | `callback` | info | **📵 تعذر الوصول / لا يوجد رد**<br>*📵 Unreachable / No Answer*<br><small style='color:#666;'>تسجيل محاولة متابعة (يغلق الطلب كغير مستجيب تلقائياً بعد 3 محاولات)</small> |
|  |  | `NOT_INTERESTED` | `null` *(نهائي)* | `null` | danger | **🚫 غير مهتم بالاستثمار**<br>*🚫 Not Interested in Investing*<br><small style='color:#666;'>إغلاق الطلب واستبعاده بناء على رغبة المستثمر</small> |
|  |  | `CALLBACK_REQUESTED` | `TASK_INVEST_FOLLOWUP_QUALIFY` | `callback` | info | **⏰ طلب معاودة الاتصال**<br>*⏰ Callback Requested*<br><small style='color:#666;'>تحديد موعد جديد لمعاودة الاتصال بالمستثمر</small> |
|  |  | `CONTACTED_QUALIFIED` | `TASK_INVEST_CONFIRM_OBJECTIVES` | `qual` | success | **📞 تم الاتصال واستكمال التأهيل بنجاح**<br>*📞 Successfully Connected & Qualified*<br><small style='color:#666;'>تم التواصل في المتابعة واستيفاء معايير التأهيل وتأكيد الملاءة المالية والانتقال إلى جلسة تحديد الأهداف</small> |
| **TASK_INVEST_COMPARE_RETURNS**<br>*الاستثمار — مقارنة العوائد الاستثمارية للوحدات المرشحة* | `TASK_INVEST_SCHEDULE_INSPECTION` | `RETURNS_COMPARED` | `TASK_INVEST_SCHEDULE_INSPECTION` | `null` | success | **📊 تم اختيار العقار الأفضل وتأكيد جدولة الفحص الفني**<br>*📊 Best Asset Selected — Schedule Inspection*<br><small style='color:#666;'>اعتماد الوحدة الأعلى عائداً وتوليد مهمة جدولة الفحص الفني الميداني (Due Diligence)</small> |
|  |  | `PROCEED_TO_OFFER` | `TASK_INVEST_PREPARE_ACQUISITION_OFFER` | `null` | primary | **⚡ الانتقال المباشر لتقديم عرض الاستحواذ (مسار سريع)**<br>*⚡ Fast-Track: Proceed Directly to Acquisition Offer*<br><small style='color:#666;'>تجاوز الفحص الفني بناءً على طلب المستثمر وتوليد مهمة تجهيز عرض الاستحواذ فوراً</small> |
|  |  | `NO_SUITABLE_UNITS` | `null` *(نهائي)* | `null` | warning | **🔍 لا توجد أصول تحقق معدل العائد المطلوب (Hurdle Rate)**<br>*🔍 No Units Meet Target Hurdle Rate*<br><small style='color:#666;'>حفظ المتطلبات للبحث المستقبلي</small> |
| **TASK_INVEST_SCHEDULE_INSPECTION**<br>*الاستثمار — جدولة وتنسيق معاينة الفحص الفني والاستثماري* | `TASK_INVEST_INSPECTION_REPORT` | `SCHEDULED` | `TASK_INVEST_INSPECTION_REPORT` | `viewing_schedule` | success | **👁️ تأكيد موعد الفحص الفني والاستثماري**<br>*👁️ Inspection Scheduled & Confirmed*<br><small style='color:#666;'>تنسيق موعد زيارة الفحص الفني للوحدة وتوليد مهمة تقرير الفحص</small> |
|  |  | `CANCELLED` | `null` *(نهائي)* | `null` | danger | **🚫 إلغاء المعاينة من طرف المستثمر**<br>*🚫 Inspection Cancelled*<br><small style='color:#666;'>إلغاء المعاينة وأرشفة الموعد</small> |
| **TASK_INVEST_INSPECTION_REPORT**<br>*الاستثمار — إعداد وتوثيق تقرير الفحص الفني والاستثماري (Due Diligence)* | `TASK_INVEST_VALIDATE_FINANCIALS` | `RECOMMENDED` | `TASK_INVEST_VALIDATE_FINANCIALS` | `null` | success | **⭐ توصية بقبول العقار الاستثماري وسلامة الفحص**<br>*⭐ Asset Recommended for Investment*<br><small style='color:#666;'>اجتياز الفحص الفني (Due Diligence) بنجاح وتوليد مهمة تدقيق التدفقات والافتراضات المالية</small> |
|  |  | `NOT_RECOMMENDED` | `TASK_INVEST_COMPARE_RETURNS` | `null` | danger | **❌ عدم التوصية بالعقار (عيوب فنية جوهرية)**<br>*❌ Not Recommended (Major Technical Deficiencies)*<br><small style='color:#666;'>صرف النظر عن الأصل لعدم الجدوى الفنية والعودة لمقارنة عوائد وحدات بديلة</small> |
| **TASK_INVEST_VALIDATE_FINANCIALS**<br>*الاستثمار — تدقيق والتحقق من الافتراضات المالية* | `TASK_INVEST_PREPARE_ACQUISITION_OFFER` | `VALIDATED` | `TASK_INVEST_PREPARE_ACQUISITION_OFFER` | `null` | success | **📈 اعتماد صحة التدفقات النقدية والتقييم المالي**<br>*📈 Financial Cash Flows & Valuation Validated*<br><small style='color:#666;'>العوائد الاستثمارية ومعدل الرسملة (Cap Rate) تحقق المستهدف، والانتقال لإعداد عرض الاستحواذ</small> |
|  |  | `DISCOUNT_REQUIRED` | `TASK_INVEST_NEGOTIATE_PRICE_DISCOUNT` | `null` | warning | **⚠️ يتطلب تعديلاً سعرياً وتفاوضاً على خصم عيوب الفحص (CapEx)**<br>*⚠️ Price Discount Required (CapEx Defects)*<br><small style='color:#666;'>توليد مهمة التفاوض على خصم تكاليف الصيانة لتحقيق العائد المستهدف للمستثمر</small> |
|  |  | `REJECTED` | `TASK_INVEST_COMPARE_RETURNS` | `null` | danger | **❌ العائد الاستثماري دون الحد الأدنى المقبول**<br>*❌ Yield Below Hurdle Rate*<br><small style='color:#666;'>صرف النظر والعودة لمقارنة عوائد وحدات استثمارية أخرى</small> |
| **TASK_INVEST_NEGOTIATE_PRICE_DISCOUNT**<br>*الاستثمار — التفاوض على التعديل السعري وعيوب الفحص (CapEx)* | `TASK_INVEST_PREPARE_ACQUISITION_OFFER` | `DISCOUNT_ACCEPTED` | `TASK_INVEST_PREPARE_ACQUISITION_OFFER` | `null` | success | **🟢 موافقة البائع على الخصم كاملاً**<br>*🟢 Seller Accepted Full Discount*<br><small style='color:#666;'>تعديل سعر الشراء ليطابق تكلفة الـ CapEx والانتقال لعرض الاستحواذ</small> |
|  |  | `COMPROMISE_AGREED` | `TASK_INVEST_PREPARE_ACQUISITION_OFFER` | `null` | warning | **🟡 التوصل لتسوية وسطية واتفاق على تخفيض جزئي**<br>*🟡 Compromise Discount Agreed*<br><small style='color:#666;'>اعتماد السعر التوافقي والانتقال لتجهيز عرض الاستحواذ للمستثمر</small> |
|  |  | `DISCOUNT_REJECTED` | `TASK_INVEST_PREPARE_ACQUISITION_OFFER` | `null` | warning | **🔴 رفض البائع للخصم والتمسك بسعره الأصلي**<br>*🔴 Seller Rejected Discount*<br><small style='color:#666;'>المضي قدماً بالسعر الأصلي وعرض القرار النهائي للمستثمر</small> |
|  |  | `NEGOTIATION_FAILED` | `TASK_INVEST_COMPARE_RETURNS` | `null` | danger | **❌ فشل التفاوض وصرف النظر عن الأصل**<br>*❌ Negotiation Failed — Exit Asset*<br><small style='color:#666;'>العودة لمقارنة وحدات استثمارية بديلة</small> |
| **TASK_INVEST_PREPARE_ACQUISITION_OFFER**<br>*الاستثمار — إعداد وتقديم عرض الاستحواذ* | `TASK_INVEST_BASELINE_PERFORMANCE` | `OFFER_ACCEPTED` | `TASK_INVEST_BASELINE_PERFORMANCE` | `null` | success | **🤝 قبول البائع لعرض الاستحواذ وتثبيت الصفقة**<br>*🤝 Acquisition Offer Formally Accepted*<br><small style='color:#666;'>إتمام الاستحواذ بنجاح (WON) وتوليد مهمة تأسيس خط الأساس لأداء الاستثمار</small> |
|  |  | `OFFER_COMPROMISE` | `TASK_INVEST_BASELINE_PERFORMANCE` | `null` | success | **🤝 قبول العرض بشروط سداد معدلة**<br>*🤝 Accepted with Adjusted Terms*<br><small style='color:#666;'>اعتماد الصفقة وبدء خط الأساس</small> |
|  |  | `OFFER_REJECTED` | `TASK_INVEST_COMPARE_RETURNS` | `null` | danger | **❌ رفض البائع لعرض الاستحواذ نهائياً**<br>*❌ Acquisition Offer Rejected*<br><small style='color:#666;'>تعذر التوصل لاتفاق استحواذ وإغلاق المعاملة والعودة للبحث عن فرص استثمارية بديلة</small> |
| **TASK_INVEST_PORTFOLIO_REVIEW**<br>*الاستثمار — مراجعة أداء المحفظة الاستثمارية* | `null` *(إغلاق/دوري)* | `HOLD` | `TASK_INVEST_MONITOR_ACTUAL_RETURNS` | `null` | success | **📈 استمرار الاحتفاظ بالأصل (Hold Strategy)**<br>*📈 Hold Strategy Confirmed*<br><small style='color:#666;'>الأداء المالي يطابق مستهدف خط الأساس، وتوليد مهمة مراقبة وتدقيق العوائد الدورية</small> |
|  |  | `EXIT` | `null` *(نهائي)* | `null` | primary | **💰 التوصية بالتخارج وإعادة توظيف رأس المال (Strategic Exit)**<br>*💰 Strategic Exit & Capital Recycling Recommended*<br><small style='color:#666;'>تحقيق الأفق الزمني المستهدف وتوصية ببيع الأصل لتحقيق الأرباح الرأسمالية</small> |

---

### د. المهام الحتمية والتشغيلية والمالية والإدارية (Deterministic Operational & Compliance Tasks — 21 مهمة)

هذه المهام خطية ومباشرة لا تتطلب تفرعات شرطية متعددة الخيارات، بل تتبع إجراءات عمل نظامية وحتمية مع تحديد المهلة الزمنية والدور المسؤول:

| كود المهمة (`template_id`) | المسار التالي الافتراضي | المهلة الزمنية (SLA) | الدور المسؤول (`owner_role`) | المسمى العربي والإنجليزي | الدور التشغيلي والنظامي |
| :--- | :--- | :---: | :--- | :--- | :--- |
| **`TASK_COLLECT_SAUDI_FEES`** | `null` *(مهمة مستقلة/نهاية مسار)* | 48 ساعة | `ACCOUNTANT` | **المالية — تحصيل وتدقيق الرسوم والضرائب النظامية (العميل والمالك)**<br>*Finance — Invoicing & Collecting Saudi Statutory Fees (Customer & Owner)* | إصدار فواتير الرسوم والضرائب النظامية (التصرفات العقارية / السعي / إيجار) منفصلة للعميل والمالك وتحصيلها 100% في الحساب البنكي. |
| **`TASK_COMMISSION_SETTLEMENT`** | `null` *(مهمة مستقلة/نهاية مسار)* | 48 ساعة | `ACCOUNTANT` | **المالية — تدقيق واعتماد وصرف عمولة الوسيط**<br>*Finance — Commission Audit, Approval & Disbursement* | تأكيد تحصيل كامل سعي الوساطة في حساب الشركة البنكي، واعتماد واحتساب عمولة الوسيط المكلف في مسير العمولات. |
| **`TASK_COMPANY_LICENSE_RENEWAL`** | `null` *(مهمة مستقلة/نهاية مسار)* | 72 ساعة | `MANAGER` | **متابعة وتجديد تراخيص المؤسسة الرسمية**<br>*Renew Official Company Licenses* | تجديد الترخيص وسداد الرسوم وإرفاق النسخة المحدثة في خزينة المستندات |
| **`TASK_CONTRACT_HANDOVER`** | `null` *(مهمة مستقلة/نهاية مسار)* | 72 ساعة | `PROPERTY_MANAGEMENT` | **العقد — الفحص الفني وتسليم الوحدة للعميل**<br>*Contract — Finalize Handover* | الفحص الميداني للوحدة وتوقيع محضر الاستلام والتسليم الفني مع المشتري/المستأجر وتسليم المفاتيح والملحقات وتصفية العدادات. |
| **`TASK_CONTRACT_RECONCILIATION`** | `null` *(مهمة مستقلة/نهاية مسار)* | 48 ساعة | `ACCOUNTANT` | **العقد — المطابقة المالية وتسوية جدول الدفعات**<br>*Contract — Payment and Reconciliation* | تدقيق سداد الدفعة الأولى وتسوية قيد العربون في الحسابات، واعتماد جدول الأقساط والمطابقة المالية الدفترية. |
| **`TASK_DEAL_FINANCIAL_SETTLEMENT`** | `null` *(مهمة مستقلة/نهاية مسار)* | 48 ساعة | `ACCOUNTANT` | **المالية — تسوية وإلغاء المعاملات المالية (إشعارات دائنة وتصفية العربون والمستحقات)**<br>*Finance — Settle and Reconcile Financial Reversals (Credit Notes & Deposits)* | المالية — تسوية وإلغاء المعاملات المالية (إشعارات دائنة وتصفية العربون والمستحقات) |
| **`TASK_DEAL_INVENTORY_RELEASE`** | `null` *(مهمة مستقلة/نهاية مسار)* | 12 ساعة | `SALES_AGENT` | **العمليات والمخزون — فك حجز الوحدة العقارية وإعادتها للمخزون المتاح (AVAILABLE)**<br>*Operations — Release Unit Reservation Back to Available Inventory* | العمليات والمخزون — فك حجز الوحدة العقارية وإعادتها للمخزون المتاح (AVAILABLE) |
| **`TASK_INVEST_BASELINE_PERFORMANCE`** | `TASK_INVEST_MONITOR_ACTUAL_RETURNS` | 48 ساعة | `INVESTMENT_ADVISOR` | **الاستثمار — تأسيس خط الأساس لأداء الاستثمار**<br>*Investment — Establish Performance Baseline* | توثيق وتثبيت أرقام خط الأساس المالية (سعر الاستحواذ الإجمالي، صافي الإيراد السنوي المتوقع، ومعدل الرسملة والعائد على النقد). |
| **`TASK_INVEST_CONFIRM_OBJECTIVES`** | `TASK_INVEST_COMPARE_RETURNS` | 24 ساعة | `INVESTMENT_ADVISOR` | **الاستثمار — تأكيد وتحديد الأهداف الاستثمارية**<br>*Investment — Confirm Investment Objectives* | عقد الجلسة الاستشارية وتحديد وتأكيد رأس المال المستهدف، العائد المطلوب، الأفق الزمني، درجة تحمل المخاطر، والإستراتيجية الاستثمارية. |
| **`TASK_INVEST_ENVIRONMENTAL_SOIL_CHECK`** | `null` *(مهمة مستقلة/نهاية مسار)* | 48 ساعة | `INVESTMENT_ADVISOR` | **الاستثمار — الفحص المساحي وميكانيكا التربة والسلامة البيئية**<br>*Investment — Boundary Survey, Soil Mechanics & Environmental Safety* | مراجعة الكروكي المساحي ومطابقة الأبعاد والارتدادات، وتقرير التربة أو التصريف والمناسيب الجغرافية. |
| **`TASK_INVEST_LEGAL_TITLE_AUDIT`** | `null` *(مهمة مستقلة/نهاية مسار)* | 48 ساعة | `LEGAL` | **الاستثمار — التدقيق القانوني والتأكد من سلامة الصك والملكية**<br>*Investment — Title Deed Legal Due Diligence & Audit* | التحقق من سريان الصك الإلكتروني عبر البورصة العقارية/ناجز، خلو العقار من النزاعات، صحة حدود العقار والوقف والوصية. |
| **`TASK_INVEST_MONITOR_ACTUAL_RETURNS`** | `TASK_INVEST_PORTFOLIO_REVIEW` | 72 ساعة | `INVESTMENT_ADVISOR` | **الاستثمار — مراقبة ومقارنة العوائد الفعلية**<br>*Investment — Monitor Actual Returns* | تدقيق ومقارنة التدفقات النقدية والإيجارات الفعلية المحصلة ومصاريف التشغيل ومقارنتها بخط الأساس المرصود ورصد الانحرافات. |
| **`TASK_INVEST_TAQEEM_VALUATION`** | `null` *(مهمة مستقلة/نهاية مسار)* | 72 ساعة | `INVESTMENT_ADVISOR` | **الاستثمار — طلب تقرير تقييم عقاري معتمد (مقيم Taqeem)**<br>*Investment — Certified Valuation Report (Taqeem Standard)* | تكليف مقيّم معتمد من هيئة 'مقيّمين'، استلام التقرير، ومقارنة القيمة السوقية المعتمدة بسعر الاستحواذ. |
| **`TASK_INVEST_TAX_ZAKAT_ADVISORY`** | `null` *(مهمة مستقلة/نهاية مسار)* | 24 ساعة | `ACCOUNTANT` | **الاستثمار — الاستشارة الضريبية وضريبة التصرفات العقارية (RETT)**<br>*Investment — Real Estate Transaction Tax (RETT) & Zakat Advisory* | تحديد الوعاء الضريبي (5% تصرفات عقارية)، التحقق من شروط الإعفاء أو الاسترداد، وحساب الأثر المالي على صافي العائد. |
| **`TASK_LEAD_COMPLETE_INFO`** | `null` *(مهمة مستقلة/نهاية مسار)* | 2 ساعة | `SALES_AGENT` | **الطلب — استكمال البيانات الناقصة**<br>*Lead — Complete Missing Information* | التواصل مع العميل واستكمال البيانات الناقصة في الطلب (الميزانية، المدينة، الأحياء، أو تفاصيل الاتصال). |
| **`TASK_RENT_COLLECTION_MONITORING`** | `null` *(مهمة مستقلة/نهاية مسار)* | 72 ساعة | `ACCOUNTANT` | **المالية — متابعة وتدقيق تحصيل الإيجار والدفعات المستحقة**<br>*Finance — Verify Rent Collection & Reconcile Account* | رصد ومتابعة استحقاق دفعات الإيجار الدورية، وتدقيق توريد الأقساط في الحساب البنكي وتسويتها وإصدار الإيصالات. |
| **`TASK_RENT_COMMERCIAL_LICENSING_CHECK`** | `null` *(مهمة مستقلة/نهاية مسار)* | 24 ساعة | `LEASING_AGENT` | **الإيجار — التحقق من مطابقة اشتراطات الرخص والنشاط التجاري**<br>*Rental — Municipal Commercial Licensing & Zoning Compatibility* | التحقق من إمكانية استخراج رخصة النشاط التجاري للوحدة لدى الأمانة والدفاع المدني دون عوائق تخطيطية. |
| **`TASK_RENT_TENANT_SCREENING_CREDIT`** | `null` *(مهمة مستقلة/نهاية مسار)* | 12 ساعة | `LEASING_AGENT` | **الإيجار — الاستعلام عن السلوك الإيجاري والتعثر المالي للمستأجر**<br>*Rental — Tenant Screening & Ejar / Credit History Check* | التحقق من السجل الائتماني والالتزام بالسداد عبر منصة إيجار/سمة، والتأكد من خلو المستأجر من السوابق الإيجارية المتعثرة. |
| **`TASK_SALE_DEFECTS_DISCLOSURE`** | `null` *(مهمة مستقلة/نهاية مسار)* | 24 ساعة | `SALES_AGENT` | **البيع — إعداد وتوقيع إقرار الإفصاح عن عيوب العقار**<br>*Sale — Property Condition & Defects Disclosure Statement* | حصر وإفصاح المالك عن أية عيوب جوهرية أو خفية والتوقيع على إقرار الإفصاح النظامي لحماية أطراف الصفقة. |
| **`TASK_SALE_MORTGAGE_PREQUALIFICATION`** | `null` *(مهمة مستقلة/نهاية مسار)* | 48 ساعة | `SALES_AGENT` | **البيع — التنسيق مع جهات التمويل العقاري والتأهيل البنكي**<br>*Sale — Mortgage Facilitation & Bank Prequalification* | التأكد من الأهلية التمويلية للعميل، واستلام خطاب الموافقة المبدئية أو الحسبة التمويلية المعتمدة من البنك. |
| **`TASK_SALE_TITLE_DEED_VERIFICATION`** | `null` *(مهمة مستقلة/نهاية مسار)* | 24 ساعة | `LEGAL` | **البيع — التحقق من سلامة الصك والرهن العقاري والفرز**<br>*Sale — Title Deed, Mortgage Release & Subdivision Verification* | التأكد من سريان الصك، فك الرهن البنكي إن وجد، واكتمال محاضر الفرز للوحدات المفرزة لدى بلدي. |

---

## 4. تحليل التكرار والمتشابهات وخطة التوحيد المعياري (Redundancy Canonicalization)

لضمان نظافة واجهات المستخدم وتفادي تشتت الوسطاء والمديرين، تم اعتماد **24 مفتاحاً معيارياً (Canonical Keys)** وحذف الخيارات المكررة من شاشات الإنجاز في جدول `workflow_templates`.

وفي نفس الوقت، ولضمان التوافق الرجعي الكامل 100% مع أي برمجيات قديمة أو استدعاءات API خارجية أو سيناريوهات اختبار آلية، تم تثبيت قاموس التحويل التلقائي في محرك سير العمل [`WorkflowEngine`](file:///home/nemro/RECRM/src/backend/app/services/workflow_engine.py#L726-L869):

| # | كود المهمة (`template_id`) | المفتاح المعياري المعتمد (`Canonical Key`) | المفاتيح المكررة المحولة تلقائياً (`Legacy Aliases`) | المبرر المعماري والنظامي للتوحيد |
| :---: | :--- | :--- | :--- | :--- |
| **1** | `TASK_RENT_VIEWING_FOLLOW_UP` | **`REQUESTS_ANOTHER_VIEWING`** | `ANOTHER_VIEWING` | توحيد صيغة طلب زيارة إضافية مع مسار البيع والمعاينات |
| **2** | `TASK_CONTRACT_DRAFT` | **`SUBMITTED`** | `DRAFTED` | المسودة تم إعدادها ورفعها، لا داعي لتكرار خيار يقود لنفس المراجعة القانونية |
| **3** | `TASK_CONTRACT_INTERNAL_REVIEW` | **`APPROVED`** | `APPROVED_DRAFT` | اعتماد المسودة يقود للتوقيع، تم توحيد اللفظ مع شروط الاعتماد |
| **4** | `TASK_CONTRACT_INTERNAL_REVIEW` | **`REVISIONS_NEEDED`** | `REJECTED` | في تدقيق العقود الإجراء الفعلي هو "طلب تعديلات"، وكلمة رفض توحي بفسخ الصفقة |
| **5** | `TASK_CONTRACT_SIGNATURE` | **`SIGNED`** | `RECORD_SIGNATURE` | توقيع العقد حدث تعاقدي موحد يقود لتسليم الوحدة |
| **6** | `TASK_OFFER_FOLLOWUP` | **`COUNTER_OFFER`** | `COUNTER`, `COUNTERED`, `NEGOTIATION` | 4 خيارات كانت تقود لنفس المهمة! تم توحيدها على `COUNTER_OFFER` لمنع الالتباس |
| **7** | `TASK_OFFER_FOLLOWUP` | **`OFFER_ACCEPTED`** | `ACCEPTED`, `ACCEPT` | توحيد الاسم الوصفي لقبول العرض عبر كافة المسارات |
| **8** | `TASK_OFFER_FOLLOWUP` | **`REJECTED`** | `EXPIRED`, `REJECT` | انتهاء مهلة العرض دون رد المالك يعامل نظامياً كرفض للعرض |
| **9** | `TASK_RESERVATION_DEPOSIT_FOLLOWUP` | **`DEPOSIT_VERIFIED`** | `PAID`, `VERIFIED` | 3 خيارات لنفس الإجراء؛ `DEPOSIT_VERIFIED` هو المصطلح المصرفي والقانوني الأدق |
| **10** | `TASK_RESERVATION_VERIFY_AVAILABILITY` | **`AVAILABLE`** | `CONFIRMED` | جاهزية الوحدة تعني توفرها المباشر للارتباط بالحجز |
| **11** | `TASK_SALE_NEGOTIATE_CONCESSIONS` | **`CONCESSION_AGREED`** | `AGREED`, `ACCEPTED` | مصطلح دقيق للتسوية السعرية والتنازلات التعاقدية |
| **12** | `TASK_RENT_PREPARE_TENANCY` | **`AGREEMENT_EXECUTED`** | `EXECUTED`, `APPROVED`, `COMPLETED` | العقد الإيجاري إما يبرم ويُنفذ في شبكة إيجار أو يُرفض |
| **13** | `TASK_RENT_PREPARE_TENANCY` | **`TERMS_REJECTED`** | `REJECTED` | تمييز سبب الرفض بأنه "خلاف على بنود العقد الإيجاري" |
| **14** | `TASK_INVEST_INSPECTION_REPORT` | **`RECOMMENDED`** | `COMPLETED` | توصية الفحص الفني هي المعيار لانتقال الملف للتدقيق المالي |
| **15** | `TASK_INVEST_INSPECTION_REPORT` | **`NOT_RECOMMENDED`** | `REJECTED` | تقرير الفحص يوصي بالقبول أو الصرف الفني وليس رفضاً تعاقدياً |
| **16** | `TASK_INVEST_VALIDATE_FINANCIALS` | **`VALIDATED`** | `APPROVED` | المصطلح المالي الأدق للتحقق المحاسبي من صحة التدفقات النقدية |
| **17** | `TASK_INVEST_PREPARE_ACQUISITION_OFFER`| **`OFFER_ACCEPTED`** | `ACCEPTED`, `WON` | توحيد مصطلح قبول عرض الاستحواذ وإلغاء الألفاظ العامة |
| **18** | `TASK_INVEST_PREPARE_ACQUISITION_OFFER`| **`OFFER_REJECTED`** | `REJECTED` | تمييز رفض العرض الاستثماري عن رفض المعاينة أو الفحص |
| **19** | `TASK_INVEST_COMPARE_RETURNS` | **`PROCEED_TO_OFFER`** | `FAST_TRACK_OFFER` | مصطلح مهني للانتقال المباشر لتقديم العرض دون الحاجة لفحص إضافي |
| **20** | `TASK_INVEST_PORTFOLIO_REVIEW` | **`HOLD`** | `MONITOR_AGAIN` | إستراتيجية الاحتفاظ بالأصل (Hold Strategy) هي المصطلح الاستثماري القياسي |
| **21** | `TASK_INVEST_PORTFOLIO_REVIEW` | **`EXIT`** | `LIQUIDATE` | التخارج الاستثماري الاستراتيجي (Strategic Exit) يشمل البيع أو التسييل |
| **22** | `TASK_LEAD_QUALIFY` | **`QUALIFIED`** | `CONVERTED`, `QUALIFIED_SALE` | إزالة التكرار؛ فمهمة التأهيل تنتج عميلاً مؤهلاً للشراء أو الإيجار أو الاستثمار |
| **23** | `TASK_LEAD_QUALIFY` | **`DISQUALIFIED`** | `LOST` | فقدان الطلب في مرحلة التأهيل يعني استبعاده لعدم الملاءمة أو عدم الجدية |
| **24** | `TASK_VIEWING_REPORT` | **`INTERESTED`** | `OFFER_REQUESTED` | دمج الرغبة في التقدم بعرض مالي مباشرة تحت مظلة الاهتمام بالوحدة |

---

## 5. تدقيق الحالات الفارغة والنهائية (`next_template_id IS NULL` — 29 نتيجة)

أظهر الفحص الدقيق والميداني وجود **29 نتيجة معتمدة** تنتهي بالقيمة `next_template_id = null`. كافة هذه الحالات هي **نقاط إغلاق نظامية (Terminal Nodes)** في آلة الحالات المنتهية (Finite State Machine)، وتمثل إجراءات إغلاق نهائية معتمدة إما للاستبعاد، الاعتذار، أو التخارج:

```mermaid
graph TD
    NullOutcomes["النتائج النهائية بدون خطوة تالية (29 نتيجة)<br>Terminal States"] --> C1["1. حالات الاستبعاد وعدم صحة الاتصال (8)<br>DISQUALIFIED, INVALID_CONTACT, UNREACHABLE"]
    NullOutcomes --> C2["2. حالات صرف النظر واعتذار العميل (9)<br>NOT_INTERESTED"]
    NullOutcomes --> C3["3. حالات إلغاء المواعيد والمعاينات (4)<br>CANCELLED"]
    NullOutcomes --> C4["4. نفاد المخزون المؤقت أو تعديل الشروط (5)<br>NONE_FOUND, REVISE_CRITERIA, NO_SUITABLE_UNITS"]
    NullOutcomes --> C5["5. فك الحجز وإلغاء المعاملة (2)<br>RELEASED, CANCELLED"]
    NullOutcomes --> C6["6. التخارج الاستثماري الاستراتيجي (1)<br>EXIT"]
```

### التفصيل الشامل للحالات الـ 29:

1. **الاستبعاد وعدم الأهلية والبيانات الخاطئة (8 نتائج):**
   * `TASK_LEAD_FIRST_CONTACT` ➔ `INVALID_CONTACT`: رقم خاطئ أو تعذر التواصل نهائياً.
   * `TASK_LEAD_FIRST_CONTACT` ➔ `DISQUALIFIED`: استبعاد الطلب لعدم الأهلية أو الملاءمة.
   * `TASK_SALES_LEAD_CONTACT_QUALIFY` ➔ `INVALID_CONTACT`: بيانات اتصال غير صالحة لمسار البيع.
   * `TASK_RENT_LEAD_CONTACT_QUALIFY` ➔ `INVALID_CONTACT`: بيانات اتصال غير صالحة لمسار الإيجار.
   * `TASK_INVEST_LEAD_CONTACT_QUALIFY` ➔ `INVALID_CONTACT`: بيانات اتصال غير صالحة لمسار الاستثمار.
   * `TASK_LEAD_FOLLOWUP` ➔ `UNREACHABLE`: استبعاد بعد استنفاد محاولات الاتصال المجدولة.
   * `TASK_LEAD_FOLLOWUP` ➔ `DISQUALIFIED`: استبعاد الطلب لعدم توفر متطلبات الشراء.
   * `TASK_LEAD_QUALIFY` ➔ `DISQUALIFIED`: استبعاد لعدم القدرة المالية أو الانسحاب.

2. **صرف النظر واعتذار العميل (9 نتائج):**
   * `TASK_SALES_LEAD_CONTACT_QUALIFY` ➔ `NOT_INTERESTED`: رغبة العميل في إغلاق الطلب وصرف النظر.
   * `TASK_RENT_LEAD_CONTACT_QUALIFY` ➔ `NOT_INTERESTED`: صرف المستأجر النظر عن الاستئجار.
   * `TASK_INVEST_LEAD_CONTACT_QUALIFY` ➔ `NOT_INTERESTED`: اعتذار المستثمر عن الفرص المعروضة.
   * `TASK_LEAD_FOLLOWUP_QUALIFY` ➔ `NOT_INTERESTED`: اعتذار العميل أثناء محاولة المتابعة.
   * `TASK_INVEST_FOLLOWUP_QUALIFY` ➔ `NOT_INTERESTED`: اعتذار المستثمر أثناء المتابعة وإغلاق الملف.
   * `TASK_LEAD_FIRST_CONTACT` ➔ `NOT_INTERESTED`: عدم رغبة العميل بالشراء.
   * `TASK_LEAD_FOLLOWUP` ➔ `NOT_INTERESTED`: تأكيد عدم الاهتمام وإغلاق المعاملة.
   * `TASK_LEAD_QUALIFY` ➔ `NOT_INTERESTED`: أرشفة الطلب لعدم الرغبة بالخيارات المتاحة.
   * `TASK_VIEWING_REPORT` ➔ `NOT_INTERESTED`: لم تعجب الوحدة العميل بعد المعاينة الميدانية.

3. **إلغاء المواعيد والمعاينات (4 نتائج):**
   * `TASK_VIEWING_SCHEDULE` ➔ `CANCELLED`: إلغاء موعد المعاينة من طرف العميل.
   * `TASK_VIEWING_RESCHEDULE` ➔ `CANCELLED`: إلغاء المعاينة البديلة نهائياً.
   * `TASK_VIEWING_REPORT` ➔ `CANCELLED`: توثيق اعتذار العميل وإلغاء الزيارة.
   * `TASK_INVEST_SCHEDULE_INSPECTION` ➔ `CANCELLED`: إلغاء فحص العقار الاستثماري.

4. **نفاد المخزون المؤقت وتعديل شروط البحث (5 نتائج):**
   * `TASK_MATCH_PROPERTIES` ➔ `NONE_FOUND`: لا توجد وحدات مطابقة حالياً (حفظ في قائمة الانتظار للمطابقة التلقائية لمساري البيع والإيجار).
   * `TASK_MATCH_PROPERTIES` ➔ `REVISE_CRITERIA`: إعادة فتح معايير وميزانية البحث مع العميل.
   * `TASK_OPPORTUNITY_MATCH_PROPERTIES` ➔ `NONE_FOUND`: انتظار إدخال مخزون جديد يطابق الرغبات.
   * `TASK_OPPORTUNITY_MATCH_PROPERTIES` ➔ `REVISE_CRITERIA`: تعديل وتوسيع النطاق الجغرافي أو المالي.
   * `TASK_INVEST_COMPARE_RETURNS` ➔ `NO_SUITABLE_UNITS`: لا توجد أصول تحقق معدل العائد المطلوب (Hurdle Rate).

5. **فك الحجز وإلغاء المعاملة (2 نتيجة):**
   * `TASK_RESERVATION_EXPIRY_REVIEW` ➔ `RELEASED`: فك الحجز وإتاحة الوحدة للبيع العام بعد انتهاء المهلة.
   * `TASK_RESERVATION_EXPIRY_REVIEW` ➔ `CANCELLED`: إنهاء المعاملة وأرشفة سجل الحجز.

6. **التخارج الاستثماري الاستراتيجي (1 نتيجة):**
   * `TASK_INVEST_PORTFOLIO_REVIEW` ➔ `EXIT`: تحقيق الأفق الزمني المستهدف وتوصية ببيع الأصل لتحقيق الأرباح الرأسمالية (Capital Gains).

---

## 6. مصفوفة الحقول الإلزامية (`requires_fields` — 30 نتيجة) وتأثيرها على جداول النظام

تشترط **30 نتيجة** إدخال حقول بيانات هيكلية قبل اكتمال المهمة لضمان سلامة العمليات التجارية والمالية ومنع الانتقال بين المراحل بدون توثيق حقيقي:

| نوع الحقل الإلزامي (`requires_fields`) | المهام والنتائج المرتبطة (30 نتيجة) | الجداول المتأثرة في قاعدة البيانات | الحقول والأعمدة المحدثة أو المدرجة | الأثر التشغيلي والتحقق الآلي |
| :--- | :--- | :--- | :--- | :--- |
| **`assign`** *(3 نتائج)* | • `TASK_LEAD_ASSIGN`:<br>— `SALES`<br>— `RENT`<br>— `INVESTMENT` | 1. `leads`<br>2. `tasks` | • `leads.assigned_user_id`<br>• `leads.branch_id`<br>• `leads.inquiry_type`<br>• `leads.status = 'ROUTED'`<br>• `tasks.assigned_user_id` | • نقل ملكية الطلب إلى الوسيط المختص.<br>• توجيه المسار للمسار البيعي أو الإيجاري أو الاستثماري.<br>• بدء احتساب مهلة الاتصال الأولي (SLA: 30 دقيقة للمسار السريع). |
| **`qual`** *(8 نتائج)* | • `TASK_SALES_LEAD_CONTACT_QUALIFY` ➔ `CONTACTED_QUALIFIED`<br>• `TASK_RENT_LEAD_CONTACT_QUALIFY` ➔ `CONTACTED_QUALIFIED`<br>• `TASK_INVEST_LEAD_CONTACT_QUALIFY` ➔ `CONTACTED_QUALIFIED`<br>• `TASK_LEAD_FOLLOWUP_QUALIFY` ➔ `CONTACTED_QUALIFIED`<br>• `TASK_INVEST_FOLLOWUP_QUALIFY` ➔ `CONTACTED_QUALIFIED`<br>• `TASK_LEAD_QUALIFY`:<br>— `QUALIFIED`<br>— `QUALIFIED_RENT`<br>— `QUALIFIED_INVESTMENT` | 1. `leads`<br>2. `opportunities` (توليد تلقائي) | • `leads.inquiry_type`<br>• `leads.priority`<br>• `leads.preferred_city_id`<br>• `leads.preferred_property_type_id`<br>• `leads.budget_min`<br>• `leads.budget_max`<br>• `leads.bedrooms_min`<br>• `leads.area_min_sqm`<br>• `leads.status = 'QUALIFIED'`<br>• `leads.first_contact_at = NOW()`<br>• `opportunities.opportunity_id`<br>• `opportunities.stage = 'QUALIFICATION'` | • حفظ اختيارات وبيانات العميل التأهيلية على الطلب مباشرة (`leads.*`) عبر واجهة تعديل متكاملة.<br>• تثبيت موعد الاتصال الأول الفعلي بدقة (قفل مؤشر Speed-to-Lead).<br>• إنشاء صفقة جديدة مرتبطة بالعميل والطلب تلقائياً ونقل تفضيلات الميزانية والموقع والنوع. |
| **`match`** *(2 نتيجة)* | • `TASK_MATCH_PROPERTIES` ➔ `MATCHED`<br>• `TASK_OPPORTUNITY_MATCH_PROPERTIES` ➔ `MATCHED` | 1. `opportunity_units`<br>2. `opportunities` | • `opportunity_units.opportunity_id`<br>• `opportunity_units.unit_id`<br>• `opportunity_units.match_score`<br>• `opportunity_units.is_primary`<br>• `opportunities.stage = 'VIEWING'` | • ربط قائمة الوحدات العقارية المرشحة بالصفقة.<br>• ترقية مرحلة الصفقة في مسار البيع إلى مرحلة المعاينات (`VIEWING`). |
| **`viewing_schedule`** *(3 نتائج)* | • `TASK_VIEWING_SCHEDULE` ➔ `SCHEDULED`<br>• `TASK_VIEWING_RESCHEDULE` ➔ `SCHEDULED`<br>• `TASK_INVEST_SCHEDULE_INSPECTION` ➔ `SCHEDULED` | 1. `viewings`<br>2. `tasks` | • `viewings.viewing_id`<br>• `viewings.unit_id`<br>• `viewings.scheduled_start`<br>• `viewings.scheduled_end`<br>• `viewings.agent_user_id`<br>• `viewings.status = 'SCHEDULED'`<br>• `tasks.due_at = scheduled_end + 2h` | • حجز موعد المعاينة على أجندة الوسيط ومنع التضارب الزمني.<br>• ربط استحقاق مهمة رفع التقرير (`TASK_VIEWING_REPORT`) بانتهاء المعاينة مع مهلة ساعتين SLA. |
| **`offer`** *(1 نتيجة)* | • `TASK_VIEWING_REPORT` ➔ `INTERESTED` | 1. `offers`<br>2. `opportunity_units`<br>3. `opportunities` | • `offers.offer_id`<br>• `offers.offer_amount`<br>• `offers.deposit_amount`<br>• `offers.status = 'DRAFT'`<br>• `opportunity_units.offered_price`<br>• `opportunities.stage = 'NEGOTIATION'` | • إنشاء مسودة العرض المالي الأولي.<br>• ترقية مرحلة الصفقة إلى التفاوض (`NEGOTIATION`).<br>• تحديث القيمة المتوقعة للصفقة بناءً على قيمة السوم المقدم. |
| **`offer_concessions`** *(1 نتيجة)* | • `TASK_OFFER_SUBMIT` ➔ `REQUIRES_APPROVAL` | 1. `offers`<br>2. `tasks` | • `offers.concession_notes`<br>• `offers.discount_percent`<br>• `offers.requires_manager_approval = TRUE`<br>• `tasks.escalated_to_user_id` | • إلزام الوسيط بإدخال نسبة وتبرير الخصم السعري والشروط الاستثنائية عندما يتجاوز الخصم 5%.<br>• تصعيد العرض تلقائياً لمراجعة واعتماد مدير مبيعات الفرع (`TASK_OFFER_MANAGER_APPROVAL`). |
| **`tenancy_terms`** *(1 نتيجة)* | • `TASK_RENT_PREPARE_TENANCY` ➔ `AGREEMENT_EXECUTED` | 1. `tenancies`<br>2. `rent_collections` | • `tenancies.ejar_contract_number`<br>• `tenancies.start_date`, `end_date`<br>• `tenancies.annual_rent`, `deposit_amount`<br>• `tenancies.payment_frequency`<br>• `tenancies.installments_count`<br>• `rent_collections.*` (توليد آلي) | • إلزام وسيط الإيجارات بإدخال رقم عقد إيجار الإلكتروني، تواريخ السريان، تكرار السداد، وقيمة الضمان.<br>• توليد جدول أقساط الإيجار الدورية تلقائياً في `rent_collections`.<br>• توليد مهمة متابعة التحصيل للمحاسب (`TASK_RENT_COLLECTION_MONITORING`). |
| **`callback`** *(11 نتيجة)* | • `TASK_SALES_LEAD_CONTACT_QUALIFY` ➔ `CALLBACK_REQUESTED` & `UNREACHABLE`<br>• `TASK_RENT_LEAD_CONTACT_QUALIFY` ➔ `CALLBACK_REQUESTED` & `UNREACHABLE`<br>• `TASK_INVEST_LEAD_CONTACT_QUALIFY` ➔ `CALLBACK_REQUESTED` & `UNREACHABLE`<br>• `TASK_LEAD_FOLLOWUP_QUALIFY` ➔ `CALLBACK_REQUESTED` & `UNREACHABLE`<br>• `TASK_INVEST_FOLLOWUP_QUALIFY` ➔ `CALLBACK_REQUESTED` & `UNREACHABLE`<br>• `TASK_LEAD_FIRST_CONTACT` ➔ `CALLBACK_REQUESTED` | 1. `tasks`<br>2. `activities` | • `tasks.task_id`<br>• `tasks.template_id = 'TASK_LEAD_FOLLOWUP_QUALIFY'` أو `'TASK_INVEST_FOLLOWUP_QUALIFY'`<br>• `tasks.due_at = callback_time`<br>• `tasks.priority = 'HIGH'`<br>• `activities.scheduled_at = callback_time` | • جدولة موعد اتصال جديد بناء على رغبة العميل.<br>• إدراج المهمة تلقائياً في أجندة التذكير اليومية للوسيط.<br>• إتاحة دورة إعادة محاولة الاتصال حتى 3 محاولات نظامية. |

---

## 7. معايير الهيئة العامة للعقار (فال) وتكامل الأنظمة العقارية السعودية

تمت مواءمة كافة قوالب ومخرجات سير العمل مع اللوائح والأنظمة الصادرة عن الهيئة العامة للعقار (REGA) والجهات الحكومية ذات العلاقة في المملكة العربية السعودية:

1. **امتثال رخصة فال للوساطة والتسويق العقاري:**
   * حظر إنشاء صفقات أو تقديم عروض مالية دون وجود رقم تفويض أو عقد وساطة معتمد.
   * تحديد الحد الأقصى لعمولة الوساطة بـ **2.5%** وضبط ذلك في مهمة `TASK_COLLECT_SAUDI_FEES` و `TASK_COMMISSION_SETTLEMENT`.
   * إلزامية الإفصاح عن عيوب العقار وفق نموذج فال المعتمد عبر مهمة `TASK_SALE_DEFECTS_DISCLOSURE`.

2. **شبكة إيجار الوطنية (Ejar Platform Integration):**
   * إبرام وتوثيق العقود الإيجارية السكنية والتجارية بصيغة العقد الموحد المعتمد وتوثيق شروط السداد عبر `TASK_RENT_PREPARE_TENANCY`.
   * تسجيل سند القبض ومتابعة إيداع الضمان في الحساب البنكي المعتمد عبر `TASK_RENT_SECURITY_DEPOSIT_RECEIPT`.
   * ربط السداد الدوري ومتابعة الدفعات عبر مهمة `TASK_RENT_COLLECTION_MONITORING`.

3. **الهيئة السعودية للمقيّمين المعتمدين (تقييم - Taqeem):**
   * ربط قرارات الاستحواذ العقاري المؤسسي بتقرير تقييم رسمي معتمد ومحدث من عضو تقييم مرخص عبر مهمة `TASK_INVEST_TAQEEM_VALUATION`.
   * التحقق من سلامة فرضيات التدفقات النقدية ومعدلات الرسملة (Cap Rate) وصافي الدخل التشغيلي (NOI).

4. **البورصة العقارية والتدقيق القانوني:**
   * فحص الصكوك الإلكترونية وتحديثات الملكية وخلو العقار من الرهون أو النزاعات القضائية عبر `TASK_SALE_TITLE_DEED_VERIFICATION` و `TASK_INVEST_LEGAL_TITLE_AUDIT`.
   * احتساب ضريبة التصرفات العقارية (5% RETT) والإعفاءات الخاصة بالمسكن الأول حتى 1,000,000 ريال عبر `TASK_INVEST_TAX_ZAKAT_ADVISORY`.

5. **الامتثال الإداري وتراخيص المنشأة (Company Compliance):**
   * متابعة سريان وتجديد السجل التجاري، ورخصة فال، ورخصة البلدية، وتراخيص الدفاع المدني دورياً عبر المهمة الإدارية `TASK_COMPANY_LICENSE_RENEWAL`.

---

## 8. الخطة التنفيذية ومصفوفة التحقق الآلي (Implementation & Automated Verification)

| المرحلة | نطاق العمل الفني | الحالة المعمارية | أدوات التحقق والاختبار |
| :---: | :--- | :---: | :--- |
| **المرحلة 1** | **تطهير التكرارات وتوحيد المفاتيح المعيارية** | مكتملة بنجاح 100% | تطهير 24 مرادفاً متكرراً من جدول `workflow_templates` وتثبيت قاموس `WorkflowEngine.CANONICAL_OUTCOME_ALIASES` |
| **المرحلة 2** | **إثراء البيانات الوصفية (Metadata Enrichment)** | مكتملة بنجاح 100% | تزويد كافة النتائج الـ 120 بنصوص عربية وإنجليزية رصينة، وأيقونات دلالية، وشارات ملونة متناسقة (`style`) |
| **المرحلة 3** | **تحديث مسار المبيعات السريع (Streamlined Pipeline)** | مكتملة بنجاح 100% | دمج الاتصال والتأهيل بمهام `TASK_SALES_LEAD_CONTACT_QUALIFY` و `TASK_MATCH_PROPERTIES` و `TASK_LEAD_FOLLOWUP_QUALIFY` وتحديث التوجيه في `TASK_LEAD_ASSIGN` |
| **المرحلة 4** | **تحديث واجهات المستخدم (UI Polish)** | مكتملة بنجاح 100% | تحديث شاشات إنجاز المهام في `tasks.html` و `index.html` بتصميم بطاقات تفاعلية أنيقة وتحديد أزرار الخيار ومؤشرات الخطوة اللاحقة |
| **المرحلة 5** | **الاختبارات الآلية والتحقق الصارم** | مكتملة بنجاح 100% | اجتياز **288 / 288 اختباراً آلياً بنسبة 100%** عبر 42 ملف اختبار `pytest tests/` بزمن قياسي (16.75 ثانية) دون أي خطأ أو تعارض |

---
*تاريخ آخر تحديث ومطابقة ميدانية: 16 نوفمبر 2026 — تم التوليد والمطابقة آلياً بالاستناد إلى قاعدة البيانات التشغيلية ومستودع الكود البرمجي.*