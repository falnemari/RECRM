/**
 * ============================================================================
 * وحدة شاشة المهام (06): حاسبات التحليل المالي والتقييم للفرص الاستثمارية
 * File: src/ui/js/tasks/06-investment-underwriting.js
 * ============================================================================
 * الهدف والمسؤولية:
 *   تجميع كافة الحاسبات التفاعلية الخاصة بمسار الفرص الاستثمارية (TASK_INVEST_*):
 *   1. التفاوض السعري المبني على خصم عيوب الفحص الفني (CapEx) وإعداد عرض الاستحواذ.
 *   2. التدقيق المالي وتوليد مهام التدقيق المتوازية (الفنية / القانونية / المالية).
 *   3. الحاسبة الحية لمؤشرات العائد: صافي الدخل التشغيلي (NOI)، معدل الرسملة (Cap Rate)،
 *      العائد النقدي (Cash-on-Cash Yield)، والانحراف عن خط الأساس.
 *   4. مصفوفة مقارنة الأصول الاستثمارية وحساب رسوم الاستحواذ النظامية (RETT 5% + السعي 2.5%).
 *
 * المسارات الخلفية المرتبطة:
 *   - GET  /api/v1/investment/opportunities/{opp_id}/due-diligence
 *   - POST /api/v1/tasks (لتوليد مهام التدقيق الموازي)
 *   - PUT  /api/v1/units/{unit_id} (لمزامنة بيانات العائد على الوحدة)
 * ============================================================================
 */

/**
 * setupInvestDiscountNegotiationFields: بناء واجهة التفاوض على السعر وخصم عيوب الفحص الفني (CapEx) وحساب Cap Rate وCoC لحظياً في مهام الاستثمار.
 */
async function setupInvestDiscountNegotiationFields(t, taskLead, taskOpp) {
    let origPrice = (taskOpp && taskOpp.expected_value) || (taskLead && taskLead.budget_max) || 0;
    let capexDiscount = 0;
    let grossRent = origPrice * 0.08;
    let opexVal = grossRent * 0.10;
    let targetNoi = Math.max(0, grossRent - (grossRent * 0.05) - opexVal);
    let discountedPrice = origPrice;

    if (t && t.opportunity_id) {
        try {
            const ddrRes = await fetch(`${API_BASE}/api/v1/investment/opportunities/${t.opportunity_id}/due-diligence`);
            const ddrJson = await ddrRes.json();
            if (ddrJson.data && ddrJson.data.length > 0) {
                const rep = ddrJson.data[0];
                if (rep.purchase_price_sar) origPrice = parseFloat(rep.purchase_price_sar);
                if (rep.suggested_price_adjustment_sar) capexDiscount = parseFloat(rep.suggested_price_adjustment_sar);
                else if (rep.estimated_capex_sar) capexDiscount = parseFloat(rep.estimated_capex_sar);
                discountedPrice = Math.max(0, origPrice - capexDiscount);
                if (rep.gross_annual_rent_sar) grossRent = parseFloat(rep.gross_annual_rent_sar);
                if (rep.operating_expenses_opex_sar) opexVal = parseFloat(rep.operating_expenses_opex_sar);
                if (rep.net_operating_income_noi_sar) targetNoi = parseFloat(rep.net_operating_income_noi_sar);
                else targetNoi = Math.max(0, grossRent - (grossRent * 0.05) - opexVal);
            }
        } catch (_) {}
    }

    window.origInvestPrice = origPrice;
    window.capexInvestDiscount = capexDiscount;
    window.discountedInvestPrice = discountedPrice;

    window.updateNegotiatedPriceFields = function(decision) {
        const pInput = document.getElementById('comp-invest-disc-approved-price');
        const eqInput = document.getElementById('comp-invest-disc-equity');
        if (!pInput || !eqInput) return;
        if (decision === 'DISCOUNT_ACCEPTED') {
            pInput.value = window.discountedInvestPrice;
            eqInput.value = window.discountedInvestPrice;
        } else if (decision === 'COMPROMISE_AGREED') {
            const compromise = Math.round((window.origInvestPrice + window.discountedInvestPrice) / 2);
            pInput.value = compromise;
            eqInput.value = compromise;
        } else if (decision === 'DISCOUNT_REJECTED') {
            pInput.value = window.origInvestPrice;
            eqInput.value = window.origInvestPrice;
        }
        window.calcNegotiatedKPIs();
    };

    window.calcNegotiatedKPIs = function(noiManual = false) {
        const p = parseFloat(document.getElementById('comp-invest-disc-approved-price')?.value) || 0;
        const eq = parseFloat(document.getElementById('comp-invest-disc-equity')?.value) || p;
        const rent = parseFloat(document.getElementById('comp-invest-disc-gross-rent')?.value) || 0;
        const opex = parseFloat(document.getElementById('comp-invest-disc-opex')?.value) || 0;
        const noiInput = document.getElementById('comp-invest-disc-noi');
        let noi = parseFloat(noiInput?.value) || 0;

        if (!noiManual && noiInput) {
            noi = Math.max(0, rent - (rent * 0.05) - opex);
            noiInput.value = noi;
        }

        const badge = document.getElementById('comp-invest-disc-kpi-badge');
        if (badge) {
            const capRate = p > 0 ? ((noi / p) * 100).toFixed(2) : '0.00';
            const coc = eq > 0 ? ((noi / eq) * 100).toFixed(2) : '0.00';
            badge.innerHTML = `Cap Rate: ${capRate}% | CoC Yield: ${coc}%`;
        }
    };

    const container = document.getElementById('comp-outcome-options');
    if (container) {
        const headerHtml = `
            <div style="background:#eff6ff; border:1px solid #bfdbfe; border-radius:8px; padding:12px; margin-bottom:12px;">
                <div style="font-weight:700; color:#1e40af; font-size:0.9em; margin-bottom:6px;">💰 تفاصيل الأصل ومبالغ التفاوض السعري وعيوب الفحص (CapEx):</div>
                <div style="display:grid; grid-template-columns: repeat(3, 1fr); gap:6px; background:#fff; padding:8px; border-radius:6px; text-align:center; border:1px solid #dbeafe;">
                    <div>
                        <div style="font-size:0.75em; color:#64748b;">سعر الأصل المطلوب</div>
                        <div style="font-weight:700; color:#0f172a;" id="disp-disc-orig-price">${Number(origPrice).toLocaleString()} SAR</div>
                    </div>
                    <div>
                        <div style="font-size:0.75em; color:#dc2626;">خصم عيوب الفحص (CapEx)</div>
                        <div style="font-weight:700; color:#dc2626;" id="disp-disc-capex">-${Number(capexDiscount).toLocaleString()} SAR</div>
                    </div>
                    <div>
                        <div style="font-size:0.75em; color:#16a34a;">السعر المخفض المقترح</div>
                        <div style="font-weight:700; color:#16a34a;" id="disp-disc-target-price">${Number(discountedPrice).toLocaleString()} SAR</div>
                    </div>
                </div>
            </div>
        `;
        const footerHtml = `
            <div style="background:#f8fafc; border:1.5px solid #cbd5e1; border-radius:8px; padding:14px; margin-top:12px; margin-bottom:12px;">
                <div style="font-weight:700; font-size:0.9em; color:#0f172a; margin-bottom:6px;">📝 البيانات المعتمدة للتفاوض (تُغذى تلقائياً لمهمة خط الأساس):</div>
                <div style="font-size:0.78em; color:#64748b; margin-bottom:12px;">يتم حفظ هذه البيانات واعتمادها لتغذية المهمة اللاحقة "الاستثمار — تأسيس خط الأساس لأداء الاستثمار":</div>
                <div class="form-row">
                    <div class="form-group">
                        <label style="font-size:0.8em; font-weight:700; color:#0f172a;">سعر الاستحواذ المعتمد (SAR) *</label>
                        <input type="number" id="comp-invest-disc-approved-price" value="${discountedPrice}" class="search-input" style="width:100%; font-weight:700; color:#15803d;" oninput="window.calcNegotiatedKPIs()">
                    </div>
                    <div class="form-group">
                        <label style="font-size:0.8em; font-weight:700; color:#0f172a;">رأس المال النقدي المستثمر (Equity) (SAR) *</label>
                        <input type="number" id="comp-invest-disc-equity" value="${discountedPrice}" class="search-input" style="width:100%; font-weight:700;" oninput="window.calcNegotiatedKPIs()">
                    </div>
                </div>
                <div class="form-row" style="margin-top:8px;">
                    <div class="form-group">
                        <label style="font-size:0.8em; font-weight:700; color:#0f172a;">إجمالي الإيجار السنوي (SAR) *</label>
                        <input type="number" id="comp-invest-disc-gross-rent" value="${grossRent}" class="search-input" style="width:100%; font-weight:700;" oninput="window.calcNegotiatedKPIs()">
                    </div>
                    <div class="form-group">
                        <label style="font-size:0.8em; font-weight:700; color:#0f172a;">مصاريف التشغيل السنوية OPEX (SAR)</label>
                        <input type="number" id="comp-invest-disc-opex" value="${opexVal}" class="search-input" style="width:100%;" oninput="window.calcNegotiatedKPIs()">
                    </div>
                </div>
                <div class="form-row" style="margin-top:8px;">
                    <div class="form-group">
                        <label style="font-size:0.8em; font-weight:700; color:#0f172a;">صافي الدخل المستهدف NOI (SAR) *</label>
                        <input type="number" id="comp-invest-disc-noi" value="${targetNoi}" class="search-input" style="width:100%; font-weight:700; color:#0369a1;" oninput="window.calcNegotiatedKPIs(true)">
                    </div>
                    <div class="form-group" style="display:flex; flex-direction:column; justify-content:center;">
                        <label style="font-size:0.8em; font-weight:700; color:#475569;">مؤشرات الأداء اللحظية المتوقعة:</label>
                        <div id="comp-invest-disc-kpi-badge" style="background:#e0f2fe; color:#0369a1; padding:6px 10px; border-radius:6px; font-weight:700; font-size:0.82em;">
                            Cap Rate: ${(targetNoi / (discountedPrice || 1) * 100).toFixed(2)}% | CoC Yield: ${(targetNoi / (discountedPrice || 1) * 100).toFixed(2)}%
                        </div>
                    </div>
                </div>
            </div>
        `;
        container.insertAdjacentHTML('afterbegin', headerHtml);
        container.insertAdjacentHTML('beforeend', footerHtml);
    }
}

/**
 * setupInvestAcquisitionOfferFields: عرض ملخص سعر الأصل وخصم النفقات الرأسمالية المقترح عند إعداد عرض الاستحواذ الاستثماري.
 */
async function setupInvestAcquisitionOfferFields(t, taskLead, taskOpp) {
    let origPrice = (taskOpp && taskOpp.expected_value) || (taskLead && taskLead.unit_price) || 0;
    let capexDiscount = 0;
    let adjustedPrice = origPrice;

    if (t && t.opportunity_id) {
        try {
            const ddrRes = await fetch(`${API_BASE}/api/v1/investment/opportunities/${t.opportunity_id}/due-diligence`);
            const ddrJson = await ddrRes.json();
            if (ddrJson.data && ddrJson.data.length > 0) {
                const rep = ddrJson.data[0];
                if (rep.purchase_price_sar) origPrice = parseFloat(rep.purchase_price_sar);
                if (rep.suggested_price_adjustment_sar) capexDiscount = parseFloat(rep.suggested_price_adjustment_sar);
                else if (rep.estimated_capex_sar) capexDiscount = parseFloat(rep.estimated_capex_sar);
                adjustedPrice = Math.max(0, origPrice - capexDiscount);
            }
        } catch (_) {}
    }

    const container = document.getElementById('comp-outcome-options');
    if (container) {
        const headerHtml = `
            <div style="background:#eff6ff; border:1px solid #bfdbfe; border-radius:6px; padding:10px; margin-bottom:12px;">
                <div style="font-weight:700; color:#1e40af; font-size:0.88em; margin-bottom:6px;">💰 تفاصيل عرض الاستحواذ والتعديل السعري (CapEx):</div>
                <div style="display:grid; grid-template-columns: repeat(3, 1fr); gap:6px; background:#fff; padding:6px; border-radius:4px; text-align:center; border:1px solid #dbeafe;">
                    <div>
                        <div style="font-size:0.75em; color:#64748b;">سعر الأصل المطلوب</div>
                        <div style="font-weight:700; color:#0f172a;">${Number(origPrice).toLocaleString()} SAR</div>
                    </div>
                    <div>
                        <div style="font-size:0.75em; color:#dc2626;">خصم عيوب الفحص (CapEx)</div>
                        <div style="font-weight:700; color:#dc2626;">-${Number(capexDiscount).toLocaleString()} SAR</div>
                    </div>
                    <div>
                        <div style="font-size:0.75em; color:#16a34a;">سعر العرض المخفض المقترح</div>
                        <div style="font-weight:700; color:#16a34a;">${Number(adjustedPrice).toLocaleString()} SAR</div>
                    </div>
                </div>
            </div>
        `;
        container.insertAdjacentHTML('afterbegin', headerHtml);
    }
}

// --- Live Investment DD & Monitoring Calculations ---
/**
 * recalcAuditMetrics: إعادة احتساب صافي الدخل التشغيلي (NOI) وصافي العائد ونسبة المصاريف التشغيلية أثناء التدقيق المالي للاستثمار.
 */
function recalcAuditMetrics() {
    const gRent = parseFloat(document.getElementById('comp-audit-gross-rent')?.value || '0');
    const vac = parseFloat(document.getElementById('comp-audit-vac')?.value || '0');
    const opex = parseFloat(document.getElementById('comp-audit-opex')?.value || '0');
    const noi = Math.max(0, gRent - vac - opex);
    
    const noiEl = document.getElementById('comp-audit-noi');
    if (noiEl) noiEl.value = Math.round(noi);

    const pPrice = window.currentAuditPurchasePrice || 12000000;
    const netYield = pPrice > 0 ? (noi / pPrice) * 100 : 0;
    const opexRatio = gRent > 0 ? (opex / gRent) * 100 : 0;

    const yieldEl = document.getElementById('comp-audit-net-yield');
    if (yieldEl) yieldEl.textContent = `${netYield.toFixed(2)}%`;

    const opexRatioEl = document.getElementById('comp-audit-opex-ratio');
    if (opexRatioEl) opexRatioEl.textContent = `${opexRatio.toFixed(1)}%`;
}

/**
 * spawnParallelAuditTasks: توليد مهام تدقيق فني ومالي وقانوني متوازية لفحص الأصل الاستثماري.
 */
async function spawnParallelAuditTasks() {
    const isAr = currentLang === 'ar';
    const t = window.currentExecutingTask;
    const opp = window.currentExecutingOpp;
    const lead = window.currentExecutingLead;

    const oppId = (t && t.opportunity_id) || (opp && opp.opportunity_id) || null;
    const leadId = (t && t.lead_id) || (lead && lead.lead_id) || null;
    const custId = (t && t.customer_id) || (opp && opp.customer_id) || (lead && lead.customer_id) || null;
    const taskId = t ? t.task_id : null;

    const confirmMsg = isAr 
        ? 'هل ترغب في توليد 3 مهام فحص وتدقيق متوازية لفرق العمل المختصة؟\n\n1. الشؤون القانونية: تدقيق عقود الإيجار ونظام إيجار ومخاطر الإخلاء.\n2. الحسابات المالية: مطابقة التحصيل البنكي الفعلي وفحص التعثرات.\n3. إدارة الأملاك والمرافق: فحص فواتير ومصروفات التشغيل OPEX وصيانة المصاعد.'
        : 'Do you want to spawn 3 parallel audit tasks for specialized teams (Legal, Accounting, Facilities)?';

    if (!confirm(confirmMsg)) return;

    const subTasks = [
        {
            title: isAr ? 'الاستثمار — تدقيق عقود الإيجار الموثقة وشروط الإخلاء والنزاعات' : 'Investment — Legal Lease Contracts & Eviction Audit',
            template_id: 'TASK_INVEST_VALIDATE_FINANCIALS',
            priority: 'HIGH',
            hours: 24
        },
        {
            title: isAr ? 'الاستثمار — المطابقة المحاسبية لسجلات التحصيل والتدفقات النقدية' : 'Investment — Financial Rent Roll & Bank Reconciliation',
            template_id: 'TASK_INVEST_VALIDATE_FINANCIALS',
            priority: 'HIGH',
            hours: 24
        },
        {
            title: isAr ? 'الاستثمار — فحص فواتير مصاريف التشغيل OPEX وعقود الصيانة' : 'Investment — Utility Invoices & OPEX Audit',
            template_id: 'TASK_INVEST_VALIDATE_FINANCIALS',
            priority: 'HIGH',
            hours: 48
        }
    ];

    let createdCount = 0;
    for (const st of subTasks) {
        const dueDt = new Date(Date.now() + st.hours * 3600 * 1000).toISOString();
        try {
            await apiRequest(`${API_BASE}/api/v1/tasks`, 'POST', {
                title: st.title,
                template_id: st.template_id,
                priority: st.priority,
                due_at: dueDt,
                opportunity_id: oppId,
                lead_id: leadId,
                customer_id: custId,
                parent_task_id: taskId,
                status: 'OPEN'
            });
            createdCount++;
        } catch (e) {
            console.error('Failed to spawn subtask:', e);
        }
    }

    alert(isAr
        ? `✓ تم بنجاح تفريع عدد (${createdCount}) مهام متوازية متخصصة ومربوطة بنفس الصفقة!\n\nيمكن للمختصين إنجازها، وتظهر نتائجهم ومرفقاتهم مباشرة في هذا التقرير.`
        : `✓ Successfully spawned ${createdCount} parallel audit sub-tasks!`);
    
    loadTasks();
}

/**
 * onOccCountChange: حساب نسبة الإشغال الفعلية تلقائياً عند تعديل عدد الوحدات المؤجرة مقابل إجمالي الوحدات.
 */
function onOccCountChange() {
    const occEl = document.getElementById('comp-invest-occ-count');
    const totEl = document.getElementById('comp-invest-tot-units');
    if (occEl && totEl) {
        const occ = parseInt(occEl.value, 10) || 0;
        const tot = parseInt(totEl.value, 10) || 0;
        if (tot < occ) {
            totEl.value = occ;
        }
    }
}

/**
 * calculateLiveInvestmentMetrics: الحاسبة الفورية لمؤشرات الجدوى الاستثمارية (NOI, Cap Rate, Cash-on-Cash, DSCR) داخل نافذة المهمة.
 */
function calculateLiveInvestmentMetrics(isVacManual = false) {
    const price = parseFloat(document.getElementById('comp-invest-price')?.value || '0');
    const grossRent = parseFloat(document.getElementById('comp-invest-gross-rent')?.value || '0');
    const occ = parseFloat(document.getElementById('comp-invest-actual-occ')?.value || '95');
    const capex = parseFloat(document.getElementById('comp-invest-capex')?.value || '0');
    const opexIn = document.getElementById('comp-invest-opex')?.value;
    const vacIn = document.getElementById('comp-invest-vac')?.value;

    // Vacancy allowance derived from actual occupancy unless manually specified
    let vacAllowance = 0;
    const vacEl = document.getElementById('comp-invest-vac');
    if (isVacManual) {
        if (vacEl) vacEl.dataset.manual = 'true';
        vacAllowance = parseFloat(vacIn || '0');
    } else if (vacEl && vacEl.dataset.manual === 'true' && vacIn !== undefined && vacIn !== '') {
        vacAllowance = parseFloat(vacIn || '0');
    } else {
        const vacPercent = Math.max(0, 100 - occ);
        vacAllowance = Math.round(grossRent * (vacPercent / 100.0));
        if (vacEl) {
            vacEl.value = vacAllowance;
        }
    }
    const egi = Math.max(0, grossRent - vacAllowance);

    // Operating expenses
    const opex = opexIn ? parseFloat(opexIn) : (grossRent * 0.10);
    const noi = Math.max(0, egi - opex);

    // Total Basis & Return yields
    const totalBasis = price + capex;
    const capRate = price > 0 ? ((noi / price) * 100).toFixed(2) : '0.00';
    const netYield = totalBasis > 0 ? ((noi / totalBasis) * 100).toFixed(2) : '0.00';

    const noiEl = document.getElementById('live-calc-noi');
    if (noiEl) noiEl.textContent = `${Number(noi.toFixed(2)).toLocaleString()} SAR`;
    const crEl = document.getElementById('live-calc-cap-rate');
    if (crEl) crEl.textContent = `${capRate}%`;
    const nyEl = document.getElementById('live-calc-net-yield');
    if (nyEl) nyEl.textContent = `${netYield}%`;

    // Solvency Stress Test under Seller Rejection
    const maxBudget = window.currentInvestorMaxBudget || 0;
    const worstCost = price + capex;
    const buffer = maxBudget > 0 ? (maxBudget - worstCost) : null;

    const mbEl = document.getElementById('live-calc-max-budget');
    if (mbEl) mbEl.textContent = maxBudget > 0 ? `${Number(maxBudget.toFixed(2)).toLocaleString()} SAR` : 'غير محددة';
    const wcEl = document.getElementById('live-calc-worst-cost');
    if (wcEl) wcEl.textContent = `${Number(worstCost.toFixed(2)).toLocaleString()} SAR`;
    const bufEl = document.getElementById('live-calc-capital-buffer');
    const badgeEl = document.getElementById('live-calc-solvency-badge');
    const noteEl = document.getElementById('live-calc-solvency-note');

    if (bufEl && maxBudget > 0) {
        bufEl.textContent = `${buffer >= 0 ? '+' : ''}${Number(buffer.toFixed(2)).toLocaleString()} SAR`;
        bufEl.style.color = buffer >= 0 ? '#16a34a' : '#dc2626';
    }
    if (badgeEl && maxBudget > 0) {
        if (buffer >= 0) {
            badgeEl.textContent = 'ملاءة مكتملة (Solvent)';
            badgeEl.style.background = '#dcfce7';
            badgeEl.style.color = '#15803d';
            if (noteEl) {
                noteEl.innerHTML = `<span style="color:#15803d;">✓ المستثمر يملك سيولة كافية ضمن ميزانيته القصوى (${Number(maxBudget.toFixed(2)).toLocaleString()} ر.س) لتحمل تكلفة الشراء كاملة والـ CapEx حتى في حال رفض البائع التعديل السعري (فائض أمان: <b>${Number(buffer.toFixed(2)).toLocaleString()} ريال</b>).</span>`;
            }
        } else {
            const deficit = Math.abs(buffer);
            badgeEl.textContent = 'مخاطرة سيولة وعجز تمويلي (Deficit)';
            badgeEl.style.background = '#fee2e2';
            badgeEl.style.color = '#b91c1c';
            if (noteEl) {
                noteEl.innerHTML = `<span style="color:#b91c1c;">⚠️ تتجاوز التكلفة سقف ميزانية المستثمر بعجز قدره <b>${Number(deficit.toFixed(2)).toLocaleString()} SAR</b> — إتمام الصفقة مشروط حتماً بقبول البائع للتعديل السعري أو توفير تمويل خارجي.</span>`;
            }
        }
    } else if (badgeEl) {
        badgeEl.textContent = 'بانتظار تحديد الميزانية';
        badgeEl.style.background = '#f1f5f9';
        badgeEl.style.color = '#64748b';
        if (noteEl) noteEl.textContent = 'يرجى التأكد من تحديد ميزانية المستثمر القصوى لحساب اختبار الملاءة وهامش الأمان.';
    }
}

/**
 * autoCalculateEstimatedCapex: تقدير النفقات الرأسمالية للإصلاحات (CapEx) تلقائياً بناءً على نتائج عناصر الفحص الفني والهندسي.
 */
function autoCalculateEstimatedCapex(force = false) {
    const price = parseFloat(document.getElementById('comp-invest-price')?.value || '0');
    const age = parseInt(document.getElementById('comp-invest-bld-age')?.value || '5', 10);
    const structCond = (document.getElementById('comp-invest-structural')?.value || 'GOOD').toUpperCase();
    const sbc = document.getElementById('comp-invest-sbc')?.value === 'true';
    const hvac = (document.getElementById('comp-invest-hvac')?.value || 'OPERATIONAL').toUpperCase();
    const elevators = (document.getElementById('comp-invest-elevators')?.value || 'OPERATIONAL').toUpperCase();
    const roofing = (document.getElementById('comp-invest-roofing')?.value || 'GOOD').toUpperCase();

    // 1. Structural Remediation
    const structRates = { 'EXCELLENT': 0.0, 'GOOD': 0.005, 'FAIR': 0.025, 'CRITICAL': 0.08 };
    const structuralCost = price * (structRates[structCond] ?? 0.005);

    // 2. SBC Compliance Retrofitting
    const sbcCost = sbc ? 0 : Math.max(50000, price * 0.015);

    // 3. HVAC Overhaul/Maintenance
    let hvacCost = 0;
    if (hvac === 'FAULTY') hvacCost = Math.max(80000, price * 0.035);
    else if (hvac === 'MAINTENANCE_REQUIRED') hvacCost = Math.max(20000, price * 0.010);

    // 4. Elevators Refurbishment
    let elevCost = 0;
    if (elevators === 'INOPERATIVE') elevCost = Math.max(100000, price * 0.020);
    else if (elevators === 'MAINTENANCE_REQUIRED') elevCost = Math.max(25000, price * 0.0075);

    // 5. Roofing & Waterproofing
    let roofingCost = 0;
    if (roofing === 'WATER_LEAKAGE') roofingCost = Math.max(45000, price * 0.012);
    else if (roofing === 'NEEDS_REPAIR') roofingCost = Math.max(15000, price * 0.005);

    // 6. Age Reserve
    let ageReserve = 0;
    if (age > 15) ageReserve = price * ((age - 15) * 0.003);
    else if (age > 8) ageReserve = price * ((age - 8) * 0.0015);

    const totalCapex = Math.round(structuralCost + sbcCost + hvacCost + elevCost + roofingCost + ageReserve);
    const suggestedDiscount = totalCapex;

    const capexEl = document.getElementById('comp-invest-capex');
    const priceAdjEl = document.getElementById('comp-invest-price-adj');

    if (capexEl && (force || !capexEl.dataset.userEdited)) {
        capexEl.value = totalCapex;
    }
    if (priceAdjEl && (force || !priceAdjEl.dataset.userEdited)) {
        priceAdjEl.value = suggestedDiscount;
    }
    calculateLiveInvestmentMetrics();
}

/**
 * onCapexManualChange: اعتماد القيمة المدخلة يدوياً للنفقات الرأسمالية وتحديث توصية خفض السعر.
 */
function onCapexManualChange() {
    const capexEl = document.getElementById('comp-invest-capex');
    const priceAdjEl = document.getElementById('comp-invest-price-adj');
    if (capexEl) capexEl.dataset.userEdited = 'true';
    if (priceAdjEl && !priceAdjEl.dataset.userEdited && capexEl) {
        priceAdjEl.value = capexEl.value;
    }
    calculateLiveInvestmentMetrics();
}

/**
 * onPriceAdjManualChange: تحديث مؤشرات التفاوض عند تعديل مبلغ خفض السعر المقترح يدوياً.
 */
function onPriceAdjManualChange() {
    const priceAdjEl = document.getElementById('comp-invest-price-adj');
    if (priceAdjEl) priceAdjEl.dataset.userEdited = 'true';
}

/**
 * calculateLiveMonitoringVariance: حساب نسبة الانحراف بين العائد الفعلي المحقق وخط الأساس المستهدف في مهام مراقبة أداء الاستثمار.
 */
function calculateLiveMonitoringVariance() {
    const act = parseFloat(document.getElementById('comp-mon-actual-income')?.value || '0');
    const target = parseFloat(document.getElementById('comp-mon-forecast-income')?.value || '0');
    const badge = document.getElementById('comp-mon-var-badge');
    if (badge && target > 0) {
        const variance = (((act - target) / target) * 100).toFixed(2);
        badge.textContent = `انحراف الأداء: ${variance > 0 ? '+' : ''}${variance}%`;
        badge.style.color = variance >= 0 ? '#16a34a' : '#dc2626';
    }
}

let investAvailableUnitsList = [];

/**
 * populateInvestReturnsUnits: جلب الوحدات المرشحة للاستثمار وبناء مصفوفة مقارنة العوائد والمخاطر لاختيار الأصل الأمثل.
 */
async function populateInvestReturnsUnits(task, taskLead, taskOpp) {
    const listEl = document.getElementById('invest-compare-unit-selector-list');
    if (!listEl) return;
    const isAr = currentLang === 'ar';
    listEl.innerHTML = `<div style="grid-column: 1/-1; color:#64748b; padding:10px; text-align:center;">${isAr ? 'جاري استدعاء الوحدات الاستثمارية المتاحة...' : 'Loading candidate units...'}</div>`;

    let units = [];
    try {
        const res = await apiRequest(`${API_BASE}/api/v1/units?page_size=100`);
        units = (res && res.data) ? res.data : [];
    } catch (_) {}

    // Exclude SOLD and RENTED
    let validUnits = units.filter(u => {
        const st = (u.status || '').toUpperCase();
        const purpose = (u.listing_purpose || '').toUpperCase();
        const isNotSoldOrRented = st !== 'SOLD' && st !== 'RENTED';
        const isInvestment = purpose === 'INVESTMENT' || purpose === 'ALL' || !purpose;
        return isNotSoldOrRented && isInvestment;
    });

    // If fewer than 2 units matched purpose filter, fallback to all non-sold units
    if (validUnits.length < 2) {
        validUnits = units.filter(u => {
            const st = (u.status || '').toUpperCase();
            return st !== 'SOLD' && st !== 'RENTED';
        });
    }

    investAvailableUnitsList = validUnits;

    if (validUnits.length === 0) {
        listEl.innerHTML = `<div style="grid-column: 1/-1; background:#fff; border:1px dashed #cbd5e1; padding:12px; text-align:center; color:#c2410c;">${isAr ? 'لا توجد وحدات عقارية متاحة حالياً للمقارنة.' : 'No available properties for comparison.'}</div>`;
        return;
    }

    // Fetch already linked units for this opportunity if any
    let preSelectedIds = [];
    if (taskOpp && taskOpp.opportunity_id) {
        try {
            const oppRes = await apiRequest(`${API_BASE}/api/v1/sales/opportunities/${taskOpp.opportunity_id}`);
            if (oppRes && oppRes.units && oppRes.units.length > 0) {
                preSelectedIds = oppRes.units.map(u => u.unit_id);
            }
        } catch (_) {}
    }

    // If no pre-selected, default-select the first unit or up to 3 units if multiple available
    if (preSelectedIds.length === 0) {
        preSelectedIds = validUnits.slice(0, Math.min(3, Math.max(1, validUnits.length))).map(u => u.unit_id);
    }

    listEl.innerHTML = validUnits.map(u => {
        const isChecked = preSelectedIds.includes(u.unit_id);
        const priceFmt = u.asking_price ? `${Number(u.asking_price).toLocaleString()} SAR` : (isAr ? 'حسب التقييم' : 'At Valuation');
        const rentFmt = u.rent_price ? `${Number(u.rent_price).toLocaleString()} SAR/سنة` : `<span style="color:#d97706; font-size:0.9em;">${isAr ? '(الإيجار: غير محدد)' : '(Rent: Not set)'}</span>`;
        const propTypeName = isAr ? (u.property_type_name_ar || u.property_type_name || 'شقة سكنية') : (u.property_type_name || 'Residential');
        const purposeBadge = (u.listing_purpose || 'ALL').toUpperCase();

        return `
            <label class="invest-unit-card-label" id="invest-card-${u.unit_id}" style="display:flex; align-items:flex-start; gap:8px; background:#fff; border:${isChecked ? '2px solid #0284c7' : '1px solid #cbd5e1'}; border-radius:6px; padding:8px 10px; cursor:pointer; transition:0.15s ease;">
                <input type="checkbox" name="invest_compare_unit_select" value="${u.unit_id}"
                    data-unit-number="${u.unit_number || u.unit_id}"
                    data-prop-type="${propTypeName}"
                    data-area="${u.area_sqm || ''}"
                    data-price="${u.asking_price != null ? u.asking_price : ''}"
                    data-rent="${u.rent_price != null ? u.rent_price : ''}"
                    data-opex="${u.annual_operating_expenses != null ? u.annual_operating_expenses : ''}"
                    data-vac-rate="${u.annual_vacancy_rate != null ? u.annual_vacancy_rate : ''}"
                    data-notes="${(u.investment_notes || '').replace(/"/g, '&quot;')}"
                    ${isChecked ? 'checked' : ''}
                    onchange="onInvestUnitSelectionChange()"
                    style="margin-top:3px; transform:scale(1.15); cursor:pointer;">
                <div style="flex:1; min-width:0;">
                    <div style="display:flex; justify-content:space-between; align-items:center;">
                        <strong style="color:#0369a1; font-size:0.9em; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">${u.unit_number || u.unit_id}</strong>
                        <span style="font-size:0.68em; background:#f1f5f9; color:#475569; padding:1px 5px; border-radius:4px; font-weight:700;">${purposeBadge}</span>
                    </div>
                    <div style="font-size:0.75em; color:#64748b; margin-top:1px;">${propTypeName} ${u.area_sqm ? `• ${u.area_sqm} م²` : ''}</div>
                    <div style="display:flex; justify-content:space-between; align-items:center; margin-top:4px; font-size:0.78em;">
                        <span style="font-weight:700; color:#0f172a;">${priceFmt}</span>
                        <span style="color:#16a34a; font-weight:600;">${rentFmt}</span>
                    </div>
                </div>
            </label>
        `;
    }).join('');

    onInvestUnitSelectionChange();
}

/**
 * onInvestUnitSelectionChange: تحديث مصفوفة المقارنة الاستثمارية عند اختيار أو استبعاد وحدة من المرشحات.
 */
function onInvestUnitSelectionChange() {
    const isAr = currentLang === 'ar';
    const allCheckboxes = Array.from(document.querySelectorAll('input[name="invest_compare_unit_select"]'));
    const checkedBoxes = allCheckboxes.filter(c => c.checked);
    const count = checkedBoxes.length;

    if (count > 3) {
        alert(isAr ? 'الحد الأقصى للمقارنة الاستثمارية هو 3 وحدات عقارية فقط.' : 'Maximum 3 units can be compared simultaneously.');
        const lastChecked = checkedBoxes[checkedBoxes.length - 1];
        if (lastChecked) lastChecked.checked = false;
        onInvestUnitSelectionChange();
        return;
    }

    // Update card styling
    allCheckboxes.forEach(chk => {
        const card = document.getElementById(`invest-card-${chk.value}`);
        if (card) {
            card.style.borderColor = chk.checked ? '#0284c7' : '#cbd5e1';
            card.style.background = chk.checked ? '#f0f9ff' : '#ffffff';
        }
    });

    // Update count & hint
    const countEl = document.getElementById('invest-selected-count');
    const hintEl = document.getElementById('invest-selection-hint');
    const matrixContainer = document.getElementById('invest-compare-matrix-container');

    if (countEl) countEl.textContent = count;
    if (count === 0) {
        if (hintEl) {
            hintEl.textContent = isAr ? 'يرجى اختيار وحدة عقارية واحدة على الأقل' : 'Please select at least 1 unit';
            hintEl.style.color = '#d97706';
        }
        if (matrixContainer) matrixContainer.style.display = 'none';
    } else if (count === 1) {
        if (hintEl) {
            hintEl.textContent = isAr ? '✓ تم اختيار وحدة واحدة (دراسة جدوى استثمارية شاملة للأصل)' : '✓ 1 unit selected (Comprehensive Asset Feasibility)';
            hintEl.style.color = '#16a34a';
        }
        if (matrixContainer) matrixContainer.style.display = 'block';
        renderInvestCompareMatrix();
    } else {
        if (hintEl) {
            hintEl.textContent = isAr ? `✓ تم اختيار ${count} وحدات (مصفوفة مفاضلة ومقارنة مالية معيارية)` : `✓ ${count} units selected (Comparative Benchmark Matrix)`;
            hintEl.style.color = '#16a34a';
        }
        if (matrixContainer) matrixContainer.style.display = 'block';
        renderInvestCompareMatrix();
    }
}

/**
 * renderInvestCompareMatrix: رسم بطاقات وجدول المقارنة التفصيلية للعوائد الاستثمارية والتمويل ومصاريف الاستحواذ (RETT + السعي).
 */
function renderInvestCompareMatrix() {
    const isAr = currentLang === 'ar';
    const container = document.getElementById('invest-compare-matrix-columns');
    if (!container) return;

    const checkedBoxes = Array.from(document.querySelectorAll('input[name="invest_compare_unit_select"]:checked'));
    if (checkedBoxes.length < 1) {
        container.innerHTML = '';
        return;
    }

    // Remember previous input values so user edits aren't wiped when toggling
    const prevValues = {};
    checkedBoxes.forEach(chk => {
        const uid = chk.value;
        prevValues[uid] = {
            price: document.getElementById(`comp-inv-price-${uid}`)?.value,
            rent: document.getElementById(`comp-inv-rent-${uid}`)?.value,
            vac: document.getElementById(`comp-inv-vac-${uid}`)?.value,
            vacRate: document.getElementById(`comp-inv-vac-rate-${uid}`)?.value,
            opex: document.getElementById(`comp-inv-opex-${uid}`)?.value,
            opexRate: document.getElementById(`comp-inv-opex-rate-${uid}`)?.value,
            occStatus: document.getElementById(`comp-inv-occ-status-${uid}`)?.value,
            acq: document.getElementById(`comp-inv-acq-${uid}`)?.value,
            acqRate: document.getElementById(`comp-inv-acq-rate-${uid}`)?.value,
            cash: document.getElementById(`comp-inv-cash-${uid}`)?.value,
            notes: document.getElementById(`comp-inv-notes-${uid}`)?.value,
            isPrimary: document.getElementById(`comp-inv-prim-${uid}`)?.checked
        };
    });

    // Determine which unit should be marked primary (recommended)
    let currentPrimaryId = checkedBoxes.length === 1 ? checkedBoxes[0].value : (checkedBoxes.find(c => prevValues[c.value]?.isPrimary)?.value || checkedBoxes[0].value);

    container.innerHTML = checkedBoxes.map((chk, idx) => {
        const uid = chk.value;
        const unum = chk.getAttribute('data-unit-number') || uid;
        const ptype = chk.getAttribute('data-prop-type') || '';
        const basePriceStr = chk.getAttribute('data-price');
        const baseRentStr = chk.getAttribute('data-rent');
        const baseOpexStr = chk.getAttribute('data-opex');
        const baseVacRateStr = chk.getAttribute('data-vac-rate');
        const baseNotes = chk.getAttribute('data-notes') || '';

        const basePrice = (basePriceStr && parseFloat(basePriceStr) > 0) ? parseFloat(basePriceStr) : null;
        const baseRent = (baseRentStr && parseFloat(baseRentStr) > 0) ? parseFloat(baseRentStr) : null;
        const baseOpex = (baseOpexStr && parseFloat(baseOpexStr) > 0) ? parseFloat(baseOpexStr) : null;
        const baseVacRate = (baseVacRateStr && baseVacRateStr !== '') ? parseFloat(baseVacRateStr) : null;

        // Real values without made-up defaults
        const initPrice = (prevValues[uid]?.price !== undefined && prevValues[uid]?.price !== '') ? prevValues[uid].price : (basePrice !== null ? basePrice : '');
        const initRent = (prevValues[uid]?.rent !== undefined && prevValues[uid]?.rent !== '') ? prevValues[uid].rent : (baseRent !== null ? baseRent : '');

        let initVacRate = '';
        let initVac = '';
        if (prevValues[uid]?.vacRate !== undefined && prevValues[uid]?.vacRate !== '') {
            initVacRate = prevValues[uid].vacRate;
            initVac = prevValues[uid]?.vac !== undefined ? prevValues[uid].vac : (initRent ? Math.round(parseFloat(initRent) * (parseFloat(initVacRate) / 100)) : '');
        } else if (prevValues[uid]?.vac !== undefined && prevValues[uid]?.vac !== '') {
            initVac = prevValues[uid].vac;
            initVacRate = (initRent && parseFloat(initRent) > 0) ? parseFloat(((parseFloat(initVac) / parseFloat(initRent)) * 100).toFixed(1)) : '';
        } else if (baseVacRate !== null) {
            initVacRate = baseVacRate;
            initVac = (initRent && parseFloat(initRent) > 0) ? Math.round(parseFloat(initRent) * (baseVacRate / 100)) : (baseVacRate === 0 ? '0' : '');
        }

        let initOpex = '';
        let initOpexRate = '';
        if (prevValues[uid]?.opexRate !== undefined && prevValues[uid]?.opexRate !== '') {
            initOpexRate = prevValues[uid].opexRate;
            initOpex = prevValues[uid]?.opex !== undefined ? prevValues[uid].opex : (initRent ? Math.round(parseFloat(initRent) * (parseFloat(initOpexRate) / 100)) : '');
        } else if (prevValues[uid]?.opex !== undefined && prevValues[uid]?.opex !== '') {
            initOpex = prevValues[uid].opex;
            initOpexRate = (initRent && parseFloat(initRent) > 0) ? parseFloat(((parseFloat(initOpex) / parseFloat(initRent)) * 100).toFixed(1)) : '';
        } else if (baseOpex !== null) {
            initOpex = baseOpex;
            initOpexRate = (initRent && parseFloat(initRent) > 0) ? parseFloat(((baseOpex / parseFloat(initRent)) * 100).toFixed(1)) : '';
        }

        let initAcqRate = '';
        let initAcq = '';
        if (prevValues[uid]?.acqRate !== undefined && prevValues[uid]?.acqRate !== '') {
            initAcqRate = prevValues[uid].acqRate;
            initAcq = prevValues[uid]?.acq !== undefined ? prevValues[uid].acq : (initPrice ? Math.round(parseFloat(initPrice) * (parseFloat(initAcqRate) / 100)) : '');
        } else if (prevValues[uid]?.acq !== undefined && prevValues[uid]?.acq !== '') {
            initAcq = prevValues[uid].acq;
            initAcqRate = (initPrice && parseFloat(initPrice) > 0) ? parseFloat(((parseFloat(initAcq) / parseFloat(initPrice)) * 100).toFixed(2)) : '';
        }

        const initOccStatus = prevValues[uid]?.occStatus || (initVacRate === '100' || initVacRate === 100 ? 'NEW_VACANT' : (initVacRate === '0' || initVacRate === 0 ? 'STABILIZED' : 'CUSTOM'));
        const initCash = (prevValues[uid]?.cash !== undefined && prevValues[uid]?.cash !== '') ? prevValues[uid].cash : (initPrice !== '' ? (parseFloat(initPrice) + (parseFloat(initAcq) || 0)) : '');
        const initNotes = (prevValues[uid]?.notes !== undefined && prevValues[uid]?.notes !== '') ? prevValues[uid].notes : baseNotes;
        const isPrim = (uid === currentPrimaryId || checkedBoxes.length === 1);

        const hasDbPrice = (basePrice !== null);
        const hasDbRent = (baseRent !== null);

        return `
            <div id="matrix-col-${uid}" style="background:#fff; border:${isPrim ? '2px solid #0284c7' : '1px solid #cbd5e1'}; border-radius:8px; padding:12px; display:flex; flex-direction:column; gap:8px; position:relative; box-shadow:${isPrim ? '0 2px 8px rgba(2,132,199,0.15)' : 'none'};">
                <!-- Header with Primary Selector -->
                <div style="background:${isPrim ? '#e0f2fe' : '#f8fafc'}; border:1px solid ${isPrim ? '#bae6fd' : '#e2e8f0'}; border-radius:6px; padding:8px; text-align:center;">
                    <label style="cursor:pointer; display:flex; align-items:center; justify-content:center; gap:6px; font-weight:700; font-size:0.82em; color:${isPrim ? '#0369a1' : '#475569'};">
                        <input type="radio" name="invest_primary_radio" id="comp-inv-prim-${uid}" value="${uid}" ${isPrim ? 'checked' : ''} onchange="onInvestPrimaryRadioChange('${uid}')">
                        <span>${isAr ? (checkedBoxes.length === 1 ? '⭐ الأصل المعتمد للاستحواذ' : '⭐ الخيار الموصى به') : (checkedBoxes.length === 1 ? '⭐ Approved Target Asset' : '⭐ Recommended')}</span>
                    </label>
                    <div style="font-weight:800; font-size:1.05em; color:#0f172a; margin-top:4px;">${unum}</div>
                    <div style="font-size:0.75em; color:#64748b;">${ptype}</div>
                    <div style="margin-top:4px;">
                        ${hasDbPrice && hasDbRent
                            ? `<span style="font-size:0.7em; background:#dcfce7; color:#166534; padding:2px 6px; border-radius:4px; font-weight:700;">✓ أسعار مسجلة في المخزون</span>`
                            : `<span style="font-size:0.7em; background:#fef3c7; color:#b45309; padding:2px 6px; border-radius:4px; font-weight:700;">✍️ إدراج بيانات الأصل المالية</span>`
                        }
                    </div>
                </div>

                <!-- Explicit Financial Inputs Mechanism -->
                <div style="display:flex; flex-direction:column; gap:7px; font-size:0.8em;">
                    <div>
                        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:2px;">
                            <label style="font-weight:700; color:#0369a1;">سعر الاستحواذ المقترح (SAR) *</label>
                            ${hasDbPrice ? `<span style="font-size:0.72em; color:#16a34a;">المخزون: ${Number(basePrice).toLocaleString()} SAR</span>` : ''}
                        </div>
                        <input type="number" id="comp-inv-price-${uid}" value="${initPrice}" placeholder="أدخل سعر الاستحواذ بالريال..." class="search-input" style="width:100%; font-weight:700; padding:4px 8px; font-size:0.9em;" oninput="onInvestPriceChange('${uid}')">
                    </div>

                    <div>
                        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:2px;">
                            <label style="font-weight:700; color:#0369a1;">إجمالي الإيجار السنوي المتوقع (SAR)</label>
                            ${hasDbRent ? `<span style="font-size:0.72em; color:#16a34a;">المسجل: ${Number(baseRent).toLocaleString()} SAR</span>` : ''}
                        </div>
                        <input type="number" id="comp-inv-rent-${uid}" value="${initRent}" placeholder="الإيجار السنوي التعاقدي أو المتوقع عند التشغيل..." class="search-input" style="width:100%; font-weight:700; padding:4px 8px; font-size:0.9em;" oninput="onInvestRentChange('${uid}')">
                    </div>

                    <!-- Occupancy Nature Helper Selector -->
                    <div>
                        <label style="font-weight:600; color:#475569; font-size:0.82em;">حالة إشغال الأصل (نوع الاستثمار):</label>
                        <select id="comp-inv-occ-status-${uid}" class="search-input" style="width:100%; padding:3px 6px; font-size:0.82em; font-weight:600;" onchange="onInvestOccupancyStatusChange('${uid}')">
                            <option value="CUSTOM" ${initOccStatus === 'CUSTOM' ? 'selected' : ''}>⚙️ تخصيص يدوي حر بالكامل</option>
                            <option value="NEW_VACANT" ${initOccStatus === 'NEW_VACANT' ? 'selected' : ''}>🏗️ مبنى جديد بالكامل (شغور 100% قيد التسكين)</option>
                            <option value="STABILIZED" ${initOccStatus === 'STABILIZED' ? 'selected' : ''}>🏢 مؤجر ومستقر بالكامل (شغور 0%)</option>
                            <option value="PARTIAL_VACANT" ${initOccStatus === 'PARTIAL_VACANT' ? 'selected' : ''}>🏬 تأجير جزئي (شغور 10%)</option>
                            <option value="NNN_LEASE" ${initOccStatus === 'NNN_LEASE' ? 'selected' : ''}>📜 عقد ثلاثي الصافي NNN (تشغيل 0%)</option>
                        </select>
                    </div>

                    <!-- Vacancy: Free Dual Input (% and SAR) -->
                    <div style="background:#f8fafc; border:1px solid #e2e8f0; border-radius:6px; padding:6px 8px;">
                        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:4px;">
                            <label style="font-weight:700; color:#0369a1; font-size:0.82em;">مخصص الشغور السنوي (Vacancy):</label>
                            <span style="font-size:0.7em; color:#64748b;">(متاح حر 0% إلى 100%)</span>
                        </div>
                        <div style="display:grid; grid-template-columns: 1fr 1.2fr; gap:6px;">
                            <div>
                                <div style="font-size:0.75em; color:#475569; margin-bottom:2px;">النسبة المئوية (%)</div>
                                <div style="display:flex; align-items:center; gap:2px;">
                                    <input type="number" id="comp-inv-vac-rate-${uid}" value="${initVacRate}" min="0" max="100" step="0.5" placeholder="0" class="search-input" style="width:100%; padding:3px 6px; font-size:0.85em; font-weight:700; text-align:center;" oninput="onInvestVacRateChange('${uid}')">
                                    <span style="font-weight:700; color:#64748b; font-size:0.8em;">%</span>
                                </div>
                            </div>
                            <div>
                                <div style="font-size:0.75em; color:#475569; margin-bottom:2px;">المبلغ السنوي (SAR)</div>
                                <input type="number" id="comp-inv-vac-${uid}" value="${initVac}" min="0" placeholder="0 SAR" class="search-input" style="width:100%; padding:3px 6px; font-size:0.85em; font-weight:700;" oninput="onInvestVacAmtChange('${uid}')">
                            </div>
                        </div>
                    </div>

                    <!-- Operating Expenses (OPEX): Free Dual Input (% and SAR) -->
                    <div style="background:#f8fafc; border:1px solid #e2e8f0; border-radius:6px; padding:6px 8px;">
                        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:4px;">
                            <label style="font-weight:700; color:#0369a1; font-size:0.82em;">مصاريف التشغيل والإدارة (OPEX):</label>
                            <span style="font-size:0.7em; color:#64748b;">(مبلغ حر أو نسبة)</span>
                        </div>
                        <div style="display:grid; grid-template-columns: 1fr 1.2fr; gap:6px;">
                            <div>
                                <div style="font-size:0.75em; color:#475569; margin-bottom:2px;">النسبة المئوية (%)</div>
                                <div style="display:flex; align-items:center; gap:2px;">
                                    <input type="number" id="comp-inv-opex-rate-${uid}" value="${initOpexRate}" min="0" step="0.5" placeholder="0" class="search-input" style="width:100%; padding:3px 6px; font-size:0.85em; font-weight:700; text-align:center;" oninput="onInvestOpexRateChange('${uid}')">
                                    <span style="font-weight:700; color:#64748b; font-size:0.8em;">%</span>
                                </div>
                            </div>
                            <div>
                                <div style="font-size:0.75em; color:#475569; margin-bottom:2px;">المبلغ السنوي (SAR)</div>
                                <input type="number" id="comp-inv-opex-${uid}" value="${initOpex}" min="0" placeholder="0 SAR" class="search-input" style="width:100%; padding:3px 6px; font-size:0.85em; font-weight:700;" oninput="onInvestOpexAmtChange('${uid}')">
                            </div>
                        </div>
                    </div>

                    <!-- Closing Costs (Acquisition Fees): Free Dual Input (% and SAR) -->
                    <div style="background:#f8fafc; border:1px solid #e2e8f0; border-radius:6px; padding:6px 8px;">
                        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:4px;">
                            <label style="font-weight:700; color:#0369a1; font-size:0.82em;">تكاليف ورسوم الاستحواذ (Closing Costs):</label>
                            <span style="font-size:0.7em; color:#64748b;">(ضريبة، سعي، فحص)</span>
                        </div>
                        <div style="display:grid; grid-template-columns: 1fr 1.2fr; gap:6px;">
                            <div>
                                <div style="font-size:0.75em; color:#475569; margin-bottom:2px;">النسبة المئوية (%)</div>
                                <div style="display:flex; align-items:center; gap:2px;">
                                    <input type="number" id="comp-inv-acq-rate-${uid}" value="${initAcqRate}" min="0" step="0.25" placeholder="0" class="search-input" style="width:100%; padding:3px 6px; font-size:0.85em; font-weight:700; text-align:center;" oninput="onInvestAcqRateChange('${uid}')">
                                    <span style="font-weight:700; color:#64748b; font-size:0.8em;">%</span>
                                </div>
                            </div>
                            <div>
                                <div style="font-size:0.75em; color:#475569; margin-bottom:2px;">المبلغ الإجمالي (SAR)</div>
                                <input type="number" id="comp-inv-acq-${uid}" value="${initAcq}" min="0" placeholder="0 SAR" class="search-input" style="width:100%; padding:3px 6px; font-size:0.85em; font-weight:700;" oninput="onInvestAcqAmtChange('${uid}')">
                            </div>
                        </div>
                        <!-- Quick preset & reset buttons -->
                        <div style="display:flex; flex-wrap:wrap; gap:3px; margin-top:5px; align-items:center;">
                            <button type="button" class="btn btn-xs" style="padding:1px 5px; font-size:0.68em; background:#f1f5f9; border:1px solid #cbd5e1;" onclick="applyAcqPreset('${uid}', 0)" title="معفى من الضريبة أو الرسوم على البائع">0% إعفاء</button>
                            <button type="button" class="btn btn-xs" style="padding:1px 5px; font-size:0.68em; background:#f1f5f9; border:1px solid #cbd5e1;" onclick="applyAcqPreset('${uid}', 2.5)" title="سعي الوساطة العقارية فقط">2.5% سعي</button>
                            <button type="button" class="btn btn-xs" style="padding:1px 5px; font-size:0.68em; background:#f1f5f9; border:1px solid #cbd5e1;" onclick="applyAcqPreset('${uid}', 5.0)" title="ضريبة التصرفات العقارية RETT">5% ضريبة</button>
                            <button type="button" class="btn btn-xs" style="padding:1px 5px; font-size:0.68em; background:#eff6ff; color:#0369a1; border:1px solid #93c5fd; font-weight:700;" onclick="applyAcqPreset('${uid}', 7.5)" title="ضريبة التصرفات 5% + السعي 2.5%">⚖️ 7.5% شامل</button>
                            <button type="button" class="btn btn-xs" style="padding:1px 5px; font-size:0.68em; background:#fef2f2; color:#dc2626; border:1px solid #fecaca; margin-right:auto;" onclick="resetAcqFees('${uid}')" title="إلغاء وتصفير الرسوم وتعديل النقد">✕ تصفير/إلغاء</button>
                        </div>
                    </div>

                    <!-- Equity Cash Invested -->
                    <div style="background:#f8fafc; border:1px solid #e2e8f0; border-radius:6px; padding:6px 8px;">
                        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:4px;">
                            <label style="font-weight:700; color:#0369a1; font-size:0.82em;">رأس المال المستثمر نقداً (Equity SAR):</label>
                            <button type="button" class="btn btn-xs" style="padding:1px 5px; font-size:0.68em; background:#ecfdf5; color:#15803d; border:1px solid #86efac; font-weight:700;" onclick="syncCashToFullBasis('${uid}')" title="إعادة ضبط النقد ليساوي السعر + الرسوم (شراء كاش 100%)">💵 كاش كامل 100%</button>
                        </div>
                        <div style="display:flex; gap:6px; align-items:center;">
                            <input type="number" id="comp-inv-cash-${uid}" value="${initCash}" min="0" placeholder="المبلغ النقدي المدفوع من المستثمر..." class="search-input" style="flex:1; padding:4px 8px; font-size:0.88em; font-weight:700;" oninput="onInvestCashChange('${uid}')">
                        </div>
                        <div style="display:flex; justify-content:space-between; align-items:center; margin-top:4px;">
                            <span id="comp-inv-equity-hint-${uid}" style="font-size:0.7em; color:#64748b;">(أساس حساب العائد على النقد CoC)</span>
                            <div style="display:flex; gap:3px;">
                                <button type="button" class="btn btn-xs" style="padding:1px 4px; font-size:0.65em; background:#f8fafc; border:1px solid #cbd5e1;" onclick="applyLeverageRatio('${uid}', 0.30)" title="دفعة أولى 30% تمويل بنكي + الرسوم">تمويل 30%</button>
                                <button type="button" class="btn btn-xs" style="padding:1px 4px; font-size:0.65em; background:#f8fafc; border:1px solid #cbd5e1;" onclick="applyLeverageRatio('${uid}', 0.20)" title="دفعة أولى 20% تمويل بنكي + الرسوم">تمويل 20%</button>
                            </div>
                        </div>
                    </div>

                    <div>
                        <label style="font-weight:600; color:#64748b; font-size:0.82em;">مرجع ومصدر البيانات المالية للأصل</label>
                        <input type="text" id="comp-inv-notes-${uid}" value="${initNotes}" placeholder="مثال: عقد إيجار TEN-XXX، أو كشف حساب المالك..." class="search-input" style="width:100%; padding:3px 6px; font-size:0.75em;">
                    </div>

                    <div>
                        <button type="button" class="btn btn-xs" style="background:#f0fdf4; color:#166534; border:1px solid #86efac; border-radius:4px; font-weight:700; width:100%; padding:4px 6px;" onclick="syncInvestDataToUnit('${uid}')">💾 حفظ البيانات في سجل الوحدة بالمخزون</button>
                    </div>
                </div>

                <!-- Live Calculated Yield Metrics Box -->
                <div style="background:#eff6ff; border:1px solid #bfdbfe; border-radius:6px; padding:8px; margin-top:2px;">
                    <div style="font-size:0.75em; font-weight:700; color:#1e40af; margin-bottom:4px; text-align:center;">⚡ مؤشرات العائد المحسوبة لحظياً:</div>
                    <div id="comp-inv-status-${uid}" style="display:none; color:#b45309; background:#fffbeb; padding:4px; border-radius:4px; font-size:0.73em; font-weight:700; text-align:center; margin-bottom:4px;">
                        ⚠️ يرجى إدخال سعر الاستحواذ المقترح لحساب المؤشرات
                    </div>
                    <div style="display:grid; grid-template-columns: 1fr 1fr; gap:4px; text-align:center; font-size:0.78em;">
                        <div style="background:#fff; padding:4px; border-radius:4px; border:1px solid #dbeafe;">
                            <div style="color:#64748b; font-size:0.88em;">صافي الدخل (NOI)</div>
                            <div id="comp-inv-noi-${uid}" style="font-weight:700; color:#1e40af;">--</div>
                        </div>
                        <div style="background:#fff; padding:4px; border-radius:4px; border:1px solid #dbeafe;">
                            <div style="color:#64748b; font-size:0.88em;">العائد الصافي (Cap Rate)</div>
                            <div id="comp-inv-cap-${uid}" style="font-weight:700; color:#16a34a;">--</div>
                        </div>
                        <div style="background:#fff; padding:4px; border-radius:4px; border:1px solid #dbeafe;">
                            <div style="color:#64748b; font-size:0.88em;">العائد الإجمالي (Yield)</div>
                            <div id="comp-inv-gross-${uid}" style="font-weight:700; color:#0369a1;">--</div>
                        </div>
                        <div style="background:#fff; padding:4px; border-radius:4px; border:1px solid #dbeafe;">
                            <div style="color:#64748b; font-size:0.88em;">العائد على النقد (CoC)</div>
                            <div id="comp-inv-coc-${uid}" style="font-weight:700; color:#7c3aed;">--</div>
                        </div>
                    </div>
                    <div style="text-align:center; font-size:0.72em; color:#475569; margin-top:4px;">
                        فترة الاسترداد: <strong id="comp-inv-payback-${uid}" style="color:#0f172a;">--</strong>
                    </div>

                    <!-- Pro-Forma Stabilized Cap Rate Box (Shown when Vacancy is high e.g. New Building) -->
                    <div id="comp-inv-stabilized-box-${uid}" style="display:none; background:#fefce8; border:1px solid #fde047; border-radius:5px; padding:6px; margin-top:6px; text-align:center;">
                        <div style="font-size:0.74em; font-weight:800; color:#854d0e;">⭐ العائد المستهدف بعد التسكين والتشغيل الكامل (Stabilized Pro-Forma):</div>
                        <div style="display:flex; justify-content:space-around; align-items:center; margin-top:3px;">
                            <div>
                                <span style="font-size:0.7em; color:#713f12;">صافي الدخل المستهدف: </span>
                                <strong id="comp-inv-stab-noi-${uid}" style="color:#166534; font-size:0.85em;">--</strong>
                            </div>
                            <div>
                                <span style="font-size:0.7em; color:#713f12;">معدل الرسملة المستهدف: </span>
                                <strong id="comp-inv-stab-cap-${uid}" style="color:#0284c7; font-size:0.88em; font-weight:800;">--</strong>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        `;
    }).join('');

    // Calculate live metrics for all columns
    checkedBoxes.forEach(chk => {
        calculateInvestUnitCardMetrics(chk.value);
    });
}

/**
 * onInvestPrimaryRadioChange: تعيين الوحدة الاستثمارية الأساسية المختارة وتحديث حقول التسعير المعتمدة.
 */
function onInvestPrimaryRadioChange(selectedUid) {
    const checkedBoxes = Array.from(document.querySelectorAll('input[name="invest_compare_unit_select"]:checked'));
    checkedBoxes.forEach(chk => {
        const uid = chk.value;
        const col = document.getElementById(`matrix-col-${uid}`);
        const isSelected = (uid === selectedUid);
        if (col) {
            col.style.border = isSelected ? '2px solid #0284c7' : '1px solid #cbd5e1';
            col.style.boxShadow = isSelected ? '0 2px 8px rgba(2,132,199,0.15)' : 'none';
            const header = col.querySelector('div:first-child');
            if (header) {
                header.style.background = isSelected ? '#e0f2fe' : '#f8fafc';
                header.style.borderColor = isSelected ? '#bae6fd' : '#e2e8f0';
            }
        }
    });
}

/**
 * onInvestPriceChange: تحديث حسابات رسوم الاستحواذ والعوائد عند تعديل سعر شراء الأصل الاستثماري.
 */
function onInvestPriceChange(uid) {
    const price = parseFloat(document.getElementById(`comp-inv-price-${uid}`)?.value || '0');
    const acqRateInput = document.getElementById(`comp-inv-acq-rate-${uid}`);
    const acqInput = document.getElementById(`comp-inv-acq-${uid}`);
    const cashInput = document.getElementById(`comp-inv-cash-${uid}`);

    if (acqRateInput && acqRateInput.value !== '' && price > 0) {
        const rate = parseFloat(acqRateInput.value);
        if (!isNaN(rate) && acqInput) {
            acqInput.value = Math.round(price * (rate / 100));
        }
    }

    const acqVal = parseFloat(acqInput?.value || '0');
    if (cashInput) {
        cashInput.value = price > 0 ? (price + acqVal) : '';
    }
    updateInvestEquityHint(uid);
    calculateInvestUnitCardMetrics(uid);
}

/**
 * onInvestRentChange: إعادة احتساب الإيراد الإجمالي والشواغر وصافي الدخل عند تعديل الإيجار السنوي المتوقع.
 */
function onInvestRentChange(uid) {
    const rent = parseFloat(document.getElementById(`comp-inv-rent-${uid}`)?.value || '0');
    const vacRateInput = document.getElementById(`comp-inv-vac-rate-${uid}`);
    const vacAmtInput = document.getElementById(`comp-inv-vac-${uid}`);
    const opexRateInput = document.getElementById(`comp-inv-opex-rate-${uid}`);
    const opexAmtInput = document.getElementById(`comp-inv-opex-${uid}`);

    if (vacRateInput && vacRateInput.value !== '' && rent > 0) {
        const vr = parseFloat(vacRateInput.value);
        if (!isNaN(vr) && vacAmtInput) {
            vacAmtInput.value = Math.round(rent * (vr / 100));
        }
    } else if (vacAmtInput && vacAmtInput.value !== '' && rent > 0) {
        const va = parseFloat(vacAmtInput.value);
        if (!isNaN(va) && vacRateInput) {
            vacRateInput.value = parseFloat(((va / rent) * 100).toFixed(1));
        }
    }

    if (opexRateInput && opexRateInput.value !== '' && rent > 0) {
        const or_ = parseFloat(opexRateInput.value);
        if (!isNaN(or_) && opexAmtInput) {
            opexAmtInput.value = Math.round(rent * (or_ / 100));
        }
    } else if (opexAmtInput && opexAmtInput.value !== '' && rent > 0) {
        const oa = parseFloat(opexAmtInput.value);
        if (!isNaN(oa) && opexRateInput) {
            opexRateInput.value = parseFloat(((oa / rent) * 100).toFixed(1));
        }
    }

    calculateInvestUnitCardMetrics(uid);
}

/**
 * onInvestVacRateChange: حساب مبلغ الشواغر السنوي بناءً على النسبة المئوية المدخلة.
 */
function onInvestVacRateChange(uid) {
    const rent = parseFloat(document.getElementById(`comp-inv-rent-${uid}`)?.value || '0');
    const rateInput = document.getElementById(`comp-inv-vac-rate-${uid}`);
    const amtInput = document.getElementById(`comp-inv-vac-${uid}`);
    let rate = parseFloat(rateInput?.value || '0');
    if (isNaN(rate)) rate = 0;
    if (rate < 0) rate = 0;
    if (rate > 100) rate = 100;
    if (rateInput && rateInput.value !== '' && !isNaN(rate)) rateInput.value = rate;

    if (amtInput && rent > 0) {
        amtInput.value = Math.round(rent * (rate / 100));
    }
    calculateInvestUnitCardMetrics(uid);
}

/**
 * onInvestVacAmtChange: حساب النسبة المئوية للشواغر بناءً على المبلغ السنوي المدخل.
 */
function onInvestVacAmtChange(uid) {
    const rent = parseFloat(document.getElementById(`comp-inv-rent-${uid}`)?.value || '0');
    const amt = parseFloat(document.getElementById(`comp-inv-vac-${uid}`)?.value || '0');
    const rateInput = document.getElementById(`comp-inv-vac-rate-${uid}`);
    if (rateInput && rent > 0) {
        const rate = (amt / rent) * 100;
        rateInput.value = parseFloat(rate.toFixed(1));
    }
    calculateInvestUnitCardMetrics(uid);
}

/**
 * onInvestOpexRateChange: حساب المصاريف التشغيلية (OPEX) بناءً على نسبتها من الدخل الإجمالي.
 */
function onInvestOpexRateChange(uid) {
    const rent = parseFloat(document.getElementById(`comp-inv-rent-${uid}`)?.value || '0');
    const rateInput = document.getElementById(`comp-inv-opex-rate-${uid}`);
    const amtInput = document.getElementById(`comp-inv-opex-${uid}`);
    let rate = parseFloat(rateInput?.value || '0');
    if (isNaN(rate)) rate = 0;
    if (rate < 0) rate = 0;
    if (rateInput && rateInput.value !== '' && !isNaN(rate)) rateInput.value = rate;

    if (amtInput && rent > 0) {
        amtInput.value = Math.round(rent * (rate / 100));
    }
    calculateInvestUnitCardMetrics(uid);
}

/**
 * onInvestOpexAmtChange: حساب نسبة المصاريف التشغيلية بناءً على مبلغها السنوي.
 */
function onInvestOpexAmtChange(uid) {
    const rent = parseFloat(document.getElementById(`comp-inv-rent-${uid}`)?.value || '0');
    const amt = parseFloat(document.getElementById(`comp-inv-opex-${uid}`)?.value || '0');
    const rateInput = document.getElementById(`comp-inv-opex-rate-${uid}`);
    if (rateInput && rent > 0) {
        const rate = (amt / rent) * 100;
        rateInput.value = parseFloat(rate.toFixed(1));
    }
    calculateInvestUnitCardMetrics(uid);
}

/**
 * onInvestOccupancyStatusChange: ضبط افتراضات الشواغر والتشغيل تلقائياً حسب حالة إشغال العقار (مؤجر بالكامل / جزئي / شاغر).
 */
function onInvestOccupancyStatusChange(uid) {
    const status = document.getElementById(`comp-inv-occ-status-${uid}`)?.value;
    const rent = parseFloat(document.getElementById(`comp-inv-rent-${uid}`)?.value || '0');
    const vacRateInput = document.getElementById(`comp-inv-vac-rate-${uid}`);
    const vacAmtInput = document.getElementById(`comp-inv-vac-${uid}`);
    const opexRateInput = document.getElementById(`comp-inv-opex-rate-${uid}`);
    const opexAmtInput = document.getElementById(`comp-inv-opex-${uid}`);

    if (status === 'NEW_VACANT') {
        if (vacRateInput) vacRateInput.value = '100';
        if (vacAmtInput) vacAmtInput.value = rent > 0 ? rent : '0';
    } else if (status === 'STABILIZED') {
        if (vacRateInput) vacRateInput.value = '0';
        if (vacAmtInput) vacAmtInput.value = '0';
    } else if (status === 'PARTIAL_VACANT') {
        if (vacRateInput) vacRateInput.value = '10';
        if (vacAmtInput) vacAmtInput.value = rent > 0 ? Math.round(rent * 0.10) : '0';
    } else if (status === 'NNN_LEASE') {
        if (opexRateInput) opexRateInput.value = '0';
        if (opexAmtInput) opexAmtInput.value = '0';
    }
    calculateInvestUnitCardMetrics(uid);
}

/**
 * onInvestAcqRateChange: احتساب مبلغ تكاليف الاستحواذ والرسوم بناءً على النسبة المئوية.
 */
function onInvestAcqRateChange(uid) {
    const price = parseFloat(document.getElementById(`comp-inv-price-${uid}`)?.value || '0');
    const rateInput = document.getElementById(`comp-inv-acq-rate-${uid}`);
    const amtInput = document.getElementById(`comp-inv-acq-${uid}`);
    const cashInput = document.getElementById(`comp-inv-cash-${uid}`);
    let rate = parseFloat(rateInput?.value || '0');
    if (isNaN(rate)) rate = 0;
    if (rate < 0) rate = 0;

    const newAcq = price > 0 ? Math.round(price * (rate / 100)) : 0;
    if (amtInput) amtInput.value = newAcq > 0 ? newAcq : (rate === 0 ? '0' : '');

    if (cashInput && price > 0) {
        cashInput.value = price + newAcq;
    }
    updateInvestEquityHint(uid);
    calculateInvestUnitCardMetrics(uid);
}

/**
 * onInvestAcqAmtChange: احتساب نسبة تكاليف الاستحواذ بناءً على المبلغ المقطوع.
 */
function onInvestAcqAmtChange(uid) {
    const price = parseFloat(document.getElementById(`comp-inv-price-${uid}`)?.value || '0');
    const amtInput = document.getElementById(`comp-inv-acq-${uid}`);
    const rateInput = document.getElementById(`comp-inv-acq-rate-${uid}`);
    const cashInput = document.getElementById(`comp-inv-cash-${uid}`);
    const amt = parseFloat(amtInput?.value || '0');

    if (rateInput && price > 0) {
        rateInput.value = amt > 0 ? parseFloat(((amt / price) * 100).toFixed(2)) : (amt === 0 ? '0' : '');
    }

    if (cashInput && price > 0) {
        cashInput.value = price + (amt > 0 ? amt : 0);
    }
    updateInvestEquityHint(uid);
    calculateInvestUnitCardMetrics(uid);
}

/**
 * applyAcqPreset: تطبيق قوالب جاهزة لرسوم الاستحواذ والوساطة والضرائب بضغطة واحدة.
 */
function applyAcqPreset(uid, rate) {
    const price = parseFloat(document.getElementById(`comp-inv-price-${uid}`)?.value || '0');
    if (price <= 0) {
        alert(currentLang === 'ar' ? 'يرجى إدخال سعر الاستحواذ أولاً لحساب الرسوم.' : 'Please enter acquisition price first.');
        return;
    }
    const rateInput = document.getElementById(`comp-inv-acq-rate-${uid}`);
    const amtInput = document.getElementById(`comp-inv-acq-${uid}`);
    const cashInput = document.getElementById(`comp-inv-cash-${uid}`);

    if (rateInput) rateInput.value = rate;
    const acqAmt = Math.round(price * (rate / 100));
    if (amtInput) amtInput.value = acqAmt;
    if (cashInput) cashInput.value = price + acqAmt;

    updateInvestEquityHint(uid);
    calculateInvestUnitCardMetrics(uid);
}

/**
 * resetAcqFees: إعادة تعيين رسوم الاستحواذ إلى القيم النظامية الافتراضية.
 */
function resetAcqFees(uid) {
    const price = parseFloat(document.getElementById(`comp-inv-price-${uid}`)?.value || '0');
    const rateInput = document.getElementById(`comp-inv-acq-rate-${uid}`);
    const amtInput = document.getElementById(`comp-inv-acq-${uid}`);
    const cashInput = document.getElementById(`comp-inv-cash-${uid}`);

    if (rateInput) rateInput.value = '0';
    if (amtInput) amtInput.value = '0';
    if (cashInput && price > 0) {
        cashInput.value = price; // Reset cash back to pure purchase price without fees!
    }
    updateInvestEquityHint(uid);
    calculateInvestUnitCardMetrics(uid);
}

/**
 * applyStatutoryFees: تطبيق الرسوم النظامية السعودية المعتمدة (ضريبة التصرفات العقارية 5% + السعي 2.5% + ضريبة القيمة المضافة).
 */
function applyStatutoryFees(uid) {
    applyAcqPreset(uid, 7.5);
}

/**
 * syncCashToFullBasis: مزامنة رأس المال النقدي المدفوع ليعادل كامل تكلفة الاستحواذ (شراء نقدي 100% بدون تمويل).
 */
function syncCashToFullBasis(uid) {
    const price = parseFloat(document.getElementById(`comp-inv-price-${uid}`)?.value || '0');
    const acq = parseFloat(document.getElementById(`comp-inv-acq-${uid}`)?.value || '0');
    const cashInput = document.getElementById(`comp-inv-cash-${uid}`);
    if (cashInput && price > 0) {
        cashInput.value = price + acq;
    }
    updateInvestEquityHint(uid);
    calculateInvestUnitCardMetrics(uid);
}

/**
 * applyLeverageRatio: تطبيق نسبة رافعة تمويلية (مثل 70% تمويل بنكي / 30% سيولة نقدية) وتحديث العائد على النقد.
 */
function applyLeverageRatio(uid, downPaymentRatio) {
    const price = parseFloat(document.getElementById(`comp-inv-price-${uid}`)?.value || '0');
    if (price <= 0) {
        alert(currentLang === 'ar' ? 'يرجى إدخال سعر الاستحواذ أولاً.' : 'Please enter acquisition price first.');
        return;
    }
    const acq = parseFloat(document.getElementById(`comp-inv-acq-${uid}`)?.value || '0');
    const cashInput = document.getElementById(`comp-inv-cash-${uid}`);
    const equity = Math.round(price * downPaymentRatio) + acq;
    if (cashInput) cashInput.value = equity;
    updateInvestEquityHint(uid);
    calculateInvestUnitCardMetrics(uid);
}

/**
 * onInvestCashChange: تحديث تلميح نسبة السيولة والتمويل عند تعديل المبلغ النقدي المستثمر.
 */
function onInvestCashChange(uid) {
    updateInvestEquityHint(uid);
    calculateInvestUnitCardMetrics(uid);
}

/**
 * updateInvestEquityHint: عرض تفصيل نسبة رأس المال النقدي مقابل التمويل البنكي في بطاقة الأصل.
 */
function updateInvestEquityHint(uid) {
    const price = parseFloat(document.getElementById(`comp-inv-price-${uid}`)?.value || '0');
    const acq = parseFloat(document.getElementById(`comp-inv-acq-${uid}`)?.value || '0');
    const cash = parseFloat(document.getElementById(`comp-inv-cash-${uid}`)?.value || '0');
    const hintEl = document.getElementById(`comp-inv-equity-hint-${uid}`);
    if (!hintEl) return;
    const totalBasis = price + acq;
    if (totalBasis > 0 && cash > 0) {
        const ratio = ((cash / totalBasis) * 100).toFixed(1);
        hintEl.textContent = currentLang === 'ar' ? `(${ratio}% من إجمالي تكلفة الاستحواذ)` : `(${ratio}% of total acquisition cost)`;
    } else {
        hintEl.textContent = currentLang === 'ar' ? '(أساس حساب العائد على النقد CoC)' : '(Basis for Cash-on-Cash CoC)';
    }
}

/**
 * syncInvestDataToUnit: حفظ ومزامنة معطيات التقييم المالي المحدثة مع سجل الوحدة العقارية.
 */
async function syncInvestDataToUnit(uid) {
    const price = parseFloat(document.getElementById(`comp-inv-price-${uid}`)?.value || '0');
    const rent = parseFloat(document.getElementById(`comp-inv-rent-${uid}`)?.value || '0');
    const opex = parseFloat(document.getElementById(`comp-inv-opex-${uid}`)?.value || '0');
    const vac = parseFloat(document.getElementById(`comp-inv-vac-${uid}`)?.value || '0');
    const vacRate = parseFloat(document.getElementById(`comp-inv-vac-rate-${uid}`)?.value || '0');
    const notes = document.getElementById(`comp-inv-notes-${uid}`)?.value?.trim() || '';

    const payload = {};
    if (price > 0) payload.asking_price = price;
    if (rent >= 0) payload.rent_price = rent;
    if (opex >= 0) payload.annual_operating_expenses = opex;
    if (!isNaN(vacRate) && vacRate >= 0) {
        payload.annual_vacancy_rate = parseFloat(vacRate.toFixed(2));
    } else if (rent > 0 && vac >= 0) {
        payload.annual_vacancy_rate = parseFloat(((vac / rent) * 100).toFixed(2));
    }
    if (notes) payload.investment_notes = notes;

    try {
        const res = await fetch(`${API_BASE}/api/v1/units/${uid}`, {
            method: 'PUT',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });
        if (res.ok) {
            showToast(currentLang === 'ar' ? `✓ تم حفظ وتحديث بيانات الوحدة (${uid}) في المخزون بنجاح!` : `✓ Unit (${uid}) updated in inventory successfully!`, 'success');
        } else {
            alert('فشل تحديث سجل الوحدة بالمخزون');
        }
    } catch (err) {
        alert(`خطأ: ${err}`);
    }
}

/**
 * calculateInvestUnitCardMetrics: إعادة حساب كافة مؤشرات الأداء المالي والعائد المستقر لبطاقة الوحدة الاستثمارية.
 */
function calculateInvestUnitCardMetrics(uid) {
    const priceVal = document.getElementById(`comp-inv-price-${uid}`)?.value;
    const rentVal = document.getElementById(`comp-inv-rent-${uid}`)?.value;
    const vacVal = document.getElementById(`comp-inv-vac-${uid}`)?.value;
    const opexVal = document.getElementById(`comp-inv-opex-${uid}`)?.value;
    const acqVal = document.getElementById(`comp-inv-acq-${uid}`)?.value;
    const cashVal = document.getElementById(`comp-inv-cash-${uid}`)?.value;

    const price = parseFloat(priceVal || '0');
    const rent = parseFloat(rentVal || '0');
    const vac = parseFloat(vacVal || '0');
    const opex = parseFloat(opexVal || '0');
    const acq = parseFloat(acqVal || '0');
    const cash = parseFloat(cashVal || (price > 0 ? (price + acq) : '0'));

    const statusEl = document.getElementById(`comp-inv-status-${uid}`);
    const noiEl = document.getElementById(`comp-inv-noi-${uid}`);
    const capEl = document.getElementById(`comp-inv-cap-${uid}`);
    const grossEl = document.getElementById(`comp-inv-gross-${uid}`);
    const cocEl = document.getElementById(`comp-inv-coc-${uid}`);
    const paybackEl = document.getElementById(`comp-inv-payback-${uid}`);
    const stabBox = document.getElementById(`comp-inv-stabilized-box-${uid}`);
    const stabNoiEl = document.getElementById(`comp-inv-stab-noi-${uid}`);
    const stabCapEl = document.getElementById(`comp-inv-stab-cap-${uid}`);

    if (price <= 0) {
        if (statusEl) {
            statusEl.textContent = currentLang === 'ar' ? '⚠️ يرجى إدخال سعر الاستحواذ المقترح لحساب المؤشرات' : '⚠️ Please enter acquisition price';
            statusEl.style.display = 'block';
        }
        if (noiEl) noiEl.textContent = '--';
        if (capEl) capEl.textContent = '--';
        if (grossEl) grossEl.textContent = '--';
        if (cocEl) cocEl.textContent = '--';
        if (paybackEl) paybackEl.textContent = '--';
        if (stabBox) stabBox.style.display = 'none';
        return;
    }

    if (statusEl) statusEl.style.display = 'none';

    const effectiveRent = Math.max(0, rent - vac);
    const noi = effectiveRent - opex; // can be negative if opex > effectiveRent
    const capRate = price > 0 ? (noi / price) * 100 : 0;
    const grossYield = price > 0 ? (rent / price) * 100 : 0;
    const effectiveBasis = cash > 0 ? cash : (price + acq);
    const coc = effectiveBasis > 0 ? (noi / effectiveBasis) * 100 : capRate;
    const payback = noi > 0 ? (price / noi) : 0;

    updateInvestEquityHint(uid);

    if (noiEl) {
        if (noi < 0) {
            noiEl.innerHTML = `<span style="color:#dc2626; font-weight:800;">${Number(noi.toFixed(0)).toLocaleString()} SAR</span><div style="font-size:0.7em; color:#dc2626;">(عجز تشغيلي قيد التسكين)</div>`;
        } else {
            noiEl.innerHTML = `<span style="color:#16a34a; font-weight:800;">${Number(noi.toFixed(0)).toLocaleString()} SAR</span>`;
        }
    }
    if (capEl) {
        capEl.textContent = `${capRate.toFixed(2)}%`;
        capEl.style.color = capRate > 0 ? '#16a34a' : (capRate < 0 ? '#dc2626' : '#64748b');
    }
    if (grossEl) grossEl.textContent = `${grossYield.toFixed(2)}%`;
    if (cocEl) {
        cocEl.textContent = `${coc.toFixed(2)}%`;
        cocEl.style.color = coc > 0 ? '#7c3aed' : (coc < 0 ? '#dc2626' : '#64748b');
    }
    if (paybackEl) {
        if (payback > 0) {
            paybackEl.textContent = `${payback.toFixed(1)} سنة`;
            paybackEl.style.color = '#0f172a';
        } else if (vac >= rent && rent > 0) {
            paybackEl.textContent = 'قيد التسكين (شغور 100%)';
            paybackEl.style.color = '#b45309';
        } else {
            paybackEl.textContent = '--';
            paybackEl.style.color = '#64748b';
        }
    }

    // Stabilized Pro-Forma yield when vacancy is high (>= 20% or 100%)
    const vacRate = rent > 0 ? (vac / rent) * 100 : 0;
    if (stabBox) {
        if (rent > 0 && vacRate >= 20) {
            stabBox.style.display = 'block';
            const stabNoi = Math.max(0, rent - opex);
            const stabCap = price > 0 ? (stabNoi / price) * 100 : 0;
            if (stabNoiEl) stabNoiEl.textContent = `${Number(stabNoi.toFixed(0)).toLocaleString()} SAR`;
            if (stabCapEl) stabCapEl.textContent = `${stabCap.toFixed(2)}%`;
        } else {
            stabBox.style.display = 'none';
        }
    }
}

window.registerTasksModule('06-investment-underwriting');
