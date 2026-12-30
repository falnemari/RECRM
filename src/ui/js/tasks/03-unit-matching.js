/**
 * ============================================================================
 * وحدة شاشة المهام (03): مطابقة وترشيح الوحدات العقارية وجدولة وحدات المعاينة
 * File: src/ui/js/tasks/03-unit-matching.js
 * ============================================================================
 * الهدف والمسؤولية:
 *   إدارة منظومة البحث في المخزون العقاري ومطابقة مواصفات طلب/فرصة العميل
 *   (المدينة، غرض الطرح بيع/إيجار/استثمار، نوع العقار، عدد الغرف، والسقف السعري)،
 *   وربط أو فك ارتباط الوحدات بالفرصة، وإرسال الترشيحات عبر الواتساب، وتجهيز
 *   قائمة الوحدات في مهمة جدولة الزيارة الميدانية.
 *
 * ملاحظة معمارية:
 *   عزل هذا الملف يمنع تماماً أي تعديل في بطاقات معاينة الوحدات من التأثير على
 *   تحميل جدول المهام الرئيسي أو بقية مسارات المهام.
 *
 * المسارات الخلفية المرتبطة:
 *   - GET    /api/v1/units?page_size=100
 *   - GET    /api/v1/sales/opportunities/{opp_id}/units
 *   - POST   /api/v1/opportunities/{opp_id}/units
 *   - DELETE /api/v1/opportunities/{opp_id}/units/{unit_id}
 *   - POST   /api/v1/opportunities/{opp_id}/present-units
 * ============================================================================
 */

// --- Opportunity Units Matching & Allocation Subsystem ---
let cachedInventoryUnits = [];
let cachedPropertyTypes = [];
let cachedCities = [];
let currentOppInModal = null;
let currentModalOppUnits = [];
let savedUnitSearchFilters = {
    keyword: '',
    typeId: '',
    cityId: '',
    listingPurpose: '',
    minBeds: '',
    maxPrice: ''
};

/**
 * formatBudgetDisplay: تنسيق نطاق الميزانية (الحد الأدنى والأعلى أو القيمة المتوقعة) بصيغة مالية واضحة مع العملة.
 */
function formatBudgetDisplay(bMin, bMax, expVal, isAr) {
    if (bMin != null && bMax != null) {
        return `${Number(bMin).toLocaleString()} - ${Number(bMax).toLocaleString()} ${isAr ? 'ر.س' : 'SAR'}`;
    } else if (bMax != null) {
        return `${isAr ? 'حتى' : 'Up to'} ${Number(bMax).toLocaleString()} ${isAr ? 'ر.س' : 'SAR'}`;
    } else if (bMin != null) {
        return `${isAr ? 'من' : 'From'} ${Number(bMin).toLocaleString()} ${isAr ? 'ر.س' : 'SAR'}`;
    } else if (expVal != null && expVal > 0) {
        return `~${Number(expVal).toLocaleString()} ${isAr ? 'ر.س' : 'SAR'}`;
    }
    return isAr ? 'غير محدد' : 'Not specified';
}

/**
 * getInventoryUnits: جلب وحدات المخزون العقاري من (/api/v1/units) مع التخزين المؤقت لتسريع الفلترة اللحظية.
 */
async function getInventoryUnits(force = false) {
    if (!force && cachedInventoryUnits && cachedInventoryUnits.length > 0) return cachedInventoryUnits;
    try {
        const res = await fetch(`${API_BASE}/api/v1/units?page_size=100`);
        if (res.ok) {
            const json = await res.json();
            cachedInventoryUnits = json.data || [];
        }
    } catch (e) {
        console.warn('Failed to load inventory units:', e);
    }
    return cachedInventoryUnits;
}

/**
 * getPropertyTypes: جلب قائمة أنواع العقارات المعتمدة وتخزينها مؤقتاً لمحرك المطابقة.
 */
async function getPropertyTypes() {
    if (cachedPropertyTypes && cachedPropertyTypes.length > 0) return cachedPropertyTypes;
    try {
        const res = await fetch(`${API_BASE}/api/v1/property-types`);
        if (res.ok) {
            const json = await res.json();
            cachedPropertyTypes = json.data || [];
        }
    } catch (e) {
        console.warn('Failed to load property types:', e);
    }
    return cachedPropertyTypes;
}

/**
 * getCities: جلب قائمة المدن المعتمدة وتخزينها مؤقتاً لمحرك المطابقة.
 */
async function getCities() {
    if (cachedCities && cachedCities.length > 0) return cachedCities;
    try {
        const res = await fetch(`${API_BASE}/api/v1/cities`);
        if (res.ok) {
            const json = await res.json();
            cachedCities = json.data || [];
        }
    } catch (e) {
        console.warn('Failed to load cities:', e);
    }
    return cachedCities;
}

/**
 * openOppUnitsMatchingModalFromTask: فتح نافذة مطابقة وتخصيص الوحدات العقارية مباشرة من داخل نافذة تنفيذ المهمة الحالية.
 */
function openOppUnitsMatchingModalFromTask() {
    const t = window.currentExecutingTask;
    const opp = window.currentExecutingOpp;
    const lead = window.currentExecutingLead;
    const oppId = (t && t.opportunity_id) || (opp && opp.opportunity_id) || (lead && lead.opportunity_id);
    if (!oppId) {
        alert(currentLang === 'ar' ? '⚠️ لا يوجد معرف صفقة/فرصة مرتبط بهذه المهمة' : '⚠️ No opportunity linked to this task');
        return;
    }
    const oppTitle = (opp && opp.customer_name) || (t && t.customer_name) || (lead && lead.customer_name) || (opp && opp.title) || 'الصفقة';
    viewOpportunityUnits(oppId, oppTitle);
}

/**
 * viewOpportunityUnits: بناء وفتح النافذة الكاملة لإدارة ومطابقة الوحدات المرتبطة بالفرصة البيعية أو التأجيرية.
 */
async function viewOpportunityUnits(oppId, oppTitle) {
    const modal = document.getElementById('opp-units-modal');
    const titleEl = document.getElementById('opp-units-modal-title');
    const bodyEl = document.getElementById('opp-units-modal-body');
    const isAr = currentLang === 'ar';

    titleEl.innerHTML = `<span>🏢</span> <span>${isAr ? 'تخصيص ومطابقة الوحدات للصفقة' : 'Assign & Match Property Units for Deal'}: <strong>${oppTitle}</strong> <span class="id-badge">${oppId}</span></span>`;
    bodyEl.innerHTML = `<div style="text-align: center; padding: 40px; color: var(--text-muted);"><div style="font-size: 1.5em; margin-bottom: 8px;">⏳</div>${isAr ? 'جاري تحميل تفضيلات العميل ومخزون العقارات...' : 'Loading customer inquiry & inventory units...'}</div>`;
    modal.style.display = 'flex';
    modal.classList.add('show');

    try {
        let opp = (window.currentExecutingOpp && window.currentExecutingOpp.opportunity_id === oppId) ? window.currentExecutingOpp : null;
        const [unitsRes, invUnits, pTypes, cities] = await Promise.all([
            fetch(`${API_BASE}/api/v1/sales/opportunities/${oppId}/units`),
            getInventoryUnits(),
            getPropertyTypes(),
            getCities()
        ]);

        if (!opp) {
            try {
                const oppRes = await fetch(`${API_BASE}/api/v1/opportunities/${oppId}`);
                if (oppRes.ok) {
                    const oppJson = await oppRes.json();
                    opp = oppJson.data;
                }
            } catch (e) {
                console.warn('Could not fetch single opportunity:', e);
            }
        }
        currentOppInModal = opp || { opportunity_id: oppId, title: oppTitle };

        if (!unitsRes.ok) throw new Error('Units fetch failed');
        const json = await unitsRes.json();
        currentModalOppUnits = json.data || [];

        // 1. Customer Inquiry & Desired Unit Specs Banner
        const inq = (currentOppInModal.inquiry_type || 'BUY').toUpperCase();
        let reqInquiry = `<span style="color: #94a3b8;">${isAr ? 'غير محدد' : 'Not specified'}</span>`;
        if (inq === 'RENT') {
            reqInquiry = isAr ? '🔑 إيجار (RENT)' : '🔑 Rent';
        } else if (inq === 'INVESTMENT' || inq === 'INVEST') {
            reqInquiry = isAr ? '📈 استثمار (INVESTMENT)' : '📈 Investment';
        } else if (inq === 'BUY' || inq === 'SALE') {
            reqInquiry = isAr ? '🏠 شراء (BUY)' : '🏠 Buy';
        }

        const reqTypeName = (isAr 
            ? (currentOppInModal.preferred_property_type_name_ar || currentOppInModal.preferred_property_type_name)
            : (currentOppInModal.preferred_property_type_name || currentOppInModal.preferred_property_type_name_ar));
        const reqType = reqTypeName 
            ? `🏢 ${reqTypeName}` 
            : `<span style="color: #94a3b8;">${isAr ? 'أي نوع عقار' : 'Any property type'}</span>`;

        const reqBeds = currentOppInModal.bedrooms_min != null 
            ? `🛏️ ≥ ${currentOppInModal.bedrooms_min} ${isAr ? 'غرف' : 'Beds'}` 
            : `<span style="color: #94a3b8;">${isAr ? 'أي عدد' : 'Any'}</span>`;

        const reqArea = currentOppInModal.area_min_sqm != null 
            ? `📐 ≥ ${currentOppInModal.area_min_sqm} m²` 
            : `<span style="color: #94a3b8;">--</span>`;

        const reqCityName = (isAr 
            ? (currentOppInModal.preferred_city_name_ar || currentOppInModal.preferred_city_name)
            : (currentOppInModal.preferred_city_name || currentOppInModal.preferred_city_name_ar)) || '';
        const reqCityDisplay = reqCityName 
            ? `<span style="color: #0284c7; font-weight: 700;">📍 ${reqCityName}</span>` 
            : `<span style="color: #94a3b8;">${isAr ? 'أي مدينة' : 'Any City'}</span>`;

        const budgetFormatted = formatBudgetDisplay(currentOppInModal.budget_min, currentOppInModal.budget_max, currentOppInModal.expected_value, isAr);

        const inquiryBannerHtml = `
            <div style="background: linear-gradient(135deg, #f0fdf4 0%, #f0f9ff 100%); border: 1.5px solid #bae6fd; border-radius: 8px; padding: 14px 16px; margin-bottom: 16px; box-shadow: 0 1px 3px rgba(0,0,0,0.05);">
                <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px; border-bottom: 1px dashed #cbd5e1; padding-bottom: 8px; flex-wrap: wrap; gap: 8px;">
                    <div style="font-weight: 700; color: #0369a1; font-size: 0.95em; display: flex; align-items: center; gap: 6px;">
                        <span>🎯</span>
                        <span>${isAr ? 'مواصفات العقار المطلوب من العميل ومطابقة المخزون' : 'Customer Inquiry Specs & Inventory Matching'}</span>
                    </div>
                    <div style="font-size: 0.85em; color: var(--navy); font-weight: 600; display: flex; align-items: center; gap: 8px;">
                        <span>👤 ${currentOppInModal.customer_name || oppTitle}</span>
                        ${currentOppInModal.customer_mobile ? `<span style="direction: ltr; color: var(--text-muted); font-size: 0.9em;">📞 ${currentOppInModal.customer_mobile}</span>` : ''}
                    </div>
                </div>
                
                <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(130px, 1fr)); gap: 8px; font-size: 0.84em;">
                    <div style="background: #ffffff; padding: 8px 10px; border-radius: 6px; border: 1px solid #e2e8f0;">
                        <div style="color: var(--text-muted); font-size: 0.78em; margin-bottom: 2px;">${isAr ? 'نوع العملية' : 'Inquiry Type'}</div>
                        <div style="font-weight: 700; color: #0284c7;">${reqInquiry}</div>
                    </div>
                    <div style="background: #ffffff; padding: 8px 10px; border-radius: 6px; border: 1.5px solid #bae6fd; background-color: #f0f9ff;">
                        <div style="color: #0369a1; font-size: 0.78em; margin-bottom: 2px; font-weight: 700;">${isAr ? 'المدينة المطلوبة للصفقة' : 'Target Deal City'}</div>
                        <div>${reqCityDisplay}</div>
                    </div>
                    <div style="background: #ffffff; padding: 8px 10px; border-radius: 6px; border: 1px solid #e2e8f0;">
                        <div style="color: var(--text-muted); font-size: 0.78em; margin-bottom: 2px;">${isAr ? 'نوع العقار المطلوب' : 'Property Type'}</div>
                        <div style="font-weight: 700; color: var(--navy);">${reqType}</div>
                    </div>
                    <div style="background: #ffffff; padding: 8px 10px; border-radius: 6px; border: 1px solid #e2e8f0;">
                        <div style="color: var(--text-muted); font-size: 0.78em; margin-bottom: 2px;">${isAr ? 'الميزانية المحددة' : 'Budget Range'}</div>
                        <div style="font-weight: 700; color: #16a34a;">💰 ${budgetFormatted}</div>
                    </div>
                    <div style="background: #ffffff; padding: 8px 10px; border-radius: 6px; border: 1px solid #e2e8f0;">
                        <div style="color: var(--text-muted); font-size: 0.78em; margin-bottom: 2px;">${isAr ? 'المواصفات المطلوبة' : 'Desired Specs'}</div>
                        <div style="font-weight: 700; color: var(--navy);">${reqBeds} • ${reqArea}</div>
                    </div>
                </div>
            </div>
        `;

        // 2. Filter Options Setup
        const dealCityId = currentOppInModal.preferred_city_id || '';
        const activeCityId = (savedUnitSearchFilters.cityId !== undefined && savedUnitSearchFilters.cityId !== '') 
            ? savedUnitSearchFilters.cityId 
            : dealCityId;

        const cityOptions = cities.map(c => {
            const cName = isAr ? (c.name_ar || c.name_en) : (c.name_en || c.name_ar);
            const isDealCity = c.city_id === dealCityId;
            const isSelected = c.city_id === activeCityId;
            const suffix = isDealCity ? ` ★ [${isAr ? 'المدينة المطلوبة للصفقة' : 'Deal Target City'}]` : '';
            return `<option value="${c.city_id}" ${isSelected ? 'selected' : ''}>${cName}${suffix}</option>`;
        }).join('');

        const savedKw = savedUnitSearchFilters.keyword || '';
        const savedTypeId = savedUnitSearchFilters.typeId || '';
        const savedPurpose = savedUnitSearchFilters.listingPurpose || '';
        const savedBeds = savedUnitSearchFilters.minBeds || '';
        const savedMaxPrice = savedUnitSearchFilters.maxPrice || '';

        const typeOptions = pTypes.map(pt => 
            `<option value="${pt.property_type_id}" ${pt.property_type_id === savedTypeId ? 'selected' : ''}>${isAr ? (pt.name_ar || pt.name_en) : (pt.name_en || pt.name_ar)}</option>`
        ).join('');

        const maxPriceLabel = inq === 'RENT'
            ? (isAr ? 'أقصى ميزانية إيجار سنوي (ريال)' : 'Max Annual Rent Budget (SAR)')
            : (inq === 'INVESTMENT' || inq === 'INVEST'
                ? (isAr ? 'أقصى ميزانية بيع استثماري (ريال)' : 'Max Investment Sell Budget (SAR)')
                : (isAr ? 'أقصى ميزانية شراء (ريال)' : 'Max Purchase Budget (SAR)'));

        const offeredPriceLabel = inq === 'RENT'
            ? (isAr ? 'ميزانية / سعر الإيجار المقترح (ريال/سنوي)' : 'Proposed Rent Budget (SAR/yr)')
            : (inq === 'INVESTMENT' || inq === 'INVEST'
                ? (isAr ? 'ميزانية / سعر البيع الاستثماري (ريال)' : 'Investment Sell Budget (SAR)')
                : (isAr ? 'ميزانية / سعر الشراء المعروض (ريال)' : 'Offered Purchase Budget (SAR)'));

        // 3. Smart Search & Assign Card
        const searchAndAssignHtml = `
            <div style="background: #f8fafc; border: 1.5px solid #cbd5e1; border-radius: 8px; padding: 14px; margin-bottom: 16px;">
                <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px; flex-wrap: wrap; gap: 8px;">
                    <h4 style="margin: 0; font-size: 0.95em; color: var(--navy); display: flex; align-items: center; gap: 6px;">
                        <span>🔍</span>
                        <span>${isAr ? 'البحث في مخزون العقارات ومطابقة طلب العميل' : 'Search Inventory & Match Customer Criteria'}</span>
                    </h4>
                    <div style="display: flex; gap: 6px;">
                        <button type="button" class="btn-sm" onclick="autoMatchLeadFilters()" style="background: #0284c7; color: white; border: none; font-weight: 600; padding: 5px 12px; border-radius: 5px; cursor: pointer;" title="Autofill filters with customer inquiry requirements">
                            ⚡ ${isAr ? 'مطابقة تلقائية لطلب العميل' : 'Auto-Match Lead Criteria'}
                        </button>
                        <button type="button" class="btn-sm" onclick="resetUnitSearchFilters()" style="background: #e2e8f0; color: #334155; border: 1px solid #cbd5e1; padding: 5px 10px; border-radius: 5px; cursor: pointer;">
                            🔄 ${isAr ? 'إلغاء الفلاتر' : 'Reset'}
                        </button>
                    </div>
                </div>

                <!-- In-modal notification banner -->
                <div id="opp-unit-notice" style="display: none; margin-bottom: 10px; padding: 8px 12px; border-radius: 6px; font-size: 0.88em; font-weight: 600;"></div>

                <!-- Filter inputs grid -->
                <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); gap: 10px; margin-bottom: 12px; background: #ffffff; padding: 10px; border-radius: 6px; border: 1px solid #e2e8f0;">
                    <div>
                        <label style="display: block; font-size: 0.76em; font-weight: 600; margin-bottom: 3px; color: var(--text-muted);">${isAr ? 'بحث بالاسم / الرقم / المالك' : 'Keyword / Unit # / Owner'}</label>
                        <input type="text" id="unit-filter-keyword" value="${savedKw}" placeholder="${isAr ? 'بحث...' : 'Search units...'}" oninput="applyUnitFilters()" onkeydown="if(event.key==='Enter'){event.preventDefault(); applyUnitFilters();}" style="width: 100%; box-sizing: border-box; padding: 6px 10px; border-radius: 5px; border: 1px solid var(--border); font-size: 0.85em; background: #fff;">
                    </div>

                    <div>
                        <label style="display: block; font-size: 0.76em; font-weight: 600; margin-bottom: 3px; color: var(--text-muted);">${isAr ? 'المدينة' : 'City'}</label>
                        <select id="unit-filter-city" onchange="applyUnitFilters()" style="width: 100%; box-sizing: border-box; padding: 6px 10px; border-radius: 5px; border: 1px solid var(--border); font-size: 0.85em; background: #fff;">
                            <option value="">-- ${isAr ? 'كافة المدن' : 'All Cities'} --</option>
                            ${cityOptions}
                        </select>
                    </div>

                    <div>
                        <label style="display: block; font-size: 0.76em; font-weight: 600; margin-bottom: 3px; color: var(--text-muted);">${isAr ? 'غرض الوحدة / نوع الطرح' : 'Listing Purpose'}</label>
                        <select id="unit-filter-purpose" onchange="applyUnitFilters()" style="width: 100%; box-sizing: border-box; padding: 6px 10px; border-radius: 5px; border: 1px solid var(--border); font-size: 0.85em; background: #fff;">
                            <option value="" ${savedPurpose === '' ? 'selected' : ''}>-- ${isAr ? 'المتوافق تلقائياً مع العملية' : 'Compatible with Inquiry'} --</option>
                            <option value="SALE" ${savedPurpose === 'SALE' ? 'selected' : ''}>${isAr ? 'بيع (SALE)' : 'Sale (SALE)'}</option>
                            <option value="RENT" ${savedPurpose === 'RENT' ? 'selected' : ''}>${isAr ? 'إيجار (RENT)' : 'Rent (RENT)'}</option>
                            <option value="INVESTMENT" ${savedPurpose === 'INVESTMENT' ? 'selected' : ''}>${isAr ? 'استثمار (INVESTMENT)' : 'Investment (INVESTMENT)'}</option>
                            <option value="ALL" ${savedPurpose === 'ALL' ? 'selected' : ''}>${isAr ? 'شامل لكافة الأغراض (ALL)' : 'Multi-purpose (ALL)'}</option>
                            <option value="ANY" ${savedPurpose === 'ANY' ? 'selected' : ''}>-- ${isAr ? 'أي طرح دون تصفية' : 'Any Purpose'} --</option>
                        </select>
                    </div>

                    <div>
                        <label style="display: block; font-size: 0.76em; font-weight: 600; margin-bottom: 3px; color: var(--text-muted);">${isAr ? 'نوع العقار' : 'Property Type'}</label>
                        <select id="unit-filter-type" onchange="applyUnitFilters()" style="width: 100%; box-sizing: border-box; padding: 6px 10px; border-radius: 5px; border: 1px solid var(--border); font-size: 0.85em; background: #fff;">
                            <option value="">-- ${isAr ? 'الكل (جميع الأنواع)' : 'All Property Types'} --</option>
                            ${typeOptions}
                        </select>
                    </div>

                    <div>
                        <label style="display: block; font-size: 0.76em; font-weight: 600; margin-bottom: 3px; color: var(--text-muted);">${isAr ? 'عدد الغرف الأدنى' : 'Bedrooms (Min)'}</label>
                        <select id="unit-filter-beds" onchange="applyUnitFilters()" style="width: 100%; box-sizing: border-box; padding: 6px 10px; border-radius: 5px; border: 1px solid var(--border); font-size: 0.85em; background: #fff;">
                            <option value="" ${savedBeds === '' ? 'selected' : ''}>-- ${isAr ? 'الكل' : 'Any Bedrooms'} --</option>
                            <option value="0" ${savedBeds === '0' ? 'selected' : ''}>Studio (0)</option>
                            <option value="1" ${savedBeds === '1' ? 'selected' : ''}>1+ ${isAr ? 'غرفة' : 'Bed'}</option>
                            <option value="2" ${savedBeds === '2' ? 'selected' : ''}>2+ ${isAr ? 'غرف' : 'Beds'}</option>
                            <option value="3" ${savedBeds === '3' ? 'selected' : ''}>3+ ${isAr ? 'غرف' : 'Beds'}</option>
                            <option value="4" ${savedBeds === '4' ? 'selected' : ''}>4+ ${isAr ? 'غرف' : 'Beds'}</option>
                            <option value="5" ${savedBeds === '5' ? 'selected' : ''}>5+ ${isAr ? 'غرف' : 'Beds'}</option>
                        </select>
                    </div>

                    <div>
                        <label style="display: block; font-size: 0.76em; font-weight: 600; margin-bottom: 3px; color: var(--text-muted);">${maxPriceLabel}</label>
                        <input type="number" id="unit-filter-maxprice" value="${savedMaxPrice}" placeholder="${isAr ? 'مثال: 500000' : 'e.g. 500000'}" oninput="applyUnitFilters()" onkeydown="if(event.key==='Enter'){event.preventDefault(); applyUnitFilters();}" style="width: 100%; box-sizing: border-box; padding: 6px 10px; border-radius: 5px; border: 1px solid var(--border); font-size: 0.85em; background: #fff;">
                    </div>
                </div>

                <!-- Include Reserved Units Toggle -->
                <div style="margin-bottom: 12px; display: flex; align-items: center; gap: 8px; background: #fffbeb; border: 1px dashed #fcd34d; padding: 6px 12px; border-radius: 6px;">
                    <input type="checkbox" id="unit-filter-include-reserved" onchange="applyUnitFilters()" style="cursor: pointer; width: 16px; height: 16px;">
                    <label for="unit-filter-include-reserved" style="cursor: pointer; font-size: 0.82em; font-weight: 700; color: #92400e;">
                        ⚠️ ${isAr ? 'إظهار الوحدات المحجوزة كعروض بديلة / احتياطية (Include Reserved Units as Backup Offers)' : 'Include Reserved Units (as Backup Offers)'}
                    </label>
                </div>

                <!-- Match stats badge and assign form -->
                <div style="border-top: 1px solid #e2e8f0; padding-top: 10px;">
                    <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px;">
                        <span id="unit-match-count-badge" style="font-size: 0.8em; font-weight: 600; color: #0284c7; background: #e0f2fe; padding: 3px 8px; border-radius: 4px;">
                            ${isAr ? 'الوحدات المطابقة:' : 'Matching Units:'} ...
                        </span>
                        <span style="font-size: 0.78em; color: var(--text-muted);">
                            ${isAr ? 'اختر الوحدة المناسبة من القائمة ثم اضغط على زر الربط' : 'Select matching unit and click Link Unit'}
                        </span>
                    </div>

                    <form onsubmit="submitAssignUnitToOpp(event, '${oppId}', '${encodeURIComponent(oppTitle)}')">
                        <div style="display: flex; gap: 10px; flex-wrap: wrap; align-items: flex-end;">
                            <div style="flex: 3; min-width: 250px;">
                                <label style="display: block; font-size: 0.8em; margin-bottom: 4px; font-weight: 600;">${isAr ? 'اختر الوحدة المطابقة من القائمة *' : 'Select Matching Unit *'}</label>
                                <select id="assign-unit-select" required onchange="onSelectedUnitChange()" style="width: 100%; padding: 8px 10px; border-radius: 6px; border: 1px solid var(--border); font-size: 0.88em; background: #fff;">
                                    <option value="">-- ${isAr ? 'جاري تحميل الوحدات...' : 'Loading units...'} --</option>
                                </select>
                            </div>
                            <div style="flex: 1.5; min-width: 130px;">
                                <label style="display: block; font-size: 0.8em; margin-bottom: 4px; font-weight: 600;">${offeredPriceLabel}</label>
                                <input type="number" id="assign-unit-price" placeholder="e.g. 500000" style="width: 100%; box-sizing: border-box; padding: 7px 10px; border-radius: 6px; border: 1px solid var(--border); font-size: 0.88em; background: #fff;">
                            </div>
                            <div style="display: flex; align-items: center; gap: 6px; padding-bottom: 8px;">
                                <input type="checkbox" id="assign-unit-primary" checked style="cursor: pointer;">
                                <label for="assign-unit-primary" style="font-size: 0.82em; font-weight: 600; cursor: pointer;">${isAr ? 'الوحدة الرئيسية ★' : 'Primary Unit ★'}</label>
                            </div>
                            <div>
                                <button type="submit" class="btn-primary" style="padding: 8px 16px; font-size: 0.88em; border-radius: 6px; background: #0284c7; display: flex; align-items: center; gap: 6px;">
                                    <span>✓</span> <span>${isAr ? 'ربط الوحدة بالصفقة' : 'Link Unit to Deal'}</span>
                                </button>
                            </div>
                        </div>

                        <!-- Selected Unit Preview Card -->
                        <div id="selected-unit-preview" style="display: none; margin-top: 10px; background: #fff; border: 1px solid #bfdbfe; border-radius: 6px; padding: 8px 12px; font-size: 0.83em;">
                        </div>
                    </form>
                </div>
            </div>
        `;

        // 4. Currently Assigned Units Table Container
        const tableContainerHtml = `<div id="opp-assigned-units-container">${buildAssignedUnitsTableHtml(oppId, oppTitle, currentModalOppUnits, isAr)}</div>`;

        bodyEl.innerHTML = inquiryBannerHtml + searchAndAssignHtml + tableContainerHtml;

        // Sync select values if needed
        if (savedTypeId) {
            const tSel = document.getElementById('unit-filter-type');
            if (tSel) tSel.value = savedTypeId;
        }
        if (activeCityId) {
            const cSel = document.getElementById('unit-filter-city');
            if (cSel) cSel.value = activeCityId;
        }
        if (savedBeds !== '') {
            const bSel = document.getElementById('unit-filter-beds');
            if (bSel) bSel.value = savedBeds;
        }

        // Initialize unit filters
        applyUnitFilters();

    } catch (err) {
        console.error(err);
        bodyEl.innerHTML = `<div style="color: red; padding: 20px; text-align: center;">Error loading opportunity units: ${err.message}</div>`;
    }
}

/**
 * closeOppUnitsModal: إغلاق نافذة مطابقة الوحدات وتنظيف عناصرها المؤقتة.
 */
function closeOppUnitsModal() {
    const m = document.getElementById('opp-units-modal');
    if (m) {
        m.style.display = 'none';
        m.classList.remove('show');
    }
    if (window.currentExecutingTask) {
        populateMatchingUnits(window.currentExecutingTask);
    }
}

/**
 * buildAssignedUnitsTableHtml: توليد جدول HTML للوحدات المربوطة حالياً بالفرصة مع حالة كل وحدة وسعر الطرح.
 */
function buildAssignedUnitsTableHtml(oppId, oppTitle, units, isAr) {
    if (!units || units.length === 0) {
        return `<div style="text-align: center; padding: 22px; color: var(--text-muted); background: #f8fafc; border-radius: 6px; border: 1px dashed var(--border);">${isAr ? 'لا توجد وحدات مرتبطة بهذه الفرصة حالياً. استخدم نموذج البحث أعلاه لربط وحدة.' : 'No units linked to this opportunity yet. Use the search form above to assign a unit.'}</div>`;
    }
    const inq = (currentOppInModal?.inquiry_type || 'BUY').toUpperCase();
    const isRent = inq === 'RENT';
    const isInvest = inq === 'INVESTMENT' || inq === 'INVEST';

    const budgetHeader = isRent 
        ? (isAr ? 'ميزانية الإيجار السنوي' : 'Rent Budget (SAR/yr)')
        : (isInvest ? (isAr ? 'ميزانية البيع الاستثماري' : 'Investment Sell Budget') : (isAr ? 'ميزانية الشراء المطلوبة' : 'Purchase / Sell Budget'));

    return `
        <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px; flex-wrap: wrap; gap: 8px;">
            <div style="font-weight: 700; font-size: 0.9em; color: var(--navy); display: flex; align-items: center; gap: 6px;">
                <span>🏢</span>
                <span>${isAr ? 'الوحدات المحددة حالياً لهذه الصفقة:' : 'Currently Assigned Units to Deal:'}</span>
            </div>
            <button type="button" class="btn-sm" onclick="sendMatchedPropertiesRecommendations('${oppId}')" style="background: #16a34a; color: white; border: none; font-weight: 600; padding: 6px 14px; border-radius: 5px; cursor: pointer; display: flex; align-items: center; gap: 6px;" title="Send WhatsApp Recommendations to client">
                <span>📲</span> <span>${isAr ? 'إرسال المقترحات عبر الواتساب (WhatsApp Recommendations)' : 'Send Recommendations via WhatsApp'}</span>
            </button>
        </div>
        <table style="width: 100%; border-collapse: collapse; font-size: 0.88em;">
            <thead>
                <tr style="background: #f1f5f9;">
                    <th style="padding: 8px 10px; border-bottom: 1px solid var(--border);">${isAr ? 'معرف الوحدة' : 'Unit ID'}</th>
                    <th style="padding: 8px 10px; border-bottom: 1px solid var(--border);">${isAr ? 'اسم / رقم الوحدة' : 'Unit Name / #'}</th>
                    <th style="padding: 8px 10px; border-bottom: 1px solid var(--border);">${isAr ? 'المدينة والنوع' : 'City & Type'}</th>
                    <th style="padding: 8px 10px; border-bottom: 1px solid var(--border);">${isAr ? 'طرح الوحدة' : 'Purpose'}</th>
                    <th style="padding: 8px 10px; border-bottom: 1px solid var(--border);">${isAr ? 'مالك العقار' : 'Unit Owner'}</th>
                    <th style="padding: 8px 10px; border-bottom: 1px solid var(--border);">${budgetHeader}</th>
                    ${isInvest ? `<th style="padding: 8px 10px; border-bottom: 1px solid var(--border);">${isAr ? 'العائد المتوقع (ROI)' : 'Expected ROI'}</th>` : ''}
                    <th style="padding: 8px 10px; border-bottom: 1px solid var(--border);">${isAr ? 'الوحدة الرئيسية' : 'Primary Unit'}</th>
                    <th style="padding: 8px 10px; border-bottom: 1px solid var(--border); text-align: center;">${isAr ? 'الإجراء' : 'Action'}</th>
                </tr>
            </thead>
            <tbody>
                ${units.map(u => {
                    const ownerName = u.unit_owner_name || (isAr ? 'الوكالة / الإدارة' : 'Direct Agency');
                    const ownerMobile = u.unit_owner_mobile ? `<div style="font-size: 0.78em; color: var(--text-muted); direction: ltr;">${u.unit_owner_mobile}</div>` : '';
                    const city = isAr ? (u.city_name_ar || u.city_name_en || '--') : (u.city_name_en || u.city_name_ar || '--');
                    const propType = isAr ? (u.property_type_name_ar || u.property_type_name_en || '--') : (u.property_type_name_en || u.property_type_name_ar || '--');
                    const purpVal = (u.listing_purpose || 'ALL').toUpperCase();
                    let purpBadge = `<span class="badge" style="background: #f1f5f9; color: #475569; font-size: 0.8em;">${purpVal}</span>`;
                    if (purpVal === 'SALE') purpBadge = `<span class="badge" style="background: #eff6ff; color: #1d4ed8; font-size: 0.8em; font-weight: 700;">${isAr ? 'بيع' : 'SALE'}</span>`;
                    else if (purpVal === 'RENT') purpBadge = `<span class="badge" style="background: #f0fdf4; color: #15803d; font-size: 0.8em; font-weight: 700;">${isAr ? 'إيجار' : 'RENT'}</span>`;
                    else if (purpVal === 'INVESTMENT') purpBadge = `<span class="badge" style="background: #fdf4ff; color: #86198f; font-size: 0.8em; font-weight: 700;">${isAr ? 'استثمار' : 'INVEST'}</span>`;

                    let priceDisplay = '--';
                    if (isRent) {
                        const val = u.offered_price != null ? u.offered_price : u.rent_price;
                        priceDisplay = val != null ? `🔑 ${Number(val).toLocaleString()} SAR/yr` : '--';
                    } else {
                        const val = u.offered_price != null ? u.offered_price : u.asking_price;
                        priceDisplay = val != null ? `${isInvest ? '💼' : '🏠'} ${Number(val).toLocaleString()} SAR` : '--';
                    }

                    let roiColHtml = '';
                    if (isInvest) {
                        const sellVal = u.offered_price || u.asking_price;
                        const rentVal = u.rent_price;
                        if (sellVal && rentVal && sellVal > 0) {
                            const yld = ((rentVal / sellVal) * 100).toFixed(1);
                            roiColHtml = `<td style="padding: 8px 10px; border-bottom: 1px solid var(--border); font-weight: 700; color: #047857;">📈 ${yld}%</td>`;
                        } else {
                            roiColHtml = `<td style="padding: 8px 10px; border-bottom: 1px solid var(--border); color: var(--text-muted);">--</td>`;
                        }
                    }

                    return `
                    <tr>
                        <td style="padding: 8px 10px; border-bottom: 1px solid var(--border);"><span class="id-badge">${u.unit_id}</span></td>
                        <td style="padding: 8px 10px; border-bottom: 1px solid var(--border); font-weight: 600;">#${u.unit_number || u.unit_id}</td>
                        <td style="padding: 8px 10px; border-bottom: 1px solid var(--border);">
                            <div style="font-weight: 600; color: #0284c7;">📍 ${city}</div>
                            <div style="font-size: 0.8em; color: var(--text-muted);">${propType}</div>
                        </td>
                        <td style="padding: 8px 10px; border-bottom: 1px solid var(--border);">${purpBadge}</td>
                        <td style="padding: 8px 10px; border-bottom: 1px solid var(--border);">
                            <div style="font-weight: 600; color: var(--navy);">👤 ${ownerName}</div>
                            ${ownerMobile}
                        </td>
                        <td style="padding: 8px 10px; border-bottom: 1px solid var(--border); font-weight: 700; color: var(--primary);">
                            ${priceDisplay}
                        </td>
                        ${roiColHtml}
                        <td style="padding: 8px 10px; border-bottom: 1px solid var(--border);">
                            ${u.is_primary ? '<span class="badge" style="background:#dcfce7; color:#15803d; font-weight:700;">★ PRIMARY</span>' : '<span class="badge badge-normal">SECONDARY</span>'}
                        </td>
                        <td style="padding: 8px 10px; border-bottom: 1px solid var(--border); text-align: center; white-space: nowrap;">
                            <button type="button" class="btn-sm" style="background: #fee2e2; color: #991b1b; padding: 4px 10px; font-size: 0.82em; border-radius: 4px; border: 1px solid #fca5a5; cursor: pointer;" onclick="removeOpportunityUnit('${oppId}', '${u.unit_id}', '${encodeURIComponent(oppTitle)}')" title="Remove this unit link">🗑️ ${isAr ? 'فك الارتباط' : 'Remove'}</button>
                        </td>
                    </tr>
                `}).join('')}
            </tbody>
        </table>
    `;
}

/**
 * renderAssignedUnitsTable: تحديث جدول الوحدات المخصصة للفرصة في النافذة المفتوحة دون إعادة تحميل الفلاتر.
 */
function renderAssignedUnitsTable(oppId, oppTitle) {
    const container = document.getElementById('opp-assigned-units-container');
    if (!container) return;
    const isAr = currentLang === 'ar';
    container.innerHTML = buildAssignedUnitsTableHtml(oppId, oppTitle, currentModalOppUnits, isAr);
}

/**
 * showOppUnitNotice: عرض رسالة تنبيه أو نجاح مؤقتة داخل نافذة مطابقة الوحدات.
 */
function showOppUnitNotice(message, type = 'success') {
    const noticeEl = document.getElementById('opp-unit-notice');
    if (!noticeEl) return;
    noticeEl.style.display = 'block';
    if (type === 'success') {
        noticeEl.style.background = '#dcfce7';
        noticeEl.style.border = '1px solid #86efac';
        noticeEl.style.color = '#15803d';
    } else if (type === 'error') {
        noticeEl.style.background = '#fee2e2';
        noticeEl.style.border = '1px solid #fca5a5';
        noticeEl.style.color = '#991b1b';
    } else {
        noticeEl.style.background = '#e0f2fe';
        noticeEl.style.border = '1px solid #93c5fd';
        noticeEl.style.color = '#0369a1';
    }
    noticeEl.textContent = message;
    setTimeout(() => {
        if (noticeEl) noticeEl.style.display = 'none';
    }, 4500);
}

/**
 * formatUnitOptionText: بناء نص الخيار التفصيلي للوحدة العقارية في القائمة المنسدلة (المدينة، المالك، المساحة، السعر، وعلامة التوافق مع الميزانية).
 */
function formatUnitOptionText(u, isAr, targetBudgetMax) {
    const inq = (currentOppInModal?.inquiry_type || 'BUY').toUpperCase();
    const owner = u.owner_name || u.unit_owner_name || (isAr ? 'الوكالة / الإدارة' : 'Direct Agency');
    const ptObj = cachedPropertyTypes.find(p => p.property_type_id === u.property_type_id);
    const type = isAr 
        ? (u.property_type_name_ar || ptObj?.name_ar || u.property_type_name || 'عقار') 
        : (u.property_type_name_en || ptObj?.name_en || u.property_type_name || 'Unit');
    const beds = u.bedrooms != null ? ` | ${u.bedrooms} ${isAr ? 'غرف' : 'Beds'}` : '';
    const area = u.area_sqm != null ? ` | ${u.area_sqm} m²` : '';

    // City Tag
    const city = isAr 
        ? (u.city_name_ar || u.city_name_en || u.city_name || (isAr ? 'غير محدد' : 'N/A'))
        : (u.city_name_en || u.city_name_ar || u.city_name || 'N/A');
    const cityTag = `[📍 ${city}]`;

    // Listing Purpose Tag
    const purp = (u.listing_purpose || 'ALL').toUpperCase();
    let purpTag = `[${isAr ? 'طرح: شامل' : 'Purpose: ALL'}]`;
    if (purp === 'SALE') purpTag = `[${isAr ? 'طرح: بيع' : 'Purpose: SALE'}]`;
    else if (purp === 'RENT') purpTag = `[${isAr ? 'طرح: إيجار' : 'Purpose: RENT'}]`;
    else if (purp === 'INVESTMENT') purpTag = `[${isAr ? 'طرح: استثماري' : 'Purpose: INVEST'}]`;

    let reservedPrefix = '';
    if ((u.status || '').toUpperCase() === 'RESERVED') {
        reservedPrefix = `⚠️ [${isAr ? 'محجوزة' : 'RESERVED'}] `;
    }

    if (inq === 'RENT') {
        const rentVal = u.rent_price != null ? u.rent_price : null;
        const rentStr = rentVal != null ? ` | ${isAr ? 'إيجار:' : 'Rent:'} ${Number(rentVal).toLocaleString()} SAR/yr` : ` | ${isAr ? 'غير محدد للإيجار' : 'No Rent'}`;
        let budgetMatchStr = '';
        if (targetBudgetMax && rentVal && rentVal <= targetBudgetMax) {
            budgetMatchStr = isAr ? ' ✨ [ضمن ميزانية الإيجار]' : ' ✨ [Within Rent Budget]';
        }
        return `${reservedPrefix}${cityTag} [${u.unit_id}] #${u.unit_number} ${purpTag} (${isAr ? 'المالك:' : 'Owner:'} ${owner}) (${type}${beds}${area}${rentStr})${budgetMatchStr}`;
    } else if (inq === 'INVESTMENT' || inq === 'INVEST') {
        const askVal = u.asking_price != null ? u.asking_price : null;
        let roiStr = '';
        if (askVal && u.rent_price && askVal > 0) {
            const yieldPct = ((u.rent_price / askVal) * 100).toFixed(1);
            roiStr = ` (${isAr ? 'عائد:' : 'Yield:'} ${yieldPct}%)`;
        }
        const askStr = askVal != null ? ` | ${isAr ? 'سعر البيع:' : 'Sell Price:'} ${Number(askVal).toLocaleString()} SAR${roiStr}` : ` | ${isAr ? 'غير محدد للبيع' : 'No Sell Price'}`;
        let budgetMatchStr = '';
        if (targetBudgetMax && askVal && askVal <= targetBudgetMax) {
            budgetMatchStr = isAr ? ' ✨ [ضمن ميزانية الاستثمار]' : ' ✨ [Within Investment Budget]';
        }
        return `${reservedPrefix}${cityTag} [${u.unit_id}] #${u.unit_number} ${purpTag} (${isAr ? 'المالك:' : 'Owner:'} ${owner}) (${type}${area}${askStr})${budgetMatchStr}`;
    } else {
        // BUY
        const askVal = u.asking_price != null ? u.asking_price : null;
        const askStr = askVal != null ? ` | ${isAr ? 'سعر البيع:' : 'Sell Price:'} ${Number(askVal).toLocaleString()} SAR` : ` | ${isAr ? 'غير محدد للبيع' : 'No Sell Price'}`;
        let budgetMatchStr = '';
        if (targetBudgetMax && askVal && askVal <= targetBudgetMax) {
            budgetMatchStr = isAr ? ' ✨ [ضمن ميزانية الشراء]' : ' ✨ [Within Buy Budget]';
        }
        return `${reservedPrefix}${cityTag} [${u.unit_id}] #${u.unit_number} ${purpTag} (${isAr ? 'المالك:' : 'Owner:'} ${owner}) (${type}${beds}${area}${askStr})${budgetMatchStr}`;
    }
}

/**
 * applyUnitFilters: تطبيق فلاتر البحث المتعددة (الكلمة المفتاحية، المدينة، النوع، غرض الطرح، الغرف، السقف السعري، واستبعاد المباع/المؤجر).
 */
function applyUnitFilters() {
    const kwInput = document.getElementById('unit-filter-keyword');
    const typeSelect = document.getElementById('unit-filter-type');
    const citySelect = document.getElementById('unit-filter-city');
    const purposeSelect = document.getElementById('unit-filter-purpose');
    const bedsSelect = document.getElementById('unit-filter-beds');
    const priceInput = document.getElementById('unit-filter-maxprice');

    const kw = (kwInput ? kwInput.value : (savedUnitSearchFilters.keyword || '')).trim();
    const typeId = typeSelect ? typeSelect.value : (savedUnitSearchFilters.typeId || '');
    const cityId = citySelect ? citySelect.value : (savedUnitSearchFilters.cityId || '');
    const purposeVal = purposeSelect ? purposeSelect.value : (savedUnitSearchFilters.listingPurpose || '');
    const minBedsVal = bedsSelect ? bedsSelect.value : (savedUnitSearchFilters.minBeds || '');
    const maxPriceVal = priceInput ? priceInput.value : (savedUnitSearchFilters.maxPrice || '');

    savedUnitSearchFilters = {
        keyword: kw,
        typeId: typeId,
        cityId: cityId,
        listingPurpose: purposeVal,
        minBeds: minBedsVal,
        maxPrice: maxPriceVal
    };

    const kwLower = kw.toLowerCase();
    const minBeds = minBedsVal !== '' && minBedsVal != null ? parseInt(minBedsVal, 10) : null;
    const maxPrice = parseFloat(maxPriceVal) || null;

    const isAr = currentLang === 'ar';
    const inq = (currentOppInModal?.inquiry_type || 'BUY').toUpperCase();
    const isInquiryRent = inq === 'RENT';
    const includeReserved = document.getElementById('unit-filter-include-reserved')?.checked || false;

    const filtered = cachedInventoryUnits.filter(u => {
        const st = (u.status || 'AVAILABLE').toUpperCase();
        // Strictly exclude SOLD and RENTED
        if (st === 'SOLD' || st === 'RENTED') return false;
        // Exclude RESERVED unless explicitly toggled on as backup offer
        if (st === 'RESERVED' && !includeReserved) return false;

        // 1. Keyword search
        if (kwLower) {
            const num = (u.unit_number || '').toLowerCase();
            const uid = (u.unit_id || '').toLowerCase();
            const projEn = (u.project_name_en || '').toLowerCase();
            const projAr = (u.project_name_ar || '').toLowerCase();
            const typeName = (u.property_type_name || u.property_type_name_ar || '').toLowerCase();
            const owner = (u.owner_name || u.unit_owner_name || '').toLowerCase();
            const cityAr = (u.city_name_ar || '').toLowerCase();
            const cityEn = (u.city_name_en || '').toLowerCase();
            if (!num.includes(kwLower) && !uid.includes(kwLower) && !projEn.includes(kwLower) && 
                !projAr.includes(kwLower) && !typeName.includes(kwLower) && !owner.includes(kwLower) &&
                !cityAr.includes(kwLower) && !cityEn.includes(kwLower)) {
                return false;
            }
        }

        // 2. City Filter
        if (cityId) {
            if (u.city_id !== cityId) {
                const selCity = cachedCities.find(c => c.city_id === cityId);
                const targetCityAr = (selCity?.name_ar || '').toLowerCase();
                const targetCityEn = (selCity?.name_en || '').toLowerCase();
                const uCityAr = (u.city_name_ar || '').toLowerCase();
                const uCityEn = (u.city_name_en || '').toLowerCase();
                if (!targetCityAr || (!uCityAr.includes(targetCityAr) && !uCityEn.includes(targetCityEn))) {
                    return false;
                }
            }
        }

        // 3. Property Type Filter
        if (typeId) {
            if (u.property_type_id !== typeId) {
                const pt = cachedPropertyTypes.find(p => p.property_type_id === typeId);
                if (!pt || pt.name_en !== u.property_type_name) {
                    return false;
                }
            }
        }

        // 4. Listing Purpose Compatibility Filter
        const uPurpose = (u.listing_purpose || 'ALL').toUpperCase();
        if (purposeVal === 'ANY') {
            // Show any purpose
        } else if (purposeVal && purposeVal !== '') {
            if (purposeVal === 'SALE') {
                if (uPurpose !== 'SALE' && uPurpose !== 'ALL') return false;
            } else if (purposeVal === 'RENT') {
                if (uPurpose !== 'RENT' && uPurpose !== 'ALL') return false;
            } else if (purposeVal === 'INVESTMENT') {
                if (uPurpose !== 'INVESTMENT' && uPurpose !== 'ALL' && uPurpose !== 'SALE') return false;
            } else if (purposeVal === 'ALL') {
                if (uPurpose !== 'ALL') return false;
            }
        } else {
            // Automatic compatibility with inquiry_type
            if (isInquiryRent) {
                if (uPurpose !== 'RENT' && uPurpose !== 'ALL') return false;
            } else if (inq === 'INVESTMENT' || inq === 'INVEST') {
                if (uPurpose !== 'INVESTMENT' && uPurpose !== 'SALE' && uPurpose !== 'ALL') return false;
            } else {
                // BUY / SALE
                if (uPurpose !== 'SALE' && uPurpose !== 'ALL') return false;
            }
        }

        // 5. Min Bedrooms
        if (minBeds !== null) {
            const uBeds = u.bedrooms != null ? u.bedrooms : 0;
            if (uBeds < minBeds) return false;
        }

        // 6. Max Price
        if (maxPrice !== null) {
            const uPrice = isInquiryRent ? (u.rent_price ?? u.asking_price) : (u.asking_price ?? u.rent_price);
            if (uPrice != null && uPrice > maxPrice) return false;
        }

        return true;
    });

    const sel = document.getElementById('assign-unit-select');
    const badge = document.getElementById('unit-match-count-badge');
    if (badge) {
        badge.textContent = `${isAr ? 'الوحدات المطابقة:' : 'Matching Units:'} ${filtered.length} / ${cachedInventoryUnits.length}`;
        badge.style.background = filtered.length > 0 ? '#e0f2fe' : '#fee2e2';
        badge.style.color = filtered.length > 0 ? '#0284c7' : '#991b1b';
    }

    if (!sel) return;

    if (filtered.length === 0) {
        sel.innerHTML = `<option value="">-- ${isAr ? 'لا توجد وحدات تطابق معايير البحث والمدينة ونوع العملية' : 'No units match search, city & inquiry criteria'} --</option>`;
        const preview = document.getElementById('selected-unit-preview');
        if (preview) preview.style.display = 'none';
        return;
    }

    const targetBudgetMax = currentOppInModal?.budget_max || currentOppInModal?.expected_value || null;
    sel.innerHTML = `<option value="">-- ${isAr ? 'اختر الوحدة المناسبة من الوحدات المطابقة' : 'Select a matching unit'} (${filtered.length}) --</option>` +
        filtered.map(u => {
            const optText = formatUnitOptionText(u, isAr, targetBudgetMax);
            return `<option value="${u.unit_id}">${optText}</option>`;
        }).join('');

    if (filtered.length === 1) {
        sel.value = filtered[0].unit_id;
        onSelectedUnitChange();
    } else {
        onSelectedUnitChange();
    }
}

/**
 * autoMatchLeadFilters: تعبئة فلاتر البحث تلقائياً بمواصفات طلب العميل وميزانيته لمطابقة المخزون بضغطة واحدة.
 */
function autoMatchLeadFilters() {
    if (!currentOppInModal) return;

    // City
    const citySelect = document.getElementById('unit-filter-city');
    if (citySelect && currentOppInModal.preferred_city_id) {
        citySelect.value = currentOppInModal.preferred_city_id;
    }

    // Purpose
    const purposeSelect = document.getElementById('unit-filter-purpose');
    if (purposeSelect) {
        const inq = (currentOppInModal.inquiry_type || 'BUY').toUpperCase();
        if (inq === 'RENT') purposeSelect.value = 'RENT';
        else if (inq === 'INVESTMENT' || inq === 'INVEST') purposeSelect.value = 'INVESTMENT';
        else purposeSelect.value = 'SALE';
    }

    // Property type
    const typeSelect = document.getElementById('unit-filter-type');
    if (typeSelect && currentOppInModal.preferred_property_type_id) {
        typeSelect.value = currentOppInModal.preferred_property_type_id;
        if (!typeSelect.value && currentOppInModal.preferred_property_type_name) {
            for (let opt of typeSelect.options) {
                if (opt.text.toLowerCase().includes(currentOppInModal.preferred_property_type_name.toLowerCase())) {
                    typeSelect.value = opt.value;
                    break;
                }
            }
        }
    }

    // Bedrooms
    const bedsSelect = document.getElementById('unit-filter-beds');
    if (bedsSelect && currentOppInModal.bedrooms_min != null) {
        const targetBeds = String(currentOppInModal.bedrooms_min);
        let matched = false;
        for (let opt of bedsSelect.options) {
            if (opt.value === targetBeds) {
                bedsSelect.value = opt.value;
                matched = true;
                break;
            }
        }
        if (!matched && currentOppInModal.bedrooms_min >= 5) {
            bedsSelect.value = "5";
        }
    }

    // Price
    const priceInput = document.getElementById('unit-filter-maxprice');
    if (priceInput) {
        const maxVal = currentOppInModal.budget_max || currentOppInModal.expected_value || null;
        if (maxVal) {
            priceInput.value = maxVal;
        }
    }

    applyUnitFilters();
    showOppUnitNotice(currentLang === 'ar' ? '✓ تمت مطابقة مواصفات الصفقة (المدينة، نوع العملية، نوع العقار والميزانية) مع مخزون الوحدات بنجاح!' : 'Deal criteria (City, Inquiry Type, Property Type & Budget) auto-matched against inventory successfully!', 'success');
}

/**
 * resetUnitSearchFilters: إعادة ضبط جميع فلاتر البحث عن الوحدات إلى الوضع الافتراضي الشامل.
 */
function resetUnitSearchFilters() {
    savedUnitSearchFilters = {
        keyword: '',
        typeId: '',
        cityId: '',
        listingPurpose: 'ANY',
        minBeds: '',
        maxPrice: ''
    };
    const kw = document.getElementById('unit-filter-keyword');
    const type = document.getElementById('unit-filter-type');
    const city = document.getElementById('unit-filter-city');
    const purpose = document.getElementById('unit-filter-purpose');
    const beds = document.getElementById('unit-filter-beds');
    const price = document.getElementById('unit-filter-maxprice');
    if (kw) kw.value = '';
    if (type) type.value = '';
    if (city) city.value = '';
    if (purpose) purpose.value = 'ANY';
    if (beds) beds.value = '';
    if (price) price.value = '';
    applyUnitFilters();
}

/**
 * onSelectedUnitChange: عرض بطاقة المعاينة الفورية للوحدة المختارة وفحص توافق المدينة والغرض والميزانية وحساب العائد الاستثماري.
 */
function onSelectedUnitChange() {
    const sel = document.getElementById('assign-unit-select');
    const unitId = sel ? sel.value : null;
    const priceInput = document.getElementById('assign-unit-price');
    const previewEl = document.getElementById('selected-unit-preview');
    if (!unitId) {
        if (previewEl) previewEl.style.display = 'none';
        return;
    }
    const unit = cachedInventoryUnits.find(u => u.unit_id === unitId);
    if (!unit) return;

    const inq = (currentOppInModal?.inquiry_type || 'BUY').toUpperCase();
    const isInquiryRent = inq === 'RENT';
    const unitPrice = isInquiryRent ? (unit.rent_price ?? unit.asking_price) : (unit.asking_price ?? unit.rent_price);

    if (unitPrice && priceInput && (!priceInput.value || priceInput.dataset.autofilled === 'true')) {
        priceInput.value = unitPrice;
        priceInput.dataset.autofilled = 'true';
    }

    if (previewEl) {
        const isAr = currentLang === 'ar';
        const project = isAr ? (unit.project_name_ar || unit.project_name_en || '--') : (unit.project_name_en || unit.project_name_ar || '--');
        const ownerName = unit.owner_name || unit.unit_owner_name || (isAr ? 'الوكالة / الإدارة' : 'Direct Agency');
        const ownerMobile = unit.owner_mobile || unit.unit_owner_mobile || '';
        const beds = unit.bedrooms != null ? unit.bedrooms : '--';
        const baths = unit.bathrooms != null ? unit.bathrooms : '--';
        const area = unit.area_sqm != null ? `${unit.area_sqm} m²` : '--';
        const isReserved = (unit.status || '').toUpperCase() === 'RESERVED';
        const statusBadge = unit.status === 'AVAILABLE'
            ? '<span class="badge" style="background:#dcfce7; color:#15803d; font-weight:700;">AVAILABLE</span>'
            : (isReserved
                ? `<span class="badge" style="background: #fef08a; color: #854d0e; border: 1px solid #fde047; font-weight: 700;">⚠️ RESERVED (${isAr ? 'محجوزة' : 'Reserved'})</span>`
                : `<span class="badge badge-normal">${unit.status || 'UNKNOWN'}</span>`);

        const reservedWarningHtml = isReserved ? `
            <div style="background: #fffbeb; border: 1.5px solid #fde68a; border-radius: 6px; padding: 8px 12px; margin-bottom: 10px; color: #92400e; font-size: 0.88em; font-weight: 700; display: flex; align-items: center; gap: 8px;">
                <span>⚠️</span>
                <span>${isAr ? 'تنبيه: هذه الوحدة محجوزة حالياً لعميل آخر — سيتم ربطها بالصفقة كعرض احتياطي (Backup Option).' : 'Warning: This unit is currently reserved for another customer — will be linked as a backup option.'}</span>
            </div>
        ` : '';

        const targetBudgetMax = currentOppInModal?.budget_max || currentOppInModal?.expected_value || null;
        const relevantPrice = isInquiryRent ? unit.rent_price : unit.asking_price;
        const budgetMatchBadge = (targetBudgetMax && relevantPrice && relevantPrice <= targetBudgetMax)
            ? `<span style="background: #dcfce7; color: #15803d; padding: 2px 8px; border-radius: 4px; font-weight: 700; font-size: 0.85em;">✅ ${isAr ? 'ضمن ميزانية العميل' : 'Within Customer Budget'}</span>`
            : '';

        // City match validation
        const unitCity = isAr
            ? (unit.city_name_ar || unit.city_name_en || unit.city_name || (isAr ? 'غير محدد' : 'N/A'))
            : (unit.city_name_en || unit.city_name_ar || unit.city_name || 'N/A');
        const dealCityId = currentOppInModal?.preferred_city_id;
        const isCityMatched = dealCityId && (unit.city_id === dealCityId);
        const cityMatchBadge = isCityMatched
            ? `<span style="background: #dcfce7; color: #15803d; border: 1px solid #86efac; padding: 2px 8px; border-radius: 4px; font-weight: 700; font-size: 0.82em;">✓ ${isAr ? 'متطابقة مع المدينة المطلوبة للصفقة' : 'Matches Deal City'}</span>`
            : '';

        // Purpose compatibility validation
        const unitPurpose = (unit.listing_purpose || 'ALL').toUpperCase();
        let purposeLabel = isAr ? 'شامل لكافة الأغراض (ALL)' : 'Multi-purpose (ALL)';
        if (unitPurpose === 'SALE') purposeLabel = isAr ? 'طرح بيع (SALE)' : 'For Sale (SALE)';
        else if (unitPurpose === 'RENT') purposeLabel = isAr ? 'طرح إيجار (RENT)' : 'For Rent (RENT)';
        else if (unitPurpose === 'INVESTMENT') purposeLabel = isAr ? 'طرح استثماري (INVESTMENT)' : 'Investment (INVESTMENT)';

        const isPurposeCompatible = (isInquiryRent && (unitPurpose === 'RENT' || unitPurpose === 'ALL')) ||
            (!isInquiryRent && inq !== 'INVESTMENT' && inq !== 'INVEST' && (unitPurpose === 'SALE' || unitPurpose === 'ALL')) ||
            ((inq === 'INVESTMENT' || inq === 'INVEST') && (unitPurpose === 'INVESTMENT' || unitPurpose === 'SALE' || unitPurpose === 'ALL'));

        const dealInqText = isInquiryRent ? (isAr ? 'إيجار' : 'RENT') : ((inq === 'INVESTMENT' || inq === 'INVEST') ? (isAr ? 'استثمار' : 'INVESTMENT') : (isAr ? 'شراء' : 'BUY'));
        const purposeBadge = isPurposeCompatible
            ? `<span style="background: #e0f2fe; color: #0284c7; border: 1px solid #bae6fd; padding: 2px 8px; border-radius: 4px; font-weight: 700; font-size: 0.82em;">✓ ${isAr ? `متوافق مع نوع العملية (${dealInqText})` : `Compatible with Inquiry (${dealInqText})`}</span>`
            : `<span style="background: #fee2e2; color: #991b1b; border: 1px solid #fecaca; padding: 2px 8px; border-radius: 4px; font-weight: 700; font-size: 0.82em;">⚠️ ${isAr ? 'غير متطابق مع الغرض المطلوب' : 'Purpose Mismatch'}</span>`;

        const selPtObj = cachedPropertyTypes.find(p => p.property_type_id === unit.property_type_id);
        const selPtName = isAr
            ? (unit.property_type_name_ar || selPtObj?.name_ar || unit.property_type_name || '')
            : (unit.property_type_name_en || selPtObj?.name_en || unit.property_type_name || '');

        let inquirySpecificDetailsHtml = '';

        if (inq === 'RENT') {
            const rentFormatted = unit.rent_price ? `${Number(unit.rent_price).toLocaleString()} SAR` : '--';
            inquirySpecificDetailsHtml = `
                <div style="display: flex; gap: 12px; margin-top: 8px; align-items: center; flex-wrap: wrap;">
                    <div style="background: #f0fdf4; border: 1.5px solid #86efac; border-radius: 6px; padding: 6px 12px; display: inline-flex; align-items: center; gap: 6px;">
                        <span style="font-size: 1.15em;">🔑</span>
                        <span>${isAr ? 'ميزانية الإيجار السنوي المطلوبة:' : 'Annual Rent Budget:'} <strong style="color: #15803d; font-size: 1.1em;">${rentFormatted} /yr</strong></span>
                    </div>
                </div>
                <div style="display: flex; gap: 14px; margin-top: 8px; color: var(--text-muted); font-size: 0.88em; flex-wrap: wrap;">
                    <span>🛏️ ${beds} ${isAr ? 'غرف نوم' : 'Bedrooms'}</span>
                    <span>🚿 ${baths} ${isAr ? 'دورات مياه' : 'Baths'}</span>
                    <span>📐 ${area}</span>
                    <span>🏢 ${isAr ? 'الطابق:' : 'Floor:'} ${unit.floor_label || (unit.floor_no != null ? (unit.floor_no < 0 ? (isAr ? `البدروم (B${Math.abs(unit.floor_no)})` : `B${Math.abs(unit.floor_no)}`) : (unit.floor_no === 0 ? (isAr ? 'الدور الأرضي (G)' : 'Ground') : unit.floor_no)) : '--')}</span>
                    ${unit.developer_name ? `<span>🏗️ ${isAr ? 'المطور:' : 'Developer:'} <strong>${unit.developer_name}</strong></span>` : ''}
                </div>
            `;
        } else if (inq === 'INVESTMENT' || inq === 'INVEST') {
            const askingFormatted = unit.asking_price ? `${Number(unit.asking_price).toLocaleString()} SAR` : '--';
            const rentFormatted = unit.rent_price ? `${Number(unit.rent_price).toLocaleString()} SAR` : null;
            let roiYieldHtml = '';
            if (unit.asking_price && unit.rent_price && unit.asking_price > 0) {
                const yieldPct = ((unit.rent_price / unit.asking_price) * 100).toFixed(1);
                roiYieldHtml = `
                    <div style="background: #ecfdf5; border: 1.5px solid #a7f3d0; border-radius: 6px; padding: 6px 12px; display: inline-flex; align-items: center; gap: 6px;">
                        <span style="font-size: 1.15em;">📈</span>
                        <span>${isAr ? 'العائد الاستثماري التأجيري (ROI Yield):' : 'Expected Rental Yield (ROI):'} <strong style="color: #047857; font-size: 1.1em;">${yieldPct}%</strong> (${rentFormatted}/yr)</span>
                    </div>
                `;
            }
            inquirySpecificDetailsHtml = `
                <div style="display: flex; gap: 10px; margin-top: 8px; align-items: center; flex-wrap: wrap;">
                    <div style="background: #eff6ff; border: 1.5px solid #bfdbfe; border-radius: 6px; padding: 6px 12px; display: inline-flex; align-items: center; gap: 6px;">
                        <span style="font-size: 1.15em;">💼</span>
                        <span>${isAr ? 'ميزانية البيع الاستثماري المطلوبة:' : 'Investment Sell Budget:'} <strong style="color: #1d4ed8; font-size: 1.1em;">${askingFormatted}</strong></span>
                    </div>
                    ${roiYieldHtml}
                </div>
                <div style="display: flex; gap: 14px; margin-top: 8px; color: var(--text-muted); font-size: 0.88em; flex-wrap: wrap;">
                    <span>📐 ${area}</span>
                    <span>🏷️ ${isAr ? 'نوع الأصل:' : 'Asset Type:'} ${selPtName}</span>
                    <span>🚗 ${isAr ? 'مواقف:' : 'Parking:'} ${unit.parking_spaces != null ? unit.parking_spaces : '--'}</span>
                </div>
            `;
        } else {
            // BUY
            const askingFormatted = unit.asking_price ? `${Number(unit.asking_price).toLocaleString()} SAR` : '--';
            const isLandUnit = selPtName && (selPtName.includes('أرض') || selPtName.toUpperCase().includes('LAND'));
            const buyIcon = isLandUnit ? '🏞️' : '🏠';

            let buyPills = '';
            if (isLandUnit) {
                buyPills = `
                    <span>📐 ${area}</span>
                    <span>🏷️ ${isAr ? 'نوع العقار:' : 'Type:'} ${selPtName}</span>
                    ${unit.orientation ? `<span>🧭 ${isAr ? 'الواجهة:' : 'Facing:'} ${unit.orientation}</span>` : ''}
                `;
            } else {
                const floorText = unit.floor_label || (unit.floor_no != null
                    ? (unit.floor_no < 0 ? (isAr ? `البدروم (B${Math.abs(unit.floor_no)})` : `B${Math.abs(unit.floor_no)}`) : (unit.floor_no === 0 ? (isAr ? 'الدور الأرضي (G)' : 'Ground') : unit.floor_no))
                    : '--');
                buyPills = `
                    <span>🛏️ ${beds} ${isAr ? 'غرف نوم' : 'Bedrooms'}</span>
                    <span>🚿 ${baths} ${isAr ? 'دورات مياه' : 'Baths'}</span>
                    <span>📐 ${area}</span>
                    <span>🏢 ${isAr ? 'الطابق:' : 'Floor:'} ${floorText}</span>
                    ${unit.developer_name ? `<span>🏗️ ${isAr ? 'المطور:' : 'Developer:'} <strong>${unit.developer_name}</strong></span>` : ''}
                `;
            }

            inquirySpecificDetailsHtml = `
                <div style="display: flex; gap: 12px; margin-top: 8px; align-items: center; flex-wrap: wrap;">
                    <div style="background: #eff6ff; border: 1.5px solid #bfdbfe; border-radius: 6px; padding: 6px 12px; display: inline-flex; align-items: center; gap: 6px;">
                        <span style="font-size: 1.15em;">${buyIcon}</span>
                        <span>${isAr ? 'ميزانية الشراء / سعر البيع المطلوب:' : 'Purchase / Asking Sell Budget:'} <strong style="color: #1d4ed8; font-size: 1.1em;">${askingFormatted}</strong></span>
                    </div>
                </div>
                <div style="display: flex; gap: 14px; margin-top: 8px; color: var(--text-muted); font-size: 0.88em; flex-wrap: wrap;">
                    ${buyPills}
                </div>
            `;
        }

        previewEl.innerHTML = `
            ${reservedWarningHtml}
            <div style="display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 8px; border-bottom: 1px dashed #cbd5e1; padding-bottom: 8px;">
                <div>
                    <span class="id-badge" style="font-weight: 700; margin-inline-end: 6px;">${unit.unit_id}</span>
                    <strong>${isAr ? 'الوحدة المحددة:' : 'Unit:'}</strong> 
                    <span style="color: var(--primary); font-weight: 700; font-size: 1.05em;">#${unit.unit_number}</span> 
                    (${selPtName}) - <em>${project}</em>
                </div>
                <div style="display: flex; gap: 6px; align-items: center;">${budgetMatchBadge} ${statusBadge}</div>
            </div>
            <div style="background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 6px; padding: 8px 12px; margin-top: 8px; display: flex; gap: 14px; flex-wrap: wrap; align-items: center; font-size: 0.86em;">
                <div style="display: flex; align-items: center; gap: 6px;">
                    <span style="font-weight: 600; color: var(--navy);">📍 ${isAr ? 'المدينة:' : 'City:'}</span>
                    <strong>${unitCity}</strong>
                    ${cityMatchBadge}
                </div>
                <div style="display: flex; align-items: center; gap: 6px;">
                    <span style="font-weight: 600; color: var(--navy);">🏷️ ${isAr ? 'طرح الوحدة:' : 'Offering:'}</span>
                    <strong>${purposeLabel}</strong>
                    ${purposeBadge}
                </div>
            </div>
            <div style="margin-top: 8px; font-size: 0.9em; display: flex; align-items: center; gap: 6px;">
                <span style="font-weight: 600; color: var(--navy);">👤 ${isAr ? 'مالك الوحدة العقارية:' : 'Property Owner:'}</span>
                <strong style="color: #0f172a;">${ownerName}</strong>
                ${ownerMobile ? `<span style="color: var(--text-muted); direction: ltr; font-size: 0.85em; margin-inline-start: 6px;">(${ownerMobile})</span>` : ''}
            </div>
            ${inquirySpecificDetailsHtml}
        `;
        previewEl.style.display = 'block';
    }
}

/**
 * submitAssignUnitToOpp: حفظ ربط وتخصيص الوحدة المختارة بالفرصة عبر (POST /api/v1/opportunities/{id}/units) وتحديث نافذة المهمة فوراً.
 */
async function submitAssignUnitToOpp(e, oppId, encOppTitle) {
    e.preventDefault();
    const oppTitle = decodeURIComponent(encOppTitle);
    const unitId = document.getElementById('assign-unit-select').value;
    const price = parseFloat(document.getElementById('assign-unit-price').value) || null;
    const isPrimary = document.getElementById('assign-unit-primary').checked;

    if (!unitId) {
        showOppUnitNotice(currentLang === 'ar' ? 'يرجى اختيار الوحدة المطابقة أولاً' : 'Please select a matching unit first', 'error');
        return;
    }

    try {
        const res = await fetch(`${API_BASE}/api/v1/opportunities/${oppId}/units`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ unit_id: unitId, is_primary: isPrimary, offered_price: price })
        });

        if (!res.ok) {
            const err = await res.json();
            throw new Error(err.detail || 'Failed to assign unit');
        }

        // Update assigned units list
        const unitsRes = await fetch(`${API_BASE}/api/v1/sales/opportunities/${oppId}/units`);
        if (unitsRes.ok) {
            const json = await unitsRes.json();
            currentModalOppUnits = json.data || [];
        }

        // Re-render table without touching search filters or inputs
        renderAssignedUnitsTable(oppId, oppTitle);

        // Uncheck primary for next unit selection if any
        const primaryCb = document.getElementById('assign-unit-primary');
        if (primaryCb) primaryCb.checked = false;

        const successMsg = currentLang === 'ar' ? 'تم ربط وتعيين الوحدة بالفرصة بنجاح!' : 'Unit linked to opportunity successfully!';
        showOppUnitNotice(successMsg, 'success');
        showToast(successMsg, 'success');

        // IMMEDIATELY synchronize task completion window
        if (window.currentExecutingTask) {
            populateMatchingUnits(window.currentExecutingTask);
        }
    } catch (err) {
        showOppUnitNotice('Error: ' + err.message, 'error');
    }
}

/**
 * removeOpportunityUnit: فك ارتباط وحدة عقارية من الفرصة الحالية وتحديث الجداول المتزامنة.
 */
async function removeOpportunityUnit(oppId, unitId, encOppTitle) {
    const oppTitle = decodeURIComponent(encOppTitle);
    if (!confirm(currentLang === 'ar' ? 'هل أنت متأكد من فك ارتباط هذه الوحدة بالفرصة؟' : 'Are you sure you want to unlink this unit from this opportunity?')) return;

    try {
        const res = await fetch(`${API_BASE}/api/v1/opportunities/${oppId}/units/${unitId}`, {
            method: 'DELETE'
        });
        if (!res.ok) throw new Error('Failed to unlink unit');

        const unitsRes = await fetch(`${API_BASE}/api/v1/sales/opportunities/${oppId}/units`);
        if (unitsRes.ok) {
            const json = await unitsRes.json();
            currentModalOppUnits = json.data || [];
        }

        renderAssignedUnitsTable(oppId, oppTitle);

        const unlinkedMsg = currentLang === 'ar' ? 'تم فك ارتباط الوحدة بنجاح' : 'Unit unlinked successfully';
        showOppUnitNotice(unlinkedMsg, 'info');
        showToast(unlinkedMsg, 'info');

        // IMMEDIATELY synchronize task completion window
        if (window.currentExecutingTask) {
            populateMatchingUnits(window.currentExecutingTask);
        }
    } catch (err) {
        showOppUnitNotice('Error: ' + err.message, 'error');
    }
}

/**
 * sendMatchedPropertiesRecommendations: توثيق إرسال مقترحات الوحدات المرشحة للعميل عبر واتساب وتوليد مهمة جدولة المعاينة الميدانية.
 */
async function sendMatchedPropertiesRecommendations(oppId) {
    const isAr = currentLang === 'ar';
    if (!confirm(isAr ? 'هل تود توثيق إرسال مقترحات هذه الوحدات للعميل عبر الواتساب وتوليد مهمة جدولة المعاينة الميدانية؟' : 'Send WhatsApp recommendations for these units and spawn a site visit scheduling task?')) {
        return;
    }
    try {
        const activeUserId = localStorage.getItem('recrm_user_id') || 'user-51';
        const currentTaskId = window.currentExecutingTask?.task_id || null;
        const res = await fetch(`${API_BASE}/api/v1/opportunities/${oppId}/present-units`, {
            method: 'POST',
            headers: { 
                'Content-Type': 'application/json',
                'X-User-ID': activeUserId
            },
            body: JSON.stringify({ task_id: currentTaskId })
        });
        if (res.ok) {
            alert(isAr ? '✓ تم إرسال توصيات الوحدات للعميل بنجاح عبر الواتساب وتوليد مهمة جدولة المعاينة الميدانية!' : 'Properties recommendations sent via WhatsApp and viewing schedule task generated!');
            closeOppUnitsModal();
            closeModal('modal-complete-task');
            if (typeof fetchTasks === 'function') fetchTasks();
        } else {
            const err = await res.json();
            alert('Error: ' + (err.detail || JSON.stringify(err)));
        }
    } catch (e) {
        alert('Network Error: ' + e.message);
    }
}

/**
 * populateMatchingUnits: عرض قائمة الوحدات المخصصة والوحدات الإضافية المتوافقة داخل نافذة تنفيذ مهمة ترشيح العقارات.
 */
async function populateMatchingUnits(task) {
    const listEl = document.getElementById('comp-matching-units-list');
    const summaryBadge = document.getElementById('comp-matching-summary-badge');
    const btnText = document.getElementById('btn-open-opp-units-matching-text');
    if (!listEl) return;
    const isAr = currentLang === 'ar';

    const oppId = task.opportunity_id || window.currentExecutingOpp?.opportunity_id || window.currentExecutingLead?.opportunity_id;
    const oppTitle = (window.currentExecutingOpp && window.currentExecutingOpp.customer_name) || task.customer_name || (window.currentExecutingLead && window.currentExecutingLead.customer_name) || 'الصفقة';

    // Set button label
    if (btnText) {
        if (oppId) {
            btnText.innerHTML = `${isAr ? '🏢 تخصيص ومطابقة الوحدات للصفقة: ' : '🏢 Match Units for Deal: '}<strong>${oppTitle}</strong> <span style="opacity:0.85; font-size:0.9em;">(${oppId})</span>`;
        } else {
            btnText.textContent = isAr ? '🏢 تخصيص ومطابقة الوحدات للصفقة' : '🏢 Match Units for Deal';
        }
    }

    listEl.innerHTML = `<span style="color:var(--text-muted);">${isAr ? 'جاري فحص الوحدات المخصصة والبحث في المخزون المتاح...' : 'Loading assigned and matching units...'}</span>`;

    try {
        let assignedUnits = [];
        if (oppId) {
            try {
                const oppRes = await fetch(`${API_BASE}/api/v1/sales/opportunities/${oppId}/units`);
                if (oppRes.ok) {
                    assignedUnits = (await oppRes.json()).data || [];
                }
            } catch (_) {}
        }

        const assignedIds = assignedUnits.map(u => u.unit_id);

        // Update summary badge
        if (summaryBadge) {
            if (assignedUnits.length > 0) {
                summaryBadge.innerHTML = `✓ ${assignedUnits.length} ${isAr ? 'وحدات مخصصة بالصفقة' : 'Units Assigned'}`;
                summaryBadge.style.background = '#dcfce7';
                summaryBadge.style.color = '#15803d';
                summaryBadge.style.border = '1px solid #86efac';
            } else {
                summaryBadge.innerHTML = `⚠️ ${isAr ? 'لم يتم تخصيص وحدات للصفقة بعد' : 'No units assigned yet'}`;
                summaryBadge.style.background = '#fef3c7';
                summaryBadge.style.color = '#92400e';
                summaryBadge.style.border = '1px solid #fde68a';
            }
        }

        // If units are assigned, ensure outcome MATCHED is selected if available
        if (assignedUnits.length > 0) {
            const matchedRadio = document.querySelector('input[name="comp_outcome"][value="MATCHED"]');
            if (matchedRadio && !matchedRadio.checked) {
                matchedRadio.checked = true;
                updateOutcomeSelectionState(matchedRadio);
                handleDynamicOutcomeChange('MATCHED', task.template_id || 'TASK_OPPORTUNITY_MATCH_PROPERTIES', '');
            }
        }

        // Load inventory units to show recommendations / matches
        const invUnits = await getInventoryUnits();
        const inq = (task.inquiry_type || (window.currentExecutingOpp && window.currentExecutingOpp.inquiry_type) || (task.template_id && task.template_id.includes('RENT') ? 'RENT' : (task.template_id && task.template_id.includes('INVEST') ? 'INVESTMENT' : 'BUY'))).toUpperCase();

        // Build HTML
        let html = '';

        // 1. Assigned units section
        if (assignedUnits.length > 0) {
            html += `
                <div style="margin-bottom: 8px; font-weight: 700; color: #166534; font-size: 0.88em; display: flex; align-items: center; justify-content: space-between;">
                    <span>★ ${isAr ? 'الوحدات المخصصة والمرتبطة بالصفقة حالياً (المقترح إرسالها):' : 'Units Assigned to Deal (Recommended for Client):'}</span>
                    <span style="font-size: 0.8em; color: #0284c7; cursor: pointer; text-decoration: underline;" onclick="openOppUnitsMatchingModalFromTask()">${isAr ? 'تعديل الوحدات ↗' : 'Edit Units ↗'}</span>
                </div>
            `;
            assignedUnits.forEach(u => {
                const ownerName = u.unit_owner_name || u.owner_name || (isAr ? 'الوكالة / الإدارة' : 'Direct Agency');
                const isPrimary = u.is_primary;
                const city = isAr ? (u.city_name_ar || u.city_name_en || '') : (u.city_name_en || u.city_name_ar || '');
                const propType = isAr ? (u.property_type_name_ar || u.property_type_name || '') : (u.property_type_name || u.property_type_name_ar || '');

                let priceTag = '';
                if (inq === 'RENT') {
                    const val = u.offered_price != null ? u.offered_price : u.rent_price;
                    priceTag = `🔑 ${isAr ? 'إيجار:' : 'Rent:'} ${val != null ? Number(val).toLocaleString() + ' SAR/yr' : '--'}`;
                } else {
                    const val = u.offered_price != null ? u.offered_price : u.asking_price;
                    priceTag = `🏠 ${isAr ? 'سعر البيع:' : 'Price:'} ${val != null ? Number(val).toLocaleString() + ' SAR' : '--'}`;
                }

                html += `
                    <label style="display:flex; align-items:center; gap:10px; padding:8px 10px; background:#f0fdf4; border:1.5px solid #86efac; border-radius:6px; margin-bottom:6px; cursor:pointer;">
                        <input type="checkbox" name="comp_match_unit" value="${u.unit_id}" checked style="width:16px; height:16px; cursor:pointer;">
                        <div style="flex:1;">
                            <div style="font-weight:700; display:flex; align-items:center; gap:6px; flex-wrap:wrap;">
                                <span style="color:#166534;">🏢 #${u.unit_number || u.unit_id}</span>
                                <span class="id-badge">${u.unit_id}</span>
                                <span style="background:#dcfce7; color:#15803d; font-size:0.75em; padding:1px 6px; border-radius:4px; font-weight:700;">★ ${isAr ? 'مخصصة بالصفقة' : 'Assigned'}</span>
                                ${isPrimary ? `<span style="background:#fef08a; color:#854d0e; font-size:0.75em; padding:1px 6px; border-radius:4px; font-weight:700;">★ ${isAr ? 'رئيسية' : 'Primary'}</span>` : ''}
                                ${city ? `<span style="color:#0369a1; font-size:0.8em;">📍 ${city}</span>` : ''}
                                <span style="color:var(--text-muted); font-size:0.82em;">(${propType})</span>
                            </div>
                            <div style="font-size:0.8em; color:var(--text-muted); margin-top:3px; display:flex; gap:10px; flex-wrap:wrap;">
                                <strong style="color:#16a34a;">${priceTag}</strong>
                                <span>👤 ${ownerName}</span>
                            </div>
                        </div>
                    </label>
                `;
            });
        } else {
            html += `
                <div style="background:#fffbeb; border:1px dashed #fcd34d; border-radius:6px; padding:10px 12px; margin-bottom:10px; display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:8px;">
                    <div style="font-size:0.85em; color:#92400e;">
                        ⚠️ <strong>${isAr ? 'تنبيه:' : 'Notice:'}</strong> ${isAr ? 'لم يتم ربط وحدات مخصصة بهذه الصفقة حتى الآن. اضغط الزر لمطابقة الوحدات وتعيينها للصفقة.' : 'No units assigned to this deal yet. Click the button to match & assign units.'}
                    </div>
                    <button type="button" class="btn-sm" onclick="openOppUnitsMatchingModalFromTask()" style="background:#0284c7; color:#fff; border:none; padding:4px 10px; border-radius:5px; font-weight:700; cursor:pointer;">
                        ⚡ ${isAr ? 'مطابقة وتخصيص الوحدات الآن' : 'Match Units Now'}
                    </button>
                </div>
            `;
        }

        // 2. Additional available inventory units (excluding already assigned)
        let otherUnits = (invUnits || []).filter(u => {
            if (assignedIds.includes(u.unit_id)) return false;
            const st = (u.status || 'AVAILABLE').toUpperCase();
            if (st === 'SOLD' || st === 'RENTED' || st === 'RESERVED') return false;
            const lp = (u.listing_purpose || 'ALL').toUpperCase();
            if (lp !== 'ALL' && lp !== 'UNSPECIFIED' && lp !== '') {
                if (inq === 'RENT' && lp !== 'RENT') return false;
                if (inq === 'BUY' && lp !== 'SALE') return false;
                if ((inq === 'INVESTMENT' || inq === 'INVEST') && lp !== 'INVESTMENT' && lp !== 'SALE') return false;
            }
            return true;
        });

        if (otherUnits.length > 0) {
            html += `
                <div style="margin-top: 10px; margin-bottom: 6px; font-weight: 600; color: var(--navy); font-size: 0.83em;">
                    🌐 ${isAr ? 'وحدات إضافية متوافقة بالمخزون يمكن ترشيحها:' : 'Additional compatible inventory units:'}
                </div>
            `;
            html += otherUnits.slice(0, assignedUnits.length === 0 ? 5 : 3).map((u, idx) => {
                const isChecked = assignedUnits.length === 0 && idx < 2;
                const ownerName = u.owner_name || u.unit_owner_name || (isAr ? 'الوكالة / الإدارة' : 'Direct Agency');
                const city = isAr ? (u.city_name_ar || u.city_name_en || '') : (u.city_name_en || u.city_name_ar || '');
                const propType = isAr ? (u.property_type_name_ar || u.property_type_name || '') : (u.property_type_name || u.property_type_name_ar || '');

                let priceTag = '';
                if (inq === 'RENT') {
                    const r = u.rent_price != null ? `${Number(u.rent_price).toLocaleString()} SAR/yr` : '--';
                    priceTag = `🔑 ${isAr ? 'إيجار:' : 'Rent:'} ${r}`;
                } else {
                    const b = u.asking_price != null ? `${Number(u.asking_price).toLocaleString()} SAR` : '--';
                    priceTag = `🏠 ${isAr ? 'سعر الشراء:' : 'Buy:'} ${b}`;
                }

                return `
                <label style="display:flex; align-items:center; gap:8px; padding:6px 8px; border-bottom:1px solid #f1f5f9; cursor:pointer;">
                    <input type="checkbox" name="comp_match_unit" value="${u.unit_id}" ${isChecked ? 'checked' : ''}>
                    <div style="flex:1;">
                        <div style="font-weight:600; display:flex; align-items:center; gap:6px; flex-wrap:wrap;">
                            <span>🏢 #${u.unit_number || u.unit_id}</span>
                            <span class="id-badge" style="font-size:0.75em;">${u.unit_id}</span>
                            ${city ? `<span style="color:#0369a1; font-size:0.8em;">📍 ${city}</span>` : ''}
                            <span style="color:var(--text-muted); font-size:0.82em;">(${propType})</span>
                        </div>
                        <div style="font-size:0.78em; color:var(--text-muted); display:flex; gap:8px; flex-wrap:wrap;">
                            <span>${priceTag}</span> | <span>👤 ${ownerName}</span>
                        </div>
                    </div>
                </label>
                `;
            }).join('');
        }

        listEl.innerHTML = html;
    } catch (err) {
        console.error(err);
        listEl.innerHTML = `<span style="color:#ef4444;">${isAr ? 'خطأ في تحميل وتحديث الوحدات: ' : 'Error loading units: '} ${err.message}</span>`;
    }
}

/**
 * onViewingMultiUnitToggle: تحديث شريط الملخص والمجموع المالي عند اختيار/إلغاء وحدات في جدولة المعاينة الجماعية.
 */
function onViewingMultiUnitToggle() {
    const isAr = currentLang === 'ar';
    const checkedEls = Array.from(document.querySelectorAll('input[name="comp_viewing_unit_multi"]:checked'));
    const unitSel = document.getElementById('comp-viewing-unit');
    const summaryEl = document.getElementById('comp-viewing-multi-summary');
    if (unitSel && checkedEls.length > 0) {
        unitSel.value = checkedEls[0].value;
    }
    if (summaryEl) {
        let totalPrice = 0;
        let totalArea = 0;
        const nums = [];
        checkedEls.forEach(cb => {
            totalPrice += parseFloat(cb.dataset.unitPrice || '0');
            totalArea += parseFloat(cb.dataset.unitArea || '0');
            if (cb.dataset.unitNumber) nums.push('#' + cb.dataset.unitNumber);
        });
        if (checkedEls.length === 0) {
            summaryEl.innerHTML = `<span style="color:#b91c1c; font-weight:700;">⚠️ ${isAr ? 'يرجى اختيار وحدة واحدة على الأقل للمعاينة الميدانية.' : 'Please check at least one unit for the viewing.'}</span>`;
        } else {
            summaryEl.innerHTML = isAr
                ? `✅ <strong>المحدد للمعاينة الميدانية:</strong> ${checkedEls.length} وحدات (${nums.join('، ')}) — <strong>إجمالي المساحة:</strong> ${totalArea.toLocaleString()} م² — <strong>إجمالي القيمة السنوية/السعرية:</strong> ${totalPrice.toLocaleString()} ر.س`
                : `✅ <strong>Selected for Site Visit:</strong> ${checkedEls.length} units (${nums.join(', ')}) — <strong>Total Area:</strong> ${totalArea.toLocaleString()} m² — <strong>Combined Value:</strong> ${totalPrice.toLocaleString()} SAR`;
        }
    }
}

/**
 * populateViewingModalUnits: تعبئة قائمة الوحدات العقارية المتاحة وتحديد الموعد الافتراضي داخل مهمة جدولة الزيارة الميدانية (مع دعم المعاينة الجماعية لحزمة وحدات).
 */
async function populateViewingModalUnits(task) {
    const unitSel = document.getElementById('comp-viewing-unit');
    const singleWrap = document.getElementById('comp-viewing-single-unit-wrap');
    const multiBox = document.getElementById('comp-viewing-multi-units-box');
    const dtInput = document.getElementById('comp-viewing-datetime');
    const isAr = currentLang === 'ar';
    const inq = (task.inquiry_type || (window.currentExecutingLead && window.currentExecutingLead.inquiry_type) || (task.template_id && task.template_id.includes('RENT') ? 'RENT' : (task.template_id && task.template_id.includes('INVEST') ? 'INVESTMENT' : 'BUY'))).toUpperCase();

    // Set default date/time to tomorrow at 16:00 (4:00 PM)
    const tomorrow = new Date();
    tomorrow.setDate(tomorrow.getDate() + 1);
    tomorrow.setHours(16, 0, 0, 0);
    const pad = (n) => String(n).padStart(2, '0');
    const defaultDt = `${tomorrow.getFullYear()}-${pad(tomorrow.getMonth()+1)}-${pad(tomorrow.getDate())}T${pad(tomorrow.getHours())}:${pad(tomorrow.getMinutes())}`;
    if (dtInput) dtInput.value = defaultDt;

    if (multiBox) {
        multiBox.style.display = 'none';
        multiBox.innerHTML = '';
    }
    if (singleWrap) singleWrap.style.display = 'block';

    if (!unitSel) return;
    unitSel.innerHTML = `<option value="">-- ${isAr ? 'جاري تحميل الوحدات العقارية...' : 'Loading units...'} --</option>`;

    try {
        const res = await fetch(`${API_BASE}/api/v1/units?page_size=100`);
        const json = await res.json();
        const invUnits = (json.data || []).filter(u => {
            const st = (u.status || 'AVAILABLE').toUpperCase();
            return st !== 'SOLD' && st !== 'RENTED';
        });

        let shortlisted = [];
        if (task.opportunity_id) {
            try {
                const oppUnitsRes = await fetch(`${API_BASE}/api/v1/sales/opportunities/${task.opportunity_id}/units`);
                if (oppUnitsRes.ok) {
                    const oppUnitsJson = await oppUnitsRes.json();
                    shortlisted = oppUnitsJson.data || [];
                }
            } catch (_) {}
        }
        if (shortlisted.length === 0 && task.lead_id) {
            try {
                const leadRes = await fetch(`${API_BASE}/api/v1/leads/${task.lead_id}`);
                if (leadRes.ok) {
                    const ld = (await leadRes.json()).data;
                    if (ld && ld.units && ld.units.length > 0) {
                        shortlisted = ld.units;
                    } else if (ld && ld.unit_id) {
                        const found = invUnits.find(u => u.unit_id === ld.unit_id);
                        if (found) shortlisted = [found];
                    }
                }
            } catch (_) {}
        }

        // Enrich shortlisted units from invUnits when area_sqm / rent_price / owner_name are missing
        shortlisted = shortlisted.map(su => {
            const fullU = invUnits.find(iu => iu.unit_id === su.unit_id) || {};
            return { ...fullU, ...su, area_sqm: su.area_sqm ?? fullU.area_sqm, rent_price: su.rent_price ?? fullU.rent_price, asking_price: su.asking_price ?? fullU.asking_price };
        });

        function formatViewingUnitOpt(u, isDealUnit) {
            const ownerName = u.owner_name || u.unit_owner_name || (isAr ? 'الوكالة' : 'Agency');
            let priceTag = '';
            if (inq === 'RENT') {
                const r = u.rent_price != null ? `${Number(u.rent_price).toLocaleString()} SAR/yr` : '--';
                priceTag = `🔑 ${isAr ? 'إيجار:' : 'Rent:'} ${r}`;
            } else if (inq === 'INVESTMENT' || inq === 'INVEST') {
                const s = u.asking_price != null ? `${Number(u.asking_price).toLocaleString()} SAR` : '--';
                let roi = '';
                if (u.asking_price && u.rent_price && u.asking_price > 0) {
                    roi = ` (ROI: ${((u.rent_price / u.asking_price) * 100).toFixed(1)}%)`;
                }
                priceTag = `💼 ${isAr ? 'بيع:' : 'Sell:'} ${s}${roi}`;
            } else {
                const b = u.asking_price != null ? `${Number(u.asking_price).toLocaleString()} SAR` : '--';
                priceTag = `🏠 ${isAr ? 'شراء:' : 'Buy:'} ${b}`;
            }
            const prefix = isDealUnit ? '★ ' : '';
            return `<option value="${u.unit_id}">${prefix}[${u.unit_id}] #${u.unit_number || u.unit_id} (${isAr ? 'المالك:' : 'Owner:'} ${ownerName}) | ${priceTag}</option>`;
        }

        let optionsHtml = '';
        if (shortlisted.length > 0) {
            optionsHtml += `<optgroup label="${isAr ? '⭐ الوحدات المرشحة للطلب / الصفقة' : '⭐ Shortlisted Deal Units'}">` +
                shortlisted.map(u => formatViewingUnitOpt(u, true)).join('') + `</optgroup>`;
        }

        const remaining = invUnits.filter(u => !shortlisted.some(su => su.unit_id === u.unit_id));
        if (remaining.length > 0) {
            optionsHtml += `<optgroup label="${isAr ? '🏢 مخزون الوحدات المتاحة بالشركة' : '🏢 Company Available Units'}">` +
                remaining.map(u => formatViewingUnitOpt(u, false)).join('') + `</optgroup>`;
        }

        unitSel.innerHTML = optionsHtml || `<option value="">-- ${isAr ? 'لا توجد وحدات متاحة' : 'No available units'} --</option>`;
        if (shortlisted.length > 0) {
            unitSel.value = shortlisted[0].unit_id;
        }

        // If the deal has multiple shortlisted units, display the Multi-Unit Bundle Viewing Checklist!
        if (multiBox && shortlisted.length > 1) {
            multiBox.style.display = 'block';
            if (singleWrap) singleWrap.style.display = 'none';
            const rowsHtml = shortlisted.map(u => {
                const uPrice = inq === 'RENT' ? (u.rent_price ?? u.offered_price ?? 0) : (u.asking_price ?? u.offered_price ?? 0);
                const uArea = u.area_sqm ?? 0;
                const priceLbl = inq === 'RENT'
                    ? `${Number(uPrice).toLocaleString()} ${isAr ? 'ر.س/سنوياً' : 'SAR/yr'}`
                    : `${Number(uPrice).toLocaleString()} ${isAr ? 'ر.س' : 'SAR'}`;
                return `
                    <label style="display:flex; align-items:center; gap:10px; background:#fff; border:1.5px solid #7dd3fc; border-radius:6px; padding:8px 10px; margin-bottom:6px; cursor:pointer;">
                        <input type="checkbox" name="comp_viewing_unit_multi" value="${u.unit_id}"
                               data-unit-number="${u.unit_number || u.unit_id}"
                               data-unit-price="${uPrice || 0}"
                               data-unit-area="${uArea || 0}"
                               checked onchange="onViewingMultiUnitToggle()"
                               style="width:16px; height:16px; cursor:pointer;">
                        <div style="flex:1; display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:6px; font-size:0.86em;">
                            <div>
                                <strong style="color:#0369a1;">🏢 #${u.unit_number || u.unit_id}</strong>
                                <span class="id-badge" style="margin-inline-start:6px;">${u.unit_id}</span>
                                ${uArea ? `<span style="color:#475569; margin-inline-start:8px;">📐 ${uArea} م²</span>` : ''}
                            </div>
                            <strong style="color:#15803d;">${priceLbl}</strong>
                        </div>
                    </label>
                `;
            }).join('');

            multiBox.innerHTML = `
                <div style="background:#e0f2fe; border:1px solid #7dd3fc; border-radius:8px; padding:10px;">
                    <div style="font-weight:700; font-size:0.86em; color:#0c4a6e; margin-bottom:8px;">
                        🏢 ${isAr ? `الوحدات العقارية المشمولة بالمعاينة الجماعية (${shortlisted.length} وحدات مرشحة في الصفقة):` : `Units Included in Group Site Visit (${shortlisted.length} Deal Units):`}
                    </div>
                    ${rowsHtml}
                    <div id="comp-viewing-multi-summary" style="font-size:0.83em; color:#0369a1; background:#f0f9ff; border-radius:6px; padding:6px 10px; margin-top:6px;"></div>
                </div>
            `;
            onViewingMultiUnitToggle();
        }
    } catch (err) {
        console.error('Failed to load viewing units:', err);
        unitSel.innerHTML = `<option value="">-- ${isAr ? 'خطأ في تحميل الوحدات' : 'Error loading units'} --</option>`;
    }
}

window.registerTasksModule('03-unit-matching');
