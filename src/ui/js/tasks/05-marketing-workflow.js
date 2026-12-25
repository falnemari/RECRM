/**
 * ============================================================================
 * وحدة شاشة المهام (05): مسار مهام الحملات التسويقية وبوابة الحوكمة المالية (7 خطوات)
 * File: src/ui/js/tasks/05-marketing-workflow.js
 * ============================================================================
 * الهدف والمسؤولية:
 *   إدارة الحقول التوجيهية وضوابط الحوكمة المالية لسلسلة مهام الحملات التسويقية
 *   المتعاقبة (TASK_MKT_* من الخطوة 1/7 حتى 7/7):
 *     - (1/7) TASK_MKT_DEFINE_SCOPE       : تحديد المشروع والمبنى والمالك وعقد إدارة الأملاك.
 *     - (2/7) TASK_MKT_OWNER_AD_AUTH      : توثيق تفويض المالك ورقم ترخيص الإعلان (فال).
 *     - (3/7) TASK_MKT_BUDGET_APPROVAL    : اعتماد الميزانية، التمويل، المورد، وآلية السداد.
 *     - (4/7) TASK_MKT_FINANCE_SETTLEMENT : التسوية المالية وسداد فواتير الدعاية قبل النشر.
 *     - (5/7) TASK_MKT_LAUNCH_LISTINGS    : بوابة التحقق المالي (PREPAID/POSTPAID/WALLET) وإطلاق الإعلان.
 *     - (6/7) TASK_MKT_MID_REVIEW         : مراجعة مؤشرات المشاهدات والنقرات منتصف الحملة.
 *     - (7/7) TASK_MKT_CLOSE_SETTLE       : إغلاق الحملة وتثبيت الأداء المالي والتشغيلي النهائي.
 *
 * المسارات الخلفية المرتبطة:
 *   - GET /api/v1/marketing/form-catalogs
 *   - GET /api/v1/campaigns/{campaign_id}/financials
 * ============================================================================
 */

/**
 * prepareMarketingCampaignTaskModal: تهيئة قسم مهام الحملة التسويقية (TASK_MKT_*) وجلب الفهارس والفواتير وعرض صندوق تنبيه الحوكمة المالية قبل الإطلاق.
 */
function prepareMarketingCampaignTaskModal(t, templateId) {
        const mktWrap = document.getElementById('comp-marketing-campaign-fields');
        if (mktWrap) {
            const isMkt = (templateId || '').startsWith('TASK_MKT_');
            mktWrap.style.display = isMkt ? 'block' : 'none';
            ['project', 'building', 'owner', 'pmc', 'fal', 'funding', 'owner-pct', 'budget', 'vendor', 'payment-terms', 'impressions', 'clicks'].forEach(k => {
                const el = document.getElementById(`comp-mkt-${k}-wrap`);
                if (el) el.style.display = 'none';
            });
            const finAlertEl = document.getElementById('comp-mkt-finance-alert');
            if (finAlertEl) {
                finAlertEl.style.display = 'none';
                finAlertEl.innerHTML = '';
            }
            if (templateId === 'TASK_MKT_DEFINE_SCOPE') {
                document.getElementById('comp-mkt-project-wrap').style.display = 'block';
                document.getElementById('comp-mkt-building-wrap').style.display = 'block';
                document.getElementById('comp-mkt-owner-wrap').style.display = 'block';
                document.getElementById('comp-mkt-pmc-wrap').style.display = 'block';
            } else if (templateId === 'TASK_MKT_OWNER_AD_AUTH') {
                document.getElementById('comp-mkt-fal-wrap').style.display = 'block';
            } else if (templateId === 'TASK_MKT_BUDGET_APPROVAL') {
                document.getElementById('comp-mkt-funding-wrap').style.display = 'block';
                document.getElementById('comp-mkt-owner-pct-wrap').style.display = 'block';
                document.getElementById('comp-mkt-budget-wrap').style.display = 'block';
                document.getElementById('comp-mkt-vendor-wrap').style.display = 'block';
                document.getElementById('comp-mkt-payment-terms-wrap').style.display = 'block';
            } else if (templateId === 'TASK_MKT_MID_REVIEW' || templateId === 'TASK_MKT_CLOSE_SETTLE') {
                document.getElementById('comp-mkt-impressions-wrap').style.display = 'block';
                document.getElementById('comp-mkt-clicks-wrap').style.display = 'block';
            }
            if (isMkt && t && t.campaign_id) {
                Promise.all([
                    apiRequest(`${API_BASE}/api/v1/marketing/form-catalogs`).catch(() => null),
                    apiRequest(`${API_BASE}/api/v1/campaigns/${encodeURIComponent(t.campaign_id)}/financials`).catch(() => null)
                ]).then(([catRes, finRes]) => {
                    const cats = (catRes && catRes.data) || {};
                    const finData = (finRes && finRes.data) || {};
                    const cd = finData.campaign;
                    const campInvs = finData.invoices || [];
                    const pSel = document.getElementById('comp-mkt-project');
                    const bSel = document.getElementById('comp-mkt-building');
                    const oSel = document.getElementById('comp-mkt-owner');
                    const mcSel = document.getElementById('comp-mkt-pmc');
                    const vSel = document.getElementById('comp-mkt-vendor');
                    if (pSel) pSel.innerHTML = `<option value="">-- بدون مشروع محدد --</option>` + (cats.projects || []).map(p => `<option value="${p.project_id}">${p.display_name || p.name_ar || p.name_en || p.project_id} (${p.project_id})</option>`).join('');
                    if (bSel) bSel.innerHTML = `<option value="">-- اختر المبنى --</option>` + (cats.buildings || []).map(b => `<option value="${b.building_id}">${b.building_name || b.name || b.building_id} (${b.building_id})</option>`).join('');
                    if (oSel) oSel.innerHTML = `<option value="">-- اختر المالك --</option>` + (cats.owners || []).map(o => `<option value="${o.customer_id}">${o.display_name || o.customer_id} (${o.customer_id})</option>`).join('');
                    if (mcSel) mcSel.innerHTML = `<option value="">-- بدون عقد إدارة أملاك --</option>` + (cats.management_contracts || []).map(mc => `<option value="${mc.management_contract_id}">${mc.contract_number} — ${mc.owner_name || ''}</option>`).join('');
                    if (vSel) vSel.innerHTML = `<option value="">-- اختر المورد الإعلاني --</option>` + (cats.vendors || []).map(v => `<option value="${v.vendor_id}">${v.vendor_name}</option>`).join('');
                    if (!cd) return;
                    if (pSel && cd.project_id) pSel.value = cd.project_id;
                    if (bSel && cd.building_id) bSel.value = cd.building_id;
                    if (oSel && cd.owner_customer_id) oSel.value = cd.owner_customer_id;
                    if (mcSel && cd.management_contract_id) mcSel.value = cd.management_contract_id;
                    if (vSel && cd.vendor_id) vSel.value = cd.vendor_id;
                    if (document.getElementById('comp-mkt-fal')) document.getElementById('comp-mkt-fal').value = cd.rega_ad_license_number || '';
                    if (document.getElementById('comp-mkt-funding')) document.getElementById('comp-mkt-funding').value = cd.funding_source || 'AGENCY';
                    if (document.getElementById('comp-mkt-owner-pct')) document.getElementById('comp-mkt-owner-pct').value = cd.owner_share_percent || 0;
                    if (document.getElementById('comp-mkt-budget')) document.getElementById('comp-mkt-budget').value = cd.budget || 0;
                    if (document.getElementById('comp-mkt-payment-terms')) document.getElementById('comp-mkt-payment-terms').value = cd.payment_terms || 'PREPAID';
                    if (document.getElementById('comp-mkt-impressions')) document.getElementById('comp-mkt-impressions').value = cd.impressions_count || 0;
                    if (document.getElementById('comp-mkt-clicks')) document.getElementById('comp-mkt-clicks').value = cd.clicks_count || 0;

                    if (finAlertEl && (templateId === 'TASK_MKT_FINANCE_SETTLEMENT' || templateId === 'TASK_MKT_LAUNCH_LISTINGS')) {
                        const pendingInvs = campInvs.filter(inv => inv.status === 'PENDING');
                        const payTerms = (cd.payment_terms || 'PREPAID').toUpperCase();
                        const invListHtml = campInvs.map(inv => {
                            const isPaid = inv.status === 'PAID';
                            return `
                                <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:6px; padding:6px 10px; border-radius:6px; background:white; border:1px solid ${isPaid ? '#86efac' : '#fca5a5'}; margin-top:6px;">
                                    <div style="font-size:0.84em;">
                                        <span class="id-badge">${inv.invoice_number}</span>
                                        <strong style="margin-inline-start:6px;">${inv.direction === 'AP' ? ('📤 ' + (inv.vendor_name || 'مورد الدعاية')) : ('📥 ' + (inv.customer_name || 'المالك'))}</strong>
                                        — <strong>${Number(inv.total_amount).toLocaleString()} ر.س</strong>
                                    </div>
                                    <div style="display:flex; gap:6px; align-items:center;">
                                        <span class="badge" style="background:${isPaid ? '#dcfce7' : '#fee2e2'}; color:${isPaid ? '#166534' : '#991b1b'}; font-weight:700;">${isPaid ? '✅ مسددة (PAID)' : '⏳ غير مسددة (PENDING)'}</span>
                                        <a href="${API_BASE}/api/v1/invoices/${inv.invoice_id}/html" target="_blank" class="btn-sm" style="border:1px solid #cbd5e1; background:#f8fafc; color:#1e3a8a; text-decoration:none; border-radius:4px; padding:2px 8px;">👁️ معاينة</a>
                                    </div>
                                </div>
                            `;
                        }).join('');

                        if (pendingInvs.length > 0 && payTerms === 'PREPAID') {
                            finAlertEl.style.display = 'block';
                            finAlertEl.innerHTML = `
                                <div style="background:#fef2f2; border:1.5px solid #f87171; border-radius:8px; padding:12px;">
                                    <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
                                        <div style="font-weight:800; color:#991b1b; font-size:0.9em;">⚠️ تنبيه حوكمة مالية — توجد ${pendingInvs.length} فاتورة غير مسددة قبل الإطلاق (آلية الدفع: PREPAID)</div>
                                        <a href="finance.html?tab=invoices&campaign_id=${encodeURIComponent(cd.campaign_id)}" target="_blank" style="font-size:0.8em; font-weight:700; color:#1d4ed8;">🏦 فتح في المالية والعقود ↗</a>
                                    </div>
                                    ${invListHtml}
                                    <div style="margin-top:10px; padding-top:10px; border-top:1px dashed #fca5a5;">
                                        <label style="display:flex; align-items:center; gap:8px; font-weight:700; font-size:0.85em; color:#14532d; cursor:pointer; background:#f0fdf4; border:1px solid #86efac; padding:8px 10px; border-radius:6px;">
                                            <input type="checkbox" id="comp-mkt-pay-now" onchange="if(this.checked && document.getElementById('comp-mkt-postpaid-override')) document.getElementById('comp-mkt-postpaid-override').checked=false;">
                                            <span>💳 تأكيد وسداد الفواتير المعلقة الآن وإغلاق المستحق المالي مع تنفيذ المهمة (للمالية والإدارة)</span>
                                        </label>
                                        <div style="display:grid; grid-template-columns:1fr 1fr; gap:8px; margin-top:6px;">
                                            <select id="comp-mkt-pay-method" class="search-input" style="background:#fff; font-size:0.84em;">
                                                <option value="BANK_TRANSFER">حوالة بنكية (BANK_TRANSFER)</option>
                                                <option value="SADAD">سداد الحكومي / المفوتر (SADAD)</option>
                                                <option value="CREDIT_CARD">بطاقة ائتمان / مدى (CARD/MADA)</option>
                                            </select>
                                            <input type="text" id="comp-mkt-pay-ref" class="search-input" style="background:#fff; font-size:0.84em;" placeholder="رقم المرجع البنكي / إيصال التحويل...">
                                        </div>
                                        ${templateId === 'TASK_MKT_LAUNCH_LISTINGS' ? `
                                            <label style="display:flex; align-items:center; gap:8px; font-weight:700; font-size:0.85em; color:#1e3a8a; cursor:pointer; background:#eff6ff; border:1px solid #93c5fd; padding:8px 10px; border-radius:6px; margin-top:8px;">
                                                <input type="checkbox" id="comp-mkt-postpaid-override" onchange="if(this.checked && document.getElementById('comp-mkt-pay-now')) document.getElementById('comp-mkt-pay-now').checked=false;">
                                                <span>⏳ أو السماح بالنشر وفق تسهيل دفع آجل (POSTPAID) / رصيد محفظة المنصة (WALLET)</span>
                                            </label>
                                            <div style="display:grid; grid-template-columns:1fr 2fr; gap:8px; margin-top:6px;">
                                                <select id="comp-mkt-override-terms" class="search-input" style="background:#fff; font-size:0.84em;">
                                                    <option value="POSTPAID">آجل (POSTPAID)</option>
                                                    <option value="WALLET">رصيد محفظة (WALLET)</option>
                                                </select>
                                                <input type="text" id="comp-mkt-override-notes" class="search-input" style="background:#fff; font-size:0.84em;" placeholder="مبرر أو مرجع موافقة المالية على الدفع الآجل/المحفظة...">
                                            </div>
                                        ` : `
                                            <div style="margin-top:8px; font-size:0.8em; color:#475569;">
                                                * في حال اختيار نتيجة <strong>اعتماد الدفع الآجل (APPROVED_POSTPAID)</strong> يرجى كتابة مرجع ومبرر الموافقة في خانة الملاحظات أدناه.
                                            </div>
                                        `}
                                    </div>
                                </div>
                            `;
                        } else if (campInvs.length > 0) {
                            finAlertEl.style.display = 'block';
                            finAlertEl.innerHTML = `
                                <div style="background:#f0fdf4; border:1px solid #86efac; border-radius:8px; padding:10px 12px;">
                                    <div style="font-weight:800; color:#15803d; font-size:0.88em;">✅ الجاهزية المالية للحملة محققة (آلية الدفع: ${payTerms})</div>
                                    ${invListHtml}
                                </div>
                            `;
                        }
                    }
                });
            }
        }
}

/**
 * collectMarketingCampaignTaskPayload: استخلاص مدخلات مرحلة الحملة التسويقية وخيارات السداد الفوري أو الاستثناء الآجل وتضمينها في حمولة إغلاق المهمة.
 */
function collectMarketingCampaignTaskPayload(taskId, templateId, outcome, notes, payload) {
        if ((templateId || '').startsWith('TASK_MKT_')) {
            const tRow = tasksData.find(x => x.task_id === taskId);
            if (tRow && tRow.campaign_id) payload.campaign_id = tRow.campaign_id;
            if (templateId === 'TASK_MKT_DEFINE_SCOPE') {
                const prj = document.getElementById('comp-mkt-project')?.value;
                const bld = document.getElementById('comp-mkt-building')?.value;
                const own = document.getElementById('comp-mkt-owner')?.value;
                const pmc = document.getElementById('comp-mkt-pmc')?.value;
                if (prj) payload.project_id = prj;
                if (bld) payload.building_id = bld;
                if (own) payload.owner_customer_id = own;
                if (pmc) payload.management_contract_id = pmc;
            } else if (templateId === 'TASK_MKT_OWNER_AD_AUTH') {
                const fal = document.getElementById('comp-mkt-fal')?.value?.trim();
                if (fal) payload.rega_ad_license_number = fal;
            } else if (templateId === 'TASK_MKT_BUDGET_APPROVAL') {
                const fs = document.getElementById('comp-mkt-funding')?.value;
                const pct = document.getElementById('comp-mkt-owner-pct')?.value;
                const bdg = document.getElementById('comp-mkt-budget')?.value;
                const ven = document.getElementById('comp-mkt-vendor')?.value;
                const pTerms = document.getElementById('comp-mkt-payment-terms')?.value;
                if (fs) payload.funding_source = fs;
                if (pct !== undefined && pct !== '') payload.owner_share_percent = parseFloat(pct);
                if (bdg !== undefined && bdg !== '') payload.budget = parseFloat(bdg);
                if (ven) payload.vendor_id = ven;
                if (pTerms) payload.payment_terms = pTerms;
            } else if (templateId === 'TASK_MKT_FINANCE_SETTLEMENT' || templateId === 'TASK_MKT_LAUNCH_LISTINGS') {
                const payNow = document.getElementById('comp-mkt-pay-now')?.checked;
                const postOver = document.getElementById('comp-mkt-postpaid-override')?.checked;
                if (payNow) {
                    payload.pay_pending_invoices = true;
                    payload.payment_method = document.getElementById('comp-mkt-pay-method')?.value || 'BANK_TRANSFER';
                    const pRef = document.getElementById('comp-mkt-pay-ref')?.value?.trim();
                    if (pRef) payload.payment_reference = pRef;
                } else if (postOver) {
                    payload.approve_postpaid = true;
                    payload.payment_terms = document.getElementById('comp-mkt-override-terms')?.value || 'POSTPAID';
                    const oNotes = document.getElementById('comp-mkt-override-notes')?.value?.trim();
                    if (oNotes) payload.payment_terms_notes = oNotes;
                }
                if (outcome === 'APPROVED_POSTPAID') {
                    payload.payment_terms = 'POSTPAID';
                    if (notes) payload.payment_terms_notes = notes;
                }
            } else if (templateId === 'TASK_MKT_MID_REVIEW' || templateId === 'TASK_MKT_CLOSE_SETTLE') {
                const imp = document.getElementById('comp-mkt-impressions')?.value;
                const clk = document.getElementById('comp-mkt-clicks')?.value;
                if (imp !== undefined && imp !== '') payload.impressions_count = parseInt(imp, 10);
                if (clk !== undefined && clk !== '') payload.clicks_count = parseInt(clk, 10);
            }
        }
}

window.registerTasksModule('05-marketing-workflow');
