/**
 * ============================================================================
 * وحدة شاشة المهام (02): الفهارس المرجعية، أدلة التشغيل SOP، وبطاقات النتائج الديناميكية
 * File: src/ui/js/tasks/02-catalogs-sop-and-outcomes.js
 * ============================================================================
 * الهدف والمسؤولية:
 *   1. تحميل وتخزين الفهارس المرجعية (المدن، أنواع العقارات، الفروع، الوسطاء، المشاريع، المباني).
 *   2. إدارة قوائم تعيين وتوجيه الوسطاء حسب الفرع في مهمة (TASK_LEAD_ASSIGN).
 *   3. جلب وعرض دليل إجراءات التشغيل القياسية (SOP Step-by-Step Guide) ونماذج الملاحظات.
 *   4. رسم خيارات نتائج المهام (Outcome Cards) ديناميكياً من مصفوفة انتقالات قاعدة البيانات
 *      (workflow_templates.outcome_transitions) وإظهار الحقول المشروطة لكل نتيجة.
 *
 * المسارات الخلفية المرتبطة:
 *   - GET /api/v1/cities | /property-types | /branches | /users | /projects | /buildings
 *   - GET /api/v1/sop-guide/{code}
 * ============================================================================
 */

let referenceCities = [];
let referencePropertyTypes = [];
let referenceBranches = [];
let allReferenceUsers = [];
let referenceProjects = [];
let referenceBuildings = [];

/**
 * ensureReferenceCatalogsLoaded: تحميل الكتالوجات المرجعية (المدن، أنواع العقارات، الفروع، الموظفين، المشاريع، المباني) لمرة واحدة وتخزينها مؤقتاً.
 */
async function ensureReferenceCatalogsLoaded() {
    try {
        const promises = [];
        if (!workflowTemplatesLoaded || window.workflowTemplatesCatalog.length === 0) promises.push(loadWorkflowTemplates());
        if (referenceCities.length === 0) promises.push(apiRequest(`${API_BASE}/api/v1/cities`).then(r => { if (r && r.data) referenceCities = r.data; }));
        if (referencePropertyTypes.length === 0) promises.push(apiRequest(`${API_BASE}/api/v1/property-types`).then(r => { if (r && r.data) referencePropertyTypes = r.data; }));
        if (referenceBranches.length === 0) promises.push(apiRequest(`${API_BASE}/api/v1/branches`).then(r => { if (r && r.data) referenceBranches = r.data; }));
        if (allReferenceUsers.length === 0) promises.push(apiRequest(`${API_BASE}/api/v1/users`).then(r => { if (r && r.data) allReferenceUsers = r.data; }));
        if (referenceProjects.length === 0) promises.push(apiRequest(`${API_BASE}/api/v1/projects?page_size=100`).then(r => { if (r && r.data) referenceProjects = r.data; }));
        if (referenceBuildings.length === 0) promises.push(apiRequest(`${API_BASE}/api/v1/buildings?page_size=100`).then(r => { if (r && r.data) referenceBuildings = r.data; }));
        if (promises.length > 0) {
            await Promise.all(promises);
        }
    } catch (e) {
        console.error("Failed to load reference catalogs:", e);
    }
}

/**
 * populateCompProjectBuildings: تعبئة قوائم المشاريع والمباني داخل قسم التأهيل في نافذة تنفيذ المهمة.
 */
function populateCompProjectBuildings(selectedProjId = null, selectedBldId = null) {
    const isAr = currentLang === 'ar';
    const projSelect = document.getElementById('comp-project');
    const bldSelect = document.getElementById('comp-building');
    if (projSelect) {
        const prjDefault = isAr ? '-- كل المشاريع / غير محدد --' : '-- All Projects / Unspecified --';
        projSelect.innerHTML = `<option value="">${prjDefault}</option>` +
            referenceProjects.map(p => {
                const pName = isAr ? (p.name_ar || p.name_en) : (p.name_en || p.name_ar);
                return `<option value="${p.project_id}" ${p.project_id === selectedProjId ? 'selected' : ''}>🏗️ ${pName}</option>`;
            }).join('');
    }
    if (bldSelect) {
        onCompProjectChange(selectedBldId);
    }
}

/**
 * onCompProjectChange: تصفية قائمة المباني تلقائياً عند اختيار مشروع عقاري في نافذة تنفيذ المهمة.
 */
function onCompProjectChange(preferredBldId = null) {
    const isAr = currentLang === 'ar';
    const projSelect = document.getElementById('comp-project');
    const bldSelect = document.getElementById('comp-building');
    if (!bldSelect) return;
    const projId = projSelect ? projSelect.value : '';
    const curBld = preferredBldId || bldSelect.value;
    let filtered = referenceBuildings;
    if (projId) {
        filtered = referenceBuildings.filter(b => b.project_id === projId);
    }
    const bldDefault = isAr ? '-- كل المباني / مستقل --' : '-- All Buildings / Standalone --';
    bldSelect.innerHTML = `<option value="">${bldDefault}</option>` +
        filtered.map(b => {
            const bName = b.name || b.building_code;
            const flText = b.floors_count ? ` (${b.floors_count} ${isAr ? 'أدوار' : 'floors'})` : '';
            return `<option value="${b.building_id}" ${b.building_id === curBld ? 'selected' : ''}>🏢 ${bName}${flText}</option>`;
        }).join('');
    if (curBld && filtered.some(b => b.building_id === curBld)) {
        bldSelect.value = curBld;
    } else if (!preferredBldId) {
        bldSelect.value = '';
    }
}

/**
 * onCompBuildingChange: مزامنة المشروع التابع له المبنى المختار تلقائياً في نافذة تنفيذ المهمة.
 */
function onCompBuildingChange() {
    const projSelect = document.getElementById('comp-project');
    const bldSelect = document.getElementById('comp-building');
    if (!projSelect || !bldSelect) return;
    const bldId = bldSelect.value;
    if (!bldId) return;
    const bld = referenceBuildings.find(b => b.building_id === bldId);
    if (bld && bld.project_id && (!projSelect.value || projSelect.value !== bld.project_id)) {
        projSelect.value = bld.project_id;
    }
}

/**
 * populateTasksEditProjectBuildings: تعبئة قوائم المشاريع والمباني داخل نافذة تعديل بيانات الطلب العقاري.
 */
function populateTasksEditProjectBuildings(selectedProjId = null, selectedBldId = null) {
    const isAr = currentLang === 'ar';
    const projSelect = document.getElementById('tasks-edit-lead-project');
    const bldSelect = document.getElementById('tasks-edit-lead-building');
    if (projSelect) {
        const prjDefault = isAr ? '-- كل المشاريع / غير محدد --' : '-- All Projects / Unspecified --';
        projSelect.innerHTML = `<option value="">${prjDefault}</option>` +
            referenceProjects.map(p => {
                const pName = isAr ? (p.name_ar || p.name_en) : (p.name_en || p.name_ar);
                return `<option value="${p.project_id}" ${p.project_id === selectedProjId ? 'selected' : ''}>🏗️ ${pName}</option>`;
            }).join('');
    }
    if (bldSelect) {
        onTasksEditProjectChange(selectedBldId);
    }
}

/**
 * onTasksEditProjectChange: تحديث المباني التابعة للمشروع المختار في نافذة تعديل الطلب.
 */
function onTasksEditProjectChange(preferredBldId = null) {
    const isAr = currentLang === 'ar';
    const projSelect = document.getElementById('tasks-edit-lead-project');
    const bldSelect = document.getElementById('tasks-edit-lead-building');
    if (!bldSelect) return;
    const projId = projSelect ? projSelect.value : '';
    const curBld = preferredBldId || bldSelect.value;
    let filtered = referenceBuildings;
    if (projId) {
        filtered = referenceBuildings.filter(b => b.project_id === projId);
    }
    const bldDefault = isAr ? '-- كل المباني / مستقل --' : '-- All Buildings / Standalone --';
    bldSelect.innerHTML = `<option value="">${bldDefault}</option>` +
        filtered.map(b => {
            const bName = b.name || b.building_code;
            const flText = b.floors_count ? ` (${b.floors_count} ${isAr ? 'أدوار' : 'floors'})` : '';
            return `<option value="${b.building_id}" ${b.building_id === curBld ? 'selected' : ''}>🏢 ${bName}${flText}</option>`;
        }).join('');
    if (curBld && filtered.some(b => b.building_id === curBld)) {
        bldSelect.value = curBld;
    } else if (!preferredBldId) {
        bldSelect.value = '';
    }
}

/**
 * onTasksEditBuildingChange: مزامنة المشروع تلقائياً عند اختيار مبنى في نافذة تعديل الطلب.
 */
function onTasksEditBuildingChange() {
    const projSelect = document.getElementById('tasks-edit-lead-project');
    const bldSelect = document.getElementById('tasks-edit-lead-building');
    if (!projSelect || !bldSelect) return;
    const bldId = bldSelect.value;
    if (!bldId) return;
    const bld = referenceBuildings.find(b => b.building_id === bldId);
    if (bld && bld.project_id && (!projSelect.value || projSelect.value !== bld.project_id)) {
        projSelect.value = bld.project_id;
    }
}

/**
 * populateBranchAgentsForAssign: تجهيز قائمة الفروع والوسطاء في مهمة توجيه وتعيين الطلب (TASK_LEAD_ASSIGN) مع تعيين مدير الفرع افتراضياً.
 */
function populateBranchAgentsForAssign(taskLead, taskItem) {
    const isAr = currentLang === 'ar';
    const branchSelect = document.getElementById('comp-assign-branch-select');
    const agentSelect = document.getElementById('comp-assign-agent-id');
    const infoDiv = document.getElementById('comp-assign-agent-info');
    if (infoDiv) infoDiv.style.display = 'none';

    if (!branchSelect || !agentSelect) return;

    let defaultBranchId = (taskLead && taskLead.branch_id) || (taskItem && taskItem.branch_id) || '';

    let branchOptions = `<option value="">${isAr ? '-- جميع الفروع --' : '-- All Branches --'}</option>`;
    referenceBranches.forEach(b => {
        const bName = isAr ? b.name : (b.name_en || b.name);
        const cityPart = b.city_name_ar ? ` (${b.city_name_ar})` : '';
        branchOptions += `<option value="${b.branch_id}">${bName}${cityPart}</option>`;
    });
    branchSelect.innerHTML = branchOptions;

    if (defaultBranchId) {
        branchSelect.value = defaultBranchId;
    }

    const defaultAgentId = (taskLead && taskLead.assigned_user_id) || (taskItem && taskItem.assigned_user_id) || '';
    renderAgentsForSelectedBranch(defaultAgentId);
}

/**
 * onAssignBranchChange: إعادة رسم قائمة الوسطاء عند تغيير الفرع المختار في مهمة التعيين.
 */
function onAssignBranchChange() {
    renderAgentsForSelectedBranch();
}

/**
 * renderAgentsForSelectedBranch: عرض وسطاء ومدير الفرع المحدد مع إبراز المسمى الوظيفي لكل موظف.
 */
function renderAgentsForSelectedBranch(preselectedAgentId) {
    const isAr = currentLang === 'ar';
    const branchSelect = document.getElementById('comp-assign-branch-select');
    const agentSelect = document.getElementById('comp-assign-agent-id');
    const infoDiv = document.getElementById('comp-assign-agent-info');
    if (!agentSelect) return;

    const selectedBranchId = branchSelect ? branchSelect.value : '';

    let filteredUsers = allReferenceUsers;
    if (selectedBranchId) {
        filteredUsers = allReferenceUsers.filter(u => u.branch_id === selectedBranchId);
    }

    if (filteredUsers.length === 0) {
        agentSelect.innerHTML = `<option value="">${isAr ? '⚠️ لا يوجد وسطاء مسجلين في هذا الفرع' : '⚠️ No agents found in this branch'}</option>`;
        if (infoDiv) infoDiv.style.display = 'none';
        return;
    }

    let html = `<option value="">${isAr ? '-- اختر وسيطاً من قائمة الفرع (' + filteredUsers.length + ') --' : '-- Select Agent (' + filteredUsers.length + ') --'}</option>`;
    filteredUsers.forEach(u => {
        let roleDisp = '';
        if (isAr) {
            roleDisp = u.role_titles_ar || (u.role_names_ar && u.role_names_ar.join('، ')) || 'وسيط عقاري';
        } else {
            roleDisp = (u.role_names_en && u.role_names_en.join(', ')) || 'Agent';
        }
        const bPart = (!selectedBranchId && u.branch_name) ? ` [${u.branch_name}]` : '';
        html += `<option value="${u.user_id}">${u.full_name} (${roleDisp})${bPart}</option>`;
    });
    agentSelect.innerHTML = html;

    if (preselectedAgentId && filteredUsers.some(u => u.user_id === preselectedAgentId)) {
        agentSelect.value = preselectedAgentId;
        onAssignAgentSelected();
    } else if (infoDiv) {
        infoDiv.style.display = 'none';
    }
}

/**
 * onAssignAgentSelected: تحديث بطاقة الوسيط المختار للتكليف بالمهمة.
 */
function onAssignAgentSelected() {
    const isAr = currentLang === 'ar';
    const agentSelect = document.getElementById('comp-assign-agent-id');
    const infoDiv = document.getElementById('comp-assign-agent-info');
    if (!agentSelect || !infoDiv) return;

    const agentId = agentSelect.value;
    if (!agentId) {
        infoDiv.style.display = 'none';
        return;
    }

    const agent = allReferenceUsers.find(u => u.user_id === agentId);
    if (!agent) {
        infoDiv.style.display = 'none';
        return;
    }

    const roleDisp = isAr 
        ? (agent.role_titles_ar || (agent.role_names_ar && agent.role_names_ar.join('، ')) || 'وسيط مبيعات')
        : ((agent.role_names_en && agent.role_names_en.join(', ')) || 'Sales Agent');

    infoDiv.style.display = 'block';
    infoDiv.innerHTML = `
        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
            <div>
                <strong>👤 ${agent.full_name}</strong>
                <span style="font-size:0.85em; color:var(--text-muted); margin-inline-start:6px;">(${roleDisp})</span>
            </div>
            <div style="font-size:0.82em; color:#0369a1; font-weight:600;">
                ${agent.branch_name ? `🏢 ${agent.branch_name}` : ''}
            </div>
        </div>
        <div style="margin-top:6px; display:flex; gap:16px; font-size:0.82em; color:var(--text-muted); flex-wrap:wrap;">
            ${agent.mobile ? `<span>📱 <strong>${agent.mobile}</strong></span>` : ''}
            ${agent.email ? `<span>✉️ ${agent.email}</span>` : ''}
            ${agent.employee_no ? `<span>🆔 ${agent.employee_no}</span>` : ''}
        </div>
    `;
}

let currentSopSampleNotes = '';
/**
 * loadTaskSopGuide: جلب وعرض دليل إجراءات التشغيل القياسية (SOP Step-by-Step Guide) الخاص بقالب المهمة الحالي داخل نافذة التنفيذ.
 */
async function loadTaskSopGuide(templateId, taskId, taskTitle) {
    const contentEl = document.getElementById('comp-sop-steps-content');
    if (!contentEl) return;
    const isAr = currentLang === 'ar';
    contentEl.innerHTML = `<div style="text-align:center; padding:10px; color:#64748b;">${isAr ? 'جاري تحميل خطوات التنفيذ المعتمدة...' : 'Loading SOP execution steps...'}</div>`;
    const codeToQuery = templateId || taskId || taskTitle;
    try {
        const res = await apiRequest(`/api/v1/sop-guide/${encodeURIComponent(codeToQuery)}`);
        const g = res.data;
        if (!g) {
            throw new Error("No guide data returned");
        }
        let steps = isAr ? g.execution_steps_ar : g.execution_steps_en;
        while (typeof steps === 'string') {
            try { steps = JSON.parse(steps); } catch (e) { break; }
        }
        if (!Array.isArray(steps)) steps = [];
        steps = steps.map((s, idx) => {
            if (typeof s === 'string') {
                return { step_no: idx + 1, title: s, description: '' };
            }
            return {
                step_no: s.step_no || (idx + 1),
                title: s.title || (isAr ? `الخطوة ${idx + 1}` : `Step ${idx + 1}`),
                description: s.description || ''
            };
        });
        currentSopSampleNotes = isAr ? (g.sample_notes_ar || '') : (g.sample_notes_en || '');

        let stepsHtml = '';
        if (steps && steps.length > 0) {
            stepsHtml = `
                <div style="display:flex; flex-direction:column; gap:8px; margin-bottom:12px;">
                    ${steps.map(s => `
                        <div style="background:white; border:1px solid #bae6fd; border-radius:6px; padding:8px 10px; display:flex; gap:10px; align-items:flex-start;">
                            <span style="background:#0284c7; color:white; border-radius:50%; width:22px; height:22px; display:inline-flex; align-items:center; justify-content:center; font-weight:800; font-size:0.75em; flex-shrink:0;">
                                ${s.step_no}
                            </span>
                            <div style="flex:1;">
                                <div style="font-weight:700; color:#0f172a; font-size:0.9em;">${s.title}</div>
                                ${s.description ? `<div style="font-size:0.82em; color:#475569; margin-top:2px; line-height:1.4;">${s.description}</div>` : ''}
                            </div>
                        </div>
                    `).join('')}
                </div>
            `;
        }

        const reqNow = isAr ? g.required_now_ar : g.required_now_en;
        const compCrit = isAr ? (g.completion_criteria_ar || g.completion_criteria) : (g.completion_criteria_en || g.completion_criteria_ar || g.completion_criteria);
        const mandRules = isAr ? g.mandatory_conditions_ar : g.mandatory_conditions_en;

        contentEl.innerHTML = `
            <div style="line-height:1.5;">
                ${reqNow ? `
                    <div style="background:#f0fdf4; border:1px solid #bbf7d0; border-radius:6px; padding:8px 10px; margin-bottom:8px; font-size:0.84em; color:#166534;">
                        ⚡ <strong>${isAr ? 'المطلوب إنجازه الآن: ' : 'Required Action: '}</strong> ${reqNow}
                    </div>
                ` : ''}
                ${compCrit ? `
                    <div style="background:#f8fafc; border:1px solid #e2e8f0; border-radius:6px; padding:8px 10px; margin-bottom:8px; font-size:0.82em; color:#334155;">
                        📋 <strong>${isAr ? 'معيار الإنجاز والاعتماد: ' : 'Completion Criteria: '}</strong> ${compCrit}
                    </div>
                ` : ''}
                <div style="font-size:0.82em; color:#0369a1; margin-bottom:8px;">
                    🎯 <strong>${isAr ? 'الهدف: ' : 'Goal: '}</strong> ${isAr ? g.step_goal_ar : g.step_goal_en}
                </div>
                ${mandRules ? `
                    <div style="background:#fffbeb; border:1px solid #fde68a; border-radius:6px; padding:8px 10px; margin-bottom:8px; font-size:0.82em; color:#92400e;">
                        ⚖️ <strong>${isAr ? 'الشروط الإلزامية: ' : 'Mandatory Rules: '}</strong> ${mandRules}
                    </div>
                ` : ''}
                ${stepsHtml}
                ${currentSopSampleNotes ? `
                    <div style="background:#fefce8; border:1px solid #fef08a; border-radius:6px; padding:8px 10px; margin-bottom:8px;">
                        <div style="display:flex; justify-content:space-between; align-items:center; gap:6px; margin-bottom:4px;">
                            <span style="font-size:0.8em; font-weight:700; color:#854d0e;">📝 ${isAr ? 'نموذج الملاحظات المقترح:' : 'Suggested Notes Template:'}</span>
                            <button type="button" onclick="applySampleNotes()" style="background:#fef08a; color:#713f12; border:1px solid #fde047; border-radius:4px; padding:2px 8px; font-size:0.75em; font-weight:700; cursor:pointer;">
                                📋 ${isAr ? 'استخدام هذا النموذج' : 'Use Template'}
                            </button>
                        </div>
                        <div style="font-size:0.82em; color:#713f12; font-family:sans-serif;">${currentSopSampleNotes}</div>
                    </div>
                ` : ''}
                <div style="font-size:0.78em; color:#64748b;">
                    🚀 <strong>${isAr ? 'النتيجة بعد الحفظ: ' : 'Upon Save: '}</strong> ${isAr ? g.consequence_ar : g.consequence_en}
                </div>
            </div>
        `;
    } catch (err) {
        console.warn('loadTaskSopGuide fallback used:', err);
        currentSopSampleNotes = isAr ? 'تم استكمال الإجراء بنجاح ومطابقة كافة الشروط والمتطلبات مع العميل.' : 'Procedure completed successfully and all requirements confirmed with client.';
        contentEl.innerHTML = `
            <div style="line-height:1.5;">
                <div style="font-size:0.82em; color:#0369a1; margin-bottom:8px;">
                    🎯 <strong>${isAr ? 'الهدف: ' : 'Goal: '}</strong> ${isAr ? 'استكمال الإجراء التشغيلي وتوثيق المعطيات المطلوبة بدقة.' : 'Complete operational procedure and document required outcomes.'}
                </div>
                <div style="display:flex; flex-direction:column; gap:8px; margin-bottom:12px;">
                    <div style="background:white; border:1px solid #bae6fd; border-radius:6px; padding:8px 10px; display:flex; gap:10px; align-items:flex-start;">
                        <span style="background:#0284c7; color:white; border-radius:50%; width:20px; height:20px; display:inline-flex; align-items:center; justify-content:center; font-weight:800; font-size:0.75em; flex-shrink:0;">1</span>
                        <div style="flex:1;">
                            <div style="font-weight:700; color:#0f172a; font-size:0.9em;">${isAr ? 'مراجعة بيانات الطلب والمهمة' : 'Review Task and Context'}</div>
                            <div style="font-size:0.82em; color:#475569; margin-top:2px;">${isAr ? 'الاطلاع على تفاصيل الطلب والعميل وسجل الملاحظات السابقة.' : 'Inspect customer request details and previous operational notes.'}</div>
                        </div>
                    </div>
                    <div style="background:white; border:1px solid #bae6fd; border-radius:6px; padding:8px 10px; display:flex; gap:10px; align-items:flex-start;">
                        <span style="background:#0284c7; color:white; border-radius:50%; width:20px; height:20px; display:inline-flex; align-items:center; justify-content:center; font-weight:800; font-size:0.75em; flex-shrink:0;">2</span>
                        <div style="flex:1;">
                            <div style="font-weight:700; color:#0f172a; font-size:0.9em;">${isAr ? 'تنفيذ الإجراء المطلوب واستيفاء المعطيات' : 'Execute Procedure'}</div>
                            <div style="font-size:0.82em; color:#475569; margin-top:2px;">${isAr ? 'التواصل المباشر مع العميل واستيفاء الحقول والملاحظات الإلزامية.' : 'Execute action with customer and gather necessary data or inputs.'}</div>
                        </div>
                    </div>
                    <div style="background:white; border:1px solid #bae6fd; border-radius:6px; padding:8px 10px; display:flex; gap:10px; align-items:flex-start;">
                        <span style="background:#0284c7; color:white; border-radius:50%; width:20px; height:20px; display:inline-flex; align-items:center; justify-content:center; font-weight:800; font-size:0.75em; flex-shrink:0;">3</span>
                        <div style="flex:1;">
                            <div style="font-weight:700; color:#0f172a; font-size:0.9em;">${isAr ? 'تدقيق الشروط والامتثال' : 'Verify Compliance'}</div>
                            <div style="font-size:0.82em; color:#475569; margin-top:2px;">${isAr ? 'التأكد من اكتمال المعايير وصحة الأرقام المدخلة.' : 'Verify conditions and accuracy of entered business values.'}</div>
                        </div>
                    </div>
                    <div style="background:white; border:1px solid #bae6fd; border-radius:6px; padding:8px 10px; display:flex; gap:10px; align-items:flex-start;">
                        <span style="background:#0284c7; color:white; border-radius:50%; width:20px; height:20px; display:inline-flex; align-items:center; justify-content:center; font-weight:800; font-size:0.75em; flex-shrink:0;">4</span>
                        <div style="flex:1;">
                            <div style="font-weight:700; color:#0f172a; font-size:0.9em;">${isAr ? 'حفظ النتيجة واعتماد إنجاز المهمة' : 'Save & Complete Task'}</div>
                            <div style="font-size:0.82em; color:#475569; margin-top:2px;">${isAr ? 'اختيار نتيجة الإنجاز وتدوين الملاحظات والضغط على زر الحفظ.' : 'Select outcome, commit detailed notes, and save.'}</div>
                        </div>
                    </div>
                </div>
                <div style="background:#fefce8; border:1px solid #fef08a; border-radius:6px; padding:8px 10px; margin-bottom:8px;">
                    <div style="display:flex; justify-content:space-between; align-items:center; gap:6px; margin-bottom:4px;">
                        <span style="font-size:0.8em; font-weight:700; color:#854d0e;">📝 ${isAr ? 'نموذج الملاحظات المقترح:' : 'Suggested Notes Template:'}</span>
                        <button type="button" onclick="applySampleNotes()" style="background:#fef08a; color:#713f12; border:1px solid #fde047; border-radius:4px; padding:2px 8px; font-size:0.75em; font-weight:700; cursor:pointer;">
                            📋 ${isAr ? 'استخدام هذا النموذج' : 'Use Template'}
                        </button>
                    </div>
                    <div style="font-size:0.82em; color:#713f12; font-family:sans-serif;">${currentSopSampleNotes}</div>
                </div>
                <div style="font-size:0.78em; color:#64748b;">
                    🚀 <strong>${isAr ? 'النتيجة بعد الحفظ: ' : 'Upon Save: '}</strong> ${isAr ? 'إغلاق المهمة بنجاح وتحديث مسار تاريخ الطلب.' : 'Completes task and updates CRM history audit log.'}
                </div>
            </div>
        `;
    }
}

/**
 * applySampleNotes: إدراج نموذج الملاحظات الاسترشادي المعتمد من دليل SOP في حقل ملاحظات المهمة بضغطة واحدة.
 */
function applySampleNotes() {
    if (currentSopSampleNotes) {
        const notesInput = document.getElementById('comp-notes');
        if (notesInput) {
            notesInput.value = currentSopSampleNotes;
            notesInput.focus();
        }
    }
}

/**
 * openSopHelpModal: فتح نافذة المساعدة التفصيلية المنبثقة لشرح خطوات وضوابط تنفيذ المهمة قبل فتحها.
 */
async function openSopHelpModal(code, title) {
    const isAr = currentLang === 'ar';
    const modal = document.getElementById('modal-sop-help');
    const titleEl = document.getElementById('sop-help-modal-title');
    const bodyEl = document.getElementById('sop-help-modal-body');
    if (!modal || !bodyEl) return;
    titleEl.textContent = `💡 ${isAr ? 'دليل تنفيذ المهمة: ' : 'Task Execution Guide: '} ${title || code}`;
    bodyEl.innerHTML = `<div style="text-align:center; padding:30px; color:#64748b;">${isAr ? 'جاري تحميل الدليل...' : 'Loading guide...'}</div>`;
    openModal('modal-sop-help');
    try {
        const res = await apiRequest(`/api/v1/sop-guide/${encodeURIComponent(code)}`);
        const g = res.data;
        let steps = isAr ? g.execution_steps_ar : g.execution_steps_en;
        while (typeof steps === 'string') {
            try { steps = JSON.parse(steps); } catch (e) { break; }
        }
        if (!Array.isArray(steps)) steps = [];
        steps = steps.map((s, idx) => {
            if (typeof s === 'string') {
                return { step_no: idx + 1, title: s, description: '' };
            }
            return {
                step_no: s.step_no || (idx + 1),
                title: s.title || (isAr ? `الخطوة ${idx + 1}` : `Step ${idx + 1}`),
                description: s.description || ''
            };
        });
        const sample = isAr ? (g.sample_notes_ar || '') : (g.sample_notes_en || '');

        let stepsHtml = '';
        if (steps && steps.length > 0) {
            stepsHtml = `
                <div style="margin-top:14px;">
                    <div style="font-weight:800; color:#0f172a; margin-bottom:10px; font-size:0.95em;">
                        🔢 ${isAr ? 'الخطوات التنفيذية خطوة بخطوة:' : 'Step-by-Step Execution Roadmap:'}
                    </div>
                    <div style="display:flex; flex-direction:column; gap:10px;">
                        ${steps.map(s => `
                            <div style="background:#f8fafc; border:1px solid #e2e8f0; border-radius:8px; padding:12px; display:flex; gap:12px; align-items:flex-start;">
                                <span style="background:#0284c7; color:white; border-radius:50%; width:26px; height:26px; display:inline-flex; align-items:center; justify-content:center; font-weight:800; font-size:0.85em; flex-shrink:0;">
                                    ${s.step_no}
                                </span>
                                <div style="flex:1;">
                                    <div style="font-weight:700; color:#0f172a; font-size:0.95em;">${s.title}</div>
                                    ${s.description ? `<div style="font-size:0.88em; color:#475569; margin-top:4px; line-height:1.5;">${s.description}</div>` : ''}
                                </div>
                            </div>
                        `).join('')}
                    </div>
                </div>
            `;
        }

        let taskRibbonHtml = '';
        const matchedTask = (typeof tasksData !== 'undefined' && tasksData) ? tasksData.find(x => x.template_id === code || x.task_id === code || x.title === title) : null;
        if (matchedTask && (matchedTask.inquiry_type || matchedTask.preferred_property_type_name_ar || matchedTask.preferred_property_type_name)) {
            const rawInq = (matchedTask.inquiry_type || '').toUpperCase();
            let inqLabel = isAr ? 'طلب عقاري' : 'Inquiry';
            let inqBg = '#eff6ff';
            let inqColor = '#1d4ed8';
            let inqBorder = '#bfdbfe';
            let inqIcon = '🎯';
            if (rawInq === 'RENT') {
                inqLabel = isAr ? 'إيجار' : 'Rent';
                inqBg = '#f0fdf4'; inqColor = '#15803d'; inqBorder = '#bbf7d0'; inqIcon = '🔑';
            } else if (rawInq === 'INVEST' || rawInq === 'INVESTMENT') {
                inqLabel = isAr ? 'استثمار' : 'Invest';
                inqBg = '#f5f3ff'; inqColor = '#6d28d9'; inqBorder = '#ddd6fe'; inqIcon = '💼';
            } else if (rawInq === 'BUY') {
                inqLabel = isAr ? 'شراء' : 'Buy';
                inqBg = '#eff6ff'; inqColor = '#1d4ed8'; inqBorder = '#bfdbfe'; inqIcon = '🏠';
            }
            const pTypeName = isAr 
                ? (matchedTask.preferred_property_type_name_ar || matchedTask.preferred_property_type_name || '') 
                : (matchedTask.preferred_property_type_name || matchedTask.preferred_property_type_name_ar || '');
            
            taskRibbonHtml = `
                <div style="background:${inqBg}; border:1.5px solid ${inqBorder}; color:${inqColor}; border-radius:8px; padding:8px 12px; margin-bottom:12px; display:flex; align-items:center; gap:8px; font-weight:700; font-size:0.86em;">
                    <span>${inqIcon} ${inqLabel}</span>
                    ${pTypeName ? `<span>• 🏢 ${isAr ? 'نوع العقار المفضل:' : 'Preferred Property:'} ${pTypeName}</span>` : ''}
                    <span style="margin-inline-start:auto; background:white; padding:2px 8px; border-radius:4px; border:1px solid ${inqBorder};">${matchedTask.priority || 'NORMAL'}</span>
                </div>
            `;
        }

        const modalReqNow = isAr ? g.required_now_ar : g.required_now_en;
        const modalCompCrit = isAr ? (g.completion_criteria_ar || g.completion_criteria) : (g.completion_criteria_en || g.completion_criteria_ar || g.completion_criteria);
        const modalMandRules = isAr ? g.mandatory_conditions_ar : g.mandatory_conditions_en;

        bodyEl.innerHTML = `
            <div style="line-height:1.6;">
                ${taskRibbonHtml}
                <div style="background:#e0f2fe; border:1px solid #7dd3fc; border-radius:8px; padding:12px; margin-bottom:12px;">
                    <div style="font-weight:800; color:#0369a1; font-size:1em;">
                        ${isAr ? g.stage_name_ar : g.stage_name_en}
                    </div>
                    <div style="font-size:0.85em; color:#0284c7; margin-top:4px;">
                        👤 <strong>${isAr ? 'المسؤول المعتمد: ' : 'Responsible Role: '}</strong> ${isAr ? (g.current_responsible_ar || '--') : (g.current_responsible_en || '--')}
                    </div>
                </div>

                ${modalReqNow ? `
                    <div style="background:#f0fdf4; border:1px solid #86efac; border-radius:8px; padding:12px; margin-bottom:10px;">
                        <div style="font-weight:700; color:#166534; font-size:0.88em; margin-bottom:4px;">⚡ ${isAr ? 'المطلوب إنجازه الآن:' : 'Immediate Required Action:'}</div>
                        <div style="font-size:0.88em; color:#14532d;">${modalReqNow}</div>
                    </div>
                ` : ''}

                ${modalCompCrit ? `
                    <div style="background:#f8fafc; border:1px solid #cbd5e1; border-radius:8px; padding:12px; margin-bottom:10px;">
                        <div style="font-weight:700; color:#334155; font-size:0.88em; margin-bottom:4px;">📋 ${isAr ? 'معيار الإنجاز والاعتماد (Definition of Done):' : 'Completion Criteria:'}</div>
                        <div style="font-size:0.88em; color:#1e293b;">${modalCompCrit}</div>
                    </div>
                ` : ''}

                <div style="background:#f0f9ff; border:1px solid #bae6fd; border-radius:8px; padding:12px; margin-bottom:10px;">
                    <div style="font-weight:700; color:#0369a1; font-size:0.88em; margin-bottom:4px;">🎯 ${isAr ? 'الهدف من الإجراء:' : 'Objective:'}</div>
                    <div style="font-size:0.88em; color:#0c4a6e;">${isAr ? g.step_goal_ar : g.step_goal_en}</div>
                </div>

                ${modalMandRules ? `
                    <div style="background:#fffbeb; border:1px solid #fde68a; border-radius:8px; padding:12px; margin-bottom:10px;">
                        <div style="font-weight:700; color:#92400e; font-size:0.88em; margin-bottom:4px;">⚖️ ${isAr ? 'الشروط الإلزامية والقواعد النظامية:' : 'Mandatory Rules:'}</div>
                        <div style="font-size:0.88em; color:#78350f;">${modalMandRules}</div>
                    </div>
                ` : ''}

                ${stepsHtml}

                ${sample ? `
                    <div style="background:#fefce8; border:1.5px solid #fde047; border-radius:8px; padding:12px; margin-top:14px;">
                        <div style="font-weight:800; color:#713f12; font-size:0.88em; margin-bottom:6px;">📝 ${isAr ? 'نموذج إدخال الملاحظات والتوثيق المقترح:' : 'Suggested Notes Sample:'}</div>
                        <div style="background:white; border:1px solid #fef08a; border-radius:6px; padding:10px; font-size:0.88em; color:#451a03; font-family:monospace; line-height:1.5;">${sample}</div>
                    </div>
                ` : ''}

                <div style="background:#f1f5f9; border:1px solid #cbd5e1; border-radius:8px; padding:12px; margin-top:14px;">
                    <div style="font-weight:700; color:#334155; font-size:0.88em; margin-bottom:4px;">🚀 ${isAr ? 'ماذا سيحدث بعد التأكيد؟:' : 'System Consequences:'}</div>
                    <div style="font-size:0.88em; color:#475569;">${isAr ? g.consequence_ar : g.consequence_en}</div>
                </div>
            </div>
        `;
    } catch (err) {
        console.warn('openSopHelpModal error:', err);
        let taskRibbonHtml = '';
        const matchedTask = (typeof tasksData !== 'undefined' && tasksData) ? tasksData.find(x => x.template_id === code || x.task_id === code || x.title === title) : null;
        if (matchedTask && (matchedTask.inquiry_type || matchedTask.preferred_property_type_name_ar || matchedTask.preferred_property_type_name)) {
            const rawInq = (matchedTask.inquiry_type || '').toUpperCase();
            let inqLabel = isAr ? 'طلب عقاري' : 'Inquiry';
            let inqBg = '#eff6ff';
            let inqColor = '#1d4ed8';
            let inqBorder = '#bfdbfe';
            let inqIcon = '🎯';
            if (rawInq === 'RENT') {
                inqLabel = isAr ? 'إيجار' : 'Rent';
                inqBg = '#f0fdf4'; inqColor = '#15803d'; inqBorder = '#bbf7d0'; inqIcon = '🔑';
            } else if (rawInq === 'INVEST' || rawInq === 'INVESTMENT') {
                inqLabel = isAr ? 'استثمار' : 'Invest';
                inqBg = '#f5f3ff'; inqColor = '#6d28d9'; inqBorder = '#ddd6fe'; inqIcon = '💼';
            } else if (rawInq === 'BUY') {
                inqLabel = isAr ? 'شراء' : 'Buy';
                inqBg = '#eff6ff'; inqColor = '#1d4ed8'; inqBorder = '#bfdbfe'; inqIcon = '🏠';
            }
            const pTypeName = isAr 
                ? (matchedTask.preferred_property_type_name_ar || matchedTask.preferred_property_type_name || '') 
                : (matchedTask.preferred_property_type_name || matchedTask.preferred_property_type_name_ar || '');
            
            taskRibbonHtml = `
                <div style="background:${inqBg}; border:1.5px solid ${inqBorder}; color:${inqColor}; border-radius:8px; padding:8px 12px; margin-bottom:12px; display:flex; align-items:center; gap:8px; font-weight:700; font-size:0.86em;">
                    <span>${inqIcon} ${inqLabel}</span>
                    ${pTypeName ? `<span>• 🏢 ${isAr ? 'نوع العقار المفضل:' : 'Preferred Property:'} ${pTypeName}</span>` : ''}
                    <span style="margin-inline-start:auto; background:white; padding:2px 8px; border-radius:4px; border:1px solid ${inqBorder};">${matchedTask.priority || 'NORMAL'}</span>
                </div>
            `;
        }

        bodyEl.innerHTML = `
            <div style="line-height:1.6;">
                ${taskRibbonHtml}
                <div style="background:#e0f2fe; border:1px solid #7dd3fc; border-radius:8px; padding:12px; margin-bottom:12px;">
                    <div style="font-weight:800; color:#0369a1; font-size:1em;">
                        💡 ${isAr ? 'الدليل الإرشادي المعتمد للمهمة' : 'Standard Operating Guidance'}
                    </div>
                </div>
                <div style="background:#f8fafc; border:1px solid #e2e8f0; border-radius:8px; padding:12px; margin-bottom:10px;">
                    <div style="font-weight:700; color:#0f172a; margin-bottom:8px;">🔢 ${isAr ? 'الخطوات التنفيذية المعتمدة:' : 'Standard Steps:'}</div>
                    <ol style="margin:0; padding-right:20px; padding-left:20px; font-size:0.88em; color:#334155; line-height:1.7;">
                        <li>${isAr ? 'مراجعة متطلبات وتفاصيل الطلب والمهمة والأنشطة السابقة.' : 'Review task context and previous activities.'}</li>
                        <li>${isAr ? 'التواصل المباشر مع العميل واستيفاء البيانات والشروط الإلزامية.' : 'Engage customer and gather necessary details.'}</li>
                        <li>${isAr ? 'تدقيق الامتثال والتحقق من صحة المعطيات المدخلة.' : 'Verify compliance and data accuracy.'}</li>
                        <li>${isAr ? 'حفظ النتيجة والملاحظات في النظام لإغلاق المهمة رسمياً.' : 'Commit outcome and notes to complete task.'}</li>
                    </ol>
                </div>
            </div>
        `;
    }
}

// --- محرك رسم خيارات النتائج الديناميكية والتفاعل مع الحقول المشروطة ---
/**
 * renderDynamicTaskOutcomes: بناء وعرض بطاقات خيارات نتائج المهمة (Outcome Cards) ديناميكياً من جدول workflow_templates.outcome_transitions.
 */
function renderDynamicTaskOutcomes(templateId, isAr) {
    const container = document.getElementById('comp-outcome-options');
    if (!container) return;

    const tmpl = (window.workflowTemplatesCatalog || []).find(t => t.template_id === templateId);
    const transitions = (tmpl && tmpl.outcome_transitions) ? tmpl.outcome_transitions : null;

    if (!transitions || Object.keys(transitions).length === 0) {
        container.innerHTML = `
            <label class="outcome-card style-success selected">
                <div class="outcome-card-control">
                    <input type="radio" name="comp_outcome" value="COMPLETED" checked onchange="updateOutcomeSelectionState(this); handleDynamicOutcomeChange('COMPLETED', '${templateId}', '')">
                </div>
                <div class="outcome-card-content">
                    <div class="outcome-card-header">
                        <span class="outcome-card-title">${isAr ? '✓ إنجاز المهمة بنجاح' : '✓ Task Completed Successfully'}</span>
                        <span class="outcome-badge" style="background:#dcfce7; color:#15803d; border:1px solid #86efac;">${isAr ? 'اعتماد' : 'Complete'}</span>
                    </div>
                    <div class="outcome-card-desc">${isAr ? 'تم تنفيذ المطلوب وتحديث السجل وحفظ البيانات في النظام.' : 'Action finished, records updated and saved in system.'}</div>
                </div>
            </label>
        `;
        handleDynamicOutcomeChange('COMPLETED', templateId, '');
        return;
    }

    const keys = Object.keys(transitions).sort((a, b) => {
        const orderA = (transitions[a] && typeof transitions[a] === 'object' && transitions[a].sort_order !== undefined)
            ? transitions[a].sort_order : 999;
        const orderB = (transitions[b] && typeof transitions[b] === 'object' && transitions[b].sort_order !== undefined)
            ? transitions[b].sort_order : 999;
        return orderA - orderB;
    });
    let html = '';

    keys.forEach((key, idx) => {
        const val = transitions[key];
        const isRich = val && typeof val === 'object';
        const label = isRich ? (isAr ? (val.label_ar || val.label_en || key) : (val.label_en || val.label_ar || key)) : key;
        const desc = isRich ? (isAr ? (val.description_ar || '') : (val.description_en || '')) : '';
        const style = isRich ? (val.style || 'success') : 'success';
        const reqFields = isRich ? (val.requires_fields || '') : '';
        const isChecked = idx === 0 ? 'checked' : '';
        const isSelectedClass = idx === 0 ? 'selected' : '';

        let badgeBg = '#dcfce7';
        let badgeColor = '#15803d';
        let badgeBorder = '#86efac';

        if (style === 'warning') {
            badgeBg = '#ffedd5';
            badgeColor = '#c2410c';
            badgeBorder = '#fdba74';
        } else if (style === 'danger') {
            badgeBg = '#fee2e2';
            badgeColor = '#b91c1c';
            badgeBorder = '#fca5a5';
        } else if (style === 'info' || style === 'primary') {
            badgeBg = '#e0f2fe';
            badgeColor = '#0369a1';
            badgeBorder = '#7dd3fc';
        }

        // Determine Next Step / Action badge cleanly without undefined
        let stepBadge = '';
        const nextTmplId = isRich ? val.next_template_id : null;
        if (nextTmplId) {
            const nextTmpl = (window.workflowTemplatesCatalog || []).find(t => t.template_id === nextTmplId);
            let nextName = '';
            if (nextTmpl) {
                nextName = isAr
                    ? (nextTmpl.standard_title_ar || nextTmpl.title_ar || nextTmpl.title || nextTmpl.standard_title_en)
                    : (nextTmpl.standard_title_en || nextTmpl.title_en || nextTmpl.title || nextTmpl.standard_title_ar);
            }
            if (!nextName && WORKFLOW_TASK_TITLES[nextTmplId]) {
                nextName = isAr ? WORKFLOW_TASK_TITLES[nextTmplId].ar : WORKFLOW_TASK_TITLES[nextTmplId].en;
            }
            if (!nextName) {
                nextName = nextTmplId;
            }
            stepBadge = `<span class="outcome-badge" style="background:${badgeBg}; color:${badgeColor}; border:1px solid ${badgeBorder};" title="${nextTmplId}">➔ ${isAr ? 'الخطوة التالية: ' : 'Next: '}<strong>${nextName}</strong></span>`;
        } else if (isRich && val.next_template_id === null) {
            if (key === 'NONE_FOUND' || (val.label_ar && val.label_ar.includes('قائمة الانتظار'))) {
                stepBadge = `<span class="outcome-badge" style="background:#fffbeb; color:#b45309; border:1px solid #fde68a;" title="إبقاء الطلب مفتوحاً في قائمة الانتظار مع تذكير دوري كل 48 ساعة">⏳ ${isAr ? 'قائمة الانتظار (تذكير كل 48 ساعة)' : 'Waitlist (48h Reminders)'}</span>`;
            } else {
                stepBadge = `<span class="outcome-badge" style="background:#f1f5f9; color:#475569; border:1px solid #cbd5e1;">⏹️ ${isAr ? 'نهاية المسار (إغلاق)' : 'Terminal Close'}</span>`;
            }
        }

        html += `
            <label class="outcome-card style-${style} ${isSelectedClass}">
                <div class="outcome-card-control">
                    <input type="radio" name="comp_outcome" value="${key}" ${isChecked} onchange="updateOutcomeSelectionState(this); handleDynamicOutcomeChange('${key}', '${templateId}', '${reqFields}')">
                </div>
                <div class="outcome-card-content">
                    <div class="outcome-card-header">
                        <span class="outcome-card-title">${label}</span>
                        ${stepBadge}
                    </div>
                    ${desc ? `<div class="outcome-card-desc">${desc}</div>` : ''}
                </div>
            </label>
        `;
    });

    container.innerHTML = html;

    if (keys.length > 0) {
        const firstVal = transitions[keys[0]];
        const firstReq = (firstVal && typeof firstVal === 'object') ? (firstVal.requires_fields || '') : '';
        handleDynamicOutcomeChange(keys[0], templateId, firstReq);
    }
}

/**
 * updateOutcomeSelectionState: تحديث التمييز البصري لبطاقة النتيجة المختارة عند النقر على زر الاختيار (Radio).
 */
function updateOutcomeSelectionState(radioEl) {
    const container = document.getElementById('comp-outcome-options');
    if (!container) return;
    const cards = container.querySelectorAll('.outcome-card');
    cards.forEach(card => card.classList.remove('selected'));
    const parentCard = radioEl ? radioEl.closest('.outcome-card') : null;
    if (parentCard) {
        parentCard.classList.add('selected');
    }
}

/**
 * handleDynamicOutcomeChange: إظهار أو إخفاء الحقول الديناميكية الإلزامية (مثل موعد المتابعة، التسعير، التنازلات، الإيجار، العربون) بناءً على النتيجة المختارة.
 */
function handleDynamicOutcomeChange(outcome, templateId, reqFields) {
    // Callback toggle
    if (outcome === 'CALLBACK_REQUESTED' || reqFields === 'callback') {
        toggleCallbackFields(true);
        const cbInput = document.getElementById('comp-callback-datetime');
        if (cbInput) {
            const pad = (n) => String(n).padStart(2, '0');
            if (outcome === 'UNREACHABLE' || outcome === 'NO_ANSWER') {
                const d = new Date(Date.now() + 3 * 3600 * 1000);
                cbInput.value = `${d.getFullYear()}-${pad(d.getMonth()+1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
            } else if (outcome === 'CALLBACK_REQUESTED') {
                const d = new Date();
                d.setDate(d.getDate() + 1);
                d.setHours(11, 0, 0, 0);
                cbInput.value = `${d.getFullYear()}-${pad(d.getMonth()+1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
            }
        }
    } else {
        toggleCallbackFields(false);
    }

    // Qualification toggle
    if (outcome === 'QUALIFIED' || outcome === 'INFO_COMPLETED' || outcome === 'CONTACTED_QUALIFIED' || reqFields === 'qual') {
        toggleQualFields(true);
    } else if (templateId === 'TASK_LEAD_QUALIFY' || templateId === 'TASK_LEAD_COMPLETE_INFO' || templateId === 'TASK_SALES_LEAD_CONTACT_QUALIFY' || templateId === 'TASK_RENT_LEAD_CONTACT_QUALIFY' || templateId === 'TASK_INVEST_LEAD_CONTACT_QUALIFY' || templateId === 'TASK_LEAD_FOLLOWUP_QUALIFY' || templateId === 'TASK_INVEST_FOLLOWUP_QUALIFY') {
        toggleQualFields(false);
    }

    // Viewing schedule toggle
    if (outcome === 'SCHEDULED' || reqFields === 'viewing_schedule') {
        toggleViewingScheduleFields(true);
    } else if (templateId === 'TASK_VIEWING_SCHEDULE' || templateId === 'TASK_VIEWING_RESCHEDULE') {
        toggleViewingScheduleFields(false);
    }

    // Viewing report offer toggle
    if (outcome === 'INTERESTED' || outcome === 'OFFER_REQUESTED' || reqFields === 'offer') {
        toggleViewingReportOffer(true);
    } else if (templateId === 'TASK_VIEWING_REPORT' || templateId === 'TASK_RENT_VIEWING_FOLLOW_UP') {
        toggleViewingReportOffer(false);
    }

    // Offer concessions toggle (Stage 4 TASK_OFFER_SUBMIT with REQUIRES_APPROVAL or reqFields === 'offer_concessions')
    if (outcome === 'REQUIRES_APPROVAL' || reqFields === 'offer_concessions') {
        toggleOfferConcessionsFields(true);
    } else if (templateId === 'TASK_OFFER_SUBMIT') {
        toggleOfferConcessionsFields(false);
    }

    // Tenancy terms toggle (Stage 6 TASK_RENT_PREPARE_TENANCY when AGREEMENT_EXECUTED or reqFields === 'tenancy_terms')
    if (outcome === 'AGREEMENT_EXECUTED' || reqFields === 'tenancy_terms') {
        toggleTenancyTermsFields(true);
    } else if (templateId === 'TASK_RENT_PREPARE_TENANCY') {
        toggleTenancyTermsFields(false);
    }

    // Earnest deposit verification fields toggle (Stage 5 TASK_RESERVATION_DEPOSIT_FOLLOWUP)
    const depFieldsEl = document.getElementById('comp-deposit-verify-fields');
    if (depFieldsEl) {
        if (templateId === 'TASK_RESERVATION_DEPOSIT_FOLLOWUP' && (outcome === 'DEPOSIT_VERIFIED' || outcome === 'PAID' || outcome === 'CONFIRMED')) {
            depFieldsEl.style.display = 'block';
        } else {
            depFieldsEl.style.display = 'none';
        }
    }

    // Investment discount update
    if (templateId === 'TASK_INVEST_NEGOTIATE_PRICE_DISCOUNT' && window.updateNegotiatedPriceFields) {
        window.updateNegotiatedPriceFields(outcome);
    }
}

window.registerTasksModule('02-catalogs-sop-and-outcomes');
