/**
 * ============================================================================
 * وحدة شاشة المهام (04): نظام دعم اتخاذ القرار، الوثائق المرجعية، ومنشئ مسودة العقد
 * File: src/ui/js/tasks/04-decision-support-and-docs.js
 * ============================================================================
 * الهدف والمسؤولية:
 *   1. إدارة صندوق "سجلات ومعطيات دعم اتخاذ القرار" داخل نافذة تنفيذ المهمة بتبويباته:
 *      (بيانات التأهيل وحالة الوحدة، المستندات الرسمية، سندات العربون، المعاينات، والفواتير).
 *   2. معاينة وطباعة وتنزيل ملفات العقود والوثائق بصيغة HTML/PDF.
 *   3. بناء ومراجعة جدول دفعات مسودة العقد الرسمي ومعاينتها قبل الاعتماد القانوني.
 *   4. إصدار وتوثيق المستندات الرسمية وحفظها في خزينة المستندات مباشرة من المهمة.
 *
 * المسارات الخلفية المرتبطة:
 *   - GET  /api/v1/documents | /reservations | /viewings | /invoices | /contracts
 *   - GET  /api/v1/contracts/draft-context
 *   - POST /api/v1/documents/generate
 * ============================================================================
 */

/* ============================================================== */
/* TASK REFERENCE DOCUMENTS & DECISION SUPPORT SYSTEM             */
/* ============================================================== */
function switchTaskRecordTab(tab) {
    document.querySelectorAll('.task-rec-tab-content').forEach(el => el.style.display = 'none');
    document.querySelectorAll('#comp-records-nav .comp-tab-pill, #comp-records-nav .cat-pill').forEach(el => el.classList.remove('active'));

    const contentEl = document.getElementById(`tab-content-${tab}`);
    if (contentEl) contentEl.style.display = 'block';
    const btnEl = document.getElementById(`tab-btn-${tab}`);
    if (btnEl) btnEl.classList.add('active');
}

/**
 * loadTaskReferenceDocuments: جلب وعرض كافة السجلات المرجعية الداعمة لمتخذ القرار (المستندات، الحجوزات والعربون، المعاينات، الفواتير، وحالة الوحدة).
 */
async function loadTaskReferenceDocuments(taskObj, taskLead, taskOpp) {
    const container = document.getElementById('comp-docs-container');
    const listEl = document.getElementById('comp-docs-list');
    if (!container || !listEl) return;

    const isAr = currentLang === 'ar';
    const leadId = (taskObj && taskObj.lead_id) || (taskLead && taskLead.lead_id) || '';
    const oppId = (taskObj && taskObj.opportunity_id) || (taskOpp && taskOpp.opportunity_id) || '';
    const taskTitle = (taskObj && taskObj.title) || '';
    const templateId = (taskObj && taskObj.template_id) || '';

    const campId = (taskObj && taskObj.campaign_id) || '';
    if (!leadId && !oppId && !campId) {
        container.style.display = 'none';
        return;
    }
    if (!leadId && !oppId && campId) {
        container.style.display = 'none';
        return;
    }

    container.style.display = 'block';
    listEl.innerHTML = `<div style="color:#64748b; padding:4px 0;">${isAr ? 'جاري استدعاء الوثائق والمستندات المرجعية...' : 'Loading reference documents...'}</div>`;

    // Reset record counters
    const countDocs = document.getElementById('count-rec-docs');
    const countDep = document.getElementById('count-rec-deposits');
    const countView = document.getElementById('count-rec-viewings');
    const countInv = document.getElementById('count-rec-invoices');

    let docs = [];
    let reservations = [];
    let viewings = [];
    let invoices = [];
    let oppUnits = [];
    let contractsList = [];
    let contractDetailData = null;

    const paramParts = [];
    if (oppId) paramParts.push(`opportunity_id=${encodeURIComponent(oppId)}`);
    if (leadId) paramParts.push(`lead_id=${encodeURIComponent(leadId)}`);
    const param = paramParts.join('&') || `lead_id=${encodeURIComponent(leadId)}`;

    try {
        const fetchPromises = [
            apiRequest(`${API_BASE}/api/v1/documents?page_size=50&${param}`),
            apiRequest(`${API_BASE}/api/v1/reservations?page_size=10&${param}`),
            apiRequest(`${API_BASE}/api/v1/viewings?page_size=10&${param}`),
            apiRequest(`${API_BASE}/api/v1/invoices?limit=10&${param}`),
            apiRequest(`${API_BASE}/api/v1/contracts?page_size=5&${param}`)
        ];
        if (oppId) {
            fetchPromises.push(apiRequest(`${API_BASE}/api/v1/sales/opportunities/${encodeURIComponent(oppId)}/units`));
        }

        const results = await Promise.allSettled(fetchPromises);
        if (results[0].status === 'fulfilled' && results[0].value?.data) docs = results[0].value.data;
        if (results[1].status === 'fulfilled' && results[1].value?.data) reservations = results[1].value.data;
        if (results[2].status === 'fulfilled' && results[2].value?.data) viewings = results[2].value.data;
        if (results[3].status === 'fulfilled' && results[3].value?.data) invoices = results[3].value.data;
        if (results[4].status === 'fulfilled' && results[4].value?.data) contractsList = results[4].value.data;
        if (oppId && results[5] && results[5].status === 'fulfilled' && results[5].value?.data) {
            oppUnits = results[5].value.data;
        }
        if (contractsList.length > 0) {
            const activeCon = contractsList.find(c => c.status !== 'CANCELLED') || contractsList[0];
            if (activeCon && activeCon.contract_id) {
                const cdRes = await apiRequest(`${API_BASE}/api/v1/contracts/${encodeURIComponent(activeCon.contract_id)}`);
                if (cdRes && cdRes.data) contractDetailData = cdRes.data;
            }
        }
    } catch (e) {
        console.warn("Parallel fetch error in decision records:", e);
    }

    // Fallback contract & related document search
    const cMatch = taskTitle.match(/(TEN-[\w\-]+|CON-[\w\-]+)/i);
    if (cMatch && cMatch[1]) {
        const cNum = cMatch[1].toUpperCase();
        try {
            const cRes = await apiRequest(`${API_BASE}/api/v1/documents?search=${encodeURIComponent(cNum)}`);
            if (cRes && cRes.data && cRes.data.length > 0) {
                const existingIds = new Set(docs.map(d => d.document_id));
                for (const d of cRes.data) {
                    if (!existingIds.has(d.document_id)) {
                        docs.push(d);
                        existingIds.add(d.document_id);
                    }
                }
            }
        } catch (_) {}
    }

    const contractPayments = (contractDetailData && Array.isArray(contractDetailData.payments)) ? contractDetailData.payments : [];

    // Update badge counters
    if (countDocs) countDocs.textContent = docs.length;
    if (countDep) countDep.textContent = reservations.length;
    if (countView) countView.textContent = viewings.length;
    if (countInv) countInv.textContent = contractPayments.length + invoices.length;

    // 1. Render Documents
    if (docs.length === 0) {
        listEl.innerHTML = `
            <div style="background:#fff; border:1px dashed #fdba74; border-radius:6px; padding:10px; text-align:center; color:#c2410c;">
                ${isAr ? 'لا توجد وثائق مؤرشفة لهذا الطلب حتى الآن. يمكنك إصدار وتوثيق المستندات الرسمية بالضغط على زر (+ إصدار وتوثيق مستند).' : 'No archived documents found for this workflow yet. Click (+ Issue Document) to generate one.'}
            </div>
        `;
    } else {
        listEl.innerHTML = docs.map(d => {
            const code = (d.document_type_code || '').toUpperCase();
            let badgeColor = '#0369a1';
            let badgeBg = '#e0f2fe';
            if (code.includes('DILIGENCE') || code.includes('TAQEEM') || code.includes('BASELINE') || code.includes('SOIL')) {
                badgeColor = '#1d4ed8'; badgeBg = '#dbeafe';
            } else if (code.includes('OFFER') || code.includes('COUNTER')) {
                badgeColor = '#c2410c'; badgeBg = '#ffedd5';
            } else if (code.includes('TAX') || code.includes('INVOICE') || code.includes('RECEIPT')) {
                badgeColor = '#15803d'; badgeBg = '#dcfce7';
            }

            const srcTagHtml = d.source_label
                ? `<span style="background:${d.is_inherited ? '#f3e8ff' : '#f1f5f9'}; color:${d.is_inherited ? '#6b21a8' : '#334155'}; border:1px solid ${d.is_inherited ? '#d8b4fe' : '#cbd5e1'}; font-weight:700; font-size:0.74em; padding:1px 7px; border-radius:10px;">${d.source_label}</span>`
                : '';

            return `
                <div style="background:#ffffff; border:1px solid #fed7aa; border-radius:6px; padding:8px 12px; display:flex; justify-content:space-between; align-items:center; gap:8px;">
                    <div style="flex:1;">
                        <div style="display:flex; align-items:center; gap:6px; flex-wrap:wrap;">
                            <span style="background:${badgeBg}; color:${badgeColor}; font-weight:700; font-size:0.78em; padding:2px 8px; border-radius:4px;">${d.document_type_name || code}</span>
                            <strong style="color:#0f172a; font-size:0.92em;">📄 ${d.file_name}</strong>
                            ${srcTagHtml}
                            <span style="font-size:0.75em; color:#64748b;">(مؤرخ: ${d.issued_at || d.created_at ? (d.issued_at || d.created_at).substring(0, 10) : '--'})</span>
                        </div>
                        ${d.notes ? `<div style="font-size:0.78em; color:#475569; margin-top:3px;">${d.notes}</div>` : ''}
                    </div>
                    <div style="display:flex; gap:6px; flex-shrink:0;">
                        <button type="button" class="btn btn-sm" style="background:#1e3a8a; color:#fff; font-weight:700; font-size:0.78em; padding:4px 10px;" onclick="openDocumentPreview('${d.document_id}', '${d.file_name.replace(/'/g, "\\'")}')">👁️ ${isAr ? 'معاينة' : 'View'}</button>
                        <a href="${API_BASE}/api/v1/documents/${d.document_id}/pdf?download=1" target="_blank" class="btn btn-sm" style="background:#ecfdf5; color:#047857; border:1px solid #a7f3d0; font-weight:700; font-size:0.78em; padding:4px 8px; text-decoration:none;">⬇️ PDF</a>
                        <button type="button" class="btn btn-sm btn-outline" style="font-size:0.78em; padding:4px 8px;" onclick="printDocument('${d.document_id}')">🖨️ ${isAr ? 'طباعة' : 'Print'}</button>
                    </div>
                </div>
            `;
        }).join('');
    }

    // 2. Render Deposits & Reservations
    const depListEl = document.getElementById('comp-deposits-list');
    if (depListEl) {
        if (reservations.length === 0) {
            depListEl.innerHTML = `
                <div style="background:#fff; border:1px dashed #cbd5e1; border-radius:6px; padding:12px; text-align:center; color:#64748b;">
                    ${isAr ? '⚠️ لا توجد حجوزات أو ودائع مالية مسجلة لهذا الطلب حتى الآن. يجب التحقق من سداد العربون قبل صياغة العقود.' : 'No reservations or earnest deposits recorded for this deal yet.'}
                </div>
            `;
        } else {
            depListEl.innerHTML = reservations.map(r => {
                const isPaid = (r.status === 'CONFIRMED' || r.status === 'CONVERTED' || r.status === 'PAID') || Boolean(r.deposit_paid_at) || Boolean(r.receipt_number);
                const isExpired = (r.status === 'EXPIRED');
                const isCancelled = (r.status === 'CANCELLED');

                let badgeBg = '#fef3c7';
                let badgeClr = '#b45309';
                let badgeBorder = '#fde68a';
                let badgeTxt = isAr ? '⏳ بانتظار سداد العربون' : 'Pending Deposit';

                if (isPaid) {
                    badgeBg = '#dcfce7';
                    badgeClr = '#15803d';
                    badgeBorder = '#86efac';
                    badgeTxt = isAr ? '✓ العربون مسدد ومثبت' : 'Deposit Confirmed & Paid';
                } else if (isExpired) {
                    badgeBg = '#fee2e2';
                    badgeClr = '#b91c1c';
                    badgeBorder = '#fca5a5';
                    badgeTxt = isAr ? '⚠️ منتهي الصلاحية' : 'Expired';
                } else if (isCancelled) {
                    badgeBg = '#f1f5f9';
                    badgeClr = '#475569';
                    badgeBorder = '#cbd5e1';
                    badgeTxt = isAr ? '❌ ملغي' : 'Cancelled';
                }

                const depAmount = (r.deposit_amount || 0).toLocaleString();
                const agreedPrice = (r.agreed_price || r.asking_price || 0).toLocaleString();
                const reservedDate = r.reserved_at ? String(r.reserved_at).substring(0, 10) : '--';
                const paidDate = r.deposit_paid_at ? String(r.deposit_paid_at).substring(0, 16).replace('T', ' ') : null;
                const expiryDate = r.expires_at ? String(r.expires_at).substring(0, 10) : null;

                const payMethodMap = {
                    'BANK_DEPOSIT': isAr ? 'إيداع بنكي' : 'Bank Deposit',
                    'BANK_TRANSFER': isAr ? 'تحويل بنكي' : 'Bank Wire Transfer',
                    'CASHIER_CHECK': isAr ? 'شيك مصرفي مصدق' : 'Certified Bank Cheque',
                    'CERTIFIED_CHECK': isAr ? 'شيك مصرفي مصدق' : 'Certified Bank Cheque',
                    'CHEQUE': isAr ? 'شيك مصرفي مصدق' : 'Bank Cheque',
                    'SADAD': isAr ? 'نظام سداد' : 'SADAD',
                    'CARD': isAr ? 'نقاط بيع مدى' : 'POS / Card',
                    'MADA': isAr ? 'نقاط بيع مدى' : 'Mada / POS',
                    'POS': isAr ? 'نقاط بيع مدى' : 'POS / Mada',
                    'ONLINE': isAr ? 'دفع إلكتروني' : 'Online Payment',
                    'CASH': isAr ? 'نقدي' : 'Cash'
                };
                const methodLabel = r.payment_method ? (payMethodMap[r.payment_method] || r.payment_method) : '';

                return `
                    <div style="background:#fff; border:1.5px solid ${isPaid ? '#86efac' : '#fdba74'}; border-radius:8px; padding:12px 14px; margin-bottom:10px; box-shadow: 0 1px 3px rgba(0,0,0,0.03);">
                        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:10px; flex-wrap:wrap; gap:8px;">
                            <div>
                                <strong style="color:#0f172a; font-size:0.95em;">سند حجز رقم #${r.reservation_number || r.reservation_id}</strong>
                                <span style="font-size:0.8em; color:#64748b; margin-inline-start:6px;">(وحدة: <strong>${r.unit_number || 'غير محدد'}</strong> - مشروع: ${r.project_name || 'عام'})</span>
                            </div>
                            <span style="background:${badgeBg}; color:${badgeClr}; border:1px solid ${badgeBorder}; font-weight:700; font-size:0.8em; padding:3px 10px; border-radius:12px;">${badgeTxt}</span>
                        </div>
                        <div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(180px, 1fr)); gap:8px 12px; font-size:0.84em; padding-top:8px; border-top:1px dashed #e2e8f0;">
                            <div class="comp-spec-item"><div class="comp-spec-label">${isAr ? 'مبلغ العربون' : 'Deposit'}</div><div class="comp-spec-value ${isPaid ? 'highlight-green' : ''}">${depAmount} ريال ${isPaid ? '✓ (مسدد)' : ''}</div></div>
                            <div class="comp-spec-item"><div class="comp-spec-label">${isAr ? 'سعر البيع المتفق عليه' : 'Agreed Price'}</div><div class="comp-spec-value">${agreedPrice} ريال</div></div>
                            <div class="comp-spec-item"><div class="comp-spec-label">${isAr ? 'تاريخ الحجز' : 'Reserved At'}</div><div class="comp-spec-value">${reservedDate}</div></div>
                            ${isPaid && paidDate ? `<div class="comp-spec-item"><div class="comp-spec-label">${isAr ? 'تاريخ السداد' : 'Paid Date'}</div><div class="comp-spec-value highlight-green">📅 ${paidDate}</div></div>` : ''}
                            ${isPaid && r.receipt_number ? `<div class="comp-spec-item"><div class="comp-spec-label">${isAr ? 'رقم سند القبض' : 'Receipt No'}</div><div class="comp-spec-value highlight-blue">🧾 ${r.receipt_number}</div></div>` : ''}
                            ${isPaid && (methodLabel || r.payment_ref) ? `<div class="comp-spec-item"><div class="comp-spec-label">${isAr ? 'طريقة وسند الدفع' : 'Payment Method'}</div><div class="comp-spec-value">${methodLabel || ''} ${r.payment_ref ? `(${r.payment_ref})` : ''}</div></div>` : ''}
                            ${!isPaid && expiryDate ? `<div class="comp-spec-item"><div class="comp-spec-label">${isAr ? 'المهلة حتى' : 'Expiry'}</div><div class="comp-spec-value" style="color:#b45309;">⏳ ${expiryDate}</div></div>` : ''}
                        </div>
                    </div>
                `;
            }).join('');
        }
    }

    // 3. Render Viewings & Inspections (Part ب: عرض موعد الانتهاء من المعاينة عند الإنجاز)
    const viewListEl = document.getElementById('comp-viewings-list');
    if (viewListEl) {
        if (viewings.length === 0) {
            viewListEl.innerHTML = `
                <div style="background:#fff; border:1px dashed #cbd5e1; border-radius:6px; padding:12px; text-align:center; color:#64748b;">
                    ${isAr ? 'ℹ️ لم يتم تسجيل معاينات ميدانية أو زيارات فحص سابقة لهذا الطلب.' : 'No site viewings or technical inspections recorded yet.'}
                </div>
            `;
        } else {
            viewListEl.innerHTML = viewings.map(v => {
                const isCompleted = (v.status === 'COMPLETED');
                const completionDate = v.updated_at || v.scheduled_end || v.scheduled_start;
                const formattedDate = (isCompleted && completionDate)
                    ? String(completionDate).substring(0, 16).replace('T', ' ')
                    : (v.scheduled_start ? String(v.scheduled_start).substring(0, 16).replace('T', ' ') : '--');
                const dateLabel = isCompleted
                    ? (isAr ? 'موعد الانتهاء من المعاينة' : 'Inspection Completed At')
                    : (isAr ? 'موعد المعاينة' : 'Scheduled Visit');

                let outcomeColor = '#0369a1';
                let outcomeBg = '#e0f2fe';
                if (v.outcome === 'INTERESTED' || v.outcome === 'RECOMMENDED' || v.outcome === 'ACCEPTED') {
                    outcomeColor = '#15803d'; outcomeBg = '#dcfce7';
                } else if (v.outcome === 'REJECTED') {
                    outcomeColor = '#b91c1c'; outcomeBg = '#fee2e2';
                } else if (v.outcome === 'REQUESTS_ANOTHER_VIEWING' || v.outcome === 'NEEDS_ANOTHER_UNIT') {
                    outcomeColor = '#b45309'; outcomeBg = '#fef3c7';
                }

                return `
                    <div style="background:#fff; border:1.5px solid #bfdbfe; border-radius:8px; padding:12px 14px; margin-bottom:10px; box-shadow: 0 1px 3px rgba(0,0,0,0.03);">
                        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:8px; flex-wrap:wrap; gap:8px;">
                            <div>
                                <strong style="color:#0f172a; font-size:0.95em;">معاينة وحدة 🏠 ${v.unit_number || 'عام'}</strong>
                                <span style="font-size:0.8em; color:#64748b; margin-inline-start:6px;">(${v.project_name || ''} ${v.project_name ? '-' : ''} ${dateLabel}: <strong style="${isCompleted ? 'color:#15803d;' : ''}">${formattedDate}</strong>)</span>
                            </div>
                            <span style="background:${outcomeBg}; color:${outcomeColor}; font-weight:700; font-size:0.8em; padding:3px 10px; border-radius:12px;">${v.outcome || v.status}</span>
                        </div>
                        ${v.notes ? `<div style="font-size:0.84em; color:#334155; line-height:1.5; background:#f8fafc; padding:8px 12px; border-radius:6px; border:1px solid #e2e8f0; margin-top:6px;">${v.notes}</div>` : ''}
                    </div>
                `;
            }).join('');
        }
    }

    // 4. Render Qualification Data (Part أ: بيانات التأهيل)
    const solContentEl = document.getElementById('comp-solvency-content');
    if (solContentEl) {
        const lead = taskLead || window.currentExecutingLead || {};
        const opp = taskOpp || window.currentExecutingOpp || {};
        const bMin = (lead.budget_min != null ? lead.budget_min : opp.budget_min) || 0;
        const bMax = (lead.budget_max != null ? lead.budget_max : opp.budget_max) || 0;
        const inq = (lead.inquiry_type || opp.inquiry_type || (taskObj && taskObj.inquiry_type) || 'BUY').toUpperCase();
        const pTypeRaw = lead.preferred_property_type_name_ar || lead.preferred_property_type_name || opp.preferred_property_type_name_ar || opp.preferred_property_type_name || (isAr ? 'غير محدد' : 'Unspecified');
        const ptParsed = formatPropertyTypeDisplay(pTypeRaw);
        const pType = ptParsed.desc 
            ? `${ptParsed.clean} <span title="${ptParsed.desc.replace(/"/g, '&quot;')}" style="cursor:help; opacity:0.8;">ℹ️</span>`
            : ptParsed.clean;
        const city = lead.preferred_city_name_ar || lead.preferred_city_name || opp.preferred_city_name_ar || opp.preferred_city_name || (isAr ? 'غير محدد' : 'Unspecified');
        const qualStatus = lead.status || lead.qualification_status || opp.stage || 'QUALIFIED';

        let inqName = isAr ? 'شراء تمليك' : 'Purchase / Buy';
        if (inq === 'RENT') inqName = isAr ? 'استئجار سكني / تجاري' : 'Rent / Lease';
        else if (inq.includes('INVEST')) inqName = isAr ? 'استثمار عقاري وتوليد عوائد' : 'Investment';

        // Resolve Target Unit ID
        let targetUnitId = null;
        if (oppUnits && oppUnits.length > 0) {
            const prim = oppUnits.find(u => u.is_primary) || oppUnits[0];
            targetUnitId = prim.unit_id;
        }
        if (!targetUnitId && viewings && viewings.length > 0) {
            const vMatch = viewings.find(v => v.outcome === 'INTERESTED' || v.outcome === 'ACCEPTED' || v.status === 'COMPLETED') || viewings[0];
            targetUnitId = vMatch.unit_id;
        }
        if (!targetUnitId) {
            targetUnitId = (taskObj && taskObj.unit_id) || (taskOpp && taskOpp.unit_id) || (taskLead && taskLead.unit_id) || window.currentViewingUnitId;
        }

        let unitData = null;
        if (targetUnitId) {
            try {
                const uRes = await apiRequest(`${API_BASE}/api/v1/units/${encodeURIComponent(targetUnitId)}`);
                if (uRes && uRes.data && (uRes.data.unit_id || uRes.data.unit_number)) {
                    unitData = uRes.data;
                }
            } catch (e) {
                console.warn("Could not fetch unit details for decision support:", e);
            }
        }

        // Strictly check if valid unit data exists
        const hasUnit = Boolean(unitData && (unitData.unit_id || unitData.unit_number));

        // Orientation mapper
        const orientationMap = {
            'NORTH': isAr ? 'شمالية' : 'North',
            'SOUTH': isAr ? 'جنوبية' : 'South',
            'EAST': isAr ? 'شرقية' : 'East',
            'WEST': isAr ? 'غربية' : 'West',
            'NORTH_EAST': isAr ? 'شمالية شرقية' : 'North-East',
            'NORTH_WEST': isAr ? 'شمالية غربية' : 'North-West',
            'SOUTH_EAST': isAr ? 'جنوبية شرقية' : 'South-East',
            'SOUTH_WEST': isAr ? 'جنوبية غربية' : 'South-West'
        };
        const orientAr = unitData && unitData.orientation ? (orientationMap[unitData.orientation] || unitData.orientation) : '--';
        const oppExpVal = (opp && opp.expected_value != null) ? opp.expected_value : (taskOpp && taskOpp.expected_value != null ? taskOpp.expected_value : null);

        const ownerDisplay = unitData ? (unitData.owner_name || unitData.owner_customer_id || (isAr ? 'غير محدد' : 'Unspecified')) : '--';
        const ownerMobileDisplay = unitData && unitData.owner_mobile ? ` (${unitData.owner_mobile})` : '';

        // Build Lead Profile Card (Unified, compact, elegant presentation without boxy cell clutter)
        const leadOrient = lead.orientation ? (orientationMap[lead.orientation] || lead.orientation) : null;

        // 1. Inquiry Badge
        let inqBadgeCls = 'blue';
        let inqIcon = '🎯';
        if (inq === 'RENT') {
            inqBadgeCls = 'amber';
            inqIcon = '🔑';
        } else if (inq.includes('INVEST')) {
            inqBadgeCls = 'purple';
            inqIcon = '💼';
        }
        const inqBadgeHtml = `<span class="comp-pill ${inqBadgeCls}">${inqIcon} ${inqName}</span>`;

        // 2. Priority Badge
        const priVal = (lead.priority || (taskObj && taskObj.priority) || 'NORMAL').toUpperCase();
        let priBadgeCls = 'blue';
        let priIcon = '🔹';
        let priLabel = isAr ? 'عادية' : 'Normal';
        if (priVal === 'URGENT') {
            priBadgeCls = 'amber';
            priIcon = '🔥';
            priLabel = isAr ? 'عاجلة جداً' : 'Urgent';
        } else if (priVal === 'HIGH') {
            priBadgeCls = 'amber';
            priIcon = '⚡';
            priLabel = isAr ? 'مرتفعة' : 'High';
        } else if (priVal === 'LOW') {
            priBadgeCls = '';
            priIcon = '▫️';
            priLabel = isAr ? 'منخفضة' : 'Low';
        }
        const priBadgeHtml = `<span class="comp-pill ${priBadgeCls}">${priIcon} ${priLabel}</span>`;

        // 3. Status Badge
        const statusBadgeHtml = `<span class="comp-pill green">✓ ${qualStatus}</span>`;

        // 4. Quick Edit Lead Button
        const editLeadBtnHtml = `
            <button type="button" class="btn btn-sm" onclick="openLeadModalFromTask()" style="background:#ffffff; color:#1d4ed8; border:1px solid #bfdbfe; padding:2px 8px; border-radius:5px; font-size:0.78em; font-weight:700; cursor:pointer; display:inline-flex; align-items:center; gap:4px; box-shadow:0 1px 2px rgba(0,0,0,0.03);" title="${isAr ? 'تعديل بيانات واختيارات الطلب مباشرة' : 'Edit lead details directly'}">
                <span>✏️</span>
                <span>${isAr ? 'تعديل' : 'Edit'}</span>
            </button>
        `;

        // 5. Customer & Assigned Agent Strip
        const custName = lead.customer_name || (taskObj && taskObj.customer_name) || (isAr ? 'عميل غير محدد' : 'Unspecified');
        const custMobile = lead.customer_mobile ? `<a href="tel:${lead.customer_mobile}" style="color:#0369a1; text-decoration:none; font-weight:600; margin-inline-start:4px;">📞 ${lead.customer_mobile}</a>` : '';
        const agentName = lead.assigned_user_name || (taskObj && taskObj.assigned_user_name) || (isAr ? 'غير مسند' : 'Unassigned');

        const personStripHtml = `
            <div class="comp-profile-meta-strip">
                <div style="display:flex; align-items:center; flex-wrap:wrap; gap:6px;">
                    <span>👤 <strong>${custName}</strong></span>
                    ${custMobile}
                </div>
                <span style="opacity:0.35;">|</span>
                <div>
                    <span>🎖️ ${isAr ? 'الوسيط المكلف:' : 'Assigned Agent:'} <strong style="color:#0f172a;">${agentName}</strong></span>
                </div>
            </div>
        `;

        // 6. Property & Location Strip with Spatial Rules
        const projName = lead.project_name_ar || lead.project_name || '';
        const bldName = lead.building_name || lead.building_code || '';

        let spatialPillHtml = '';
        const isLand = (pTypeRaw && (pTypeRaw.includes('أرض') || pTypeRaw.toLowerCase().includes('land')));
        if (isLand) {
            spatialPillHtml = `<span class="comp-pill">📐 ${isAr ? 'أرض (بدون أدوار)' : 'Land (No floors)'}</span>`;
        } else if (lead.floor_no != null && lead.total_floors != null && Number(lead.total_floors) > 1) {
            spatialPillHtml = `<span class="comp-pill">🪜 ${lead.total_floors} ${isAr ? 'أدوار (تبدأ من الدور' : 'floors (from fl.'} ${lead.floor_no})</span>`;
        } else if (lead.floor_no != null) {
            spatialPillHtml = `<span class="comp-pill">🪜 ${isAr ? 'الدور:' : 'Floor:'} ${lead.floor_no}</span>`;
        } else if (lead.total_floors != null) {
            spatialPillHtml = `<span class="comp-pill">🪜 ${isAr ? 'إجمالي الأدوار:' : 'Total Floors:'} ${lead.total_floors}</span>`;
        }

        const propLocHtml = `
            <div style="display:flex; align-items:center; flex-wrap:wrap; gap:6px 10px; font-size:0.86em; color:#1e293b; padding:2px 0;">
                <span>🏠 <strong>${pType}</strong></span>
                <span style="color:#64748b;">${isAr ? 'في' : 'in'}</span>
                <span>📍 <strong>${city}</strong></span>
                ${projName ? `<span style="color:#475569;">• 🏗️ ${projName}</span>` : ''}
                ${bldName ? `<span style="color:#475569;">• 🏢 ${bldName}</span>` : ''}
                ${spatialPillHtml}
            </div>
        `;

        // 7. Specifications Micro-Pills
        const leadSpecPills = [];
        if (lead.area_min_sqm != null && Number(lead.area_min_sqm) > 0) {
            leadSpecPills.push(`<span class="comp-pill">📐 ≥ ${Number(lead.area_min_sqm).toLocaleString()} م²</span>`);
        }
        if (lead.bedrooms_min != null && Number(lead.bedrooms_min) > 0) {
            leadSpecPills.push(`<span class="comp-pill">🛏️ ${lead.bedrooms_min} ${isAr ? 'غرف' : 'Bedrooms'}</span>`);
        }
        if (lead.bathrooms_min != null && Number(lead.bathrooms_min) > 0) {
            leadSpecPills.push(`<span class="comp-pill">🚿 ${lead.bathrooms_min} ${isAr ? 'حمامات' : 'Baths'}</span>`);
        }
        if (lead.parking_spaces != null && Number(lead.parking_spaces) > 0) {
            leadSpecPills.push(`<span class="comp-pill">🚗 ${lead.parking_spaces} ${isAr ? 'مواقف' : 'Parking'}</span>`);
        }
        if (leadOrient) {
            leadSpecPills.push(`<span class="comp-pill">🧭 ${isAr ? 'الواجهة:' : 'Facing:'} ${leadOrient}</span>`);
        }
        if (lead.annual_operating_expenses != null && Number(lead.annual_operating_expenses) > 0) {
            leadSpecPills.push(`<span class="comp-pill amber">📉 ${isAr ? 'مصاريف:' : 'OpEx:'} ${Number(lead.annual_operating_expenses).toLocaleString()} ${isAr ? 'ريال' : 'SAR'}</span>`);
        }
        if (lead.annual_vacancy_rate != null) {
            leadSpecPills.push(`<span class="comp-pill purple">📊 ${isAr ? 'شغور:' : 'Vacancy:'} ${lead.annual_vacancy_rate}%</span>`);
        }

        const specPillsHtml = leadSpecPills.length > 0 
            ? `<div class="comp-pill-group">${leadSpecPills.join('')}</div>`
            : '';

        // 8. Investment Feasibility Strip (Only for INVESTMENT inquiries)
        let investNotesHtml = '';
        if (inq.includes('INVEST')) {
            const stratMap = { 'CORE': 'عائد تشغيلي فوري', 'BALANCED': 'عائد ونمو رأسمالي', 'GROWTH': 'تطوير وقيمة مضافة' };
            const riskMap = { 'LOW': 'منخفضة', 'MEDIUM': 'متوسطة', 'HIGH': 'عالية' };
            const stratLabel = lead.investment_strategy ? (stratMap[lead.investment_strategy] || lead.investment_strategy) : null;
            const riskLabel = lead.risk_tolerance ? (riskMap[lead.risk_tolerance] || lead.risk_tolerance) : null;

            const investChips = [];
            if (lead.target_yield_percent != null) investChips.push(`<span>🎯 العائد المستهدف: <strong>${lead.target_yield_percent}%</strong></span>`);
            if (lead.investment_horizon_years != null) investChips.push(`<span>⏳ الأفق: <strong>${lead.investment_horizon_years} سنوات</strong></span>`);
            if (stratLabel) investChips.push(`<span>📊 الإستراتيجية: <strong>${stratLabel}</strong></span>`);
            if (riskLabel) investChips.push(`<span>⚖️ المخاطر: <strong>${riskLabel}</strong></span>`);

            if (investChips.length > 0) {
                investNotesHtml = `
                    <div style="background:#faf5ff; border:1px solid #e9d5ff; border-radius:6px; padding:6px 10px; margin-top:4px; font-size:0.80em; color:#6b21a8; display:flex; flex-wrap:wrap; gap:8px;">
                        ${investChips.join('<span style=\"opacity:0.4;\">•</span>')}
                    </div>
                `;
            }
        }

        const effBudgetMin = lead.budget_min != null ? lead.budget_min : bMin;
        const effBudgetMax = lead.budget_max != null ? lead.budget_max : bMax;
        const budgetStr = (effBudgetMin || effBudgetMax)
            ? `${effBudgetMin ? Number(effBudgetMin).toLocaleString() : '0'} إلى ${effBudgetMax ? Number(effBudgetMax).toLocaleString() : (isAr ? 'غير مقيد' : 'Open')} ${isAr ? 'ريال' : 'SAR'}`
            : (isAr ? 'غير محدد' : 'Not specified');

        const budgetStripHtml = `
            <div class="comp-profile-footer-highlight green">
                <span>💰 <strong>${isAr ? 'الميزانية المستهدفة:' : 'Target Budget:'}</strong> <span style="font-size:1.02em; font-weight:800; color:#15803d; margin-inline-start:4px;">${budgetStr}</span></span>
            </div>
        `;

        // 9. Lead Profile Card Assembly
        const leadCardHtml = `
            <!-- Right Card: Current Lead Profile Card (بطاقة بيانات الطلب والعميل الموحدة) -->
            <div class="comp-profile-card card-lead">
                <div class="comp-profile-header">
                    <div class="comp-profile-title">
                        <span>📋</span>
                        <span>${isAr ? 'بيانات الطلب والعميل' : 'Lead & Client Profile'}</span>
                        <span class="comp-pill blue">#${lead.lead_id || leadId || '--'}</span>
                    </div>
                    <div class="comp-profile-badges">
                        ${inqBadgeHtml}
                        ${statusBadgeHtml}
                        ${priBadgeHtml}
                        ${editLeadBtnHtml}
                    </div>
                </div>
                ${personStripHtml}
                ${propLocHtml}
                ${specPillsHtml}
                ${investNotesHtml}
                ${budgetStripHtml}
            </div>
        `;

        // 10. Unit Profile Card Assembly (if unit exists)
        let unitCardHtml = '';
        if (hasUnit) {
            const unitPtRaw = unitData.property_type_name_ar || unitData.property_type_name || unitData.property_type_id || '--';
            const unitPtParsed = formatPropertyTypeDisplay(unitPtRaw);
            const unitPt = unitPtParsed.desc
                ? `${unitPtParsed.clean} <span title="${unitPtParsed.desc.replace(/"/g, '&quot;')}" style="cursor:help; opacity:0.8;">ℹ️</span>`
                : unitPtParsed.clean;

            const unitSpecPills = [];
            if (unitData.area_sqm != null && Number(unitData.area_sqm) > 0) {
                unitSpecPills.push(`<span class="comp-pill">📐 ${Number(unitData.area_sqm).toLocaleString()} م²</span>`);
            }
            if (unitData.bedrooms != null && Number(unitData.bedrooms) > 0) {
                unitSpecPills.push(`<span class="comp-pill">🛏️ ${unitData.bedrooms} ${isAr ? 'غرف' : 'Bedrooms'}</span>`);
            }
            if (unitData.bathrooms != null && Number(unitData.bathrooms) > 0) {
                unitSpecPills.push(`<span class="comp-pill">🚿 ${unitData.bathrooms} ${isAr ? 'حمامات' : 'Baths'}</span>`);
            }
            if (unitData.parking_spaces != null && Number(unitData.parking_spaces) > 0) {
                unitSpecPills.push(`<span class="comp-pill">🚗 ${unitData.parking_spaces} ${isAr ? 'مواقف' : 'Parking'}</span>`);
            }
            if (unitData.orientation) {
                unitSpecPills.push(`<span class="comp-pill">🧭 ${isAr ? 'الواجهة:' : 'Facing:'} ${orientAr}</span>`);
            }

            const inqType = ((taskLead && taskLead.inquiry_type) || (taskOpp && taskOpp.inquiry_type) || (taskObj && taskObj.inquiry_type) || '').toUpperCase();
            const isMultiBundle = Array.isArray(oppUnits) && oppUnits.length > 1;
            let bundleTotalVal = 0;
            let bundleTotalArea = 0;
            let multiBundleRosterHtml = '';

            if (isMultiBundle) {
                const rosterItems = oppUnits.map(bu => {
                    const buSt = String(bu.status || 'AVAILABLE').toUpperCase();
                    const buPrice = (inqType === 'RENT') ? (bu.rent_price ?? bu.offered_price ?? 0) : (bu.asking_price ?? bu.offered_price ?? 0);
                    const buArea = Number(bu.area_sqm || 0);
                    bundleTotalVal += Number(buPrice || 0);
                    bundleTotalArea += buArea;
                    const stClr = buSt === 'AVAILABLE' ? '#15803d' : (buSt === 'RENTED' ? '#0369a1' : '#b45309');
                    const stBg = buSt === 'AVAILABLE' ? '#dcfce7' : (buSt === 'RENTED' ? '#e0f2fe' : '#fef3c7');
                    return `
                        <div style="display:flex; justify-content:space-between; align-items:center; gap:8px; padding:5px 8px; background:#f8fafc; border:1px solid #e2e8f0; border-radius:6px; font-size:0.82em;">
                            <div style="display:flex; align-items:center; gap:6px; flex-wrap:wrap;">
                                <strong style="color:#1e3a8a;">#${bu.unit_number || bu.unit_id}</strong>
                                <span data-unit-status="${buSt}" style="background:${stBg}; color:${stClr}; padding:1px 6px; border-radius:4px; font-weight:700; font-size:0.88em;">${buSt}</span>
                                ${buArea > 0 ? `<span style="color:#64748b;">📐 ${buArea} م²</span>` : ''}
                            </div>
                            <strong style="color:#15803d;">${Number(buPrice || 0).toLocaleString()} ${isAr ? 'ريال' : 'SAR'}</strong>
                        </div>
                    `;
                }).join('');
                multiBundleRosterHtml = `
                    <div style="margin-top:6px; display:flex; flex-direction:column; gap:4px;">
                        <div style="font-size:0.8em; font-weight:700; color:#0f172a;">📦 ${isAr ? `حزمة الوحدات المشمولة بالصفقة (${oppUnits.length} وحدات — إجمالي المساحة ${bundleTotalArea.toLocaleString()} م²):` : `Bundled Deal Units (${oppUnits.length} units — ${bundleTotalArea.toLocaleString()} m²):`}</div>
                        ${rosterItems}
                    </div>
                `;
            }

            const unitPriceVal = isMultiBundle && bundleTotalVal > 0
                ? bundleTotalVal
                : ((inqType === 'RENT') ? (unitData.rent_price || unitData.asking_price) : (unitData.asking_price || unitData.rent_price));
            const unitValStr = unitPriceVal != null 
                ? `${Number(unitPriceVal).toLocaleString()} ${isAr ? 'ريال' : 'SAR'}` 
                : (oppExpVal != null ? `${Number(oppExpVal).toLocaleString()} ${isAr ? 'ريال' : 'SAR'}` : '--');

            // Spatial formatting for Unit Profile Card
            const isWholeBuilding = (unitPtRaw && (unitPtRaw.includes('عمارة') || unitPtRaw.includes('مبنى') || unitPtRaw.toLowerCase().includes('building')));
            const isStandaloneMulti = !unitData.building_id && (unitPtRaw && (unitPtRaw.includes('فيلا') || unitPtRaw.includes('دوبلكس') || unitPtRaw.toLowerCase().includes('villa') || unitPtRaw.toLowerCase().includes('duplex')));
            let unitFloorInfo = '';
            if (!isLand) {
                if (unitData.floor_label) {
                    unitFloorInfo = unitData.floor_label;
                } else if (isStandaloneMulti && unitData.total_floors != null && Number(unitData.total_floors) > 1) {
                    unitFloorInfo = `${unitData.total_floors} ${isAr ? 'أدوار' : 'floors'}`;
                } else if (unitData.floor_no != null) {
                    const fno = Number(unitData.floor_no);
                    const floorName = fno < 0 ? (isAr ? `البدروم (B${Math.abs(fno)})` : `Basement B${Math.abs(fno)}`) : (fno === 0 ? (isAr ? 'الدور الأرضي (G)' : 'Ground') : fno);
                    unitFloorInfo = `${isAr ? 'الطابق:' : 'Floor:'} ${floorName}`;
                } else if (unitData.total_floors) {
                    unitFloorInfo = `${isAr ? 'إجمالي الأدوار:' : 'Total Floors:'} ${unitData.total_floors}`;
                }
            }

            const showBuilding = !isLand && !isWholeBuilding && unitData.building_name;
            const cardIcon = isLand ? '🏞️' : (isWholeBuilding ? '🏢' : '🏠');

            const rawUnitStatus = String(unitData.status || 'AVAILABLE').toUpperCase();
            const unitStatusMetaMap = {
                'AVAILABLE': { icon: '🟢', ar: 'متاحة (AVAILABLE)', en: 'Available (AVAILABLE)', bg: '#dcfce7', clr: '#15803d', brd: '#86efac' },
                'RESERVED': { icon: '🟡', ar: 'محجوزة (RESERVED)', en: 'Reserved (RESERVED)', bg: '#fef3c7', clr: '#b45309', brd: '#fcd34d' },
                'SOLD': { icon: '🔴', ar: 'مباعة (SOLD)', en: 'Sold (SOLD)', bg: '#fee2e2', clr: '#b91c1c', brd: '#fca5a5' },
                'RENTED': { icon: '🔵', ar: 'مؤجرة (RENTED)', en: 'Rented (RENTED)', bg: '#e0f2fe', clr: '#0369a1', brd: '#7dd3fc' },
                'MAINTENANCE': { icon: '🟠', ar: 'تحت الصيانة (MAINTENANCE)', en: 'Maintenance (MAINTENANCE)', bg: '#ffedd5', clr: '#c2410c', brd: '#fdba74' },
                'INACTIVE': { icon: '⚪', ar: 'موقوفة (INACTIVE)', en: 'Inactive (INACTIVE)', bg: '#f1f5f9', clr: '#475569', brd: '#cbd5e1' }
            };
            const uStInfo = unitStatusMetaMap[rawUnitStatus] || {
                icon: '🏷️', ar: rawUnitStatus, en: rawUnitStatus, bg: '#f1f5f9', clr: '#334155', brd: '#cbd5e1'
            };
            const unitStatusBadgeHtml = `<span class="comp-pill" data-unit-status="${rawUnitStatus}" style="background:${uStInfo.bg}; color:${uStInfo.clr}; border:1px solid ${uStInfo.brd}; font-weight:800;">${uStInfo.icon} ${isAr ? uStInfo.ar : uStInfo.en}</span>`;

            unitCardHtml = `
                <!-- Left Card: Unit & Opportunity Profile Card (بطاقة بيانات الوحدة العقارية والصفقة) -->
                <div class="comp-profile-card card-unit">
                    <div class="comp-profile-header">
                        <div class="comp-profile-title">
                            <span>${cardIcon}</span>
                            <span>${isAr ? (isMultiBundle ? `بيانات الوحدات العقارية المشمولة (${oppUnits.length} وحدات)` : 'بيانات الوحدة العقارية والصفقة') : (isMultiBundle ? `Bundled Units Profile (${oppUnits.length} Units)` : 'Unit & Deal Profile')}</span>
                            <span class="comp-pill green">#${unitData.unit_number || unitData.unit_id}${isMultiBundle ? ` (+${oppUnits.length - 1})` : ''}</span>
                        </div>
                        <div class="comp-profile-badges">
                            ${unitStatusBadgeHtml}
                            <span class="comp-pill green">${unitPt}</span>
                        </div>
                    </div>
                    <div class="comp-profile-meta-strip">
                        <div>
                            <span>👤 ${isAr ? 'المالك:' : 'Owner:'} <strong style="color:#0f172a;">${ownerDisplay}</strong>${ownerMobileDisplay}</span>
                        </div>
                        ${unitData.developer_name ? `<span style="opacity:0.35;">|</span><div><span>🏢 ${isAr ? 'المطور:' : 'Developer:'} <strong style="color:#0369a1;">${unitData.developer_name}</strong></span></div>` : ''}
                        <span style="opacity:0.35;">|</span>
                        <div>
                            <span>📌 ${isAr ? 'حالة الوحدة:' : 'Unit Status:'} <strong style="color:${uStInfo.clr};">${isAr ? uStInfo.ar : uStInfo.en}</strong></span>
                        </div>
                    </div>
                    <div style="display:flex; align-items:center; flex-wrap:wrap; gap:6px 10px; font-size:0.86em; color:#1e293b; padding:2px 0;">
                        ${(unitData.city_name_ar || unitData.city_name || unitData.district_name) ? `<span>📍 <strong>${[isAr ? (unitData.city_name_ar || unitData.city_name) : (unitData.city_name_en || unitData.city_name), unitData.district_name].filter(Boolean).join(' • ')}</strong></span>` : ''}
                        ${(unitData.project_name || unitData.project_name_ar) ? `<span>🏗️ <strong>${unitData.project_name || unitData.project_name_ar}</strong></span>` : ''}
                        ${showBuilding ? `<span>• 🏢 <strong>${unitData.building_name}</strong></span>` : ''}
                        ${unitFloorInfo ? `<span class="comp-pill">🪜 ${unitFloorInfo}</span>` : ''}
                    </div>
                    ${unitSpecPills.length > 0 ? `<div class="comp-pill-group">${unitSpecPills.join('')}</div>` : ''}
                    ${multiBundleRosterHtml}
                    <div class="comp-profile-footer-highlight green">
                        <span>💰 <strong>${isAr ? (isMultiBundle ? `إجمالي قيمة الحزمة السنوية/السعرية (${oppUnits.length} وحدات):` : 'قيمة الوحدة العقارية:') : (isMultiBundle ? `Combined Bundle Value (${oppUnits.length} units):` : 'Property Unit Value:')}</strong> <span style="font-size:1.02em; font-weight:800; color:#15803d; margin-inline-start:4px;">${unitValStr}</span></span>
                    </div>
                </div>
            `;
        }

        solContentEl.innerHTML = `
            <div style="display: grid; grid-template-columns: ${hasUnit ? 'repeat(auto-fit, minmax(360px, 1fr))' : '1fr'}; gap: 12px; width: 100%;">
                ${leadCardHtml}
                ${unitCardHtml}
            </div>
        `;
    }

    // 5. Render Contract Installments & Payments + Invoices & Accounting
    const payListEl = document.getElementById('comp-payments-list');
    if (payListEl) {
        if (contractPayments.length === 0) {
            payListEl.innerHTML = '';
        } else {
            const conObj = contractDetailData.contract || {};
            const totalVal = Number(conObj.contract_value || 0);
            const totalPaid = contractPayments.reduce((s, p) => s + Number(p.amount_paid || 0), 0);
            const totalRem = Math.max(0, totalVal - totalPaid);
            const methodLabelMap = {
                'BANK_DEPOSIT': isAr ? 'إيداع بنكي' : 'Bank Deposit',
                'BANK_TRANSFER': isAr ? 'تحويل بنكي' : 'Bank Transfer',
                'CASHIER_CHECK': isAr ? 'شيك مصرفي مصدق' : 'Cashier Cheque',
                'CHEQUE': isAr ? 'شيك مصرفي مصدق' : 'Bank Cheque',
                'SADAD': isAr ? 'نظام سداد' : 'SADAD',
                'POS': isAr ? 'نقاط بيع مدى' : 'POS',
                'CASH': isAr ? 'نقدي' : 'Cash'
            };
            const payRowsHtml = contractPayments.map((p, idx) => {
                const isP = p.status === 'PAID';
                const isPart = p.status === 'PARTIAL';
                const stBg = isP ? '#dcfce7' : (isPart ? '#e0f2fe' : '#fef3c7');
                const stClr = isP ? '#15803d' : (isPart ? '#0369a1' : '#b45309');
                const stTxt = isP ? (isAr ? '✓ مسدد' : 'PAID') : (isPart ? (isAr ? 'جزئي' : 'PARTIAL') : (isAr ? '⏳ مستحق' : p.status));
                const mLabel = p.method ? (methodLabelMap[p.method] || p.method) : '--';
                const pDate = p.paid_at ? String(p.paid_at).substring(0, 10) : null;
                return `
                    <div style="background:#fff; border:1px solid ${isP ? '#86efac' : '#fde68a'}; border-radius:6px; padding:9px 12px; margin-bottom:6px; display:flex; justify-content:space-between; align-items:center; gap:10px; flex-wrap:wrap;">
                        <div style="flex:1; min-width:220px;">
                            <div style="font-weight:700; color:#0f172a; font-size:0.9em;">
                                #${idx + 1} ${p.notes || p.payment_reference || 'دفعة تعاقدية'}
                                <span style="font-family:monospace; font-size:0.82em; color:#64748b; margin-inline-start:4px;">(${p.payment_reference || p.payment_id})</span>
                            </div>
                            <div style="font-size:0.8em; color:#475569; margin-top:3px;">
                                المستحق: <strong>${Number(p.amount_due || 0).toLocaleString()} ر.س</strong>
                                &bull; المسدد: <strong style="color:${isP ? '#15803d' : '#0f172a'};">${Number(p.amount_paid || 0).toLocaleString()} ر.س</strong>
                                &bull; الاستحقاق: <span>${p.due_date || '--'}</span>
                                ${pDate ? `&bull; تاريخ السداد: <strong style="color:#15803d;">${pDate}</strong>` : ''}
                                &bull; الوسيلة: <span>${mLabel}</span>
                            </div>
                        </div>
                        <span style="background:${stBg}; color:${stClr}; font-weight:800; font-size:0.8em; padding:3px 10px; border-radius:12px;">${stTxt}</span>
                    </div>
                `;
            }).join('');
            payListEl.innerHTML = `
                <div style="background:#f8fafc; border:1.5px solid #bfdbfe; border-radius:8px; padding:10px 12px;">
                    <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:8px; padding-bottom:6px; border-bottom:1px dashed #cbd5e1;">
                        <strong style="color:#1e3a8a; font-size:0.92em;">💳 جدول دفعات العقد (${conObj.contract_number || ''}) وحالة التحصيل</strong>
                        <div style="font-size:0.8em; display:flex; gap:10px; flex-wrap:wrap;">
                            <span>إجمالي العقد: <strong>${totalVal.toLocaleString()} ر.س</strong></span>
                            <span style="color:#15803d;">المسدد: <strong>${totalPaid.toLocaleString()} ر.س</strong></span>
                            <span style="color:#b45309;">المتبقي: <strong>${totalRem.toLocaleString()} ر.س</strong></span>
                        </div>
                    </div>
                    ${payRowsHtml}
                </div>
            `;
        }
    }

    const invListEl = document.getElementById('comp-invoices-list');
    if (invListEl) {
        if (invoices.length === 0) {
            invListEl.innerHTML = `
                <div style="background:#fff; border:1px dashed #cbd5e1; border-radius:6px; padding:12px; text-align:center; color:#64748b;">
                    ${isAr ? 'لا توجد فواتير ضريبية أو قيود محاسبية مسجلة لهذا الطلب حتى الآن.' : 'No invoices or tax records found for this deal.'}
                </div>
            `;
        } else {
            invListEl.innerHTML = invoices.map(inv => {
                const isPaid = inv.status === 'PAID';
                const badgeClr = isPaid ? '#15803d' : '#b45309';
                const badgeBg = isPaid ? '#dcfce7' : '#fef3c7';

                return `
                    <div style="background:#fff; border:1px solid #fed7aa; border-radius:6px; padding:10px 14px; margin-bottom:6px; display:flex; justify-content:space-between; align-items:center; gap:8px;">
                        <div>
                            <strong style="color:#0f172a; font-size:0.92em;">فاتورة ضريبية #${inv.invoice_number}</strong>
                            <div style="font-size:0.8em; color:#64748b; margin-top:2px;">
                                المبلغ الإجمالي: <strong style="color:#0f172a;">${(inv.total_amount || 0).toLocaleString()} ريال</strong> (ضريبة: ${(inv.tax_amount || 0).toLocaleString()} ريال)
                            </div>
                        </div>
                        <span style="background:${badgeBg}; color:${badgeClr}; font-weight:700; font-size:0.8em; padding:3px 10px; border-radius:12px;">${inv.status}</span>
                    </div>
                `;
            }).join('');
        }
    }

    // Context-Aware Default Tab Selection based on task type:
    const upperTitle = taskTitle.toUpperCase();
    const upperTpl = templateId.toUpperCase();

    if (upperTitle.includes('عرض') || upperTpl.includes('OFFER')) {
        switchTaskRecordTab('solvency');
    } else if (upperTpl === 'TASK_CONTRACT_HANDOVER' || upperTpl === 'TASK_CONTRACT_RECONCILIATION') {
        if (contractPayments.length > 0 || invoices.length > 0) switchTaskRecordTab('finance');
        else if (reservations.length > 0) switchTaskRecordTab('deposits');
        else switchTaskRecordTab('docs');
    } else if (upperTitle.includes('عقد') || upperTitle.includes('حجز') || upperTitle.includes('عربون') || upperTpl.includes('CONTRACT') || upperTpl.includes('RESERVATION')) {
        if (reservations.length > 0) switchTaskRecordTab('deposits');
        else switchTaskRecordTab('docs');
    } else if (upperTitle.includes('معاين') || upperTitle.includes('فحص') || upperTpl.includes('VIEWING') || upperTpl.includes('INSPECTION')) {
        if (viewings.length > 0) switchTaskRecordTab('viewings');
        else switchTaskRecordTab('docs');
    } else if (upperTitle.includes('تأهيل') || upperTpl.includes('QUALIFY')) {
        switchTaskRecordTab('solvency');
    } else {
        switchTaskRecordTab('docs');
    }
}

/**
 * openDocumentPreview: فتح معاينة مباشرة لملف المستند أو العقد الرسمي داخل نافذة المعاينة المدمجة.
 */
function openDocumentPreview(docId, fileName) {
    document.getElementById('doc-preview-title').textContent = fileName || 'معاينة المستند الرسمي';
    const iframe = document.getElementById('doc-preview-iframe');
    iframe.removeAttribute('srcdoc');
    iframe.src = `${API_BASE}/api/v1/documents/${docId}/html`;
    window.currentPreviewDocId = docId;
    window.currentPreviewHtml = null;
    openModal('modal-doc-preview');
}

/**
 * printCurrentPreviewDoc: طباعة المستند المفتوح حالياً في نافذة المعاينة.
 */
function printCurrentPreviewDoc() {
    if (window.currentPreviewDocId) {
        printDocument(window.currentPreviewDocId);
    } else if (window.currentPreviewHtml) {
        const iframe = document.getElementById('doc-preview-iframe');
        if (iframe && iframe.contentWindow) {
            iframe.contentWindow.focus();
            iframe.contentWindow.print();
        }
    }
}

/**
 * downloadCurrentPreviewPdf: تنزيل نسخة PDF الرسمية للمستند المفتوح حالياً.
 */
function downloadCurrentPreviewPdf() {
    if (window.currentPreviewDocId) {
        window.open(`${API_BASE}/api/v1/documents/${encodeURIComponent(window.currentPreviewDocId)}/pdf?download=1`, '_blank');
    }
}

/**
 * populateContractDraftBuilderFields: استدعاء سياق مسودة العقد (/api/v1/contracts/draft-context) وتعبئة جدول الدفعات والشروط الخاصة قبل المراجعة القانونية.
 */
async function populateContractDraftBuilderFields(t, taskLead, taskOpp) {
    const oppId = (t && t.opportunity_id) || (taskOpp && taskOpp.opportunity_id) || '';
    const leadId = (t && t.lead_id) || (taskLead && taskLead.lead_id) || '';
    const qs = [];
    if (oppId) qs.push(`opportunity_id=${encodeURIComponent(oppId)}`);
    if (leadId) qs.push(`lead_id=${encodeURIComponent(leadId)}`);
    try {
        const ctxRes = await apiRequest(`${API_BASE}/api/v1/contracts/draft-context?${qs.join('&')}`);
        const ctx = (ctxRes && ctxRes.data) || {};
        const resIdEl = document.getElementById('comp-cdraft-reservation-id');
        if (resIdEl) resIdEl.value = ctx.reservation_id || '';
        const typeEl = document.getElementById('comp-cdraft-type');
        if (typeEl && ctx.contract_type) typeEl.value = ctx.contract_type;
        const valEl = document.getElementById('comp-cdraft-value');
        if (valEl && ctx.contract_value) valEl.value = ctx.contract_value;
        const sEl = document.getElementById('comp-cdraft-start-date');
        if (sEl && ctx.start_date) sEl.value = ctx.start_date;
        const eEl = document.getElementById('comp-cdraft-end-date');
        if (eEl && ctx.end_date) eEl.value = ctx.end_date;
        const specEl = document.getElementById('comp-cdraft-special-conditions');
        if (specEl && ctx.special_conditions && !specEl.value) specEl.value = ctx.special_conditions;
        const hintEl = document.getElementById('comp-cdraft-parties-hint');
        if (hintEl && (ctx.owner_name || ctx.customer_name || ctx.property_name)) {
            hintEl.innerHTML = `الطرف الأول (المالك): <strong>${ctx.owner_name || 'المالك'}</strong> &bull; الطرف الثاني: <strong>${ctx.customer_name || 'العميل'}</strong> &bull; العقار: <strong>${ctx.property_name || ctx.unit_number || '--'}</strong>`;
        }
        const tbody = document.getElementById('comp-cdraft-installments-tbody');
        if (tbody) {
            tbody.innerHTML = '';
            const sched = Array.isArray(ctx.installments_schedule) ? ctx.installments_schedule : [];
            sched.forEach(item => {
                addContractDraftInstallmentRow(
                    item.name || 'دفعة تعاقدية',
                    item.type || 'CONVEYANCE_CHECK',
                    item.method || 'CASHIER_CHECK',
                    item.timing_type || (item.type === 'DEPOSIT' ? 'IMMEDIATE' : 'AT_CONVEYANCE'),
                    item.days_after || 0,
                    item.amount || 0
                );
            });
            recalcContractDraftInstallments();
        }
    } catch (err) {
        console.warn('Could not load contract draft context:', err);
    }
}

/**
 * addContractDraftInstallmentRow: إضافة صف دفعة مالية جديدة إلى جدول دفعات مسودة العقد مع إعادة احتساب النسب والمبالغ.
 */
function addContractDraftInstallmentRow(name = '', instType = 'CONVEYANCE_CHECK', method = 'CASHIER_CHECK', timingType = 'AT_CONVEYANCE', daysAfter = 0, amount = 0) {
    const tbody = document.getElementById('comp-cdraft-installments-tbody');
    if (!tbody) return;
    const rowNum = tbody.children.length + 1;
    const tr = document.createElement('tr');
    tr.className = 'comp-cdraft-inst-row';
    const isDep = instType === 'DEPOSIT';
    tr.innerHTML = `
        <td style="padding:6px 8px; border-bottom:1px solid #e2e8f0; font-weight:700; color:#475569;">#${rowNum}</td>
        <td style="padding:6px 8px; border-bottom:1px solid #e2e8f0;">
            <input type="text" class="search-input cdraft-inst-name" value="${name || (isDep ? 'العربون المبدئي (تثبيت الحجز)' : `الدفعة التعاقدية #${rowNum}`)}" style="width:100%; font-size:0.84em; font-weight:600; padding:4px 8px;">
        </td>
        <td style="padding:6px 8px; border-bottom:1px solid #e2e8f0;">
            <select class="search-input cdraft-inst-type" style="width:100%; font-size:0.82em; padding:4px 6px;">
                <option value="DEPOSIT" ${instType === 'DEPOSIT' ? 'selected' : ''}>عربون مسدد</option>
                <option value="CONVEYANCE_CHECK" ${instType === 'CONVEYANCE_CHECK' ? 'selected' : ''}>دفعة إفراغ / تعاقد</option>
                <option value="DEFERRED_CHECK" ${instType === 'DEFERRED_CHECK' ? 'selected' : ''}>دفعة مؤجلة</option>
                <option value="CUSTOM" ${instType === 'CUSTOM' ? 'selected' : ''}>قسط مجدول</option>
            </select>
        </td>
        <td style="padding:6px 8px; border-bottom:1px solid #e2e8f0;">
            <select class="search-input cdraft-inst-method" style="width:100%; font-size:0.82em; padding:4px 6px;">
                <option value="BANK_DEPOSIT" ${method === 'BANK_DEPOSIT' ? 'selected' : ''}>إيداع بنكي</option>
                <option value="BANK_TRANSFER" ${method === 'BANK_TRANSFER' ? 'selected' : ''}>تحويل بنكي</option>
                <option value="CASHIER_CHECK" ${method === 'CASHIER_CHECK' ? 'selected' : ''}>شيك مصرفي مصدق</option>
                <option value="SADAD" ${method === 'SADAD' ? 'selected' : ''}>نظام سداد</option>
                <option value="POS" ${method === 'POS' ? 'selected' : ''}>نقاط بيع مدى</option>
                <option value="CASH" ${method === 'CASH' ? 'selected' : ''}>نقدي</option>
            </select>
        </td>
        <td style="padding:6px 8px; border-bottom:1px solid #e2e8f0;">
            <div style="display:flex; gap:4px; align-items:center;">
                <select class="search-input cdraft-inst-timing" style="flex:1; font-size:0.8em; padding:4px 4px;" onchange="const d=this.parentElement.querySelector('.cdraft-inst-days'); if(d) d.style.display=(this.value==='DAYS_AFTER'?'block':'none');">
                    <option value="IMMEDIATE" ${timingType === 'IMMEDIATE' ? 'selected' : ''}>فوري / مسدد بالحجز</option>
                    <option value="AT_CONVEYANCE" ${timingType === 'AT_CONVEYANCE' ? 'selected' : ''}>لدى مجلس الإفراغ</option>
                    <option value="DAYS_AFTER" ${timingType === 'DAYS_AFTER' ? 'selected' : ''}>بعد مهلة (أيام)</option>
                </select>
                <input type="number" class="search-input cdraft-inst-days" value="${daysAfter || 45}" min="1" style="width:52px; font-size:0.8em; padding:4px; display:${timingType === 'DAYS_AFTER' ? 'block' : 'none'};" title="عدد الأيام">
            </div>
        </td>
        <td style="padding:6px 8px; border-bottom:1px solid #e2e8f0;">
            <input type="number" class="search-input cdraft-inst-amount" step="0.01" min="0" value="${amount || 0}" style="width:100%; font-size:0.85em; font-weight:700; padding:4px 8px;" oninput="recalcContractDraftInstallments()">
        </td>
        <td style="padding:6px 8px; border-bottom:1px solid #e2e8f0; text-align:center;">
            <button type="button" class="btn btn-outline" style="color:#ef4444; border-color:#fca5a5; padding:2px 6px; font-size:0.75em; height:auto;" onclick="removeContractDraftInstallmentRow(this)">✕</button>
        </td>
    `;
    tbody.appendChild(tr);
    recalcContractDraftInstallments();
}

/**
 * removeContractDraftInstallmentRow: حذف صف دفعة من جدول مسودة العقد وإعادة موازنة الإجمالي.
 */
function removeContractDraftInstallmentRow(btn) {
    const tr = btn.closest('tr');
    if (tr) tr.remove();
    const rows = document.querySelectorAll('.comp-cdraft-inst-row');
    rows.forEach((r, idx) => {
        if (r.children[0]) r.children[0].textContent = `#${idx + 1}`;
    });
    recalcContractDraftInstallments();
}

/**
 * extractContractDraftScheduleFromUI: قراءة وتحويل صفوف جدول دفعات مسودة العقد من الواجهة إلى مصفوفة JSON مهيكلة للإرسال.
 */
function extractContractDraftScheduleFromUI() {
    const cVal = parseFloat(document.getElementById('comp-cdraft-value')?.value || '0');
    const rows = Array.from(document.querySelectorAll('.comp-cdraft-inst-row'));
    return rows.map((r, idx) => {
        const name = r.querySelector('.cdraft-inst-name')?.value?.trim() || `الدفعة #${idx + 1}`;
        const instType = r.querySelector('.cdraft-inst-type')?.value || 'CONVEYANCE_CHECK';
        const method = r.querySelector('.cdraft-inst-method')?.value || 'CASHIER_CHECK';
        const timingType = r.querySelector('.cdraft-inst-timing')?.value || 'AT_CONVEYANCE';
        const daysAfter = parseInt(r.querySelector('.cdraft-inst-days')?.value || '0', 10);
        const amount = parseFloat(r.querySelector('.cdraft-inst-amount')?.value || '0');
        let timingDesc = 'لدى مجلس الإفراغ العقاري (يوم الإفراغ)';
        if (timingType === 'IMMEDIATE' || instType === 'DEPOSIT') {
            timingDesc = 'مسدد ومثبت بموجب سند الحجز';
        } else if (timingType === 'DAYS_AFTER') {
            timingDesc = `مؤجل يستحق بعد (${daysAfter}) يوماً من تاريخ الإفراغ`;
        }
        return {
            seq: idx + 1,
            name,
            type: instType,
            method,
            timing_type: timingType,
            days_after: timingType === 'DAYS_AFTER' ? daysAfter : 0,
            timing_desc: timingDesc,
            amount,
            pct: cVal > 0 ? Number(((amount / cVal) * 100).toFixed(2)) : 0
        };
    }).filter(x => x.amount > 0);
}

/**
 * recalcContractDraftInstallments: التحقق اللحظي من مطابقة مجموع الدفعات لقيمة العقد الإجمالية وعرض مؤشر الاتزان المالي.
 */
function recalcContractDraftInstallments() {
    const cVal = parseFloat(document.getElementById('comp-cdraft-value')?.value || '0');
    const badge = document.getElementById('comp-cdraft-inst-badge');
    if (!badge) return;
    const sched = extractContractDraftScheduleFromUI();
    const sum = sched.reduce((acc, x) => acc + x.amount, 0);
    const diff = cVal - sum;
    if (cVal > 0 && Math.abs(diff) <= 1) {
        badge.textContent = `✓ مطابق لإجمالي العقد (${sched.length} دفعات — ${cVal.toLocaleString()} ر.س)`;
        badge.style.background = '#dcfce7';
        badge.style.color = '#15803d';
        badge.style.borderColor = '#86efac';
    } else if (diff > 1) {
        badge.textContent = `⚠️ متبقي غير موزع: ${diff.toLocaleString()} ر.س`;
        badge.style.background = '#fef3c7';
        badge.style.color = '#b45309';
        badge.style.borderColor = '#fde68a';
    } else if (cVal > 0) {
        badge.textContent = `❌ يتجاوز قيمة العقد بـ ${Math.abs(diff).toLocaleString()} ر.س`;
        badge.style.background = '#fee2e2';
        badge.style.color = '#b91c1c';
        badge.style.borderColor = '#fca5a5';
    }
}

/**
 * previewContractDraftBeforeSubmit: حفظ التعديلات المبدئية وفتح معاينة حية لوثيقة مسودة العقد الرسمي قبل إرسالها للاعتماد القانوني.
 */
async function previewContractDraftBeforeSubmit() {
    const t = window.currentExecutingTask || {};
    const lead = window.currentExecutingLead || {};
    const opp = window.currentExecutingOpp || {};
    const cType = document.getElementById('comp-cdraft-type')?.value || 'SALE';
    const cVal = parseFloat(document.getElementById('comp-cdraft-value')?.value || '0');
    const sDate = document.getElementById('comp-cdraft-start-date')?.value || null;
    const eDate = document.getElementById('comp-cdraft-end-date')?.value || null;
    const resId = document.getElementById('comp-cdraft-reservation-id')?.value || null;
    const spec = document.getElementById('comp-cdraft-special-conditions')?.value?.trim() || document.getElementById('comp-notes')?.value?.trim() || '';
    const sched = extractContractDraftScheduleFromUI();

    try {
        const res = await fetch(`${API_BASE}/api/v1/contracts/draft-preview-html`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                opportunity_id: t.opportunity_id || opp.opportunity_id || null,
                lead_id: t.lead_id || lead.lead_id || null,
                reservation_id: resId,
                unit_id: t.unit_id || lead.unit_id || null,
                customer_id: t.customer_id || lead.customer_id || null,
                contract_type: cType,
                contract_value: cVal > 0 ? cVal : null,
                start_date: sDate,
                end_date: eDate,
                installments_schedule: sched,
                special_conditions: spec
            })
        });
        if (!res.ok) {
            throw new Error('تعذر توليد معاينة مسودة العقد');
        }
        const html = await res.text();
        document.getElementById('doc-preview-title').textContent = 'معاينة ومراجعة مسودة العقد الرسمي قبل الإرسال للاعتماد القانوني';
        const iframe = document.getElementById('doc-preview-iframe');
        iframe.removeAttribute('src');
        iframe.srcdoc = html;
        window.currentPreviewDocId = null;
        window.currentPreviewHtml = html;
        openModal('modal-doc-preview');
    } catch (err) {
        alert('خطأ أثناء عرض مسودة العقد: ' + err.message);
    }
}

/**
 * printDocument: فتح نسخة HTML القابلة للطباعة لأي مستند محفوظ في خزينة المستندات.
 */
function printDocument(docId) {
    window.open(`${API_BASE}/api/v1/documents/${docId}/html`, '_blank');
}

/**
 * openTaskDocumentGeneratorModal: فتح نافذة إصدار وتوثيق مستند رسمي جديد مرتبط بالمهمة قيد التنفيذ.
 */
function openTaskDocumentGeneratorModal() {
    openModal('modal-task-gen-doc');
}

/**
 * submitGenerateTaskDocument: إرسال طلب توليد المستند الرسمي إلى (/api/v1/documents/generate) وتحديث قائمة مستندات المهمة فوراً.
 */
async function submitGenerateTaskDocument() {
    const docTypeCode = document.getElementById('gen-doc-type').value;
    const customNotes = document.getElementById('gen-doc-notes').value;
    const t = window.currentExecutingTask || {};
    const lead = window.currentExecutingLead || {};
    const opp = window.currentExecutingOpp || {};

    const payload = {
        document_type_code: docTypeCode,
        lead_id: t.lead_id || lead.lead_id || null,
        opportunity_id: t.opportunity_id || opp.opportunity_id || null,
        task_id: t.task_id || null,
        unit_id: t.unit_id || (lead && lead.unit_id) || null,
        customer_id: t.customer_id || (lead && lead.customer_id) || null,
        custom_payload: customNotes ? { "notes": customNotes } : null
    };

    try {
        const res = await apiRequest(`${API_BASE}/api/v1/documents/generate`, {
            method: 'POST',
            body: JSON.stringify(payload)
        });
        if (res && res.data) {
            closeModal('modal-task-gen-doc');
            alert(`✓ تم إصدار وتوثيق المستند الرسمي بنجاح وحفظه في خزينة المستندات!\n\nرقم الوثيقة: ${res.data.document_id}\nالملف: ${res.data.file_name}`);
            await loadTaskReferenceDocuments(t, lead, opp);
        }
    } catch (err) {
        alert(`خطأ أثناء إصدار المستند: ${err}`);
    }
}


window.registerTasksModule('04-decision-support-and-docs');
