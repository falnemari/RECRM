/**
 * ============================================================================
 * وحدة شاشة المهام (07): المحرك المركزي لتنفيذ وإنجاز المهام وحاسبات العروض والإيجار
 * File: src/ui/js/tasks/07-completion-engine.js
 * ============================================================================
 * الهدف والمسؤولية:
 *   1. فتح وتجهيز نافذة تنفيذ المهمة (completeTask): تعبئة شريط السياق، استدعاء دليل SOP،
 *      استرجاع بيانات الطلب والفرصة والسقف السعري للوحدة، وتفعيل اللوحة التخصصية لكل قالب.
 *   2. إدارة حاسبات التفاوض وطلب التنازلات السعرية (بضابط سقف الوسيط 5%) والعربون والعمولة.
 *   3. إدارة شروط عقد الإيجار الموحد (إيجار)، التوليد الآلي لجدول الأقساط، ومشاركة المسودة عبر واتساب.
 *   4. التحقق النهائي من الحقول الإلزامية وتجميع حمولة الإنجاز وإرسالها في (submitTaskCompletion)
 *      إلى المحرك الخلفي (/api/v1/tasks/{task_id}/complete).
 *
 * العزل والتكامل:
 *   يفوّض هذا المحرك مهام الحملات التسويقية تلقائياً إلى الوحدة (05-marketing-workflow.js)
 *   ومهام المطابقة والوثائق والاستثمار إلى وحداتها المعزولة مع فحص دفاعي آمن.
 * ============================================================================
 */

/**
 * completeTask: المحرك الرئيسي لفتح نافذة تنفيذ وإنجاز المهمة وتجهيز بيانات السياق، دليل SOP، خيارات النتائج، والحقول التخصصية لكل قالب.
 */
async function completeTask(taskId, templateId) {
    if (typeof ensureReferenceCatalogsLoaded === 'function') await ensureReferenceCatalogsLoaded();
    const t = tasksData.find(x => x.task_id === taskId);
    const isAr = currentLang === 'ar';
    templateId = templateId || (t ? t.template_id : '');
    document.getElementById('comp-task-id').value = taskId;
    document.getElementById('comp-template-id').value = templateId || '';
    document.getElementById('comp-task-name').textContent = t ? getLocalizedTaskTitle(t.title, t.template_id) : `Task #${taskId}`;
    
    let chipsHtml = [];
    if (t && t.customer_name) chipsHtml.push(`<span class="comp-context-chip"><span>👤</span> <span>${isAr ? 'العميل: ' : 'Customer: '}</span><strong>${t.customer_name}</strong></span>`);
    if (t && t.lead_id) chipsHtml.push(`<span class="comp-context-chip"><span>📋</span> <span>${isAr ? 'طلب: ' : 'Lead: '}</span><strong>#${t.lead_id}</strong></span>`);
    if (t && t.opportunity_id) chipsHtml.push(`<span class="comp-context-chip"><span>💼</span> <span>${isAr ? 'فرصة: ' : 'Opp: '}</span><strong>#${t.opportunity_id}</strong></span>`);
    if (t && t.campaign_id) chipsHtml.push(`<span class="comp-context-chip"><span>📣</span> <span>${isAr ? 'حملة: ' : 'Campaign: '}</span><strong>${t.campaign_name || ('#' + t.campaign_id)}</strong></span>`);
    if (t && t.assigned_user_name) chipsHtml.push(`<span class="comp-context-chip"><span>🎖️</span> <span>${isAr ? 'المسؤول: ' : 'Assigned: '}</span><strong>${t.assigned_user_name}</strong></span>`);
    document.getElementById('comp-task-context').innerHTML = chipsHtml.length > 0 ? chipsHtml.join('') : (isAr ? 'سجل المهمة التشغيلي' : 'Operational Task Context');

    // Load SOP Step-by-Step execution guide dynamically
    if (typeof loadTaskSopGuide === 'function') loadTaskSopGuide(templateId || (t ? t.template_id : null), taskId, t ? t.title : null);

    document.getElementById('comp-notes').value = '';
    document.getElementById('comp-budget-min').value = '';
    document.getElementById('comp-budget-max').value = '';
    const offerPriceEl = document.getElementById('comp-offer-price');
    if (offerPriceEl) offerPriceEl.value = '';

    // Reset Offer Concession Fields
    const concPriceEl = document.getElementById('comp-concession-offer-price');
    if (concPriceEl) concPriceEl.value = '';
    const concDiscBadge = document.getElementById('comp-concession-discount-badge');
    if (concDiscBadge) {
        concDiscBadge.textContent = '-- %';
        concDiscBadge.style.background = '#f8fafc';
        concDiscBadge.style.borderColor = '#cbd5e1';
    }
    const concRuleHint = document.getElementById('comp-concession-rule-hint');
    if (concRuleHint) {
        concRuleHint.innerHTML = isAr 
            ? 'ℹ️ سقف صلاحية الوسيط في الخصم هو 5%. أي خصم إضافي أو شروط سداد غير معتادة تحال آلياً لمدير الفرع.'
            : 'ℹ️ Standard agent discount threshold is 5%. Discounts > 5% or custom terms route to manager.';
    }
    const concDetailsEl = document.getElementById('comp-concession-details');
    if (concDetailsEl) concDetailsEl.value = '';
    const concJustEl = document.getElementById('comp-concession-justification');
    if (concJustEl) concJustEl.value = '';
    document.querySelectorAll('input[name="concession_type"]').forEach(b => b.checked = false);
    toggleOfferConcessionsFields(false);

    // Reset Tenancy Fields
    const ejarNumEl = document.getElementById('comp-ejar-contract-num');
    if (ejarNumEl) ejarNumEl.value = '';
    const tRentEl = document.getElementById('comp-tenancy-rent');
    if (tRentEl) tRentEl.value = '';
    const tDepEl = document.getElementById('comp-tenancy-deposit');
    if (tDepEl) tDepEl.value = '';
    const tStartEl = document.getElementById('comp-tenancy-start-date');
    if (tStartEl) tStartEl.value = '';
    const tEndEl = document.getElementById('comp-tenancy-end-date');
    if (tEndEl) tEndEl.value = '';
    const tSpecEl = document.getElementById('comp-tenancy-special-conditions');
    if (tSpecEl) tSpecEl.value = '';
    const tTbody = document.getElementById('comp-installments-tbody');
    if (tTbody) tTbody.innerHTML = '';
    toggleTenancyTermsFields(false);

    // Reset Earnest Deposit Verification Fields
    const depMethodEl = document.getElementById('comp-deposit-pay-method');
    if (depMethodEl) depMethodEl.value = 'BANK_DEPOSIT';
    const depAmtEl = document.getElementById('comp-deposit-amount-rec');
    if (depAmtEl) depAmtEl.value = '';
    const depRefEl = document.getElementById('comp-deposit-pay-ref');
    if (depRefEl) depRefEl.value = '';
    const depVerifyWrap = document.getElementById('comp-deposit-verify-fields');
    if (depVerifyWrap) depVerifyWrap.style.display = 'none';

    // Reset Contract Draft Builder, Commission Settlement & Handover Protocol Fields
    const cdraftWrap = document.getElementById('comp-contract-draft-fields');
    if (cdraftWrap) cdraftWrap.style.display = 'none';
    const commSettleWrap = document.getElementById('comp-commission-settlement-fields');
    if (commSettleWrap) commSettleWrap.style.display = 'none';
    const handoverWrap = document.getElementById('comp-handover-protocol-fields');
    if (handoverWrap) handoverWrap.style.display = 'none';
    // تفويض تجهيز حقول وتنبيهات الحوكمة المالية لمهام الحملات التسويقية إلى الوحدة (05)
    if (typeof prepareMarketingCampaignTaskModal === 'function') {
        try {
            prepareMarketingCampaignTaskModal(t, templateId);
        } catch (mktErr) {
            console.error('Marketing workflow modal init error:', mktErr);
        }
    }
    const cdraftTbody = document.getElementById('comp-cdraft-installments-tbody');
    if (cdraftTbody) cdraftTbody.innerHTML = '';
    const cdraftSpec = document.getElementById('comp-cdraft-special-conditions');
    if (cdraftSpec) cdraftSpec.value = '';

    const compNotes = document.getElementById('comp-notes');
    if (compNotes) compNotes.placeholder = isAr ? 'أدخل تفاصيل التجاوب وملاحظات العميل...' : 'Enter customer feedback and attempt details...';
    const viewingLoc = document.getElementById('comp-viewing-location');
    if (viewingLoc) viewingLoc.placeholder = isAr ? 'مثال: أمام المدخل الشرقي للبرج / المفاتيح مع الحارس' : 'e.g. In front of tower main entrance / keys with security';

    // Populate Cities & Property Types in Qualification Fields
    const cityEl = document.getElementById('comp-city');
    cityEl.innerHTML = `<option value="">${isAr ? 'اختر المدينة المفضلة' : 'Select Preferred City'}</option>` + 
        referenceCities.map(c => `<option value="${c.city_id}">${isAr ? (c.name_ar || c.name_en) : c.name_en}</option>`).join('');

    const ptEl = document.getElementById('comp-property-type');
    ptEl.innerHTML = `<option value="">${isAr ? 'اختر نوع العقار المفضل' : 'Select Preferred Property Type'}</option>` + 
        referencePropertyTypes.map(p => `<option value="${p.property_type_id}">${isAr ? (p.name_ar || p.name_en) : p.name_en}</option>`).join('');

    // Pre-fill existing business data from Lead or Opportunity (so previous data is visible and editable):
    let taskLead = null;
    if (t && t.lead_id) {
        try {
            const lRes = await apiRequest(`${API_BASE}/api/v1/leads/${encodeURIComponent(t.lead_id)}`);
            if (lRes && lRes.data) taskLead = lRes.data;
        } catch (_) {}
    }

    let taskOpp = null;
    if (t && t.opportunity_id) {
        try {
            const oRes = await apiRequest(`${API_BASE}/api/v1/opportunities/${encodeURIComponent(t.opportunity_id)}`);
            if (oRes && oRes.data) taskOpp = oRes.data;
        } catch (_) {}
    }

    window.currentExecutingTask = t;
    window.currentExecutingLead = taskLead;
    window.currentExecutingOpp = taskOpp;
    loadTaskReferenceDocuments(t, taskLead, taskOpp);

    // Populate Decision Support Ribbon highlighting inquiry_type + preferred_property_type + priority
    const ribbonEl = document.getElementById('comp-decision-ribbon');
    if (ribbonEl) {
        const inq = ((taskLead && taskLead.inquiry_type) || (taskOpp && taskOpp.inquiry_type) || (t && t.inquiry_type) || '').toUpperCase();
        const pType = (taskLead && (taskLead.preferred_property_type_name_ar || taskLead.preferred_property_type_name)) ||
                      (taskOpp && (taskOpp.preferred_property_type_name_ar || taskOpp.preferred_property_type_name)) ||
                      (t && (t.preferred_property_type_name_ar || t.preferred_property_type_name)) || '';
        const pri = (taskLead && taskLead.priority) || (t && t.priority) || 'NORMAL';

        let inqBadge = isAr ? 'طلب عقاري' : 'Inquiry';
        let inqColor = '#0369a1';
        let inqBg = '#e0f2fe';
        let inqBorder = '#bae6fd';
        if (inq === 'RENT') {
            inqBadge = isAr ? '🔑 إيجار' : '🔑 Rent';
            inqColor = '#15803d'; inqBg = '#dcfce7'; inqBorder = '#86efac';
        } else if (inq === 'INVEST' || inq === 'INVESTMENT') {
            inqBadge = isAr ? '💼 استثمار' : '💼 Investment';
            inqColor = '#6d28d9'; inqBg = '#ede9fe'; inqBorder = '#c4b5fd';
        } else if (inq === 'BUY') {
            inqBadge = isAr ? '🏠 شراء' : '🏠 Buy';
            inqColor = '#0369a1'; inqBg = '#e0f2fe'; inqBorder = '#bae6fd';
        }

        const priLabel = isAr ? (pri === 'URGENT' ? '🚨 عاجل' : (pri === 'HIGH' ? '🔥 هام' : '🔵 عادي')) : pri;

        ribbonEl.style.display = 'flex';
        ribbonEl.style.alignItems = 'center';
        ribbonEl.style.flexWrap = 'wrap';
        ribbonEl.style.gap = '10px';
        ribbonEl.style.background = inqBg;
        ribbonEl.style.border = `1.5px solid ${inqBorder}`;
        ribbonEl.style.color = inqColor;
        ribbonEl.innerHTML = `
            <div style="font-weight: 800;">${inqBadge}</div>
            <div style="opacity: 0.95;">🏢 ${isAr ? 'نوع العقار المفضل: ' : 'Preferred Property: '}<strong>${pType || (isAr ? 'غير محدد' : 'Any')}</strong></div>
            <div style="margin-inline-start: auto; background: white; padding: 2px 8px; border-radius: 4px; font-size: 0.85em; border: 1px solid ${inqBorder};">
                ${isAr ? 'الأولوية: ' : 'Priority: '}<strong>${priLabel}</strong>
            </div>
        `;
    }

    // 1. Pre-fill Budget Range
    const prefillBMin = (taskLead && taskLead.budget_min != null) ? taskLead.budget_min : (taskOpp && taskOpp.budget_min != null ? taskOpp.budget_min : '');
    const prefillBMax = (taskLead && taskLead.budget_max != null) ? taskLead.budget_max : (taskOpp && taskOpp.budget_max != null ? taskOpp.budget_max : '');
    window.currentInvestorMaxBudget = prefillBMax ? parseFloat(prefillBMax) : 0;
    if (prefillBMin !== '') document.getElementById('comp-budget-min').value = prefillBMin;
    if (prefillBMax !== '') document.getElementById('comp-budget-max').value = prefillBMax;

    // 2. Pre-fill Preferred City
    const prefillCity = (taskLead && taskLead.preferred_city_id) ? taskLead.preferred_city_id : (taskOpp && taskOpp.preferred_city_id ? taskOpp.preferred_city_id : '');
    if (prefillCity) cityEl.value = prefillCity;

    // 3. Pre-fill Preferred Property Type
    const prefillPType = (taskLead && taskLead.preferred_property_type_id) ? taskLead.preferred_property_type_id : (taskOpp && taskOpp.preferred_property_type_id ? taskOpp.preferred_property_type_id : '');
    if (prefillPType) ptEl.value = prefillPType;

    // 3b. Pre-fill all client choices for qualification panel (Inquiry, Priority, Bedrooms, Area)
    const inqVal = (taskLead && taskLead.inquiry_type) || (taskOpp && taskOpp.inquiry_type) || 'BUY';
    const priVal = (taskLead && taskLead.priority) || 'NORMAL';
    const bedsVal = (taskLead && taskLead.bedrooms_min != null) ? taskLead.bedrooms_min : '';
    const areaVal = (taskLead && taskLead.area_min_sqm != null) ? taskLead.area_min_sqm : '';

    const inqEl = document.getElementById('comp-inquiry-type');
    if (inqEl) inqEl.value = inqVal.toUpperCase();

    const priEl = document.getElementById('comp-priority');
    if (priEl) priEl.value = priVal.toUpperCase();

    const bedsEl = document.getElementById('comp-bedrooms-min');
    if (bedsEl) bedsEl.value = bedsVal;

    const areaEl = document.getElementById('comp-area-min');
    if (areaEl) areaEl.value = areaVal;

    const floorNoEl = document.getElementById('comp-floor-no');
    if (floorNoEl) floorNoEl.value = (taskLead && taskLead.floor_no != null) ? taskLead.floor_no : '';

    const totFloorsEl = document.getElementById('comp-total-floors');
    if (totFloorsEl) totFloorsEl.value = (taskLead && taskLead.total_floors != null) ? taskLead.total_floors : '';

    const bathsEl = document.getElementById('comp-bathrooms-min');
    if (bathsEl) bathsEl.value = (taskLead && taskLead.bathrooms_min != null) ? taskLead.bathrooms_min : '';

    const parkEl = document.getElementById('comp-parking-spaces');
    if (parkEl) parkEl.value = (taskLead && taskLead.parking_spaces != null) ? taskLead.parking_spaces : '';

    const orientEl = document.getElementById('comp-orientation');
    if (orientEl) orientEl.value = (taskLead && taskLead.orientation) ? taskLead.orientation : '';

    populateCompProjectBuildings(taskLead?.project_id, taskLead?.building_id);

    // 4. Pre-fill Offer Price & Ceiling Resolution (supports Single-Unit & Multi-Unit Bundles!)
    window.currentViewingUnitId = null;
    window.currentViewingUnitIds = [];
    window.currentViewingUnitsBundle = [];
    window.currentViewingUnitNumber = null;
    window.currentViewingUnitPrice = null;
    window.currentViewingOfferedPrice = null;

    let resolvedUnitId = null;
    let resolvedUnitNumber = null;
    let resolvedUnitPrice = null;
    let resolvedOfferedPrice = null;
    let bundleUnitsList = [];

    const dealInqUpper = ((taskLead && taskLead.inquiry_type) || (taskOpp && taskOpp.inquiry_type) || (t && t.inquiry_type) || '').toUpperCase();

    // 4a. Check opportunity units if opportunity_id is present
    if (t && t.opportunity_id) {
        try {
            const oppUnitsRes = await apiRequest(`${API_BASE}/api/v1/sales/opportunities/${encodeURIComponent(t.opportunity_id)}/units`);
            const oppUnits = (oppUnitsRes && oppUnitsRes.data) || [];
            if (oppUnits.length > 0) {
                bundleUnitsList = oppUnits;
                const prim = oppUnits.find(u => u.is_primary) || oppUnits[0];
                resolvedUnitId = prim.unit_id;
                if (oppUnits.length > 1) {
                    resolvedUnitNumber = oppUnits.map(u => u.unit_number || u.unit_id).join(' + ');
                    resolvedUnitPrice = oppUnits.reduce((acc, u) => {
                        const p = (dealInqUpper === 'RENT') ? (u.rent_price ?? u.asking_price ?? 0) : (u.asking_price ?? u.rent_price ?? 0);
                        return acc + (parseFloat(p) || 0);
                    }, 0);
                    const allHaveOffer = oppUnits.some(u => u.offered_price != null);
                    if (allHaveOffer) {
                        resolvedOfferedPrice = oppUnits.reduce((acc, u) => acc + (parseFloat(u.offered_price ?? ((dealInqUpper === 'RENT') ? u.rent_price : u.asking_price) ?? 0) || 0), 0);
                    }
                } else {
                    resolvedUnitNumber = prim.unit_number;
                    resolvedUnitPrice = (dealInqUpper === 'RENT') ? (prim.rent_price || prim.asking_price) : (prim.asking_price || prim.rent_price);
                    const unitWithOffer = oppUnits.find(u => u.offered_price != null) || prim;
                    if (unitWithOffer && unitWithOffer.offered_price != null) resolvedOfferedPrice = parseFloat(unitWithOffer.offered_price);
                }
            }
        } catch (_) {}
    }
    if (bundleUnitsList.length === 0 && taskLead && Array.isArray(taskLead.units) && taskLead.units.length > 0) {
        bundleUnitsList = taskLead.units;
        if (bundleUnitsList.length > 1) {
            resolvedUnitId = bundleUnitsList[0].unit_id;
            resolvedUnitNumber = bundleUnitsList.map(u => u.unit_number || u.unit_id).join(' + ');
            resolvedUnitPrice = bundleUnitsList.reduce((acc, u) => {
                const p = (dealInqUpper === 'RENT') ? (u.rent_price ?? u.asking_price ?? 0) : (u.asking_price ?? u.rent_price ?? 0);
                return acc + (parseFloat(p) || 0);
            }, 0);
        }
    }

    // 4b. If no unit from opportunity_units, check viewings
    if (!resolvedUnitId && (t && (t.opportunity_id || t.lead_id))) {
        try {
            const vParam = t.opportunity_id ? `opportunity_id=${encodeURIComponent(t.opportunity_id)}` : `lead_id=${encodeURIComponent(t.lead_id)}`;
            const vRes = await apiRequest(`${API_BASE}/api/v1/viewings?${vParam}`);
            const viewings = (vRes && vRes.data) || [];
            if (viewings.length > 0) {
                const vActive = viewings.find(v => v.status === 'SCHEDULED') || viewings[0];
                if (vActive && vActive.unit_id) {
                    resolvedUnitId = vActive.unit_id;
                    resolvedUnitNumber = vActive.unit_number;
                }
            }
        } catch (_) {}
    }

    // 4c. Fallback to lead.unit_id
    if (!resolvedUnitId && taskLead && taskLead.unit_id) {
        resolvedUnitId = taskLead.unit_id;
    }

    // 4d. If we have unit_id but still need price or number, fetch unit
    if (resolvedUnitId && (!resolvedUnitPrice || !resolvedUnitNumber)) {
        try {
            const uRes = await apiRequest(`${API_BASE}/api/v1/units/${encodeURIComponent(resolvedUnitId)}`);
            if (uRes && uRes.data) {
                const ud = uRes.data;
                if (!resolvedUnitNumber) resolvedUnitNumber = ud.unit_number;
                const inq = ((taskLead && taskLead.inquiry_type) || (taskOpp && taskOpp.inquiry_type) || (t && t.inquiry_type) || '').toUpperCase();
                if (!resolvedUnitPrice) resolvedUnitPrice = (inq === 'RENT') ? (ud.rent_price || ud.asking_price) : (ud.asking_price || ud.rent_price);
            }
        } catch (_) {}
    }

    window.currentViewingUnitId = resolvedUnitId;
    window.currentViewingUnitIds = bundleUnitsList.length > 0 ? bundleUnitsList.map(u => u.unit_id) : (resolvedUnitId ? [resolvedUnitId] : []);
    window.currentViewingUnitsBundle = bundleUnitsList;
    window.currentViewingUnitNumber = resolvedUnitNumber;
    window.currentViewingUnitPrice = resolvedUnitPrice ? parseFloat(resolvedUnitPrice) : null;
    window.currentViewingOfferedPrice = resolvedOfferedPrice;

    // Pre-fill Tenancy unified contract fields (Multi-Unit Checklist + Combined Rent + Auto Commercial Type)
    const tenMultiBox = document.getElementById('comp-tenancy-multi-units-box');
    if (tenMultiBox) {
        if (bundleUnitsList.length > 1) {
            tenMultiBox.style.display = 'block';
            const uRowsHtml = bundleUnitsList.map(u => {
                const uRent = parseFloat(u.offered_price ?? u.rent_price ?? 0) || 0;
                const uArea = parseFloat(u.area_sqm ?? 0) || 0;
                return `
                    <label style="display:flex; align-items:center; gap:10px; background:#fff; border:1.5px solid #86efac; border-radius:6px; padding:7px 10px; margin-bottom:5px; cursor:pointer;">
                        <input type="checkbox" name="comp_tenancy_unit_multi" value="${u.unit_id}"
                               data-unit-number="${u.unit_number || u.unit_id}"
                               data-unit-rent="${uRent}"
                               data-unit-area="${uArea}"
                               checked onchange="onTenancyMultiUnitToggle()"
                               style="width:16px; height:16px; cursor:pointer;">
                        <div style="flex:1; display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:6px; font-size:0.85em;">
                            <div>
                                <strong style="color:#166534;">🏢 #${u.unit_number || u.unit_id}</strong>
                                <span class="id-badge" style="margin-inline-start:6px;">${u.unit_id}</span>
                                ${uArea ? `<span style="color:#475569; margin-inline-start:8px;">📐 ${uArea} م²</span>` : ''}
                            </div>
                            <strong style="color:#15803d;">${uRent.toLocaleString()} ${isAr ? 'ر.س / سنوياً' : 'SAR/yr'}</strong>
                        </div>
                    </label>
                `;
            }).join('');
            tenMultiBox.innerHTML = `
                <div style="background:#dcfce7; border:1px solid #86efac; border-radius:8px; padding:10px;">
                    <div style="font-weight:700; font-size:0.86em; color:#14532d; margin-bottom:6px;">
                        🏢 ${isAr ? `الوحدات العقارية المشمولة في عقد الإيجار الموحد (${bundleUnitsList.length} وحدات تحت عقد واحد):` : `Units Bundled Under Single Unified Tenancy Contract (${bundleUnitsList.length} units):`}
                    </div>
                    ${uRowsHtml}
                    <div id="comp-tenancy-multi-summary" style="font-size:0.82em; color:#166534; font-weight:700; margin-top:4px;"></div>
                </div>
            `;
        } else {
            tenMultiBox.style.display = 'none';
            tenMultiBox.innerHTML = '';
        }
    }

    if (dealInqUpper === 'RENT') {
        const tRentInput = document.getElementById('comp-tenancy-rent');
        const targetTenancyRent = resolvedOfferedPrice || window.currentViewingUnitPrice || (taskOpp && taskOpp.expected_value ? parseFloat(taskOpp.expected_value) : null);
        if (tRentInput && targetTenancyRent) {
            tRentInput.value = targetTenancyRent;
        }
        const tTypeSel = document.getElementById('comp-tenancy-type');
        const ptCheckStr = `${(taskLead && (taskLead.preferred_property_type_name_ar || taskLead.preferred_property_type_name)) || ''} ${bundleUnitsList.map(u => (u.property_type_name_ar || u.property_type_name || '')).join(' ')}`;
        if (tTypeSel && /عياد|طب|مكتب|محل|تجار|مول|مستودع|معرض|commercial|clinic|office|retail/i.test(ptCheckStr)) {
            tTypeSel.value = 'COMMERCIAL';
        }
        if (bundleUnitsList.length > 1 && typeof onTenancyMultiUnitToggle === 'function') {
            onTenancyMultiUnitToggle();
        }
    }

    // 4e. Calculate strictly logical prefill offer price <= unit asking/rent price
    let prefillOfferPrice = '';
    if (resolvedOfferedPrice != null && window.currentViewingUnitPrice && resolvedOfferedPrice <= window.currentViewingUnitPrice) {
        prefillOfferPrice = resolvedOfferedPrice;
    } else if (window.currentViewingUnitPrice) {
        if (taskOpp && taskOpp.expected_value != null && parseFloat(taskOpp.expected_value) <= window.currentViewingUnitPrice) {
            prefillOfferPrice = parseFloat(taskOpp.expected_value);
        } else {
            prefillOfferPrice = window.currentViewingUnitPrice;
        }
    } else if (taskOpp && taskOpp.expected_value != null) {
        prefillOfferPrice = taskOpp.expected_value;
    } else if (taskLead && taskLead.unit_price) {
        prefillOfferPrice = taskLead.unit_price;
    }

    if (offerPriceEl) {
        offerPriceEl.value = prefillOfferPrice || '';
        const hintEl = document.getElementById('comp-offer-unit-hint');
        if (window.currentViewingUnitPrice) {
            offerPriceEl.max = window.currentViewingUnitPrice;
            if (hintEl) {
                hintEl.style.display = 'block';
                hintEl.style.color = '#854d0e';
                const uCnt = (window.currentViewingUnitIds && window.currentViewingUnitIds.length) || 1;
                hintEl.innerHTML = isAr
                    ? `🏢 <strong>${uCnt > 1 ? `مجموعة الوحدات المعاينة (${uCnt} وحدات):` : 'الوحدة العقارية المعاينة:'}</strong> #${window.currentViewingUnitNumber || ''} — <strong>${uCnt > 1 ? 'إجمالي السعر السنوي/المعلن:' : 'السعر المعلن:'}</strong> ${Number(window.currentViewingUnitPrice).toLocaleString()} ريال (الحد الأعلى للعرض المقترح)`
                    : `🏢 <strong>${uCnt > 1 ? `Inspected Bundle (${uCnt} units):` : 'Inspected Unit:'}</strong> #${window.currentViewingUnitNumber || ''} — <strong>Combined Price:</strong> ${Number(window.currentViewingUnitPrice).toLocaleString()} SAR (Offer Ceiling)`;
            }
        } else {
            offerPriceEl.removeAttribute('max');
            if (hintEl) {
                hintEl.style.display = 'none';
                hintEl.innerHTML = '';
            }
        }
    }

    // 5. Pre-fill Location / Key Arrangements if known
    const existingLoc = (taskLead && (taskLead.building_name || taskLead.project_name))
        ? `${taskLead.building_name || ''} ${taskLead.project_name ? '— ' + taskLead.project_name : ''}`.trim()
        : ((taskOpp && (taskOpp.building_name || taskOpp.project_name)) ? `${taskOpp.building_name || ''} ${taskOpp.project_name ? '— ' + taskOpp.project_name : ''}`.trim() : '');
    if (viewingLoc && existingLoc) viewingLoc.value = existingLoc;

    const container = document.getElementById('comp-outcome-options');
    const qualFields = document.getElementById('comp-qual-fields');
    const cbFields = document.getElementById('comp-callback-fields');
    const matchFields = document.getElementById('comp-matching-fields');
    const viewingFields = document.getElementById('comp-viewing-fields');
    const viewingReportFields = document.getElementById('comp-viewing-report-fields');
    const ddrFields = document.getElementById('comp-invest-ddr-fields');
    const baseFields = document.getElementById('comp-invest-baseline-fields');
    const monFields = document.getElementById('comp-invest-monitor-fields');
    const investObjFields = document.getElementById('comp-invest-objectives-fields');
    const investRetFields = document.getElementById('comp-invest-returns-fields');
    const assignFields = document.getElementById('comp-lead-assign-fields');
    const auditFinancialsFields = document.getElementById('comp-invest-financials-fields');
    if (qualFields) qualFields.style.display = 'none';
    if (cbFields) cbFields.style.display = 'none';
    if (matchFields) matchFields.style.display = 'none';
    if (viewingFields) viewingFields.style.display = 'none';
    if (viewingReportFields) viewingReportFields.style.display = 'none';
    if (ddrFields) ddrFields.style.display = 'none';
    if (baseFields) baseFields.style.display = 'none';
    if (monFields) monFields.style.display = 'none';
    if (investObjFields) investObjFields.style.display = 'none';
    if (investRetFields) investRetFields.style.display = 'none';
    if (assignFields) assignFields.style.display = 'none';
    if (auditFinancialsFields) auditFinancialsFields.style.display = 'none';

    // Set default callback datetime to tomorrow 11:00 AM
    const cbInput = document.getElementById('comp-callback-datetime');
    if (cbInput) {
        const d = new Date();
        d.setDate(d.getDate() + 1);
        d.setHours(11, 0, 0, 0);
        const pad = (n) => String(n).padStart(2, '0');
        cbInput.value = `${d.getFullYear()}-${pad(d.getMonth()+1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
    }

    // 1. Render task outcomes dynamically from database workflow_templates.outcome_transitions
    renderDynamicTaskOutcomes(templateId, isAr);

    // 2. Display template-specific interactive calculation panels and custom input fields
    if (templateId === "TASK_LEAD_ASSIGN") {
        if (assignFields) assignFields.style.display = "block";
        populateBranchAgentsForAssign(taskLead, t);
    } else if (templateId === "TASK_LEAD_QUALIFY" || templateId === "TASK_LEAD_COMPLETE_INFO" || templateId === "TASK_SALES_LEAD_CONTACT_QUALIFY" || templateId === "TASK_RENT_LEAD_CONTACT_QUALIFY" || templateId === "TASK_INVEST_LEAD_CONTACT_QUALIFY" || templateId === "TASK_LEAD_FOLLOWUP_QUALIFY" || templateId === "TASK_INVEST_FOLLOWUP_QUALIFY") {
        if (qualFields) qualFields.style.display = "block";
    } else if (templateId === "TASK_OPPORTUNITY_MATCH_PROPERTIES" || templateId === "TASK_RENT_MATCH_PROPERTIES" || templateId === "TASK_MATCH_PROPERTIES") {
        if (matchFields) matchFields.style.display = "block";
        populateMatchingUnits(t);
    } else if (templateId === "TASK_VIEWING_SCHEDULE" || templateId === "TASK_VIEWING_RESCHEDULE" || templateId === "TASK_INVEST_SCHEDULE_INSPECTION") {
        if (viewingFields) viewingFields.style.display = "block";
        populateViewingModalUnits(t);
    } else if (templateId === "TASK_VIEWING_REPORT" || templateId === "TASK_RENT_VIEWING_FOLLOW_UP") {
        if (viewingReportFields) viewingReportFields.style.display = "block";
        await populateViewingReportUnits(t, taskLead, taskOpp);
    } else if (templateId === "TASK_INVEST_INSPECTION_REPORT") {
        if (ddrFields) ddrFields.style.display = "block";
        populateInspectionDdrFields(t, taskLead, taskOpp);
    } else if (templateId === "TASK_INVEST_VALIDATE_FINANCIALS") {
        if (auditFinancialsFields) auditFinancialsFields.style.display = "block";
        populateFinancialValidationFields(t, taskLead, taskOpp);
    } else if (templateId === "TASK_INVEST_CONFIRM_OBJECTIVES") {
        if (investObjFields) investObjFields.style.display = "block";
        populateInvestmentObjectivesFields(t, taskLead, taskOpp);
    } else if (templateId === "TASK_INVEST_COMPARE_RETURNS") {
        if (investRetFields) investRetFields.style.display = "block";
        populateInvestmentReturnsComparison(t, taskLead, taskOpp);
    } else if (templateId === "TASK_INVEST_BASELINE_PERFORMANCE") {
        if (baseFields) baseFields.style.display = "block";
        populateBaselinePerformanceFields(t, taskLead, taskOpp);
    } else if (templateId === "TASK_INVEST_MONITOR_ACTUAL_RETURNS") {
        if (monFields) monFields.style.display = "block";
        populateInvestmentMonitoringFields(t, taskLead, taskOpp);
    } else if (templateId === "TASK_INVEST_NEGOTIATE_PRICE_DISCOUNT") {
        setupInvestDiscountNegotiationFields(t, taskLead, taskOpp);
    } else if (templateId === "TASK_INVEST_PREPARE_ACQUISITION_OFFER") {
        setupInvestAcquisitionOfferFields(t, taskLead, taskOpp);
    } else if (templateId === "TASK_RESERVATION_DEPOSIT_FOLLOWUP") {
        const qParam = (t && t.opportunity_id) ? `opportunity_id=${encodeURIComponent(t.opportunity_id)}` : ((t && t.lead_id) ? `lead_id=${encodeURIComponent(t.lead_id)}` : '');
        if (qParam) {
            apiRequest(`${API_BASE}/api/v1/reservations?${qParam}`).then(rRes => {
                const rList = (rRes && rRes.data) || [];
                const activeRes = rList.find(x => x.status === 'ACTIVE' || x.status === 'CONFIRMED') || rList[0];
                if (activeRes) {
                    const depAmtEl = document.getElementById('comp-deposit-amount-rec');
                    if (depAmtEl && !depAmtEl.value && activeRes.deposit_amount) {
                        depAmtEl.value = activeRes.deposit_amount;
                    }
                    const depMethodEl = document.getElementById('comp-deposit-pay-method');
                    if (depMethodEl && activeRes.payment_method) {
                        depMethodEl.value = activeRes.payment_method;
                    }
                    const depRefEl = document.getElementById('comp-deposit-pay-ref');
                    if (depRefEl && !depRefEl.value && activeRes.payment_ref) {
                        depRefEl.value = activeRes.payment_ref;
                    }
                }
            }).catch(() => {});
        }
    } else if (templateId === "TASK_CONTRACT_DRAFT") {
        const cdraftWrap = document.getElementById('comp-contract-draft-fields');
        if (cdraftWrap) cdraftWrap.style.display = 'block';
        populateContractDraftBuilderFields(t, taskLead, taskOpp);
    }

    // Auto-populate Financial Settlement, Commission Audit & Handover Protocol Fields
    if (templateId === 'TASK_COMMISSION_SETTLEMENT') {
        if (commSettleWrap) commSettleWrap.style.display = 'block';
        await populateCommissionSettlementFields(t, taskLead, taskOpp, taskId);
    } else if (templateId === 'TASK_CONTRACT_HANDOVER') {
        if (handoverWrap) handoverWrap.style.display = 'block';
        await populateHandoverProtocolFields(t, taskLead, taskOpp);
    } else if (templateId === 'TASK_COLLECT_SAUDI_FEES') {
        let rettVal = '';
        let vatVal = '';
        const baseVal = (taskOpp && taskOpp.expected_value) ? parseFloat(taskOpp.expected_value) : ((taskLead && taskLead.budget_max) ? parseFloat(taskLead.budget_max) : 0);
        if (baseVal > 0) {
            rettVal = (baseVal * 0.05).toFixed(2);
            vatVal = (baseVal * 0.025 * 0.15).toFixed(2);
        }
        const rettEl = document.getElementById('comp-fees-rett');
        if (rettEl && rettVal) rettEl.value = rettVal;
        const vatEl = document.getElementById('comp-fees-vat');
        if (vatEl && vatVal) vatEl.value = vatVal;
        const sadadEl = document.getElementById('comp-fees-sadad');
        if (sadadEl && !sadadEl.value) {
            sadadEl.value = '9028' + Math.floor(100000 + Math.random() * 900000);
        }
    } else if (templateId === 'TASK_RENT_COLLECTION_MONITORING') {
        const amtEl = document.getElementById('comp-rent-col-amount');
        const dateEl = document.getElementById('comp-rent-col-date');
        const refEl = document.getElementById('comp-rent-col-ref');
        const alertEl = document.getElementById('comp-rent-col-alert');

        let targetAmount = '';
        const tTitle = (t && t.title) ? t.title : '';
        const titleAmtMatch = tTitle.match(/([\d,]+(\.\d{1,2})?)\s*ر\.س/);
        if (titleAmtMatch) {
            targetAmount = titleAmtMatch[1].replace(/,/g, '');
        } else if (taskOpp && taskOpp.expected_value) {
            targetAmount = taskOpp.expected_value;
        } else if (taskLead && taskLead.budget_max) {
            targetAmount = taskLead.budget_max;
        }

        let defaultDate = new Date().toISOString().substring(0, 10);
        let defaultRef = 'EJR-' + (taskId ? taskId.replace('task-', '') : Math.floor(100000 + Math.random() * 900000));

        if (amtEl && targetAmount) amtEl.value = targetAmount;
        if (dateEl) dateEl.value = defaultDate;
        if (refEl && !refEl.value) refEl.value = defaultRef;

        const cMatch = tTitle.match(/(TEN-[\w\-]+)/i);
        const contractNum = cMatch ? cMatch[1] : '';
        const queryTerm = contractNum || (t && t.lead_id) || '';

        if (queryTerm) {
            apiRequest(`${API_BASE}/api/v1/rent-collections?search=${encodeURIComponent(queryTerm)}`)
                .then(res => {
                    if (res && res.data && res.data.length > 0) {
                        const instMatch = tTitle.match(/الدفعة\s*(\d+)/);
                        const instIdx = instMatch ? parseInt(instMatch[1], 10) : 1;
                        const matchingInst = (instIdx <= res.data.length) ? res.data[instIdx - 1] : res.data[0];

                        if (matchingInst) {
                            if (matchingInst.amount_paid > 0) {
                                if (amtEl) amtEl.value = matchingInst.amount_paid;
                            } else if (matchingInst.amount_due > 0 && !amtEl.value) {
                                if (amtEl) amtEl.value = matchingInst.amount_due;
                            }
                            if (matchingInst.paid_at) {
                                if (dateEl) dateEl.value = matchingInst.paid_at.substring(0, 10);
                            }
                            if (matchingInst.payment_reference) {
                                if (refEl) refEl.value = matchingInst.payment_reference;
                            }

                            if (matchingInst.status === 'PAID' || matchingInst.amount_paid > 0) {
                                if (alertEl) {
                                    alertEl.style.display = 'block';
                                    alertEl.innerHTML = `
                                        <div style="background:#f0fdf4; border:1.5px solid #86efac; border-radius:8px; padding:12px; display:flex; align-items:center; gap:12px;">
                                            <span style="font-size:1.6em;">🟢</span>
                                            <div style="font-size:0.86em; color:#14532d; line-height:1.5;">
                                                <strong style="font-size:1.0em;">تم رصد واستلام سداد هذه الدفعة مسبقاً عبر إدارة الأملاك:</strong>
                                                <div>تاريخ التحصيل الفعلي: <strong>${(matchingInst.paid_at || '').substring(0, 10)}</strong> | المبلغ المحصل: <strong style="color:#15803d;">${Number(matchingInst.amount_paid).toLocaleString()} ر.س</strong> | الحالة: <strong>مسدد ومطابق بنكياً (PAID)</strong></div>
                                                <div style="margin-top:4px; color:#475569;">سند القبض متوفر وجاهز للمعاينة ضمن الوثائق أدناه لتوثيق إغلاق المهمة.</div>
                                            </div>
                                        </div>
                                    `;
                                }
                                const rad = document.querySelector('input[name="comp_outcome"][value="PAID"]') || document.querySelector('input[name="comp_outcome"][value="DEPOSIT_VERIFIED"]') || document.querySelector('input[name="comp_outcome"][value="COMPLETED"]');
                                if (rad) {
                                    rad.checked = true;
                                    updateOutcomeSelectionState(rad);
                                }
                            }
                        }
                    }
                })
                .catch(() => {});
        }
    }

    openModal('modal-complete-task');
}

/**
 * toggleCallbackFields: إظهار أو إخفاء حقل تحديد موعد معاودة الاتصال بالعميل.
 */
function toggleCallbackFields(show) {
    const el = document.getElementById('comp-callback-fields');
    if (el) el.style.display = show ? 'block' : 'none';
}

/**
 * toggleQualFields: إظهار أو إخفاء حقول تأهيل الطلب العقاري (الميزانية، المدينة، نوع العقار، الغرف، المساحة).
 */
function toggleQualFields(show) {
    const el = document.getElementById('comp-qual-fields');
    if (el) el.style.display = show ? 'block' : 'none';
}

/**
 * toggleViewingScheduleFields: إظهار أو إخفاء حقول جدولة الزيارة الميدانية (الوحدة، التاريخ والوقت، المدة، وترتيبات المفتاح).
 */
function toggleViewingScheduleFields(show) {
    const el = document.getElementById('comp-viewing-fields');
    if (el) el.style.display = show ? 'block' : 'none';
}

/**
 * toggleViewingReportOffer: إظهار أو إخفاء لوحة تحديد الوحدات المختارة والسعر المعتمد عند تسجيل اهتمام العميل بعد المعاينة.
 */
function toggleViewingReportOffer(show) {
    const el = document.getElementById('comp-viewing-report-fields');
    if (el) el.style.display = show ? 'block' : 'none';
}

/**
 * populateViewingReportUnits: عرض قائمة كافة الوحدات العقارية التي تمت معاينتها لإتاحة تحديد ما استقر عليه رأي العميل (وحدة أو وحدتين أو كامل الوحدات) مع احتساب الأثر المالي الفوري.
 */
async function populateViewingReportUnits(task, taskLead, taskOpp) {
    const boxEl = document.getElementById('comp-viewing-report-units-box');
    const finPreviewEl = document.getElementById('comp-viewing-report-financial-preview');
    const offerHeaderEl = document.getElementById('comp-offer-header-title');
    const offerLabelEl = document.getElementById('comp-offer-amount-label');
    const offerInputEl = document.getElementById('comp-offer-price');
    const isAr = currentLang === 'ar';

    const inq = (
        (taskLead && taskLead.inquiry_type) ||
        (taskOpp && taskOpp.inquiry_type) ||
        (task && task.inquiry_type) ||
        'BUY'
    ).toUpperCase();
    const isRent = (inq === 'RENT');
    window.currentViewingReportInqType = inq;

    if (offerHeaderEl) {
        offerHeaderEl.textContent = isRent
            ? (isAr ? '💰 القيمة الإيجارية السنوية المقترحة للوحدات المختارة:' : '💰 Proposed Annual Rent for Selected Units:')
            : (isAr ? '💰 مبلغ العرض المالي المقترح للوحدات المختارة:' : '💰 Proposed Offer Amount for Selected Units:');
    }
    if (offerLabelEl) {
        offerLabelEl.textContent = isRent
            ? (isAr ? 'إجمالي الإيجار السنوي المعتمد للوحدات المحددة أعلاه (ر.س)' : 'Approved Annual Rent for Selected Units (SAR)')
            : (isAr ? 'إجمالي مبلغ العرض المقترح للوحدات المحددة أعلاه (ر.س)' : 'Proposed Offer Amount for Selected Units (SAR)');
    }
    if (offerInputEl) {
        delete offerInputEl.dataset.manualEdit;
    }

    // Collect full inspected units roster from active viewing_units + opportunity_units
    const unitsMap = new Map();
    const existingBundle = Array.isArray(window.currentViewingUnitsBundle) ? window.currentViewingUnitsBundle : [];
    existingBundle.forEach(u => {
        if (u && u.unit_id) unitsMap.set(u.unit_id, { ...u });
    });

    if (task && (task.opportunity_id || task.lead_id)) {
        try {
            const vParam = task.opportunity_id
                ? `opportunity_id=${encodeURIComponent(task.opportunity_id)}`
                : `lead_id=${encodeURIComponent(task.lead_id)}`;
            const vRes = await apiRequest(`${API_BASE}/api/v1/viewings?${vParam}`);
            const viewings = (vRes && vRes.data) || [];
            const activeViewing = viewings.find(v => v.status === 'SCHEDULED') || viewings[0];
            if (activeViewing) {
                const vIds = Array.isArray(activeViewing.unit_ids) && activeViewing.unit_ids.length > 0
                    ? activeViewing.unit_ids
                    : (activeViewing.unit_id ? [activeViewing.unit_id] : []);
                const orderedMap = new Map();
                for (const uid of vIds) {
                    if (!uid) continue;
                    if (unitsMap.has(uid)) {
                        orderedMap.set(uid, unitsMap.get(uid));
                    } else {
                        try {
                            const uRes = await apiRequest(`${API_BASE}/api/v1/units/${encodeURIComponent(uid)}`);
                            if (uRes && uRes.data) orderedMap.set(uid, uRes.data);
                        } catch (_) {}
                    }
                }
                // Include any remaining opportunity_units not yet in orderedMap
                unitsMap.forEach((val, key) => {
                    if (!orderedMap.has(key)) orderedMap.set(key, val);
                });
                unitsMap.clear();
                orderedMap.forEach((val, key) => unitsMap.set(key, val));
            }
        } catch (_) {}
    }

    if (unitsMap.size === 0 && window.currentViewingUnitId) {
        try {
            const uRes = await apiRequest(`${API_BASE}/api/v1/units/${encodeURIComponent(window.currentViewingUnitId)}`);
            if (uRes && uRes.data) unitsMap.set(window.currentViewingUnitId, uRes.data);
        } catch (_) {}
    }

    const inspectedUnits = Array.from(unitsMap.values());
    window.currentInspectedViewingUnits = inspectedUnits;
    const totalInspectedPrice = inspectedUnits.reduce((acc, u) => {
        const p = isRent ? (u.rent_price ?? u.asking_price ?? u.offered_price ?? 0) : (u.asking_price ?? u.rent_price ?? u.offered_price ?? 0);
        return acc + (parseFloat(p) || 0);
    }, 0);
    window.currentTotalInspectedUnitsPrice = totalInspectedPrice;

    if (!boxEl) return;
    if (inspectedUnits.length === 0) {
        boxEl.style.display = 'none';
        boxEl.innerHTML = '';
        if (finPreviewEl) finPreviewEl.style.display = 'none';
        return;
    }

    boxEl.style.display = 'block';
    const quickBtnsHtml = inspectedUnits.length > 1
        ? `<div style="display:flex; gap:6px; flex-wrap:wrap;">
               <button type="button" class="btn btn-sm btn-outline" style="padding:2px 8px; font-size:0.76em; background:#fff;" onclick="setAllViewingReportUnits(true)">${isAr ? '✓ تحديد كافة الوحدات' : 'Select All'}</button>
               <button type="button" class="btn btn-sm btn-outline" style="padding:2px 8px; font-size:0.76em; background:#fff;" onclick="setAllViewingReportUnits(false)">${isAr ? '✕ إلغاء التحديد' : 'Clear'}</button>
           </div>`
        : '';

    const rowsHtml = inspectedUnits.map((u, idx) => {
        const uPrice = parseFloat(isRent ? (u.rent_price ?? u.asking_price ?? u.offered_price ?? 0) : (u.asking_price ?? u.rent_price ?? u.offered_price ?? 0)) || 0;
        const uArea = parseFloat(u.area_sqm ?? 0) || 0;
        const flLbl = u.floor_label || (u.floor_no != null ? `${isAr ? 'الدور' : 'Floor'} ${u.floor_no}` : '');
        const ptLbl = isAr ? (u.property_type_name_ar || u.property_type_name_en || '') : (u.property_type_name_en || u.property_type_name_ar || '');
        return `
            <label class="vr-unit-choice-row" style="display:flex; align-items:center; gap:10px; background:#ffffff; border:1.5px solid #86efac; border-radius:8px; padding:8px 12px; margin-bottom:6px; cursor:pointer; transition:all 0.15s ease;">
                <input type="checkbox" name="comp_viewing_report_unit" value="${u.unit_id}"
                       data-unit-number="${u.unit_number || u.unit_id}"
                       data-unit-price="${uPrice}"
                       data-unit-area="${uArea}"
                       checked onchange="onViewingReportUnitSelectionChange()"
                       style="width:17px; height:17px; accent-color:#15803d; cursor:pointer;">
                <div style="flex:1; display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:6px; font-size:0.86em;">
                    <div style="display:flex; align-items:center; gap:6px; flex-wrap:wrap;">
                        <strong style="color:#14532d; font-size:1.02em;">🏢 #${u.unit_number || u.unit_id}</strong>
                        <span class="id-badge">${u.unit_id}</span>
                        ${flLbl ? `<span style="background:#f1f5f9; color:#334155; padding:1px 7px; border-radius:4px; font-size:0.85em; font-weight:600;">🪜 ${flLbl}</span>` : ''}
                        ${uArea > 0 ? `<span style="color:#475569; font-weight:600;">📐 ${uArea.toLocaleString()} م²</span>` : ''}
                        ${ptLbl ? `<span style="color:#64748b; font-size:0.85em;">• ${ptLbl}</span>` : ''}
                    </div>
                    <strong style="color:#15803d; font-size:0.98em;">${uPrice.toLocaleString()} ${isAr ? (isRent ? 'ر.س / سنوياً' : 'ر.س') : (isRent ? 'SAR/yr' : 'SAR')}</strong>
                </div>
            </label>
        `;
    }).join('');

    boxEl.innerHTML = `
        <div style="background:#f0fdf4; border:1.5px solid #86efac; border-radius:8px; padding:11px 12px;">
            <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:8px;">
                <div style="font-weight:800; font-size:0.88em; color:#14532d;">
                    🏢 ${isAr
                        ? (inspectedUnits.length > 1
                            ? `الوحدات التي تمت معاينتها (${inspectedUnits.length} وحدات) — حدد الوحدات التي يرغب العميل في ${isRent ? 'استئجارها' : 'شرائها'} فعلياً:`
                            : `الوحدة العقارية التي تمت معاينتها وتأكيد رغبة العميل بها:`)
                        : `Inspected Units (${inspectedUnits.length}) — Select unit(s) the client wishes to proceed with:`}
                </div>
                ${quickBtnsHtml}
            </div>
            ${inspectedUnits.length > 1 ? `<div style="font-size:0.8em; color:#166534; margin-bottom:8px;">💡 ${isAr ? 'يمكن للعميل الاكتفاء بوحدة واحدة أو وحدتين أو كافة الوحدات المعاينة؛ وسيُعاد احتساب الإيجار السنوي والسعي والضريبة والعمولة آلياً وفق الوحدات المحددة فقط.' : 'Client may select 1, 2, or all inspected units; rent, fees, VAT, and commission recalculate automatically.'}</div>` : ''}
            <div id="comp-viewing-report-units-list">${rowsHtml}</div>
            <div id="comp-viewing-report-selection-summary" style="margin-top:6px; font-size:0.83em; line-height:1.55;"></div>
        </div>
    `;

    onViewingReportUnitSelectionChange();
}

/**
 * setAllViewingReportUnits: تحديد أو إلغاء تحديد كافة الوحدات المعاينة دفعة واحدة داخل تقرير المعاينة وتحديث الحاسبة المالية.
 */
function setAllViewingReportUnits(checkedState) {
    document.querySelectorAll('input[name="comp_viewing_report_unit"]').forEach(cb => {
        cb.checked = Boolean(checkedState);
    });
    onViewingReportUnitSelectionChange();
}

/**
 * onViewingReportUnitSelectionChange: إعادة احتساب السقف السعري/الإيجاري وقيمة العرض والأثر على المبالغ المحصلة فور تغيير الوحدات المختارة في تقرير المعاينة.
 */
function onViewingReportUnitSelectionChange() {
    const isAr = currentLang === 'ar';
    const inq = (window.currentViewingReportInqType || 'BUY').toUpperCase();
    const isRent = (inq === 'RENT');
    const allBoxes = Array.from(document.querySelectorAll('input[name="comp_viewing_report_unit"]'));
    if (allBoxes.length === 0) return;

    const checkedBoxes = allBoxes.filter(cb => cb.checked);
    const uncheckedBoxes = allBoxes.filter(cb => !cb.checked);

    allBoxes.forEach(cb => {
        const rowLbl = cb.closest('.vr-unit-choice-row');
        if (rowLbl) {
            rowLbl.style.background = cb.checked ? '#ffffff' : '#f8fafc';
            rowLbl.style.borderColor = cb.checked ? '#22c55e' : '#cbd5e1';
            rowLbl.style.opacity = cb.checked ? '1' : '0.68';
        }
    });

    let selectedSum = 0;
    let selectedArea = 0;
    const selectedIds = [];
    const selectedNums = [];
    checkedBoxes.forEach(cb => {
        selectedIds.push(cb.value);
        selectedNums.push(cb.dataset.unitNumber || cb.value);
        selectedSum += parseFloat(cb.dataset.unitPrice || '0');
        selectedArea += parseFloat(cb.dataset.unitArea || '0');
    });
    const excludedNums = uncheckedBoxes.map(cb => '#' + (cb.dataset.unitNumber || cb.value));

    window.currentViewingUnitIds = selectedIds;
    window.currentViewingUnitId = selectedIds[0] || null;
    window.currentViewingUnitNumber = selectedNums.join(' + ');
    window.currentViewingUnitPrice = selectedSum > 0 ? selectedSum : 0;

    const summaryEl = document.getElementById('comp-viewing-report-selection-summary');
    if (summaryEl) {
        if (checkedBoxes.length === 0) {
            summaryEl.innerHTML = `<span style="color:#b91c1c; font-weight:800;">⚠️ ${isAr ? 'يرجى تحديد وحدة عقارية واحدة على الأقل لإتمام التعاقد، أو اختيار نتيجة أخرى (مثل: يرغب بوحدة بديلة / غير مهتم).' : 'Please select at least 1 unit to proceed.'}</span>`;
        } else {
            const selDisp = selectedNums.map(n => '#' + n).join(' + ');
            const exclPart = excludedNums.length > 0
                ? `<div style="color:#64748b; margin-top:2px;">⚪ ${isAr ? `مستبعدة من التعاقد بعد المعاينة (${excludedNums.length}):` : 'Excluded after inspection:'} <strong>${excludedNums.join('، ')}</strong> ${isAr ? '(تبقى متاحة في المخزون)' : '(remains AVAILABLE)'}</div>`
                : '';
            summaryEl.innerHTML = `
                <div style="color:#14532d; font-weight:800;">
                    ✅ ${isAr
                        ? `تم تحديد (${checkedBoxes.length}) من أصل (${allBoxes.length}) وحدات للتعاقد: ${selDisp}${selectedArea > 0 ? ` — إجمالي المساحة: ${selectedArea.toLocaleString()} م²` : ''} — الإجمالي المعلن: ${selectedSum.toLocaleString()} ر.س`
                        : `Selected (${checkedBoxes.length}) of (${allBoxes.length}) units: ${selDisp} — Combined Price: ${selectedSum.toLocaleString()} SAR`}
                </div>
                ${exclPart}
            `;
        }
    }

    const offerEl = document.getElementById('comp-offer-price');
    if (offerEl) {
        const curVal = parseFloat(offerEl.value || '0');
        if (selectedSum > 0) {
            offerEl.max = selectedSum;
            if (!offerEl.dataset.manualEdit || curVal <= 0 || curVal > selectedSum) {
                offerEl.value = selectedSum;
                delete offerEl.dataset.manualEdit;
            }
        } else {
            offerEl.value = '';
            offerEl.removeAttribute('max');
        }
        onOfferPriceInput(offerEl, false);
    } else {
        renderViewingReportFinancialPreview(selectedSum);
    }
}

/**
 * renderViewingReportFinancialPreview: عرض بطاقة الأثر المالي اللحظي لاختيار الوحدات على المبالغ المحصلة (الإيجار/العرض، السعي 2.5%، ضريبة القيمة المضافة 15%، والوفر مقارنة بكامل المعاينة).
 */
function renderViewingReportFinancialPreview(effectiveDealAmount) {
    const finEl = document.getElementById('comp-viewing-report-financial-preview');
    if (!finEl) return;
    const isAr = currentLang === 'ar';
    const inq = (window.currentViewingReportInqType || 'BUY').toUpperCase();
    const isRent = (inq === 'RENT');
    const amt = parseFloat(effectiveDealAmount || '0');
    if (!amt || amt <= 0) {
        finEl.style.display = 'none';
        finEl.innerHTML = '';
        return;
    }

    const fullInspected = parseFloat(window.currentTotalInspectedUnitsPrice || '0');
    const brokerage = Math.round(amt * 0.025 * 100) / 100;
    const vat = Math.round(brokerage * 0.15 * 100) / 100;
    const totalBrokerageWithVat = Math.round((brokerage + vat) * 100) / 100;
    const diffFromFull = fullInspected > amt ? Math.round((fullInspected - amt) * 100) / 100 : 0;

    finEl.style.display = 'block';
    if (isRent) {
        const semiAnnualInst = Math.round((amt / 2) * 100) / 100;
        finEl.innerHTML = `
            <div style="background:#ffffff; border:1px solid #fde047; border-radius:8px; padding:10px 12px; font-size:0.82em;">
                <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:6px; margin-bottom:8px;">
                    <strong style="color:#854d0e;">📊 ${isAr ? 'الأثر المباشر على المبالغ المحصلة في عقد الإيجار والفوترة:' : 'Live Impact on Collected Rental & Statutory Amounts:'}</strong>
                    ${diffFromFull > 0 ? `<span style="background:#fef3c7; color:#92400e; padding:2px 8px; border-radius:12px; font-weight:700;">${isAr ? `تخفيض عن كامل المعاينة: -${diffFromFull.toLocaleString()} ر.س` : `Reduced by -${diffFromFull.toLocaleString()} SAR`}</span>` : ''}
                </div>
                <div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(145px, 1fr)); gap:8px; text-align:center;">
                    <div style="background:#f8fafc; border:1px solid #e2e8f0; border-radius:6px; padding:6px;">
                        <div style="color:#64748b; font-size:0.9em;">${isAr ? 'الإيجار السنوي المحصل' : 'Annual Rent'}</div>
                        <div style="font-weight:800; color:#0f172a; font-size:1.05em;">${amt.toLocaleString()} ر.س</div>
                        <div style="color:#64748b; font-size:0.82em;">${isAr ? `(نصف سنوي: ${semiAnnualInst.toLocaleString()} × 2)` : `(Semi-annual: ${semiAnnualInst.toLocaleString()} × 2)`}</div>
                    </div>
                    <div style="background:#f8fafc; border:1px solid #e2e8f0; border-radius:6px; padding:6px;">
                        <div style="color:#64748b; font-size:0.9em;">${isAr ? 'سعي الوساطة (2.5%)' : 'Brokerage (2.5%)'}</div>
                        <div style="font-weight:800; color:#0369a1; font-size:1.05em;">${brokerage.toLocaleString()} ر.س</div>
                    </div>
                    <div style="background:#f8fafc; border:1px solid #e2e8f0; border-radius:6px; padding:6px;">
                        <div style="color:#64748b; font-size:0.9em;">${isAr ? 'ضريبة القيمة المضافة (15%)' : 'VAT (15%)'}</div>
                        <div style="font-weight:800; color:#7c3aed; font-size:1.05em;">${vat.toLocaleString()} ر.س</div>
                    </div>
                    <div style="background:#f0fdf4; border:1px solid #86efac; border-radius:6px; padding:6px;">
                        <div style="color:#166534; font-size:0.9em; font-weight:700;">${isAr ? 'إجمالي فاتورة السعي والضريبة' : 'Total Brokerage Invoice'}</div>
                        <div style="font-weight:900; color:#15803d; font-size:1.06em;">${totalBrokerageWithVat.toLocaleString()} ر.س</div>
                    </div>
                </div>
            </div>
        `;
    } else {
        const maxDeposit = Math.round(amt * 0.05 * 100) / 100;
        const rett = Math.round(amt * 0.05 * 100) / 100;
        finEl.innerHTML = `
            <div style="background:#ffffff; border:1px solid #fde047; border-radius:8px; padding:10px 12px; font-size:0.82em;">
                <div style="font-weight:700; color:#854d0e; margin-bottom:8px;">📊 ${isAr ? 'الأثر المالي على مبالغ الصفقة والرسوم النظامية:' : 'Financial Impact on Deal Amounts:'}</div>
                <div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(145px, 1fr)); gap:8px; text-align:center;">
                    <div style="background:#f8fafc; border:1px solid #e2e8f0; border-radius:6px; padding:6px;">
                        <div style="color:#64748b;">${isAr ? 'قيمة العرض للوحدات المختارة' : 'Offer Value'}</div>
                        <div style="font-weight:800; color:#0f172a;">${amt.toLocaleString()} ر.س</div>
                    </div>
                    <div style="background:#f8fafc; border:1px solid #e2e8f0; border-radius:6px; padding:6px;">
                        <div style="color:#64748b;">${isAr ? 'سقف العربون (5%)' : 'Max Deposit (5%)'}</div>
                        <div style="font-weight:800; color:#0369a1;">${maxDeposit.toLocaleString()} ر.س</div>
                    </div>
                    <div style="background:#f8fafc; border:1px solid #e2e8f0; border-radius:6px; padding:6px;">
                        <div style="color:#64748b;">${isAr ? 'السعي شمل الضريبة' : 'Brokerage + VAT'}</div>
                        <div style="font-weight:800; color:#15803d;">${totalBrokerageWithVat.toLocaleString()} ر.س</div>
                    </div>
                    <div style="background:#f8fafc; border:1px solid #e2e8f0; border-radius:6px; padding:6px;">
                        <div style="color:#64748b;">${isAr ? 'ضريبة التصرفات (5% بائع)' : 'RETT (5%)'}</div>
                        <div style="font-weight:800; color:#7c3aed;">${rett.toLocaleString()} ر.س</div>
                    </div>
                </div>
            </div>
        `;
    }
}

/**
 * onOfferPriceInput: فحص السعر المدخل للعرض مقارنةً بسعر الطرح المرجعي للوحدات المختارة وتحديث بطاقة الأثر المالي لحظياً.
 */
function onOfferPriceInput(inputEl, isUserTyping) {
    if (isUserTyping && inputEl) {
        inputEl.dataset.manualEdit = 'true';
    }
    const hintEl = document.getElementById('comp-offer-unit-hint');
    const val = parseFloat((inputEl && inputEl.value) || '0');
    const ceiling = window.currentViewingUnitPrice;
    const uCnt = (window.currentViewingUnitIds && window.currentViewingUnitIds.length) || 1;
    const isAr = currentLang === 'ar';
    if (hintEl) {
        if (ceiling && val > ceiling) {
            hintEl.style.display = 'block';
            hintEl.style.color = '#b91c1c';
            hintEl.innerHTML = isAr
                ? `⚠️ <strong>تنبيه:</strong> المبلغ المدخل (${Number(val).toLocaleString()} ريال) يتجاوز السعر المعلن للوحدات المختارة (${Number(ceiling).toLocaleString()} ريال)! الحد الأقصى المسموح به هو ${Number(ceiling).toLocaleString()} ريال.`
                : `⚠️ <strong>Warning:</strong> Proposed amount (${Number(val).toLocaleString()} SAR) exceeds selected unit(s) price (${Number(ceiling).toLocaleString()} SAR)!`;
            if (inputEl) inputEl.style.borderColor = '#ef4444';
        } else if (ceiling) {
            hintEl.style.display = 'block';
            hintEl.style.color = '#854d0e';
            hintEl.innerHTML = isAr
                ? `🏢 <strong>${uCnt > 1 ? `الوحدات المختارة (${uCnt} وحدات):` : 'الوحدة المختارة:'}</strong> #${window.currentViewingUnitNumber || ''} — <strong>السقف المعلن:</strong> ${Number(ceiling).toLocaleString()} ريال`
                : `🏢 <strong>${uCnt > 1 ? `Selected Units (${uCnt}):` : 'Selected Unit:'}</strong> #${window.currentViewingUnitNumber || ''} — <strong>Ceiling:</strong> ${Number(ceiling).toLocaleString()} SAR`;
            if (inputEl) inputEl.style.borderColor = '';
        } else {
            hintEl.style.display = 'none';
            if (inputEl) inputEl.style.borderColor = '';
        }
    }
    renderViewingReportFinancialPreview(val > 0 ? val : (ceiling || 0));
}

/**
 * toggleOfferConcessionsFields: إظهار أو إخفاء لوحة طلب التنازلات السعرية وشروط الدفع الخاصة المحالة لاعتماد المدير.
 */
function toggleOfferConcessionsFields(show) {
    const el = document.getElementById('comp-offer-concessions-fields');
    if (el) el.style.display = show ? 'block' : 'none';
    if (show) {
        const priceEl = document.getElementById('comp-concession-offer-price');
        const mainOfferVal = document.getElementById('comp-offer-price')?.value ? parseFloat(document.getElementById('comp-offer-price').value) : null;
        const buyerProposed = window.currentViewingOfferedPrice || mainOfferVal;
        if (priceEl) {
            if (!priceEl.value || priceEl.value === '0' || (window.currentViewingUnitPrice && parseFloat(priceEl.value) === window.currentViewingUnitPrice && buyerProposed && buyerProposed !== window.currentViewingUnitPrice)) {
                const defaultVal = buyerProposed || window.currentViewingUnitPrice || (window.currentExecutingOpp && window.currentExecutingOpp.expected_value) || '';
                if (defaultVal) {
                    priceEl.value = defaultVal;
                }
            }
            onConcessionPriceInput(priceEl);
        }
    }
}

/**
 * onConcessionPriceInput: حساب نسبة ومبلغ الخصم المطلوب لحظياً وتحديد ما إذا كان يتجاوز صلاحية الوسيط (5%).
 */
function onConcessionPriceInput(inputEl) {
    const badge = document.getElementById('comp-concession-discount-badge');
    const hint = document.getElementById('comp-concession-rule-hint');
    if (!badge) return;
    const val = parseFloat(inputEl.value || '0');
    const ceiling = window.currentViewingUnitPrice || (window.currentExecutingOpp && window.currentExecutingOpp.expected_value) || 0;
    const isAr = currentLang === 'ar';

    if (ceiling > 0 && val > 0) {
        if (val > ceiling) {
            badge.innerHTML = `<span style="color:#b91c1c;">⚠️ يتجاوز سعر الوحدة!</span>`;
            badge.style.background = '#fee2e2';
            badge.style.borderColor = '#fca5a5';
            inputEl.style.borderColor = '#ef4444';
            if (hint) {
                hint.innerHTML = isAr 
                    ? `❌ العرض المقترح (${Number(val).toLocaleString()} ريال) لا يمكن أن يتجاوز السعر المطلوب (${Number(ceiling).toLocaleString()} ريال).`
                    : `❌ Proposed offer cannot exceed asking price.`;
            }
        } else {
            const discountAmt = ceiling - val;
            const discountPct = (((ceiling - val) / ceiling) * 100).toFixed(1);
            const exceedsThreshold = Number(discountPct) > 5.0;

            badge.innerHTML = `
                <span style="color:${exceedsThreshold ? '#b91c1c' : '#15803d'};">
                    ${discountPct}% ${exceedsThreshold ? (isAr ? '⚠️ تتطلب اعتماد المدير (> 5%)' : '⚠️ Requires Approval (> 5%)') : (isAr ? '✓ ضمن صلاحية الوسيط (≤ 5%)' : '✓ Within Agent Authority')}
                </span>
            `;
            badge.style.background = exceedsThreshold ? '#fee2e2' : '#dcfce7';
            badge.style.borderColor = exceedsThreshold ? '#fca5a5' : '#86efac';
            inputEl.style.borderColor = '';

            const priceDiscBox = document.querySelector('input[name="concession_type"][value="PRICE_DISCOUNT"]');
            if (priceDiscBox && exceedsThreshold) {
                priceDiscBox.checked = true;
            }

            if (hint) {
                hint.innerHTML = isAr
                    ? `ℹ️ سعر الوحدة المطلوب: <strong>${Number(ceiling).toLocaleString()} ريال</strong> | قيمة الخصم: <strong>${Number(discountAmt).toLocaleString()} ريال (${discountPct}%)</strong>.`
                    : `ℹ️ Asking price: <strong>${Number(ceiling).toLocaleString()} SAR</strong> | Discount: <strong>${Number(discountAmt).toLocaleString()} SAR (${discountPct}%)</strong>.`;
            }
        }
    } else {
        badge.textContent = '-- %';
        badge.style.background = '#f8fafc';
        badge.style.borderColor = '#cbd5e1';
        inputEl.style.borderColor = '';
    }

    // Sync deposit and installments live when price changes
    const depInput = document.getElementById('comp-concession-deposit-amount');
    if (depInput && (!depInput.value || parseFloat(depInput.value) <= 0 || depInput.dataset.autoTracked === 'true')) {
        if (val > 0) {
            depInput.value = Math.round(val * 0.05);
            depInput.dataset.autoTracked = 'true';
        }
    }
    onConcessionDepositInput();
    recalcConcessionCommission();
    recalcConcessionInstallments();
}

// --- Concession Checkbox Change & Subsections Handler ---
/**
 * onConcessionTypeChange: تبديل الحقول المطلوبة حسب نوع التسهيلات أو التنازلات المطلوبة في العرض.
 */
function onConcessionTypeChange(checkbox) {
    const val = checkbox.value;
    const checked = checkbox.checked;

    if (val === 'PAYMENT_SCHEDULE') {
        const sec = document.getElementById('comp-concession-installments-section');
        if (sec) sec.style.display = checked ? 'block' : 'none';
        if (checked) {
            const price = parseFloat(document.getElementById('comp-concession-offer-price')?.value || '0');
            const depInp = document.getElementById('comp-concession-deposit-amount');
            if (depInp && (!depInp.value || parseFloat(depInp.value) <= 0) && price > 0) {
                depInp.value = Math.round(price * 0.05);
                depInp.dataset.autoTracked = 'true';
            }
            onConcessionDepositInput();
            const tbody = document.getElementById('comp-concession-installments-tbody');
            if (tbody && tbody.children.length === 0) {
                // Populate smart default: 2 cashier checks (Conveyance & 45-day deferred)
                const remaining = price > 0 ? (price - parseFloat(depInp?.value || '0')) : 0;
                const half1 = Math.round(remaining / 2);
                const half2 = remaining - half1;
                addConcessionInstallmentRow('شيك مصرفي مصدق لدى مجلس الإفراغ العقاري', 'CASHIER_CHECK', 'AT_CONVEYANCE', 0, half1);
                addConcessionInstallmentRow('شيك مصرفي مصدق مؤجل بعد الإفراغ (مهلة 45 يوماً)', 'CASHIER_CHECK', 'DAYS_AFTER', 45, half2);
            }
            recalcConcessionInstallments();
        }
    } else if (val === 'DEPOSIT_EXTENSION') {
        const sec = document.getElementById('comp-concession-deposit-extension-section');
        if (sec) sec.style.display = checked ? 'block' : 'none';
    } else if (val === 'COMMISSION_DISCOUNT') {
        const sec = document.getElementById('comp-concession-commission-section');
        if (sec) sec.style.display = checked ? 'block' : 'none';
        if (checked) recalcConcessionCommission();
    }
}

/**
 * onConcessionDepositInput: التحقق من نسبة ومبلغ العربون المقدم ضمن شروط التفاوض (بحد أقصى 5% نظاماً في البيع).
 */
function onConcessionDepositInput() {
    const price = parseFloat(document.getElementById('comp-concession-offer-price')?.value || '0');
    const depInp = document.getElementById('comp-concession-deposit-amount');
    const badge = document.getElementById('comp-concession-deposit-pct-badge');
    if (!depInp) return;
    const depVal = parseFloat(depInp.value || '0');
    if (price > 0 && depVal > 0) {
        const pct = ((depVal / price) * 100).toFixed(1);
        if (badge) badge.textContent = `${pct}% من العرض`;
    } else if (badge) {
        badge.textContent = `5.0% من العرض`;
    }
    recalcConcessionInstallments();
}

/**
 * recalcConcessionCommission: احتساب عمولة السعي (بحد أقصى 2.5%) وضريبة القيمة المضافة (15%) على السعر التفاوضي.
 */
function recalcConcessionCommission() {
    const price = parseFloat(document.getElementById('comp-concession-offer-price')?.value || '0');
    const rateInp = document.getElementById('comp-concession-comm-rate');
    const amtInp = document.getElementById('comp-concession-comm-amount');
    if (!rateInp || !amtInp) return;
    const rate = parseFloat(rateInp.value || '0');
    if (price > 0 && rate > 0) {
        amtInp.value = Math.round(price * (rate / 100));
    } else {
        amtInp.value = '0';
    }
}

/**
 * addConcessionInstallmentRow: إضافة دفعة جديدة إلى جدول الدفعات المقترح في عرض التفاوض.
 */
function addConcessionInstallmentRow(name = '', method = 'CASHIER_CHECK', timingType = 'AT_CONVEYANCE', daysAfter = 0, amount = 0) {
    const tbody = document.getElementById('comp-concession-installments-tbody');
    if (!tbody) return;
    const rowCount = tbody.children.length + 1;
    const tr = document.createElement('tr');
    tr.className = 'comp-conc-inst-row';
    tr.innerHTML = `
        <td style="padding:6px 8px; border-bottom:1px solid #e2e8f0; font-weight:700; color:#475569; text-align:center;">#${rowCount}</td>
        <td style="padding:6px 8px; border-bottom:1px solid #e2e8f0;">
            <input type="text" class="search-input conc-inst-name" value="${name || (rowCount === 1 ? 'شيك مجلس الإفراغ العقاري' : 'شيك مؤجل بعد الإفراغ')}" placeholder="مسمى الدفعة" style="width:100%; font-size:0.84em; font-weight:600; padding:4px 8px;">
        </td>
        <td style="padding:6px 8px; border-bottom:1px solid #e2e8f0;">
            <select class="search-input conc-inst-method" style="width:100%; font-size:0.84em; padding:4px 6px;">
                <option value="CASHIER_CHECK" ${method === 'CASHIER_CHECK' ? 'selected' : ''}>شيك مصرفي مصدق</option>
                <option value="BANK_TRANSFER" ${method === 'BANK_TRANSFER' ? 'selected' : ''}>تحويل بنكي</option>
                <option value="POS" ${method === 'POS' ? 'selected' : ''}>نقاط بيع / مدى</option>
            </select>
        </td>
        <td style="padding:6px 8px; border-bottom:1px solid #e2e8f0;">
            <div style="display:flex; gap:4px; align-items:center;">
                <select class="search-input conc-inst-timing-type" style="flex:1; font-size:0.82em; padding:4px 6px;" onchange="onConcTimingTypeChange(this)">
                    <option value="AT_CONVEYANCE" ${timingType === 'AT_CONVEYANCE' ? 'selected' : ''}>لدى مجلس الإفراغ</option>
                    <option value="DAYS_AFTER" ${timingType === 'DAYS_AFTER' ? 'selected' : ''}>بعد مهلة (أيام)</option>
                    <option value="DATE" ${timingType === 'DATE' ? 'selected' : ''}>تاريخ محدد</option>
                </select>
                <input type="number" class="search-input conc-inst-days" value="${daysAfter || (timingType === 'DAYS_AFTER' ? 45 : 0)}" placeholder="أيام" style="width:55px; font-size:0.82em; padding:4px 4px; display:${timingType === 'DAYS_AFTER' ? 'block' : 'none'};" title="عدد الأيام بعد الإفراغ" oninput="recalcConcessionInstallments()">
            </div>
        </td>
        <td style="padding:6px 8px; border-bottom:1px solid #e2e8f0;">
            <input type="number" class="search-input conc-inst-amount" value="${amount || 0}" style="width:100%; font-size:0.85em; font-weight:700; color:#0f172a; padding:4px 8px;" oninput="recalcConcessionInstallments()">
        </td>
        <td style="padding:6px 8px; border-bottom:1px solid #e2e8f0; font-size:0.8em; color:#64748b; font-weight:600; text-align:center;">
            <span class="conc-inst-pct-badge">-- %</span>
        </td>
        <td style="padding:6px 8px; border-bottom:1px solid #e2e8f0; text-align:center;">
            <button type="button" class="btn btn-outline" style="color:#ef4444; border-color:#fca5a5; padding:2px 6px; font-size:0.75em; height:auto;" onclick="removeConcessionInstallmentRow(this)" title="حذف الدفعة">✕</button>
        </td>
    `;
    tbody.appendChild(tr);
    recalcConcessionInstallments();
}

/**
 * onConcTimingTypeChange: تبديل طريقة استحقاق الدفعة بين تاريخ محدد أو حدث تعاقدي (مثل الإفراغ أو التسليم).
 */
function onConcTimingTypeChange(sel) {
    const tr = sel.closest('tr');
    if (!tr) return;
    const daysInp = tr.querySelector('.conc-inst-days');
    if (daysInp) {
        daysInp.style.display = (sel.value === 'DAYS_AFTER') ? 'block' : 'none';
        if (sel.value === 'DAYS_AFTER' && (!daysInp.value || daysInp.value === '0')) {
            daysInp.value = '45';
        }
    }
}

/**
 * removeConcessionInstallmentRow: حذف دفعة من جدول دفعات التفاوض وإعادة احتساب المجموع.
 */
function removeConcessionInstallmentRow(btn) {
    const tr = btn.closest('tr');
    if (tr) tr.remove();
    const tbody = document.getElementById('comp-concession-installments-tbody');
    if (tbody) {
        Array.from(tbody.children).forEach((r, idx) => {
            r.children[0].textContent = `#${idx + 1}`;
        });
    }
    recalcConcessionInstallments();
}

/**
 * recalcConcessionInstallments: مطابقة مجموع دفعات التفاوض مع قيمة العرض الصافية وتنبيه المستخدم لأي فرق.
 */
function recalcConcessionInstallments() {
    const price = parseFloat(document.getElementById('comp-concession-offer-price')?.value || '0');
    const depVal = parseFloat(document.getElementById('comp-concession-deposit-amount')?.value || '0');
    const totalEl = document.getElementById('comp-conc-val-total');
    const schedEl = document.getElementById('comp-conc-val-scheduled');
    const diffEl = document.getElementById('comp-conc-val-diff');
    const badgeEl = document.getElementById('comp-conc-val-badge');
    if (!totalEl || !schedEl || !diffEl || !badgeEl) return;

    let instSum = 0;
    const rows = document.querySelectorAll('.comp-conc-inst-row');
    rows.forEach(r => {
        const amtInp = r.querySelector('.conc-inst-amount');
        const amt = parseFloat(amtInp?.value || '0');
        instSum += amt;
        const pctBadge = r.querySelector('.conc-inst-pct-badge');
        if (pctBadge && price > 0) {
            pctBadge.textContent = `${((amt / price) * 100).toFixed(1)}%`;
        }
    });

    const scheduledTotal = depVal + instSum;
    const diff = price - scheduledTotal;

    totalEl.textContent = `${price.toLocaleString()} SAR`;
    schedEl.textContent = `${scheduledTotal.toLocaleString()} SAR`;
    diffEl.textContent = `${Math.abs(diff).toLocaleString()} SAR`;
    diffEl.style.color = Math.abs(diff) <= 1 ? '#15803d' : '#ea580c';

    if (price > 0 && Math.abs(diff) <= 1) {
        badgeEl.innerHTML = `<span style="color:#15803d; font-weight:700; background:#dcfce7; border:1px solid #86efac; padding:2px 8px; border-radius:12px;">✓ جدول الدفعات مطابق تماماً (100%)</span>`;
    } else if (diff > 0) {
        badgeEl.innerHTML = `<span style="color:#b45309; font-weight:700; background:#fef3c7; border:1px solid #fde68a; padding:2px 8px; border-radius:12px;">⚠️ متبقي لم يوزع: ${diff.toLocaleString()} ريال</span>`;
    } else {
        badgeEl.innerHTML = `<span style="color:#b91c1c; font-weight:700; background:#fee2e2; border:1px solid #fca5a5; padding:2px 8px; border-radius:12px;">❌ تجاوز إجمالي العرض بمقدار: ${Math.abs(diff).toLocaleString()} ريال</span>`;
    }
}

// --- Stage 6: Tenancy Terms & Ejar Agreement Automation ---
/**
 * toggleTenancyTermsFields: إظهار أو إخفاء نموذج شروط عقد الإيجار الموحد (إيجار) وجدول دفعاته.
 */
function toggleTenancyTermsFields(show) {
    const el = document.getElementById('comp-tenancy-terms-fields');
    if (el) el.style.display = show ? 'block' : 'none';
    if (show) {
        // If start date not set, set to today
        const sEl = document.getElementById('comp-tenancy-start-date');
        if (sEl && !sEl.value) {
            const todayStr = new Date().toISOString().substring(0, 10);
            sEl.value = todayStr;
            autoSetTenancyOneYear();
        }
        // Pre-fill rent if available and empty
        const rEl = document.getElementById('comp-tenancy-rent');
        if (rEl && (!rEl.value || rEl.value === '0')) {
            const defaultRent = window.currentViewingUnitPrice || (window.currentExecutingOpp && window.currentExecutingOpp.expected_value) || 36000;
            rEl.value = defaultRent;
        }
        const depEl = document.getElementById('comp-tenancy-deposit');
        if (depEl && (!depEl.value || depEl.value === '0')) {
            const rVal = parseFloat(rEl?.value || '36000');
            depEl.value = Math.round(rVal * 0.05) || 2000;
        }
        // If table is empty, generate initial installments
        const tbody = document.getElementById('comp-installments-tbody');
        if (tbody && tbody.children.length === 0) {
            generateLiveInstallmentsSchedule();
        }
    }
}

/**
 * autoSetTenancyOneYear: ضبط مدة عقد الإيجار تلقائياً لسنة ميلادية كاملة بدءاً من اليوم أو تاريخ البداية المحدد.
 */
function autoSetTenancyOneYear() {
    const sEl = document.getElementById('comp-tenancy-start-date');
    const eEl = document.getElementById('comp-tenancy-end-date');
    if (!sEl || !sEl.value || !eEl) return;
    const sDate = new Date(sEl.value);
    if (isNaN(sDate.getTime())) return;
    // 1 full calendar year minus 1 day
    const eDate = new Date(sDate);
    eDate.setFullYear(eDate.getFullYear() + 1);
    eDate.setDate(eDate.getDate() - 1);
    eEl.value = eDate.toISOString().substring(0, 10);
}

/**
 * autoCalculateTenancyEndDate: حساب تاريخ نهاية عقد الإيجار تلقائياً عند تغيير تاريخ بداية العقد.
 */
function autoCalculateTenancyEndDate() {
    autoSetTenancyOneYear();
    generateLiveInstallmentsSchedule();
}

/**
 * generateLiveInstallmentsSchedule: توليد جدول أقساط الإيجار آلياً حسب دورية السداد المختارة (سنوي، نصف سنوي، ربع سنوي، شهري).
 */
function generateLiveInstallmentsSchedule() {
    const rEl = document.getElementById('comp-tenancy-rent');
    const sEl = document.getElementById('comp-tenancy-start-date');
    const freqEl = document.getElementById('comp-tenancy-frequency');
    const tbody = document.getElementById('comp-installments-tbody');
    if (!tbody) return;

    const totalRent = parseFloat(rEl?.value || '0');
    const startDateStr = sEl?.value || new Date().toISOString().substring(0, 10);
    const freq = freqEl?.value || 'SEMI_ANNUAL';

    let count = 2;
    let monthInterval = 6;
    if (freq === 'ANNUAL') {
        count = 1;
        monthInterval = 0;
    } else if (freq === 'SEMI_ANNUAL') {
        count = 2;
        monthInterval = 6;
    } else if (freq === 'QUARTERLY') {
        count = 4;
        monthInterval = 3;
    } else if (freq === 'MONTHLY') {
        count = 12;
        monthInterval = 1;
    }

    tbody.innerHTML = '';
    const startDate = new Date(startDateStr);
    const baseAmount = count > 0 ? Math.floor(totalRent / count) : totalRent;
    let allocated = 0;

    for (let i = 0; i < count; i++) {
        const due = new Date(startDate);
        if (i > 0 && monthInterval > 0) {
            due.setMonth(due.getMonth() + (i * monthInterval));
        }
        const dueStr = !isNaN(due.getTime()) ? due.toISOString().substring(0, 10) : startDateStr;
        const amt = (i === count - 1) ? (totalRent - allocated) : baseAmount;
        allocated += amt;
        addCustomInstallmentRow(dueStr, amt, i + 1);
    }
    validateInstallmentsSum();
}

/**
 * addCustomInstallmentRow: إضافة قسط إيجاري مخصص يدوياً إلى جدول الدفعات.
 */
function addCustomInstallmentRow(dueDate = '', amount = 0, idx = null) {
    const tbody = document.getElementById('comp-installments-tbody');
    if (!tbody) return;
    const rowCount = tbody.children.length + 1;
    const rowNum = idx || rowCount;
    const tr = document.createElement('tr');
    tr.className = 'comp-installment-row';
    tr.innerHTML = `
        <td style="padding:6px 10px; border-bottom:1px solid #e2e8f0; font-weight:700; color:#475569;">#${rowNum}</td>
        <td style="padding:6px 10px; border-bottom:1px solid #e2e8f0;">
            <input type="date" class="search-input inst-due-date" value="${dueDate}" style="width:100%; font-size:0.85em; padding:4px 8px;" onchange="validateInstallmentsSum()">
        </td>
        <td style="padding:6px 10px; border-bottom:1px solid #e2e8f0;">
            <input type="number" class="search-input inst-amount" value="${amount}" style="width:100%; font-size:0.85em; font-weight:700; color:#0f172a; padding:4px 8px;" oninput="validateInstallmentsSum()">
        </td>
        <td style="padding:6px 10px; border-bottom:1px solid #e2e8f0; text-align:center;">
            <button type="button" class="btn btn-outline" style="color:#ef4444; border-color:#fca5a5; padding:2px 6px; font-size:0.75em; height:auto;" onclick="removeCustomInstallmentRow(this)" title="حذف الدفعة">✕</button>
        </td>
    `;
    tbody.appendChild(tr);
    validateInstallmentsSum();
}

/**
 * removeCustomInstallmentRow: حذف قسط إيجاري من الجدول وإعادة التحقق من الإجمالي.
 */
function removeCustomInstallmentRow(btn) {
    const tr = btn.closest('tr');
    if (tr) tr.remove();
    // Re-index remaining rows
    const rows = document.querySelectorAll('.comp-installment-row');
    rows.forEach((r, idx) => {
        const cell = r.children[0];
        if (cell) cell.textContent = `#${idx + 1}`;
    });
    validateInstallmentsSum();
}

/**
 * validateInstallmentsSum: التحقق من تطابق مجموع الأقساط الإيجارية مع قيمة الإيجار السنوي المتفق عليها.
 */
function validateInstallmentsSum() {
    const rEl = document.getElementById('comp-tenancy-rent');
    const totalDisp = document.getElementById('comp-installments-total-disp');
    const statusDisp = document.getElementById('comp-installments-match-status');
    const badge = document.getElementById('comp-installments-validation-badge');
    if (!totalDisp || !statusDisp) return;

    const totalRent = parseFloat(rEl?.value || '0');
    const amtInputs = document.querySelectorAll('.inst-amount');
    let sum = 0;
    amtInputs.forEach(inp => {
        sum += parseFloat(inp.value || '0');
    });
    sum = Math.round(sum * 100) / 100;
    totalDisp.textContent = Number(sum).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 });

    const diff = Math.abs(sum - totalRent);
    const isAr = currentLang === 'ar';
    if (diff < 0.01 && totalRent > 0) {
        statusDisp.innerHTML = isAr ? '✓ مطابق تماماً للقيمة السنوية' : '✓ Matches annual rent';
        statusDisp.style.color = '#15803d';
        badge.style.background = '#f0fdf4';
        badge.style.borderColor = '#86efac';
    } else if (sum < totalRent) {
        const rem = totalRent - sum;
        statusDisp.innerHTML = isAr ? `⚠️ متبقي ${Number(rem).toLocaleString()} ريال لم يوزع على الأقساط` : `⚠️ Under-allocated by ${Number(rem).toLocaleString()} SAR`;
        statusDisp.style.color = '#b45309';
        badge.style.background = '#fffbeb';
        badge.style.borderColor = '#fde68a';
    } else {
        const over = sum - totalRent;
        statusDisp.innerHTML = isAr ? `⚠️ مجموع الأقساط يتجاوز القيمة السنوية بـ ${Number(over).toLocaleString()} ريال` : `⚠️ Over-allocated by ${Number(over).toLocaleString()} SAR`;
        statusDisp.style.color = '#b91c1c';
        badge.style.background = '#fef2f2';
        badge.style.borderColor = '#fca5a5';
    }
}

/**
 * populateCommissionSettlementFields: جلب وعرض معادلة احتساب عمولة الوسيط وتواريخ تحصيل السعي والحسابات البنكية لتدقيق الموظف المالي.
 */
async function populateCommissionSettlementFields(t, taskLead, taskOpp, taskId) {
    const isAr = currentLang === 'ar';
    const breakdownEl = document.getElementById('comp-comm-audit-breakdown');
    const netCommEl = document.getElementById('comp-comm-net-amount');
    const payoutDateEl = document.getElementById('comp-comm-payout-date');
    const bankNameEl = document.getElementById('comp-comm-bank-name');
    const ibanEl = document.getElementById('comp-comm-iban');
    const falEl = document.getElementById('comp-comm-fal-no');
    const jrnEl = document.getElementById('comp-comm-journal-ref');

    const todayIso = new Date().toISOString().substring(0, 10);
    if (payoutDateEl) payoutDateEl.value = todayIso;
    if (falEl && !falEl.value) falEl.value = '1200018890';
    if (bankNameEl && !bankNameEl.value) bankNameEl.value = 'مصرف الراجحي';
    if (ibanEl && !ibanEl.value) ibanEl.value = 'SA0380000000608010167519';
    if (jrnEl) jrnEl.value = 'JV-' + (taskId ? taskId.replace('task-', '') : '2026');

    const qs = [];
    if (t && t.opportunity_id) qs.push(`opportunity_id=${encodeURIComponent(t.opportunity_id)}`);
    else if (t && t.lead_id) qs.push(`lead_id=${encodeURIComponent(t.lead_id)}`);
    const param = qs.join('&');

    try {
        const [commRes, invRes, conRes] = await Promise.all([
            param ? apiRequest(`${API_BASE}/api/v1/commissions?${param}`).catch(() => null) : Promise.resolve(null),
            param ? apiRequest(`${API_BASE}/api/v1/invoices?${param}`).catch(() => null) : Promise.resolve(null),
            param ? apiRequest(`${API_BASE}/api/v1/contracts?${param}`).catch(() => null) : Promise.resolve(null)
        ]);
        const comms = (commRes && commRes.data) || [];
        const invs = (invRes && invRes.data) || [];
        const cons = (conRes && conRes.data) || [];
        const cm = comms[0] || null;
        const con = cons[0] || null;
        const custInv = invs.find(i => i.payer_type === 'CUSTOMER') || null;

        let calculatedComm = '';
        if (cm && cm.amount != null) {
            calculatedComm = Number(cm.amount).toFixed(2);
        } else {
            const titleMatch = (t && t.title ? t.title : '').match(/([\d,]+(\.\d{1,2})?)\s*ر\.س/);
            if (titleMatch) calculatedComm = titleMatch[1].replace(/,/g, '');
        }
        if (netCommEl && calculatedComm) netCommEl.value = calculatedComm;
        if (con && con.bank_name && bankNameEl && !bankNameEl.dataset.edited) bankNameEl.value = con.bank_name;

        if (breakdownEl) {
            if (cm) {
                const dealVal = Number(cm.gross_deal_value || (con && con.contract_value) || 0);
                const grossBrok = Number(cm.gross_brokerage_amount || (dealVal * 0.025));
                const vatAmt = Number(cm.gov_fees_deducted || (grossBrok * 0.15));
                const netBase = Number(cm.net_commission_base || grossBrok);
                const ratePct = Number(cm.rate || 0);
                const netPayable = Number(cm.amount || 0);
                const conDate = (con && (con.signed_at || con.start_date)) ? String(con.signed_at || con.start_date).substring(0, 10) : todayIso;
                const invPaid = custInv && custInv.status === 'PAID';
                const invPaidDate = (custInv && custInv.paid_at) ? String(custInv.paid_at).substring(0, 10) : '--';
                const invBadge = custInv
                    ? (invPaid
                        ? `<span style="background:#dcfce7; color:#166534; padding:2px 8px; border-radius:4px; font-weight:700;">✅ فاتورة السعي (${custInv.invoice_number}) محصّلة بتاريخ ${invPaidDate} (${Number(custInv.total_amount).toLocaleString()} ر.س)</span>`
                        : `<span style="background:#fee2e2; color:#991b1b; padding:2px 8px; border-radius:4px; font-weight:700;">⏳ تنبيه: فاتورة السعي (${custInv.invoice_number} — ${Number(custInv.total_amount).toLocaleString()} ر.س) غير محصّلة بعد!</span>`)
                    : `<span style="color:#64748b;">لا توجد فاتورة سعي مرتبطة</span>`;

                breakdownEl.innerHTML = `
                    <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:6px; padding-bottom:8px; border-bottom:1px dashed #fde68a; margin-bottom:8px;">
                        <div>
                            <span class="id-badge">${cm.commission_id}</span>
                            <strong style="color:#0f172a; margin-inline-start:6px;">👤 الوسيط المستحق: ${cm.user_name || cm.user_id}</strong>
                            <span style="color:#64748b; margin-inline-start:8px;">| 📜 العقد: <strong>${cm.contract_number || cm.contract_id}</strong> (تاريخ العقد: ${conDate})</span>
                        </div>
                        <div>${invBadge}</div>
                    </div>
                    <div style="font-size:0.88em; color:#334155; margin-bottom:8px;">
                        🏢 <strong>الوحدات المشمولة بالعقد:</strong> ${cm.unit_number || (con && con.unit_number) || window.currentViewingUnitNumber || '--'}
                        <span style="margin-inline-start:10px;">| 🏷️ <strong>نوع العملية:</strong> ${cm.commission_type === 'RENT' ? 'إيجار عقاري' : 'بيع عقاري'} (${cm.compensation_type || 'COMMISSION'})</span>
                    </div>
                    <div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(150px, 1fr)); gap:8px; background:#fffbeb; border:1px solid #fef08a; border-radius:6px; padding:8px 10px; text-align:center;">
                        <div>
                            <div style="font-size:0.78em; color:#64748b;">إجمالي قيمة العقد</div>
                            <div style="font-weight:800; color:#0f172a;">${dealVal.toLocaleString()} ر.س</div>
                        </div>
                        <div>
                            <div style="font-size:0.78em; color:#64748b;">سعي المنشأة النظامي (2.5%)</div>
                            <div style="font-weight:800; color:#0369a1;">${grossBrok.toLocaleString()} ر.س <span style="font-size:0.8em; font-weight:600; color:#64748b;">(+ضريبة ${vatAmt.toLocaleString()})</span></div>
                        </div>
                        <div>
                            <div style="font-size:0.78em; color:#64748b;">وعاء العمولة × نسبة الوسيط</div>
                            <div style="font-weight:800; color:#7c3aed;">${netBase.toLocaleString()} × ${ratePct}%</div>
                        </div>
                        <div style="background:#dcfce7; border-radius:6px; padding:2px 6px;">
                            <div style="font-size:0.78em; color:#166534; font-weight:700;">صافي عمولة الوسيط المستحقة</div>
                            <div style="font-weight:900; color:#15803d; font-size:1.08em;">${netPayable.toLocaleString()} ر.س</div>
                        </div>
                    </div>
                    ${cm.calculation_notes ? `<div style="margin-top:6px; font-size:0.82em; color:#78350f;">📌 <strong>أساس الاحتساب:</strong> ${cm.calculation_notes}</div>` : ''}
                `;
            } else {
                breakdownEl.innerHTML = `<div style="color:#92400e;">ℹ️ لم يُعثر على سجل عمولة مفصل مرتبط مباشرة، يرجى مراجعة قيمة العمولة في الحقل أدناه قبل الاعتماد.</div>`;
            }
        }
    } catch (e) {
        if (breakdownEl) breakdownEl.innerHTML = `<div style="color:#b91c1c;">تعذر جلب بيانات العمولة التفصيلية: ${e.message || e}</div>`;
    }
}

/**
 * populateHandoverProtocolFields: تجهيز بيانات محضر الفحص الفني وتسليم الوحدات العقارية والمفاتيح للعميل/المستأجر.
 */
async function populateHandoverProtocolFields(t, taskLead, taskOpp) {
    const summaryEl = document.getElementById('comp-handover-context-summary');
    const hDateEl = document.getElementById('comp-handover-date');
    const keysEl = document.getElementById('comp-handover-keys-count');

    const todayIso = new Date().toISOString().substring(0, 10);
    if (hDateEl) hDateEl.value = todayIso;
    const bundleCnt = (window.currentViewingUnitIds && window.currentViewingUnitIds.length) || 1;
    if (keysEl) keysEl.value = Math.max(2, bundleCnt * 2);

    const qs = [];
    if (t && t.opportunity_id) qs.push(`opportunity_id=${encodeURIComponent(t.opportunity_id)}`);
    else if (t && t.lead_id) qs.push(`lead_id=${encodeURIComponent(t.lead_id)}`);
    const param = qs.join('&');

    if (summaryEl) {
        try {
            const [conRes, invRes] = await Promise.all([
                param ? apiRequest(`${API_BASE}/api/v1/contracts?${param}`).catch(() => null) : Promise.resolve(null),
                param ? apiRequest(`${API_BASE}/api/v1/invoices?${param}`).catch(() => null) : Promise.resolve(null)
            ]);
            const con = (conRes && conRes.data && conRes.data[0]) || null;
            const invs = (invRes && invRes.data) || [];
            const unpaid = invs.filter(i => i.status !== 'PAID' && i.status !== 'CANCELLED');
            const feeBadge = unpaid.length === 0
                ? `<span style="background:#dcfce7; color:#166534; padding:2px 8px; border-radius:4px; font-weight:700;">✅ كافة الفواتير والرسوم النظامية مسددة — جاهز للتسليم</span>`
                : `<span style="background:#fee2e2; color:#991b1b; padding:2px 8px; border-radius:4px; font-weight:700;">⚠️ توجد (${unpaid.length}) فاتورة رسوم نظامية غير مسددة؛ يلزم سدادها قبل إغلاق التسليم</span>`;
            const unitsDisp = (con && con.unit_number) || window.currentViewingUnitNumber || '--';
            const conNum = (con && con.contract_number) || '--';
            const custName = (con && con.customer_name) || (t && t.customer_name) || '--';

            summaryEl.innerHTML = `
                <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
                    <div>
                        <strong>📜 العقد:</strong> <span class="id-badge">${conNum}</span>
                        <span style="margin-inline-start:10px;"><strong>👤 المستلم:</strong> ${custName}</span>
                        <span style="margin-inline-start:10px;"><strong>🏢 الوحدات المسلمة:</strong> ${unitsDisp}</span>
                    </div>
                    <div>${feeBadge}</div>
                </div>
            `;
        } catch (_) {
            summaryEl.innerHTML = `<strong>🏢 الوحدات المشمولة بالتسليم:</strong> ${window.currentViewingUnitNumber || '--'}`;
        }
    }
}

/**
 * onTenancyMultiUnitToggle: تحديث إجمالي الإيجار السنوي وجدول الدفعات تلقائياً عند تحديد/إلغاء وحدات في عقد الإيجار الموحد.
 */
function onTenancyMultiUnitToggle() {
    const isAr = currentLang === 'ar';
    const checked = Array.from(document.querySelectorAll('input[name="comp_tenancy_unit_multi"]:checked'));
    const rentEl = document.getElementById('comp-tenancy-rent');
    const summaryEl = document.getElementById('comp-tenancy-multi-summary');
    let sumRent = 0;
    let sumArea = 0;
    const nums = [];
    checked.forEach(cb => {
        sumRent += parseFloat(cb.dataset.unitRent || '0');
        sumArea += parseFloat(cb.dataset.unitArea || '0');
        if (cb.dataset.unitNumber) nums.push('#' + cb.dataset.unitNumber);
    });
    if (rentEl && sumRent > 0) {
        rentEl.value = sumRent;
        if (typeof generateLiveInstallmentsSchedule === 'function') {
            generateLiveInstallmentsSchedule();
        }
    }
    if (summaryEl) {
        summaryEl.innerHTML = checked.length > 0
            ? (isAr
                ? `✅ إجمالي العقد الموحد لعدد (${checked.length}) وحدات (${nums.join('، ')}) — المساحة الإجمالية: ${sumArea.toLocaleString()} م² — الإيجار السنوي المجمّع: ${sumRent.toLocaleString()} ر.س`
                : `✅ Unified contract total for (${checked.length}) units (${nums.join(', ')}) — Total Area: ${sumArea.toLocaleString()} m² — Combined Annual Rent: ${sumRent.toLocaleString()} SAR`)
            : `⚠️ ${isAr ? 'يرجى تحديد وحدة واحدة على الأقل ضمن العقد.' : 'Please select at least one unit.'}`;
    }
}

/**
 * shareTenancyDraftWhatsApp: توليد نص مسودة بنود عقد الإيجار الموحد ونسخه للحافظة مع فتح محادثة واتساب مع العميل.
 */
function shareTenancyDraftWhatsApp() {
    const isAr = currentLang === 'ar';
    const t = window.currentExecutingTask;
    const opp = window.currentExecutingOpp;
    const lead = window.currentExecutingLead;

    const custName = (t && t.customer_name) || (opp && opp.customer_name) || (lead && lead.customer_name) || 'العميل الفاضل';
    const mobile = (lead && lead.mobile) || (opp && opp.customer_mobile) || '';
    const checkedTenUnits = Array.from(document.querySelectorAll('input[name="comp_tenancy_unit_multi"]:checked'));
    const unitNumber = checkedTenUnits.length > 1
        ? `${checkedTenUnits.map(cb => '#' + (cb.dataset.unitNumber || cb.value)).join('، ')} (${checkedTenUnits.length} وحدات بعقد موحد)`
        : (window.currentViewingUnitNumber || (opp && opp.unit_number) || 'الوحدة العقارية');
    const rentVal = document.getElementById('comp-tenancy-rent')?.value || '0';
    const depVal = document.getElementById('comp-tenancy-deposit')?.value || '0';
    const sDate = document.getElementById('comp-tenancy-start-date')?.value || '--';
    const eDate = document.getElementById('comp-tenancy-end-date')?.value || '--';
    const freq = document.getElementById('comp-tenancy-frequency')?.value || 'SEMI_ANNUAL';
    const ejarNum = document.getElementById('comp-ejar-contract-num')?.value || 'قيد الإصدار';
    const cType = document.getElementById('comp-tenancy-type')?.value === 'COMMERCIAL' ? 'عقد تجاري' : 'عقد سكني';

    const freqMap = {
        'ANNUAL': 'دفعة سنوية واحدة',
        'SEMI_ANNUAL': 'دفعتان (نصف سنوي)',
        'QUARTERLY': '4 دفعات (ربع سنوي)',
        'MONTHLY': '12 دفعة (شهري)'
    };
    const freqStr = freqMap[freq] || freq;

    const instRows = document.querySelectorAll('.comp-installment-row');
    let instSummary = [];
    instRows.forEach((r, idx) => {
        const d = r.querySelector('.inst-due-date')?.value;
        const a = r.querySelector('.inst-amount')?.value;
        if (d && a) {
            instSummary.push(`- الدفعة (${idx + 1}): ${Number(a).toLocaleString()} ريال (استحقاق: ${d})`);
        }
    });

    const draftMsg = 
`السلام عليكم ورحمة الله وبركاته،
أهلاً وسهلاً بك عزيزنا ${custName}،

يسعدنا في مكتب معاذ خضر النمري للخدمات العقارية تزويدكم بمسودة بنود عقد الإيجار الموحد (${cType}) للوحدة رقم (${unitNumber}) قبل الاعتماد النهائي في شبكة إيجار:

📌 بيانات العقد المبدئية:
• القيمة الإيجارية السنوية: ${Number(rentVal).toLocaleString()} ريال سعودي
• مبلغ التأمين المسترد: ${Number(depVal).toLocaleString()} ريال
• مدة العقد: من ${sDate} إلى ${eDate} (سنة عقدية)
• دورية السداد: ${freqStr}
• رقم شبكة إيجار: ${ejarNum}

📅 جدول استحقاق الدفعات:
${instSummary.length > 0 ? instSummary.join('\n') : '- دفعة واحدة عند بداية العقد'}

💡 الخدمات والصيانة:
• الخدمات والمرافق: الكهرباء والمياه مستقلة على المستأجر.
• الصيانة: التشغيلية على المستأجر والهيكلية على المؤجر طبقاً لمعيار إيجار الموحد.

يرجى مراجعة المسودة وتأكيد موافقتكم الكريمة بالرد على هذه الرسالة لنتمكن من توثيق العقد وإرساله عبر منصة إيجار لاعتمادكم في النفاذ الوطني.
شاكرين ومقدرين حسن تعاونكم.`;

    // Copy to clipboard
    if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(draftMsg).then(() => {
            showToast(isAr ? "📋 تم نسخ نص مسودة عقد الإيجار بنجاح! يمكنك الآن إرسالها للطرفين عبر الواتساب." : "Draft copied to clipboard!", "success");
        }).catch(() => {
            alert(draftMsg);
        });
    } else {
        alert(draftMsg);
    }

    // If phone available, offer opening WhatsApp
    if (mobile) {
        const cleanPhone = mobile.replace(/[^0-9]/g, '');
        const waUrl = `https://wa.me/${cleanPhone}?text=${encodeURIComponent(draftMsg)}`;
        window.open(waUrl, '_blank');
    }
}

// ============================================================================
// إرسال واعتماد إنجاز المهمة وتوليد المهمة اللاحقة عبر محرك سير العمل الخلفي
// ============================================================================
/**
 * submitTaskCompletion: الدالة المركزية للتحقق من صحة المدخلات وتجميع حمولة الإنجاز وإرسالها إلى (/api/v1/tasks/{id}/complete) وتحديث الجداول.
 */
async function submitTaskCompletion(e) {
    e.preventDefault();
    const taskId = document.getElementById('comp-task-id').value;
    const templateId = document.getElementById('comp-template-id').value;
    const outcomeEl = document.querySelector('input[name="comp_outcome"]:checked');
    const outcome = outcomeEl ? outcomeEl.value : 'CONNECTED';
    const notes = document.getElementById('comp-notes').value.trim();

    const payload = { outcome, notes };

    if (templateId === 'TASK_LEAD_ASSIGN') {
        const agId = document.getElementById('comp-assign-agent-id')?.value;
        const brId = document.getElementById('comp-assign-branch-select')?.value;
        if (!agId) {
            alert(currentLang === 'ar' ? 'يرجى اختيار الوسيط المكلف من الفرع لإنجاز التوجيه.' : 'Please select assigned agent.');
            return;
        }
        payload.assigned_user_id = agId;
        if (brId) payload.branch_id = brId;
    }

    if (outcome === 'CALLBACK_REQUESTED' || outcome === 'UNREACHABLE' || outcome === 'NO_ANSWER') {
        const cbVal = document.getElementById('comp-callback-datetime')?.value;
        if (cbVal) {
            payload.callback_at = new Date(cbVal).toISOString();
        } else if (outcome === 'CALLBACK_REQUESTED') {
            alert(currentLang === 'ar' ? 'يرجى تحديد موعد وتوقيت معاودة الاتصال المطلوب بدقة.' : 'Please select required callback date and time.');
            return;
        }
    }

    // Lead Qualification Payload Extraction (Stage 2 Choices & Budget)
    const qualContainer = document.getElementById('comp-qual-fields');
    if (qualContainer && qualContainer.style.display !== 'none') {
        const inqType = document.getElementById('comp-inquiry-type')?.value;
        const leadPrio = document.getElementById('comp-priority')?.value;
        const cityId = document.getElementById('comp-city')?.value;
        const propTypeId = document.getElementById('comp-property-type')?.value;
        const bMin = document.getElementById('comp-budget-min')?.value;
        const bMax = document.getElementById('comp-budget-max')?.value;
        const bedsMin = document.getElementById('comp-bedrooms-min')?.value;
        const areaMin = document.getElementById('comp-area-min')?.value;
        const projId = document.getElementById('comp-project')?.value;
        const bldId = document.getElementById('comp-building')?.value;
        const floorNo = document.getElementById('comp-floor-no')?.value;
        const totFloors = document.getElementById('comp-total-floors')?.value;
        const bathsMin = document.getElementById('comp-bathrooms-min')?.value;
        const parkingSp = document.getElementById('comp-parking-spaces')?.value;
        const orient = document.getElementById('comp-orientation')?.value;

        if (inqType) payload.inquiry_type = inqType;
        if (leadPrio) payload.priority = leadPrio;
        if (cityId) payload.preferred_city_id = cityId;
        if (propTypeId) payload.preferred_property_type_id = propTypeId;
        if (bMin) payload.budget_min = parseFloat(bMin);
        if (bMax) payload.budget_max = parseFloat(bMax);
        if (bedsMin) payload.bedrooms_min = parseInt(bedsMin, 10);
        if (areaMin) payload.area_min_sqm = parseFloat(areaMin);
        if (projId) payload.project_id = projId;
        if (bldId) payload.building_id = bldId;
        if (floorNo) payload.floor_no = parseInt(floorNo, 10);
        if (totFloors) payload.total_floors = parseInt(totFloors, 10);
        if (bathsMin) payload.bathrooms_min = parseInt(bathsMin, 10);
        if (parkingSp) payload.parking_spaces = parseInt(parkingSp, 10);
        if (orient) payload.orientation = orient;
    }

    if (templateId === 'TASK_MATCH_PROPERTIES' || templateId === 'TASK_OPPORTUNITY_MATCH_PROPERTIES' || templateId === 'TASK_RENT_MATCH_PROPERTIES') {
        const checkedUnits = Array.from(document.querySelectorAll('input[name="comp_match_unit"]:checked')).map(el => el.value);
        if (checkedUnits.length > 0) {
            payload.unit_ids = checkedUnits;
        }
    }

    if ((templateId === 'TASK_VIEWING_SCHEDULE' || templateId === 'TASK_VIEWING_RESCHEDULE') && outcome === 'SCHEDULED') {
        const multiChecked = Array.from(document.querySelectorAll('input[name="comp_viewing_unit_multi"]:checked')).map(el => el.value);
        const multiInputsExist = document.querySelectorAll('input[name="comp_viewing_unit_multi"]').length > 0;
        const uId = multiChecked.length > 0 ? multiChecked[0] : document.getElementById('comp-viewing-unit')?.value;
        const dtVal = document.getElementById('comp-viewing-datetime')?.value;
        const durVal = document.getElementById('comp-viewing-duration')?.value;
        const locVal = document.getElementById('comp-viewing-location')?.value?.trim();

        if ((multiInputsExist && multiChecked.length === 0) || !uId || !dtVal) {
            alert(currentLang === 'ar' ? 'يرجى اختيار الوحدة/الوحدات العقارية المعاينة وتحديد تاريخ ووقت الموعد بدقة.' : 'Please select viewing unit(s) and scheduled datetime.');
            return;
        }

        payload.unit_id = uId;
        if (multiChecked.length > 0) {
            payload.unit_ids = multiChecked;
        }
        payload.scheduled_start = new Date(dtVal).toISOString();
        payload.viewing_duration_minutes = parseInt(durVal || '45', 10);
        payload.location_notes = locVal || '';
    }

    if (templateId === 'TASK_VIEWING_REPORT' || templateId === 'TASK_OFFER_SUBMIT' || templateId === 'TASK_OFFER_PREPARE' || templateId === 'TASK_RENT_VIEWING_FOLLOW_UP') {
        if ((templateId === 'TASK_VIEWING_REPORT' || templateId === 'TASK_RENT_VIEWING_FOLLOW_UP') && (outcome === 'INTERESTED' || outcome === 'OFFER_REQUESTED')) {
            const vrUnitBoxes = document.querySelectorAll('input[name="comp_viewing_report_unit"]');
            if (vrUnitBoxes.length > 0) {
                const vrCheckedIds = Array.from(document.querySelectorAll('input[name="comp_viewing_report_unit"]:checked')).map(el => el.value);
                if (vrCheckedIds.length === 0) {
                    alert(currentLang === 'ar'
                        ? 'يرجى تحديد وحدة عقارية واحدة على الأقل من الوحدات المعاينة التي يرغب العميل في التعاقد عليها.'
                        : 'Please select at least one inspected unit that the client wishes to proceed with.');
                    return;
                }
                payload.unit_ids = vrCheckedIds;
                payload.selected_unit_ids = vrCheckedIds;
                payload.unit_id = vrCheckedIds[0];
            }
        }

        const offerVal = document.getElementById('comp-offer-price')?.value;
        if (offerVal) {
            const parsedVal = parseFloat(offerVal);
            const unitCeiling = window.currentViewingUnitPrice;
            if (unitCeiling && parsedVal > unitCeiling) {
                alert(currentLang === 'ar'
                    ? `لا يمكن أن يتجاوز العرض المالي المقترح (${parsedVal.toLocaleString()} ريال) إجمالي السعر المعلن للوحدات المختارة (${unitCeiling.toLocaleString()} ريال). يرجى تعديل المبلغ ليصبح مساوياً أو أقل من قيمة الوحدات المحددة.`
                    : `The proposed offer (${parsedVal.toLocaleString()} SAR) cannot exceed the selected units asking price (${unitCeiling.toLocaleString()} SAR).`
                );
                return;
            }
            payload.offer_amount = parsedVal;
        }
    }

    // Stage 4: Special Concessions & Manager Approval Validation
    if (outcome === 'REQUIRES_APPROVAL' || (templateId === 'TASK_OFFER_SUBMIT' && outcome === 'REQUIRES_APPROVAL')) {
        const concPrice = document.getElementById('comp-concession-offer-price')?.value;
        const concBoxes = Array.from(document.querySelectorAll('input[name="concession_type"]:checked'));
        const concDetails = document.getElementById('comp-concession-details')?.value?.trim();
        const concJust = document.getElementById('comp-concession-justification')?.value?.trim();

        if (!concPrice || parseFloat(concPrice) <= 0) {
            alert(currentLang === 'ar' ? 'يرجى إدخال مبلغ العرض المالي المقترح.' : 'Please enter proposed offer amount.');
            return;
        }

        const unitCeiling = window.currentViewingUnitPrice || (window.currentExecutingOpp && window.currentExecutingOpp.expected_value);
        if (unitCeiling && parseFloat(concPrice) > unitCeiling) {
            alert(currentLang === 'ar'
                ? `لا يمكن أن يتجاوز العرض المالي المقترح (${parseFloat(concPrice).toLocaleString()} ريال) سعر الوحدة المطلوب (${Number(unitCeiling).toLocaleString()} ريال). يرجى تعديل العرض ليصبح مساوياً أو أقل من قيمة الوحدة.`
                : `Proposed offer cannot exceed asking price.`
            );
            return;
        }

        if (concBoxes.length === 0) {
            alert(currentLang === 'ar' ? 'يرجى تحديد نوعية التسهيلات والشروط المطلوبة (حدد خياراً واحداً على الأقل).' : 'Please select at least one concession type.');
            return;
        }

        if (!concDetails) {
            alert(currentLang === 'ar' ? 'يرجى كتابة تفاصيل التسهيلات والشروط المطلوبة من العميل.' : 'Please enter concession details.');
            return;
        }

        if (!concJust) {
            alert(currentLang === 'ar' ? 'يرجى توضيح مبررات وسند طلب الاعتماد الإداري.' : 'Please enter approval justification.');
            return;
        }

        payload.offer_amount = parseFloat(concPrice);
        const selectedTypes = concBoxes.map(b => b.value);
        payload.concession_types = selectedTypes;
        payload.concessions_details = concDetails;
        payload.approval_justification = concJust;

        // Structured Installments Schedule Validation & Extraction
        if (selectedTypes.includes('PAYMENT_SCHEDULE')) {
            const priceVal = parseFloat(concPrice);
            const depVal = parseFloat(document.getElementById('comp-concession-deposit-amount')?.value || '0');
            if (depVal <= 0) {
                alert(currentLang === 'ar' ? 'يرجى إدخال مبلغ العربون المبدئي لتثبيت الحجز.' : 'Please specify earnest deposit amount.');
                return;
            }

            const rows = Array.from(document.querySelectorAll('.comp-conc-inst-row'));
            if (rows.length === 0) {
                alert(currentLang === 'ar' ? 'يرجى إضافة دفعة واحدة على الأقل في جدول السداد الاستثنائي للمبلغ المتبقي.' : 'Please add at least one installment row.');
                return;
            }

            let instSum = 0;
            const instList = [];
            // 1. Add Earnest Deposit as Milestone #1
            const depMethod = document.getElementById('comp-concession-deposit-method')?.value || 'BANK_TRANSFER';
            const depPct = priceVal > 0 ? Number(((depVal / priceVal) * 100).toFixed(2)) : 0;
            instList.push({
                seq: 1,
                name: 'العربون المبدئي (تثبيت الحجز)',
                type: 'DEPOSIT',
                method: depMethod,
                timing_type: 'IMMEDIATE',
                timing_desc: 'فوري عند الحجز (خلال مهلة العربون)',
                amount: depVal,
                pct: depPct
            });

            // 2. Add Remaining Milestones
            for (let i = 0; i < rows.length; i++) {
                const r = rows[i];
                const nameInp = r.querySelector('.conc-inst-name')?.value?.trim();
                const methodSel = r.querySelector('.conc-inst-method')?.value || 'CASHIER_CHECK';
                const timingSel = r.querySelector('.conc-inst-timing-type')?.value || 'AT_CONVEYANCE';
                const daysInp = parseInt(r.querySelector('.conc-inst-days')?.value || '0', 10);
                const amtInp = parseFloat(r.querySelector('.conc-inst-amount')?.value || '0');

                if (!nameInp) {
                    alert(currentLang === 'ar' ? `يرجى كتابة مسمى الدفعة رقم #${i + 1}.` : `Please enter description for installment #${i + 1}.`);
                    return;
                }
                if (amtInp <= 0) {
                    alert(currentLang === 'ar' ? `مبلغ الدفعة (${nameInp}) يجب أن يكون أكبر من صفر.` : `Installment amount must be greater than zero.`);
                    return;
                }

                instSum += amtInp;
                const rowPct = priceVal > 0 ? Number(((amtInp / priceVal) * 100).toFixed(2)) : 0;
                let timingDesc = 'لدى مجلس الإفراغ العقاري (يوم الإفراغ)';
                if (timingSel === 'DAYS_AFTER') {
                    timingDesc = `مؤجل يستحق بعد مهلة قدرها (${daysInp}) يوماً من تاريخ الإفراغ`;
                } else if (timingSel === 'DATE') {
                    timingDesc = 'استحقاق في موعد تقويمي محدد';
                }

                instList.push({
                    seq: i + 2,
                    name: nameInp,
                    type: (timingSel === 'AT_CONVEYANCE' ? 'CONVEYANCE_CHECK' : (timingSel === 'DAYS_AFTER' ? 'DEFERRED_CHECK' : 'CUSTOM')),
                    method: methodSel,
                    timing_type: timingSel,
                    days_after: (timingSel === 'DAYS_AFTER' ? daysInp : 0),
                    timing_desc: timingDesc,
                    amount: amtInp,
                    pct: rowPct,
                    material_breach_clause: (timingSel === 'DAYS_AFTER')
                });
            }

            const scheduledTotal = depVal + instSum;
            const diff = Math.abs(priceVal - scheduledTotal);
            if (diff > 1.0) {
                alert(currentLang === 'ar'
                    ? `⚠️ جدول الدفعات غير متطابق!\n\nإجمالي العرض المقترح: ${priceVal.toLocaleString()} ريال\nالمجموع المجدول (العربون + الأقساط): ${scheduledTotal.toLocaleString()} ريال\nالفارق غير الموزع: ${(priceVal - scheduledTotal).toLocaleString()} ريال.\n\nيرجى ضبط مبالغ الدفعات ليتطابق المجموع 100% قبل الإرسال.`
                    : `Installment schedule sum (${scheduledTotal}) does not match offer amount (${priceVal}).`
                );
                return;
            }

            payload.installments_schedule = instList;
        }

        // Additional Concession-Specific Fields
        if (selectedTypes.includes('DEPOSIT_EXTENSION')) {
            payload.deposit_extension_days = parseInt(document.getElementById('comp-concession-deposit-days')?.value || '5', 10);
        }
        if (selectedTypes.includes('COMMISSION_DISCOUNT')) {
            payload.proposed_commission_rate = parseFloat(document.getElementById('comp-concession-comm-rate')?.value || '1.5');
            payload.proposed_commission_amount = parseFloat(document.getElementById('comp-concession-comm-amount')?.value || '0');
        }
    }

    if (templateId === 'TASK_INVEST_CONFIRM_OBJECTIVES') {
        const tCap = document.getElementById('comp-invest-target-capital')?.value;
        const tYield = document.getElementById('comp-invest-target-yield')?.value;
        const horizon = document.getElementById('comp-invest-horizon-years')?.value;
        const risk = document.getElementById('comp-invest-risk-tolerance')?.value;
        const strat = document.getElementById('comp-invest-strategy')?.value;

        if (tCap) {
            payload.purchase_price = parseFloat(tCap);
            payload.budget_max = parseFloat(tCap);
        }
        if (tYield) payload.target_yield_percent = parseFloat(tYield);
        if (horizon) payload.investment_horizon_years = parseInt(horizon, 10);
        if (risk) payload.risk_tolerance = risk;
        if (strat) payload.investment_strategy = strat;
    }

    if (templateId === 'TASK_INVEST_COMPARE_RETURNS') {
        const checkedBoxes = Array.from(document.querySelectorAll('input[name="invest_compare_unit_select"]:checked'));
        if (checkedBoxes.length < 1) {
            alert(currentLang === 'ar' ? 'الرجاء اختيار وحدة عقارية واحدة على الأقل لإجراء الدراسة المالية وإصدار التقرير للمستثمر.' : 'Please select at least 1 unit for financial study.');
            return;
        }

        const comparedUnits = [];
        let primaryUnitId = document.querySelector('input[name="invest_primary_radio"]:checked')?.value;
        if (!primaryUnitId && checkedBoxes.length > 0) {
            primaryUnitId = checkedBoxes[0].value;
        }

        for (const chk of checkedBoxes) {
            const uId = chk.value;
            const uNumber = chk.getAttribute('data-unit-number') || uId;
            const propType = chk.getAttribute('data-prop-type') || 'وحدة استثمارية';
            const area = chk.getAttribute('data-area') || '';
            const price = parseFloat(document.getElementById(`comp-inv-price-${uId}`)?.value || '0');
            const rent = parseFloat(document.getElementById(`comp-inv-rent-${uId}`)?.value || '0');
            const vac = parseFloat(document.getElementById(`comp-inv-vac-${uId}`)?.value || '0');
            const opex = parseFloat(document.getElementById(`comp-inv-opex-${uId}`)?.value || '0');
            const acq = parseFloat(document.getElementById(`comp-inv-acq-${uId}`)?.value || '0');
            const cash = parseFloat(document.getElementById(`comp-inv-cash-${uId}`)?.value || (price > 0 ? (price + acq) : 0));
            const notesVal = document.getElementById(`comp-inv-notes-${uId}`)?.value?.trim() || '';
            const isPrim = (uId === primaryUnitId);

            if (price <= 0) {
                alert(currentLang === 'ar'
                    ? `يرجى إدراج سعر الاستحواذ المقترح للوحدة (${uNumber}) أولاً، حيث لا يمكن إتمام دراسة العوائد دون إدراج سعر الأصل.`
                    : `Please enter acquisition price for unit (${uNumber}) before completing.`);
                return;
            }

            if (rent < 0 || vac < 0 || opex < 0) {
                alert(currentLang === 'ar'
                    ? `يرجى التأكد من أن قيم الإيجار والشغور والمصاريف للوحدة (${uNumber}) غير سالبة.`
                    : `Please ensure rent, vacancy, and OPEX for unit (${uNumber}) are non-negative.`);
                return;
            }

            const effectiveRent = Math.max(0, rent - vac);
            const noi = effectiveRent - opex;
            const capRate = price > 0 ? (noi / price) * 100 : 0;
            const grossYield = price > 0 ? (rent / price) * 100 : 0;
            const effectiveBasis = cash > 0 ? cash : (price + acq);
            const coc = effectiveBasis > 0 ? (noi / effectiveBasis) * 100 : capRate;
            const payback = noi > 0 ? (price / noi) : 0;

            comparedUnits.push({
                unit_id: uId,
                unit_number: uNumber,
                property_type: propType,
                area_sqm: area,
                purchase_price: price,
                gross_annual_rent: rent,
                monthly_rent_forecast: rent / 12.0,
                annual_vacancy_allowance: vac,
                annual_operating_expenses: opex,
                acquisition_costs: acq,
                cash_invested: cash,
                net_operating_income: Math.round(noi),
                cap_rate: parseFloat(capRate.toFixed(2)),
                gross_yield_percent: parseFloat(grossYield.toFixed(2)),
                cash_on_cash_return_percent: parseFloat(coc.toFixed(2)),
                payback_years: parseFloat(payback.toFixed(1)),
                investment_notes: notesVal,
                is_primary: isPrim
            });
        }

        const primaryObj = comparedUnits.find(u => u.is_primary) || comparedUnits[0];
        payload.compared_units = comparedUnits;
        payload.unit_id = primaryObj.unit_id;
        payload.purchase_price = primaryObj.purchase_price;
        payload.gross_annual_rent = primaryObj.gross_annual_rent;
        payload.monthly_rent_forecast = primaryObj.monthly_rent_forecast;
        payload.annual_vacancy_allowance = primaryObj.annual_vacancy_allowance;
        payload.annual_operating_expenses = primaryObj.annual_operating_expenses;
        payload.acquisition_costs = primaryObj.acquisition_costs;
        payload.cash_invested = primaryObj.cash_invested;
        payload.recommendation_notes = document.getElementById('comp-invest-recommendation-notes')?.value || '';
    }

    if (templateId === 'TASK_INVEST_INSPECTION_REPORT') {
        const price = document.getElementById('comp-invest-price')?.value;
        const grossRent = document.getElementById('comp-invest-gross-rent')?.value;
        const vac = document.getElementById('comp-invest-vac')?.value;
        const opex = document.getElementById('comp-invest-opex')?.value;
        const cashInv = document.getElementById('comp-invest-cash-inv')?.value;
        const capex = document.getElementById('comp-invest-capex')?.value;
        const priceAdj = document.getElementById('comp-invest-price-adj')?.value;
        const actualOcc = document.getElementById('comp-invest-actual-occ')?.value;
        const structCond = document.getElementById('comp-invest-structural')?.value;
        const bldAge = document.getElementById('comp-invest-bld-age')?.value;
        const sbc = document.getElementById('comp-invest-sbc')?.value;
        const hvac = document.getElementById('comp-invest-hvac')?.value;
        const elev = document.getElementById('comp-invest-elevators')?.value;
        const roofing = document.getElementById('comp-invest-roofing')?.value;
        const techNotes = document.getElementById('comp-invest-tech-notes')?.value;
        const rentRoll = document.getElementById('comp-invest-rent-roll')?.value;
        const occCount = document.getElementById('comp-invest-occ-count')?.value;
        const totUnits = document.getElementById('comp-invest-tot-units')?.value;
        const commScore = document.getElementById('comp-invest-comm-score')?.value;
        const pmNotes = document.getElementById('comp-invest-pm-notes')?.value;

        if (price) payload.purchase_price = parseFloat(price);
        if (grossRent) payload.gross_annual_rent = parseFloat(grossRent);
        if (vac !== undefined && vac !== '') payload.annual_vacancy_allowance = parseFloat(vac);
        if (opex) payload.annual_operating_expenses = parseFloat(opex);
        if (cashInv) payload.cash_invested = parseFloat(cashInv);
        if (capex) payload.estimated_capex_sar = parseFloat(capex);
        if (priceAdj) payload.suggested_price_adjustment_sar = parseFloat(priceAdj);
        if (actualOcc) payload.actual_occupancy_rate = parseFloat(actualOcc);
        if (structCond) payload.structural_condition = structCond;
        if (bldAge) payload.building_age_years = parseInt(bldAge, 10);
        if (sbc) payload.saudi_building_code_compliant = (sbc === 'true');
        if (hvac) payload.hvac_status = hvac;
        if (elev) payload.elevators_status = elev;
        if (roofing) payload.roofing_and_insulation_status = roofing;
        if (techNotes) payload.technical_notes = techNotes;
        if (rentRoll) payload.rent_roll_verified = (rentRoll === 'true');
        const occParsed = occCount ? parseInt(occCount, 10) : 1;
        const totParsed = totUnits ? parseInt(totUnits, 10) : occParsed;
        payload.occupied_units_count = occParsed;
        payload.total_units_inspected = Math.max(totParsed, occParsed);
        if (commScore) payload.commercial_viability_score = parseInt(commScore, 10);
        if (pmNotes) payload.property_manager_interview_notes = pmNotes;
        payload.recommendation = outcome;
    }

    if (templateId === 'TASK_INVEST_NEGOTIATE_PRICE_DISCOUNT') {
        const appPrice = document.getElementById('comp-invest-disc-approved-price')?.value;
        const eq = document.getElementById('comp-invest-disc-equity')?.value;
        const gRent = document.getElementById('comp-invest-disc-gross-rent')?.value;
        const opex = document.getElementById('comp-invest-disc-opex')?.value;
        const noi = document.getElementById('comp-invest-disc-noi')?.value;
        const dec = document.querySelector('input[name="comp_outcome"]:checked')?.value;

        if (appPrice) payload.approved_acquisition_price = parseFloat(appPrice);
        if (eq) payload.equity_cash_invested = parseFloat(eq);
        if (gRent) payload.gross_annual_rent = parseFloat(gRent);
        if (opex) payload.operating_expenses_opex = parseFloat(opex);
        if (noi) payload.target_net_operating_income_noi = parseFloat(noi);
        if (dec) payload.negotiation_decision = dec;
    }

    if (templateId === 'TASK_INVEST_BASELINE_PERFORMANCE') {
        const bPrice = document.getElementById('comp-base-price')?.value;
        const bCash = document.getElementById('comp-base-cash-inv')?.value;
        const bRent = document.getElementById('comp-base-rent')?.value;
        const bNoi = document.getElementById('comp-base-noi')?.value;
        if (bPrice) payload.purchase_price = parseFloat(bPrice);
        if (bCash) payload.cash_invested = parseFloat(bCash);
        if (bRent) {
            payload.gross_annual_rent = parseFloat(bRent);
            payload.monthly_rent_forecast = parseFloat(bRent) / 12.0;
        }
        if (bNoi) payload.target_noi = parseFloat(bNoi);
    }

    if (templateId === 'TASK_INVEST_MONITOR_ACTUAL_RETURNS') {
        const actInc = document.getElementById('comp-mon-actual-income')?.value;
        const actExp = document.getElementById('comp-mon-actual-exp')?.value;
        if (actInc) payload.actual_rental_income = parseFloat(actInc);
        if (actExp) payload.actual_expenses = parseFloat(actExp);
    }

    if (templateId === 'TASK_RESERVATION_DOCUMENTS') {
        const docNo = document.getElementById('comp-doc-number')?.value;
        const docType = document.getElementById('comp-doc-type')?.value;
        const docAddr = document.getElementById('comp-doc-address')?.value;
        if (docNo) payload.document_number = docNo;
        if (docType) payload.document_type = docType;
        if (docAddr) payload.national_address = docAddr;
    }

    if (templateId === 'TASK_RENT_COLLECTION_MONITORING') {
        const amt = document.getElementById('comp-rent-col-amount')?.value;
        const ref = document.getElementById('comp-rent-col-ref')?.value;
        const mthd = document.getElementById('comp-rent-col-method')?.value;
        const colDate = document.getElementById('comp-rent-col-date')?.value;
        if (amt) payload.amount_collected = parseFloat(amt);
        if (ref) payload.payment_reference = ref;
        if (mthd) payload.payment_method = mthd;
        if (colDate) payload.actual_collection_date = colDate;
    }

    if (templateId === 'TASK_COMMISSION_SETTLEMENT') {
        const cAmt = document.getElementById('comp-comm-net-amount')?.value;
        const pDate = document.getElementById('comp-comm-payout-date')?.value;
        const pMethod = document.getElementById('comp-comm-payout-method')?.value;
        const bName = document.getElementById('comp-comm-bank-name')?.value?.trim();
        const fal = document.getElementById('comp-comm-fal-no')?.value?.trim();
        const iban = document.getElementById('comp-comm-iban')?.value?.trim();
        const jRef = document.getElementById('comp-comm-journal-ref')?.value?.trim();
        if (cAmt) payload.commission_amount = parseFloat(cAmt);
        if (pDate) payload.payout_date = pDate;
        if (pMethod) payload.payment_method = pMethod;
        if (bName) payload.bank_name = bName;
        if (fal) payload.fal_license_number = fal;
        if (iban) payload.iban = iban;
        if (jRef) payload.journal_reference = jRef;
    }

    if (templateId === 'TASK_CONTRACT_HANDOVER') {
        const hDate = document.getElementById('comp-handover-date')?.value;
        const hKeys = document.getElementById('comp-handover-keys-count')?.value;
        const hElec = document.getElementById('comp-handover-elec-meter')?.value?.trim();
        const hWater = document.getElementById('comp-handover-water-meter')?.value?.trim();
        const hCond = document.getElementById('comp-handover-condition')?.value?.trim();
        if (hDate) payload.handover_date = hDate;
        if (hKeys) payload.keys_handed_count = parseInt(hKeys, 10);
        if (hElec) payload.electricity_meter_reading = hElec;
        if (hWater) payload.water_meter_reading = hWater;
        if (hCond) payload.inspection_condition = hCond;
    }

    if (templateId === 'TASK_COLLECT_SAUDI_FEES') {
        const rett = document.getElementById('comp-fees-rett')?.value;
        const sadad = document.getElementById('comp-fees-sadad')?.value;
        const vat = document.getElementById('comp-fees-vat')?.value;
        if (rett) payload.rett_tax_amount = parseFloat(rett);
        if (sadad) payload.sadad_number = sadad;
        if (vat) payload.vat_amount = parseFloat(vat);
    }

    // تفويض تجميع مدخلات الحملة التسويقية وبوابة الدفع إلى الوحدة (05-marketing-workflow.js)
    if ((templateId || '').startsWith('TASK_MKT_') && typeof collectMarketingCampaignTaskPayload === 'function') {
        collectMarketingCampaignTaskPayload(taskId, templateId, outcome, notes, payload);
    }

    if (templateId === 'TASK_RESERVATION_EXPIRY_REVIEW') {
        const ext = document.getElementById('comp-exp-ext-hours')?.value;
        const rsn = document.getElementById('comp-exp-reason')?.value;
        if (ext) payload.extension_hours = parseInt(ext, 10);
        if (rsn) payload.review_reason = rsn;
    }

    if (templateId === 'TASK_RESERVATION_DEPOSIT_FOLLOWUP' && (outcome === 'DEPOSIT_VERIFIED' || outcome === 'PAID' || outcome === 'CONFIRMED')) {
        const depMethod = document.getElementById('comp-deposit-pay-method')?.value || 'BANK_DEPOSIT';
        const depAmt = document.getElementById('comp-deposit-amount-rec')?.value;
        const depRef = document.getElementById('comp-deposit-pay-ref')?.value?.trim();
        payload.payment_method = depMethod;
        if (depAmt && parseFloat(depAmt) > 0) payload.amount_received = parseFloat(depAmt);
        if (depRef) payload.payment_reference = depRef;
    }

    if (templateId === 'TASK_CONTRACT_DRAFT') {
        const resId = document.getElementById('comp-cdraft-reservation-id')?.value;
        const cType = document.getElementById('comp-cdraft-type')?.value || 'SALE';
        const cVal = parseFloat(document.getElementById('comp-cdraft-value')?.value || '0');
        const sDate = document.getElementById('comp-cdraft-start-date')?.value;
        const eDate = document.getElementById('comp-cdraft-end-date')?.value;
        const spec = document.getElementById('comp-cdraft-special-conditions')?.value?.trim();
        const sched = extractContractDraftScheduleFromUI();

        if (cVal > 0 && sched.length > 0) {
            const sum = sched.reduce((acc, x) => acc + x.amount, 0);
            if (Math.abs(cVal - sum) > 1.0) {
                alert(currentLang === 'ar'
                    ? `⚠️ مجموع جدول الدفعات (${sum.toLocaleString()} ريال) لا يطابق القيمة الإجمالية للعقد (${cVal.toLocaleString()} ريال). يرجى مطابقة المبالغ قبل إرسال المسودة للمراجعة القانونية.`
                    : `Installment schedule total (${sum}) does not match contract value (${cVal}).`);
                return;
            }
        }
        if (resId) payload.reservation_id = resId;
        payload.contract_type = cType;
        if (cVal > 0) payload.contract_value = cVal;
        if (sDate) payload.start_date = sDate;
        if (eDate) payload.end_date = eDate;
        if (sched.length > 0) payload.installments_schedule = sched;
        if (spec) payload.special_conditions = spec;
    }

    if (templateId === 'TASK_INVEST_VALIDATE_FINANCIALS') {
        const gRent = document.getElementById('comp-audit-gross-rent')?.value;
        const vac = document.getElementById('comp-audit-vac')?.value;
        const opex = document.getElementById('comp-audit-opex')?.value;
        const noi = document.getElementById('comp-audit-noi')?.value;
        const chkLeases = document.getElementById('chk-audit-leases')?.checked;
        const chkCollections = document.getElementById('chk-audit-collections')?.checked;
        const chkOpex = document.getElementById('chk-audit-opex')?.checked;

        if (gRent) payload.gross_annual_rent = parseFloat(gRent);
        if (vac) payload.annual_vacancy_allowance = parseFloat(vac);
        if (opex) payload.annual_operating_expenses = parseFloat(opex);
        if (noi) payload.net_operating_income = parseFloat(noi);

        const auditDetails = [
            chkLeases ? '✓ تم تدقيق سريان عقود الإيجار (منصة إيجار) وخلوها من النزاعات' : '⚠️ عقود الإيجار بحاجة لاستكمال',
            chkCollections ? '✓ تمت مطابقة سجلات التحصيل الفعلي بنكياً' : '⚠️ التحصيل الفعلي غير مكتمل',
            chkOpex ? '✓ تم فحص وتدقيق فواتير التشغيل والصيانة OPEX' : '⚠️ فواتير OPEX بحاجة لمراجعة'
        ].join(' | ');

        payload.notes = (payload.notes ? payload.notes + '\n\n' : '') + `[معايير التدقيق المالي المعتمدة]: ${auditDetails}`;
    }

    if (templateId === 'TASK_RENT_PREPARE_TENANCY' || outcome === 'AGREEMENT_EXECUTED') {
        const tenMultiInputs = document.querySelectorAll('input[name="comp_tenancy_unit_multi"]');
        const tenMultiChecked = Array.from(document.querySelectorAll('input[name="comp_tenancy_unit_multi"]:checked')).map(el => el.value);
        if (tenMultiInputs.length > 0) {
            if (tenMultiChecked.length === 0) {
                alert(currentLang === 'ar' ? 'يرجى اختيار وحدة عقارية واحدة على الأقل لإدراجها في عقد الإيجار الموحد.' : 'Please select at least one unit for the tenancy contract.');
                return;
            }
            payload.unit_ids = tenMultiChecked;
            payload.unit_id = tenMultiChecked[0];
        } else if (window.currentViewingUnitIds && window.currentViewingUnitIds.length >= 1) {
            payload.unit_ids = window.currentViewingUnitIds;
            payload.unit_id = window.currentViewingUnitIds[0];
        }
        const ejarNum = document.getElementById('comp-ejar-contract-num')?.value?.trim();
        const cType = document.getElementById('comp-tenancy-type')?.value || 'RESIDENTIAL';
        const sDate = document.getElementById('comp-tenancy-start-date')?.value;
        const eDate = document.getElementById('comp-tenancy-end-date')?.value;
        const rAmt = document.getElementById('comp-tenancy-rent')?.value;
        const dAmt = document.getElementById('comp-tenancy-deposit')?.value;
        const pFreq = document.getElementById('comp-tenancy-frequency')?.value || 'ANNUAL';
        const pStatus = document.getElementById('comp-pre-approval-status')?.value;
        const pChannel = document.getElementById('comp-pre-approval-channel')?.value;
        const uTerms = document.getElementById('comp-tenancy-utility-terms')?.value?.trim();
        const mTerms = document.getElementById('comp-tenancy-maintenance-terms')?.value?.trim();
        const bName = document.getElementById('comp-tenancy-bank-name')?.value?.trim();
        const bIban = document.getElementById('comp-tenancy-bank-iban')?.value?.trim();
        const bBeneficiary = document.getElementById('comp-tenancy-bank-beneficiary')?.value?.trim();
        const specCond = document.getElementById('comp-tenancy-special-conditions')?.value?.trim();

        if (ejarNum) payload.ejar_contract_number = ejarNum;
        if (cType) payload.contract_type = cType;
        if (sDate) payload.start_date = sDate;
        if (eDate) payload.end_date = eDate;
        if (rAmt) payload.rent_amount = parseFloat(rAmt);
        if (dAmt) payload.deposit_amount = parseFloat(dAmt);
        if (pFreq) payload.payment_frequency = pFreq;
        if (pStatus) payload.pre_approval_status = pStatus;
        if (pChannel) payload.pre_approval_channel = pChannel;
        if (uTerms) payload.utility_terms = uTerms;
        if (mTerms) payload.maintenance_terms = mTerms;
        if (bName) payload.bank_name = bName;
        if (bIban) payload.bank_iban = bIban;
        if (bBeneficiary) payload.bank_beneficiary = bBeneficiary;
        if (specCond) payload.special_conditions = specCond;

        const instRows = document.querySelectorAll('.comp-installment-row');
        if (instRows && instRows.length > 0) {
            const customInst = [];
            instRows.forEach(row => {
                const dEl = row.querySelector('.inst-due-date');
                const aEl = row.querySelector('.inst-amount');
                if (dEl && aEl && dEl.value) {
                    customInst.push({
                        due_date: dEl.value,
                        amount: parseFloat(aEl.value || '0')
                    });
                }
            });
            if (customInst.length > 0) {
                payload.custom_installments = customInst;
                payload.installments_count = customInst.length;
            }
        }
    }

    try {
        const res = await fetch(`${API_BASE}/api/v1/tasks/${taskId}/complete`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });
        if (res.ok) {
            closeModal('modal-complete-task');
            const isAr = currentLang === 'ar';
            if (outcome === 'CONNECTED') {
                showToast(isAr ? "تم إنجاز المهمة وتسجيل الاتصال بنجاح، وترقية الطلب لـ CONTACTED وتوليد مهمة التأهيل!" : "Task completed and call logged. Lead moved to CONTACTED and qualification task generated!", "success");
            } else if (outcome === 'NO_ANSWER') {
                showToast(isAr ? "تم توثيق عدم الرد وجدولة مهمة متابعة تلقائية (سقف 3 محاولات)." : "No answer logged. Automatic follow-up scheduled (max 3 attempts).", "warning");
            } else if (outcome === 'CALLBACK_REQUESTED') {
                showToast(isAr ? "⏰ تم تسجيل طلب معاودة الاتصال وجدولة المهمة في الموعد المحدد بنجاح!" : "⏰ Callback requested logged and follow-up scheduled successfully!", "success");
            } else if (outcome === 'INVALID_CONTACT') {
                showToast(isAr ? "📵 تم توثيق عدم صحة بيانات الاتصال واستبعاد الطلب." : "📵 Invalid contact info logged and lead disqualified.", "info");
            } else if (outcome === 'QUALIFIED') {
                showToast(isAr ? "تهانينا! تم تأهيل الطلب بنجاح وترقيته إلى فرصة بيعية نشطة ومطابقة العقارات!" : "Congratulations! Lead qualified and promoted to active deal with property matching!", "success");
            } else if (templateId === 'TASK_OPPORTUNITY_MATCH_PROPERTIES' || templateId === 'TASK_RENT_MATCH_PROPERTIES') {
                showToast(isAr ? "🏢 تم توثيق ترشيح العقارات وإرسال التوصيات للعميل وتوليد مهمة جدولة المعاينة!" : "🏢 Property shortlist documented, recommendations sent, and viewing task generated!", "success");
            } else if (outcome === 'ASSIGNED' || templateId === 'TASK_LEAD_ASSIGN') {
                showToast(isAr ? "تم إنجاز مهمة توجيه الطلب وتعيين الوسيط بنجاح!" : "Lead routing completed and agent assigned successfully!", "success");
            } else if ((templateId === 'TASK_VIEWING_SCHEDULE' || templateId === 'TASK_VIEWING_RESCHEDULE') && outcome === 'SCHEDULED') {
                showToast(isAr ? "👁️ تم تسجيل وتأكيد موعد المعاينة الميدانية بنجاح، وترقية الصفقة لـ (VIEWING) وتوليد مهمة تقرير المعاينة!" : "👁️ Viewing visit confirmed and scheduled. Deal moved to VIEWING stage!", "success");
            } else if (outcome === 'RESCHEDULED') {
                showToast(isAr ? "⏳ تم توثيق تعذر التنسيق وتوليد مهمة إعادة جدولة موعد المعاينة!" : "⏳ Reschedule documented. Reschedule task generated!", "warning");
            } else if (templateId === 'TASK_VIEWING_REPORT' && outcome === 'INTERESTED') {
                showToast(isAr ? "⭐ تم رفع تقرير المعاينة بنجاح وترقية الصفقة لمرحلة التفاوض (NEGOTIATION) وتوليد مهمة تقديم العرض المالي!" : "⭐ Viewing report submitted successfully. Deal advanced to NEGOTIATION stage!", "success");
            } else if (templateId === 'TASK_VIEWING_REPORT' && outcome === 'NEEDS_ANOTHER_UNIT') {
                showToast(isAr ? "🔄 تم توثيق رغبة العميل بوحدة بديلة، والعودة للمخزون لمطابقة وترشيح العقارات!" : "🔄 Client requested alternative unit. Property matching task generated!", "info");
            } else if (templateId === 'TASK_VIEWING_REPORT' && outcome === 'REQUESTS_ANOTHER_VIEWING') {
                showToast(isAr ? "👁️ تم توثيق طلب زيارة إضافية، وتوليد مهمة لتنسيق وتأكيد الموعد البديل!" : "👁️ Additional viewing requested. Reschedule task generated!", "info");
            } else if (templateId === 'TASK_VIEWING_REPORT' && outcome === 'NO_SHOW') {
                showToast(isAr ? "⚠️ تم توثيق تخلف العميل عن الحضور وتوليد مهمة إعادة الجدولة تلقائياً!" : "⚠️ Client no-show documented. Reschedule task created automatically!", "warning");
            } else if (templateId === 'TASK_OFFER_MANAGER_APPROVAL') {
                showToast(isAr ? "✓ تمت معالجة قرار المدير على العرض المالي بنجاح!" : "✓ Manager offer decision recorded successfully!", "success");
            } else if (templateId === 'TASK_OFFER_FOLLOWUP') {
                if (outcome === 'OFFER_ACCEPTED' || outcome === 'ACCEPTED') {
                    showToast(isAr ? "🎉 تم تأكيد قبول العرض المالي وتثبيت القيمة المتفق عليها، وتوليد مهمة التحقق من جاهزية وتوفر الوحدة لإصدار الحجز الرسمي!" : "🎉 Offer accepted! Agreed value locked and unit availability verification task spawned!", "success");
                } else if (outcome === 'COUNTER_OFFER' || outcome === 'COUNTERED') {
                    showToast(isAr ? "⚖️ تم توثيق العرض المالي المضاد من المالك وتوليد مهمة التفاوض على التخفيض وشروط السداد!" : "⚖️ Counter offer recorded and negotiation task spawned!", "warning");
                } else if (outcome === 'REJECTED') {
                    showToast(isAr ? "❌ تم توثيق رفض العرض وإغلاق التفاوض على الوحدة والعودة لمطابقة العقارات." : "❌ Offer rejected and returned to property matching.", "info");
                } else {
                    showToast(isAr ? "✓ تم تسجيل نتيجة متابعة العرض وتحديث المسار بنجاح!" : "✓ Offer follow-up outcome recorded successfully!", "success");
                }
            } else if (templateId === 'TASK_RESERVATION_VERIFY_AVAILABILITY') {
                showToast(isAr ? "🔒 تم التحقق من توفر الوحدة وقفل الحجز وتوليد مهمة متابعة العربون (48 ساعة)!" : "🔒 Unit locked and 48-hour deposit follow-up task spawned!", "success");
            } else if (templateId === 'TASK_RESERVATION_DEPOSIT_FOLLOWUP') {
                showToast(isAr ? (outcome === 'CANCELLED' ? "🚫 تم إلغاء الحجز وإعادة إتاحة الوحدة في المخزون المتاح." : "💰 تم التحقق من استلام العربون بنجاح وتوليد مهمة إعداد مسودة العقد (Stage G)!") : (outcome === 'CANCELLED' ? "Reservation cancelled and unit released." : "Deposit verified and contract drafting task spawned for Legal!"), "success");
            } else if (templateId === 'TASK_CONTRACT_DRAFT') {
                showToast(isAr ? "📝 تم إعداد مسودة العقد وتوليد مهمة المراجعة القانونية الداخلية!" : "📝 Contract draft created and internal legal review task spawned!", "success");
            } else if (templateId === 'TASK_CONTRACT_INTERNAL_REVIEW') {
                showToast(isAr ? "⚖️ تمت المراجعة القانونية بنجاح وترقية العقد للتوقيع وإشعار العميل!" : "⚖️ Legal review approved! Moved to signature stage with instructions sent to client!", "success");
            } else if (templateId === 'TASK_CONTRACT_SIGNATURE') {
                showToast(isAr ? "✍️ تم توثيق توقيع العقد رسمياً وجدولة الدفعات ومطابقة الحسابات!" : "✍️ Signed contract recorded! Reservation converted and installments scheduled!", "success");
            } else if (templateId === 'TASK_CONTRACT_HANDOVER') {
                showToast(isAr ? "🏆 تم إتمام تسليم العقار وإغلاق الصفقة (CLOSED_WON) وتحديث الوحدة إلى مباعة!" : "🏆 Property handover completed! Deal closed as WON and unit marked as SOLD!", "success");
            } else if (templateId === 'TASK_CONTRACT_RECONCILIATION') {
                showToast(isAr ? "💳 تم التحقق من مطابقة الدفعات والقيود المالية بنجاح!" : "💳 Financial reconciliation verified successfully!", "success");
            } else if (templateId === 'TASK_INVEST_COMPARE_RETURNS') {
                showToast(isAr ? "📈 تم إنجاز دراسة ومقارنة العوائد الاستثمارية للوحدات وإصدار التقرير المالي المعتمد بنجاح!" : "📈 Investment returns compared and official comparative report generated successfully!", "success");
            } else if (templateId === 'TASK_INVEST_INSPECTION_REPORT') {
                showToast(isAr ? "🏢 تم حفظ تقرير الفحص الفني والاستثماري النافي للجهالة بنجاح واحتساب مؤشرات NOI والـ Cap Rate وتوليد مهمة تدقيق الفرضيات المالية!" : "🏢 Due diligence report saved and financial validation task spawned!", "success");
            } else if (templateId === 'TASK_INVEST_NEGOTIATE_PRICE_DISCOUNT') {
                showToast(isAr ? "🤝 تم اعتماد نتائج التفاوض السعري وتحديث معطيات الاستثمار ومهمة خط الأساس بنجاح!" : "🤝 Price negotiation results saved and baseline data updated!", "success");
            } else if (templateId === 'TASK_INVEST_PREPARE_ACQUISITION_OFFER') {
                showToast(isAr ? "🔒 تم قبول عرض الاستحواذ بنجاح وحجز الأصل الاستثماري (RESERVED) وتوثيق سند العربون!" : "🔒 Acquisition offer accepted, unit reserved, and earnest money certificate archived!", "success");
            } else if (templateId === 'TASK_INVEST_BASELINE_PERFORMANCE') {
                showToast(isAr ? "🏆 تم تأسيس خط الأساس الاستثماري وتحديث حالة الوحدة إلى مباعة (SOLD) ونقل الملكية للمستثمر!" : "🏆 Investment baseline established, unit marked as SOLD, and ownership transferred!", "success");
            } else if (templateId === 'TASK_INVEST_MONITOR_ACTUAL_RETURNS') {
                showToast(isAr ? "📈 تم تسجيل ومطابقة العوائد التأجيرية الفعلية بخط الأساس بنجاح!" : "📈 Actual returns monitored and variance calculated!", "success");
            } else if (templateId === 'TASK_INVEST_PORTFOLIO_REVIEW') {
                showToast(isAr ? "💼 تم اعتماد التوصية الاستراتيجية للمحفظة الاستثمارية بنجاح!" : "💼 Portfolio strategic review completed successfully!", "success");
            } else if (templateId === 'TASK_RESERVATION_DOCUMENTS') {
                showToast(isAr ? "📁 تم توثيق وفحص المستندات الإلزامية بنجاح وترقية المعاملة لإعداد العقد!" : "📁 Documents verified and contract drafting stage unlocked!", "success");
            } else if (templateId === 'TASK_RENT_PREPARE_TENANCY' || outcome === 'AGREEMENT_EXECUTED') {
                showToast(isAr ? "📝 تم إبرام وتوثيق عقد الإيجار ورقم شبكة إيجار الموحد وتوليد جدول الأقساط وأرشفة العقد بنجاح!" : "Tenancy agreement executed with Ejar number and installments scheduled!", "success");
            } else if (templateId === 'TASK_RENT_COLLECTION_MONITORING') {
                showToast(isAr ? "💳 تم تسجيل وتدقيق سداد الدفعة الإيجارية بنجاح!" : "💳 Rent collection logged and verified successfully!", "success");
            } else if (templateId === 'TASK_COMMISSION_SETTLEMENT') {
                showToast(isAr ? "💼 تم اعتماد وتوثيق صرف عمولة الوسيط بنجاح!" : "💼 Broker commission approved and settled successfully!", "success");
            } else if (templateId === 'TASK_COLLECT_SAUDI_FEES') {
                showToast(isAr ? "⚖️ تم توثيق وتوريد الرسوم والضرائب النظامية والفاتورة الإلكترونية بنجاح!" : "⚖️ Saudi taxes and statutory fees verified successfully!", "success");
            } else if (templateId === 'TASK_RESERVATION_EXPIRY_REVIEW') {
                showToast(isAr ? "⏳ تمت معالجة قرار مهلة الحجز وتحديث حالة الوحدة بنجاح!" : "⏳ Reservation expiry review processed successfully!", "success");
            } else {
                showToast(isAr ? "تم تسجيل النتيجة وتحديث حالة المعاملة بنجاح." : "Outcome saved and record status updated successfully.", "info");
            }
            showUndoBanner(taskId, document.getElementById('comp-task-name')?.textContent || `Task #${taskId}`);
            loadTasks();
            loadSummary();
            loadActivities();
        } else {
            const err = await res.json().catch(() => ({ detail: `HTTP ${res.status}: ${res.statusText || 'Server Error'}` }));
            alert((currentLang === 'ar' ? "خطأ: " : "Error: ") + (err.detail || JSON.stringify(err)));
        }
    } catch (err) {
        alert("Error: " + err.message);
    }
}

window.registerTasksModule('07-completion-engine');
