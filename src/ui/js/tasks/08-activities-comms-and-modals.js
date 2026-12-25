/**
 * ============================================================================
 * وحدة شاشة المهام (08): التراجع والإلغاء، الأنشطة والمراسلات، ونوافذ الإنشاء والتفاصيل
 * File: src/ui/js/tasks/08-activities-comms-and-modals.js
 * ============================================================================
 * الهدف والمسؤولية:
 *   1. شريط التراجع السريع (Quick Undo)، إعادة فتح المهام المكتملة، وإلغاء المهام المسبّب.
 *   2. تحميل وعرض وتصفية تبويب سجل الأنشطة التشغيلية (Activities) وتبويب المراسلات (Comms).
 *   3. نافذة التقرير التفصيلي لمخرجات المهمة المنجزة (viewTaskCompletionDetails).
 *   4. نافذة التعديل السريع لبيانات الطلب العقاري من داخل شاشة المهام.
 *   5. نوافذ الإدراج اليدوي لمهمة جديدة أو نشاط أو مراسلة مع القوائم المنسدلة المترابطة ذكياً.
 *
 * المسارات الخلفية المرتبطة:
 *   - POST /api/v1/tasks/{id}/reopen | /cancel | /api/v1/tasks
 *   - GET/POST /api/v1/activities
 *   - GET/POST /api/v1/communications
 *   - GET/PUT  /api/v1/leads/{id}
 * ============================================================================
 */

// --- Smart Reopen & Quick Undo Handling ---
/**
 * showUndoBanner: إظهار شريط عائم مؤقت أسفل الشاشة يتيح التراجع السريع وإعادة فتح المهمة فور إنجازها بالخطأ.
 */
function showUndoBanner(taskId, taskTitle) {
    let banner = document.getElementById('task-undo-banner');
    if (!banner) {
        banner = document.createElement('div');
        banner.id = 'task-undo-banner';
        banner.style.position = 'fixed';
        banner.style.bottom = '28px';
        banner.style.left = '50%';
        banner.style.transform = 'translateX(-50%)';
        banner.style.background = '#1e293b';
        banner.style.color = 'white';
        banner.style.padding = '12px 22px';
        banner.style.borderRadius = '8px';
        banner.style.boxShadow = '0 10px 25px rgba(0,0,0,0.25)';
        banner.style.display = 'flex';
        banner.style.alignItems = 'center';
        banner.style.gap = '14px';
        banner.style.zIndex = '9999';
        banner.style.fontSize = '0.92em';
        banner.style.border = '1px solid #334155';
        document.body.appendChild(banner);
    }
    const isAr = currentLang === 'ar';
    banner.innerHTML = `
        <span>${isAr ? 'تم إنجاز المهمة بنجاح.' : 'Task marked as completed.'}</span>
        <button id="btn-quick-undo" style="background:#38bdf8; color:#0f172a; border:none; padding:5px 12px; border-radius:5px; font-weight:700; cursor:pointer;">
            ↩️ ${isAr ? 'تراجع فوري (Undo)' : 'Quick Undo'}
        </button>
        <span id="undo-countdown" style="font-size:0.8em; color:#94a3b8;">(30s)</span>
        <button onclick="dismissUndoBanner()" style="background:none; border:none; color:#94a3b8; cursor:pointer; font-size:1.1em; line-height:1;" title="Dismiss">✕</button>
    `;
    banner.style.display = 'flex';

    let secondsLeft = 30;
    if (window._undoTimer) clearInterval(window._undoTimer);
    window._undoTimer = setInterval(() => {
        secondsLeft--;
        const cd = document.getElementById('undo-countdown');
        if (cd) cd.textContent = `(${secondsLeft}s)`;
        if (secondsLeft <= 0) {
            dismissUndoBanner();
        }
    }, 1000);

    const btn = document.getElementById('btn-quick-undo');
    if (btn) {
        btn.onclick = () => {
            dismissUndoBanner();
            executeReopenTask(taskId, isAr ? 'تراجع فوري عبر شريط التراجع' : 'Immediate quick undo');
        };
    }
}

/**
 * dismissUndoBanner: إخفاء شريط التراجع العائم.
 */
function dismissUndoBanner() {
    if (window._undoTimer) clearInterval(window._undoTimer);
    const banner = document.getElementById('task-undo-banner');
    if (banner) banner.style.display = 'none';
}

/**
 * promptReopenTask: طلب تأكيد المستخدم وسبب إعادة فتح مهمة مكتملة أو ملغاة.
 */
async function promptReopenTask(taskId, taskTitle) {
    const isAr = currentLang === 'ar';
    const confirmMsg = isAr 
        ? `هل تريد بالتأكيد التراجع عن إكمال المهمة:\n"${taskTitle}"\n\nسيتم إعادة فتح المهمة، وإلغاء/حذف أية مهام أو مواعيد معاينة تابعة ترتبت عليها تلقائياً.`
        : `Are you sure you want to undo completion for task:\n"${taskTitle}"?\n\nThis will reopen the task to PENDING and safely rollback downstream tasks and scheduled viewings.`;
    
    if (!confirm(confirmMsg)) return;
    executeReopenTask(taskId, isAr ? 'تراجع من جدول المهام' : 'Reopened from task list');
}

/**
 * executeReopenTask: إرسال طلب إعادة فتح المهمة إلى الخادم وتحديث جدول المهام والمؤشرات.
 */
async function executeReopenTask(taskId, reason) {
    const isAr = currentLang === 'ar';
    try {
        const uId = (window.getCurrentUserProfile ? window.getCurrentUserProfile()?.user_id : null) || localStorage.getItem('recrm_user_id') || 'user-51';
        const res = await fetch(`${API_BASE}/api/v1/tasks/${taskId}/reopen`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-User-ID': uId
            },
            body: JSON.stringify({ reason: reason || 'Smart reopen undo' })
        });
        const json = await res.json();
        if (res.ok) {
            showToast(isAr ? '↩️ تم التراجع عن إكمال المهمة وإعادة فتحها وإلغاء العمليات اللاحقة بنجاح!' : '↩️ Task reopened and downstream jobs rolled back successfully!', 'success', 5000);
            loadTasks();
            loadSummary();
            loadActivities();
        } else {
            const errDetail = json.detail || (isAr ? 'تعذر التراجع عن إكمال المهمة.' : 'Failed to undo task completion.');
            alert(isAr ? `⚠️ تعذر التراجع:\n${errDetail}` : `⚠️ Undo Blocked:\n${errDetail}`);
        }
    } catch (err) {
        alert("Error: " + err.message);
    }
}

/**
 * openCancelTaskModal: فتح نافذة إلغاء المهمة مع تصفير حقل سبب الإلغاء الإلزامي.
 */
function openCancelTaskModal(taskId, title, oppId) {
    const isAr = currentLang === 'ar';
    document.getElementById('cancel-task-id-val').value = taskId;
    document.getElementById('cancel-task-opp-id-val').value = oppId || '';
    document.getElementById('cancel-task-id-display').textContent = taskId;
    document.getElementById('cancel-task-title-display').textContent = title || taskId;
    document.getElementById('cancel-task-notes').value = '';
    document.getElementById('cancel-task-reason').value = 'CLIENT_REQUEST';

    const cascadeBox = document.getElementById('cancel-task-cascade-box');
    const cascadeChk = document.getElementById('cancel-task-cascade-chk');
    if (oppId) {
        cascadeBox.style.display = 'block';
        cascadeChk.checked = false;
        document.getElementById('cancel-task-opp-label').textContent = oppId;
    } else {
        cascadeBox.style.display = 'none';
        cascadeChk.checked = false;
    }

    openModal('modal-cancel-task');
}

/**
 * submitCancelTask: توثيق إلغاء المهمة رسمياً مع السبب عبر الخادم وتحديث السجلات.
 */
async function submitCancelTask() {
    const taskId = document.getElementById('cancel-task-id-val').value;
    const oppId = document.getElementById('cancel-task-opp-id-val').value;
    const reason = document.getElementById('cancel-task-reason').value;
    const notes = document.getElementById('cancel-task-notes').value;
    const cascade = document.getElementById('cancel-task-cascade-chk')?.checked || false;
    const btn = document.getElementById('btn-confirm-cancel-task');
    const isAr = currentLang === 'ar';

    if (!taskId) return;

    btn.disabled = true;
    btn.textContent = isAr ? '⏳ جاري الإلغاء...' : '⏳ Cancelling...';

    try {
        const uId = (window.getCurrentUserProfile ? window.getCurrentUserProfile()?.user_id : null) || localStorage.getItem('recrm_user_id') || 'user-51';
        const res = await fetch(`${API_BASE}/api/v1/tasks/${taskId}/cancel`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-User-ID': uId
            },
            body: JSON.stringify({
                reason: reason,
                notes: notes,
                cascade_cancel_opportunity: cascade
            })
        });

        const json = await res.json();
        if (!res.ok) {
            throw new Error(json.detail || 'Failed to cancel task');
        }

        closeModal('modal-cancel-task');
        showToast(isAr ? '🚫 تم إلغاء المهمة وتوثيق نشاط الإلغاء بنجاح!' : '🚫 Task cancelled successfully!', 'success', 5000);
        await loadTasks();
        await loadSummary();
        await loadActivities();
    } catch (err) {
        alert((isAr ? 'فشل إلغاء المهمة: ' : 'Failed to cancel task: ') + err.message);
    } finally {
        btn.disabled = false;
        btn.textContent = isAr ? '⚠️ تأكيد إلغاء المهمة' : '⚠️ Confirm Cancel Task';
    }
}


// --- Tab 2: Activities ---
/**
 * loadActivities: جلب سجل الأنشطة التشغيلية من (/api/v1/activities) لعرضها في تبويب الأنشطة.
 */
async function loadActivities() {
    const type = document.getElementById('act-type')?.value || '';
    const agent = document.getElementById('task-agent-filter')?.value || '';
    const search = (document.getElementById('act-search')?.value || '').trim();
    let url = `${API_BASE}/api/v1/activities?page_size=200`;
    if (type) url += `&activity_type=${encodeURIComponent(type)}`;
    if (agent) url += `&user_id=${encodeURIComponent(agent)}`;
    if (search) url += `&search=${encodeURIComponent(search)}`;

    try {
        const res = await apiRequest(url);
        activitiesData = res.data || [];
        renderActivities(activitiesData);
    } catch (err) {
        console.error(err);
        document.getElementById('acts-tbody').innerHTML = '<tr><td colspan="8" style="color:red; text-align:center;">Failed to load activities.</td></tr>';
    }
}

/**
 * filterActivities: تصفية جدول الأنشطة حسب النوع وحالة الإنجاز والبحث النصي.
 */
function filterActivities() {
    clearTimeout(actSearchDebounceTimer);
    actSearchDebounceTimer = setTimeout(() => {
        loadActivities();
    }, 300);
}

/**
 * renderActivities: رسم جدول الأنشطة التشغيلية مع الأيقونات والروابط المرجعية وأزرار الإنجاز المباشر.
 */
function renderActivities(items) {
    const tbody = document.getElementById('acts-tbody');
    const isAr = currentLang === 'ar';
    if (items.length === 0) {
        tbody.innerHTML = `<tr><td colspan="9" style="text-align:center; padding: 24px;">${isAr ? 'لا توجد أنشطة مسجلة.' : 'No activities recorded.'}</td></tr>`;
        return;
    }
    tbody.innerHTML = items.map(a => {
        const code = a.activity_type_code || 'CALL';
        let tagCls = 'channel-call';
        let icon = '📞';
        if (code === 'WHATSAPP') { tagCls = 'channel-whatsapp'; icon = '💬'; }
        else if (code === 'EMAIL') { tagCls = 'channel-email'; icon = '✉️'; }
        else if (code === 'MEETING') { tagCls = 'channel-call'; icon = '🤝'; }
        else if (code === 'VIEWING') { tagCls = 'channel-whatsapp'; icon = '👁️'; }
        else if (code === 'NOTE') { tagCls = 'channel-sms'; icon = '📝'; }

        const dateStr = a.completed_at || a.scheduled_at;
        const dt = dateStr ? new Date(dateStr).toLocaleString() : 'N/A';
        const typeName = getLocalizedActTypeName(a.activity_type_name, a.activity_type_code);
        const subj = getLocalizedActSubject(a.subject, a.template_id);

        let inqBadgeHtml = '';
        if (a.inquiry_type || a.preferred_property_type_name_ar || a.preferred_property_type_name) {
            const rawInq = (a.inquiry_type || '').toUpperCase();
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

            const pTypeName = isAr 
                ? (a.preferred_property_type_name_ar || a.preferred_property_type_name || '') 
                : (a.preferred_property_type_name || a.preferred_property_type_name_ar || '');

            inqBadgeHtml = `
                <div style="margin-top: 4px; display: inline-flex; align-items: center; gap: 4px; background: ${inqBg}; color: ${inqColor}; border: 1px solid ${inqBorder}; border-radius: 4px; padding: 1px 6px; font-size: 0.74em; font-weight: 700;">
                    <span>${inqIcon} ${inqLabel}</span>
                    ${pTypeName ? `<span style="opacity: 0.85;">• 🏢 ${pTypeName}</span>` : ''}
                </div>
            `;
        }

        const priCls = (a.priority === 'URGENT') ? 'badge-urgent' : ((a.priority === 'HIGH') ? 'badge-high' : 'badge-normal');
        const priBadge = a.priority ? `<span class="badge ${priCls}" style="font-size:0.7em; padding:1px 5px; margin-inline-start:4px;">${isAr ? (a.priority === 'URGENT' ? 'عاجل' : (a.priority === 'HIGH' ? 'هام' : (a.priority === 'NORMAL' ? 'عادي' : a.priority))) : a.priority}</span>` : '';

        let relDisplay = [];
        if (a.lead_id) {
            relDisplay.push(`<a href="leads.html?search=${encodeURIComponent(a.lead_id)}" style="color:#0284c7; text-decoration:none; font-weight:700; font-size:0.82em; background:#f0f9ff; border:1px solid #bae6fd; padding:1px 6px; border-radius:4px;" title="${isAr ? 'عرض الطلب' : 'View Lead'}">🎯 ${a.lead_id}</a>`);
        }
        if (a.opportunity_id) {
            relDisplay.push(`<a href="sales.html?opportunity_id=${encodeURIComponent(a.opportunity_id)}" style="color:#16a34a; text-decoration:none; font-weight:700; font-size:0.82em; background:#f0fdf4; border:1px solid #bbf7d0; padding:1px 6px; border-radius:4px;" title="${isAr ? 'عرض الفرصة البيعية' : 'View Opportunity'}">📊 ${a.opportunity_id}</a>`);
        }
        const trackBtn = (a.lead_id || a.opportunity_id) ? `<button type="button" class="btn-sm" style="font-size:0.7em; padding:1px 5px; background:#fdf4ff; color:#86198f; border:1px solid #f0abfc; border-radius:3px; cursor:pointer;" onclick="openSituationModal({ leadId: '${a.lead_id || ''}', oppId: '${a.opportunity_id || ''}' })" title="${isAr ? 'مسار المعاملة' : 'Lead Journey / Situation'}">📍 مسار</button>` : '';

        const leadDisplay = relDisplay.length > 0
            ? `<div style="display:flex; flex-direction:column; gap:3px;">
                <div style="display:inline-flex; align-items:center; gap:4px; flex-wrap:wrap;">
                    ${relDisplay.join(' ')}
                    ${trackBtn}
                </div>
               </div>`
            : `<span style="color:#94a3b8; font-size:0.8em;">--</span>`;

        return `
            <tr>
                <td class="col-act-type"><span class="channel-tag ${tagCls}">${icon} ${typeName}</span></td>
                <td class="col-act-lead">${leadDisplay}</td>
                <td class="col-act-subj">
                    <div><strong>${subj}</strong> ${priBadge}</div>
                    ${inqBadgeHtml}
                </td>
                <td class="col-act-desc" style="color:var(--text-muted); font-size:0.85em;">${getLocalizedActDesc(a.description, a.template_id)}</td>
                <td class="col-act-agent">${a.user_name || (isAr ? 'الوسيط' : 'Agent')}</td>
                <td class="col-act-cust">${a.customer_name || 'N/A'}</td>
                <td class="col-act-date">${dt}</td>
                <td class="col-act-status"><span class="badge ${a.status === 'COMPLETED' ? 'badge-completed' : 'badge-open'}">${isAr ? (a.status === 'COMPLETED' ? 'منجز' : (a.status === 'PLANNED' ? 'مجدول' : a.status)) : (a.status === 'COMPLETED' ? 'Completed' : (a.status === 'PLANNED' ? 'Planned' : a.status))}</span></td>
                <td class="col-act-action" style="text-align: center;">
                    ${a.status === 'PLANNED' ? `
                        <button type="button" class="btn-sm btn-success" onclick="completeActivityDirect('${a.activity_id}')" style="background:#16a34a; color:#fff; border:none; border-radius:4px; padding:3px 10px; font-size:0.78em; font-weight:700; cursor:pointer;" title="${isAr ? 'إنجاز النشاط وتوثيقه' : 'Complete Activity'}">
                            ✓ ${isAr ? 'إنجاز' : 'Complete'}
                        </button>
                    ` : `
                        <span style="color:#16a34a; font-size:0.8em; font-weight:700;" title="${isAr ? 'تم الإنجاز في: ' + dt : 'Completed at ' + dt}">✓ ${isAr ? 'مكتمل' : 'Done'}</span>
                    `}
                </td>
            </tr>
        `;
    }).join('');
}

/**
 * completeActivityDirect: إتمام نشاط مخطط له (مثل معاينة أو اتصال) مباشرة من جدول الأنشطة.
 */
async function completeActivityDirect(actId) {
    const isAr = currentLang === 'ar';
    const note = prompt(isAr ? 'ملاحظة الإنجاز (اختياري):' : 'Completion notes (optional):');
    if (note === null) return; // User cancelled prompt

    try {
        const res = await fetch(`${API_BASE}/api/v1/activities/${encodeURIComponent(actId)}/complete`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ outcome: 'COMPLETED', notes: note || undefined })
        });
        if (!res.ok) throw new Error('Failed to complete activity');
        await loadActivities();
        loadSummary();
        alert(isAr ? '✓ تم إنجاز النشاط وتحديث وقت الاكتمال بنجاح!' : 'Activity marked completed successfully!');
    } catch (err) {
        alert("Error: " + err.message);
    }
}

// --- Tab 3: Communications ---
/**
 * loadComms: جلب سجل المراسلات الصادرة والواردة من (/api/v1/communications).
 */
async function loadComms() {
    const chan = document.getElementById('comm-channel').value;
    const dir = document.getElementById('comm-dir').value;
    let url = `${API_BASE}/api/v1/communications?page_size=50`;
    if (chan) url += `&channel=${chan}`;
    if (dir) url += `&direction=${dir}`;

    try {
        const res = await apiRequest(url);
        commsData = res ? (res.data || []) : [];
        renderComms(commsData);
    } catch (err) {
        console.error(err);
        document.getElementById('comms-tbody').innerHTML = '<tr><td colspan="8" style="color:red; text-align:center;">Failed to load communications.</td></tr>';
    }
}

/**
 * renderComms: رسم جدول سجل المراسلات مع قناة التواصل وحالة التسليم والعميل المرتبط.
 */
function renderComms(items) {
    const tbody = document.getElementById('comms-tbody');
    const isAr = currentLang === 'ar';
    if (items.length === 0) {
        tbody.innerHTML = `<tr><td colspan="8" style="text-align:center; padding: 24px;">${isAr ? 'لا توجد مراسلات مسجلة.' : 'No communications logged.'}</td></tr>`;
        return;
    }
    tbody.innerHTML = items.map(c => {
        let chanCls = 'channel-call';
        if (c.channel === 'WHATSAPP') chanCls = 'channel-whatsapp';
        else if (c.channel === 'EMAIL') chanCls = 'channel-email';
        else if (c.channel === 'SMS') chanCls = 'channel-sms';

        const sentDate = c.sent_at ? new Date(c.sent_at).toLocaleString() : 'N/A';
        const subj = getLocalizedCommSubject(c.subject, c.template_id);
        const dirLabel = c.direction === 'OUTBOUND' || c.direction === 'OUT' ? (isAr ? 'صادر' : 'Outbound') : (isAr ? 'وارد' : 'Inbound');
        const delivLabel = isAr ? (c.delivery_status === 'SENT' ? 'مرسل' : (c.delivery_status || 'مرسل')) : (c.delivery_status || 'SENT');

        let businessHtml = [];

        let relComms = [];
        if (c.lead_id) {
            relComms.push(`<a href="leads.html?search=${encodeURIComponent(c.lead_id)}" style="color:#0284c7; text-decoration:none; font-weight:700; font-size:0.82em; background:#f0f9ff; border:1px solid #bae6fd; padding:1px 6px; border-radius:4px;" title="${isAr ? 'عرض الطلب' : 'View Lead'}">🎯 ${c.lead_id}</a>`);
        }
        if (c.opportunity_id) {
            relComms.push(`<a href="sales.html?opportunity_id=${encodeURIComponent(c.opportunity_id)}" style="color:#16a34a; text-decoration:none; font-weight:700; font-size:0.82em; background:#f0fdf4; border:1px solid #bbf7d0; padding:1px 6px; border-radius:4px;" title="${isAr ? 'عرض الفرصة البيعية' : 'View Opportunity'}">📊 ${c.opportunity_id}</a>`);
        }
        if (relComms.length > 0) {
            const trackBtn = `<button type="button" class="btn-sm" style="font-size:0.7em; padding:1px 5px; background:#fdf4ff; color:#86198f; border:1px solid #f0abfc; border-radius:3px; cursor:pointer;" onclick="openSituationModal({ leadId: '${c.lead_id || ''}', oppId: '${c.opportunity_id || ''}' })" title="${isAr ? 'مسار المعاملة' : 'Lead Journey / Situation'}">📍 مسار</button>`;
            businessHtml.push(`
                <div style="display:inline-flex; align-items:center; gap:4px; flex-wrap:wrap;">
                    ${relComms.join(' ')}
                    ${trackBtn}
                </div>
            `);
        }

        if (c.inquiry_type || c.business_cause) {
            const inq = c.inquiry_type ? `<span style="font-size:0.72em; font-weight:700; padding:1px 5px; border-radius:3px; background:#f1f5f9; color:#334155;">${c.inquiry_type}</span>` : '';
            const causeText = c.business_cause || '';
            businessHtml.push(`
                <div style="margin-top:2px; font-size:0.75em; color:#475569; display:flex; align-items:center; gap:4px; flex-wrap:wrap;">
                    ${inq} <span style="line-height:1.2;">${causeText}</span>
                </div>
            `);
        }

        const businessDisplay = businessHtml.length > 0 
            ? `<div style="display:flex; flex-direction:column; gap:2px;">${businessHtml.join('')}</div>`
            : `<span style="color:#94a3b8; font-size:0.8em;">--</span>`;

        return `
            <tr>
                <td><span class="channel-tag ${chanCls}">${c.channel}</span></td>
                <td><span class="badge ${c.direction === 'OUTBOUND' || c.direction === 'OUT' ? 'badge-normal' : 'badge-high'}">${dirLabel}</span></td>
                <td class="comms-business-cell">${businessDisplay}</td>
                <td class="comms-subj-cell"><strong>${subj}</strong></td>
                <td class="comms-body-cell" style="color:var(--text-muted); font-size:0.85em;">${getLocalizedCommBody(c.body, c.template_id)}</td>
                <td>${c.customer_name || 'N/A'}</td>
                <td>${sentDate}</td>
                <td><span class="badge badge-completed">${delivLabel}</span></td>
            </tr>
        `;
    }).join('');
}

/**
 * filterComms: تصفية سجل المراسلات حسب القناة (واتساب / بريد / SMS) أو نص البحث.
 */
function filterComms() {
    const term = (document.getElementById('comm-search')?.value || '').toLowerCase();
    const filtered = commsData.filter(c =>
        (c.subject && c.subject.toLowerCase().includes(term)) ||
        (c.body && c.body.toLowerCase().includes(term)) ||
        (c.lead_id && c.lead_id.toLowerCase().includes(term)) ||
        (c.opportunity_id && c.opportunity_id.toLowerCase().includes(term)) ||
        (c.customer_name && c.customer_name.toLowerCase().includes(term)) ||
        (c.business_cause && c.business_cause.toLowerCase().includes(term)) ||
        (c.inquiry_type && c.inquiry_type.toLowerCase().includes(term))
    );
    renderComms(filtered);
}

// --- Modals ---
/**
 * openModal: فتح أي نافذة منبثقة (Modal) في الصفحة عبر معرفها.
 */
function openModal(id) { 
    const el = document.getElementById(id);
    if (el) el.style.display = 'flex'; 
}
/**
 * closeModal: إغلاق النافذة المنبثقة المحددة.
 */
function closeModal(id) { 
    const el = document.getElementById(id);
    if (el) el.style.display = 'none'; 
    if (id === 'modal-doc-preview') {
        const iframe = document.getElementById('doc-preview-iframe');
        if (iframe) iframe.src = 'about:blank';
        window.currentPreviewDocId = null;
    }
}

window.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
        closeModal('modal-doc-preview');
        closeModal('modal-edit-lead');
    }
});

// --- Direct Lead Editing from Tasks & Qualification Flow ---
/**
 * openLeadModalFromTask: الانتقال لتعديل بيانات الطلب المرتبط بالمهمة الحالية.
 */
function openLeadModalFromTask() {
    const activeLeadId = (window.currentExecutingLead && window.currentExecutingLead.lead_id) || (window.currentExecutingTask && window.currentExecutingTask.lead_id);
    if (activeLeadId) {
        openEditLeadModal(activeLeadId);
    } else {
        alert(currentLang === 'ar' ? 'لا يوجد طلب مرتبط بهذه المهمة' : 'No lead linked to this task');
    }
}

/**
 * openEditLeadModal: جلب بيانات الطلب العقاري من الخادم وفتح نافذة تعديله من داخل شاشة المهام.
 */
async function openEditLeadModal(leadId) {
    if (!leadId) return;
    await ensureReferenceCatalogsLoaded();
    try {
        let lead = window.currentExecutingLead && window.currentExecutingLead.lead_id === leadId ? window.currentExecutingLead : null;
        if (!lead) {
            const res = await fetch(`${API_BASE}/api/v1/leads/${encodeURIComponent(leadId)}`);
            if (res.ok) {
                lead = (await res.json()).data;
            }
        }
        if (!lead) {
            alert('Lead details not found');
            return;
        }

        window.currentEditingLead = lead;
        const isAr = currentLang === 'ar';

        document.getElementById('tasks-edit-lead-id').value = lead.lead_id;
        document.getElementById('tasks-edit-lead-id-badge').textContent = `#${lead.lead_id}`;
        document.getElementById('tasks-edit-lead-cust-name').textContent = lead.customer_name || (isAr ? 'عميل غير مسجل' : 'N/A');
        document.getElementById('tasks-edit-lead-cust-info').textContent = isAr 
            ? `الجوال: ${lead.customer_mobile || '--'} | البريد: ${lead.customer_email || '--'}`
            : `Mobile: ${lead.customer_mobile || '--'} | Email: ${lead.customer_email || '--'}`;

        const inqEl = document.getElementById('tasks-edit-lead-inquiry');
        if (inqEl) inqEl.value = (lead.inquiry_type || 'BUY').toUpperCase();

        const priEl = document.getElementById('tasks-edit-lead-priority');
        if (priEl) priEl.value = (lead.priority || 'NORMAL').toUpperCase();

        const cityEl = document.getElementById('tasks-edit-lead-city');
        if (cityEl) {
            cityEl.innerHTML = `<option value="">${isAr ? '-- كل المدن --' : '-- All Cities --'}</option>` +
                referenceCities.map(c => `<option value="${c.city_id}" ${c.city_id === lead.preferred_city_id ? 'selected' : ''}>${isAr ? (c.name_ar || c.name_en) : (c.name_en || c.name_ar)}</option>`).join('');
        }

        const ptEl = document.getElementById('tasks-edit-lead-prop-type');
        if (ptEl) {
            ptEl.innerHTML = `<option value="">${isAr ? '-- كل الأنواع --' : '-- All Types --'}</option>` +
                referencePropertyTypes.map(p => `<option value="${p.property_type_id}" ${p.property_type_id === lead.preferred_property_type_id ? 'selected' : ''}>${isAr ? (p.name_ar || p.name_en) : (p.name_en || p.name_ar)}</option>`).join('');
        }

        document.getElementById('tasks-edit-lead-budget-min').value = lead.budget_min ?? '';
        document.getElementById('tasks-edit-lead-budget-max').value = lead.budget_max ?? '';
        document.getElementById('tasks-edit-lead-bedrooms').value = lead.bedrooms_min ?? '';
        document.getElementById('tasks-edit-lead-area-min').value = lead.area_min_sqm ?? '';
        populateTasksEditProjectBuildings(lead.project_id, lead.building_id);
        document.getElementById('tasks-edit-lead-floor-no').value = lead.floor_no ?? '';
        document.getElementById('tasks-edit-lead-total-floors').value = lead.total_floors ?? '';
        document.getElementById('tasks-edit-lead-bathrooms-min').value = lead.bathrooms_min ?? '';
        document.getElementById('tasks-edit-lead-parking-spaces').value = lead.parking_spaces ?? '';
        document.getElementById('tasks-edit-lead-orientation').value = lead.orientation || '';

        openModal('modal-edit-lead');
    } catch (e) {
        console.error("Error opening edit lead modal:", e);
        alert('Network error loading lead details: ' + e.message);
    }
}

/**
 * submitTasksEditLead: حفظ تعديلات بيانات الطلب العقاري وتحديث المهمة المفتوحة دون مغادرة الصفحة.
 */
async function submitTasksEditLead(e) {
    e.preventDefault();
    const leadId = document.getElementById('tasks-edit-lead-id').value;
    const inquiryType = document.getElementById('tasks-edit-lead-inquiry').value;
    const priority = document.getElementById('tasks-edit-lead-priority').value;
    const city = document.getElementById('tasks-edit-lead-city').value || null;
    const propType = document.getElementById('tasks-edit-lead-prop-type').value || null;
    const bMin = parseFloat(document.getElementById('tasks-edit-lead-budget-min').value) || null;
    const bMax = parseFloat(document.getElementById('tasks-edit-lead-budget-max').value) || null;
    const beds = parseInt(document.getElementById('tasks-edit-lead-bedrooms').value, 10) || null;
    const area = parseFloat(document.getElementById('tasks-edit-lead-area-min').value) || null;
    const floorNo = parseInt(document.getElementById('tasks-edit-lead-floor-no').value, 10) || null;
    const totalFloors = parseInt(document.getElementById('tasks-edit-lead-total-floors').value, 10) || null;
    const bathrooms = parseInt(document.getElementById('tasks-edit-lead-bathrooms-min').value, 10) || null;
    const parking = parseInt(document.getElementById('tasks-edit-lead-parking-spaces').value, 10) || null;
    const orientation = document.getElementById('tasks-edit-lead-orientation').value || null;
    const projectId = document.getElementById('tasks-edit-lead-project').value || null;
    const buildingId = document.getElementById('tasks-edit-lead-building').value || null;

    const payload = {
        inquiry_type: inquiryType,
        priority: priority,
        preferred_city_id: city,
        preferred_property_type_id: propType,
        project_id: projectId,
        building_id: buildingId,
        floor_no: floorNo,
        total_floors: totalFloors,
        bathrooms_min: bathrooms,
        parking_spaces: parking,
        orientation: orientation,
        budget_min: bMin,
        budget_max: bMax,
        bedrooms_min: beds,
        area_min_sqm: area
    };

    try {
        const res = await fetch(`${API_BASE}/api/v1/leads/${encodeURIComponent(leadId)}`, {
            method: 'PATCH',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });
        if (res.ok) {
            closeModal('modal-edit-lead');
            alert(currentLang === 'ar' ? '✓ تم تحديث اختيارات وبيانات الطلب بنجاح!' : '✓ Lead choices updated successfully!');
            // Sync with comp-qual-fields if present
            if (document.getElementById('comp-inquiry-type')) document.getElementById('comp-inquiry-type').value = inquiryType;
            if (document.getElementById('comp-priority')) document.getElementById('comp-priority').value = priority;
            if (document.getElementById('comp-city')) document.getElementById('comp-city').value = city || '';
            if (document.getElementById('comp-property-type')) document.getElementById('comp-property-type').value = propType || '';
            if (document.getElementById('comp-budget-min')) document.getElementById('comp-budget-min').value = bMin ?? '';
            if (document.getElementById('comp-budget-max')) document.getElementById('comp-budget-max').value = bMax ?? '';
            if (document.getElementById('comp-bedrooms-min')) document.getElementById('comp-bedrooms-min').value = beds ?? '';
            if (document.getElementById('comp-area-min')) document.getElementById('comp-area-min').value = area ?? '';
            if (document.getElementById('comp-project')) document.getElementById('comp-project').value = projectId || '';
            if (document.getElementById('comp-building')) document.getElementById('comp-building').value = buildingId || '';
            if (document.getElementById('comp-floor-no')) document.getElementById('comp-floor-no').value = floorNo ?? '';
            if (document.getElementById('comp-total-floors')) document.getElementById('comp-total-floors').value = totalFloors ?? '';
            if (document.getElementById('comp-bathrooms-min')) document.getElementById('comp-bathrooms-min').value = bathrooms ?? '';
            if (document.getElementById('comp-parking-spaces')) document.getElementById('comp-parking-spaces').value = parking ?? '';
            if (document.getElementById('comp-orientation')) document.getElementById('comp-orientation').value = orientation || '';

            if (window.currentExecutingLead && window.currentExecutingLead.lead_id === leadId) {
                Object.assign(window.currentExecutingLead, payload);
                if (window.currentExecutingTask) {
                    loadTaskReferenceDocuments(window.currentExecutingTask, window.currentExecutingLead, window.currentExecutingOpp);
                }
            }
            fetchTasks();
        } else {
            const err = await res.json().catch(() => ({}));
            alert('Failed to update lead: ' + (err.detail || JSON.stringify(err)));
        }
    } catch (err) {
        alert('Network error: ' + err.message);
    }
}

// --- Task Modal Reference Data & Cascading Logic ---
let taskModalUsers = [];
let taskModalCustomers = [];
let taskModalLeads = [];
let taskModalOpportunities = [];

/**
 * ensureReferenceDataLoaded: تحميل قوائم الموظفين والعملاء والطلبات والفرص اللازمة لنوافذ الإنشاء اليدوي.
 */
async function ensureReferenceDataLoaded() {
    loadWorkflowTemplates();
    if (taskModalUsers.length === 0 || taskModalCustomers.length === 0 || 
        taskModalLeads.length === 0 || taskModalOpportunities.length === 0) {
        const [uRes, cRes, lRes, oRes] = await Promise.allSettled([
            apiRequest(`${API_BASE}/api/v1/users?page_size=100`),
            apiRequest(`${API_BASE}/api/v1/customers?page_size=100`),
            apiRequest(`${API_BASE}/api/v1/leads?page_size=100`),
            apiRequest(`${API_BASE}/api/v1/opportunities?page_size=100`)
        ]);
        if (uRes.status === 'fulfilled' && uRes.value) taskModalUsers = uRes.value.data || [];
        if (cRes.status === 'fulfilled' && cRes.value) taskModalCustomers = cRes.value.data || [];
        if (lRes.status === 'fulfilled' && lRes.value) taskModalLeads = lRes.value.data || [];
        if (oRes.status === 'fulfilled' && oRes.value) taskModalOpportunities = oRes.value.data || [];
    }
}

/**
 * updateTaskPriorityBadge: تحديث شارة لون الأولوية عند تغيير اختيار أولوية المهمة الجديدة.
 */
function updateTaskPriorityBadge(priVal) {
    const priBadge = document.getElementById('task-pri-badge');
    const priInput = document.getElementById('task-pri');
    if (priInput && priVal) priInput.value = priVal;
    if (!priBadge) return;
    const isAr = currentLang === 'ar';
    const p = (priVal || (priInput ? priInput.value : 'NORMAL') || 'NORMAL').toUpperCase();
    const colors = {
        'URGENT': { bg: '#fee2e2', text: '#b91c1c', border: '#fca5a5', ar: 'عاجلة جداً (URGENT)', en: 'Urgent' },
        'HIGH': { bg: '#ffedd5', text: '#c2410c', border: '#fdba74', ar: 'مرتفعة (HIGH)', en: 'High' },
        'NORMAL': { bg: '#e0f2fe', text: '#0369a1', border: '#bae6fd', ar: 'عادية (NORMAL)', en: 'Normal' },
        'LOW': { bg: '#f1f5f9', text: '#475569', border: '#cbd5e1', ar: 'منخفضة (LOW)', en: 'Low' }
    };
    const style = colors[p] || colors['NORMAL'];
    priBadge.style.background = style.bg;
    priBadge.style.color = style.text;
    priBadge.style.borderColor = style.border;
    priBadge.textContent = isAr ? `الأولوية المعتمدة: ${style.ar}` : `Inherited Priority: ${style.en}`;
}

/**
 * syncCascadingDropdowns: مزامنة القوائم المنسدلة المترابطة (الموظف <-> العميل <-> الطلب <-> الفرصة) ذكياً لمنع الاختيارات المتعارضة.
 */
function syncCascadingDropdowns({ agentId, custId, leadId, oppId, trigger }) {
    const agEl = agentId ? document.getElementById(agentId) : null;
    const custEl = custId ? document.getElementById(custId) : null;
    const leadEl = leadId ? document.getElementById(leadId) : null;
    const oppEl = oppId ? document.getElementById(oppId) : null;

    const isAr = currentLang === 'ar';
    let curAg = agEl ? agEl.value : '';
    let curCust = custEl ? custEl.value : '';
    let curLead = leadEl ? leadEl.value : '';
    let curOpp = oppEl ? oppEl.value : '';

    // Handle Lead selection directly
    if (trigger === 'lead') {
        if (curLead) {
            const leadObj = taskModalLeads.find(l => l.lead_id === curLead);
            if (leadObj) {
                if (leadObj.customer_id) curCust = leadObj.customer_id;
                if (leadObj.assigned_user_id) curAg = leadObj.assigned_user_id;
                if (leadObj.priority) updateTaskPriorityBadge(leadObj.priority);
            }
            // Auto-sync linked opportunity
            const matchingOpp = taskModalOpportunities.find(o => o.lead_id === curLead);
            if (matchingOpp) {
                curOpp = matchingOpp.opportunity_id;
            } else {
                curOpp = '';
            }
        } else {
            updateTaskPriorityBadge('NORMAL');
        }
    }

    // Handle Opp selection directly
    if (trigger === 'opp') {
        if (curOpp) {
            const oppObj = taskModalOpportunities.find(o => o.opportunity_id === curOpp);
            if (oppObj) {
                if (oppObj.customer_id) curCust = oppObj.customer_id;
                if (oppObj.assigned_user_id) curAg = oppObj.assigned_user_id;
                // Auto-sync linked lead
                if (oppObj.lead_id) {
                    curLead = oppObj.lead_id;
                    const leadObj = taskModalLeads.find(l => l.lead_id === oppObj.lead_id);
                    if (leadObj && leadObj.priority) {
                        updateTaskPriorityBadge(leadObj.priority);
                    }
                }
            }
        } else if (!curLead) {
            updateTaskPriorityBadge('NORMAL');
        }
    }

    // Handle Customer selection directly
    if (trigger === 'customer' && curCust) {
        const custLeads = taskModalLeads.filter(l => l.customer_id === curCust);
        const custOpps = taskModalOpportunities.filter(o => o.customer_id === curCust);
        const custAgents = new Set([
            ...custLeads.map(l => l.assigned_user_id).filter(Boolean),
            ...custOpps.map(o => o.assigned_user_id).filter(Boolean)
        ]);
        if (custAgents.size > 0 && (!curAg || !custAgents.has(curAg))) {
            curAg = Array.from(custAgents)[0];
        }
    }

    // Filter sets
    let validAgents = taskModalUsers;
    if (curCust) {
        const custLeads = taskModalLeads.filter(l => l.customer_id === curCust);
        const custOpps = taskModalOpportunities.filter(o => o.customer_id === curCust);
        const custAgentIds = new Set([
            ...custLeads.map(l => l.assigned_user_id).filter(Boolean),
            ...custOpps.map(o => o.assigned_user_id).filter(Boolean)
        ]);
        if (custAgentIds.size > 0) {
            validAgents = taskModalUsers.filter(u => custAgentIds.has(u.user_id));
        }
    }

    let validCustomers = taskModalCustomers;
    if (curAg) {
        const agLeads = taskModalLeads.filter(l => l.assigned_user_id === curAg);
        const agOpps = taskModalOpportunities.filter(o => o.assigned_user_id === curAg);
        const agCustIds = new Set([
            ...agLeads.map(l => l.customer_id).filter(Boolean),
            ...agOpps.map(o => o.customer_id).filter(Boolean)
        ]);
        validCustomers = taskModalCustomers.filter(c => agCustIds.has(c.customer_id));
    }

    let validLeads = taskModalLeads;
    if (curLead) {
        validLeads = validLeads.filter(l => l.lead_id === curLead || (curCust && l.customer_id === curCust));
    } else if (curCust) {
        validLeads = validLeads.filter(l => l.customer_id === curCust);
    }
    if (curAg && !curLead) {
        validLeads = validLeads.filter(l => l.assigned_user_id === curAg);
    }

    let validOpps = taskModalOpportunities;
    if (curLead) {
        validOpps = validOpps.filter(o => o.lead_id === curLead);
    } else if (curOpp) {
        validOpps = validOpps.filter(o => o.opportunity_id === curOpp || (curCust && o.customer_id === curCust));
    } else if (curCust) {
        validOpps = validOpps.filter(o => o.customer_id === curCust);
    }
    if (curAg && !curOpp && !curLead) {
        validOpps = validOpps.filter(o => o.assigned_user_id === curAg);
    }

    // Render Agent Dropdown
    if (agEl) {
        const prev = curAg;
        agEl.innerHTML = `<option value="">${isAr ? '-- اختر الموظف / الوكيل المكلف --' : '-- Select Assigned Agent --'}</option>` +
            validAgents.map(u => `<option value="${u.user_id}">👤 ${u.full_name} (${u.email || u.employee_no || ''})</option>`).join('');
        if (validAgents.some(u => u.user_id === prev)) {
            agEl.value = prev;
        } else if (validAgents.length === 1 && (curCust || curLead || curOpp)) {
            agEl.value = validAgents[0].user_id;
        } else {
            agEl.value = '';
        }
    }

    // Render Customer Dropdown
    if (custEl) {
        const prev = curCust;
        custEl.innerHTML = `<option value="">${isAr ? '-- اختر العميل المعني --' : '-- Select Related Customer --'}</option>` +
            validCustomers.map(c => {
                const isComp = (c.customer_type || '').toUpperCase() === 'COMPANY';
                const pName = ((c.first_name || '') + ' ' + (c.last_name || '')).trim();
                const cleanP = pName.toLowerCase() === 'new customer' ? '' : pName;
                const name = isComp ? (c.company_name || cleanP || c.customer_id) : (cleanP || c.company_name || c.customer_id);
                const extra = (isComp && c.company_name && cleanP) ? ` (المفوض: ${cleanP})` : (!isComp && c.company_name && cleanP ? ` [${c.company_name}]` : '');
                return `<option value="${c.customer_id}">👥 ${name}${extra} (${c.mobile || c.customer_id})</option>`;
            }).join('');
        if (validCustomers.some(c => c.customer_id === prev)) {
            custEl.value = prev;
        } else if (validCustomers.length === 1 && (curLead || curOpp)) {
            custEl.value = validCustomers[0].customer_id;
        } else {
            custEl.value = '';
        }
    }

    // Render Lead Dropdown
    if (leadEl) {
        const prev = curLead;
        leadEl.innerHTML = `<option value="">${isAr ? '-- اختر الطلب المرتبط (اختياري) --' : '-- Select Related Lead (Optional) --'}</option>` +
            validLeads.map(l => {
                const priTag = l.priority ? ` [${l.priority}]` : '';
                const desc = `${l.lead_id} • ${l.customer_name || 'Client'} [${l.inquiry_type || ''} - ${l.status || ''}]${priTag}`;
                return `<option value="${l.lead_id}">🎯 ${desc}</option>`;
            }).join('');
        if (validLeads.some(l => l.lead_id === prev)) {
            leadEl.value = prev;
        } else if (validLeads.length === 1 && curOpp) {
            leadEl.value = validLeads[0].lead_id;
        } else {
            leadEl.value = '';
        }
    }

    // Render Opp Dropdown
    if (oppEl) {
        const prev = curOpp;
        const defaultLabel = (curLead && validOpps.length === 0)
            ? (isAr ? '-- لا توجد فرصة بيعية مرتبطة بعد (الطلب قيد التأهيل الأولي) --' : '-- No Opportunity Linked Yet (Lead in Early Stage) --')
            : (isAr ? '-- اختر الفرصة البيعية المرتبطة (اختياري) --' : '-- Select Related Opportunity (Optional) --');

        oppEl.innerHTML = `<option value="">${defaultLabel}</option>` +
            validOpps.map(o => {
                const valStr = (o.expected_value != null && !isNaN(o.expected_value)) ? `${Number(o.expected_value).toLocaleString()} SAR` : '';
                const desc = `${o.opportunity_id} • ${o.customer_name || 'Deal'} [${o.stage} ${valStr ? '- ' + valStr : ''}]`;
                return `<option value="${o.opportunity_id}">📊 ${desc}</option>`;
            }).join('');
        if (validOpps.some(o => o.opportunity_id === prev)) {
            oppEl.value = prev;
        } else if (validOpps.length === 1 && curLead) {
            oppEl.value = validOpps[0].opportunity_id;
        } else {
            oppEl.value = '';
        }
    }

    if (agentId === 'task-agent') {
        updateTaskInsertionSummary();
    }
}

// --- Live Task Insertion & Pipeline Stage Summary Logic ---
/**
 * updateTaskInsertionSummary: تحديث ملخص السياق التشغيلي للمهمة المزمع إدراجها في مسار العمل.
 */
function updateTaskInsertionSummary() {
    const card = document.getElementById('task-insertion-summary-card');
    if (!card) return;
    const isAr = currentLang === 'ar';

    const tmplSelect = document.getElementById('task-template-select');
    const tmplId = tmplSelect ? tmplSelect.value : '';
    const tmpl = tmplId ? (window.workflowTemplatesCatalog || []).find(t => t.template_id === tmplId) : null;

    const leadSelect = document.getElementById('task-lead');
    const oppSelect = document.getElementById('task-opp');
    const custSelect = document.getElementById('task-cust');
    const agentSelect = document.getElementById('task-agent');
    const priInput = document.getElementById('task-pri');
    const dueInput = document.getElementById('task-due');

    const curLeadId = leadSelect ? leadSelect.value : '';
    const curOppId = oppSelect ? oppSelect.value : '';
    const curCustId = custSelect ? custSelect.value : '';
    const curAgentId = agentSelect ? agentSelect.value : '';

    const leadObj = curLeadId ? taskModalLeads.find(l => l.lead_id === curLeadId) : null;
    const oppObj = curOppId ? taskModalOpportunities.find(o => o.opportunity_id === curOppId) : null;
    const custObj = curCustId ? taskModalCustomers.find(c => c.customer_id === curCustId) : null;
    const agentObj = curAgentId ? taskModalUsers.find(u => u.user_id === curAgentId) : null;

    const badgeEl = document.getElementById('summary-stage-badge');
    const detailsEl = document.getElementById('summary-card-details');
    const alertEl = document.getElementById('summary-card-route-alert');

    // 1. Determine Pipeline Level
    let levelTitle = '';
    let alertMsg = '';
    let badgeBg = '#e0f2fe';
    let badgeColor = '#0369a1';

    if (curOppId) {
        levelTitle = isAr ? 'مسار الصفقات النشطة (Opportunity Pipeline)' : 'Active Opportunity Pipeline';
        badgeBg = '#dcfce7';
        badgeColor = '#15803d';
        alertMsg = isAr 
            ? `📊 <b>مستوى الصفقة:</b> هذه المهمة مرتبطة بالصفقة <b style="color:#15803d;">${curOppId}</b> (${oppObj ? oppObj.stage : 'Deal Stage'}). أي مخرجات أو قرارات ستحدث مرحلة الصفقة في الـ Pipeline مباشرة.`
            : `📊 <b>Opportunity Level:</b> Linked to Deal <b>${curOppId}</b> (${oppObj ? oppObj.stage : ''}). Outcomes will advance pipeline stages directly.`;
    } else if (curLeadId) {
        levelTitle = isAr ? 'مسار الاستقبال والتوجيه الأولي (Lead Level)' : 'Lead Intake & Routing Level';
        badgeBg = '#e0f2fe';
        badgeColor = '#0369a1';
        alertMsg = isAr
            ? `🎯 <b>مستوى الطلب الأولي:</b> الطلب <b style="color:#0284c7;">${curLeadId}</b> في مرحلة الاستقبال أو التأهيل (لم يتحول إلى صفقة بيعية بعد). <u>خانة الفرصة البيعية فارغة بشكل سليم ومطابق للنظام</u>، وستتولد الفرصة تلقائياً فور نجاح التأهيل (QUALIFIED).`
            : `🎯 <b>Lead Stage:</b> Lead <b>${curLeadId}</b> is in intake/qualification. <u>Opportunity is correctly empty</u> and will auto-generate once qualified.`;
    } else {
        levelTitle = isAr ? 'مهمة حرة عامة (Ad-Hoc Task)' : 'General Ad-Hoc Task';
        badgeBg = '#f1f5f9';
        badgeColor = '#475569';
        alertMsg = isAr
            ? `📋 <b>مهمة عامة:</b> لم يتم ربط المهمة بطلب أو فرصة محددة. يوصى بربطها بالطلب أو العميل لتتبعها في سجل المعاملات.`
            : `📋 <b>General Task:</b> Not linked to a specific lead or opportunity.`;
    }

    if (badgeEl) {
        badgeEl.textContent = levelTitle;
        badgeEl.style.background = badgeBg;
        badgeEl.style.color = badgeColor;
    }

    if (alertEl) {
        alertEl.innerHTML = alertMsg;
    }

    // 2. Build summary grid items
    const items = [];
    
    // Template & Task Name
    const tmplTitle = tmpl ? (isAr ? tmpl.standard_title_ar : tmpl.standard_title_en) : (document.getElementById('task-title')?.value || (isAr ? 'مهمة مخصصة' : 'Custom Task'));
    items.push(`<div>📋 <b>${isAr ? 'المهمة المعتمدة: ' : 'Task Template: '}</b><span style="font-weight:700; color:#0f172a;">${tmplTitle}</span> ${tmpl ? `<small style="font-family:monospace; color:#64748b;">(${tmpl.template_id})</small>` : ''}</div>`);

    // Assigned To
    const agentName = agentObj ? agentObj.full_name : (isAr ? 'غير محدد بعد' : 'Unassigned');
    const ownerRole = tmpl?.owner_role ? ` [${tmpl.owner_role}]` : '';
    items.push(`<div>👤 <b>${isAr ? 'المسؤول المكلف: ' : 'Assigned Agent: '}</b><span style="color:#0369a1; font-weight:600;">${agentName}${ownerRole}</span></div>`);

    // Related Customer
    const custName = custObj
        ? ((custObj.customer_type === 'COMPANY' && custObj.company_name)
            ? custObj.company_name
            : ((((custObj.first_name || '') + ' ' + (custObj.last_name || '')).trim()) || custObj.company_name))
        : (leadObj?.customer_name || (isAr ? 'غير محدد' : 'None'));
    items.push(`<div>👥 <b>${isAr ? 'العميل: ' : 'Customer: '}</b><span>${custName}</span></div>`);

    // Priority & Due
    const priVal = priInput ? priInput.value : 'NORMAL';
    const dueVal = dueInput && dueInput.value ? dueInput.value.replace('T', ' ') : '—';
    items.push(`<div>⚡ <b>${isAr ? 'الأولوية: ' : 'Priority: '}</b><span style="font-weight:700;">${priVal}</span> (${isAr ? 'موروثة من الطلب' : 'Inherited'}) • ⏰ <b>${isAr ? 'الاستحقاق: ' : 'Due: '}</b><span>${dueVal}</span></div>`);

    // Next step in workflow
    if (tmpl?.next_template_id) {
        const nextTmpl = (window.workflowTemplatesCatalog || []).find(t => t.template_id === tmpl.next_template_id);
        const nextTitle = nextTmpl ? (isAr ? nextTmpl.standard_title_ar : nextTmpl.standard_title_en) : tmpl.next_template_id;
        items.push(`<div style="grid-column: 1 / -1; color:#15803d;">➡️ <b>${isAr ? 'الخطوة التالية التلقائية عند الإنجاز: ' : 'Next Step on Completion: '}</b><span style="font-weight:600;">${nextTitle}</span></div>`);
    }

    const replacePrev = document.getElementById('task-replace-previous')?.value === 'true';
    const parentId = document.getElementById('task-parent-id')?.value;
    if (replacePrev && parentId) {
        items.push(`<div style="grid-column: 1 / -1; color:#b91c1c; background:#fef2f2; padding:4px 8px; border-radius:4px; border:1px solid #fecaca; font-size:0.85em;">🗑️ <b>${isAr ? 'تأكيد المسار: ' : 'Workflow Override: '}</b><span>${isAr ? 'سيتم حذف المهمة السابقة غير المنجزة (' + parentId + ') واستبدالها بهذه المهمة بالمسار' : 'Previous uncompleted task (' + parentId + ') will be deleted & replaced by this task'}</span></div>`);
    }

    if (detailsEl) {
        detailsEl.innerHTML = items.join('');
    }
}

// --- Task Modal Handlers ---
/**
 * onTaskAgentChange: مزامنة قوائم نافذة المهمة الجديدة عند تغيير الموظف المكلف.
 */
function onTaskAgentChange() {
    syncCascadingDropdowns({ agentId: 'task-agent', custId: 'task-cust', leadId: 'task-lead', oppId: 'task-opp', trigger: 'agent' });
}
/**
 * onTaskCustomerChange: مزامنة الطلبات والفرص التابعة للعميل المختار في نافذة المهمة الجديدة.
 */
function onTaskCustomerChange() {
    syncCascadingDropdowns({ agentId: 'task-agent', custId: 'task-cust', leadId: 'task-lead', oppId: 'task-opp', trigger: 'customer' });
}
/**
 * onTaskLeadChange: تعبئة العميل والموظف والفرصة تلقائياً عند اختيار طلب في نافذة المهمة الجديدة.
 */
function onTaskLeadChange() {
    syncCascadingDropdowns({ agentId: 'task-agent', custId: 'task-cust', leadId: 'task-lead', oppId: 'task-opp', trigger: 'lead' });
}
/**
 * onTaskOppChange: تعبئة العميل والطلب والموظف تلقائياً عند اختيار فرصة في نافذة المهمة الجديدة.
 */
function onTaskOppChange() {
    syncCascadingDropdowns({ agentId: 'task-agent', custId: 'task-cust', leadId: 'task-lead', oppId: 'task-opp', trigger: 'opp' });
}

// --- Activity Modal Handlers ---
/**
 * onActAgentChange: مزامنة قوائم نافذة النشاط الجديد عند تغيير الموظف.
 */
function onActAgentChange() {
    syncCascadingDropdowns({ agentId: 'act-agent', custId: 'act-cust', leadId: 'act-lead', oppId: 'act-opp', trigger: 'agent' });
}
/**
 * onActCustomerChange: مزامنة قوائم نافذة النشاط الجديد عند تغيير العميل.
 */
function onActCustomerChange() {
    syncCascadingDropdowns({ agentId: 'act-agent', custId: 'act-cust', leadId: 'act-lead', oppId: 'act-opp', trigger: 'customer' });
}
/**
 * onActLeadChange: مزامنة قوائم نافذة النشاط الجديد عند تغيير الطلب.
 */
function onActLeadChange() {
    syncCascadingDropdowns({ agentId: 'act-agent', custId: 'act-cust', leadId: 'act-lead', oppId: 'act-opp', trigger: 'lead' });
}
/**
 * onActOppChange: مزامنة قوائم نافذة النشاط الجديد عند تغيير الفرصة.
 */
function onActOppChange() {
    syncCascadingDropdowns({ agentId: 'act-agent', custId: 'act-cust', leadId: 'act-lead', oppId: 'act-opp', trigger: 'opp' });
}


// --- Task Row Selection & Highlighting State ---
window.selectedTaskId = null;
window.selectedTask = null;
window.currentTaskModalContext = null;

/**
 * selectTaskRow: تحديد صف مهمة في الجدول وتفعيل شريط الإجراءات السريعة لإدراج مهمة تابعة في نفس السياق.
 */
function selectTaskRow(taskId, event) {
    const task = (tasksData || []).find(t => t.task_id === taskId);
    if (!task) return;

    window.selectedTaskId = taskId;
    window.selectedTask = task;

    // Highlight row in table
    document.querySelectorAll('.task-row').forEach(r => r.classList.remove('selected-task-row'));
    const row = document.getElementById(`task-row-${taskId}`);
    if (row) row.classList.add('selected-task-row');

    // Update toolbar button
    const mainInsertBtn = document.getElementById('btn-insert-workflow-task');
    if (mainInsertBtn) {
        const isAr = currentLang === 'ar';
        mainInsertBtn.innerHTML = `➕ ${isAr ? 'إدراج مهمة للمسار' : 'Insert Task in Workflow'} <span style="font-size:0.78em; opacity:0.9; background:#bae6fd; color:#0369a1; padding:2px 6px; border-radius:4px;">${task.task_id}</span>`;
        mainInsertBtn.style.background = '#e0f2fe';
    }

    // Update Banner
    updateSelectedTaskBanner(task);
}

/**
 * clearSelectedTaskRow: إلغاء تحديد صف المهمة المختار وإخفاء شريط التحديد.
 */
function clearSelectedTaskRow() {
    window.selectedTaskId = null;
    window.selectedTask = null;
    document.querySelectorAll('.task-row').forEach(r => r.classList.remove('selected-task-row'));
    const banner = document.getElementById('selected-task-banner');
    if (banner) banner.style.display = 'none';
    const compBtn = document.getElementById('sel-banner-completion-btn');
    if (compBtn) compBtn.style.display = 'none';
    const mainInsertBtn = document.getElementById('btn-insert-workflow-task');
    if (mainInsertBtn) {
        const isAr = currentLang === 'ar';
        mainInsertBtn.innerHTML = `➕ ${isAr ? 'إدراج مهمة للمسار' : 'Insert Task in Workflow'}`;
        mainInsertBtn.style.background = '';
    }
}

/**
 * updateSelectedTaskBanner: تحديث شريط المهمة المحددة ببيانات العميل والطلب وزر إدراج مهمة مرتبطة.
 */
function updateSelectedTaskBanner(task) {
    const banner = document.getElementById('selected-task-banner');
    if (!banner || !task) return;
    const isAr = currentLang === 'ar';
    const displayTitle = getLocalizedTaskTitle(task.title, task.template_id);

    const titleEl = document.getElementById('sel-banner-title');
    if (titleEl) {
        titleEl.innerHTML = `📌 <b>${isAr ? 'المهمة المحددة: ' : 'Selected Task: '}</b><span style="font-family:monospace; background:#e0f2fe; padding:2px 6px; border-radius:4px; color:#0369a1; font-weight:700;">${task.task_id}</span> — <span>${displayTitle}</span>`;
    }

    const inqEl = document.getElementById('sel-banner-inq');
    if (inqEl) {
        const rawInq = (task.inquiry_type || '').toUpperCase();
        if (rawInq === 'RENT') {
            inqEl.className = 'badge badge-completed';
            inqEl.textContent = isAr ? '🔑 إيجار' : 'Rent';
            inqEl.style.display = 'inline-block';
        } else if (rawInq === 'INVEST' || rawInq === 'INVESTMENT') {
            inqEl.className = 'badge';
            inqEl.style.background = '#f5f3ff';
            inqEl.style.color = '#6d28d9';
            inqEl.textContent = isAr ? '💼 استثمار' : 'Invest';
            inqEl.style.display = 'inline-block';
        } else if (rawInq === 'BUY' || rawInq === 'SALE') {
            inqEl.className = 'badge badge-open';
            inqEl.textContent = isAr ? '🏠 شراء / بيع' : 'Buy/Sale';
            inqEl.style.display = 'inline-block';
        } else {
            inqEl.style.display = 'none';
        }
    }

    const detEl = document.getElementById('sel-banner-details');
    if (detEl) {
        const parts = [];
        if (task.customer_name) parts.push(`👥 <b>${isAr ? 'العميل: ' : 'Customer: '}</b>${task.customer_name}`);
        if (task.lead_id) parts.push(`🎯 <b>Lead: </b><a href="leads.html?search=${encodeURIComponent(task.lead_id)}" style="color:#0284c7; text-decoration:none; font-weight:700;">${task.lead_id}</a>`);
        if (task.opportunity_id) parts.push(`📊 <b>Opp: </b><a href="sales.html?opportunity_id=${encodeURIComponent(task.opportunity_id)}" style="color:#16a34a; text-decoration:none; font-weight:700;">${task.opportunity_id}</a>`);
        if (task.assigned_user_name) parts.push(`👤 <b>${isAr ? 'المسؤول: ' : 'Agent: '}</b>${task.assigned_user_name}`);
        if (task.lead_budget_max) parts.push(`💰 <b>${isAr ? 'الميزانية: ' : 'Budget: '}</b>${Number(task.lead_budget_max).toLocaleString()} SAR`);
        else if (task.opp_expected_value) parts.push(`💰 <b>${isAr ? 'القيمة المتوقعة: ' : 'Expected Value: '}</b>${Number(task.opp_expected_value).toLocaleString()} SAR`);
        detEl.innerHTML = parts.join(' • ');
    }

    const btnText = document.getElementById('sel-banner-btn-text');
    if (btnText) {
        btnText.textContent = isAr ? `إدراج مهمة للمسار (${task.task_id})` : `Insert Workflow Task (${task.task_id})`;
    }

    const compBtn = document.getElementById('sel-banner-completion-btn');
    if (compBtn) {
        if (task.status === 'COMPLETED') {
            compBtn.style.display = 'inline-flex';
            const compText = document.getElementById('sel-banner-completion-text');
            if (compText) compText.textContent = isAr ? '👁️ بيانات الإنجاز والمدخلات' : '👁️ Completion Inputs';
        } else {
            compBtn.style.display = 'none';
        }
    }

    banner.style.display = 'flex';
}

/**
 * viewTaskCompletionDetails: فتح نافذة التقرير التفصيلي لمهمة مكتملة أو ملغاة مع عرض كافة مدخلات الإنجاز والوثائق المرتبطة.
 */
async function viewTaskCompletionDetails(taskId) {
    if (!taskId) return;
    openModal('modal-task-completion-detail');
    const titleEl = document.getElementById('task-completion-title');
    const subtitleEl = document.getElementById('task-completion-subtitle');
    const bodyEl = document.getElementById('task-completion-body');
    const isAr = currentLang === 'ar';

    bodyEl.innerHTML = `<div style="text-align:center; padding: 40px; color:#64748b;"><span style="font-size: 2em; display:block; margin-bottom:10px;">⏳</span>${isAr ? 'جاري استرجاع بيانات ومدخلات المهمة المعتمدة...' : 'Loading task completion details...'}</div>`;

    try {
        const res = await apiRequest(`${API_BASE}/api/v1/tasks/${taskId}/completion-details`);
        if (!res || !res.data) {
            bodyEl.innerHTML = `<div style="text-align:center; padding: 30px; color:#ef4444;">${isAr ? 'تعذر جلب تفاصيل إنجاز المهمة' : 'Failed to load task details'}</div>`;
            return;
        }

        const { task, activity, documents, tenancy, contract, installments, viewing, offer, commission } = res.data;
        const displayTitle = getLocalizedTaskTitle(task.title, task.template_id);
        titleEl.textContent = `${displayTitle} (${task.task_id})`;
        subtitleEl.textContent = isAr ? `مهمة مكتملة وموثقة — المنفذ: ${activity?.agent_name || task.assigned_user_name || 'النظام'}` : `Completed Task Details — By ${activity?.agent_name || task.assigned_user_name || 'System'}`;

        let html = '';

        // 1. Meta / Status Bar
        html += `
            <div style="background: #ffffff; border: 1px solid #e2e8f0; border-radius: 8px; padding: 14px; margin-bottom: 16px; display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 12px; box-shadow: 0 1px 3px rgba(0,0,0,0.05);">
                <div>
                    <div style="font-size: 0.75em; color: #64748b; font-weight: 600;">${isAr ? 'الحالة العامة' : 'Status'}</div>
                    <div style="margin-top: 2px;"><span class="badge badge-completed">${isAr ? '✔ مكتملة ومعتمدة' : 'COMPLETED'}</span></div>
                </div>
                <div>
                    <div style="font-size: 0.75em; color: #64748b; font-weight: 600;">${isAr ? 'تاريخ وساعة الإنجاز' : 'Completed At'}</div>
                    <div style="font-weight: 700; color: #1e293b; margin-top: 2px;">📅 ${task.completed_at ? new Date(task.completed_at).toLocaleString('ar-SA') : (activity?.completed_at ? new Date(activity.completed_at).toLocaleString('ar-SA') : 'N/A')}</div>
                </div>
                <div>
                    <div style="font-size: 0.75em; color: #64748b; font-weight: 600;">${isAr ? 'الوسيط / الموظف المنفذ' : 'Executed By'}</div>
                    <div style="font-weight: 700; color: #0284c7; margin-top: 2px;">👤 ${activity?.agent_name || task.assigned_user_name || 'N/A'}</div>
                </div>
                <div>
                    <div style="font-size: 0.75em; color: #64748b; font-weight: 600;">${isAr ? 'العميل المرتبط' : 'Customer'}</div>
                    <div style="font-weight: 700; color: #1e293b; margin-top: 2px;">👥 ${task.customer_name || 'N/A'}</div>
                </div>
                ${task.lead_id ? `
                <div>
                    <div style="font-size: 0.75em; color: #64748b; font-weight: 600;">${isAr ? 'معرف الطلب (Lead)' : 'Lead ID'}</div>
                    <div style="margin-top: 2px;"><a href="leads.html?search=${encodeURIComponent(task.lead_id)}" target="_blank" style="color: #0284c7; text-decoration: none; font-weight: 700;">🎯 ${task.lead_id}</a></div>
                </div>` : ''}
                ${task.opportunity_id ? `
                <div>
                    <div style="font-size: 0.75em; color: #64748b; font-weight: 600;">${isAr ? 'معرف الصفقة (Opp)' : 'Opportunity ID'}</div>
                    <div style="margin-top: 2px;"><a href="sales.html?opportunity_id=${encodeURIComponent(task.opportunity_id)}" target="_blank" style="color: #16a34a; text-decoration: none; font-weight: 700;">📊 ${task.opportunity_id}</a></div>
                </div>` : ''}
            </div>
        `;

        // 2. Activity / Result Log & Approved Outcome Inputs
        const cp = task.completion_payload || res.data.completion_payload || {};
        const outcomeCode = task.outcome || cp.outcome || activity?.outcome;
        const taskNotes = task.notes || cp.notes || activity?.description;

        if (activity || outcomeCode || taskNotes || (cp && Object.keys(cp).length > 0)) {
            let outcomeSpecificHtml = '';

            // A. Callback datetime (e.g. for CALLBACK_REQUESTED, UNREACHABLE)
            if (cp.callback_at || activity?.scheduled_at) {
                const cbTime = cp.callback_at || activity?.scheduled_at;
                outcomeSpecificHtml += `
                    <div style="background: #f0f9ff; border: 1px solid #bae6fd; border-radius: 6px; padding: 10px 14px; margin-top: 10px; display: flex; align-items: center; gap: 10px;">
                        <span style="font-size: 1.3em;">📅</span>
                        <div>
                            <div style="font-size: 0.75em; color: #0369a1; font-weight: 700;">${isAr ? 'موعد وتوقيت معاودة الاتصال المحدد:' : 'Scheduled Callback Appointment:'}</div>
                            <div style="font-weight: 800; color: #0c4a6e; font-size: 0.95em; margin-top: 2px;">
                                ${new Date(cbTime).toLocaleString('ar-SA')}
                            </div>
                        </div>
                    </div>
                `;
            }

            // B. Lead Qualification parameters (e.g. for CONTACTED_QUALIFIED / QUALIFIED)
            const qualFields = [];
            if (cp.priority) {
                const prioBadge = cp.priority === 'HIGH' ? 'badge-urgent' : (cp.priority === 'MEDIUM' ? 'badge-open' : 'badge-completed');
                qualFields.push(`<div><b>${isAr ? 'أولوية الطلب:' : 'Lead Priority:'}</b> <span class="badge ${prioBadge}">${cp.priority}</span></div>`);
            }
            if (cp.budget_min != null || cp.budget_max != null) {
                const bMinStr = cp.budget_min != null ? Number(cp.budget_min).toLocaleString() : '0';
                const bMaxStr = cp.budget_max != null ? Number(cp.budget_max).toLocaleString() : (isAr ? 'مفتوح' : 'Open');
                qualFields.push(`<div><b>${isAr ? 'نطاق الميزانية:' : 'Budget Range:'}</b> <span style="font-weight: 700; color: #15803d;">${bMinStr} - ${bMaxStr} ${isAr ? 'ر.س' : 'SAR'}</span></div>`);
            }
            if (cp.inquiry_type) qualFields.push(`<div><b>${isAr ? 'نوع الطلب:' : 'Inquiry Type:'}</b> <span style="font-weight:600;">${cp.inquiry_type}</span></div>`);
            if (cp.preferred_property_type_id) qualFields.push(`<div><b>${isAr ? 'نوع العقار المفضل:' : 'Property Type:'}</b> ${cp.preferred_property_type_id}</div>`);
            if (cp.preferred_city_id) qualFields.push(`<div><b>${isAr ? 'المدينة المفضلة:' : 'City:'}</b> ${cp.preferred_city_id}</div>`);
            if (cp.bedrooms_min) qualFields.push(`<div><b>${isAr ? 'الحد الأدنى للغرف:' : 'Min Bedrooms:'}</b> ${cp.bedrooms_min}</div>`);
            if (cp.area_min_sqm) qualFields.push(`<div><b>${isAr ? 'المساحة الدنيا:' : 'Min Area:'}</b> ${cp.area_min_sqm} م²</div>`);
            if (cp.floor_no) qualFields.push(`<div><b>${isAr ? 'الدور المفضل:' : 'Floor:'}</b> ${cp.floor_no}</div>`);
            if (cp.bathrooms_min) qualFields.push(`<div><b>${isAr ? 'دورات المياه:' : 'Bathrooms:'}</b> ${cp.bathrooms_min}</div>`);
            if (cp.parking_spaces) qualFields.push(`<div><b>${isAr ? 'المواقف:' : 'Parking:'}</b> ${cp.parking_spaces}</div>`);
            if (cp.orientation) qualFields.push(`<div><b>${isAr ? 'الواجهة:' : 'Orientation:'}</b> ${cp.orientation}</div>`);

            if (qualFields.length > 0) {
                outcomeSpecificHtml += `
                    <div style="background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 6px; padding: 12px 14px; margin-top: 10px;">
                        <div style="font-weight: 700; color: #1e293b; font-size: 0.88em; margin-bottom: 8px; display: flex; align-items: center; gap: 6px;">
                            <span>🎯</span> <span>${isAr ? 'بيانات ومعايير التأهيل المعتمدة:' : 'Approved Qualification Parameters:'}</span>
                        </div>
                        <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 8px; font-size: 0.85em;">
                            ${qualFields.join('')}
                        </div>
                    </div>
                `;
            }

            // C. Assignment data (e.g. for TASK_LEAD_ASSIGN)
            if (cp.assigned_user_id || cp.branch_id) {
                outcomeSpecificHtml += `
                    <div style="background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 6px; padding: 10px 14px; margin-top: 10px; display: flex; align-items: center; gap: 10px;">
                        <span style="font-size: 1.2em;">👤</span>
                        <div>
                            <div style="font-size: 0.75em; color: #64748b; font-weight: 600;">${isAr ? 'بيانات التوجيه والتعيين:' : 'Routing & Assignment:'}</div>
                            <div style="font-weight: 700; color: #0284c7; margin-top: 2px;">
                                ${cp.assigned_user_id ? `<b>${isAr ? 'الوسيط:' : 'Agent:'}</b> ${cp.assigned_user_id}` : ''}
                                ${cp.branch_id ? ` • <b>${isAr ? 'الفرع:' : 'Branch:'}</b> ${cp.branch_id}` : ''}
                            </div>
                        </div>
                    </div>
                `;
            }

            // D. Matched Units (e.g. for TASK_MATCH_PROPERTIES)
            if (cp.unit_ids && Array.isArray(cp.unit_ids) && cp.unit_ids.length > 0) {
                outcomeSpecificHtml += `
                    <div style="background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 6px; padding: 10px 14px; margin-top: 10px;">
                        <div style="font-size: 0.75em; color: #64748b; font-weight: 600; margin-bottom: 6px;">${isAr ? 'الوحدات العقارية المطابقة المرشحة:' : 'Matched Property Units:'}</div>
                        <div style="display: flex; gap: 6px; flex-wrap: wrap;">
                            ${cp.unit_ids.map(uid => `<span style="font-family: monospace; font-weight: 700; background: #eff6ff; color: #1d4ed8; padding: 2px 8px; border-radius: 4px; border: 1px solid #bfdbfe;">🏢 ${uid}</span>`).join('')}
                        </div>
                    </div>
                `;
            }

            // E. Concessions & Special Approval Justifications (e.g. for REQUIRES_APPROVAL)
            if (cp.approval_justification || cp.concession_types || cp.negotiated_price) {
                outcomeSpecificHtml += `
                    <div style="background: #fffbeb; border: 1px solid #fde68a; border-radius: 6px; padding: 12px 14px; margin-top: 10px;">
                        <div style="font-weight: 700; color: #92400e; font-size: 0.88em; margin-bottom: 6px; display: flex; align-items: center; gap: 6px;">
                            <span>⚖️</span> <span>${isAr ? 'شروط التسهيلات ومبررات الاعتماد الإداري:' : 'Concessions & Approval Justification:'}</span>
                        </div>
                        <div style="font-size: 0.85em; color: #78350f; line-height: 1.5;">
                            ${cp.negotiated_price ? `<div><b>${isAr ? 'السعر المتفاوض عليه:' : 'Negotiated Price:'}</b> <span style="font-weight:700;">${Number(cp.negotiated_price).toLocaleString()} SAR</span></div>` : ''}
                            ${cp.concession_types ? `<div><b>${isAr ? 'نوع التسهيلات:' : 'Concessions:'}</b> ${Array.isArray(cp.concession_types) ? cp.concession_types.join(', ') : cp.concession_types}</div>` : ''}
                            ${cp.approval_justification ? `<div style="margin-top: 4px;"><b>${isAr ? 'التبرير:' : 'Justification:'}</b> ${cp.approval_justification}</div>` : ''}
                        </div>
                    </div>
                `;
            }

            html += `
                <div style="background: #ffffff; border: 1px solid #bbf7d0; border-right: 4px solid #10b981; border-radius: 8px; padding: 16px; margin-bottom: 16px; box-shadow: 0 1px 3px rgba(0,0,0,0.05);">
                    <h4 style="margin: 0 0 10px 0; color: #065f46; font-size: 0.95em; display: flex; align-items: center; gap: 8px;">
                        <span>📋</span> <span>${isAr ? 'بيانات التوثيق وسجل إنجاز النشاط' : 'Execution Activity Log'}</span>
                    </h4>
                    ${activity?.subject ? `<div style="font-weight: 700; color: #1e293b; margin-bottom: 6px;">${activity.subject}</div>` : ''}
                    ${activity?.description ? `<div style="background: #f0fdf4; border: 1px solid #dcfce7; border-radius: 6px; padding: 10px 14px; color: #166534; font-size: 0.9em; line-height: 1.6; margin-bottom: 10px;">${activity.description}</div>` : ''}
                    ${outcomeCode ? `<div><b>${isAr ? 'النتيجة المعتمدة:' : 'Outcome:'}</b> <span class="badge badge-completed">⭐ ${outcomeCode}</span></div>` : ''}
                    ${taskNotes ? `<div style="margin-top: 6px;"><b>${isAr ? 'ملاحظات الإنجاز:' : 'Notes:'}</b> <span style="color:#475569;">${taskNotes}</span></div>` : ''}
                    ${outcomeSpecificHtml}
                </div>
            `;
        }

        // 3. Tenancy & Contract Details (if present)
        if (tenancy || contract) {
            const rentVal = tenancy?.rent_amount || contract?.amount || 0;
            const freq = tenancy?.payment_frequency || 'ANNUAL';
            const freqLabel = (freq === 'SEMI_ANNUAL') ? (isAr ? 'نصف سنوي (دفعتان)' : 'Semi-Annual (2 Installments)') :
                              (freq === 'QUARTERLY') ? (isAr ? 'ربع سنوي (4 دفعات)' : 'Quarterly (4 Installments)') :
                              (freq === 'MONTHLY') ? (isAr ? 'شهري (12 دفعة)' : 'Monthly (12 Installments)') :
                              (isAr ? 'سنوي (دفعة واحدة)' : 'Annual (1 Installment)');

            html += `
                <div style="background: #ffffff; border: 1.5px solid #93c5fd; border-radius: 8px; padding: 16px; margin-bottom: 16px; box-shadow: 0 1px 3px rgba(0,0,0,0.05);">
                    <h4 style="margin: 0 0 14px 0; color: #1e40af; font-size: 0.98em; display: flex; align-items: center; justify-content: space-between; border-bottom: 1px solid #e2e8f0; padding-bottom: 8px; flex-wrap:wrap; gap:8px;">
                        <span style="display:flex; align-items:center; gap:8px;">
                            <span>📑</span> <span>${isAr ? 'البيانات المالية والتعاقدية المعتمدة للعقد' : 'Approved Contract Terms'}</span>
                        </span>
                        <span style="font-size:0.85em; font-family:monospace; background:#eff6ff; color:#1d4ed8; padding:3px 8px; border-radius:4px; font-weight:700;">
                            ${contract?.contract_number || tenancy?.ejar_contract_number || 'TEN-CONTRACT'}
                        </span>
                    </h4>

                    <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 12px; margin-bottom: 14px;">
                        <div style="background:#f8fafc; padding:8px 12px; border-radius:6px; border:1px solid #e2e8f0;">
                            <div style="font-size:0.75em; color:#64748b;">${isAr ? 'القيمة الإجمالية للعقد' : 'Contract / Rent Amount'}</div>
                            <div style="font-size:1.15em; font-weight:800; color:#15803d; margin-top:2px;">${Number(rentVal).toLocaleString()} <span style="font-size:0.75em;">ر.س</span></div>
                        </div>
                        <div style="background:#f8fafc; padding:8px 12px; border-radius:6px; border:1px solid #e2e8f0;">
                            <div style="font-size:0.75em; color:#64748b;">${isAr ? 'نمط الدفعات والأقساط' : 'Payment Frequency'}</div>
                            <div style="font-size:0.95em; font-weight:700; color:#1e293b; margin-top:2px;">📅 ${freqLabel}</div>
                        </div>
                        <div style="background:#f8fafc; padding:8px 12px; border-radius:6px; border:1px solid #e2e8f0;">
                            <div style="font-size:0.75em; color:#64748b;">${isAr ? 'تاريخ بداية العقد' : 'Start Date'}</div>
                            <div style="font-size:0.95em; font-weight:700; color:#1e293b; margin-top:2px;">🛫 ${tenancy?.start_date || contract?.start_date || 'N/A'}</div>
                        </div>
                        <div style="background:#f8fafc; padding:8px 12px; border-radius:6px; border:1px solid #e2e8f0;">
                            <div style="font-size:0.75em; color:#64748b;">${isAr ? 'تاريخ نهاية العقد' : 'End Date'}</div>
                            <div style="font-size:0.95em; font-weight:700; color:#1e293b; margin-top:2px;">🏁 ${tenancy?.end_date || contract?.end_date || 'N/A'}</div>
                        </div>
                    </div>

                    <!-- Bank Account Info -->
                    ${(tenancy?.bank_name || tenancy?.bank_iban || contract?.bank_name || contract?.bank_iban) ? `
                    <div style="background: #eff6ff; border: 1px solid #bfdbfe; border-radius: 8px; padding: 12px 14px; margin-bottom: 12px;">
                        <div style="font-weight: 700; color: #1e40af; margin-bottom: 6px; display: flex; align-items: center; gap: 6px;">
                            <span>🏦</span> <span>${isAr ? 'بيانات الحساب البنكي لتحويل المستحقات:' : 'Bank Account Details:'}</span>
                        </div>
                        <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 8px; font-size: 0.88em;">
                            <div><b>${isAr ? 'اسم البنك:' : 'Bank:'}</b> ${tenancy?.bank_name || contract?.bank_name || 'N/A'}</div>
                            <div><b>${isAr ? 'المستفيد:' : 'Beneficiary:'}</b> ${tenancy?.bank_beneficiary || contract?.bank_beneficiary || 'N/A'}</div>
                            <div style="grid-column: 1 / -1;">
                                <b>${isAr ? 'رقم الآيبان (IBAN):' : 'IBAN:'}</b> 
                                <span style="font-family: monospace; font-weight: 700; background: #ffffff; padding: 3px 8px; border-radius: 4px; border: 1px solid #93c5fd; color: #1d4ed8; letter-spacing: 0.5px;">${tenancy?.bank_iban || contract?.bank_iban || 'N/A'}</span>
                            </div>
                        </div>
                    </div>` : ''}

                    <!-- Maintenance Terms -->
                    ${(tenancy?.maintenance_terms || contract?.maintenance_terms) ? `
                    <div style="background: #fffbeb; border: 1px solid #fde68a; border-radius: 8px; padding: 12px 14px; margin-bottom: 12px;">
                        <div style="font-weight: 700; color: #92400e; margin-bottom: 4px; display: flex; align-items: center; gap: 6px;">
                            <span>🛠️</span> <span>${isAr ? 'شروط ومعيار الصيانة المعتمد (وفق شبكة إيجار):' : 'Maintenance Terms:'}</span>
                        </div>
                        <div style="color: #78350f; font-size: 0.88em; line-height: 1.5;">${tenancy?.maintenance_terms || contract?.maintenance_terms}</div>
                    </div>` : ''}

                    <!-- Notes / Special Conditions -->
                    ${(tenancy?.notes || contract?.notes) ? `
                    <div style="background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 8px; padding: 12px 14px;">
                        <div style="font-weight: 700; color: #334155; margin-bottom: 4px; display: flex; align-items: center; gap: 6px;">
                            <span>📝</span> <span>${isAr ? 'الشروط والملاحظات الخاصة بالعقد:' : 'Special Notes & Terms:'}</span>
                        </div>
                        <div style="color: #475569; font-size: 0.88em; line-height: 1.5;">${tenancy?.notes || contract?.notes}</div>
                    </div>` : ''}
                </div>
            `;
        }

        // 4. Installments Schedule
        if (installments && installments.length > 0) {
            html += `
                <div style="background: #ffffff; border: 1px solid #e2e8f0; border-radius: 8px; padding: 16px; margin-bottom: 16px; box-shadow: 0 1px 3px rgba(0,0,0,0.05);">
                    <h4 style="margin: 0 0 12px 0; color: #0f172a; font-size: 0.95em; display: flex; align-items: center; gap: 8px;">
                        <span>🗓️</span> <span>${isAr ? 'جدول الدفعات والأقساط المستحقة المتولدة' : 'Generated Rent Installments'}</span>
                        <span style="font-size:0.75em; background:#e2e8f0; color:#475569; padding:2px 6px; border-radius:4px;">${installments.length} ${isAr ? 'دفعات' : 'Installments'}</span>
                    </h4>
                    <div class="table-responsive">
                        <table style="width: 100%; font-size: 0.85em; border-collapse: collapse;">
                            <thead>
                                <tr style="background: #f1f5f9; text-align: start;">
                                    <th style="padding: 8px 10px; border-bottom: 1px solid #cbd5e1;">#</th>
                                    <th style="padding: 8px 10px; border-bottom: 1px solid #cbd5e1;">${isAr ? 'المعرف' : 'ID'}</th>
                                    <th style="padding: 8px 10px; border-bottom: 1px solid #cbd5e1;">${isAr ? 'تاريخ الاستحقاق' : 'Due Date'}</th>
                                    <th style="padding: 8px 10px; border-bottom: 1px solid #cbd5e1;">${isAr ? 'المبلغ المستحق (ر.س)' : 'Due Amount (SAR)'}</th>
                                    <th style="padding: 8px 10px; border-bottom: 1px solid #cbd5e1;">${isAr ? 'المسدد' : 'Paid Amount'}</th>
                                    <th style="padding: 8px 10px; border-bottom: 1px solid #cbd5e1;">${isAr ? 'الحالة' : 'Status'}</th>
                                </tr>
                            </thead>
                            <tbody>
                                ${installments.map((inst, idx) => `
                                    <tr style="border-bottom: 1px solid #f1f5f9;">
                                        <td style="padding: 8px 10px; font-weight:700;">${idx + 1}</td>
                                        <td style="padding: 8px 10px; font-family:monospace; color:#64748b;">${inst.rent_collection_id}</td>
                                        <td style="padding: 8px 10px; font-weight:600;">📅 ${inst.due_date}</td>
                                        <td style="padding: 8px 10px; font-weight:700; color:#166534;">${Number(inst.amount_due).toLocaleString()} SAR</td>
                                        <td style="padding: 8px 10px; color:${Number(inst.amount_paid) > 0 ? '#166534' : '#64748b'};">${Number(inst.amount_paid || 0).toLocaleString()} SAR</td>
                                        <td style="padding: 8px 10px;"><span class="badge ${inst.status === 'PAID' ? 'badge-completed' : 'badge-open'}">${inst.status}</span></td>
                                    </tr>
                                `).join('')}
                            </tbody>
                        </table>
                    </div>
                </div>
            `;
        }

        // 4.5. Commission Settlement Details
        if (commission) {
            const cPaid = (commission.status === 'PAID');
            const cStBadge = cPaid ? 'badge-completed' : (commission.status === 'APPROVED' ? 'badge-open' : 'badge-pending');
            const cStText = cPaid ? (isAr ? 'مصروفة ومسددة' : 'Paid Out') : (commission.status === 'APPROVED' ? (isAr ? 'معتمدة للصرف' : 'Approved') : (isAr ? 'قيد المراجعة' : 'Pending'));

            html += `
                <div style="background: #ffffff; border: 1.5px solid #86efac; border-radius: 8px; padding: 16px; margin-bottom: 16px; box-shadow: 0 1px 3px rgba(0,0,0,0.05);">
                    <h4 style="margin: 0 0 14px 0; color: #166534; font-size: 0.98em; display: flex; align-items: center; justify-content: space-between; border-bottom: 1px solid #dcfce7; padding-bottom: 8px; flex-wrap:wrap; gap:8px;">
                        <span style="display:flex; align-items:center; gap:8px;">
                            <span>💰</span> <span>${isAr ? 'بيانات استحقاق وصرف عمولة الوسيط المعتمد (رخصة فال)' : 'Broker Commission Settlement & Payout'}</span>
                        </span>
                        <span style="font-size:0.85em; font-family:monospace; background:#ecfdf5; color:#15803d; padding:3px 8px; border-radius:4px; font-weight:700;">
                            #${commission.commission_id}
                        </span>
                    </h4>

                    <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 12px; margin-bottom: 14px;">
                        <div style="background:#f0fdf4; padding:8px 12px; border-radius:6px; border:1px solid #bbf7d0;">
                            <div style="font-size:0.75em; color:#166534;">${isAr ? 'الوسيط المستحق' : 'Broker / Agent'}</div>
                            <div style="font-size:1.05em; font-weight:800; color:#0f172a; margin-top:2px;">👤 ${commission.user_name || 'الوسيط'}</div>
                            <div style="font-size:0.75em; color:#64748b; font-family:monospace;">${commission.user_id || ''}</div>
                        </div>
                        <div style="background:#f0fdf4; padding:8px 12px; border-radius:6px; border:1px solid #bbf7d0;">
                            <div style="font-size:0.75em; color:#166534;">${isAr ? 'صافي العمولة المستحقة' : 'Commission Amount'}</div>
                            <div style="font-size:1.2em; font-weight:800; color:#15803d; margin-top:2px;">${Number(commission.amount || 0).toLocaleString()} <span style="font-size:0.75em;">ر.س</span></div>
                            <div style="font-size:0.75em; color:#166534;">${commission.rate ? (isAr ? 'نسبة الاستحقاق: ' : 'Rate: ') + commission.rate + '%' : ''}</div>
                        </div>
                        <div style="background:#f8fafc; padding:8px 12px; border-radius:6px; border:1px solid #e2e8f0;">
                            <div style="font-size:0.75em; color:#64748b;">${isAr ? 'قيمة الصفقة الإجمالية' : 'Deal Value'}</div>
                            <div style="font-size:1.05em; font-weight:700; color:#1e293b; margin-top:2px;">${Number(commission.gross_deal_value || 0).toLocaleString()} ر.س</div>
                            <div style="font-size:0.75em; color:#64748b;">${commission.contract_number ? (isAr ? 'عقد: ' : 'Contract: ') + commission.contract_number : ''}</div>
                        </div>
                        <div style="background:#f8fafc; padding:8px 12px; border-radius:6px; border:1px solid #e2e8f0;">
                            <div style="font-size:0.75em; color:#64748b;">${isAr ? 'حالة الاعتماد والصرف' : 'Status'}</div>
                            <div style="margin-top:2px;"><span class="badge ${cStBadge}">✓ ${cStText}</span></div>
                            <div style="font-size:0.75em; color:#64748b; margin-top:2px;">📅 ${commission.paid_at ? commission.paid_at.slice(0, 10) : (commission.approved_at ? commission.approved_at.slice(0, 10) : '--')}</div>
                        </div>
                    </div>

                    ${commission.calculation_notes ? `
                    <div style="background:#f8fafc; border:1px solid #e2e8f0; border-radius:6px; padding:10px 14px; font-size:0.86em; color:#475569;">
                        <strong>${isAr ? 'آلية الحسبة والاشتراطات:' : 'Calculation Formula:'}</strong> ${commission.calculation_notes}
                    </div>` : ''}
                </div>
            `;
        }

        // 5. Official Documents
        if (documents && documents.length > 0) {
            html += `
                <div style="background: #ffffff; border: 1.5px solid #cbd5e1; border-radius: 8px; padding: 16px; margin-bottom: 8px; box-shadow: 0 1px 3px rgba(0,0,0,0.05);">
                    <h4 style="margin: 0 0 12px 0; color: #1e3a8a; font-size: 0.95em; display: flex; align-items: center; gap: 8px;">
                        <span>📑</span> <span>${isAr ? 'المستندات والوثائق المؤرشفة الصادرة عن المهمة' : 'Archived Official Documents'}</span>
                    </h4>
                    <div style="display: flex; flex-direction: column; gap: 8px;">
                        ${documents.map(doc => `
                            <div style="display: flex; align-items: center; justify-content: space-between; background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 6px; padding: 10px 14px; gap: 12px; flex-wrap: wrap;">
                                <div style="display: flex; align-items: center; gap: 10px; min-width: 0;">
                                    <span style="font-size: 1.3em;">📄</span>
                                    <div>
                                        <div style="font-weight: 700; color: #1e293b; font-size: 0.92em;">${doc.file_name || doc.document_type_name || 'وثيقة رسمية'}</div>
                                        <div style="font-size: 0.75em; color: #64748b; margin-top: 2px;">
                                            <span style="font-family: monospace; background: #e2e8f0; padding: 1px 5px; border-radius: 3px;">${doc.document_id}</span>
                                            ${doc.issued_at ? ` • 📅 ${doc.issued_at}` : ''}
                                            ${doc.notes ? ` • <span>${doc.notes}</span>` : ''}
                                        </div>
                                    </div>
                                </div>
                                <button type="button" class="btn btn-sm" onclick="openDocumentPreview('${doc.document_id}', '${(doc.file_name || '').replace(/'/g, "\\'")}')" style="background: #2563eb; color: #ffffff; border: none; font-weight: 700; padding: 6px 14px; border-radius: 5px; cursor: pointer; display: inline-flex; align-items: center; gap: 6px;">
                                    <span>👁️</span> <span>${isAr ? 'معاينة المستند الرسمي' : 'Live Document Preview'}</span>
                                </button>
                            </div>
                        `).join('')}
                    </div>
                </div>
            `;
        }

        // 6. Viewing or Offer Details (if present)
        if (viewing) {
            const askingPrice = viewing.asking_price || viewing.rent_price || null;
            const proposedOffer = viewing.proposed_offer_amount || task.proposed_offer_amount || null;
            let offerHighlightHtml = '';
            if (proposedOffer != null && Number(proposedOffer) > 0) {
                let diffPctHtml = '';
                if (askingPrice != null && Number(askingPrice) > 0) {
                    const diffAmt = Number(askingPrice) - Number(proposedOffer);
                    const diffPct = (((Number(askingPrice) - Number(proposedOffer)) / Number(askingPrice)) * 100).toFixed(1);
                    if (diffAmt > 0) {
                        diffPctHtml = `
                            <div style="font-size:0.84em; font-weight:700; color:#b45309; background:#fef3c7; border:1px solid #fde68a; border-radius:6px; padding:4px 10px; display:inline-flex; align-items:center; gap:6px;">
                                <span>📉</span>
                                <span>${isAr ? `خصم مقترح: ${Number(diffAmt).toLocaleString()} ريال (${diffPct}%)` : `Proposed Discount: ${Number(diffAmt).toLocaleString()} SAR (${diffPct}%)`}</span>
                            </div>
                        `;
                    } else if (diffAmt === 0) {
                        diffPctHtml = `
                            <div style="font-size:0.84em; font-weight:700; color:#15803d; background:#dcfce7; border:1px solid #86efac; border-radius:6px; padding:4px 10px; display:inline-flex; align-items:center; gap:6px;">
                                <span>✓</span>
                                <span>${isAr ? 'مطابق لسعر الوحدة المعلن (100%)' : 'Matches Asking Price (100%)'}</span>
                            </div>
                        `;
                    }
                }

                offerHighlightHtml = `
                    <div style="background: linear-gradient(135deg, #f0fdf4 0%, #ecfdf5 100%); border: 1.5px solid #86efac; border-radius: 8px; padding: 12px 16px; margin: 10px 0; box-shadow: 0 1px 2px rgba(16,185,129,0.08);">
                        <div style="display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 10px;">
                            <div>
                                <div style="font-size: 0.78em; color: #166534; font-weight: 700; display:flex; align-items:center; gap:6px;">
                                    <span>💰</span> <span>${isAr ? 'المبلغ المقترح من المشتري بعد المعاينة:' : 'Buyer Proposed Offer After Viewing:'}</span>
                                </div>
                                <div style="font-size: 1.3em; font-weight: 800; color: #15803d; margin-top: 3px;">
                                    ${Number(proposedOffer).toLocaleString()} <span style="font-size: 0.72em; font-weight: 600;">${isAr ? 'ريال' : 'SAR'}</span>
                                </div>
                            </div>
                            ${diffPctHtml}
                        </div>
                    </div>
                `;
            }

            html += `
                <div style="background: #ffffff; border: 1.5px solid #bfdbfe; border-radius: 8px; padding: 16px; margin-bottom: 12px; box-shadow: 0 1px 3px rgba(0,0,0,0.05);">
                    <h4 style="margin: 0 0 12px 0; color: #0284c7; font-size: 0.96em; display:flex; align-items:center; justify-content:space-between; border-bottom: 1px solid #e0f2fe; padding-bottom: 8px;">
                        <span style="display:flex; align-items:center; gap:8px;">
                            <span>🏠</span> <span>${isAr ? 'بيانات ومدخلات تقرير المعاينة والزيارة الميدانية' : 'Viewing Report & Inspection Details'}</span>
                        </span>
                        ${viewing.viewing_id ? `<span style="font-family:monospace; font-size:0.8em; background:#f0f9ff; color:#0369a1; padding:2px 8px; border-radius:4px; border:1px solid #bae6fd; font-weight:700;">#${viewing.viewing_id}</span>` : ''}
                    </h4>
                    <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 10px; font-size: 0.88em; margin-bottom: 8px;">
                        <div><b>${isAr ? 'الوحدة المعاينة:' : 'Unit:'}</b> <span style="font-family:monospace; font-weight:700; color:#1e293b;">${viewing.unit_number || viewing.unit_id || 'N/A'}</span></div>
                        ${askingPrice ? `<div><b>${isAr ? 'السعر المعلن للوحدة:' : 'Asking Price:'}</b> <span style="font-weight:700; color:#15803d;">${Number(askingPrice).toLocaleString()} ${isAr ? 'ريال' : 'SAR'}</span></div>` : ''}
                        <div><b>${isAr ? 'حالة المعاينة:' : 'Status:'}</b> <span class="badge ${viewing.status === 'COMPLETED' ? 'badge-completed' : 'badge-open'}">${viewing.status || 'N/A'}</span></div>
                        ${viewing.outcome ? `<div><b>${isAr ? 'النتيجة المعتمدة:' : 'Outcome:'}</b> <span style="font-weight:700; color:#0284c7;">${viewing.outcome}</span></div>` : ''}
                        ${viewing.scheduled_start ? `<div><b>${isAr ? 'تاريخ الموعد:' : 'Scheduled:'}</b> 📅 ${new Date(viewing.scheduled_start).toLocaleString('ar-SA')}</div>` : ''}
                    </div>
                    ${offerHighlightHtml}
                    ${(viewing.notes || viewing.feedback) ? `
                        <div style="background:#f8fafc; border:1px solid #e2e8f0; border-radius:6px; padding:10px 14px; font-size:0.88em; color:#334155; margin-top:8px; line-height:1.6;">
                            <div style="font-weight:700; color:#475569; margin-bottom:4px;">📝 ${isAr ? 'ملاحظات وتقييم الزيارة الميدانية:' : 'Viewing Notes & Assessment:'}</div>
                            <div>${(viewing.notes || viewing.feedback)}</div>
                        </div>
                    ` : ''}
                </div>
            `;
        }
        if (offer) {
            html += `
                <div style="background: #ffffff; border: 1.5px solid #fed7aa; border-radius: 8px; padding: 16px; margin-bottom: 12px; box-shadow: 0 1px 3px rgba(0,0,0,0.05);">
                    <h4 style="margin: 0 0 10px 0; color: #ea580c; font-size: 0.95em; display:flex; align-items:center; justify-content:space-between;">
                        <span>💰 ${isAr ? 'معلومات العرض المالي المقدم' : 'Offer Details'}</span>
                        ${offer.offer_id ? `<span style="font-family:monospace; font-size:0.8em; background:#fff7ed; color:#c2410c; padding:2px 6px; border-radius:4px; border:1px solid #ffedd5;">#${offer.offer_id}</span>` : ''}
                    </h4>
                    <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 10px; font-size: 0.88em;">
                        <div><b>${isAr ? 'قيمة العرض:' : 'Amount:'}</b> <span style="font-weight:800; color:#15803d; font-size:1.1em;">${Number(offer.offer_amount || offer.amount || 0).toLocaleString()} SAR</span></div>
                        <div><b>${isAr ? 'الحالة:' : 'Status:'}</b> <span class="badge ${offer.status === 'ACCEPTED' ? 'badge-completed' : 'badge-open'}">${offer.status || 'N/A'}</span></div>
                        ${offer.unit_number ? `<div><b>${isAr ? 'الوحدة:' : 'Unit:'}</b> ${offer.unit_number}</div>` : ''}
                    </div>
                </div>
            `;
        }

        bodyEl.innerHTML = html;

    } catch (err) {
        console.error('Error loading task completion details:', err);
        bodyEl.innerHTML = `<div style="text-align:center; padding: 30px; color:#ef4444;">${isAr ? 'حدث خطأ أثناء تحميل بيانات المهمة: ' + (err.message || '') : 'Error loading completion details: ' + (err.message || '')}</div>`;
    }
}

/**
 * onInsertWorkflowTaskClick: فتح نافذة إنشاء مهمة جديدة مع تعبئة سياق الصف المحدد إن وجد.
 */
function onInsertWorkflowTaskClick() {
    if (window.selectedTask) {
        insertTaskForSelectedRow(window.selectedTask.task_id);
    } else {
        openNewTaskModal({ isAdHoc: true });
    }
}

/**
 * insertTaskForSelectedRow: فتح نافذة إدراج مهمة مسار عمل مربوطة مباشرة بملف المهمة المحددة.
 */
function insertTaskForSelectedRow(taskId) {
    let task = null;
    if (taskId) {
        task = (tasksData || []).find(t => t.task_id === taskId);
        if (task) selectTaskRow(taskId);
    }
    if (!task) {
        task = window.selectedTask;
    }
    if (!task) {
        openNewTaskModal({ isAdHoc: true });
        return;
    }

    openNewTaskModal({
        isAdHoc: true,
        sourceTask: task,
        parentTaskId: task.task_id,
        leadId: task.lead_id,
        opportunityId: task.opportunity_id,
        customerId: task.customer_id,
        agentId: task.assigned_user_id,
        priority: task.priority
    });
}

// --- Task Data Requirements Dictionary & Intelligence ---
/**
 * getTaskRequirementsSpecs: إرجاع توصيف المتطلبات والمخرجات المتوقعة لكل قالب مهمة لعرضها للمستخدم قبل الإنشاء.
 */
function getTaskRequirementsSpecs(tmplId, isAr, ctx) {
    const specs = {
        requiredFields: [],
        contextHighlights: [],
        recommendedAction: ''
    };

    if (!tmplId) return specs;

    // 1. Investment & Due Diligence Tasks
    if (tmplId === 'TASK_INVEST_NEGOTIATE_PRICE_DISCOUNT') {
        specs.requiredFields = isAr ? [
            'قرار التفاوض النهائي مع البائع (قبول الخصم كاملاً / تسوية وتخفيض جزئي / تمسك بالسعر الأصلي)',
            'سعر الاستحواذ المعتمد بعد التفاوض Approved Price (SAR)',
            'رأس المال النقدي المستثمر Cash Equity (SAR)',
            'إجمالي الإيجار السنوي المتوقع Gross Annual Rent (SAR)',
            'مصاريف التشغيل السنوية OPEX (SAR)',
            'صافي الدخل التشغيلي المستهدف Target NOI (SAR) ومعدل الرسملة Cap Rate'
        ] : [
            'Final seller negotiation outcome (Discount Accepted / Compromise Agreed / Rejected Original Price)',
            'Approved Acquisition Price (SAR)',
            'Cash Invested Equity (SAR)',
            'Forecast Gross Annual Rent (SAR)',
            'Annual Operating Expenses OPEX (SAR)',
            'Target Net Operating Income NOI (SAR) & Cap Rate'
        ];
        specs.recommendedAction = isAr 
            ? 'تغذية المسار اللاحق وتحديث مهمة خط الأساس لأداء الاستثمار (TASK_INVEST_BASELINE_PERFORMANCE) بالمعطيات المعتمدة.'
            : 'Feeds forward into establishing investment performance baseline task (TASK_INVEST_BASELINE_PERFORMANCE).';
    } else if (tmplId === 'TASK_INVEST_TAQEEM_VALUATION') {
        specs.requiredFields = isAr ? [
            'اسم المقيم العقاري المعتمد لدى الهيئة السعودية للمقيمين (Taqeem)',
            'رقم ترخيص / عضوية مقيم المعتمدة',
            'القيمة السوقية المعتمدة للعقار Market Valuation (SAR)',
            'أسلوب التقييم المعتمد (رسملة الدخل / المقارنة البيعية / التكلفة الاستبدالية)',
            'رقم وتاريخ وسريان تقرير التقييم المعتمد'
        ] : [
            'Certified Real Estate Valuer name (Taqeem accredited)',
            'Taqeem license / registration number',
            'Certified Market Valuation amount (SAR)',
            'Valuation methodology (Income Capitalization / Sales Comparison / Cost Approach)',
            'Report reference number, issue date and validity'
        ];
    } else if (tmplId === 'TASK_INVEST_TAX_ZAKAT_ADVISORY') {
        specs.requiredFields = isAr ? [
            'ضريبة التصرفات العقارية RETT بنسبة (5%) وقيمتها المحتسبة',
            'التحقق من حالات الإعفاء الضريبي النظامية (مثل المسكن الأول للمواطن حتى مليون ريال أو الهبة للأقارب)',
            'الرقم الضريبي للمستثمر والبائع',
            'شهادة براءة الذمة والامتثال الزكوي (Zakat Clearance Certificate)'
        ] : [
            'Real Estate Transaction Tax RETT (5%) calculated base & amount',
            'Statutory exemption check (e.g. First-home citizen waiver or family gift)',
            'Investor & seller Tax Identification Numbers (TIN)',
            'Zakat clearance and statutory compliance certificate'
        ];
    } else if (tmplId === 'TASK_INVEST_ENVIRONMENTAL_SOIL_CHECK') {
        specs.requiredFields = isAr ? [
            'تقرير فحص وميكانيكا التربة والجسات الميدانية (Soil Mechanics & Boreholes)',
            'تقرير السلامة الإنشائية ومطابقة كود البناء السعودي (SBC Compliance)',
            'رخصة البناء وشهادة إتمام البناء والارتدادات النظامية'
        ] : [
            'Soil mechanics, geotechnical analysis and site borehole test report',
            'Structural integrity & Saudi Building Code (SBC) compliance report',
            'Building permit, completion certificate and setback verifications'
        ];
    } else if (tmplId === 'TASK_INVEST_LEGAL_TITLE_AUDIT' || tmplId === 'TASK_SALE_TITLE_DEED_VERIFICATION') {
        specs.requiredFields = isAr ? [
            'رقم وتاريخ الصك الإلكتروني الموثق عبر البورصة العقارية',
            'التحقق من خلو الصك من الرهون والحجوزات والوقف والنزاعات القضائية',
            'مطابقة سجل الملكية والمساحة الإجمالية والحدود والأطوال ومحاضر الفرز'
        ] : [
            'Electronic title deed number and issue date via Saudi Real Estate Exchange',
            'Encumbrance-free verification (mortgages, judicial liens, waqf, injunctions)',
            'Boundary, parcel subdivision, total area and registry alignment'
        ];
    } else if (tmplId === 'TASK_INVEST_BASELINE_PERFORMANCE') {
        specs.requiredFields = isAr ? [
            'سعر الاستحواذ المعتمد ورأس المال النقدي المستثمر (Equity)',
            'التدفق النقدي التشغيلي وصافي الدخل NOI (SAR)',
            'معدل الرسملة الأساسي (Baseline Cap Rate %)',
            'الأفق الاستثماري التقديري ومعدل النمو السنوي المستهدف'
        ] : [
            'Approved purchase price and cash invested equity',
            'Net Operating Income NOI (SAR)',
            'Baseline capitalization rate (%)',
            'Investment horizon and annual target rental growth'
        ];
    } else if (tmplId === 'TASK_INVEST_MONITOR_ACTUAL_RETURNS') {
        specs.requiredFields = isAr ? [
            'الدخل الإيجاري الفعلي المحصل (SAR)',
            'المصاريف التشغيلية الفعلية المسددة (SAR)',
            'حساب الانحراف الفعلي عن خط الأساس التقديري (Rental Variance %)'
        ] : [
            'Actual collected rental income (SAR)',
            'Actual operating expenses paid (SAR)',
            'Calculated rental variance vs established baseline (%)'
        ];
    } else if (tmplId === 'TASK_INVEST_PORTFOLIO_REVIEW') {
        specs.requiredFields = isAr ? [
            'تقييم أداء الأصل ومقارنته بمتوسط السوق',
            'التوصية الاستراتيجية المعتمدة (الاحتفاظ Hold / إعادة استثمار / التخارج والتسييل)'
        ] : [
            'Asset financial performance evaluation vs market benchmark',
            'Approved portfolio strategic decision (Hold / Reinvest / Divest & Liquidate)'
        ];
    } else if (tmplId === 'TASK_INVEST_INSPECTION_REPORT') {
        specs.requiredFields = isAr ? [
            'سلامة الهيكل الإنشائي وعمر المبنى ومطابقة كود البناء السعودي',
            'حالة التكييف، المصاعد، وعزل الأسطح وسلامة المبنى',
            'مصاريف الصيانة الرأسمالية المستقبلية CapEx (SAR)',
            'التعديل السعري المقترح للخصم من سعر الاستحواذ (SAR)',
            'معدل الإشغال الفعلي وصافي الدخل NOI والتوصية بالاستحواذ'
        ] : [
            'Structural integrity, building age, Saudi Building Code (SBC) compliance',
            'HVAC status, elevators, waterproofing & roof insulation',
            'Estimated future capital expenditures CapEx (SAR)',
            'Suggested acquisition price adjustment discount (SAR)',
            'Actual occupancy rate, NOI, and investment acquisition recommendation'
        ];
    } else if (tmplId === 'TASK_INVEST_VALIDATE_FINANCIALS') {
        specs.requiredFields = isAr ? [
            'تدقيق نسبة الشغور والتحصيل السنوي',
            'تدقيق مصاريف التشغيل السنوية OPEX',
            'صافي العائد الاستثماري Net Yield والتدفقات النقدية'
        ] : [
            'Audit annual vacancy and rent roll collection allowance',
            'Audit annual operating expenses OPEX',
            'Audit Net Yield and cash flow projections'
        ];
    } else if (tmplId === 'TASK_INVEST_PREPARE_ACQUISITION_OFFER') {
        specs.requiredFields = isAr ? [
            'سعر الاستحواذ الرسمي المقدم للبائع (SAR)',
            'جدول الدفعات النقدية وخطابات الضمان البنكية',
            'تاريخ انتهاء صلاحية العرض والشروط الجزائية'
        ] : [
            'Formal acquisition purchase offer amount (SAR)',
            'Payment schedule and bank guarantee letters',
            'Offer validity expiration date and penalty terms'
        ];
    }
    // 2. Sales & Mortgage Tasks
    else if (tmplId === 'TASK_SALE_DEFECTS_DISCLOSURE') {
        specs.requiredFields = isAr ? [
            'إقرار البائع الإلزامي بسلامة أو عيوب الهيكل الإنشائي والتشطيبات',
            'إفصاح العزل المائي وتمديدات السباكة والكهرباء والشبكات',
            'توقيع نموذج الإفصاح المشترك المعتمد بين البائع والمشتري'
        ] : [
            'Mandatory seller structural and finishing defects disclosure statement',
            'Waterproofing, plumbing, electrical and mechanical disclosure',
            'Bilateral disclosure form signature between buyer and seller'
        ];
    } else if (tmplId === 'TASK_SALE_MORTGAGE_PREQUALIFICATION') {
        specs.requiredFields = isAr ? [
            'جهة التمويل البنكي أو صندوق التنمية العقارية المختار',
            'الدخل الشهري المعتمد ونسبة الاستقطاع المسموحة (DBR)',
            'مبلغ القرض العقاري المعتمد والدفعة الأولى المقدمة (Down Payment)'
        ] : [
            'Selected mortgage bank or Real Estate Development Fund (REDF)',
            'Audited monthly income and debt burden ratio (DBR)',
            'Pre-approved mortgage loan amount and down payment'
        ];
    } else if (tmplId === 'TASK_SALE_NEGOTIATE_CONCESSIONS') {
        specs.requiredFields = isAr ? [
            'مبلغ التخفيض المطلوب وشروط السداد المقترحة',
            'التنازلات المتفق عليها (تحمل رسوم، مهل إضافية، تسليم أجهزة)',
            'تأكيد موافقة المالك والمشتري'
        ] : [
            'Target price discount and payment schedule concessions',
            'Agreed concessions (fee coverage, extended timelines, fixtures)',
            'Bilateral agreement confirmation between buyer and seller'
        ];
    } else if (tmplId === 'TASK_COLLECT_SAUDI_FEES') {
        specs.requiredFields = isAr ? [
            'رقم فاتورة سداد الإلكترونية (SADAD Bill Number)',
            'ضريبة التصرفات العقارية RETT (5%) وسعي الوساطة وضريبة القيمة المضافة VAT (15%)',
            'إشعار السداد والتحقق عبر الربط الإلكتروني مع ZATCA'
        ] : [
            'SADAD electronic bill number',
            'Real Estate Transaction Tax RETT (5%), Brokerage fee, and VAT (15%)',
            'Payment voucher confirmation and ZATCA integration status'
        ];
    } else if (tmplId === 'TASK_COMMISSION_SETTLEMENT') {
        specs.requiredFields = isAr ? [
            'رقم رخصة الوساطة العقارية للوسيط (رخصة فال FAL)',
            'رقم الحساب البنكي الدولي IBAN للوسيط',
            'صافي مبلغ السعي والعمولة المستحقة وسند القيد المحاسبي'
        ] : [
            'Broker licensed FAL registry number',
            'Broker international bank account number (IBAN)',
            'Net approved commission amount and accounting journal voucher'
        ];
    } else if (tmplId === 'TASK_CONTRACT_RECONCILIATION') {
        specs.requiredFields = isAr ? [
            'مطابقة جدول الدفعات المالية مع حساب الضمان البنكي',
            'تسوية مبالغ العربون والسعي مع إجمالي قيمة الصفقة المعتمدة'
        ] : [
            'Reconcile payment milestones with bank escrow account',
            'Reconcile reservation deposit and brokerage fee against deal value'
        ];
    } else if (tmplId === 'TASK_RESERVATION_DOCUMENTS') {
        specs.requiredFields = isAr ? [
            'صور الهوية الوطنية أو الإقامة السارية / السجل التجاري',
            'إثبات العنوان الوطني المعتمد للأطراف',
            'صك الوكالة الشرعية والتحقق عبر منصة ناجز (إن وجد)'
        ] : [
            'National ID, Iqama or Commercial Registration copy',
            'Verified Saudi National Address certificate for both parties',
            'Power of Attorney verification via Najiz platform (if applicable)'
        ];
    } else if (tmplId === 'TASK_RESERVATION_EXPIRY_REVIEW') {
        specs.requiredFields = isAr ? [
            'قرار تمديد مهلة الحجز (24 ساعة / 48 ساعة) مع المبررات وموافقة المالك',
            'أو إلغاء الحجز وتحرير الوحدة العقارية للعرض العام'
        ] : [
            'Reservation extension decision (24h / 48h) with justification and owner consent',
            'Or cancel reservation and release property back to market'
        ];
    } else if (tmplId === 'TASK_RENT_TENANT_SCREENING_CREDIT') {
        specs.requiredFields = isAr ? [
            'تقرير السلوك الائتماني والتعثر المالي (منصة سمة / شبكة إيجار)',
            'إثبات الملاءة المالية ومصدر الدخل أو السجل التجاري',
            'فحص السوابق الإيجارية والنزاعات القضائية (ناجز)'
        ] : [
            'Tenant credit behavior and default report (SIMAH / Ejar index)',
            'Proof of income, bank statement or Commercial Registration',
            'Rental litigation and eviction history via Najiz platform'
        ];
    } else if (tmplId === 'TASK_RENT_COMMERCIAL_LICENSING_CHECK') {
        specs.requiredFields = isAr ? [
            'مطابقة النشاط التجاري للاشتراطات البلدية (منصة بلدي)',
            'رخصة الدفاع المدني واشتراطات السلامة والواجهات ومواقف السيارات'
        ] : [
            'Commercial activity compatibility with municipal zoning (Balady platform)',
            'Civil Defense safety permit, storefront and parking compliance'
        ];
    } else if (tmplId === 'TASK_RENT_SPECIAL_CONDITIONS_NEGOTIATION') {
        specs.requiredFields = isAr ? [
            'مدة فترة السماح لأعمال الديكور والتجهيز (Grace Period)',
            'جدول ومواعيد الدفعات الإيجارية (سنوي / نصف سنوي / ربع سنوي)',
            'شروط الصيانة التشغيلية والتجهيزات'
        ] : [
            'Fit-out / decoration grace period duration (months)',
            'Rental installment schedule (Annual / Semi-Annual / Quarterly)',
            'Operational and maintenance covenants'
        ];
    } else if (tmplId === 'TASK_RENT_SECURITY_DEPOSIT_RECEIPT') {
        specs.requiredFields = isAr ? [
            'مبلغ تأمين الأضرار والضمان المستلم (SAR)',
            'رقم السند المالي وإيداعه في الحساب المعتمد'
        ] : [
            'Security deposit amount received (SAR)',
            'Financial receipt voucher number and bank deposit confirmation'
        ];
    } else if (tmplId === 'TASK_CONTRACT_HANDOVER') {
        specs.requiredFields = isAr ? [
            'محضر الاستلام والتسليم الفني للوحدة العقارية',
            'قراءات عدادات الكهرباء والمياه وتسليم المفاتيح',
            'إغلاق الصفقة بنجاح وترقية الحالة إلى (WON / CLOSED)'
        ] : [
            'Property technical handover and delivery protocol',
            'Utility meter readings (electricity, water) and key handover',
            'Close deal as WON and update unit status to Sold/Rented'
        ];
    } else {
        specs.requiredFields = isAr ? [
            'استيفاء شروط ومعايير الإنجاز المحددة في الدليل الإجرائي المعتمد للمهمة',
            'توثيق رد العميل واعتماد المسؤول المباشر',
            'تسجيل الملاحظات الإجرائية وتحديث الحالة'
        ] : [
            'Fulfil SOP completion criteria for this workflow template',
            'Document customer outcome and manager sign-off',
            'Record operational notes and update stage'
        ];
    }

    // Context Highlights detected automatically from current transaction
    if (ctx) {
        const lead = ctx.lead;
        const opp = ctx.opp;
        const dd = ctx.ddReport;

        if (opp && opp.expected_value) {
            specs.contextHighlights.push({
                label: isAr ? 'سعر الاستحواذ / القيمة المقدرة المعتمدة' : 'Approved Deal Value / Price',
                value: `${Number(opp.expected_value).toLocaleString()} SAR`
            });
        } else if (lead && lead.budget_max) {
            specs.contextHighlights.push({
                label: isAr ? 'الميزانية المستهدفة (Lead Budget)' : 'Target Budget',
                value: `${Number(lead.budget_max).toLocaleString()} SAR`
            });
        }

        if (dd) {
            if (dd.estimated_capex_sar) {
                specs.contextHighlights.push({
                    label: isAr ? 'مصاريف CapEx المقدرة من الفحص الفني' : 'Estimated CapEx from DD Report',
                    value: `${Number(dd.estimated_capex_sar).toLocaleString()} SAR`
                });
            }
            if (dd.suggested_price_adjustment_sar) {
                specs.contextHighlights.push({
                    label: isAr ? 'التعديل السعري المقترح للخصم' : 'Suggested Price Adjustment Discount',
                    value: `${Number(dd.suggested_price_adjustment_sar).toLocaleString()} SAR`
                });
            }
            if (dd.net_operating_income_noi_sar) {
                specs.contextHighlights.push({
                    label: isAr ? 'صافي الدخل التشغيلي المحسوب (NOI)' : 'Calculated Net Operating Income (NOI)',
                    value: `${Number(dd.net_operating_income_noi_sar).toLocaleString()} SAR`
                });
            }
            if (dd.actual_occupancy_rate != null) {
                specs.contextHighlights.push({
                    label: isAr ? 'معدل الإشغال الفعلي للأصل' : 'Actual Occupancy Rate',
                    value: `${dd.actual_occupancy_rate}%`
                });
            }
        }
    }

    return specs;
}

/**
 * openNewTaskModal: تهيئة وفتح نافذة إنشاء/إدراج مهمة جديدة مع دعم التعبئة المسبقة من الروابط أو الصف المحدد.
 */
async function openNewTaskModal(prefill = {}) {
    try {
        await ensureReferenceDataLoaded();

        let sourceTask = prefill.sourceTask || null;
        if (!sourceTask && prefill.parentTaskId) {
            sourceTask = (tasksData || []).find(t => t.task_id === prefill.parentTaskId) || null;
        }
        if (!sourceTask && window.selectedTask && prefill.isAdHoc) {
            sourceTask = window.selectedTask;
            if (!prefill.leadId && sourceTask.lead_id) prefill.leadId = sourceTask.lead_id;
            if (!prefill.opportunityId && sourceTask.opportunity_id) prefill.opportunityId = sourceTask.opportunity_id;
            if (!prefill.customerId && sourceTask.customer_id) prefill.customerId = sourceTask.customer_id;
            if (!prefill.agentId && sourceTask.assigned_user_id) prefill.agentId = sourceTask.assigned_user_id;
            if (!prefill.priority && sourceTask.priority) prefill.priority = sourceTask.priority;
            prefill.parentTaskId = sourceTask.task_id;
        }

        const parentTaskId = prefill.parentTaskId || (sourceTask ? sourceTask.task_id : '');
        const parentIdInput = document.getElementById('task-parent-id');
        if (parentIdInput) parentIdInput.value = parentTaskId || '';
        const replaceInput = document.getElementById('task-replace-previous');
        if (replaceInput) replaceInput.value = (prefill.isAdHoc && parentTaskId) ? 'true' : 'false';

        if (prefill.opportunityId && !taskModalOpportunities.some(o => o.opportunity_id === prefill.opportunityId)) {
            try {
                const r = await fetch(`${API_BASE}/api/v1/opportunities/${prefill.opportunityId}`);
                if (r.ok) {
                    const d = (await r.json()).data;
                    if (d) taskModalOpportunities.unshift(d);
                }
            } catch (_) {}
        }
        if (prefill.leadId && !taskModalLeads.some(l => l.lead_id === prefill.leadId)) {
            try {
                const r = await fetch(`${API_BASE}/api/v1/leads/${prefill.leadId}`);
                if (r.ok) {
                    const d = (await r.json()).data;
                    if (d) taskModalLeads.unshift(d);
                }
            } catch (_) {}
        }
        if (prefill.customerId && !taskModalCustomers.some(c => c.customer_id === prefill.customerId)) {
            try {
                const r = await fetch(`${API_BASE}/api/v1/customers/${prefill.customerId}`);
                if (r.ok) {
                    const d = (await r.json()).data;
                    if (d) taskModalCustomers.unshift(d);
                }
            } catch (_) {}
        }

        const leadObj = taskModalLeads.find(l => l.lead_id === prefill.leadId) || null;
        const oppObj = taskModalOpportunities.find(o => o.opportunity_id === prefill.opportunityId) || null;
        const custObj = taskModalCustomers.find(c => c.customer_id === prefill.customerId) || null;

        // Auto-fetch due diligence report for investment opportunities
        let ddReport = null;
        if (prefill.opportunityId) {
            try {
                const ddRes = await apiRequest(`${API_BASE}/api/v1/investment/opportunities/${prefill.opportunityId}/due-diligence`);
                if (ddRes && ddRes.data && ddRes.data.length > 0) {
                    ddReport = ddRes.data[0];
                }
            } catch (_) {}
        }

        window.currentTaskModalContext = {
            sourceTask: sourceTask,
            lead: leadObj,
            opp: oppObj,
            customer: custObj,
            ddReport: ddReport
        };

        // Render Context Card in Modal
        const ctxCard = document.getElementById('modal-task-context-card');
        const isAr = currentLang === 'ar';
        if (ctxCard) {
            if (sourceTask || leadObj || oppObj) {
                ctxCard.style.display = 'block';
                const headerTitle = document.getElementById('modal-ctx-header-title');
                if (headerTitle) {
                    headerTitle.textContent = isAr 
                        ? `المعاملة المستهدفة لإدراج المهمة ${sourceTask ? '(' + sourceTask.task_id + ')' : ''}:` 
                        : `Target Transaction for Task Insertion ${sourceTask ? '(' + sourceTask.task_id + ')' : ''}:`;
                }

                const inqBadge = document.getElementById('modal-ctx-inq-badge');
                const inqType = (sourceTask?.inquiry_type || leadObj?.inquiry_type || '').toUpperCase();
                if (inqBadge) {
                    if (inqType === 'RENT') {
                        inqBadge.className = 'badge badge-completed';
                        inqBadge.textContent = isAr ? '🔑 إيجار' : 'Rent';
                        inqBadge.style.display = 'inline-block';
                    } else if (inqType === 'INVEST' || inqType === 'INVESTMENT') {
                        inqBadge.className = 'badge';
                        inqBadge.style.background = '#f5f3ff';
                        inqBadge.style.color = '#6d28d9';
                        inqBadge.textContent = isAr ? '💼 استثمار' : 'Invest';
                        inqBadge.style.display = 'inline-block';
                    } else if (inqType === 'BUY' || inqType === 'SALE') {
                        inqBadge.className = 'badge badge-open';
                        inqBadge.textContent = isAr ? '🏠 شراء / بيع' : 'Buy/Sale';
                        inqBadge.style.display = 'inline-block';
                    } else {
                        inqBadge.style.display = 'none';
                    }
                }

                const detailsEl = document.getElementById('modal-task-context-details');
                if (detailsEl) {
                    const items = [];
                    if (sourceTask) {
                        const srcTitle = getLocalizedTaskTitle(sourceTask.title, sourceTask.template_id);
                        items.push(`<div>📌 <b>${isAr ? 'المهمة المرجعية: ' : 'Source Task: '}</b><span style="font-family:monospace; color:#0369a1; font-weight:700;">${sourceTask.task_id}</span> — <span>${srcTitle}</span></div>`);
                    }
                    if (prefill.leadId) {
                        const lBudget = leadObj?.budget_max ? `${Number(leadObj.budget_max).toLocaleString()} SAR` : '';
                        items.push(`<div>🎯 <b>Lead: </b><span style="color:#0284c7; font-weight:700;">${prefill.leadId}</span> ${lBudget ? `(${lBudget})` : ''}</div>`);
                    }
                    if (prefill.opportunityId) {
                        const oVal = oppObj?.expected_value ? `${Number(oppObj.expected_value).toLocaleString()} SAR` : '';
                        items.push(`<div>📊 <b>Opp: </b><span style="color:#16a34a; font-weight:700;">${prefill.opportunityId}</span> ${oVal ? `(${oVal})` : ''} [${oppObj?.stage || ''}]</div>`);
                    }
                    const custName = custObj
                        ? ((custObj.customer_type === 'COMPANY' && custObj.company_name)
                            ? custObj.company_name
                            : ((((custObj.first_name || '') + ' ' + (custObj.last_name || '')).trim()) || custObj.company_name))
                        : (sourceTask?.customer_name || '');
                    if (custName) {
                        items.push(`<div>👥 <b>${isAr ? 'العميل: ' : 'Customer: '}</b>${custName}</div>`);
                    }
                    detailsEl.innerHTML = items.join('');
                }

                const ddEl = document.getElementById('modal-task-context-dd');
                if (ddEl) {
                    if (ddReport) {
                        ddEl.style.display = 'block';
                        ddEl.innerHTML = `
                            <b>🏢 ${isAr ? 'بيانات الفحص الفني والاستثماري (Due Diligence): ' : 'Due Diligence Data: '}</b>
                            CapEx تقديري: <b>${Number(ddReport.estimated_capex_sar || 0).toLocaleString()} SAR</b> • 
                            خصم مقترح: <b>${Number(ddReport.suggested_price_adjustment_sar || 0).toLocaleString()} SAR</b> • 
                            إشغال: <b>${ddReport.actual_occupancy_rate || 0}%</b> • 
                            NOI: <b>${Number(ddReport.net_operating_income_noi_sar || 0).toLocaleString()} SAR</b>
                        `;
                    } else {
                        ddEl.style.display = 'none';
                    }
                }
            } else {
                ctxCard.style.display = 'none';
            }
        }

        // Populate task-template-select with Smart Priority for relevant inquiry
        const tmplSelect = document.getElementById('task-template-select');
        if (tmplSelect) {
            tmplSelect.innerHTML = `<option value="">${isAr ? '-- مهمة حرة مخصصة (Custom Ad-Hoc Task) --' : '-- Custom Ad-Hoc Task --'}</option>`;
            
            const catalog = (window.workflowTemplatesCatalog || []).filter(t => t.template_type === 'TASK');
            
            const inq = (sourceTask?.inquiry_type || leadObj?.inquiry_type || '').toUpperCase();
            
            const groups = {
                INVESTMENT: { key: 'INVESTMENT', label: isAr ? '🌟 مهام الاستثمار والاستحواذ (Investment & Acquisition)' : '🌟 Investment & Acquisition Tasks', items: [] },
                SALE: { key: 'SALE', label: isAr ? '🏷️ مهام البيع والشراء (Sales & Negotiation)' : '🏷️ Sales & Negotiation Tasks', items: [] },
                RENT: { key: 'RENT', label: isAr ? '🔑 مهام الإيجار والتأجير (Leasing & Rentals)' : '🔑 Leasing & Rental Tasks', items: [] },
                FINANCE: { key: 'FINANCE', label: isAr ? '⚖️ مهام العقود والمالية (Contracts & Finance)' : '⚖️ Contracts & Finance Tasks', items: [] },
                GENERAL: { key: 'GENERAL', label: isAr ? '📋 مهام المتابعة والمعاينة (General Workflow Tasks)' : '📋 General Workflow Tasks', items: [] }
            };

            catalog.forEach(t => {
                const id = t.template_id;
                if (id.startsWith('TASK_INVEST_')) groups.INVESTMENT.items.push(t);
                else if (id.startsWith('TASK_SALE_') || id.startsWith('TASK_OFFER_') || id.startsWith('TASK_RESERVATION_') || id.startsWith('TASK_OPPORTUNITY_MATCH_')) groups.SALE.items.push(t);
                else if (id.startsWith('TASK_RENT_')) groups.RENT.items.push(t);
                else if (id.startsWith('TASK_CONTRACT_') || id.startsWith('TASK_COLLECT_') || id.startsWith('TASK_COMMISSION_')) groups.FINANCE.items.push(t);
                else groups.GENERAL.items.push(t);
            });

            // Order groups smartly: prioritize the matching group
            let groupOrder = ['INVESTMENT', 'SALE', 'RENT', 'FINANCE', 'GENERAL'];
            if (inq === 'RENT') {
                groupOrder = ['RENT', 'FINANCE', 'GENERAL', 'SALE', 'INVESTMENT'];
            } else if (inq === 'INVEST' || inq === 'INVESTMENT') {
                groupOrder = ['INVESTMENT', 'FINANCE', 'GENERAL', 'SALE', 'RENT'];
            } else if (inq === 'BUY' || inq === 'SALE') {
                groupOrder = ['SALE', 'FINANCE', 'GENERAL', 'INVESTMENT', 'RENT'];
            }

            groupOrder.forEach(gk => {
                const g = groups[gk];
                if (g && g.items.length > 0) {
                    const optgroup = document.createElement('optgroup');
                    optgroup.label = g.label;
                    g.items.forEach(t => {
                        const opt = document.createElement('option');
                        opt.value = t.template_id;
                        opt.textContent = isAr ? (t.standard_title_ar || t.template_id) : (t.standard_title_en || t.template_id);
                        optgroup.appendChild(opt);
                    });
                    tmplSelect.appendChild(optgroup);
                }
            });

            if (prefill.templateId) {
                tmplSelect.value = prefill.templateId;
                onTaskTemplateSelected();
            } else {
                tmplSelect.value = '';
                const ic = document.getElementById('task-template-info-card');
                if (ic) ic.style.display = 'none';
            }
        }

        // Initialize cascading dropdowns
        syncCascadingDropdowns({ agentId: 'task-agent', custId: 'task-cust', leadId: 'task-lead', oppId: 'task-opp', trigger: null });

        if (prefill.opportunityId) {
            document.getElementById('task-opp').value = prefill.opportunityId;
            onTaskOppChange();
        } else if (prefill.leadId) {
            document.getElementById('task-lead').value = prefill.leadId;
            onTaskLeadChange();
        } else if (prefill.customerId) {
            document.getElementById('task-cust').value = prefill.customerId;
            onTaskCustomerChange();
        } else {
            updateTaskPriorityBadge('NORMAL');
        }

        if (prefill.agentId && document.getElementById('task-agent')) {
            document.getElementById('task-agent').value = prefill.agentId;
        }

        if (prefill.priority) {
            updateTaskPriorityBadge(prefill.priority);
        }

        const now = new Date();
        now.setHours(now.getHours() + 24);
        document.getElementById('task-due').value = now.toISOString().slice(0, 16);
        if (prefill.title) {
            document.getElementById('task-title').value = prefill.title;
        }

        updateTaskInsertionSummary();
        openModal('modal-task');
    } catch (err) {
        alert("Failed to load options: " + err.message);
    }
}

/**
 * onTaskTemplateSelected: تعبئة عنوان المهمة، الأولوية، ومتطلبات القالب تلقائياً عند اختيار قالب من القائمة.
 */
function onTaskTemplateSelected() {
    const tmplId = document.getElementById('task-template-select')?.value;
    const titleInput = document.getElementById('task-title');
    const dueInput = document.getElementById('task-due');
    const infoCard = document.getElementById('task-template-info-card');
    const isAr = currentLang === 'ar';

    if (!tmplId) {
        if (infoCard) infoCard.style.display = 'none';
        return;
    }

    const tmpl = (window.workflowTemplatesCatalog || []).find(t => t.template_id === tmplId);
    if (tmpl) {
        if (titleInput) {
            titleInput.value = isAr ? (tmpl.standard_title_ar || tmpl.template_id) : (tmpl.standard_title_en || tmpl.template_id);
        }
        const slaMinutes = tmpl.default_sla_minutes || 1440;
        const due = new Date();
        due.setMinutes(due.getMinutes() + slaMinutes);
        if (dueInput) {
            dueInput.value = due.toISOString().slice(0, 16);
        }
        if (infoCard) {
            const roleText = tmpl.owner_role || 'SALES_AGENT';
            const critText = isAr ? (tmpl.completion_criteria_ar || '') : (tmpl.completion_criteria_en || '');
            let nextText = '';
            if (tmpl.next_template_id) {
                const nextTmpl = (window.workflowTemplatesCatalog || []).find(t => t.template_id === tmpl.next_template_id);
                const nextTitle = nextTmpl ? (isAr ? nextTmpl.standard_title_ar : nextTmpl.standard_title_en) : tmpl.next_template_id;
                nextText = `<div style="margin-top:6px; font-size:0.85em; color:#15803d; background:#f0fdf4; padding:6px 10px; border-radius:6px; border:1px solid #bbf7d0;">➡️ <b>${isAr ? 'المهمة اللاحقة في المسار التلقائي: ' : 'Next Task in Workflow: '}</b><span>${nextTitle}</span></div>`;
            } else {
                nextText = `<div style="margin-top:6px; font-size:0.85em; color:#475569; background:#f8fafc; padding:6px 10px; border-radius:6px; border:1px solid #e2e8f0;">🏁 <b>${isAr ? 'طبيعة المهمة: ' : 'Task Nature: '}</b><span>${isAr ? 'مهمة استشارية / نهائية مستقلة (لا تفرض مساراً آلياً إجبارياً)' : 'Standalone / Terminal Best Practice Task (No forced automatic successor)'}</span></div>`;
            }

            // Specs & Requirements
            const specs = getTaskRequirementsSpecs(tmplId, isAr, window.currentTaskModalContext);
            let reqsHtml = '';
            if (specs.requiredFields && specs.requiredFields.length > 0) {
                reqsHtml = `
                    <div style="margin-top:8px; padding:8px 10px; background:#ffffff; border:1px solid #bfdbfe; border-radius:6px;">
                        <div style="font-weight:700; color:#0369a1; font-size:0.86em; margin-bottom:4px; display:flex; align-items:center; gap:6px;">
                            <span>📋</span> <span>${isAr ? 'البيانات والمدخلات المطلوبة لإنجاز هذه المهمة:' : 'Required Inputs & Deliverables to Complete Task:'}</span>
                        </div>
                        <ul style="margin:4px 0 4px 18px; padding:0; font-size:0.82em; color:#1e293b; line-height:1.5;">
                            ${specs.requiredFields.map(f => `<li>${f}</li>`).join('')}
                        </ul>
                        ${specs.recommendedAction ? `<div style="font-size:0.78em; color:#0284c7; font-weight:600; margin-top:4px;">💡 ${specs.recommendedAction}</div>` : ''}
                    </div>
                `;
            }

            let ctxHtml = '';
            if (specs.contextHighlights && specs.contextHighlights.length > 0) {
                ctxHtml = `
                    <div style="margin-top:8px; padding:8px 10px; background:#f0fdf4; border:1px solid #bbf7d0; border-radius:6px;">
                        <div style="font-weight:700; color:#15803d; font-size:0.86em; margin-bottom:4px; display:flex; align-items:center; gap:6px;">
                            <span>🔍</span> <span>${isAr ? 'بيانات تم التعرف عليها آلياً من المعاملة المحددة:' : 'Auto-detected Data from Selected Transaction:'}</span>
                        </div>
                        <div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(200px, 1fr)); gap:4px; font-size:0.8em; color:#14532d;">
                            ${specs.contextHighlights.map(h => `<div><b>${h.label}: </b><span style="font-weight:700; color:#166534;">${h.value}</span></div>`).join('')}
                        </div>
                    </div>
                `;
            }

            infoCard.style.display = 'block';
            infoCard.innerHTML = `
                <div style="font-weight:700; margin-bottom:4px; color:#1e40af;">
                    🎯 ${isAr ? 'الدور المعتمد: ' : 'Target Role: '}<span style="color:#0369a1;">${roleText}</span> | 
                    ${isAr ? 'المهلة النظامية (SLA): ' : 'SLA: '}<span style="color:#0369a1;">${Math.round(slaMinutes / 60)} ${isAr ? 'ساعة' : 'hours'}</span>
                </div>
                ${critText ? `<div style="font-size:0.85em; color:#334155; margin-bottom:6px; line-height:1.4;"><b>${isAr ? 'معيار الإنجاز: ' : 'Completion Criteria: '}</b>${critText}</div>` : ''}
                ${nextText}
                ${ctxHtml}
                ${reqsHtml}
            `;
        }
    }
    updateTaskInsertionSummary();
}

/**
 * handleCreateTask: إرسال طلب إنشاء المهمة الجديدة إلى (/api/v1/tasks) وتحديث الجدول والمؤشرات.
 */
async function handleCreateTask(e) {
    e.preventDefault();
    const title = document.getElementById('task-title').value.trim();
    if (!title) {
        alert(currentLang === 'ar' ? 'يرجى إدخال عنوان المهمة' : 'Please enter a task title');
        return;
    }

    const payload = {
        template_id: document.getElementById('task-template-select')?.value || null,
        title: title,
        due_at: document.getElementById('task-due').value ? new Date(document.getElementById('task-due').value).toISOString() : null,
        priority: document.getElementById('task-pri').value,
        assigned_user_id: document.getElementById('task-agent').value || null,
        customer_id: document.getElementById('task-cust').value || null,
        lead_id: document.getElementById('task-lead').value || null,
        opportunity_id: document.getElementById('task-opp').value || null,
        parent_task_id: document.getElementById('task-parent-id')?.value || null,
        replace_previous_task: document.getElementById('task-replace-previous')?.value === 'true',
        status: 'OPEN'
    };

    try {
        const res = await fetch(`${API_BASE}/api/v1/tasks`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });
        if (!res.ok) {
            const rawText = await res.text();
            let errDetail = rawText;
            try {
                const err = JSON.parse(rawText);
                errDetail = err.detail || (err.error && err.error.message) || JSON.stringify(err);
            } catch (_) {}
            throw new Error(errDetail);
        }
        closeModal('modal-task');
        document.getElementById('task-form').reset();
        clearSelectedTaskRow();
        loadTasks();
        loadSummary();
        alert(currentLang === 'ar' ? 'تم إنشاء وإدراج المهمة للمسار بنجاح!' : 'Task created and inserted in workflow successfully!');
    } catch (err) {
        alert((currentLang === 'ar' ? 'خطأ في إنشاء المهمة: ' : 'Error creating task: ') + err.message);
    }
}

/**
 * onActTypeChange: ضبط الحقول التوضيحية في نافذة النشاط عند تغيير نوع النشاط (اتصال / معاينة / اجتماع).
 */
function onActTypeChange() {
    const actType = document.getElementById('act-type-select').value;
    const subjInput = document.getElementById('act-subject');
    if (actType === 'VIEWING' && (!subjInput.value || subjInput.value.startsWith('Follow-up') || subjInput.value.startsWith('Property viewing') || subjInput.value.startsWith('معاينة'))) {
        subjInput.value = currentLang === 'ar' ? 'معاينة عقار مع العميل' : 'Property viewing with client';
    }
}

/**
 * openNewActivityModal: تهيئة وفتح نافذة تسجيل نشاط جديد مع دعم التعبئة المسبقة لبيانات المعاينة أو الاتصال.
 */
async function openNewActivityModal(prefill = {}) {
    try {
        await ensureReferenceDataLoaded();

        if (prefill.opportunityId && !taskModalOpportunities.some(o => o.opportunity_id === prefill.opportunityId)) {
            try {
                const r = await fetch(`${API_BASE}/api/v1/opportunities/${prefill.opportunityId}`);
                if (r.ok) {
                    const d = (await r.json()).data;
                    if (d) taskModalOpportunities.unshift(d);
                }
            } catch (_) {}
        }
        if (prefill.leadId && !taskModalLeads.some(l => l.lead_id === prefill.leadId)) {
            try {
                const r = await fetch(`${API_BASE}/api/v1/leads/${prefill.leadId}`);
                if (r.ok) {
                    const d = (await r.json()).data;
                    if (d) taskModalLeads.unshift(d);
                }
            } catch (_) {}
        }
        if (prefill.customerId && !taskModalCustomers.some(c => c.customer_id === prefill.customerId)) {
            try {
                const r = await fetch(`${API_BASE}/api/v1/customers/${prefill.customerId}`);
                if (r.ok) {
                    const d = (await r.json()).data;
                    if (d) taskModalCustomers.unshift(d);
                }
            } catch (_) {}
        }

        // Initialize all dropdowns with cascading
        syncCascadingDropdowns({ agentId: 'act-agent', custId: 'act-cust', leadId: 'act-lead', oppId: 'act-opp', trigger: null });

        if (prefill.opportunityId) {
            document.getElementById('act-opp').value = prefill.opportunityId;
            onActOppChange();
        } else if (prefill.leadId) {
            document.getElementById('act-lead').value = prefill.leadId;
            onActLeadChange();
        } else if (prefill.customerId) {
            document.getElementById('act-cust').value = prefill.customerId;
            onActCustomerChange();
        }

        if (prefill.agentId && document.getElementById('act-agent')) {
            document.getElementById('act-agent').value = prefill.agentId;
        }

        if (prefill.activityType) {
            document.getElementById('act-type-select').value = prefill.activityType;
        }
        if (prefill.status) {
            document.getElementById('act-status-select').value = prefill.status;
        }

        const subjInput = document.getElementById('act-subject');
        if (prefill.activityType === 'VIEWING') {
            subjInput.value = currentLang === 'ar' ? 'معاينة عقار مع العميل' : 'Property viewing with client';
        } else if (!subjInput.value) {
            subjInput.value = '';
        }

        // Default date/time to now
        const now = new Date();
        const pad = n => String(n).padStart(2, '0');
        const localIso = `${now.getFullYear()}-${pad(now.getMonth()+1)}-${pad(now.getDate())}T${pad(now.getHours())}:${pad(now.getMinutes())}`;
        const dtInput = document.getElementById('act-datetime');
        if (dtInput) dtInput.value = localIso;

        openModal('modal-activity');
    } catch (err) {
        alert("Failed to load options: " + err.message);
    }
}

/**
 * handleCreateActivity: حفظ النشاط الجديد عبر (/api/v1/activities) وتحديث سجل الأنشطة والمؤشرات.
 */
async function handleCreateActivity(e) {
    e.preventDefault();
    const dtVal = document.getElementById('act-datetime').value;
    const statusVal = document.getElementById('act-status-select').value;
    let scheduledAt = null;
    let completedAt = null;

    if (dtVal) {
        const iso = new Date(dtVal).toISOString();
        if (statusVal === 'PLANNED') {
            scheduledAt = iso;
        } else {
            completedAt = iso;
            scheduledAt = iso;
        }
    } else if (statusVal === 'COMPLETED') {
        completedAt = new Date().toISOString();
    }

    const payload = {
        activity_type_code: document.getElementById('act-type-select').value,
        subject: document.getElementById('act-subject').value,
        description: document.getElementById('act-desc').value || null,
        user_id: document.getElementById('act-agent').value || null,
        customer_id: document.getElementById('act-cust').value || null,
        lead_id: document.getElementById('act-lead').value || null,
        opportunity_id: document.getElementById('act-opp').value || null,
        status: statusVal,
        scheduled_at: scheduledAt,
        completed_at: completedAt
    };

    try {
        const res = await fetch(`${API_BASE}/api/v1/activities`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });
        if (!res.ok) throw new Error('Activity creation failed');
        closeModal('modal-activity');
        document.getElementById('act-form').reset();
        loadActivities();
        loadSummary();
        alert(currentLang === 'ar' ? 'تم تسجيل وتوثيق النشاط بنجاح!' : 'Activity logged successfully!');
    } catch (err) {
        alert("Error: " + err.message);
    }
}

/**
 * onCommAgentChange: مزامنة قوائم نافذة المراسلة الجديدة (العميل، الطلب، الفرصة) عند تغيير الموظف.
 */
function onCommAgentChange() { syncCascadingDropdowns({ agentId: 'comm-agent', custId: 'comm-cust', leadId: 'comm-lead', oppId: 'comm-opp', trigger: 'agent' }); }
/**
 * onCommCustomerChange: مزامنة قوائم نافذة المراسلة الجديدة عند تغيير العميل.
 */
function onCommCustomerChange() { syncCascadingDropdowns({ agentId: 'comm-agent', custId: 'comm-cust', leadId: 'comm-lead', oppId: 'comm-opp', trigger: 'customer' }); }
/**
 * onCommLeadChange: مزامنة قوائم نافذة المراسلة الجديدة عند تغيير الطلب.
 */
function onCommLeadChange() { syncCascadingDropdowns({ agentId: 'comm-agent', custId: 'comm-cust', leadId: 'comm-lead', oppId: 'comm-opp', trigger: 'lead' }); }
/**
 * onCommOppChange: مزامنة قوائم نافذة المراسلة الجديدة عند تغيير الفرصة.
 */
function onCommOppChange() { syncCascadingDropdowns({ agentId: 'comm-agent', custId: 'comm-cust', leadId: 'comm-lead', oppId: 'comm-opp', trigger: 'opp' }); }

/**
 * openNewCommModal: تهيئة وفتح نافذة توثيق مراسلة جديدة مع ربطها بالعميل والطلب والفرصة.
 */
async function openNewCommModal(prefill = {}) {
    try {
        await ensureReferenceDataLoaded();
        syncCascadingDropdowns({ agentId: 'comm-agent', custId: 'comm-cust', leadId: 'comm-lead', oppId: 'comm-opp', trigger: null });
        if (prefill.leadId) {
            const lEl = document.getElementById('comm-lead');
            if (lEl) { lEl.value = prefill.leadId; onCommLeadChange(); }
        } else if (prefill.oppId) {
            const oEl = document.getElementById('comm-opp');
            if (oEl) { oEl.value = prefill.oppId; onCommOppChange(); }
        } else if (prefill.customerId) {
            document.getElementById('comm-cust').value = prefill.customerId;
            onCommCustomerChange();
        } else if (prefill.agentId) {
            document.getElementById('comm-agent').value = prefill.agentId;
            onCommAgentChange();
        }
        openModal('modal-comm');
    } catch (err) {
        alert("Failed to load reference data: " + err.message);
    }
}

/**
 * handleCreateComm: إرسال وحفظ سجل المراسلة عبر (/api/v1/communications) وتحديث تبويب المراسلات.
 */
async function handleCreateComm(e) {
    e.preventDefault();
    const payload = {
        channel: document.getElementById('comm-chan').value,
        direction: document.getElementById('comm-direction').value,
        subject: document.getElementById('comm-subject').value || null,
        body: document.getElementById('comm-body').value,
        customer_id: document.getElementById('comm-cust').value || null,
        lead_id: document.getElementById('comm-lead')?.value || null,
        opportunity_id: document.getElementById('comm-opp')?.value || null,
        delivery_status: 'SENT'
    };

    try {
        const res = await fetch(`${API_BASE}/api/v1/communications`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });
        if (!res.ok) throw new Error('Communication creation failed');
        closeModal('modal-comm');
        loadComms();
        loadSummary();
        alert(currentLang === 'ar' ? 'تم تسجيل وتوثيق المراسلة بنجاح!' : 'Communication message logged successfully!');
    } catch (err) {
        alert("Error: " + err.message);
    }
}

window.registerTasksModule('08-activities-comms-and-modals');
