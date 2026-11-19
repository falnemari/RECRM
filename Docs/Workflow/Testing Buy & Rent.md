# Testing Buy & Rent

-  lead-1793471076  
  Buy
  
    - task-20283 	  
      **TASK_LEAD_ASSIGN**  
      *الطلب — توجيه وتعيين وسيط*
      
        - **"SALES":**
          
            - **"next_template_id": "TASK_SALES_LEAD_CONTACT_QUALIFY",**
              
            - "label_ar": "👤 تعيين وسيط البيع",
              
            - "label_en": "👤 Agent Assigned",
              
            - "description_ar": "إتمام التعيين وتوليد مهمة الاتصال الأولي والتأهيل للوسيط بمهلة SLA قدرها 30 دقيقة",
              
            - "description_en": "Complete assignment and spawn 30-min first contact & qualification SLA task",
              
            - "style": "success",
              
            - "requires_fields": "assign"
              
                - SALES
                  
                    - 👤 توجيه وتعيين وسيط مبيعات للطلب  
                      Sales Assignment
                      
                        - **`assign`** *(3 نتائج)*
                          
                            - 1. `leads`  
                              2. `tasks`
                              
                            - • `leads.assigned_user_id`  
                              • `leads.branch_id`  
                              • `leads.inquiry_type`  
                              • `leads.status = 'ROUTED'`  
                              • `tasks.assigned_user_id`
                              
                                - Ibrahim Alnemari  
                                  User-43
                                  
                                - الأدوار المسندة  
                                  Assigned Sales Agent
                                  
                            - • نقل ملكية الطلب إلى الوسيط المختص.  
                              • توجيه المسار للمسار البيعي أو الإيجاري أو الاستثماري.  
                              • بدء احتساب مهلة الاتصال الأولي (SLA: 30 دقيقة للمسار السريع).
                              
        - "RENT":
          
            - "next_template_id": "TASK_RENT_LEAD_CONTACT_QUALIFY",
              
            - "label_ar": "🔑 تعيين وسيط تأجير معتمد",
              
            - "label_en": "🔑 Assign to Rental Agent",
              
            - "description_ar": "إتمام التعيين وتوليد مهمة الاتصال الأولي واستكمال التأهيل لمسؤول الإيجار بمهلة 30 دقيقة",
              
            - "description_en": "Complete assignment and spawn first contact & qualification SLA task for leasing agent",
              
            - "style": "info",
              
            - "requires_fields": "assign"
              
        - "INVESTMENT":
          
            - "next_template_id": "TASK_INVEST_LEAD_CONTACT_QUALIFY",
              
            - "label_ar": "💼 تعيين مستشار استثمار عقاري",
              
            - "label_en": "💼 Assign to Investment Advisor",
              
            - "description_ar": "إتمام التعيين وتوليد مهمة الاتصال الأولي واستكمال التأهيل لمستشار الاستثمار بمهلة 30 دقيقة",
              
            - "description_en": "Complete assignment and spawn first contact & qualification SLA task for investment advisor",
              
            - "style": "primary",
              
            - "requires_fields": "assign"
              
    - task-20286 	  
      **TASK_SALES_LEAD_CONTACT_QUALIFY**  
      *طلب الشراء — الاتصال الأولي واستكمال التأهيل*
      
        - **"CONTACTED_QUALIFIED":**
          
            - **"next_template_id": "TASK_MATCH_PROPERTIES",**
              
            - "label_ar": "📞 تم الاتصال واستكمال التأهيل بنجاح",
              
            - "label_en": "📞 Successfully Connected & Qualified",
              
            - "description_ar": "تم التواصل مع العميل واستيفاء كافة معايير التأهيل والميزانية وترقية الطلب لصفقة بيع نشطة",
              
            - "description_en": "Successfully connected with client, gathered qualification criteria, and promoted to active sale opportunity",
              
            - "style": "success",
              
            - "requires_fields": "qual",
              
                - **`qual`** *(5 نتائج)*
                  
                    - 1. `leads`   
                      2. `opportunities` (توليد تلقائي)
                      
                    - • `leads.budget_min`   
                      • `leads.budget_max`   
                      • `leads.preferred_city_id`   
                      • `leads.preferred_property_type_id`   
                      • `leads.status = 'QUALIFIED'`   
                      • `leads.first_contact_at = NOW()`   
                      • `opportunities.opportunity_id`   
                      • `opportunities.stage = 'QUALIFICATION'`
                      
                        - استيفاء معايير تأهيل الطلب والترقية لفرصة بيعية:
                          
                            - تم استفاء معايير التأهيل بنجاح وترقية الطلب لفرصة بيعية نشطة.
                              
                    - • تثبيت موعد الاتصال الأول الفعلي بدقة (قفل مؤشر Speed-to-Lead).   
                      • إنشاء صفقة جديدة مرتبطة بالعميل والطلب تلقائياً.   
                      • تسجيل النطاق المالي وقدرة التمويل البنكي.
                      
            - "sort_order": 1
              
        - "CALLBACK_REQUESTED":
          
            - **"next_template_id": "TASK_LEAD_FOLLOWUP_QUALIFY",**
              
            - "label_ar": "⏰ طلب معاودة الاتصال",
              
            - "label_en": "⏰ Callback Requested",
              
            - "description_ar": "تحديد موعد وتوقيت لإعادة الاتصال بالعميل واستكمال التأهيل",
              
            - "description_en": "Specify date and time to follow up and qualify client",
              
            - "style": "info",
              
            - "requires_fields": "callback",
              
                - **`callback`** *(7 نتائج)*
                  
                    - 1. `tasks`   
                      2. `activities`
                      
                    - • `tasks.task_id`   
                      • `tasks.template_id = 'TASK_LEAD_FOLLOWUP_QUALIFY'`   
                      • `tasks.due_at = callback_time`   
                      • `tasks.priority = 'HIGH'`   
                      • `activities.scheduled_at = callback_time`
                      
                        -  موعد معاودة الاتصال المطلوب *
                          
                    - • جدولة موعد اتصال جديد بناء على رغبة العميل.   
                      • إدراج المهمة تلقائياً في أجندة التذكير اليومية للوسيط.   
                      • إتاحة دورة إعادة محاولة الاتصال حتى 3 محاولات نظامية.
                      
            - "sort_order": 2
              
        - "UNREACHABLE":
          
            - **"next_template_id": "TASK_LEAD_FOLLOWUP_QUALIFY",**
              
            - "label_ar": "📵 تعذر الوصول / لا يوجد رد",
              
            - "label_en": "📵 Unreachable / No Answer",
              
            - "description_ar": "تسجيل محاولة اتصال أولية وتوليد مهمة متابعة وتأهيل (بحد أقصى 3 محاولات)",
              
            - "description_en": "Record first contact attempt and schedule follow-up qualification (up to 3 attempts max)",
              
            - "style": "info",
              
            - "requires_fields": "callback",
              
                - **`callback`** *(7 نتائج)*
                  
                    - 1. `tasks`   
                      2. `activities`
                      
                    - • `tasks.task_id`   
                      • `tasks.template_id = 'TASK_LEAD_FOLLOWUP_QUALIFY'`   
                      • `tasks.due_at = callback_time`   
                      • `tasks.priority = 'HIGH'`   
                      • `activities.scheduled_at = callback_time`
                      
                        -  موعد معاودة الاتصال المطلوب *
                          
                    - • جدولة موعد اتصال جديد بناء على رغبة العميل.   
                      • إدراج المهمة تلقائياً في أجندة التذكير اليومية للوسيط.   
                      • إتاحة دورة إعادة محاولة الاتصال حتى 3 محاولات نظامية.
                      
            - "sort_order": 3
              
        - "NOT_INTERESTED":
          
            - "next_template_id": null,
              
            - "label_ar": "🚫 غير مهتم",
              
            - "label_en": "🚫 Not Interested",
              
            - "description_ar": "إغلاق الطلب واستبعاده بناء على رغبة العميل",
              
            - "description_en": "Disqualify and close lead per client request",
              
            - "style": "danger",
              
            - "requires_fields": null,
              
            - "sort_order": 4
              
        - "INVALID_CONTACT":
          
            - "next_template_id": null,
              
            - "label_ar": "📵 رقم خاطئ / بيانات غير صالحة",
              
            - "label_en": "📵 Invalid Number / Data",
              
            - "description_ar": "استبعاد الطلب لعدم صحة بيانات الاتصال نهائياً",
              
            - "description_en": "Disqualify lead permanently due to invalid contact details",
              
            - "style": "danger",
              
            - "requires_fields": null,
              
            - "sort_order": 5
              
    - task-20300 	  
      **TASK_MATCH_PROPERTIES**  
      الفرصة — مطابقة وترشيح العقارات 
      
        - **"MATCHED":**
          
            - "next_template_id": "TASK_VIEWING_SCHEDULE",
              
            - "label_ar": "🏢 ترشيح الوحدات بنجاح",
              
            - "label_en": "🏢 Properties Matched & Presented",
              
            - "description_ar": "توثيق إرسال مقترحات العقارات وتوليد مهمة جدولة المعاينة الميدانية",
              
            - "description_en": "Record sent property recommendations and spawn site visit scheduling task",
              
            - "style": "success",
              
            - "requires_fields": "match"
              
                - **`match`**
                  
                    - 1. **`opportunity_units`** (إدراج)  
                      2. **`lead_units`** (إدراج/تحديث)  
                      3. **`opportunities`** (تحديث المرحلة)
                      
                    - • `opportunity_units.opportunity_id`  
                      • `opportunity_units.unit_id`  
                      • `opportunity_units.is_primary`  
                      • `opportunities.stage = 'VIEWING'`
                      
                        - الوحدات المخصصة والمرتبطة بالصفقة حالياً (المقترح إرسالها):  
                                                      <u>تعديل الوحدات ↗</u>  
                                                  
                          
                        - 🏢 #Unit-5-57-1unit-6★ مخصصة بالصفقة★ رئيسية📍 مكة المكرمة(أرض)**🏠 سعر البيع: 450,000 SAR**👤 Shahad Alnemari
                          
                    - • ربط الوحدات العقارية المرشحة بالصفقة.  
                      • تحديد الوحدة الرئيسية المفضلة.  
                      • ترقية مرحلة الصفقة إلى المعاينة (`VIEWING`).
                      
        - "REVISE_CRITERIA":
          
            - "next_template_id": "TASK_LEAD_FOLLOWUP_QUALIFY",
              
            - "label_ar": "🔄 تعديل الشروط والمتابعة مع العميل",
              
            - "label_en": "🔄 Revise Criteria & Follow-up",
              
            - "description_ar": "تحديث متطلبات البحث وتوليد مهمة متابعة وتأهيل لاستيفاء الشروط الجديدة مع العميل",
              
            - "description_en": "Update search criteria and spawn follow-up & qualification task with client",
              
            - "style": "info",
              
            - "requires_fields": null,
              
            - "sort_order": 2
              
        - "NONE_FOUND":
          
            - "next_template_id": null,
              
            - "label_ar": "🔍 لا توجد وحدات مطابقة بالمخزون",
              
            - "label_en": "🔍 No Units Found in Inventory",
              
            - "description_ar": "وضع الطلب في الانتظار للمطابقة التلقائية مع المخزون الجديد",
              
            - "description_en": "Place deal on waitlist for auto-matching with new listings",
              
            - "style": "warning",
              
            - "requires_fields": null
              
    - task-20302 	  
      **TASK_VIEWING_SCHEDULE**  
      المعاينة — جدولة الزيارة الميدانية 
      
        - **"SCHEDULED":**
          
            - "next_template_id": "TASK_VIEWING_REPORT",
              
            - "label_ar": "👁️ تم الاتفاق وتأكيد موعد المعاينة الميدانية",
              
            - "label_en": "👁️ Site Visit Scheduled & Confirmed",
              
            - "description_ar": "تسجيل موعد المعاينة، وتوليد مهمة تقرير المعاينة وترقية الصفقة لـ (VIEWING)",
              
            - "description_en": "Book site visit, advance deal to VIEWING, and generate viewing report task",
              
            - "style": "success",
              
            - "requires_fields": "viewing_schedule"
              
                - **`viewing_schedule`**
                  
                    - 1. **`viewings`** (إدراج أو تحديث)  
                      2. **`tasks`** (تحديث موعد المهمة اللاحقة)
                      
                    - • `viewings.viewing_id`  
                      • `viewings.unit_id`  
                      • `viewings.opportunity_id`  
                      • `viewings.lead_id`  
                      • `viewings.customer_id`  
                      • `viewings.agent_user_id`  
                      • `viewings.scheduled_start`  
                      • `viewings.scheduled_end`  
                      • `viewings.status = 'SCHEDULED'`  
                      • `viewings.notes`
                      
                        - جدولة وتأكيد موعد المعاينة الميدانية:  
                                              
                          
                        -   
                                                  الوحدة العقارية المعاينة *  
                                                    
                                              
                          
                        -   
                                                      تاريخ ووقت المعاينة *  
                                                        
                                                  
                          
                        -   
                                                      المدة المتوقعة  
                                                        
                                                            
                                                            
                                                            
                                                            
                                                        
                                                  
                          
                        -   
                                                  موقع اللقاء وترتيبات المفاتيح
                          
                    - • تثبيت موعد الزيارة الميدانية في أجندة الوسيط والعميل.  
                      • منع تضارب المواعيد لنفس الوحدة أو الوسيط.  
                      • ربط المهمة المنبثقة (`TASK_VIEWING_REPORT`) بساعة انتهاء الموعد مع منح مهلة SLA ساعتين لرفع التقرير.
                      
        - "RESCHEDULED":
          
            - "next_template_id": "TASK_VIEWING_RESCHEDULE",
              
            - "label_ar": "⏳ تعذر التنسيق / إعادة الجدولة",
              
            - "label_en": "⏳ Reschedule Needed",
              
            - "description_ar": "جدولة موعد متابعة لاحق للتنسيق مع العميل والمالك",
              
            - "description_en": "Schedule follow-up date to coordinate with buyer and owner",
              
            - "style": "warning",
              
            - "requires_fields": null
              
        - "CANCELLED":
          
            - "next_template_id": null,
              
            - "label_ar": "🚫 إلغاء المعاينة من طرف العميل",
              
            - "label_en": "🚫 Viewing Cancelled by Client",
              
            - "description_ar": "إلغاء المعاينة وتوثيق أسباب الاعتذار",
              
            - "description_en": "Cancel site visit and record reason",
              
            - "style": "danger",
              
            - "requires_fields": null
              
    - task-20306 	  
      **TASK_VIEWING_REPORT**  
      المعاينة — رفع تقرير وتقييم الزيارة 
      
        - **"INTERESTED":**
          
            - "next_template_id": "TASK_OFFER_SUBMIT",
              
            - "label_ar": "⭐ العميل مهتم ويرغب بتقديم عرض مالي",
              
            - "label_en": "⭐ Interested — Ready to Submit Offer",
              
            - "description_ar": "ترقية الصفقة لمرحلة التفاوض (NEGOTIATION) وتوليد مهمة تقديم العرض المالي بمهلة 12 ساعة وتثبيت قيمة السوم",
              
            - "description_en": "Promote deal to NEGOTIATION and generate 12-hour offer submission task and lock offer amount",
              
            - "style": "success",
              
            - "requires_fields": "offer"
              
                - **`offer`**
                  
                    - 1. **`offers`** (إدراج جديد)  
                      2. **`opportunity_units`** (تحديث)  
                      3. **`opportunities`** (ترقية المرحلة)
                      
                    - • `offers.offer_id`  
                      • `offers.opportunity_id`  
                      • `offers.unit_id`  
                      • `offers.offer_amount`  
                      • `offers.status = 'DRAFT'`  
                      • `opportunity_units.offered_price`  
                      • `opportunities.stage = 'NEGOTIATION'`  
                      • `opportunities.expected_value`
                      
                        -  بيانات العرض المالي المقترح من العميل (اختياري):
                          
                        - مبلغ العرض المقترح (SAR)
                          
                        - 🏢 **الوحدة العقارية المعاينة:** #Unit-5-57-1 — **السعر المعلن:** 450,000 ريال (الحد الأعلى للعرض المقترح)
                          
                    - • إنشاء سجل عرض مالي رسمي.  
                      • تحديث سعر العرض المقدم على الوحدة.  
                      • ترقية مرحلة الصفقة إلى التفاوض (`NEGOTIATION`).  
                      • ضبط القيمة المتوقعة للصفقة بما لا يتجاوز سعر السوم/الوحدة.
                      
        - "NEEDS_ANOTHER_UNIT":
          
            - "next_template_id": "TASK_VIEWING_SCHEDULE",
              
            - "label_ar": "🔄 العقار لم يناسبه ويرغب بمعاينة وحدة بديلة",
              
            - "label_en": "🔄 Needs Alternative Unit",
              
            - "description_ar": "بقاء الصفقة في مرحلة المعاينة وتوليد مهمة جدولة معاينة جديدة لوحدة بديلة",
              
            - "description_en": "Keep deal in viewing stage and spawn new viewing schedule task for alternative unit",
              
            - "style": "info",
              
            - "requires_fields": null
              
        - "REQUESTS_ANOTHER_VIEWING":
          
            - "next_template_id": "TASK_VIEWING_SCHEDULE",
              
            - "label_ar": "👁️ يرغب بزيارة إضافية للمعاينة",
              
            - "label_en": "👁️ Requests Additional Viewing",
              
            - "description_ar": "جدولة زيارة ثانية لنفس العقار بصحبة العائلة أو مستشار",
              
            - "description_en": "Schedule follow-up viewing appointment for the same property",
              
            - "style": "info",
              
            - "requires_fields": null
              
        - "NOT_INTERESTED":
          
            - "next_template_id": null,
              
            - "label_ar": "🚫 لم يعجب العقار العميل (صرف النظر)",
              
            - "label_en": "🚫 Not Interested in Property",
              
            - "description_ar": "تسجيل أسباب عدم الإعجاب وتحديث نتيجة الزيارة",
              
            - "description_en": "Record rejection reasons and update visit logs",
              
            - "style": "danger",
              
            - "requires_fields": null
              
        - "NO_SHOW":
          
            - "next_template_id": "TASK_VIEWING_RESCHEDULE",
              
            - "label_ar": "❌ لم يحضر العميل للموعد (No Show)",
              
            - "label_en": "❌ Client No-Show",
              
            - "description_ar": "توثيق عدم الحضور وتوليد مهمة متابعة لإعادة الجدولة لمرة واحدة",
              
            - "description_en": "Log no-show and generate follow-up task to reschedule once",
              
            - "style": "warning",
              
            - "requires_fields": null
              
        - "CANCELLED":
          
            - "next_template_id": null,
              
            - "label_ar": "🚫 اعتذار وإلغاء الزيارة",
              
            - "label_en": "🚫 Visit Cancelled",
              
            - "description_ar": "إلغاء المعاينة",
              
            - "description_en": "Cancel viewing appointment",
              
            - "style": "danger",
              
            - "requires_fields": null
              
    - task-20311 	  
      **TASK_OFFER_SUBMIT**  
      العرض — تقديم العرض المالي للوحدة 
      
        - "SUBMITTED":
          
            - "next_template_id": "TASK_OFFER_FOLLOWUP",
              
            - "label_ar": "📤 تم تسليم العرض المالي للمالك وتوثيقه",
              
            - "label_en": "📤 Offer Submitted to Property Owner",
              
            - "description_ar": "إرسال العرض وتوليد مهمة متابعة استلام الرد بمهلة 24 ساعة",
              
            - "description_en": "Send offer and spawn 24-hour owner decision follow-up task",
              
            - "style": "success",
              
            - "requires_fields": null,
              
            - "sort_order": 1
              
        - **"REQUIRES_APPROVAL":**
          
            - "next_template_id": "TASK_OFFER_MANAGER_APPROVAL",
              
            - "label_ar": "⚠️ العرض مشروط بتسهيلات تتطلب اعتماد المدير",
              
            - "label_en": "⚠️ Conditional Offer Needs Approval",
              
            - "description_ar": "تصعيد العرض لمراجعة المدير لاعتماد الشروط الاستثنائية",
              
            - "description_en": "Escalate to manager to approve special terms",
              
            - "style": "warning",
              
            - "requires_fields": "offer_concessions",
              
            - "sort_order": 2
              
    - task-20356 	  
      **TASK_OFFER_MANAGER_APPROVAL****  
      **العرض — اعتماد العرض المالي المخفض 
      
        - **"APPROVED":**
          
            - "next_template_id": "TASK_OFFER_FOLLOWUP",
              
            - "label_ar": "✅ اعتماد العرض من المدير وتقديمه للمالك",
              
            - "label_en": "✅ Approved by Manager & Submitted",
              
            - "description_ar": "الموافقة على شروط العرض وتوليد مهمة متابعة قرار المالك",
              
            - "description_en": "Manager approved terms, spawn owner response follow-up",
              
            - "style": "success",
              
            - "requires_fields": null
              
        - "REJECTED":
          
            - "next_template_id": "TASK_OFFER_PREPARE",
              
            - "label_ar": "❌ رفض العرض وإعادته للتعديل",
              
            - "label_en": "❌ Rejected by Manager — Revise",
              
            - "description_ar": "رفض التسهيلات وإعادة العرض للوسيط لرفع السعر المقدم",
              
            - "description_en": "Reject concessions and return to agent to revise price",
              
            - "style": "danger",
              
            - "requires_fields": null
              
    - task-20363 	  
      **TASK_OFFER_FOLLOWUP**  
      العرض — متابعة رد العميل قبل انتهاء الصلاحية 
      
        - "OFFER_ACCEPTED":
          
            - "next_template_id": "TASK_RESERVATION_VERIFY_AVAILABILITY",
              
            - "label_ar": "🎉 قبول المالك للعرض وتثبيت الاتفاق",
              
            - "label_en": "🎉 Offer Accepted by Owner",
              
            - "description_ar": "ترقية الصفقة لمرحلة الحجز (RESERVATION) وتوليد مهمة التحقق من جاهزية الوحدة وسداد العربون",
              
            - "description_en": "Advance deal to RESERVATION and spawn unit availability verification and deposit task",
              
            - "style": "success",
              
            - "requires_fields": null
              
        - **"COUNTER_OFFER":**
          
            - "next_template_id": "TASK_SALE_NEGOTIATE_CONCESSIONS",
              
            - "label_ar": "⚖️ تفاوض وعرض مالي مضاد من المالك",
              
            - "label_en": "⚖️ Owner Counter Offer Received",
              
            - "description_ar": "استلام عرض مضاد وتوليد مهمة التفاوض على التخفيض وشروط السداد مع المشتري",
              
            - "description_en": "Counter offer received, spawn concessions and terms negotiation task with buyer",
              
            - "style": "warning",
              
            - "requires_fields": null
              
        - "REJECTED":
          
            - "next_template_id": "TASK_OPPORTUNITY_MATCH_PROPERTIES",
              
            - "label_ar": "❌ رفض المالك للعرض أو انتهاء مهلته",
              
            - "label_en": "❌ Offer Rejected or Expired",
              
            - "description_ar": "إغلاق المفاوضات على هذه الوحدة والعودة لمطابقة وترشيح عقارات بديلة للعميل",
              
            - "description_en": "Close negotiations on this property and return to matching alternative units",
              
            - "style": "danger",
              
            - "requires_fields": null
              
    - task-20382 	  
      **TASK_SALE_NEGOTIATE_CONCESSIONS**  
      البيع — التفاوض على التخفيض وشروط السداد الإضافية 
      
        - **"CONCESSION_AGREED":**
          
            - "next_template_id": "TASK_RESERVATION_VERIFY_AVAILABILITY",
              
            - "label_ar": "🤝 التوصل لاتفاق نهائي وسعر توافقي",
              
            - "label_en": "🤝 Concessions Mutually Agreed",
              
            - "description_ar": "موافقة الطرفين على التنازلات وترقية الصفقة لمرحلة الحجز والعربون",
              
            - "description_en": "Both parties agreed on terms, proceed to unit reservation and deposit",
              
            - "style": "success",
              
            - "requires_fields": null
              
        - "COUNTER_PREPARED":
          
            - "next_template_id": "TASK_OFFER_PREPARE",
              
            - "label_ar": "📝 إعداد مسودة عرض مالي محدث بالاتفاق الجديد",
              
            - "label_en": "📝 Prepare Updated Offer Draft",
              
            - "description_ar": "توثيق التعديل السعري في عرض رسمي جديد",
              
            - "description_en": "Document price adjustment in a new formal offer",
              
            - "style": "info",
              
            - "requires_fields": null
              
        - "FAILED":
          
            - "next_template_id": "TASK_OPPORTUNITY_MATCH_PROPERTIES",
              
            - "label_ar": "❌ تعثر التفاوض والعودة لوحدات بديلة",
              
            - "label_en": "❌ Negotiation Failed — Match Alternatives",
              
            - "description_ar": "إنهاء المفاوضات والبحث عن خيارات أخرى للعميل",
              
            - "description_en": "End talks and find other property options for buyer",
              
            - "style": "danger",
              
            - "requires_fields": null
              
    - task-20389 	  
      **TASK_RESERVATION_VERIFY_AVAILABILITY**  
      الحجز — التحقق من جاهزية وتوفر الوحدة 
      
        - **"AVAILABLE":**
          
            - "next_template_id": "TASK_RESERVATION_DEPOSIT_FOLLOWUP",
              
            - "label_ar": "🟢 الوحدة شاغرة ومتاحة للحجز الفوري",
              
            - "label_en": "🟢 Unit Available for Immediate Reservation",
              
            - "description_ar": "تثبيت حجز الوحدة بالمخزون كـ (RESERVED) وتوليد مهمة سداد وتدقيق العربون بمهلة 48 ساعة",
              
            - "description_en": "Lock unit in inventory as RESERVED and spawn 48h deposit verification task",
              
            - "style": "success",
              
            - "requires_fields": null
              
        - "UNAVAILABLE":
          
            - "next_template_id": "TASK_OPPORTUNITY_MATCH_PROPERTIES",
              
            - "label_ar": "🔴 الوحدة محجوزة أو مباعة لطرف آخر",
              
            - "label_en": "🔴 Unit Unavailable / Already Sold",
              
            - "description_ar": "تعذر الحجز والعودة لمطابقة وترشيح عقار بديل",
              
            - "description_en": "Unit unavailable, return to matching alternatives",
              
            - "style": "danger",
              
            - "requires_fields": null
              
    - task-20390 	  
      **TASK_RESERVATION_DEPOSIT_FOLLOWUP**  
      الحجز — متابعة سداد وتدقيق العربون 
      
        - **"DEPOSIT_VERIFIED":**
          
            - "next_template_id": "TASK_CONTRACT_DRAFT",
              
            - "label_ar": "💰 سداد وتوثيق العربون بالحساب البنكي",
              
            - "label_en": "💰 Earnest Money Deposit Verified",
              
            - "description_ar": "إصدار سند القبض الرسمي، وتثبيت حجز الوحدة، وتوليد مهمة صياغة مسودة العقد",
              
            - "description_en": "Issue official receipt, lock unit reservation, and spawn contract drafting task",
              
            - "style": "success",
              
            - "requires_fields": null
              
        - "EXPIRED":
          
            - "next_template_id": "TASK_RESERVATION_EXPIRY_REVIEW",
              
            - "label_ar": "⏰ انتهاء مهلة العربون (48 ساعة)",
              
            - "label_en": "⏰ Deposit Deadline Expired (48h)",
              
            - "description_ar": "توليد مهمة مراجعة انتهاء الحجز واتخاذ قرار التمديد أو فك القفل",
              
            - "description_en": "Spawn expiry review task to extend or release unit back to stock",
              
            - "style": "warning",
              
            - "requires_fields": null
              
        - "CANCELLED":
          
            - "next_template_id": null,
              
            - "label_ar": "🚫 إلغاء الحجز من طرف العميل",
              
            - "label_en": "🚫 Reservation Cancelled by Client",
              
            - "description_ar": "فك حجز الوحدة وإعادتها لمتاح (AVAILABLE)",
              
            - "description_en": "Release unit back to AVAILABLE stock",
              
            - "style": "danger",
              
            - "requires_fields": null
              
    - task-20391 	  
      **TASK_CONTRACT_DRAFT**  
      العقد — صياغة وإعداد مسودة العقد الرسمي 
      
        - **"SUBMITTED":**
          
            - "next_template_id": "TASK_CONTRACT_INTERNAL_REVIEW",
              
            - "label_ar": "📤 إرسال المسودة للمراجعة القانونية والاعتماد",
              
            - "label_en": "📤 Submit Draft for Legal Review",
              
            - "description_ar": "إحالة مسودة العقد المكتملة للإدارة القانونية للتدقيق والاعتماد الداخلي",
              
            - "description_en": "Refer completed contract draft to legal department for review and internal approval",
              
            - "style": "success",
              
            - "requires_fields": null
              
    - task-20392 	  
      **TASK_CONTRACT_INTERNAL_REVIEW**  
      العقد — المراجعة القانونية والاعتماد الداخلي 
      
        - **"APPROVED":**
          
            - "next_template_id": "TASK_CONTRACT_SIGNATURE",
              
            - "label_ar": "✅ اعتماد مسودة العقد للمطابقة والتوقيع",
              
            - "label_en": "✅ Contract Approved for Signature",
              
            - "description_ar": "اعتماد المسودة وتوليد مهمة توقيع العقد من كافة الأطراف عبر شبكة إيجار أو إلكترونياً",
              
            - "description_en": "Contract approved, spawn task for party signatures via Ejar or e-signature",
              
            - "style": "success",
              
            - "requires_fields": null
              
        - "REVISIONS_NEEDED":
          
            - "next_template_id": "TASK_CONTRACT_DRAFT",
              
            - "label_ar": "📝 طلب تعديلات قانونية إضافية",
              
            - "label_en": "📝 Legal Amendments Requested",
              
            - "description_ar": "إعادة المسودة للتعديل وفق ملاحظات التدقيق القانوني والشؤون التعاقدية",
              
            - "description_en": "Return draft to drafter to incorporate legal counsel revisions",
              
            - "style": "warning",
              
            - "requires_fields": null
              
    - task-20393 	  
      **TASK_CONTRACT_SIGNATURE**  
      العقد — متابعة توقيع العقد من العميل والأطراف 
      
        - **"SIGNED":**
          
            - "next_template_id": "TASK_CONTRACT_HANDOVER",
              
            - "label_ar": "✍️ اكتمال توقيع وتوثيق العقد من كافة الأطراف",
              
            - "label_en": "✍️ Contract Signed & Documented by All Parties",
              
            - "description_ar": "ترقية الصفقة إلى (WON) وتوليد مهمة تسليم الوحدة وإصدار فواتير الرسوم والعمولة",
              
            - "description_en": "Advance deal to WON, generate unit handover task and issue fee invoices",
              
            - "style": "success",
              
            - "requires_fields": null
              
    - task-20394 	  
      **TASK_COLLECT_SAUDI_FEES**  
      المالية — تحصيل وتدقيق الرسوم والضرائب النظامية (العميل والمالك)
      
    - task-20395 	  
      **TASK_CONTRACT_RECONCILIATION**  
      العقد — المطابقة المالية وتسوية جدول الدفعات 
      
    - task-20396 	  
      **TASK_COMMISSION_SETTLEMENT**  
      المالية — تدقيق واعتماد وصرف عمولة الوسيط 
      
    - task-20397 	  
      **TASK_CONTRACT_HANDOVER**  
      العقد — الفحص الفني وتسليم الوحدة للعميل 
      
-  lead-1793471077  
  Rent
  
    - task-20284 	  
      **TASK_LEAD_ASSIGN**  
      الطلب — توجيه وتعيين وسيط 
      
        - "SALES":
          
            - "next_template_id": "TASK_SALES_LEAD_CONTACT_QUALIFY",
              
            - "label_ar": "👤 تعيين وسيط البيع",
              
            - "label_en": "👤 Agent Assigned",
              
            - "description_ar": "إتمام التعيين وتوليد مهمة الاتصال الأولي والتأهيل للوسيط بمهلة SLA قدرها 30 دقيقة",
              
            - "description_en": "Complete assignment and spawn 30-min first contact & qualification SLA task",
              
            - "style": "success",
              
            - "requires_fields": "assign"
              
        - **"RENT":**
          
            - **"next_template_id": "TASK_RENT_LEAD_CONTACT_QUALIFY",**
              
            - "label_ar": "🔑 تعيين وسيط تأجير معتمد",
              
            - "label_en": "🔑 Assign to Rental Agent",
              
            - "description_ar": "إتمام التعيين وتوليد مهمة الاتصال الأولي واستكمال التأهيل لمسؤول الإيجار بمهلة 30 دقيقة",
              
            - "description_en": "Complete assignment and spawn first contact & qualification SLA task for leasing agent",
              
            - "style": "info",
              
            - "requires_fields": "assign"
              
                - RENT
                  
                    - 👤 توجيه وتعيين وسيط مبيعات للطلب  
                      Sales Assignment
                      
                        - **`assign`** *(3 نتائج)*
                          
                            - 1. `leads`  
                              2. `tasks`
                              
                            - • `leads.assigned_user_id`  
                              • `leads.branch_id`  
                              • `leads.inquiry_type`  
                              • `leads.status = 'ROUTED'`  
                              • `tasks.assigned_user_id`
                              
                                - Shahad Alnemari  
                                  user-27
                                  
                                - الأدوار المسندة  
                                  Assigned Sales Agent
                                  
                            - • نقل ملكية الطلب إلى الوسيط المختص.  
                              • توجيه المسار للمسار البيعي أو الإيجاري أو الاستثماري.  
                              • بدء احتساب مهلة الاتصال الأولي (SLA: 30 دقيقة للمسار السريع).
                              
        - "INVESTMENT":
          
            - "next_template_id": "TASK_INVEST_LEAD_CONTACT_QUALIFY",
              
            - "label_ar": "💼 تعيين مستشار استثمار عقاري",
              
            - "label_en": "💼 Assign to Investment Advisor",
              
            - "description_ar": "إتمام التعيين وتوليد مهمة الاتصال الأولي واستكمال التأهيل لمستشار الاستثمار بمهلة 30 دقيقة",
              
            - "description_en": "Complete assignment and spawn first contact & qualification SLA task for investment advisor",
              
            - "style": "primary",
              
            - "requires_fields": "assign"
              
    - task-20287 	  
      **TASK_RENT_LEAD_CONTACT_QUALIFY**  
      طلب الإيجار — الاتصال الأولي واستيفاء المتطلبات
      
        - "CONTACTED_QUALIFIED":
          
            - "style": "success",
              
            - "label_ar": "📞 تم الاتصال واستكمال تأهيل الإيجار بنجاح",
              
            - "label_en": "📞 Successfully Connected & Qualified",
              
            - "sort_order": 1,
              
            - "description_ar": "تم التواصل مع العميل واستيفاء معايير ميزانية الإيجار والمدينة وترقية الطلب للمطابقة العقارية",
              
            - "description_en": "Successfully connected with client, gathered rental qualification criteria, and promoted to property matching",
              
            - "requires_fields": "qual",
              
                - **`qual`** *(5 نتائج)*
                  
                    - 1. `leads`   
                      2. `opportunities` (توليد تلقائي)
                      
                    - • `leads.budget_min`   
                      • `leads.budget_max`   
                      • `leads.preferred_city_id`   
                      • `leads.preferred_property_type_id`   
                      • `leads.status = 'QUALIFIED'`   
                      • `leads.first_contact_at = NOW()`   
                      • `opportunities.opportunity_id`   
                      • `opportunities.stage = 'QUALIFICATION'`
                      
                        - استيفاء معايير تأهيل الطلب والترقية لفرصة بيعية:
                          
                            -   
                                                          الحد الأدنى للميزانية (SAR)  
                                                            
                                                      
                              
                            -   
                                                          الحد الأعلى للميزانية (SAR)  
                                                            
                                                      
                              
                            -   
                                                          المدينة المفضلة  
                                                            
                                                      
                              
                            -   
                                                          نوع العقار المفضل
                              
                    - • تثبيت موعد الاتصال الأول الفعلي بدقة (قفل مؤشر Speed-to-Lead).   
                      • إنشاء صفقة جديدة مرتبطة بالعميل والطلب تلقائياً.   
                      • تسجيل النطاق المالي وقدرة التمويل البنكي.
                      
            - **"next_template_id": "TASK_MATCH_PROPERTIES"**
              
        - **"CALLBACK_REQUESTED":**
          
            - "style": "info",
              
            - "label_ar": "⏰ طلب معاودة الاتصال",
              
            - "label_en": "⏰ Callback Requested",
              
            - "sort_order": 2,
              
            - "description_ar": "تحديد موعد وتوقيت لإعادة الاتصال بالعميل واستكمال التأهيل",
              
            - "description_en": "Specify date and time to follow up and qualify client",
              
            - "requires_fields": "callback",
              
                - **`callback`** *(7 نتائج)*
                  
                    - 1. `tasks`   
                      2. `activities`
                      
                    - • `tasks.task_id`   
                      • `tasks.template_id = 'TASK_LEAD_FOLLOWUP_QUALIFY'`   
                      • `tasks.due_at = callback_time`   
                      • `tasks.priority = 'HIGH'`   
                      • `activities.scheduled_at = callback_time`
                      
                        -  موعد معاودة الاتصال المطلوب *
                          
                    - • جدولة موعد اتصال جديد بناء على رغبة العميل.   
                      • إدراج المهمة تلقائياً في أجندة التذكير اليومية للوسيط.   
                      • إتاحة دورة إعادة محاولة الاتصال حتى 3 محاولات نظامية.
                      
            - **"next_template_id": "TASK_LEAD_FOLLOWUP_QUALIFY"**
              
        - "UNREACHABLE":
          
            - "style": "info",
              
            - "label_ar": "📵 تعذر الوصول / لا يوجد رد",
              
            - "label_en": "📵 Unreachable / No Answer",
              
            - "sort_order": 3,
              
            - "description_ar": "تسجيل محاولة اتصال أولية وتوليد مهمة متابعة وتأهيل (بحد أقصى 3 محاولات)",
              
            - "description_en": "Record first contact attempt and schedule follow-up qualification (up to 3 attempts max)",
              
            - "requires_fields": "callback",
              
                - **`callback`** *(7 نتائج)*
                  
                    - 1. `tasks`   
                      2. `activities`
                      
                    - • `tasks.task_id`   
                      • `tasks.template_id = 'TASK_LEAD_FOLLOWUP_QUALIFY'`   
                      • `tasks.due_at = callback_time`   
                      • `tasks.priority = 'HIGH'`   
                      • `activities.scheduled_at = callback_time`
                      
                        -  موعد معاودة الاتصال المطلوب *
                          
                    - • جدولة موعد اتصال جديد بناء على رغبة العميل.   
                      • إدراج المهمة تلقائياً في أجندة التذكير اليومية للوسيط.   
                      • إتاحة دورة إعادة محاولة الاتصال حتى 3 محاولات نظامية.
                      
            - **"next_template_id": "TASK_LEAD_FOLLOWUP_QUALIFY"**
              
        - "NOT_INTERESTED":
          
            - "style": "danger",
              
            - "label_ar": "🚫 غير مهتم بالاستئجار",
              
            - "label_en": "🚫 Not Interested in Renting",
              
            - "sort_order": 4,
              
            - "description_ar": "إغلاق الطلب واستبعاده بناء على رغبة العميل",
              
            - "description_en": "Disqualify and close rental lead per client request",
              
            - "requires_fields": null,
              
            - "next_template_id": null
              
        - "INVALID_CONTACT":
          
            - "style": "danger",
              
            - "label_ar": "📵 رقم خاطئ / بيانات غير صالحة",
              
            - "label_en": "📵 Invalid Number / Data",
              
            - "sort_order": 5,
              
            - "description_ar": "استبعاد الطلب لعدم صحة بيانات الاتصال نهائياً",
              
            - "description_en": "Disqualify lead permanently due to invalid contact details",
              
            - "requires_fields": null,
              
            - "next_template_id": null
              
    - task-20297 	  
      **TASK_LEAD_FOLLOWUP_QUALIFY**  
      الطلب — متابعة الاتصال والتأهيل 
      
        - **"CONTACTED_QUALIFIED":**
          
            - "next_template_id": "TASK_MATCH_PROPERTIES",
              
            - "label_ar": "📞 تم الاتصال واستكمال التأهيل بنجاح",
              
            - "label_en": "📞 Successfully Connected & Qualified",
              
            - "description_ar": "تم التواصل في المتابعة واستيفاء معايير التأهيل وترقية الطلب لصفقة بيع نشطة",
              
            - "description_en": "Follow-up successful, gathered qualification criteria and promoted to active opportunity",
              
            - "style": "success",
              
            - "requires_fields": "qual",
              
                - **`qual`** *(5 نتائج)*
                  
                    - 1. `leads`   
                      2. `opportunities` (توليد تلقائي)
                      
                    - • `leads.budget_min`   
                      • `leads.budget_max`   
                      • `leads.preferred_city_id`   
                      • `leads.preferred_property_type_id`   
                      • `leads.status = 'QUALIFIED'`   
                      • `leads.first_contact_at = NOW()`   
                      • `opportunities.opportunity_id`   
                      • `opportunities.stage = 'QUALIFICATION'`
                      
                        - استيفاء معايير تأهيل الطلب والترقية لفرصة بيعية:
                          
                            -  تم استيفاء معايير استئجار الوحدة وترقية الطلب لفرصة إيجارية نشطة
                              
                    - • تثبيت موعد الاتصال الأول الفعلي بدقة (قفل مؤشر Speed-to-Lead).   
                      • إنشاء صفقة جديدة مرتبطة بالعميل والطلب تلقائياً.   
                      • تسجيل النطاق المالي وقدرة التمويل البنكي.
                      
            - "sort_order": 1
              
        - "CALLBACK_REQUESTED":
          
            - "next_template_id": "TASK_LEAD_FOLLOWUP_QUALIFY",
              
            - "label_ar": "⏰ طلب معاودة الاتصال",
              
            - "label_en": "⏰ Callback Requested",
              
            - "description_ar": "تحديد موعد جديد لمعاودة الاتصال بالعميل",
              
            - "description_en": "Specify new date and time to call client back",
              
            - "style": "info",
              
            - "requires_fields": "callback",
              
                - **`callback`** *(7 نتائج)*
                  
                    - 1. `tasks`   
                      2. `activities`
                      
                    - • `tasks.task_id`   
                      • `tasks.template_id = 'TASK_LEAD_FOLLOWUP_QUALIFY'`   
                      • `tasks.due_at = callback_time`   
                      • `tasks.priority = 'HIGH'`   
                      • `activities.scheduled_at = callback_time`
                      
                        -  موعد معاودة الاتصال المطلوب *
                          
                    - • جدولة موعد اتصال جديد بناء على رغبة العميل.   
                      • إدراج المهمة تلقائياً في أجندة التذكير اليومية للوسيط.   
                      • إتاحة دورة إعادة محاولة الاتصال حتى 3 محاولات نظامية.
                      
            - "sort_order": 2
              
        - "UNREACHABLE":
          
            - "next_template_id": "TASK_LEAD_FOLLOWUP_QUALIFY",
              
            - "label_ar": "📵 تعذر الوصول / لا يوجد رد",
              
            - "label_en": "📵 Unreachable / No Answer",
              
            - "description_ar": "تسجيل محاولة متابعة (يغلق الطلب كغير مستجيب تلقائياً بعد 3 محاولات)",
              
            - "description_en": "Record follow-up attempt (auto-closes after 3 unreached attempts)",
              
            - "style": "info",
              
            - "requires_fields": "callback",
              
                - **`callback`** *(7 نتائج)*
                  
                    - 1. `tasks`   
                      2. `activities`
                      
                    - • `tasks.task_id`   
                      • `tasks.template_id = 'TASK_LEAD_FOLLOWUP_QUALIFY'`   
                      • `tasks.due_at = callback_time`   
                      • `tasks.priority = 'HIGH'`   
                      • `activities.scheduled_at = callback_time`
                      
                        -  موعد معاودة الاتصال المطلوب *
                          
                    - • جدولة موعد اتصال جديد بناء على رغبة العميل.   
                      • إدراج المهمة تلقائياً في أجندة التذكير اليومية للوسيط.   
                      • إتاحة دورة إعادة محاولة الاتصال حتى 3 محاولات نظامية.
                      
            - "sort_order": 3
              
        - "NOT_INTERESTED":
          
            - "next_template_id": null,
              
            - "label_ar": "🚫 غير مهتم",
              
            - "label_en": "🚫 Not Interested",
              
            - "description_ar": "إغلاق الطلب واستبعاده",
              
            - "description_en": "Disqualify and close inquiry",
              
            - "style": "danger",
              
            - "requires_fields": null,
              
            - "sort_order": 4
              
    - task-20299 	  
      **TASK_MATCH_PROPERTIES**  
      الفرصة — مطابقة وترشيح العقارات 
      
        - "MATCHED":
          
            - "next_template_id": "TASK_VIEWING_SCHEDULE",
              
            - "label_ar": "🏢 ترشيح الوحدات بنجاح",
              
            - "label_en": "🏢 Properties Matched & Presented",
              
            - "description_ar": "توثيق إرسال مقترحات العقارات وتوليد مهمة جدولة المعاينة الميدانية",
              
            - "description_en": "Record sent property recommendations and spawn site visit scheduling task",
              
            - "style": "success",
              
            - "requires_fields": "match"
              
        - **"REVISE_CRITERIA":**
          
            - "next_template_id": "TASK_LEAD_FOLLOWUP_QUALIFY",
              
            - "label_ar": "🔄 تعديل الشروط والمتابعة مع العميل",
              
            - "label_en": "🔄 Revise Criteria & Follow-up",
              
            - "description_ar": "تحديث متطلبات البحث وتوليد مهمة متابعة وتأهيل لاستيفاء الشروط الجديدة مع العميل",
              
            - "description_en": "Update search criteria and spawn follow-up & qualification task with client",
              
            - "style": "info",
              
            - "requires_fields": null,
              
            - "sort_order": 2
              
        - "NONE_FOUND":
          
            - "next_template_id": null,
              
            - "label_ar": "🔍 لا توجد وحدات مطابقة بالمخزون",
              
            - "label_en": "🔍 No Units Found in Inventory",
              
            - "description_ar": "وضع الطلب في الانتظار للمطابقة التلقائية مع المخزون الجديد",
              
            - "description_en": "Place deal on waitlist for auto-matching with new listings",
              
            - "style": "warning",
              
            - "requires_fields": null
              
    - task-20303 	  
      **TASK_LEAD_FOLLOWUP_QUALIFY**  
      الطلب — متابعة الاتصال والتأهيل 
      
        - **"CONTACTED_QUALIFIED":**
          
            - "style": "success",
              
            - "label_ar": "📞 تم الاتصال واستكمال تأهيل الإيجار بنجاح",
              
            - "label_en": "📞 Successfully Connected & Qualified",
              
            - "sort_order": 1,
              
            - "description_ar": "تم التواصل مع العميل واستيفاء معايير ميزانية الإيجار والمدينة وترقية الطلب للمطابقة العقارية",
              
            - "description_en": "Successfully connected with client, gathered rental qualification criteria, and promoted to property matching",
              
            - "requires_fields": "qual",
              
                - **`qual`** *(5 نتائج)*
                  
                    - 1. `leads`   
                      2. `opportunities` (توليد تلقائي)
                      
                    - • `leads.budget_min`   
                      • `leads.budget_max`   
                      • `leads.preferred_city_id`   
                      • `leads.preferred_property_type_id`   
                      • `leads.status = 'QUALIFIED'`   
                      • `leads.first_contact_at = NOW()`   
                      • `opportunities.opportunity_id`   
                      • `opportunities.stage = 'QUALIFICATION'`
                      
                        - استيفاء معايير تأهيل الطلب والترقية لفرصة بيعية:
                          
                            -  تم استيفاء معايير استئجار الوحدة وترقية الطلب لفرصة إيجارية نشطة
                              
                    - • تثبيت موعد الاتصال الأول الفعلي بدقة (قفل مؤشر Speed-to-Lead).   
                      • إنشاء صفقة جديدة مرتبطة بالعميل والطلب تلقائياً.   
                      • تسجيل النطاق المالي وقدرة التمويل البنكي.
                      
            - **"next_template_id": "TASK_MATCH_PROPERTIES"**
              
        - "CALLBACK_REQUESTED":
          
            - "style": "info",
              
            - "label_ar": "⏰ طلب معاودة الاتصال",
              
            - "label_en": "⏰ Callback Requested",
              
            - "sort_order": 2,
              
            - "description_ar": "تحديد موعد وتوقيت لإعادة الاتصال بالعميل واستكمال التأهيل",
              
            - "description_en": "Specify date and time to follow up and qualify client",
              
            - "requires_fields": "callback",
              
                - **`callback`** *(7 نتائج)*
                  
                    - 1. `tasks`   
                      2. `activities`
                      
                    - • `tasks.task_id`   
                      • `tasks.template_id = 'TASK_LEAD_FOLLOWUP_QUALIFY'`   
                      • `tasks.due_at = callback_time`   
                      • `tasks.priority = 'HIGH'`   
                      • `activities.scheduled_at = callback_time`
                      
                        -  موعد معاودة الاتصال المطلوب *
                          
                    - • جدولة موعد اتصال جديد بناء على رغبة العميل.   
                      • إدراج المهمة تلقائياً في أجندة التذكير اليومية للوسيط.   
                      • إتاحة دورة إعادة محاولة الاتصال حتى 3 محاولات نظامية.
                      
            - **"next_template_id": "TASK_LEAD_FOLLOWUP_QUALIFY"**
              
        - "UNREACHABLE":
          
            - "style": "info",
              
            - "label_ar": "📵 تعذر الوصول / لا يوجد رد",
              
            - "label_en": "📵 Unreachable / No Answer",
              
            - "sort_order": 3,
              
            - "description_ar": "تسجيل محاولة اتصال أولية وتوليد مهمة متابعة وتأهيل (بحد أقصى 3 محاولات)",
              
            - "description_en": "Record first contact attempt and schedule follow-up qualification (up to 3 attempts max)",
              
            - "requires_fields": "callback",
              
                - **`callback`** *(7 نتائج)*
                  
                    - 1. `tasks`   
                      2. `activities`
                      
                    - • `tasks.task_id`   
                      • `tasks.template_id = 'TASK_LEAD_FOLLOWUP_QUALIFY'`   
                      • `tasks.due_at = callback_time`   
                      • `tasks.priority = 'HIGH'`   
                      • `activities.scheduled_at = callback_time`
                      
                        -  موعد معاودة الاتصال المطلوب *
                          
                    - • جدولة موعد اتصال جديد بناء على رغبة العميل.   
                      • إدراج المهمة تلقائياً في أجندة التذكير اليومية للوسيط.   
                      • إتاحة دورة إعادة محاولة الاتصال حتى 3 محاولات نظامية.
                      
            - **"next_template_id": "TASK_LEAD_FOLLOWUP_QUALIFY"**
              
        - "NOT_INTERESTED":
          
            - "style": "danger",
              
            - "label_ar": "🚫 غير مهتم بالاستئجار",
              
            - "label_en": "🚫 Not Interested in Renting",
              
            - "sort_order": 4,
              
            - "description_ar": "إغلاق الطلب واستبعاده بناء على رغبة العميل",
              
            - "description_en": "Disqualify and close rental lead per client request",
              
            - "requires_fields": null,
              
            - "next_template_id": null
              
    - task-20304 	  
      **TASK_MATCH_PROPERTIES**  
      الفرصة — مطابقة وترشيح العقارات 
      
        - **"MATCHED":**
          
            - "next_template_id": "TASK_VIEWING_SCHEDULE",
              
            - "label_ar": "🏢 ترشيح الوحدات بنجاح",
              
            - "label_en": "🏢 Properties Matched & Presented",
              
            - "description_ar": "توثيق إرسال مقترحات العقارات وتوليد مهمة جدولة المعاينة الميدانية",
              
            - "description_en": "Record sent property recommendations and spawn site visit scheduling task",
              
            - "style": "success",
              
            - "requires_fields": "match"
              
                - **`match`**
                  
                    - 1. **`opportunity_units`** (إدراج)  
                      2. **`lead_units`** (إدراج/تحديث)  
                      3. **`opportunities`** (تحديث المرحلة)
                      
                    - • `opportunity_units.opportunity_id`  
                      • `opportunity_units.unit_id`  
                      • `opportunity_units.is_primary`  
                      • `opportunities.stage = 'VIEWING'`
                      
                        - الوحدات المخصصة والمرتبطة بالصفقة حالياً (المقترح إرسالها):  
                                                      <u>تعديل الوحدات ↗</u>  
                                                  
                          
                        - 🏢 #Unit-5-57-7unit-934★ مخصصة بالصفقة★ رئيسية📍 مكة المكرمة(الشقق السكنية)**🔑 إيجار: 28,000 SAR/yr**👤 Golaam Hendori
                          
                    - • ربط الوحدات العقارية المرشحة بالصفقة.  
                      • تحديد الوحدة الرئيسية المفضلة.  
                      • ترقية مرحلة الصفقة إلى المعاينة (`VIEWING`).
                      
        - "REVISE_CRITERIA":
          
            - "next_template_id": "TASK_LEAD_FOLLOWUP_QUALIFY",
              
            - "label_ar": "🔄 تعديل الشروط والمتابعة مع العميل",
              
            - "label_en": "🔄 Revise Criteria & Follow-up",
              
            - "description_ar": "تحديث متطلبات البحث وتوليد مهمة متابعة وتأهيل لاستيفاء الشروط الجديدة مع العميل",
              
            - "description_en": "Update search criteria and spawn follow-up & qualification task with client",
              
            - "style": "info",
              
            - "requires_fields": null,
              
            - "sort_order": 2
              
        - "NONE_FOUND":
          
            - "next_template_id": null,
              
            - "label_ar": "🔍 لا توجد وحدات مطابقة بالمخزون",
              
            - "label_en": "🔍 No Units Found in Inventory",
              
            - "description_ar": "وضع الطلب في الانتظار للمطابقة التلقائية مع المخزون الجديد",
              
            - "description_en": "Place deal on waitlist for auto-matching with new listings",
              
            - "style": "warning",
              
            - "requires_fields": null
              
    - task-20305 	  
      **TASK_VIEWING_SCHEDULE**  
      المعاينة — جدولة الزيارة الميدانية 
      
        - "SCHEDULED":
          
            - "next_template_id": "TASK_VIEWING_REPORT",
              
            - "label_ar": "👁️ تم الاتفاق وتأكيد موعد المعاينة الميدانية",
              
            - "label_en": "👁️ Site Visit Scheduled & Confirmed",
              
            - "description_ar": "تسجيل موعد المعاينة، وتوليد مهمة تقرير المعاينة وترقية الصفقة لـ (VIEWING)",
              
            - "description_en": "Book site visit, advance deal to VIEWING, and generate viewing report task",
              
            - "style": "success",
              
            - "requires_fields": "viewing_schedule"
              
                - **`viewing_schedule`**
                  
                    - 1. **`viewings`** (إدراج أو تحديث)  
                      2. **`tasks`** (تحديث موعد المهمة اللاحقة)
                      
                    - • `viewings.viewing_id`  
                      • `viewings.unit_id`  
                      • `viewings.opportunity_id`  
                      • `viewings.lead_id`  
                      • `viewings.customer_id`  
                      • `viewings.agent_user_id`  
                      • `viewings.scheduled_start`  
                      • `viewings.scheduled_end`  
                      • `viewings.status = 'SCHEDULED'`  
                      • `viewings.notes`
                      
                        - جدولة وتأكيد موعد المعاينة الميدانية:  
                                              
                          
                        -   
                                                  الوحدة العقارية المعاينة *  
                                                    
                                              
                          
                        -   
                                                      تاريخ ووقت المعاينة *  
                                                        
                                                  
                          
                        -   
                                                      المدة المتوقعة  
                                                        
                                                            
                                                            
                                                            
                                                            
                                                        
                                                  
                          
                        -   
                                                  موقع اللقاء وترتيبات المفاتيح
                          
                    - • تثبيت موعد الزيارة الميدانية في أجندة الوسيط والعميل.  
                      • منع تضارب المواعيد لنفس الوحدة أو الوسيط.  
                      • ربط المهمة المنبثقة (`TASK_VIEWING_REPORT`) بساعة انتهاء الموعد مع منح مهلة SLA ساعتين لرفع التقرير.
                      
        - **"RESCHEDULED":**
          
            - "next_template_id": "TASK_VIEWING_RESCHEDULE",
              
            - "label_ar": "⏳ تعذر التنسيق / إعادة الجدولة",
              
            - "label_en": "⏳ Reschedule Needed",
              
            - "description_ar": "جدولة موعد متابعة لاحق للتنسيق مع العميل والمالك",
              
            - "description_en": "Schedule follow-up date to coordinate with buyer and owner",
              
            - "style": "warning",
              
            - "requires_fields": null
              
        - "CANCELLED":
          
            - "next_template_id": null,
              
            - "label_ar": "🚫 إلغاء المعاينة من طرف العميل",
              
            - "label_en": "🚫 Viewing Cancelled by Client",
              
            - "description_ar": "إلغاء المعاينة وتوثيق أسباب الاعتذار",
              
            - "description_en": "Cancel site visit and record reason",
              
            - "style": "danger",
              
            - "requires_fields": null
              
    - task-20307 	  
      **TASK_VIEWING_RESCHEDULE**  
      المعاينة — إعادة جدولة موعد الزيارة
      
        - **"SCHEDULED":**
          
            - "next_template_id": "TASK_VIEWING_REPORT",
              
            - "label_ar": "👁️ تم الاتفاق وتأكيد موعد المعاينة الميدانية",
              
            - "label_en": "👁️ Site Visit Scheduled & Confirmed",
              
            - "description_ar": "تسجيل موعد المعاينة، وتوليد مهمة تقرير المعاينة وترقية الصفقة لـ (VIEWING)",
              
            - "description_en": "Book site visit, advance deal to VIEWING, and generate viewing report task",
              
            - "style": "success",
              
            - "requires_fields": "viewing_schedule"
              
                - **`viewing_schedule`**
                  
                    - 1. **`viewings`** (إدراج أو تحديث)  
                      2. **`tasks`** (تحديث موعد المهمة اللاحقة)
                      
                    - • `viewings.viewing_id`  
                      • `viewings.unit_id`  
                      • `viewings.opportunity_id`  
                      • `viewings.lead_id`  
                      • `viewings.customer_id`  
                      • `viewings.agent_user_id`  
                      • `viewings.scheduled_start`  
                      • `viewings.scheduled_end`  
                      • `viewings.status = 'SCHEDULED'`  
                      • `viewings.notes`
                      
                        - جدولة وتأكيد موعد المعاينة الميدانية:  
                                              
                          
                        -   
                                                  الوحدة العقارية المعاينة *  
                                                    
                                              
                          
                        -   
                                                      تاريخ ووقت المعاينة *  
                                                        
                                                  
                          
                        -   
                                                      المدة المتوقعة  
                                                        
                                                            
                                                            
                                                            
                                                            
                                                        
                                                  
                          
                        -   
                                                  موقع اللقاء وترتيبات المفاتيح
                          
                    - • تثبيت موعد الزيارة الميدانية في أجندة الوسيط والعميل.  
                      • منع تضارب المواعيد لنفس الوحدة أو الوسيط.  
                      • ربط المهمة المنبثقة (`TASK_VIEWING_REPORT`) بساعة انتهاء الموعد مع منح مهلة SLA ساعتين لرفع التقرير.
                      
        - "CANCELLED":
          
            - "next_template_id": null,
              
            - "label_ar": "🚫 إلغاء المعاينة نهائياً",
              
            - "label_en": "🚫 Permanently Cancelled",
              
            - "description_ar": "اعتذار العميل وإغلاق موعد الزيارة",
              
            - "description_en": "Client cancelled visit",
              
            - "style": "danger",
              
            - "requires_fields": null
              
    - task-20310 	  
      **TASK_VIEWING_REPORT**  
      المعاينة — رفع تقرير وتقييم الزيارة 
      
        - "INTERESTED":
          
            - "style": "success",
              
            - "label_ar": "⭐ العميل مهتم ويرغب بتقديم عرض مالي",
              
            - "label_en": "⭐ Interested — Ready to Submit Offer",
              
            - "sort_order": 1,
              
            - "description_ar": "ترقية الصفقة لمرحلة التفاوض (NEGOTIATION) وتوليد مهمة تقديم العرض المالي بمهلة 12 ساعة وتثبيت قيمة السوم",
              
            - "description_en": "Promote deal to NEGOTIATION and generate 12-hour offer submission task and lock offer amount",
              
            - "requires_fields": "offer",
              
            - "next_template_id": "TASK_OFFER_SUBMIT"
              
        - "NEEDS_ANOTHER_UNIT":
          
            - "style": "info",
              
            - "label_ar": "🔄 العقار لم يناسبه ويرغب بمعاينة وحدة بديلة",
              
            - "label_en": "🔄 Needs Alternative Unit",
              
            - "sort_order": 2,
              
            - "description_ar": "العودة لقائمة العقارات الشاغرة لترشيح واختيار وحدة بديلة للعميل",
              
            - "description_en": "Return to available inventory to match and recommend an alternative unit",
              
            - "requires_fields": null,
              
            - "next_template_id": "TASK_MATCH_PROPERTIES"
              
        - "REQUESTS_ANOTHER_VIEWING":
          
            - "style": "info",
              
            - "label_ar": "👁️ يرغب بزيارة إضافية للمعاينة",
              
            - "label_en": "👁️ Requests Additional Viewing",
              
            - "sort_order": 3,
              
            - "description_ar": "جدولة زيارة إضافية لنفس العقار وتنسيق موعد بديل",
              
            - "description_en": "Schedule additional visit for the same property",
              
            - "requires_fields": null,
              
            - "next_template_id": "TASK_VIEWING_RESCHEDULE"
              
        - **"NO_SHOW":**
          
            - "style": "warning",
              
            - "label_ar": "❌ لم يحضر العميل للموعد (No Show)",
              
            - "label_en": "❌ Client No-Show",
              
            - "sort_order": 4,
              
            - "description_ar": "توثيق عدم الحضور وتوليد مهمة متابعة لإعادة الجدولة لمرة واحدة",
              
            - "description_en": "Log no-show and generate follow-up task to reschedule once",
              
            - "requires_fields": null,
              
            - "next_template_id": "TASK_VIEWING_RESCHEDULE"
              
        - "NOT_INTERESTED":
          
            - "style": "danger",
              
            - "label_ar": "🚫 لم يعجب العقار العميل (صرف النظر)",
              
            - "label_en": "🚫 Not Interested in Property",
              
            - "sort_order": 5,
              
            - "description_ar": "تسجيل أسباب عدم الإعجاب وتحديث نتيجة الزيارة",
              
            - "description_en": "Record rejection reasons and update visit logs",
              
            - "requires_fields": null,
              
            - "next_template_id": null
              
        - "CANCELLED":
          
            - "style": "danger",
              
            - "label_ar": "🚫 اعتذار وإلغاء الزيارة",
              
            - "label_en": "🚫 Visit Cancelled",
              
            - "sort_order": 6,
              
            - "description_ar": "إلغاء المعاينة",
              
            - "description_en": "Cancel viewing appointment",
              
            - "requires_fields": null,
              
            - "next_template_id": null
              
    - task-20328 	  
      **TASK_VIEWING_RESCHEDULE**  
      المعاينة — إعادة جدولة موعد الزيارة 
      
        - **"SCHEDULED":**
          
            - "next_template_id": "TASK_VIEWING_REPORT",
              
            - "label_ar": "👁️ تم الاتفاق وتأكيد موعد المعاينة الميدانية",
              
            - "label_en": "👁️ Site Visit Scheduled & Confirmed",
              
            - "description_ar": "تسجيل موعد المعاينة، وتوليد مهمة تقرير المعاينة وترقية الصفقة لـ (VIEWING)",
              
            - "description_en": "Book site visit, advance deal to VIEWING, and generate viewing report task",
              
            - "style": "success",
              
            - "requires_fields": "viewing_schedule"
              
                - **`viewing_schedule`**
                  
                    - 1. **`viewings`** (إدراج أو تحديث)  
                      2. **`tasks`** (تحديث موعد المهمة اللاحقة)
                      
                    - • `viewings.viewing_id`  
                      • `viewings.unit_id`  
                      • `viewings.opportunity_id`  
                      • `viewings.lead_id`  
                      • `viewings.customer_id`  
                      • `viewings.agent_user_id`  
                      • `viewings.scheduled_start`  
                      • `viewings.scheduled_end`  
                      • `viewings.status = 'SCHEDULED'`  
                      • `viewings.notes`
                      
                        - جدولة وتأكيد موعد المعاينة الميدانية:  
                                              
                          
                        -   
                                                  الوحدة العقارية المعاينة *  
                                                    
                                              
                          
                        -   
                                                      تاريخ ووقت المعاينة *  
                                                        
                                                  
                          
                        -   
                                                      المدة المتوقعة  
                                                        
                                                            
                                                            
                                                            
                                                            
                                                        
                                                  
                          
                        -   
                                                  موقع اللقاء وترتيبات المفاتيح
                          
                    - • تثبيت موعد الزيارة الميدانية في أجندة الوسيط والعميل.  
                      • منع تضارب المواعيد لنفس الوحدة أو الوسيط.  
                      • ربط المهمة المنبثقة (`TASK_VIEWING_REPORT`) بساعة انتهاء الموعد مع منح مهلة SLA ساعتين لرفع التقرير.
                      
        - "CANCELLED":
          
            - "next_template_id": null,
              
            - "label_ar": "🚫 إلغاء المعاينة نهائياً",
              
            - "label_en": "🚫 Permanently Cancelled",
              
            - "description_ar": "اعتذار العميل وإغلاق موعد الزيارة",
              
            - "description_en": "Client cancelled visit",
              
            - "style": "danger",
              
            - "requires_fields": null
              
    - task-20337 	  
      **TASK_VIEWING_REPORT**  
      المعاينة — رفع تقرير وتقييم الزيارة 
      
        - "INTERESTED":
          
            - "style": "success",
              
            - "label_ar": "⭐ العميل مهتم ويرغب بتقديم عرض مالي",
              
            - "label_en": "⭐ Interested — Ready to Submit Offer",
              
            - "sort_order": 1,
              
            - "description_ar": "ترقية الصفقة لمرحلة التفاوض (NEGOTIATION) وتوليد مهمة تقديم العرض المالي بمهلة 12 ساعة وتثبيت قيمة السوم",
              
            - "description_en": "Promote deal to NEGOTIATION and generate 12-hour offer submission task and lock offer amount",
              
            - "requires_fields": "offer",
              
            - "next_template_id": "TASK_OFFER_SUBMIT"
              
        - **"NEEDS_ANOTHER_UNIT":**
          
            - "style": "info",
              
            - "label_ar": "🔄 العقار لم يناسبه ويرغب بمعاينة وحدة بديلة",
              
            - "label_en": "🔄 Needs Alternative Unit",
              
            - "sort_order": 2,
              
            - "description_ar": "العودة لقائمة العقارات الشاغرة لترشيح واختيار وحدة بديلة للعميل",
              
            - "description_en": "Return to available inventory to match and recommend an alternative unit",
              
            - "requires_fields": null,
              
            - "next_template_id": "TASK_MATCH_PROPERTIES"
              
        - "REQUESTS_ANOTHER_VIEWING":
          
            - "style": "info",
              
            - "label_ar": "👁️ يرغب بزيارة إضافية للمعاينة",
              
            - "label_en": "👁️ Requests Additional Viewing",
              
            - "sort_order": 3,
              
            - "description_ar": "جدولة زيارة إضافية لنفس العقار وتنسيق موعد بديل",
              
            - "description_en": "Schedule additional visit for the same property",
              
            - "requires_fields": null,
              
            - "next_template_id": "TASK_VIEWING_RESCHEDULE"
              
        - "NO_SHOW":
          
            - "style": "warning",
              
            - "label_ar": "❌ لم يحضر العميل للموعد (No Show)",
              
            - "label_en": "❌ Client No-Show",
              
            - "sort_order": 4,
              
            - "description_ar": "توثيق عدم الحضور وتوليد مهمة متابعة لإعادة الجدولة لمرة واحدة",
              
            - "description_en": "Log no-show and generate follow-up task to reschedule once",
              
            - "requires_fields": null,
              
            - "next_template_id": "TASK_VIEWING_RESCHEDULE"
              
        - "NOT_INTERESTED":
          
            - "style": "danger",
              
            - "label_ar": "🚫 لم يعجب العقار العميل (صرف النظر)",
              
            - "label_en": "🚫 Not Interested in Property",
              
            - "sort_order": 5,
              
            - "description_ar": "تسجيل أسباب عدم الإعجاب وتحديث نتيجة الزيارة",
              
            - "description_en": "Record rejection reasons and update visit logs",
              
            - "requires_fields": null,
              
            - "next_template_id": null
              
        - "CANCELLED":
          
            - "style": "danger",
              
            - "label_ar": "🚫 اعتذار وإلغاء الزيارة",
              
            - "label_en": "🚫 Visit Cancelled",
              
            - "sort_order": 6,
              
            - "description_ar": "إلغاء المعاينة",
              
            - "description_en": "Cancel viewing appointment",
              
            - "requires_fields": null,
              
            - "next_template_id": null
              
    - task-20338 	  
      **TASK_MATCH_PROPERTIES**  
      الفرصة — مطابقة وترشيح العقارات 
      
        - **"MATCHED":**
          
            - "next_template_id": "TASK_VIEWING_SCHEDULE",
              
            - "label_ar": "🏢 ترشيح الوحدات بنجاح",
              
            - "label_en": "🏢 Properties Matched & Presented",
              
            - "description_ar": "توثيق إرسال مقترحات العقارات وتوليد مهمة جدولة المعاينة الميدانية",
              
            - "description_en": "Record sent property recommendations and spawn site visit scheduling task",
              
            - "style": "success",
              
            - "requires_fields": "match"
              
                - **`match`**
                  
                    - 1. **`opportunity_units`** (إدراج)  
                      2. **`lead_units`** (إدراج/تحديث)  
                      3. **`opportunities`** (تحديث المرحلة)
                      
                    - • `opportunity_units.opportunity_id`  
                      • `opportunity_units.unit_id`  
                      • `opportunity_units.is_primary`  
                      • `opportunities.stage = 'VIEWING'`
                      
                        -  الوحدات المخصصة والمرتبطة بالصفقة حالياً (المقترح إرسالها):  
                                                      <u>تعديل الوحدات ↗</u>  
                                                  
                          
                        - 🏢 #Unit-7-11-2unit-935★ مخصصة بالصفقة★ رئيسية📍 مكة المكرمة(الشقق السكنية)**🔑 إيجار: 25,000 SAR/yr**👤 الوكالة / الإدارة
                          
                    - • ربط الوحدات العقارية المرشحة بالصفقة.  
                      • تحديد الوحدة الرئيسية المفضلة.  
                      • ترقية مرحلة الصفقة إلى المعاينة (`VIEWING`).
                      
        - "REVISE_CRITERIA":
          
            - "next_template_id": "TASK_LEAD_FOLLOWUP_QUALIFY",
              
            - "label_ar": "🔄 تعديل الشروط والمتابعة مع العميل",
              
            - "label_en": "🔄 Revise Criteria & Follow-up",
              
            - "description_ar": "تحديث متطلبات البحث وتوليد مهمة متابعة وتأهيل لاستيفاء الشروط الجديدة مع العميل",
              
            - "description_en": "Update search criteria and spawn follow-up & qualification task with client",
              
            - "style": "info",
              
            - "requires_fields": null,
              
            - "sort_order": 2
              
        - "NONE_FOUND":
          
            - "next_template_id": null,
              
            - "label_ar": "🔍 لا توجد وحدات مطابقة بالمخزون",
              
            - "label_en": "🔍 No Units Found in Inventory",
              
            - "description_ar": "وضع الطلب في الانتظار للمطابقة التلقائية مع المخزون الجديد",
              
            - "description_en": "Place deal on waitlist for auto-matching with new listings",
              
            - "style": "warning",
              
            - "requires_fields": null
              
    - task-20339 	  
      **TASK_VIEWING_SCHEDULE**  
      المعاينة — جدولة الزيارة الميدانية 
      
        - **"SCHEDULED":**
          
            - "next_template_id": "TASK_VIEWING_REPORT",
              
            - "label_ar": "👁️ تم الاتفاق وتأكيد موعد المعاينة الميدانية",
              
            - "label_en": "👁️ Site Visit Scheduled & Confirmed",
              
            - "description_ar": "تسجيل موعد المعاينة، وتوليد مهمة تقرير المعاينة وترقية الصفقة لـ (VIEWING)",
              
            - "description_en": "Book site visit, advance deal to VIEWING, and generate viewing report task",
              
            - "style": "success",
              
            - "requires_fields": "viewing_schedule"
              
                - **`viewing_schedule`**
                  
                    - 1. **`viewings`** (إدراج أو تحديث)  
                      2. **`tasks`** (تحديث موعد المهمة اللاحقة)
                      
                    - • `viewings.viewing_id`  
                      • `viewings.unit_id`  
                      • `viewings.opportunity_id`  
                      • `viewings.lead_id`  
                      • `viewings.customer_id`  
                      • `viewings.agent_user_id`  
                      • `viewings.scheduled_start`  
                      • `viewings.scheduled_end`  
                      • `viewings.status = 'SCHEDULED'`  
                      • `viewings.notes`
                      
                        - جدولة وتأكيد موعد المعاينة الميدانية:  
                                              
                          
                        -   
                                                  الوحدة العقارية المعاينة *  
                                                    
                                              
                          
                        -   
                                                      تاريخ ووقت المعاينة *  
                                                        
                                                  
                          
                        -   
                                                      المدة المتوقعة  
                                                        
                                                            
                                                            
                                                            
                                                            
                                                        
                                                  
                          
                        -   
                                                  موقع اللقاء وترتيبات المفاتيح
                          
                    - • تثبيت موعد الزيارة الميدانية في أجندة الوسيط والعميل.  
                      • منع تضارب المواعيد لنفس الوحدة أو الوسيط.  
                      • ربط المهمة المنبثقة (`TASK_VIEWING_REPORT`) بساعة انتهاء الموعد مع منح مهلة SLA ساعتين لرفع التقرير.
                      
        - "RESCHEDULED":
          
            - "next_template_id": "TASK_VIEWING_RESCHEDULE",
              
            - "label_ar": "⏳ تعذر التنسيق / إعادة الجدولة",
              
            - "label_en": "⏳ Reschedule Needed",
              
            - "description_ar": "جدولة موعد متابعة لاحق للتنسيق مع العميل والمالك",
              
            - "description_en": "Schedule follow-up date to coordinate with buyer and owner",
              
            - "style": "warning",
              
            - "requires_fields": null
              
        - "CANCELLED":
          
            - "next_template_id": null,
              
            - "label_ar": "🚫 إلغاء المعاينة من طرف العميل",
              
            - "label_en": "🚫 Viewing Cancelled by Client",
              
            - "description_ar": "إلغاء المعاينة وتوثيق أسباب الاعتذار",
              
            - "description_en": "Cancel site visit and record reason",
              
            - "style": "danger",
              
            - "requires_fields": null
              
    - task-20340 	  
      **TASK_VIEWING_REPORT**  
      المعاينة — رفع تقرير وتقييم الزيارة 
      
        - "INTERESTED":
          
            - "style": "success",
              
            - "label_ar": "⭐ العميل مهتم ويرغب بتقديم عرض مالي",
              
            - "label_en": "⭐ Interested — Ready to Submit Offer",
              
            - "sort_order": 1,
              
            - "description_ar": "ترقية الصفقة لمرحلة التفاوض (NEGOTIATION) وتوليد مهمة تقديم العرض المالي بمهلة 12 ساعة وتثبيت قيمة السوم",
              
            - "description_en": "Promote deal to NEGOTIATION and generate 12-hour offer submission task and lock offer amount",
              
            - "requires_fields": "offer",
              
            - "next_template_id": "TASK_OFFER_SUBMIT"
              
        - "NEEDS_ANOTHER_UNIT":
          
            - "style": "info",
              
            - "label_ar": "🔄 العقار لم يناسبه ويرغب بمعاينة وحدة بديلة",
              
            - "label_en": "🔄 Needs Alternative Unit",
              
            - "sort_order": 2,
              
            - "description_ar": "العودة لقائمة العقارات الشاغرة لترشيح واختيار وحدة بديلة للعميل",
              
            - "description_en": "Return to available inventory to match and recommend an alternative unit",
              
            - "requires_fields": null,
              
            - "next_template_id": "TASK_MATCH_PROPERTIES"
              
        - **"REQUESTS_ANOTHER_VIEWING":**
          
            - "style": "info",
              
            - "label_ar": "👁️ يرغب بزيارة إضافية للمعاينة",
              
            - "label_en": "👁️ Requests Additional Viewing",
              
            - "sort_order": 3,
              
            - "description_ar": "جدولة زيارة إضافية لنفس العقار وتنسيق موعد بديل",
              
            - "description_en": "Schedule additional visit for the same property",
              
            - "requires_fields": null,
              
            - "next_template_id": "TASK_VIEWING_RESCHEDULE"
              
        - "NO_SHOW":
          
            - "style": "warning",
              
            - "label_ar": "❌ لم يحضر العميل للموعد (No Show)",
              
            - "label_en": "❌ Client No-Show",
              
            - "sort_order": 4,
              
            - "description_ar": "توثيق عدم الحضور وتوليد مهمة متابعة لإعادة الجدولة لمرة واحدة",
              
            - "description_en": "Log no-show and generate follow-up task to reschedule once",
              
            - "requires_fields": null,
              
            - "next_template_id": "TASK_VIEWING_RESCHEDULE"
              
        - "NOT_INTERESTED":
          
            - "style": "danger",
              
            - "label_ar": "🚫 لم يعجب العقار العميل (صرف النظر)",
              
            - "label_en": "🚫 Not Interested in Property",
              
            - "sort_order": 5,
              
            - "description_ar": "تسجيل أسباب عدم الإعجاب وتحديث نتيجة الزيارة",
              
            - "description_en": "Record rejection reasons and update visit logs",
              
            - "requires_fields": null,
              
            - "next_template_id": null
              
        - "CANCELLED":
          
            - "style": "danger",
              
            - "label_ar": "🚫 اعتذار وإلغاء الزيارة",
              
            - "label_en": "🚫 Visit Cancelled",
              
            - "sort_order": 6,
              
            - "description_ar": "إلغاء المعاينة",
              
            - "description_en": "Cancel viewing appointment",
              
            - "requires_fields": null,
              
            - "next_template_id": null
              
    - task-20341 	  
      **TASK_VIEWING_RESCHEDULE**  
      المعاينة — إعادة جدولة موعد الزيارة 
      
        - **"SCHEDULED":**
          
            - "next_template_id": "TASK_VIEWING_REPORT",
              
            - "label_ar": "👁️ تم الاتفاق وتأكيد موعد المعاينة الميدانية",
              
            - "label_en": "👁️ Site Visit Scheduled & Confirmed",
              
            - "description_ar": "تسجيل موعد المعاينة، وتوليد مهمة تقرير المعاينة وترقية الصفقة لـ (VIEWING)",
              
            - "description_en": "Book site visit, advance deal to VIEWING, and generate viewing report task",
              
            - "style": "success",
              
            - "requires_fields": "viewing_schedule"
              
                - **`viewing_schedule`**
                  
                    - 1. **`viewings`** (إدراج أو تحديث)  
                      2. **`tasks`** (تحديث موعد المهمة اللاحقة)
                      
                    - • `viewings.viewing_id`  
                      • `viewings.unit_id`  
                      • `viewings.opportunity_id`  
                      • `viewings.lead_id`  
                      • `viewings.customer_id`  
                      • `viewings.agent_user_id`  
                      • `viewings.scheduled_start`  
                      • `viewings.scheduled_end`  
                      • `viewings.status = 'SCHEDULED'`  
                      • `viewings.notes`
                      
                        - جدولة وتأكيد موعد المعاينة الميدانية:  
                                              
                          
                        -   
                                                  الوحدة العقارية المعاينة *  
                                                    
                                              
                          
                        -   
                                                      تاريخ ووقت المعاينة *  
                                                        
                                                  
                          
                        -   
                                                      المدة المتوقعة  
                                                        
                                                            
                                                            
                                                            
                                                            
                                                        
                                                  
                          
                        -   
                                                  موقع اللقاء وترتيبات المفاتيح
                          
                    - • تثبيت موعد الزيارة الميدانية في أجندة الوسيط والعميل.  
                      • منع تضارب المواعيد لنفس الوحدة أو الوسيط.  
                      • ربط المهمة المنبثقة (`TASK_VIEWING_REPORT`) بساعة انتهاء الموعد مع منح مهلة SLA ساعتين لرفع التقرير.
                      
        - "CANCELLED":
          
            - "next_template_id": null,
              
            - "label_ar": "🚫 إلغاء المعاينة نهائياً",
              
            - "label_en": "🚫 Permanently Cancelled",
              
            - "description_ar": "اعتذار العميل وإغلاق موعد الزيارة",
              
            - "description_en": "Client cancelled visit",
              
            - "style": "danger",
              
            - "requires_fields": null
              
    - task-20342 	  
      **TASK_VIEWING_REPORT**  
      المعاينة — رفع تقرير وتقييم الزيارة 
      
        - **"INTERESTED":**
          
            - "style": "success",
              
            - "label_ar": "⭐ العميل مهتم ويرغب بتقديم عرض مالي",
              
            - "label_en": "⭐ Interested — Ready to Submit Offer",
              
            - "sort_order": 1,
              
            - "description_ar": "ترقية الصفقة لمرحلة التفاوض (NEGOTIATION) وتوليد مهمة تقديم العرض المالي بمهلة 12 ساعة وتثبيت قيمة السوم",
              
            - "description_en": "Promote deal to NEGOTIATION and generate 12-hour offer submission task and lock offer amount",
              
            - "requires_fields": "offer",
              
                - **`offer`**
                  
                    - 1. **`offers`** (إدراج جديد)  
                      2. **`opportunity_units`** (تحديث)  
                      3. **`opportunities`** (ترقية المرحلة)
                      
                    - • `offers.offer_id`  
                      • `offers.opportunity_id`  
                      • `offers.unit_id`  
                      • `offers.offer_amount`  
                      • `offers.status = 'DRAFT'`  
                      • `opportunity_units.offered_price`  
                      • `opportunities.stage = 'NEGOTIATION'`  
                      • `opportunities.expected_value`
                      
                        -  بيانات العرض المالي المقترح من العميل (اختياري):
                          
                        - مبلغ العرض المقترح (SAR)
                          
                        - 🏢 **الوحدة العقارية المعاينة:** #Unit-7-11-2 — **السعر المعلن:** 25,000 ريال (الحد الأعلى للعرض المقترح)
                          
                    - • إنشاء سجل عرض مالي رسمي.  
                      • تحديث سعر العرض المقدم على الوحدة.  
                      • ترقية مرحلة الصفقة إلى التفاوض (`NEGOTIATION`).  
                      • ضبط القيمة المتوقعة للصفقة بما لا يتجاوز سعر السوم/الوحدة.
                      
            - "next_template_id": "TASK_OFFER_SUBMIT"
              
        - "NEEDS_ANOTHER_UNIT":
          
            - "style": "info",
              
            - "label_ar": "🔄 العقار لم يناسبه ويرغب بمعاينة وحدة بديلة",
              
            - "label_en": "🔄 Needs Alternative Unit",
              
            - "sort_order": 2,
              
            - "description_ar": "العودة لقائمة العقارات الشاغرة لترشيح واختيار وحدة بديلة للعميل",
              
            - "description_en": "Return to available inventory to match and recommend an alternative unit",
              
            - "requires_fields": null,
              
            - "next_template_id": "TASK_MATCH_PROPERTIES"
              
        - "REQUESTS_ANOTHER_VIEWING":
          
            - "style": "info",
              
            - "label_ar": "👁️ يرغب بزيارة إضافية للمعاينة",
              
            - "label_en": "👁️ Requests Additional Viewing",
              
            - "sort_order": 3,
              
            - "description_ar": "جدولة زيارة إضافية لنفس العقار وتنسيق موعد بديل",
              
            - "description_en": "Schedule additional visit for the same property",
              
            - "requires_fields": null,
              
            - "next_template_id": "TASK_VIEWING_RESCHEDULE"
              
        - "NO_SHOW":
          
            - "style": "warning",
              
            - "label_ar": "❌ لم يحضر العميل للموعد (No Show)",
              
            - "label_en": "❌ Client No-Show",
              
            - "sort_order": 4,
              
            - "description_ar": "توثيق عدم الحضور وتوليد مهمة متابعة لإعادة الجدولة لمرة واحدة",
              
            - "description_en": "Log no-show and generate follow-up task to reschedule once",
              
            - "requires_fields": null,
              
            - "next_template_id": "TASK_VIEWING_RESCHEDULE"
              
        - "NOT_INTERESTED":
          
            - "style": "danger",
              
            - "label_ar": "🚫 لم يعجب العقار العميل (صرف النظر)",
              
            - "label_en": "🚫 Not Interested in Property",
              
            - "sort_order": 5,
              
            - "description_ar": "تسجيل أسباب عدم الإعجاب وتحديث نتيجة الزيارة",
              
            - "description_en": "Record rejection reasons and update visit logs",
              
            - "requires_fields": null,
              
            - "next_template_id": null
              
        - "CANCELLED":
          
            - "style": "danger",
              
            - "label_ar": "🚫 اعتذار وإلغاء الزيارة",
              
            - "label_en": "🚫 Visit Cancelled",
              
            - "sort_order": 6,
              
            - "description_ar": "إلغاء المعاينة",
              
            - "description_en": "Cancel viewing appointment",
              
            - "requires_fields": null,
              
            - "next_template_id": null
              
    - task-20343 	  
      **TASK_RENT_PREPARE_TENANCY**  
      الإيجار — صياغة وإبرام عقد الإيجار الرسمي 
      
        - **"AGREEMENT_EXECUTED":**
          
            - "next_template_id": "TASK_RENT_COLLECTION_MONITORING",
              
            - "label_ar": "📑 اكتمال إبرام وتوثيق عقد الإيجار الرسمي",
              
            - "label_en": "📑 Ejar Tenancy Agreement Executed",
              
            - "description_ar": "توثيق وتفعيل العقد في شبكة إيجار وتوليد مهمة متابعة تحصيل الإيجارات والدفعات",
              
            - "description_en": "Register and activate tenancy in Ejar network and spawn periodic rent collection monitoring",
              
            - "style": "success",
              
            - "requires_fields": null
              
        - "TERMS_REJECTED":
          
            - "next_template_id": "TASK_RENT_MATCH_PROPERTIES",
              
            - "label_ar": "🚫 تعذر الاتفاق على بنود العقد وصرف النظر",
              
            - "label_en": "🚫 Tenancy Terms Rejected",
              
            - "description_ar": "إلغاء المعاملة الإيجارية الحالية والعودة لترشيح وحدات بديلة للعميل",
              
            - "description_en": "Cancel current tenancy deal and return to matching alternative rental units",
              
            - "style": "danger",
              
            - "requires_fields": null
              
    - task-20358 	  
      **TASK_RENT_COLLECTION_MONITORING**  
      المالية — متابعة وتدقيق تحصيل الإيجار والدفعات المستحقة
      
    - task-20357 	  
      **TASK_COMMISSION_SETTLEMENT**  
      المالية — تدقيق واعتماد وصرف عمولة الوسيط 
      
- lead-65  
  Investment
  
    - task-20288 	  
      **TASK_LEAD_ASSIGN**  
      الطلب — توجيه وتعيين وسيط
      
        - "SALES":
          
            - "next_template_id": "TASK_SALES_LEAD_CONTACT_QUALIFY",
              
            - "label_ar": "👤 تعيين وسيط البيع",
              
            - "label_en": "👤 Agent Assigned",
              
            - "description_ar": "إتمام التعيين وتوليد مهمة الاتصال الأولي والتأهيل للوسيط بمهلة SLA قدرها 30 دقيقة",
              
            - "description_en": "Complete assignment and spawn 30-min first contact & qualification SLA task",
              
            - "style": "success",
              
            - "requires_fields": "assign"
              
        - "RENT":
          
            - "next_template_id": "TASK_RENT_LEAD_CONTACT_QUALIFY",
              
            - "label_ar": "🔑 تعيين وسيط تأجير معتمد",
              
            - "label_en": "🔑 Assign to Rental Agent",
              
            - "description_ar": "إتمام التعيين وتوليد مهمة الاتصال الأولي واستكمال التأهيل لمسؤول الإيجار بمهلة 30 دقيقة",
              
            - "description_en": "Complete assignment and spawn first contact & qualification SLA task for leasing agent",
              
            - "style": "info",
              
            - "requires_fields": "assign"
              
        - **"INVESTMENT":**
          
            - **"next_template_id": "TASK_INVEST_LEAD_CONTACT_QUALIFY",**
              
            - "label_ar": "💼 تعيين مستشار استثمار عقاري",
              
            - "label_en": "💼 Assign to Investment Advisor",
              
            - "description_ar": "إتمام التعيين وتوليد مهمة الاتصال الأولي واستكمال التأهيل لمستشار الاستثمار بمهلة 30 دقيقة",
              
            - "description_en": "Complete assignment and spawn first contact & qualification SLA task for investment advisor",
              
            - "style": "primary",
              
            - "requires_fields": "assign"
              
                - INVESTMENT
                  
                    - 👤 توجيه وتعيين وسيط مبيعات للطلب  
                      Sales Assignment
                      
                        - **`assign`** *(3 نتائج)*
                          
                            - 1. `leads`  
                              2. `tasks`
                              
                            - • `leads.assigned_user_id`  
                              • `leads.branch_id`  
                              • `leads.inquiry_type`  
                              • `leads.status = 'ROUTED'`  
                              • `tasks.assigned_user_id`
                              
                                - Demo Agent 11  
                                  user-3
                                  
                                - الأدوار المسندة  
                                  Assigned Sales Agent
                                  
                            - • نقل ملكية الطلب إلى الوسيط المختص.  
                              • توجيه المسار للمسار البيعي أو الإيجاري أو الاستثماري.  
                              • بدء احتساب مهلة الاتصال الأولي (SLA: 30 دقيقة للمسار السريع).
                              
    - task-20295 	  
      **TASK_INVEST_LEAD_CONTACT_QUALIFY**  
      طلب الاستثمار — الاتصال الأولي واستكمال التأهيل
      
        - "CONTACTED_QUALIFIED":
          
            - **"next_template_id": "TASK_INVEST_CONFIRM_OBJECTIVES",**
              
            - "label_ar": "📞 تم الاتصال وتأهيل المستثمر بنجاح",
              
            - "label_en": "📞 Successfully Connected & Qualified",
              
            - "description_ar": "تم التواصل مع المستثمر وتأكيد الملاءة المالية والانتقال إلى جلسة تحديد الأهداف والعائد",
              
            - "description_en": "Successfully connected with investor, gathered capital readiness, and promoted to objectives session",
              
            - "style": "success",
              
            - "requires_fields": "qual",
              
                - **`qual`** *(5 نتائج)*
                  
                    - 1. `leads`   
                      2. `opportunities` (توليد تلقائي)
                      
                    - • `leads.budget_min`   
                      • `leads.budget_max`   
                      • `leads.preferred_city_id`   
                      • `leads.preferred_property_type_id`   
                      • `leads.status = 'QUALIFIED'`   
                      • `leads.first_contact_at = NOW()`   
                      • `opportunities.opportunity_id`   
                      • `opportunities.stage = 'QUALIFICATION'`
                      
                        - استيفاء معايير تأهيل الطلب والترقية لفرصة بيعية:
                          
                            -   
                                                          الحد الأدنى للميزانية (SAR)  
                                                            
                                                      
                              
                            -   
                                                          الحد الأعلى للميزانية (SAR)  
                                                            
                                                      
                              
                            -   
                                                          المدينة المفضلة  
                                                            
                                                      
                              
                            -   
                                                          نوع العقار المفضل
                              
                    - • تثبيت موعد الاتصال الأول الفعلي بدقة (قفل مؤشر Speed-to-Lead).   
                      • إنشاء صفقة جديدة مرتبطة بالعميل والطلب تلقائياً.   
                      • تسجيل النطاق المالي وقدرة التمويل البنكي.
                      
            - "sort_order": 1
              
        - "CALLBACK_REQUESTED":
          
            - **"next_template_id": "****TASK_INVEST_FOLLOWUP_QUALIFY****",**
              
            - "label_ar": "⏰ طلب معاودة الاتصال",
              
            - "label_en": "⏰ Callback Requested",
              
            - "description_ar": "تحديد موعد وتوقيت لإعادة الاتصال بالمستثمر واستكمال التأهيل",
              
            - "description_en": "Specify date and time to follow up and qualify investor",
              
            - "style": "info",
              
            - "requires_fields": "callback",
              
                - **`callback`** *(7 نتائج)*
                  
                    - 1. `tasks`   
                      2. `activities`
                      
                    - • `tasks.task_id`   
                      • `tasks.template_id = 'TASK_LEAD_FOLLOWUP_QUALIFY'`   
                      • `tasks.due_at = callback_time`   
                      • `tasks.priority = 'HIGH'`   
                      • `activities.scheduled_at = callback_time`
                      
                        -  موعد معاودة الاتصال المطلوب *
                          
                    - • جدولة موعد اتصال جديد بناء على رغبة العميل.   
                      • إدراج المهمة تلقائياً في أجندة التذكير اليومية للوسيط.   
                      • إتاحة دورة إعادة محاولة الاتصال حتى 3 محاولات نظامية.
                      
            - "sort_order": 2
              
        - **"UNREACHABLE":**
          
            - **"next_template_id": "****TASK_INVEST_FOLLOWUP_QUALIFY****",**
              
            - "label_ar": "📵 تعذر الوصول / لا يوجد رد",
              
            - "label_en": "📵 Unreachable / No Answer",
              
            - "description_ar": "تسجيل محاولة اتصال أولية وتوليد مهمة متابعة وتأهيل (بحد أقصى 3 محاولات)",
              
            - "description_en": "Record first contact attempt and schedule follow-up qualification (up to 3 attempts max)",
              
            - "style": "info",
              
            - "requires_fields": "callback",
              
                - **`callback`** *(7 نتائج)*
                  
                    - 1. `tasks`   
                      2. `activities`
                      
                    - • `tasks.task_id`   
                      • `tasks.template_id = 'TASK_LEAD_FOLLOWUP_QUALIFY'`   
                      • `tasks.due_at = callback_time`   
                      • `tasks.priority = 'HIGH'`   
                      • `activities.scheduled_at = callback_time`
                      
                        -  موعد معاودة الاتصال المطلوب *
                          
                    - • جدولة موعد اتصال جديد بناء على رغبة العميل.   
                      • إدراج المهمة تلقائياً في أجندة التذكير اليومية للوسيط.   
                      • إتاحة دورة إعادة محاولة الاتصال حتى 3 محاولات نظامية.
                      
            - "sort_order": 3
              
        - "NOT_INTERESTED":
          
            - "next_template_id": null,
              
            - "label_ar": "🚫 غير مهتم بالاستثمار",
              
            - "label_en": "🚫 Not Interested in Investing",
              
            - "description_ar": "إغلاق الطلب واستبعاده بناء على رغبة المستثمر",
              
            - "description_en": "Disqualify and close investment lead per client request",
              
            - "style": "danger",
              
            - "requires_fields": null,
              
            - "sort_order": 4
              
        - "INVALID_CONTACT":
          
            - "next_template_id": null,
              
            - "label_ar": "📵 رقم خاطئ / بيانات غير صالحة",
              
            - "label_en": "📵 Invalid Number / Data",
              
            - "description_ar": "استبعاد الطلب لعدم صحة بيانات الاتصال نهائياً",
              
            - "description_en": "Disqualify lead permanently due to invalid contact details",
              
            - "style": "danger",
              
            - "requires_fields": null,
              
            - "sort_order": 5
              
    - task-20298 	  
      **TASK_INVEST_FOLLOWUP_QUALIFY****  
      **طلب الاستثمار — متابعة الاتصال والتأهيل
      
        - **"CONTACTED_QUALIFIED":**
          
            - "style": "success",
              
            - "label_ar": "📞 تم الاتصال واستكمال التأهيل بنجاح",
              
            - "label_en": "📞 Successfully Connected & Qualified",
              
            - "sort_order": 1,
              
            - "description_ar": "تم التواصل في المتابعة واستيفاء معايير التأهيل وتأكيد الملاءة المالية والانتقال إلى جلسة تحديد الأهداف",
              
            - "description_en": "Follow-up successful, gathered qualification criteria and promoted to objectives session",
              
            - "requires_fields": "qual",
              
                - **`qual`** *(5 نتائج)*
                  
                    - 1. `leads`   
                      2. `opportunities` (توليد تلقائي)
                      
                    - • `leads.budget_min`   
                      • `leads.budget_max`   
                      • `leads.preferred_city_id`   
                      • `leads.preferred_property_type_id`   
                      • `leads.status = 'QUALIFIED'`   
                      • `leads.first_contact_at = NOW()`   
                      • `opportunities.opportunity_id`   
                      • `opportunities.stage = 'QUALIFICATION'`
                      
                        - استيفاء معايير تأهيل الطلب والترقية لفرصة بيعية:
                          
                            -  تم استيفاء معايير تأهيل المستثمر وترقية الطلب لفرصة استثمارية نشطة
                              
                    - • تثبيت موعد الاتصال الأول الفعلي بدقة (قفل مؤشر Speed-to-Lead).   
                      • إنشاء صفقة جديدة مرتبطة بالعميل والطلب تلقائياً.   
                      • تسجيل النطاق المالي وقدرة التمويل البنكي.
                      
            - **"next_template_id": "TASK_INVEST_CONFIRM_OBJECTIVES"**
              
        - "CALLBACK_REQUESTED":
          
            - "style": "info",
              
            - "label_ar": "⏰ طلب معاودة الاتصال",
              
            - "label_en": "⏰ Callback Requested",
              
            - "sort_order": 2,
              
            - "description_ar": "تحديد موعد جديد لمعاودة الاتصال بالمستثمر",
              
            - "description_en": "Specify new date and time to call investor back",
              
            - "requires_fields": "callback",
              
            - "next_template_id": "TASK_INVEST_FOLLOWUP_QUALIFY"
              
        - "UNREACHABLE":
          
            - "style": "info",
              
            - "label_ar": "📵 تعذر الوصول / لا يوجد رد",
              
            - "label_en": "📵 Unreachable / No Answer",
              
            - "sort_order": 3,
              
            - "description_ar": "تسجيل محاولة متابعة (يغلق الطلب كغير مستجيب تلقائياً بعد 3 محاولات)",
              
            - "description_en": "Record follow-up attempt (auto-closes after 3 unreached attempts)",
              
            - "requires_fields": "callback",
              
            - "next_template_id": "TASK_INVEST_FOLLOWUP_QUALIFY"
              
        - "NOT_INTERESTED":
          
            - "style": "danger",
              
            - "label_ar": "🚫 غير مهتم بالاستثمار",
              
            - "label_en": "🚫 Not Interested in Investing",
              
            - "sort_order": 4,
              
            - "description_ar": "إغلاق الطلب واستبعاده بناء على رغبة المستثمر",
              
            - "description_en": "Disqualify and close investment lead per client request",
              
            - "requires_fields": null,
              
            - "next_template_id": null
              
    - task-20301 	  
      **TASK_INVEST_CONFIRM_OBJECTIVES****  
      **الاستثمار — تأكيد وتحديد الأهداف الاستثمارية 
      
-  lead-5
  
    - task-7544 	  
      الطلب — الاتصال الأولي 🚨 مصعد 
      
        -  ✓ إنجاز النتيجة
          
            - النتيجة المعتمدة للمهمة *
              
                - • `TASK_LEAD_ASSIGN`:  
                  — `SALES`  
                  — `RENT`  
                  — `INVESTMENT`
                  
            - 👤 توجيه وتعيين وسيط مبيعات للطلب  
              Sales Assignment
              
                - **`assign`** *(3 نتائج)*
                  
                    - 1. `leads`  
                      2. `tasks`
                      
                    - • `leads.assigned_user_id`  
                      • `leads.branch_id`  
                      • `leads.inquiry_type`  
                      • `leads.status = 'ROUTED'`  
                      • `tasks.assigned_user_id`
                      
                        - Ibrahim Alnemari  
                          User-43
                          
                    - • نقل ملكية الطلب إلى الوسيط المختص.  
                      • توجيه المسار للمسار البيعي أو الإيجاري أو الاستثماري.  
                      • بدء احتساب مهلة الاتصال الأولي (SLA: 30 دقيقة للمسار السريع).
                      
        - ➕ إدراج بالمسار
          
        - 🚫 إلغاء المهمة 
          
