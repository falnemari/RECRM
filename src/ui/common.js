/**
 * RECRM Unified Frontend Core Library (common.js)
 * مكتبة الواجهة الموحدة لنظام RECRM
 * 
 * Provides centralized API client, toast notifications, confirmation modals,
 * data formatting, and pagination helpers across all 12 operational portals.
 */

(function(window) {
    'use strict';

    // -------------------------------------------------------------------------
    // 1. Toast Notification System
    // -------------------------------------------------------------------------
    function ensureToastContainer() {
        let container = document.getElementById('recrm-toast-container');
        if (!container) {
            container = document.createElement('div');
            container.id = 'recrm-toast-container';
            container.style.cssText = `
                position: fixed;
                bottom: 24px;
                right: 24px;
                z-index: 99999;
                display: flex;
                flex-direction: column;
                gap: 10px;
                max-width: 420px;
                width: calc(100% - 48px);
                pointer-events: none;
                font-family: 'Cairo', 'Tajawal', 'Almarai', -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
            `;
            document.body.appendChild(container);
        }
        return container;
    }

    function showToast(message, type = 'info', duration = 3500) {
        if (!message) return;
        if (typeof message !== 'string') {
            message = message.message || JSON.stringify(message);
        }

        // Smart type detection if default 'info' was provided
        if (type === 'info') {
            const m = message.toLowerCase();
            if (m.includes('نجاح') || m.includes('بنجاح') || m.includes('تم ') || m.includes('success') || m.includes('saved') || m.includes('created') || m.includes('updated') || m.includes('copied') || m.includes('النسخ')) {
                type = 'success';
            } else if (m.includes('خطأ') || m.includes('فشل') || m.includes('error') || m.includes('failed') || m.includes('رفض') || m.includes('تعذر') || m.includes('غير مصرح')) {
                type = 'error';
            } else if (m.includes('تحذير') || m.includes('warning') || m.includes('يرجى') || m.includes('تنبيه') || m.includes('caution')) {
                type = 'warning';
            }
        }

        const container = ensureToastContainer();
        const toast = document.createElement('div');
        toast.className = `recrm-toast recrm-toast-${type}`;
        toast.style.cssText = `
            pointer-events: auto;
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 12px;
            padding: 12px 18px;
            border-radius: 10px;
            font-size: 0.9em;
            font-weight: 600;
            line-height: 1.4;
            box-shadow: 0 8px 24px -4px rgba(0, 0, 0, 0.18);
            direction: rtl;
            transition: all 0.25s ease-out;
            opacity: 0;
            transform: translateY(16px);
        `;

        let icon = 'ℹ️';
        let bg = '#1e293b';
        let textCol = '#ffffff';
        let borderCol = '#334155';

        if (type === 'success') {
            icon = '✓';
            bg = '#065f46';
            borderCol = '#059669';
        } else if (type === 'error' || type === 'danger') {
            icon = '✗';
            bg = '#991b1b';
            borderCol = '#dc2626';
        } else if (type === 'warning') {
            icon = '⚠️';
            bg = '#92400e';
            borderCol = '#d97706';
        } else if (type === 'info') {
            icon = 'ℹ️';
            bg = '#0c4a6e';
            borderCol = '#0284c7';
        }

        toast.style.background = bg;
        toast.style.color = textCol;
        toast.style.border = `1.5px solid ${borderCol}`;

        toast.innerHTML = `
            <div style="display: flex; align-items: center; gap: 10px; flex: 1;">
                <span style="font-size: 1.25em; line-height: 1;">${icon}</span>
                <span>${message}</span>
            </div>
            <button type="button" style="background: none; border: none; color: rgba(255,255,255,0.7); font-size: 1.2em; cursor: pointer; padding: 0 4px; line-height: 1;">&times;</button>
        `;

        const closeBtn = toast.querySelector('button');
        const dismiss = () => {
            toast.style.opacity = '0';
            toast.style.transform = 'translateY(16px)';
            setTimeout(() => { if (toast.parentNode) toast.parentNode.removeChild(toast); }, 250);
        };

        closeBtn.onclick = dismiss;
        container.appendChild(toast);

        // Animate in
        requestAnimationFrame(() => {
            toast.style.opacity = '1';
            toast.style.transform = 'translateY(0)';
        });

        if (duration > 0) {
            setTimeout(dismiss, duration);
        }

        // Backward compatibility: hide legacy #toast element to prevent double rendering
        const legacyToast = document.getElementById('toast');
        if (legacyToast) {
            legacyToast.style.display = 'none';
        }

        return toast;
    }

    // -------------------------------------------------------------------------
    // 2. Confirmation Modal System
    // -------------------------------------------------------------------------
    function confirmDialog({
        title = null,
        message = null,
        confirmText = null,
        cancelText = null,
        type = 'primary' // 'primary' | 'danger' | 'warning'
    }) {
        return new Promise((resolve) => {
            const isAr = (typeof currentLang !== 'undefined' && currentLang === 'ar') || 
                         (typeof window.currentLang !== 'undefined' && window.currentLang === 'ar') || 
                         (localStorage.getItem('recrm_lang') !== 'en');

            const resolvedTitle = title || (isAr ? 'تأكيد الإجراء' : 'Confirm Action');
            const resolvedMessage = message || (isAr ? 'هل أنت متأكد من رغبتك في متابعة هذا الإجراء؟' : 'Are you sure you want to proceed?');
            const resolvedConfirm = confirmText || (isAr ? 'تأكيد' : 'Confirm');
            const resolvedCancel = cancelText || (isAr ? 'إلغاء' : 'Cancel');

            const overlay = document.createElement('div');
            overlay.className = 'recrm-confirm-overlay';
            overlay.style.cssText = `
                position: fixed;
                top: 0; left: 0; right: 0; bottom: 0;
                background: rgba(15, 23, 42, 0.65);
                backdrop-filter: blur(2px);
                display: flex;
                align-items: center;
                justify-content: center;
                z-index: 100000;
                direction: ${isAr ? 'rtl' : 'ltr'};
                font-family: inherit;
            `;

            let confirmBtnBg = '#2563eb';
            if (type === 'danger') confirmBtnBg = '#dc2626';
            else if (type === 'warning') confirmBtnBg = '#d97706';

            overlay.innerHTML = `
                <div style="background: white; border-radius: 14px; max-width: 480px; width: 92%; overflow: hidden; box-shadow: 0 20px 25px -5px rgba(0, 0, 0, 0.25); animation: recrmModalIn 0.2s ease-out;">
                    <div style="padding: 18px 22px; background: #0f172a; color: white; display: flex; justify-content: space-between; align-items: center;">
                        <div style="font-weight: 700; font-size: 1.05em;">${resolvedTitle}</div>
                        <button type="button" class="recrm-close-x" style="background: none; border: none; color: #94a3b8; font-size: 1.4em; cursor: pointer; line-height: 1;">&times;</button>
                    </div>
                    <div style="padding: 22px; font-size: 0.95em; color: #334155; line-height: 1.6;">
                        ${resolvedMessage}
                    </div>
                    <div style="padding: 14px 22px; background: #f8fafc; border-top: 1px solid #e2e8f0; display: flex; justify-content: flex-end; gap: 10px;">
                        <button type="button" class="recrm-cancel-btn" style="background: #e2e8f0; color: #1e293b; border: none; padding: 8px 18px; border-radius: 6px; font-weight: 600; font-size: 0.9em; cursor: pointer;">${resolvedCancel}</button>
                        <button type="button" class="recrm-confirm-btn" style="background: ${confirmBtnBg}; color: white; border: none; padding: 8px 20px; border-radius: 6px; font-weight: 700; font-size: 0.9em; cursor: pointer;">${resolvedConfirm}</button>
                    </div>
                </div>
            `;

            const cleanup = (result) => {
                overlay.style.opacity = '0';
                setTimeout(() => { if (overlay.parentNode) overlay.parentNode.removeChild(overlay); }, 150);
                resolve(result);
            };

            overlay.querySelector('.recrm-close-x').onclick = () => cleanup(false);
            overlay.querySelector('.recrm-cancel-btn').onclick = () => cleanup(false);
            overlay.querySelector('.recrm-confirm-btn').onclick = () => cleanup(true);

            overlay.onclick = (e) => {
                if (e.target === overlay) cleanup(false);
            };

            document.body.appendChild(overlay);
        });
    }

    // -------------------------------------------------------------------------
    // 3. Centralized REST API Client
    // -------------------------------------------------------------------------
    function getApiBase() {
        if (typeof API_BASE !== 'undefined') return API_BASE;
        if (window.location.protocol === 'file:') return 'http://localhost:8000';
        if (window.location.port === '8000' || window.location.port === '') return '';
        const host = window.location.hostname || 'localhost';
        return `${window.location.protocol}//${host}:8000`;
    }

    async function apiRequest(endpoint, options = {}) {
        const base = getApiBase();
        const url = endpoint.startsWith('http') ? endpoint : `${base}${endpoint.startsWith('/') ? '' : '/'}${endpoint}`;
        
        options.headers = options.headers || {};
        if (!(options.headers instanceof Headers)) {
            options.headers['Content-Type'] = options.headers['Content-Type'] || 'application/json';
            const activeUser = localStorage.getItem('recrm_user_id') || 'user-51';
            options.headers['X-User-ID'] = options.headers['X-User-ID'] || activeUser;
            const sessionTok = localStorage.getItem('recrm_auth_token');
            if (sessionTok && !options.headers['Authorization']) {
                options.headers['Authorization'] = `Bearer ${sessionTok}`;
            }
        }

        try {
            const response = await fetch(url, options);
            const contentType = response.headers.get('content-type') || '';
            const isJson = contentType.includes('application/json');
            const data = isJson ? await response.json() : await response.text();

            if (!response.ok) {
                let errorMessage = `Request failed with status ${response.status}`;
                if (isJson && data) {
                    if (data.error && data.error.message) {
                        errorMessage = data.error.message;
                    } else if (data.detail) {
                        errorMessage = typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail);
                    } else if (data.message) {
                        errorMessage = data.message;
                    }
                }
                const err = new Error(errorMessage);
                err.status = response.status;
                err.data = data;
                throw err;
            }

            return data;
        } catch (err) {
            console.error(`API Error [${options.method || 'GET'} ${url}]:`, err);
            throw err;
        }
    }

    const api = {
        request: apiRequest,
        get: (endpoint, options = {}) => apiRequest(endpoint, { ...options, method: 'GET' }),
        post: (endpoint, body, options = {}) => apiRequest(endpoint, { ...options, method: 'POST', body: JSON.stringify(body) }),
        patch: (endpoint, body, options = {}) => apiRequest(endpoint, { ...options, method: 'PATCH', body: JSON.stringify(body) }),
        delete: (endpoint, options = {}) => apiRequest(endpoint, { ...options, method: 'DELETE' }),
        getBaseUrl: getApiBase
    };

    // -------------------------------------------------------------------------
    // 4. Data Formatting Utilities
    // -------------------------------------------------------------------------
    const format = {
        currency: function(amount, currency = 'SAR') {
            if (amount === null || amount === undefined || isNaN(amount)) return '0.00 ' + currency;
            const num = parseFloat(amount);
            const parts = num.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
            return `${parts} ${currency}`;
        },

        number: function(val, decimals = 0) {
            if (val === null || val === undefined || isNaN(val)) return '0';
            return parseFloat(val).toLocaleString('en-US', { minimumFractionDigits: decimals, maximumFractionDigits: decimals });
        },

        date: function(dateStr, includeTime = false) {
            if (!dateStr) return '--';
            try {
                const d = new Date(dateStr);
                if (isNaN(d.getTime())) return String(dateStr);
                const yyyy = d.getFullYear();
                const mm = String(d.getMonth() + 1).padStart(2, '0');
                const dd = String(d.getDate()).padStart(2, '0');
                if (!includeTime) return `${yyyy}-${mm}-${dd}`;
                const hh = String(d.getHours()).padStart(2, '0');
                const min = String(d.getMinutes()).padStart(2, '0');
                return `${yyyy}-${mm}-${dd} ${hh}:${min}`;
            } catch (e) {
                return String(dateStr);
            }
        },

        phone: function(phoneStr) {
            if (!phoneStr) return '--';
            let clean = String(phoneStr).trim();
            if (clean.startsWith('05') && clean.length === 10) {
                return `+966 ${clean.substring(1, 3)} ${clean.substring(3, 6)} ${clean.substring(6)}`;
            }
            return clean;
        },

        statusBadge: function(status) {
            if (!status) return '<span class="status-badge">--</span>';
            const s = String(status).toUpperCase();
            let bg = '#e2e8f0';
            let color = '#334155';

            if (['ACTIVE', 'QUALIFIED', 'WON', 'CLOSED_WON', 'AVAILABLE', 'PAID', 'COMPLETED', 'RESOLVED'].includes(s)) {
                bg = '#dcfce7'; color = '#15803d';
            } else if (['NEW', 'OPEN', 'PENDING', 'RESERVED', 'PARTIAL', 'IN_PROGRESS'].includes(s)) {
                bg = '#fef3c7'; color = '#b45309';
            } else if (['LOST', 'CLOSED_LOST', 'CANCELLED', 'OVERDUE', 'REJECTED', 'DISQUALIFIED'].includes(s)) {
                bg = '#fee2e2'; color = '#b91c1c';
            } else if (['RENTED', 'OCCUPIED', 'CONTRACTED', 'PROPOSAL', 'OFFER'].includes(s)) {
                bg = '#e0f2fe'; color = '#0369a1';
            }

            return `<span style="background: ${bg}; color: ${color}; font-weight: 700; font-size: 0.8em; padding: 3px 8px; border-radius: 4px; display: inline-block;">${s}</span>`;
        }
    };

    // -------------------------------------------------------------------------
    // 5. General Utilities
    // -------------------------------------------------------------------------
    const utils = {
        debounce: function(func, wait = 300) {
            let timeout;
            return function(...args) {
                clearTimeout(timeout);
                timeout = setTimeout(() => func.apply(this, args), wait);
            };
        },

        copyToClipboard: function(text, successMsg = null) {
            if (!text || text === '--') return;
            const isAr = (typeof currentLang !== 'undefined' && currentLang === 'ar') || 
                         (typeof window.currentLang !== 'undefined' && window.currentLang === 'ar') || 
                         (localStorage.getItem('recrm_lang') !== 'en');
            const msg = successMsg || (isAr ? 'تم النسخ إلى الحافظة بنجاح!' : 'Copied to clipboard successfully!');
            const str = String(text).trim();
            if (navigator.clipboard && navigator.clipboard.writeText) {
                navigator.clipboard.writeText(str)
                    .then(() => showToast(`${msg} (${str})`, 'success', 2500))
                    .catch(() => showToast(`${isAr ? 'تم النسخ' : 'Copied'}: ${str}`, 'info', 2500));
            } else {
                // Fallback
                const ta = document.createElement('textarea');
                ta.value = str;
                document.body.appendChild(ta);
                ta.select();
                document.execCommand('copy');
                document.body.removeChild(ta);
                showToast(`${msg} (${str})`, 'success', 2500);
            }
        },

        escapeHtml: function(unsafe) {
            if (unsafe === null || unsafe === undefined) return '';
            return String(unsafe)
                .replace(/&/g, '&amp;')
                .replace(/</g, '&lt;')
                .replace(/>/g, '&gt;')
                .replace(/"/g, '&quot;')
                .replace(/'/g, '&#039;');
        },

        getQueryParam: function(key) {
            const params = new URLSearchParams(window.location.search);
            return params.get(key);
        }
    };

    // -------------------------------------------------------------------------
    // 6. Pagination Bar Component Renderer
    // -------------------------------------------------------------------------
    function renderPagination(containerId, {
        page = 1,
        pageSize = 25,
        total = 0,
        onPageChange,
        onPageSizeChange,
        pageSizeOptions = [15, 25, 50, 100]
    }) {
        const container = document.getElementById(containerId);
        if (!container) return;

        const isAr = (typeof currentLang !== 'undefined' && currentLang === 'ar') || 
                     (typeof window.currentLang !== 'undefined' && window.currentLang === 'ar') || 
                     (localStorage.getItem('recrm_lang') !== 'en');

        const totalPages = Math.max(1, Math.ceil(total / pageSize));
        const startRecord = total === 0 ? 0 : (page - 1) * pageSize + 1;
        const endRecord = Math.min(total, page * pageSize);

        let sizeOptionsHtml = pageSizeOptions.map(opt => 
            `<option value="${opt}" ${opt === pageSize ? 'selected' : ''}>${opt}</option>`
        ).join('');

        container.style.cssText = `
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 12px;
            padding: 14px 18px;
            background: #ffffff;
            border-top: 1px solid #e2e8f0;
            font-size: 0.88em;
            color: #64748b;
        `;

        const countHtml = isAr
            ? `عرض <strong style="color: #0f172a;">${startRecord}</strong> إلى <strong style="color: #0f172a;">${endRecord}</strong> من إجمالي <strong style="color: #0f172a;">${total}</strong> سجل`
            : `Showing <strong style="color: #0f172a;">${startRecord}</strong> to <strong style="color: #0f172a;">${endRecord}</strong> of <strong style="color: #0f172a;">${total}</strong> records`;

        const perPageLabel = isAr ? 'لكل صفحة:' : 'Per page:';
        const prevLabel = isAr ? '◀ السابق' : '◀ Prev';
        const pageLabel = isAr ? `صفحة ${page} من ${totalPages}` : `Page ${page} of ${totalPages}`;
        const nextLabel = isAr ? 'التالي ▶' : 'Next ▶';

        container.innerHTML = `
            <div>
                ${countHtml}
            </div>
            <div style="display: flex; align-items: center; gap: 8px;">
                <label style="font-size: 0.9em;">${perPageLabel}</label>
                <select class="recrm-pagesize-sel" style="padding: 4px 8px; border: 1px solid #cbd5e1; border-radius: 4px; background: white; font-size: 0.9em;">
                    ${sizeOptionsHtml}
                </select>
                <button type="button" class="recrm-prev-btn btn-page" ${page <= 1 ? 'disabled style="opacity: 0.5; cursor: not-allowed;"' : 'style="cursor: pointer;"'}>
                    ${prevLabel}
                </button>
                <span style="font-weight: 700; color: #0f172a; padding: 0 4px;">${pageLabel}</span>
                <button type="button" class="recrm-next-btn btn-page" ${page >= totalPages ? 'disabled style="opacity: 0.5; cursor: not-allowed;"' : 'style="cursor: pointer;"'}>
                    ${nextLabel}
                </button>
            </div>
        `;

        const prevBtn = container.querySelector('.recrm-prev-btn');
        const nextBtn = container.querySelector('.recrm-next-btn');
        const sizeSel = container.querySelector('.recrm-pagesize-sel');

        if (prevBtn && page > 1) {
            prevBtn.onclick = () => onPageChange && onPageChange(page - 1);
        }
        if (nextBtn && page < totalPages) {
            nextBtn.onclick = () => onPageChange && onPageChange(page + 1);
        }
        if (sizeSel) {
            sizeSel.onchange = (e) => onPageSizeChange && onPageSizeChange(parseInt(e.target.value, 10));
        }
    }

    // -------------------------------------------------------------------------
    // 8. Situation & Operational Journey Modal
    // -------------------------------------------------------------------------
    async function openSituationModal(arg1, arg2) {
        let leadId = null;
        let oppId = null;
        if (arg1 && typeof arg1 === 'object') {
            leadId = arg1.leadId || arg1.lead_id || null;
            oppId = arg1.oppId || arg1.opp_id || arg1.opportunity_id || null;
        } else {
            leadId = arg1 || null;
            oppId = arg2 || null;
        }
        if (typeof leadId === 'string' && !leadId.trim()) leadId = null;
        if (typeof oppId === 'string' && !oppId.trim()) oppId = null;

        if (!leadId && !oppId) {
            console.error('openSituationModal requires leadId or oppId');
            return;
        }

        const isAr = (typeof currentLang !== 'undefined' && currentLang === 'ar') || 
                     (typeof window.currentLang !== 'undefined' && window.currentLang === 'ar') || 
                     (localStorage.getItem('recrm_lang') !== 'en');

        // Remove existing overlay if any
        let existingOverlay = document.getElementById('recrm-situation-modal-overlay');
        if (existingOverlay && existingOverlay.parentNode) {
            existingOverlay.parentNode.removeChild(existingOverlay);
        }

        const overlay = document.createElement('div');
        overlay.id = 'recrm-situation-modal-overlay';
        overlay.style.cssText = `
            position: fixed;
            top: 0; left: 0; right: 0; bottom: 0;
            background: rgba(15, 23, 42, 0.7);
            backdrop-filter: blur(4px);
            display: flex;
            align-items: center;
            justify-content: center;
            z-index: 100000;
            direction: ${isAr ? 'rtl' : 'ltr'};
            font-family: inherit;
        `;

        overlay.innerHTML = `
            <div style="background: #ffffff; border-radius: 14px; max-width: 1140px; width: 96%; max-height: 90vh; display: flex; flex-direction: column; overflow: hidden; box-shadow: 0 25px 50px -12px rgba(0, 0, 0, 0.3); animation: recrmModalIn 0.2s ease-out;">
                <div style="padding: 16px 22px; background: #0f172a; color: white; display: flex; justify-content: space-between; align-items: center; border-bottom: 1px solid #1e293b;">
                    <div style="display: flex; align-items: center; gap: 10px;">
                        <span style="font-size: 1.3em;">📍</span>
                        <div>
                            <div style="font-weight: 700; font-size: 1.1em; line-height: 1.2;">
                                ${isAr ? 'مسار المعاملة والتشخيص التشغيلي' : 'Transaction Situation & Journey'}
                            </div>
                            <div style="font-size: 0.78em; color: #94a3b8; margin-top: 2px;">
                                ${isAr ? 'تتبع فوري لكافة المهام والأنشطة والتعثر التشغيلي' : 'Real-time operational status, stalled detection & journey history'}
                            </div>
                        </div>
                    </div>
                    <button type="button" class="recrm-situation-close" style="background: none; border: none; color: #94a3b8; font-size: 1.5em; cursor: pointer; line-height: 1; padding: 4px 8px;">&times;</button>
                </div>
                <div class="recrm-situation-body" style="padding: 24px; overflow-y: auto; flex: 1; display: flex; flex-direction: column; gap: 16px;">
                    <div style="text-align: center; padding: 40px; color: #64748b;">
                        <div style="font-size: 2em; animation: spin 1s linear infinite; display: inline-block;">⏳</div>
                        <div style="margin-top: 10px; font-weight: 600;">${isAr ? 'جاري جلب تفاصيل المسار والتشخيص التشغيلي...' : 'Loading operational situation...'}</div>
                    </div>
                </div>
            </div>
        `;

        document.body.appendChild(overlay);

        const closeBtn = overlay.querySelector('.recrm-situation-close');
        const cleanup = () => {
            overlay.style.opacity = '0';
            setTimeout(() => { if (overlay.parentNode) overlay.parentNode.removeChild(overlay); }, 150);
        };
        closeBtn.onclick = cleanup;
        overlay.onclick = (e) => {
            if (e.target === overlay) cleanup();
        };

        const loadData = async () => {
            try {
                const endpoint = leadId 
                    ? `/api/v1/leads/${encodeURIComponent(leadId)}/situation` 
                    : `/api/v1/opportunities/${encodeURIComponent(oppId)}/situation`;
                
                const res = await apiRequest(endpoint);
                const data = res.data;
                renderSituation(data);
            } catch (err) {
                const body = overlay.querySelector('.recrm-situation-body');
                if (body) {
                    body.innerHTML = `
                        <div style="padding: 24px; text-align: center; background: #fef2f2; border: 1px solid #fecaca; border-radius: 10px; color: #991b1b;">
                            <div style="font-size: 1.5em; margin-bottom: 8px;">⚠️</div>
                            <div style="font-weight: 700; margin-bottom: 6px;">${isAr ? 'تعذر جلب بيانات المسار' : 'Failed to load transaction situation'}</div>
                            <div style="font-size: 0.88em; color: #b91c1c;">${err.message || err}</div>
                            <button type="button" class="recrm-retry-btn" style="margin-top: 14px; background: #dc2626; color: white; border: none; padding: 6px 16px; border-radius: 6px; cursor: pointer; font-weight: 600;">${isAr ? 'إعادة المحاولة' : 'Retry'}</button>
                        </div>
                    `;
                    const retryBtn = body.querySelector('.recrm-retry-btn');
                    if (retryBtn) retryBtn.onclick = loadData;
                }
            }
        };

        const executeUnblock = async (actionCode, targetLeadId, targetOppId) => {
            try {
                const unblockEndpoint = targetLeadId 
                    ? `/api/v1/leads/${encodeURIComponent(targetLeadId)}/unblock` 
                    : `/api/v1/opportunities/${encodeURIComponent(targetOppId)}/unblock`;
                
                const btnContainer = overlay.querySelector('.recrm-unblock-actions');
                if (btnContainer) {
                    btnContainer.innerHTML = `<div style="color: #0369a1; font-weight: 600; padding: 8px;">⏳ ${isAr ? 'جاري تنفيذ الإجراء وتوليد المهمة...' : 'Unblocking transaction & spawning workflow task...'}</div>`;
                }

                await apiRequest(unblockEndpoint, {
                    method: 'POST',
                    body: JSON.stringify({ action: actionCode })
                });

                showToast(
                    isAr ? 'تم تنشيط مسار المعاملة وتوليد المهمة المطلوبة بنجاح!' : 'Transaction resumed and task spawned successfully!',
                    'success'
                );

                // Reload data to reflect updated situation
                await loadData();
            } catch (err) {
                showToast(
                    (isAr ? 'فشل تنفيذ الإجراء: ' : 'Failed to unblock: ') + (err.message || err),
                    'error'
                );
                await loadData();
            }
        };

        const renderSituation = (d) => {
            const body = overlay.querySelector('.recrm-situation-body');
            if (!body) return;

            // Decision Ribbon: Inquiry Type + Preferred Property Type + Priority
            const inqType = (d.inquiry_type || '').toUpperCase();
            let inqBadge = '';
            if (inqType === 'BUY') {
                inqBadge = `<span style="background: #e0e7ff; color: #3730a3; padding: 4px 10px; border-radius: 6px; font-weight: 700; font-size: 0.88em; display: inline-flex; align-items: center; gap: 4px;">🏠 ${isAr ? 'شراء' : 'BUY'}</span>`;
            } else if (inqType === 'RENT') {
                inqBadge = `<span style="background: #fef3c7; color: #92400e; padding: 4px 10px; border-radius: 6px; font-weight: 700; font-size: 0.88em; display: inline-flex; align-items: center; gap: 4px;">🔑 ${isAr ? 'إيجار' : 'RENT'}</span>`;
            } else if (inqType === 'INVEST') {
                inqBadge = `<span style="background: #dcfce7; color: #166534; padding: 4px 10px; border-radius: 6px; font-weight: 700; font-size: 0.88em; display: inline-flex; align-items: center; gap: 4px;">💼 ${isAr ? 'استثمار' : 'INVEST'}</span>`;
            } else if (inqType) {
                inqBadge = `<span style="background: #f1f5f9; color: #334155; padding: 4px 10px; border-radius: 6px; font-weight: 700; font-size: 0.88em;">${inqType}</span>`;
            }

            const propTypeName = isAr 
                ? (d.preferred_property_type_name_ar || d.preferred_property_type_name_en || '') 
                : (d.preferred_property_type_name_en || d.preferred_property_type_name_ar || '');
            const propTypeBadge = propTypeName 
                ? `<span style="background: #e2e8f0; color: #1e293b; padding: 4px 10px; border-radius: 6px; font-weight: 600; font-size: 0.88em;">🏢 ${propTypeName}</span>` 
                : '';

            const priVal = (d.lead_priority || 'NORMAL').toUpperCase();
            let priBadge = '';
            if (priVal === 'URGENT') priBadge = `<span style="background: #fee2e2; color: #991b1b; padding: 4px 10px; border-radius: 6px; font-weight: 700; font-size: 0.88em;">🔥 ${isAr ? 'عاجل' : 'URGENT'}</span>`;
            else if (priVal === 'HIGH') priBadge = `<span style="background: #ffedd5; color: #9a3412; padding: 4px 10px; border-radius: 6px; font-weight: 700; font-size: 0.88em;">⚡ ${isAr ? 'مرتفع' : 'HIGH'}</span>`;
            else if (priVal === 'LOW') priBadge = `<span style="background: #f1f5f9; color: #64748b; padding: 4px 10px; border-radius: 6px; font-weight: 600; font-size: 0.88em;">⬇️ ${isAr ? 'منخفض' : 'LOW'}</span>`;
            else priBadge = `<span style="background: #f8fafc; color: #475569; padding: 4px 10px; border-radius: 6px; font-weight: 600; font-size: 0.88em; border: 1px solid #cbd5e1;">⏺️ ${isAr ? 'عادي' : 'NORMAL'}</span>`;

            const decisionRibbonHtml = (inqBadge || propTypeBadge) ? `
                <div style="background: linear-gradient(135deg, #f8fafc 0%, #f1f5f9 100%); border: 1px solid #cbd5e1; border-radius: 10px; padding: 10px 14px; display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 8px;">
                    <div style="display: flex; align-items: center; gap: 8px; flex-wrap: wrap;">
                        <span style="font-size: 0.78em; color: #64748b; font-weight: 700; text-transform: uppercase;">
                            ${isAr ? '🎯 محددات القرار والطلب:' : '🎯 Decision Profile:'}
                        </span>
                        ${inqBadge}
                        ${propTypeBadge}
                    </div>
                    <div style="display: flex; align-items: center; gap: 6px;">
                        <span style="font-size: 0.78em; color: #64748b; font-weight: 700;">${isAr ? 'الأولوية:' : 'Priority:'}</span>
                        ${priBadge}
                    </div>
                </div>
            ` : '';

            // Stalled banner
            let stalledBannerHtml = '';
            if (d.is_stalled) {
                const actionsHtml = (d.recommended_actions || []).map(act => `
                    <button type="button" class="recrm-unblock-action-btn" data-action="${act.action}" style="
                        background: #0284c7; color: white; border: none; padding: 8px 16px; border-radius: 6px;
                        font-weight: 600; font-size: 0.88em; cursor: pointer; display: inline-flex; align-items: center; gap: 6px;
                        transition: background 0.2s; box-shadow: 0 1px 3px rgba(0,0,0,0.1);
                    ">
                        ${isAr ? act.label_ar : act.label_en}
                    </button>
                `).join('');

                stalledBannerHtml = `
                    <div style="background: #fffbeb; border: 1px solid #fde68a; border-radius: 10px; padding: 16px; box-shadow: 0 1px 2px rgba(0,0,0,0.05);">
                        <div style="display: flex; align-items: flex-start; gap: 10px;">
                            <span style="font-size: 1.4em; line-height: 1;">⚠️</span>
                            <div style="flex: 1;">
                                <div style="font-weight: 700; color: #92400e; font-size: 0.98em;">
                                    ${isAr ? 'المعاملة متعثرة تشغيلياً (بدون مهام نشطة حالياً)' : 'Operationally Stalled Deal (0 Open Tasks)'}
                                </div>
                                <div style="font-size: 0.88em; color: #b45309; margin-top: 4px; line-height: 1.5;">
                                    ${isAr ? (d.stalled_reason_ar || '') : (d.stalled_reason_en || '')}
                                </div>
                                <div style="margin-top: 12px;">
                                    <div style="font-size: 0.82em; font-weight: 700; color: #78350f; margin-bottom: 8px;">
                                        ${isAr ? '⚡ الإجراءات الفورية المقترحة لفك التعثر بضغطة واحدة:' : '⚡ Recommended 1-Click Unblock Actions:'}
                                    </div>
                                    <div class="recrm-unblock-actions" style="display: flex; flex-wrap: wrap; gap: 8px;">
                                        ${actionsHtml || `<span style="font-size: 0.85em; color: #92400e;">${isAr ? 'لا توجد إجراءات محددة' : 'No specific actions'}</span>`}
                                    </div>
                                </div>
                            </div>
                        </div>
                    </div>
                `;
            } else {
                stalledBannerHtml = `
                    <div style="background: #f0fdf4; border: 1px solid #bbf7d0; border-radius: 10px; padding: 12px 16px; display: flex; align-items: center; gap: 10px;">
                        <span style="font-size: 1.3em;">✅</span>
                        <div>
                            <div style="font-weight: 700; color: #166534; font-size: 0.92em;">
                                ${isAr ? 'المعاملة نشطة ولديها مهام ومواعيد متابعة' : 'Transaction Active with Scheduled Work'}
                            </div>
                            <div style="font-size: 0.82em; color: #15803d; margin-top: 2px;">
                                ${isAr ? `توجد (${(d.pending_tasks || []).length}) مهام جارية تضمن تقدم المعاملة نحو الإغلاق` : `There are (${(d.pending_tasks || []).length}) pending tasks advancing this deal.`}
                            </div>
                        </div>
                    </div>
                `;
            }

            // Info cards
            const infoCardsHtml = `
                <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr)); gap: 10px;">
                    <div style="background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 8px; padding: 10px 14px;">
                        <div style="font-size: 0.76em; color: #64748b; font-weight: 600;">${isAr ? 'العميل' : 'Customer'}</div>
                        <div style="font-weight: 700; color: #0f172a; margin-top: 2px; font-size: 0.95em;">${d.customer_name || '--'}</div>
                        <div style="font-size: 0.78em; color: #64748b; margin-top: 2px;">📞 ${d.customer_mobile || '--'}</div>
                    </div>
                    <div style="background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 8px; padding: 10px 14px;">
                        <div style="font-size: 0.76em; color: #64748b; font-weight: 600;">${isAr ? 'المرحلة الحالية' : 'Current Stage'}</div>
                        <div style="margin-top: 4px;">
                            <span style="background: #e0f2fe; color: #0369a1; padding: 3px 8px; border-radius: 5px; font-weight: 700; font-size: 0.85em; display: inline-block;">
                                ${d.current_stage || '--'}
                            </span>
                        </div>
                    </div>
                    <div style="background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 8px; padding: 10px 14px;">
                        <div style="font-size: 0.76em; color: #64748b; font-weight: 600;">${isAr ? 'الوسيط المسؤول' : 'Assigned Agent'}</div>
                        <div style="font-weight: 700; color: #0f172a; margin-top: 2px; font-size: 0.92em;">👤 ${d.assigned_agent_name || (isAr ? 'غير محدد' : 'Unassigned')}</div>
                        <div style="font-size: 0.76em; color: #64748b; margin-top: 2px;">${isAr ? 'المدير: ' : 'Mgr: '} ${d.manager_name || '--'}</div>
                    </div>
                    <div style="background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 8px; padding: 10px 14px;">
                        <div style="font-size: 0.76em; color: #64748b; font-weight: 600;">${isAr ? 'المعرفات' : 'Entity Identifiers'}</div>
                        <div style="font-size: 0.82em; margin-top: 3px; display: flex; flex-direction: column; gap: 2px;">
                            ${d.lead_id ? `<div>${isAr ? 'الطلب: ' : 'Lead: '} <span style="font-family: monospace; background: #e2e8f0; padding: 1px 5px; border-radius: 4px;">${d.lead_id}</span></div>` : ''}
                            ${d.opportunity_id ? `<div>${isAr ? 'الصفقة: ' : 'Deal: '} <span style="font-family: monospace; background: #e2e8f0; padding: 1px 5px; border-radius: 4px;">${d.opportunity_id}</span></div>` : ''}
                        </div>
                    </div>
                </div>
            `;

            // Metrics Row
            const metricsHtml = `
                <div style="display: flex; flex-wrap: wrap; gap: 8px; font-size: 0.8em;">
                    <span style="background: #f1f5f9; padding: 4px 10px; border-radius: 6px; border: 1px solid #e2e8f0; color: #334155;">
                        📋 ${isAr ? 'المهام المنجزة: ' : 'Completed Tasks: '} <strong>${d.completed_tasks_count || 0}</strong>
                    </span>
                    <span style="background: #f1f5f9; padding: 4px 10px; border-radius: 6px; border: 1px solid #e2e8f0; color: #334155;">
                        📝 ${isAr ? 'الأنشطة: ' : 'Activities: '} <strong>${d.activities_count || 0}</strong>
                    </span>
                    <span style="background: #f1f5f9; padding: 4px 10px; border-radius: 6px; border: 1px solid #e2e8f0; color: #334155;">
                        👁️ ${isAr ? 'المعاينات: ' : 'Viewings: '} <strong>${d.viewings_count || 0}</strong>
                    </span>
                    <span style="background: #f1f5f9; padding: 4px 10px; border-radius: 6px; border: 1px solid #e2e8f0; color: #334155;">
                        💬 ${isAr ? 'المراسلات: ' : 'Comms: '} <strong>${d.communications_count || 0}</strong>
                    </span>
                    <span style="background: #f1f5f9; padding: 4px 10px; border-radius: 6px; border: 1px solid #e2e8f0; color: #334155;">
                        💼 ${isAr ? 'العروض: ' : 'Offers: '} <strong>${d.offers_count || 0}</strong>
                    </span>
                    <span style="background: #f1f5f9; padding: 4px 10px; border-radius: 6px; border: 1px solid #e2e8f0; color: #334155;">
                        🔒 ${isAr ? 'الحجوزات: ' : 'Reservations: '} <strong>${d.reservations_count || 0}</strong>
                    </span>
                    <span style="background: #f1f5f9; padding: 4px 10px; border-radius: 6px; border: 1px solid #e2e8f0; color: #334155;">
                        🤝 ${isAr ? 'العقود: ' : 'Contracts: '} <strong>${d.contracts_count || 0}</strong>
                    </span>
                    <span style="background: #f1f5f9; padding: 4px 10px; border-radius: 6px; border: 1px solid #e2e8f0; color: #334155;">
                        💳 ${isAr ? 'المدفوعات: ' : 'Payments: '} <strong>${d.payments_count || 0}</strong>
                    </span>
                    <span style="background: #f1f5f9; padding: 4px 10px; border-radius: 6px; border: 1px solid #e2e8f0; color: #334155;">
                        💰 ${isAr ? 'العمولات: ' : 'Commissions: '} <strong>${d.commissions_count || 0}</strong>
                    </span>
                    <span style="background: ${d.has_unpaid_statutory_fees ? '#fef2f2' : '#f1f5f9'}; padding: 4px 10px; border-radius: 6px; border: 1px solid ${d.has_unpaid_statutory_fees ? '#fca5a5' : '#e2e8f0'}; color: ${d.has_unpaid_statutory_fees ? '#991b1b' : '#334155'}; font-weight: ${d.has_unpaid_statutory_fees ? '700' : 'normal'};">
                        🧾 ${isAr ? 'الفواتير والرسوم: ' : 'Fee Invoices: '} <strong>${d.invoices_count || 0}</strong>
                        ${(d.unpaid_invoices_count > 0) ? `<span style="background: #ef4444; color: white; border-radius: 10px; padding: 1px 6px; font-size: 0.75em; margin-inline-start: 4px;">${d.unpaid_invoices_count} ${isAr ? 'معلقة' : 'unpaid'}</span>` : ''}
                    </span>
                </div>
            `;

            // Pending Tasks Box
            let pendingTasksHtml = '';
            if (d.pending_tasks && d.pending_tasks.length > 0) {
                const listItems = d.pending_tasks.map(t => {
                    const rawDue = t.due_at || t.due_date;
                    const dueStr = rawDue ? new Date(rawDue).toLocaleString() : '--';
                    const assignee = t.assigned_user_name || t.assignee_name || (isAr ? 'غير مسند' : 'Unassigned');
                    return `
                        <div style="background: white; border: 1px solid #cbd5e1; border-radius: 6px; padding: 10px 12px; display: flex; justify-content: space-between; align-items: center; gap: 8px;">
                            <div>
                                <div style="font-weight: 700; font-size: 0.9em; color: #0f172a;">${t.title}</div>
                                <div style="font-size: 0.78em; color: #64748b; margin-top: 3px;">
                                    <span>🆔 ${t.task_id}</span> • 
                                    <span>👤 ${assignee}</span> • 
                                    <span>⏰ ${dueStr}</span>
                                </div>
                            </div>
                            <div style="display: flex; align-items: center; gap: 6px;">
                                <span style="font-size: 0.74em; font-weight: 700; padding: 2px 6px; border-radius: 4px; background: #e0e7ff; color: #3730a3;">
                                    ${t.priority || 'NORMAL'}
                                </span>
                                <a href="tasks.html?task_id=${encodeURIComponent(t.task_id)}" class="btn-sm" style="font-size: 0.78em; padding: 3px 8px; background: #0f172a; color: white; border-radius: 4px; text-decoration: none;" target="_blank">
                                    ${isAr ? 'فتح في المهام' : 'Open'}
                                </a>
                            </div>
                        </div>
                    `;
                }).join('');

                pendingTasksHtml = `
                    <div style="border: 1px solid #cbd5e1; border-radius: 8px; padding: 14px; background: #f8fafc;">
                        <div style="font-weight: 700; font-size: 0.92em; color: #1e293b; margin-bottom: 8px; display: flex; justify-content: space-between;">
                            <span>⏳ ${isAr ? 'المهام المعلقة الجارية' : 'Active Pending Tasks'} (${d.pending_tasks.length})</span>
                        </div>
                        <div style="display: flex; flex-direction: column; gap: 6px;">
                            ${listItems}
                        </div>
                    </div>
                `;
            }

            // Financials, Contracts, Payments & Commissions Box
            let financialsHtml = '';
            const contractsList = d.contracts || [];
            const paymentsList = d.payments || [];
            const commsList = d.commissions || [];
            const invoiceList = d.invoices || [];
            const hasFin = contractsList.length > 0 || paymentsList.length > 0 || commsList.length > 0 || invoiceList.length > 0 || d.has_unpaid_statutory_fees || (d.lead_id || d.opportunity_id);

            if (hasFin) {
                const totalContractVal = (d.total_contract_value || 0).toLocaleString();
                const totalPaidVal = (d.total_amount_paid || 0).toLocaleString();
                const totalDueVal = (d.total_amount_due || 0).toLocaleString();
                const totalCommVal = (d.total_commission_amount || 0).toLocaleString();
                const totalInvVal = (d.total_invoices_amount || 0).toLocaleString();
                const totalInvPaid = (d.total_invoices_paid || 0).toLocaleString();

                let statutoryAlertHtml = '';
                if (d.has_unpaid_statutory_fees) {
                    statutoryAlertHtml = `
                        <div style="background: #fef2f2; border: 1px solid #f87171; border-radius: 8px; padding: 12px 16px; margin-bottom: 12px; display: flex; align-items: flex-start; gap: 10px;">
                            <span style="font-size: 1.4em; line-height: 1;">🛑</span>
                            <div style="flex: 1;">
                                <div style="font-weight: 800; color: #991b1b; font-size: 0.95em;">
                                    ${isAr ? 'تنبيه مالي نظامي: توجد رسوم نظامية مستحقة غير محصلة' : 'Statutory Fee Gating Alert: Pending Uncollected Fees'}
                                </div>
                                <div style="font-size: 0.84em; color: #b91c1c; margin-top: 3px; line-height: 1.4;">
                                    ${isAr 
                                        ? 'وفقاً للأنظمة واللوائح العقارية السعودية، تم حظر تصعيد المعاملة لمرحلة الفوز النهائي (WON) أو تسليم العقار حتى يتم تحصيل كامل فواتير الرسوم والضرائب (سعي الوساطة + ضريبة التصرفات العقارية أو رسوم توثيق شبكة إيجار).' 
                                        : 'Under Saudi statutory real estate regulations, advancing this deal to WON or Handover is strictly locked until all statutory fee invoices (brokerage, RETT, and Ejar fees) are marked as PAID.'}
                                </div>
                            </div>
                        </div>
                    `;
                }

                let generateInvoicesHtml = '';
                if (invoiceList.length === 0 && (d.opportunity_id || d.lead_id)) {
                    generateInvoicesHtml = `
                        <div style="background: #f8fafc; border: 1px dashed #cbd5e1; border-radius: 8px; padding: 10px 14px; margin-bottom: 12px; display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 8px;">
                            <div>
                                <div style="font-weight: 700; font-size: 0.88em; color: #1e293b;">
                                    🧾 ${isAr ? 'فواتير الرسوم والضرائب النظامية السعودية' : 'Statutory Saudi Fee & Tax Invoices'}
                                </div>
                                <div style="font-size: 0.78em; color: #64748b; margin-top: 2px;">
                                    ${isAr ? 'لم يتم توليد فواتير الرسوم لهذه المعاملة بعد (فصل فاتورة العميل عن فاتورة المالك).' : 'No statutory fee invoices generated for this transaction yet.'}
                                </div>
                            </div>
                            <button type="button" class="btn-sm" onclick="window.generateDealFeeInvoices('${d.lead_id || ''}', '${d.opportunity_id || ''}')" style="background: #0284c7; color: white; border: none; padding: 5px 12px; border-radius: 5px; font-weight: 700; font-size: 0.82em; cursor: pointer;">
                                ⚡ ${isAr ? 'إصدار فواتير الرسوم والضرائب آلياً' : 'Generate Saudi Fee Invoices'}
                            </button>
                        </div>
                    `;
                }

                const invoicesRows = invoiceList.map(inv => {
                    const isPaid = inv.is_paid || (inv.status === 'PAID');
                    const statusColor = isPaid ? 'color: #166534; background: #dcfce7;' : 'color: #991b1b; background: #fee2e2;';
                    const isCustomer = (inv.payer_type === 'CUSTOMER');
                    const payerBadge = isCustomer 
                        ? `<span style="background: #e0f2fe; color: #0369a1; padding: 2px 7px; border-radius: 4px; font-weight: 700; font-size: 0.82em;">👤 ${isAr ? 'المشتري / المستأجر (العميل)' : 'Customer (Tenant/Buyer)'}</span>`
                        : `<span style="background: #fef3c7; color: #92400e; padding: 2px 7px; border-radius: 4px; font-weight: 700; font-size: 0.82em;">🏢 ${isAr ? 'البائع / المؤجر (المالك)' : 'Owner (Seller/Lessor)'}</span>`;
                    
                    const lineItemsDesc = (inv.line_items && inv.line_items.length > 0)
                        ? inv.line_items.map(item => `<div>• ${item.description || ''}: <strong>${Number(item.total_amount || item.amount || 0).toLocaleString()} SAR</strong></div>`).join('')
                        : (inv.notes ? `<div>${inv.notes}</div>` : '--');

                    const collectBtn = (!isPaid && inv.status !== 'CANCELLED') ? `
                        <button type="button" class="btn-sm" onclick="window.collectSituationInvoice('${inv.invoice_id}', ${inv.total_amount}, '${d.lead_id || ''}', '${d.opportunity_id || ''}')" style="font-size: 0.76em; padding: 3px 8px; background: #059669; color: white; border: none; border-radius: 4px; font-weight: 700; cursor: pointer; display: inline-flex; align-items: center; gap: 4px;">
                            💵 ${isAr ? 'تحصيل الفاتورة' : 'Collect Fee'}
                        </button>
                    ` : (isPaid ? `<span style="color: #166534; font-weight: 700; font-size: 0.8em;">✓ ${isAr ? 'تم التحصيل' : 'Settled'}</span>` : `<span style="color: #64748b; font-size: 0.8em;">--</span>`);

                    return `
                        <tr style="border-bottom: 1px solid #e2e8f0; font-size: 0.85em;">
                            <td style="padding: 8px 10px; font-weight: 700; font-family: monospace;">
                                <div>${inv.invoice_number}</div>
                                <div style="font-size: 0.75em; color: #64748b; font-family: sans-serif;">${inv.transaction_type || 'SALE'}</div>
                            </td>
                            <td style="padding: 8px 10px;">
                                ${payerBadge}
                                <div style="font-weight: 600; color: #0f172a; margin-top: 3px;">${inv.payer_name || '--'}</div>
                                ${inv.payer_mobile ? `<div style="font-size: 0.75em; color: #64748b;">📞 ${inv.payer_mobile}</div>` : ''}
                            </td>
                            <td style="padding: 8px 10px; font-size: 0.82em; color: #334155; line-height: 1.4;">
                                ${lineItemsDesc}
                            </td>
                            <td style="padding: 8px 10px; color: #64748b;">
                                <div>${(inv.subtotal || 0).toLocaleString()} SAR</div>
                                ${inv.vat_amount ? `<div style="font-size: 0.78em; color: #92400e;">+ ${isAr ? 'ضريبة: ' : 'VAT: '} ${(inv.vat_amount || 0).toLocaleString()} SAR</div>` : ''}
                            </td>
                            <td style="padding: 8px 10px; font-weight: 800; color: #0f172a;">
                                ${(inv.total_amount || 0).toLocaleString()} SAR
                            </td>
                            <td style="padding: 8px 10px;">
                                <span style="font-size: 0.78em; font-weight: 700; padding: 2px 7px; border-radius: 4px; ${statusColor}">
                                    ${inv.status}
                                </span>
                                ${inv.paid_at ? `<div style="font-size: 0.72em; color: #166534; margin-top: 2px;">${inv.paid_at.slice(0, 10)}</div>` : ''}
                            </td>
                            <td style="padding: 8px 10px; text-align: center;">
                                ${collectBtn}
                            </td>
                        </tr>
                    `;
                }).join('');

                const contractsRows = contractsList.map(c => {
                    const isRent = (c.contract_type === 'RENT');
                    const typeLabel = isRent ? (isAr ? '🔑 عقد إيجار' : '🔑 Tenancy / Lease') : (isAr ? '🏠 عقد بيع' : '🏠 Sale Agreement');
                    const linkUrl = isRent ? `management.html?search=${encodeURIComponent(c.contract_number)}` : `finance.html?search=${encodeURIComponent(c.contract_number)}`;
                    const datesStr = (c.start_date || c.signed_at) ? `${(c.start_date || c.signed_at).slice(0, 10)}${c.end_date ? ' ➔ ' + c.end_date.slice(0, 10) : ''}` : '--';
                    const statusColor = (c.status === 'ACTIVE' || c.status === 'COMPLETED' || c.status === 'SIGNED') ? 'color: #166534; background: #dcfce7;' : 'color: #854d0e; background: #fef9c3;';

                    return `
                        <tr style="border-bottom: 1px solid #e2e8f0; font-size: 0.85em;">
                            <td style="padding: 8px 10px; font-weight: 700; font-family: monospace;">${c.contract_number}</td>
                            <td style="padding: 8px 10px;">${typeLabel}</td>
                            <td style="padding: 8px 10px;">${c.unit_number || '--'}</td>
                            <td style="padding: 8px 10px; font-weight: 700; color: #0f172a;">${(c.contract_value || 0).toLocaleString()} SAR</td>
                            <td style="padding: 8px 10px; color: #64748b;">${datesStr}</td>
                            <td style="padding: 8px 10px;">
                                <span style="font-size: 0.78em; font-weight: 700; padding: 2px 7px; border-radius: 4px; ${statusColor}">
                                    ${c.status}
                                </span>
                            </td>
                            <td style="padding: 8px 10px; text-align: center;">
                                <a href="${linkUrl}" class="btn-sm" target="_blank" style="font-size: 0.75em; padding: 2px 8px; background: #0f172a; color: white; border-radius: 4px; text-decoration: none;">
                                    ${isAr ? 'عرض' : 'View'} ↗
                                </a>
                            </td>
                        </tr>
                    `;
                }).join('');

                const paymentsRows = paymentsList.map(p => {
                    const isPaid = p.is_paid || (p.status === 'PAID');
                    const statusColor = isPaid ? 'color: #166534; background: #dcfce7;' : (p.status === 'OVERDUE' ? 'color: #991b1b; background: #fee2e2;' : 'color: #854d0e; background: #fef9c3;');
                    const typeLabel = p.payment_type === 'RENT_INSTALLMENT' ? (isAr ? 'قسط إيجار' : 'Rent Installment') : (isAr ? 'دفعة بيع' : 'Sale Payment');
                    const dueDateStr = p.due_date ? p.due_date.slice(0, 10) : '--';
                    const paidDateStr = p.paid_at ? p.paid_at.slice(0, 10) : (isPaid ? (isAr ? 'تم السداد' : 'Paid') : '--');

                    return `
                        <tr style="border-bottom: 1px solid #e2e8f0; font-size: 0.85em;">
                            <td style="padding: 8px 10px; font-family: monospace;">${p.reference}</td>
                            <td style="padding: 8px 10px;">${typeLabel}</td>
                            <td style="padding: 8px 10px;">${dueDateStr}</td>
                            <td style="padding: 8px 10px; font-weight: 700;">${(p.amount_due || 0).toLocaleString()} SAR</td>
                            <td style="padding: 8px 10px; color: ${isPaid ? '#166534' : '#64748b'}; font-weight: ${isPaid ? '700' : 'normal'};">${(p.amount_paid || 0).toLocaleString()} SAR</td>
                            <td style="padding: 8px 10px; color: #64748b;">${paidDateStr}</td>
                            <td style="padding: 8px 10px;">
                                <span style="font-size: 0.78em; font-weight: 700; padding: 2px 7px; border-radius: 4px; ${statusColor}">
                                    ${p.status}
                                </span>
                            </td>
                        </tr>
                    `;
                }).join('');

                const commsRows = commsList.map(cm => {
                    const isPaid = cm.is_paid || (cm.status === 'PAID');
                    const statusColor = isPaid ? 'color: #166534; background: #dcfce7;' : (cm.status === 'APPROVED' ? 'color: #0369a1; background: #e0f2fe;' : 'color: #854d0e; background: #fef9c3;');

                    const actionHtml = (cm.status === 'PENDING') ? `
                        <button type="button" class="btn-sm" onclick="window.approveSituationCommission('${cm.commission_id}', '${d.lead_id || ''}', '${d.opportunity_id || ''}')" style="font-size: 0.74em; padding: 3px 8px; background: #0284c7; color: white; border: none; border-radius: 4px; cursor: pointer; font-weight: 700;">
                            ${isAr ? 'اعتماد' : 'Approve'}
                        </button>
                    ` : (cm.status === 'APPROVED' ? `
                        <button type="button" class="btn-sm" onclick="window.payoutSituationCommission('${cm.commission_id}', '${d.lead_id || ''}', '${d.opportunity_id || ''}')" style="font-size: 0.74em; padding: 3px 8px; background: #059669; color: white; border: none; border-radius: 4px; cursor: pointer; font-weight: 700;">
                            ${isAr ? 'صرف' : 'Pay Out'}
                        </button>
                    ` : `<span style="color: #166534; font-size: 0.78em; font-weight: 700;">✓ ${isAr ? 'مصروفة' : 'Paid Out'}</span>`);

                    return `
                        <tr style="border-bottom: 1px solid #e2e8f0; font-size: 0.85em;">
                            <td style="padding: 8px 10px; font-family: monospace;">
                                <div>${cm.commission_id}</div>
                                <div style="font-size: 0.76em; color: #64748b; font-family: sans-serif;">${cm.contract_number || '--'}</div>
                            </td>
                            <td style="padding: 8px 10px; font-weight: 600;">👤 ${cm.agent_name}</td>
                            <td style="padding: 8px 10px;">${cm.rate}%</td>
                            <td style="padding: 8px 10px; font-weight: 700; color: #047857;">${(cm.amount || 0).toLocaleString()} SAR</td>
                            <td style="padding: 8px 10px;">
                                <span style="font-size: 0.78em; font-weight: 700; padding: 2px 7px; border-radius: 4px; ${statusColor}">
                                    ${cm.status}
                                </span>
                            </td>
                            <td style="padding: 8px 10px; text-align: center;">
                                ${actionHtml}
                            </td>
                        </tr>
                    `;
                }).join('');

                financialsHtml = `
                    <div style="border: 1px solid #cbd5e1; border-radius: 8px; padding: 14px; background: #ffffff; box-shadow: 0 1px 3px rgba(0,0,0,0.05);">
                        <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px; flex-wrap: wrap; gap: 8px;">
                            <div style="font-weight: 700; font-size: 0.98em; color: #0f172a; display: flex; align-items: center; gap: 8px;">
                                <span>💳</span>
                                <span>${isAr ? 'البيانات المالية والعقود المرتبطة' : 'Financials, Contracts & Commissions'}</span>
                            </div>
                            <div style="display: flex; gap: 6px;">
                                <a href="finance.html" class="btn-sm" target="_blank" style="font-size: 0.75em; padding: 3px 8px; background: #0284c7; color: white; border-radius: 4px; text-decoration: none;">
                                    ${isAr ? 'صفحة المالية والمحاسبة' : 'Finance Dashboard'} ↗
                                </a>
                                <a href="management.html" class="btn-sm" target="_blank" style="font-size: 0.75em; padding: 3px 8px; background: #0f766e; color: white; border-radius: 4px; text-decoration: none;">
                                    ${isAr ? 'إدارة الأملاك' : 'Property Management'} ↗
                                </a>
                            </div>
                        </div>

                        ${statutoryAlertHtml}

                        <!-- KPI Summary Badges -->
                        <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(130px, 1fr)); gap: 8px; margin-bottom: 14px;">
                            <div style="background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 6px; padding: 8px 10px;">
                                <div style="font-size: 0.72em; color: #64748b;">${isAr ? 'إجمالي قيمة العقود' : 'Total Contract Value'}</div>
                                <div style="font-size: 0.95em; font-weight: 700; color: #0f172a; margin-top: 2px;">${totalContractVal} SAR</div>
                            </div>
                            <div style="background: #f0fdf4; border: 1px solid #bbf7d0; border-radius: 6px; padding: 8px 10px;">
                                <div style="font-size: 0.72em; color: #166534;">${isAr ? 'المبالغ المحصلة' : 'Total Collected'}</div>
                                <div style="font-size: 0.95em; font-weight: 700; color: #15803d; margin-top: 2px;">${totalPaidVal} SAR</div>
                            </div>
                            <div style="background: #fefce8; border: 1px solid #fef08a; border-radius: 6px; padding: 8px 10px;">
                                <div style="font-size: 0.72em; color: #854d0e;">${isAr ? 'المستحق / المتبقي' : 'Pending Due'}</div>
                                <div style="font-size: 0.95em; font-weight: 700; color: #a16207; margin-top: 2px;">${totalDueVal} SAR</div>
                            </div>
                            <div style="background: #f0fdfa; border: 1px solid #99f6e4; border-radius: 6px; padding: 8px 10px;">
                                <div style="font-size: 0.72em; color: #0f766e;">${isAr ? 'عمولات الوسطاء' : 'Broker Commissions'}</div>
                                <div style="font-size: 0.95em; font-weight: 700; color: #0f766e; margin-top: 2px;">${totalCommVal} SAR</div>
                            </div>
                            <div style="background: ${d.has_unpaid_statutory_fees ? '#fef2f2' : '#f0fdf4'}; border: 1px solid ${d.has_unpaid_statutory_fees ? '#fca5a5' : '#bbf7d0'}; border-radius: 6px; padding: 8px 10px;">
                                <div style="font-size: 0.72em; color: ${d.has_unpaid_statutory_fees ? '#991b1b' : '#166534'};">${isAr ? 'الرسوم النظامية (فواتير)' : 'Statutory Invoices'}</div>
                                <div style="font-size: 0.95em; font-weight: 700; color: ${d.has_unpaid_statutory_fees ? '#991b1b' : '#15803d'}; margin-top: 2px;">
                                    ${totalInvPaid} / ${totalInvVal} SAR
                                </div>
                            </div>
                        </div>

                        ${invoicesRows ? `
                            <div style="margin-bottom: 14px; border: 1px solid #e2e8f0; border-radius: 8px; overflow: hidden;">
                                <div style="background: #f8fafc; padding: 8px 12px; font-size: 0.84em; font-weight: 700; color: #1e293b; display: flex; justify-content: space-between; align-items: center; border-bottom: 1px solid #e2e8f0;">
                                    <span>🧾 ${isAr ? 'فواتير الرسوم النظامية والضرائب (فصل العميل عن المالك)' : 'Statutory Fee & Tax Invoices (Customer vs. Owner)'} (${invoiceList.length})</span>
                                    <span style="font-size: 0.8em; color: #64748b; font-weight: normal;">
                                        ${isAr ? `إجمالي الفواتير: ${totalInvVal} SAR` : `Total: ${totalInvVal} SAR`}
                                    </span>
                                </div>
                                <div style="overflow-x: auto;">
                                    <table style="width: 100%; border-collapse: collapse; text-align: ${isAr ? 'right' : 'left'};">
                                        <thead>
                                            <tr style="background: #f1f5f9; font-size: 0.78em; color: #475569;">
                                                <th style="padding: 6px 10px;">${isAr ? 'رقم الفاتورة' : 'Invoice #'}</th>
                                                <th style="padding: 6px 10px;">${isAr ? 'الطرف الملزم (الدافع)' : 'Obligated Payer'}</th>
                                                <th style="padding: 6px 10px;">${isAr ? 'بنود الرسوم المقررة' : 'Fee Items'}</th>
                                                <th style="padding: 6px 10px;">${isAr ? 'الصافي والضريبة' : 'Net & VAT'}</th>
                                                <th style="padding: 6px 10px;">${isAr ? 'الإجمالي المطلوب' : 'Total Due'}</th>
                                                <th style="padding: 6px 10px;">${isAr ? 'الحالة' : 'Status'}</th>
                                                <th style="padding: 6px 10px; text-align: center;">${isAr ? 'الإجراء' : 'Action'}</th>
                                            </tr>
                                        </thead>
                                        <tbody>${invoicesRows}</tbody>
                                    </table>
                                </div>
                            </div>
                        ` : generateInvoicesHtml}

                        ${contractsRows ? `
                            <div style="margin-bottom: 12px;">
                                <div style="font-size: 0.82em; font-weight: 700; color: #334155; margin-bottom: 6px;">
                                    🤝 ${isAr ? 'العقود والاتفاقيات' : 'Contracts & Agreements'} (${contractsList.length})
                                </div>
                                <div style="overflow-x: auto;">
                                    <table style="width: 100%; border-collapse: collapse; text-align: ${isAr ? 'right' : 'left'};">
                                        <thead>
                                            <tr style="background: #f1f5f9; font-size: 0.78em; color: #475569;">
                                                <th style="padding: 6px 10px;">${isAr ? 'رقم العقد' : 'Contract #'}</th>
                                                <th style="padding: 6px 10px;">${isAr ? 'النوع' : 'Type'}</th>
                                                <th style="padding: 6px 10px;">${isAr ? 'الوحدة' : 'Unit'}</th>
                                                <th style="padding: 6px 10px;">${isAr ? 'القيمة' : 'Value'}</th>
                                                <th style="padding: 6px 10px;">${isAr ? 'التاريخ' : 'Dates'}</th>
                                                <th style="padding: 6px 10px;">${isAr ? 'الحالة' : 'Status'}</th>
                                                <th style="padding: 6px 10px; text-align: center;">${isAr ? 'إجراء' : 'Action'}</th>
                                            </tr>
                                        </thead>
                                        <tbody>${contractsRows}</tbody>
                                    </table>
                                </div>
                            </div>
                        ` : ''}

                        ${paymentsRows ? `
                            <div style="margin-bottom: 12px;">
                                <div style="font-size: 0.82em; font-weight: 700; color: #334155; margin-bottom: 6px;">
                                    💳 ${isAr ? 'جدول الدفعات والأقساط' : 'Payments & Installments Schedule'} (${paymentsList.length})
                                </div>
                                <div style="overflow-x: auto;">
                                    <table style="width: 100%; border-collapse: collapse; text-align: ${isAr ? 'right' : 'left'};">
                                        <thead>
                                            <tr style="background: #f1f5f9; font-size: 0.78em; color: #475569;">
                                                <th style="padding: 6px 10px;">${isAr ? 'السند / المرجع' : 'Reference'}</th>
                                                <th style="padding: 6px 10px;">${isAr ? 'النوع' : 'Type'}</th>
                                                <th style="padding: 6px 10px;">${isAr ? 'تاريخ الاستحقاق' : 'Due Date'}</th>
                                                <th style="padding: 6px 10px;">${isAr ? 'المطلوب' : 'Due'}</th>
                                                <th style="padding: 6px 10px;">${isAr ? 'المسدد' : 'Paid'}</th>
                                                <th style="padding: 6px 10px;">${isAr ? 'تاريخ السداد' : 'Paid Date'}</th>
                                                <th style="padding: 6px 10px;">${isAr ? 'الحالة' : 'Status'}</th>
                                            </tr>
                                        </thead>
                                        <tbody>${paymentsRows}</tbody>
                                    </table>
                                </div>
                            </div>
                        ` : ''}

                        ${commsRows ? `
                            <div>
                                <div style="font-size: 0.82em; font-weight: 700; color: #334155; margin-bottom: 6px;">
                                    💰 ${isAr ? 'عمولات الوسطاء واستحقاقات الإغلاق' : 'Broker Commissions & Payouts'} (${commsList.length})
                                </div>
                                <div style="overflow-x: auto;">
                                    <table style="width: 100%; border-collapse: collapse; text-align: ${isAr ? 'right' : 'left'};">
                                        <thead>
                                            <tr style="background: #f1f5f9; font-size: 0.78em; color: #475569;">
                                                <th style="padding: 6px 10px;">${isAr ? 'رقم العمولة والعقد' : 'Comm & Contract'}</th>
                                                <th style="padding: 6px 10px;">${isAr ? 'الوسيط المكلف' : 'Broker / Agent'}</th>
                                                <th style="padding: 6px 10px;">${isAr ? 'النسبة' : 'Rate'}</th>
                                                <th style="padding: 6px 10px;">${isAr ? 'المبلغ' : 'Amount'}</th>
                                                <th style="padding: 6px 10px;">${isAr ? 'الحالة' : 'Status'}</th>
                                                <th style="padding: 6px 10px; text-align: center;">${isAr ? 'الإجراء' : 'Action'}</th>
                                            </tr>
                                        </thead>
                                        <tbody>${commsRows}</tbody>
                                    </table>
                                </div>
                            </div>
                        ` : ''}
                    </div>
                `;
            }

            // Timeline Items
            const timeline = d.timeline || [];
            let timelineHtml = '';
            if (timeline.length === 0) {
                timelineHtml = `
                    <div style="text-align: center; padding: 24px; color: #94a3b8; font-size: 0.9em;">
                        ${isAr ? 'لا توجد أنشطة مسجلة حتى الآن في مسار المعاملة' : 'No activities recorded yet in the journey timeline.'}
                    </div>
                `;
            } else {
                const getIcon = (tp) => {
                    switch (tp) {
                        case 'TASK': return '📋';
                        case 'ACTIVITY': return '📝';
                        case 'COMMUNICATION': return '💬';
                        case 'VIEWING': return '👁️';
                        case 'OFFER': return '💼';
                        case 'RESERVATION': return '🔒';
                        case 'CONTRACT': return '🤝';
                        default: return '📌';
                    }
                };

                const itemsHtml = timeline.map(item => {
                    const dt = item.timestamp ? new Date(item.timestamp).toLocaleString(undefined, {
                        month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit'
                    }) : '--';
                    
                    const outcomeBadge = item.outcome ? `
                        <span style="font-size: 0.72em; font-weight: 700; padding: 2px 6px; border-radius: 4px; background: #ecfdf5; color: #065f46; border: 1px solid #a7f3d0;">
                            ${item.outcome}
                        </span>
                    ` : '';

                    return `
                        <div style="position: relative; padding-bottom: 16px; padding-inline-start: 28px;">
                            <div style="
                                position: absolute;
                                ${isAr ? 'right: 0;' : 'left: 0;'}
                                top: 2px;
                                width: 20px;
                                height: 20px;
                                border-radius: 50%;
                                background: #e2e8f0;
                                display: flex;
                                align-items: center;
                                justify-content: center;
                                font-size: 0.75em;
                            ">
                                ${getIcon(item.type)}
                            </div>
                            <div style="display: flex; justify-content: space-between; align-items: baseline; flex-wrap: wrap; gap: 6px;">
                                <div style="display: flex; align-items: center; gap: 6px;">
                                    <strong style="font-size: 0.9em; color: #0f172a;">${item.subject || item.type}</strong>
                                    ${item.id ? `<span style="font-family: monospace; font-size: 0.75em; background: #f1f5f9; color: #334155; padding: 1px 5px; border-radius: 4px; font-weight: 700; border: 1px solid #cbd5e1;">#${item.id}</span>` : ''}
                                    ${outcomeBadge}
                                </div>
                                <div style="font-size: 0.76em; color: #64748b;">
                                    ${dt} ${item.user_name ? `• ${item.user_name}` : ''}
                                </div>
                            </div>
                            ${item.description ? `
                                <div style="font-size: 0.84em; color: #475569; margin-top: 4px; background: #f8fafc; padding: 6px 10px; border-radius: 6px; border: 1px solid #f1f5f9; line-height: 1.4;">
                                    ${item.description}
                                </div>
                            ` : ''}
                        </div>
                    `;
                }).join('');

                timelineHtml = `
                    <div style="border-top: 1px solid #e2e8f0; padding-top: 16px;">
                        <div style="font-weight: 700; font-size: 0.95em; color: #1e293b; margin-bottom: 12px; display: flex; justify-content: space-between; align-items: center;">
                            <span>📜 ${isAr ? 'السجل الزمني للمسار والأنشطة' : 'Chronological Journey Timeline'} (${timeline.length})</span>
                            <span style="font-size: 0.8em; color: #64748b; font-weight: normal;">${isAr ? 'مرتب من الأحدث للأقدم' : 'Latest first'}</span>
                        </div>
                        <div style="
                            position: relative;
                            margin-inline-start: 8px;
                            border-inline-start: 2px solid #e2e8f0;
                        ">
                            ${itemsHtml}
                        </div>
                    </div>
                `;
            }

            body.innerHTML = `
                ${decisionRibbonHtml}
                ${stalledBannerHtml}
                ${infoCardsHtml}
                ${metricsHtml}
                ${pendingTasksHtml}
                ${financialsHtml}
                ${timelineHtml}
            `;

            // Bind unblock buttons
            const actionBtns = body.querySelectorAll('.recrm-unblock-action-btn');
            actionBtns.forEach(btn => {
                btn.onclick = () => {
                    const actCode = btn.getAttribute('data-action');
                    executeUnblock(actCode, d.lead_id, d.opportunity_id);
                };
            });
        };

        // Fetch and show data
        await loadData();
    }

    // -------------------------------------------------------------------------
    // 9. Dedicated Property Viewing Manager & Edit Modals
    // -------------------------------------------------------------------------
    async function showEditViewingModal(viewingId, onSaved = null) {
        if (!viewingId) return;
        const isAr = (typeof currentLang !== 'undefined' && currentLang === 'ar') || 
                     (typeof window.currentLang !== 'undefined' && window.currentLang === 'ar') || 
                     (localStorage.getItem('recrm_lang') !== 'en');

        const overlay = document.createElement('div');
        overlay.className = 'recrm-viewing-edit-overlay';
        overlay.style.cssText = `
            position: fixed; top: 0; left: 0; right: 0; bottom: 0;
            background: rgba(15, 23, 42, 0.7); backdrop-filter: blur(3px);
            display: flex; align-items: center; justify-content: center;
            z-index: 100002; direction: ${isAr ? 'rtl' : 'ltr'}; font-family: inherit;
        `;

        overlay.innerHTML = `
            <div style="background: white; border-radius: 12px; max-width: 580px; width: 94%; max-height: 90vh; display: flex; flex-direction: column; overflow: hidden; box-shadow: 0 25px 50px -12px rgba(0,0,0,0.25);">
                <div style="padding: 16px 20px; background: #0f172a; color: white; display: flex; justify-content: space-between; align-items: center;">
                    <div style="font-weight: 700; font-size: 1.05em; display: flex; align-items: center; gap: 8px;">
                        <span>👁️</span>
                        <span>${isAr ? 'تعديل بيانات المعاينة الميدانية' : 'Edit Property Viewing'}</span>
                        <span style="font-family: monospace; font-size: 0.85em; background: #334155; padding: 2px 7px; border-radius: 4px;">#${viewingId}</span>
                    </div>
                    <button type="button" class="recrm-ve-close" style="background: none; border: none; color: #94a3b8; font-size: 1.4em; cursor: pointer;">&times;</button>
                </div>
                <div class="recrm-ve-body" style="padding: 20px; overflow-y: auto; flex: 1;">
                    <div style="text-align: center; padding: 30px; color: #64748b;">
                        <span style="display: inline-block; animation: recrmSpin 1s linear infinite; font-size: 1.8em;">⌛</span>
                        <div style="margin-top: 10px; font-weight: 600;">${isAr ? 'جاري تحميل بيانات المعاينة...' : 'Loading viewing details...'}</div>
                    </div>
                </div>
            </div>
        `;

        document.body.appendChild(overlay);

        const closeBtn = overlay.querySelector('.recrm-ve-close');
        const cleanup = () => {
            overlay.style.opacity = '0';
            setTimeout(() => { if (overlay.parentNode) overlay.parentNode.removeChild(overlay); }, 150);
        };
        closeBtn.onclick = cleanup;
        overlay.onclick = (e) => { if (e.target === overlay) cleanup(); };

        try {
            const res = await apiRequest(`/api/v1/viewings/${encodeURIComponent(viewingId)}`);
            const v = res.data;
            const body = overlay.querySelector('.recrm-ve-body');

            const toLocalIso = (isoStr) => {
                if (!isoStr) return '';
                const d = new Date(isoStr);
                if (isNaN(d.getTime())) return '';
                const pad = n => String(n).padStart(2, '0');
                return `${d.getFullYear()}-${pad(d.getMonth()+1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
            };

            const startVal = toLocalIso(v.scheduled_start);
            const endVal = toLocalIso(v.scheduled_end);

            body.innerHTML = `
                <!-- Summary Card -->
                <div style="background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 8px; padding: 12px 16px; margin-bottom: 16px;">
                    <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 6px;">
                        <span style="font-weight: 700; color: #0f172a; font-size: 0.98em;">🏢 ${v.unit_number || isAr ? 'وحدة غير محددة' : 'Unit'} — ${v.project_name || v.building_name || ''}</span>
                        <span class="badge" style="background: #e0f2fe; color: #0369a1; font-weight: 700; font-size: 0.8em; padding: 3px 8px; border-radius: 4px;">${v.status || 'SCHEDULED'}</span>
                    </div>
                    <div style="font-size: 0.82em; color: #64748b; display: flex; flex-wrap: wrap; gap: 12px;">
                        <span>👤 ${isAr ? 'العميل: ' : 'Customer: '} <strong>${v.customer_name || '--'}</strong></span>
                        <span>🧑‍💼 ${isAr ? 'الوسيط: ' : 'Agent: '} <strong>${v.agent_user_name || '--'}</strong></span>
                    </div>
                </div>

                <form id="recrm-ve-form">
                    <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 12px; margin-bottom: 14px;">
                        <div>
                            <label style="display: block; font-size: 0.84em; font-weight: 700; color: #334155; margin-bottom: 5px;">${isAr ? 'حالة المعاينة *' : 'Viewing Status *'}</label>
                            <select id="recrm-ve-status" style="width: 100%; padding: 8px 10px; border: 1px solid #cbd5e1; border-radius: 6px; font-size: 0.88em; background: white;">
                                <option value="SCHEDULED" ${v.status === 'SCHEDULED' ? 'selected' : ''}>📅 ${isAr ? 'مجدولة (SCHEDULED)' : 'Scheduled'}</option>
                                <option value="COMPLETED" ${v.status === 'COMPLETED' ? 'selected' : ''}>✅ ${isAr ? 'تمت بنجاح (COMPLETED)' : 'Completed'}</option>
                                <option value="CANCELLED" ${v.status === 'CANCELLED' ? 'selected' : ''}>❌ ${isAr ? 'ملغاة (CANCELLED)' : 'Cancelled'}</option>
                                <option value="NO_SHOW" ${v.status === 'NO_SHOW' ? 'selected' : ''}>⚠️ ${isAr ? 'تخلف العميل عن الحضور (NO_SHOW)' : 'Client No-Show'}</option>
                            </select>
                        </div>
                        <div>
                            <label style="display: block; font-size: 0.84em; font-weight: 700; color: #334155; margin-bottom: 5px;">${isAr ? 'نتيجة وقرار المعاينة' : 'Outcome / Decision'}</label>
                            <select id="recrm-ve-outcome" style="width: 100%; padding: 8px 10px; border: 1px solid #cbd5e1; border-radius: 6px; font-size: 0.88em; background: white;">
                                <option value="">-- ${isAr ? 'بدون تحديد' : 'Unspecified'} --</option>
                                <option value="INTERESTED" ${v.outcome === 'INTERESTED' ? 'selected' : ''}>⭐ ${isAr ? 'مهتم ويرغب بتقديم عرض (INTERESTED)' : 'Interested (Offer candidate)'}</option>
                                <option value="NEEDS_ANOTHER_UNIT" ${v.outcome === 'NEEDS_ANOTHER_UNIT' ? 'selected' : ''}>🔄 ${isAr ? 'يرغب بوحدة بديلة أخرى' : 'Needs alternative unit'}</option>
                                <option value="OFFER_REQUESTED" ${v.outcome === 'OFFER_REQUESTED' ? 'selected' : ''}>💼 ${isAr ? 'طلب إعداد وتقديم عرض مالي' : 'Offer requested'}</option>
                                <option value="REJECTED" ${v.outcome === 'REJECTED' ? 'selected' : ''}>❌ ${isAr ? 'غير مناسبة للعميل (مرفوضة)' : 'Rejected'}</option>
                                <option value="NO_SHOW" ${v.outcome === 'NO_SHOW' ? 'selected' : ''}>⚠️ ${isAr ? 'تخلف عن الحضور' : 'No Show'}</option>
                                <option value="PENDING_DECISION" ${v.outcome === 'PENDING_DECISION' ? 'selected' : ''}>⏳ ${isAr ? 'قيد دراسة ومشاورة العميل' : 'Pending decision'}</option>
                            </select>
                        </div>
                    </div>

                    <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 12px; margin-bottom: 14px;">
                        <div>
                            <label style="display: block; font-size: 0.84em; font-weight: 700; color: #334155; margin-bottom: 5px;">${isAr ? 'تاريخ ووقت بدء المعاينة *' : 'Scheduled Start *'}</label>
                            <input type="datetime-local" id="recrm-ve-start" value="${startVal}" required style="width: 100%; padding: 8px 10px; border: 1px solid #cbd5e1; border-radius: 6px; font-size: 0.88em; background: white;">
                        </div>
                        <div>
                            <label style="display: block; font-size: 0.84em; font-weight: 700; color: #334155; margin-bottom: 5px;">${isAr ? 'تاريخ ووقت انتهاء المعاينة' : 'Scheduled End'}</label>
                            <input type="datetime-local" id="recrm-ve-end" value="${endVal}" style="width: 100%; padding: 8px 10px; border: 1px solid #cbd5e1; border-radius: 6px; font-size: 0.88em; background: white;">
                        </div>
                    </div>

                    <div style="margin-bottom: 18px;">
                        <label style="display: block; font-size: 0.84em; font-weight: 700; color: #334155; margin-bottom: 5px;">${isAr ? 'ملاحظات المعاينة وترتيبات المفاتيح' : 'Viewing Notes & Key Arrangements'}</label>
                        <textarea id="recrm-ve-notes" rows="3" placeholder="${isAr ? 'سجل أي تفاصيل، ترتيبات استلام المفاتيح، أو انطباعات العميل أثناء الزيارة...' : 'Notes regarding key handover, client feedback, inspection findings...'}" style="width: 100%; box-sizing: border-box; padding: 8px 12px; border: 1px solid #cbd5e1; border-radius: 6px; font-size: 0.88em; resize: vertical;">${v.notes || ''}</textarea>
                    </div>

                    <div style="display: flex; justify-content: flex-end; gap: 10px; border-top: 1px solid #e2e8f0; padding-top: 14px;">
                        <button type="button" class="recrm-ve-cancel" style="padding: 8px 18px; border: 1px solid #cbd5e1; background: white; color: #334155; border-radius: 6px; font-weight: 600; font-size: 0.9em; cursor: pointer;">${isAr ? 'إلغاء' : 'Cancel'}</button>
                        <button type="submit" style="padding: 8px 22px; border: none; background: #0284c7; color: white; border-radius: 6px; font-weight: 700; font-size: 0.9em; cursor: pointer; display: flex; align-items: center; gap: 6px;">
                            <span>💾</span> <span>${isAr ? 'حفظ التعديلات' : 'Save Changes'}</span>
                        </button>
                    </div>
                </form>
            `;

            body.querySelector('.recrm-ve-cancel').onclick = cleanup;
            body.querySelector('#recrm-ve-form').onsubmit = async (ev) => {
                ev.preventDefault();
                const statusVal = document.getElementById('recrm-ve-status').value;
                const outcomeVal = document.getElementById('recrm-ve-outcome').value || null;
                const startRaw = document.getElementById('recrm-ve-start').value;
                const endRaw = document.getElementById('recrm-ve-end').value;
                const notesVal = document.getElementById('recrm-ve-notes').value.trim() || null;

                const payload = {
                    status: statusVal,
                    outcome: outcomeVal,
                    notes: notesVal
                };
                if (startRaw) payload.scheduled_start = new Date(startRaw).toISOString();
                if (endRaw) payload.scheduled_end = new Date(endRaw).toISOString();

                try {
                    const updateRes = await apiRequest(`/api/v1/viewings/${encodeURIComponent(viewingId)}`, {
                        method: 'PATCH',
                        body: JSON.stringify(payload)
                    });
                    showToast(isAr ? '✓ تم حفظ وتحديث بيانات المعاينة الميدانية بنجاح!' : '✓ Property viewing updated successfully!', 'success');
                    cleanup();
                    if (onSaved) onSaved(updateRes.data);
                } catch (saveErr) {
                    showToast((isAr ? 'فشل حفظ التعديلات: ' : 'Failed to update viewing: ') + (saveErr.message || saveErr), 'error');
                }
            };

        } catch (loadErr) {
            const body = overlay.querySelector('.recrm-ve-body');
            if (body) {
                body.innerHTML = `
                    <div style="padding: 20px; text-align: center; color: #991b1b; background: #fef2f2; border-radius: 8px;">
                        <span style="font-size: 1.5em;">⚠️</span>
                        <div style="font-weight: 700; margin-top: 6px;">${isAr ? 'تعذر جلب بيانات المعاينة' : 'Failed to load viewing'}</div>
                        <div style="font-size: 0.85em; margin-top: 4px;">${loadErr.message || loadErr}</div>
                    </div>
                `;
            }
        }
    }

    async function showViewingsManagerModal() {
        const isAr = (typeof currentLang !== 'undefined' && currentLang === 'ar') || 
                     (typeof window.currentLang !== 'undefined' && window.currentLang === 'ar') || 
                     (localStorage.getItem('recrm_lang') !== 'en');

        const overlay = document.createElement('div');
        overlay.className = 'recrm-viewings-list-overlay';
        overlay.style.cssText = `
            position: fixed; top: 0; left: 0; right: 0; bottom: 0;
            background: rgba(15, 23, 42, 0.7); backdrop-filter: blur(3px);
            display: flex; align-items: center; justify-content: center;
            z-index: 100001; direction: ${isAr ? 'rtl' : 'ltr'}; font-family: inherit;
        `;

        overlay.innerHTML = `
            <div style="background: white; border-radius: 12px; max-width: 1050px; width: 95%; max-height: 90vh; display: flex; flex-direction: column; overflow: hidden; box-shadow: 0 25px 50px -12px rgba(0,0,0,0.25);">
                <div style="padding: 16px 22px; background: #0f172a; color: white; display: flex; justify-content: space-between; align-items: center;">
                    <div>
                        <div style="font-weight: 700; font-size: 1.15em; display: flex; align-items: center; gap: 8px;">
                            <span>👁️</span>
                            <span>${isAr ? 'جدول وإدارة المعاينات الميدانية' : 'Property Viewings Management'}</span>
                        </div>
                        <small style="color: #94a3b8; font-size: 0.82em;">${isAr ? 'استعراض مواعيد المعاينات الميدانية، متابعة نتائج الزيارات وتعديل الحالات' : 'Track scheduled and completed unit tours, inspect client outcomes and edit viewing details'}</small>
                    </div>
                    <button type="button" class="recrm-vl-close" style="background: none; border: none; color: #94a3b8; font-size: 1.5em; cursor: pointer;">&times;</button>
                </div>
                
                <div style="padding: 14px 22px; background: #f8fafc; border-bottom: 1px solid #e2e8f0; display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 10px;">
                    <div style="display: flex; gap: 6px; flex-wrap: wrap;" id="recrm-vl-filters">
                        <button type="button" class="recrm-vf-btn active" data-status="" style="padding: 5px 12px; border-radius: 6px; border: 1px solid #cbd5e1; background: #0284c7; color: white; font-size: 0.82em; font-weight: 600; cursor: pointer;">${isAr ? 'الكل' : 'All'}</button>
                        <button type="button" class="recrm-vf-btn" data-status="SCHEDULED" style="padding: 5px 12px; border-radius: 6px; border: 1px solid #cbd5e1; background: white; color: #334155; font-size: 0.82em; font-weight: 600; cursor: pointer;">📅 ${isAr ? 'مجدولة' : 'Scheduled'}</button>
                        <button type="button" class="recrm-vf-btn" data-status="COMPLETED" style="padding: 5px 12px; border-radius: 6px; border: 1px solid #cbd5e1; background: white; color: #334155; font-size: 0.82em; font-weight: 600; cursor: pointer;">✅ ${isAr ? 'منفذة' : 'Completed'}</button>
                        <button type="button" class="recrm-vf-btn" data-status="CANCELLED" style="padding: 5px 12px; border-radius: 6px; border: 1px solid #cbd5e1; background: white; color: #334155; font-size: 0.82em; font-weight: 600; cursor: pointer;">❌ ${isAr ? 'ملغاة' : 'Cancelled'}</button>
                        <button type="button" class="recrm-vf-btn" data-status="NO_SHOW" style="padding: 5px 12px; border-radius: 6px; border: 1px solid #cbd5e1; background: white; color: #334155; font-size: 0.82em; font-weight: 600; cursor: pointer;">⚠️ ${isAr ? 'تخلف العميل' : 'No-Show'}</button>
                    </div>
                    <button type="button" id="recrm-vl-refresh" style="padding: 5px 12px; border: 1px solid #cbd5e1; border-radius: 6px; background: white; font-size: 0.82em; cursor: pointer;">🔄 ${isAr ? 'تحديث' : 'Refresh'}</button>
                </div>

                <div class="recrm-vl-body" style="padding: 20px; overflow-y: auto; flex: 1;">
                    <!-- Table rendered here -->
                </div>
            </div>
        `;

        document.body.appendChild(overlay);

        const closeBtn = overlay.querySelector('.recrm-vl-close');
        const cleanup = () => {
            overlay.style.opacity = '0';
            setTimeout(() => { if (overlay.parentNode) overlay.parentNode.removeChild(overlay); }, 150);
        };
        closeBtn.onclick = cleanup;
        overlay.onclick = (e) => { if (e.target === overlay) cleanup(); };

        let currentFilter = '';

        const loadViewings = async () => {
            const body = overlay.querySelector('.recrm-vl-body');
            body.innerHTML = `
                <div style="text-align: center; padding: 40px; color: #64748b;">
                    <span style="display: inline-block; animation: recrmSpin 1s linear infinite; font-size: 1.8em;">⌛</span>
                    <div style="margin-top: 10px; font-weight: 600;">${isAr ? 'جاري تحميل المعاينات...' : 'Loading viewings...'}</div>
                </div>
            `;

            try {
                let url = `/api/v1/viewings?page_size=100`;
                if (currentFilter) url += `&status=${encodeURIComponent(currentFilter)}`;
                const res = await apiRequest(url);
                const list = res.data || [];

                if (list.length === 0) {
                    body.innerHTML = `
                        <div style="text-align: center; padding: 50px 20px; color: #64748b;">
                            <span style="font-size: 2.2em; display: block; margin-bottom: 8px;">👁️</span>
                            <div style="font-weight: 600; font-size: 1.05em; color: #334155;">${isAr ? 'لا توجد أي معاينات مسجلة حالياً بهذه الحالة' : 'No viewings found for this filter'}</div>
                        </div>
                    `;
                    return;
                }

                const rowsHtml = list.map(v => {
                    const startStr = v.scheduled_start ? new Date(v.scheduled_start).toLocaleString() : '--';
                    let stBadge = `<span style="background: #e2e8f0; color: #334155; padding: 3px 8px; border-radius: 4px; font-weight: 700; font-size: 0.78em;">${v.status}</span>`;
                    if (v.status === 'COMPLETED') {
                        stBadge = `<span style="background: #dcfce7; color: #166534; padding: 3px 8px; border-radius: 4px; font-weight: 700; font-size: 0.78em;">✅ ${isAr ? 'منفذة' : 'Completed'}</span>`;
                    } else if (v.status === 'SCHEDULED') {
                        stBadge = `<span style="background: #e0f2fe; color: #0369a1; padding: 3px 8px; border-radius: 4px; font-weight: 700; font-size: 0.78em;">📅 ${isAr ? 'مجدولة' : 'Scheduled'}</span>`;
                    } else if (v.status === 'CANCELLED') {
                        stBadge = `<span style="background: #fee2e2; color: #991b1b; padding: 3px 8px; border-radius: 4px; font-weight: 700; font-size: 0.78em;">❌ ${isAr ? 'ملغاة' : 'Cancelled'}</span>`;
                    } else if (v.status === 'NO_SHOW') {
                        stBadge = `<span style="background: #fef3c7; color: #92400e; padding: 3px 8px; border-radius: 4px; font-weight: 700; font-size: 0.78em;">⚠️ ${isAr ? 'تخلف العميل' : 'No-Show'}</span>`;
                    }

                    return `
                        <tr style="border-bottom: 1px solid #f1f5f9; font-size: 0.86em;">
                            <td style="padding: 10px 12px; font-weight: 700; font-family: monospace; color: #0f172a;">${v.viewing_id}</td>
                            <td style="padding: 10px 12px;">
                                <div style="font-weight: 700; color: #0284c7;">🏢 ${v.unit_number || '--'}</div>
                                <div style="font-size: 0.82em; color: #64748b;">${v.project_name || v.building_name || '--'}</div>
                            </td>
                            <td style="padding: 10px 12px;">
                                <div style="font-weight: 600; color: #1e293b;">${v.customer_name || '--'}</div>
                            </td>
                            <td style="padding: 10px 12px; color: #475569;">${v.agent_user_name || '--'}</td>
                            <td style="padding: 10px 12px; font-weight: 600; color: #334155;">⏰ ${startStr}</td>
                            <td style="padding: 10px 12px;">${stBadge}</td>
                            <td style="padding: 10px 12px; max-width: 180px;">
                                <div style="font-weight: 600; color: #0f172a;">${v.outcome || '--'}</div>
                                <div style="font-size: 0.8em; color: #64748b; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;" title="${v.notes || ''}">${v.notes || ''}</div>
                            </td>
                            <td style="padding: 10px 12px; text-align: ${isAr ? 'left' : 'right'};">
                                <div style="display: inline-flex; gap: 6px;">
                                    <button type="button" class="recrm-row-edit-v-btn" data-id="${v.viewing_id}" style="padding: 4px 10px; background: #0284c7; color: white; border: none; border-radius: 4px; font-weight: 600; font-size: 0.8em; cursor: pointer;">
                                        ✏️ ${isAr ? 'تعديل' : 'Edit'}
                                    </button>
                                    ${v.lead_id || v.opportunity_id ? `
                                        <button type="button" class="recrm-row-sit-btn" data-lead="${v.lead_id || ''}" data-opp="${v.opportunity_id || ''}" style="padding: 4px 8px; background: #0f172a; color: white; border: none; border-radius: 4px; font-weight: 600; font-size: 0.8em; cursor: pointer;" title="Open Deal Situation">
                                            🔍 ${isAr ? 'المسار' : 'Journey'}
                                        </button>
                                    ` : ''}
                                </div>
                            </td>
                        </tr>
                    `;
                }).join('');

                body.innerHTML = `
                    <div style="overflow-x: auto;">
                        <table style="width: 100%; border-collapse: collapse; text-align: ${isAr ? 'right' : 'left'};">
                            <thead>
                                <tr style="background: #f8fafc; border-bottom: 2px solid #e2e8f0; font-size: 0.82em; color: #475569;">
                                    <th style="padding: 10px 12px;">${isAr ? 'المعرف' : 'ID'}</th>
                                    <th style="padding: 10px 12px;">${isAr ? 'الوحدة والمشروع' : 'Unit & Project'}</th>
                                    <th style="padding: 10px 12px;">${isAr ? 'العميل' : 'Customer'}</th>
                                    <th style="padding: 10px 12px;">${isAr ? 'الوسيط المسؤول' : 'Agent'}</th>
                                    <th style="padding: 10px 12px;">${isAr ? 'موعد المعاينة' : 'Date & Time'}</th>
                                    <th style="padding: 10px 12px;">${isAr ? 'الحالة' : 'Status'}</th>
                                    <th style="padding: 10px 12px;">${isAr ? 'النتيجة والملاحظات' : 'Outcome & Notes'}</th>
                                    <th style="padding: 10px 12px; text-align: ${isAr ? 'left' : 'right'};">${isAr ? 'الإجراءات' : 'Actions'}</th>
                                </tr>
                            </thead>
                            <tbody>
                                ${rowsHtml}
                            </tbody>
                        </table>
                    </div>
                `;

                body.querySelectorAll('.recrm-row-edit-v-btn').forEach(btn => {
                    btn.onclick = () => {
                        const vid = btn.getAttribute('data-id');
                        showEditViewingModal(vid, () => loadViewings());
                    };
                });
                body.querySelectorAll('.recrm-row-sit-btn').forEach(btn => {
                    btn.onclick = () => {
                        const lid = btn.getAttribute('data-lead') || null;
                        const oid = btn.getAttribute('data-opp') || null;
                        openSituationModal({ leadId: lid, oppId: oid });
                    };
                });

            } catch (err) {
                body.innerHTML = `
                    <div style="padding: 24px; text-align: center; color: #991b1b; background: #fef2f2; border-radius: 8px;">
                        <span style="font-size: 1.5em;">⚠️</span>
                        <div style="font-weight: 700; margin-top: 6px;">${isAr ? 'تعذر جلب جدول المعاينات' : 'Failed to load viewings'}</div>
                        <div style="font-size: 0.85em; margin-top: 4px;">${err.message || err}</div>
                    </div>
                `;
            }
        };

        overlay.querySelectorAll('.recrm-vf-btn').forEach(btn => {
            btn.onclick = () => {
                overlay.querySelectorAll('.recrm-vf-btn').forEach(b => {
                    b.classList.remove('active');
                    b.style.background = 'white';
                    b.style.color = '#334155';
                });
                btn.classList.add('active');
                btn.style.background = '#0284c7';
                btn.style.color = 'white';
                currentFilter = btn.getAttribute('data-status');
                loadViewings();
            };
        });

        const refreshBtn = overlay.querySelector('#recrm-vl-refresh');
        if (refreshBtn) refreshBtn.onclick = loadViewings;

        await loadViewings();
    }

    // -------------------------------------------------------------------------
    // 9.b Saudi Fees & Tax Invoices Situation Modals & Actions
    // -------------------------------------------------------------------------
    async function collectSituationInvoice(invoiceId, totalAmount, leadId, oppId) {
        if (!invoiceId) return;
        const isAr = (typeof currentLang !== 'undefined' && currentLang === 'ar') || 
                     (typeof window.currentLang !== 'undefined' && window.currentLang === 'ar') || 
                     (localStorage.getItem('recrm_lang') !== 'en');

        let modalOverlay = document.getElementById('recrm-collect-inv-modal');
        if (modalOverlay && modalOverlay.parentNode) {
            modalOverlay.parentNode.removeChild(modalOverlay);
        }

        modalOverlay = document.createElement('div');
        modalOverlay.id = 'recrm-collect-inv-modal';
        modalOverlay.style.cssText = `
            position: fixed; top: 0; left: 0; right: 0; bottom: 0;
            background: rgba(15, 23, 42, 0.7); backdrop-filter: blur(4px);
            display: flex; align-items: center; justify-content: center;
            z-index: 100010; direction: ${isAr ? 'rtl' : 'ltr'}; font-family: inherit;
        `;

        modalOverlay.innerHTML = `
            <div style="background: white; border-radius: 12px; max-width: 480px; width: 92%; overflow: hidden; box-shadow: 0 25px 50px -12px rgba(0,0,0,0.3);">
                <div style="background: #0f172a; color: white; padding: 14px 18px; display: flex; justify-content: space-between; align-items: center;">
                    <div style="font-weight: 700; font-size: 1.05em; display: flex; align-items: center; gap: 8px;">
                        <span>🧾</span>
                        <span>${isAr ? 'تحصيل الفاتورة وتأكيد السداد في حساب الشركة' : 'Collect Invoice Payment'}</span>
                    </div>
                    <button type="button" class="recrm-col-close" style="background: none; border: none; color: #94a3b8; font-size: 1.4em; cursor: pointer;">&times;</button>
                </div>
                <form id="recrm-collect-inv-form" style="padding: 18px 20px; display: flex; flex-direction: column; gap: 12px;">
                    <div>
                        <label style="font-size: 0.82em; font-weight: 700; color: #475569;">${isAr ? 'معرف الفاتورة' : 'Invoice ID'}</label>
                        <input type="text" value="${invoiceId}" readonly style="width: 100%; box-sizing: border-box; background: #f1f5f9; border: 1px solid #cbd5e1; border-radius: 6px; padding: 8px 10px; font-weight: 700; margin-top: 4px; font-family: monospace;">
                    </div>
                    <div>
                        <label style="font-size: 0.82em; font-weight: 700; color: #475569;">${isAr ? 'المبلغ المستحق للتحصيل (ريال)' : 'Total Amount Due (SAR)'}</label>
                        <input type="number" id="col-inv-amount" value="${totalAmount}" step="0.01" min="1" required style="width: 100%; box-sizing: border-box; border: 1px solid #cbd5e1; border-radius: 6px; padding: 8px 10px; font-weight: 700; color: #047857; margin-top: 4px; font-size: 1.1em;">
                    </div>
                    <div>
                        <label style="font-size: 0.82em; font-weight: 700; color: #475569;">${isAr ? 'طريقة التحصيل / السداد *' : 'Payment Method *'}</label>
                        <select id="col-inv-method" style="width: 100%; box-sizing: border-box; border: 1px solid #cbd5e1; border-radius: 6px; padding: 8px 10px; margin-top: 4px;">
                            <option value="BANK_TRANSFER" selected>${isAr ? 'تحويل بنكي مباشر (حساب الشركة)' : 'Bank Transfer'}</option>
                            <option value="POS">${isAr ? 'بطاقة بنكية / جهاز نقاط بيع (POS)' : 'POS / Card'}</option>
                            <option value="CHEQUE">${isAr ? 'شيك مصرفي مصدق' : 'Certified Cheque'}</option>
                            <option value="SADAD">${isAr ? 'سداد (فاتورة سداد)' : 'SADAD'}</option>
                            <option value="CASH">${isAr ? 'إيداع نقدي' : 'Cash Deposit'}</option>
                        </select>
                    </div>
                    <div>
                        <label style="font-size: 0.82em; font-weight: 700; color: #475569;">${isAr ? 'المرجع البنكي / رقم العملية' : 'Bank Reference / Txn #'}</label>
                        <input type="text" id="col-inv-ref" placeholder="${isAr ? 'مثال: TR-998822 / بنك الإنماء' : 'e.g. TR-998822 / Bank Transfer'}" style="width: 100%; box-sizing: border-box; border: 1px solid #cbd5e1; border-radius: 6px; padding: 8px 10px; margin-top: 4px;">
                    </div>
                    <div>
                        <label style="font-size: 0.82em; font-weight: 700; color: #475569;">${isAr ? 'ملاحظات المحاسبة والتدقيق' : 'Accountant Audit Notes'}</label>
                        <textarea id="col-inv-notes" rows="2" placeholder="${isAr ? 'تم التحقق من مطابقة الحساب البنكي...' : 'Verified against company bank account...'}" style="width: 100%; box-sizing: border-box; border: 1px solid #cbd5e1; border-radius: 6px; padding: 8px 10px; margin-top: 4px; font-family: inherit; font-size: 0.88em;"></textarea>
                    </div>
                    <div style="display: flex; justify-content: flex-end; gap: 8px; margin-top: 8px; border-top: 1px solid #f1f5f9; padding-top: 12px;">
                        <button type="button" class="recrm-col-cancel" style="background: #e2e8f0; color: #334155; border: none; padding: 8px 16px; border-radius: 6px; font-weight: 600; cursor: pointer;">${isAr ? 'إلغاء' : 'Cancel'}</button>
                        <button type="submit" style="background: #059669; color: white; border: none; padding: 8px 20px; border-radius: 6px; font-weight: 700; cursor: pointer;">✓ ${isAr ? 'تأكيد التحصيل' : 'Confirm Collection'}</button>
                    </div>
                </form>
            </div>
        `;

        document.body.appendChild(modalOverlay);

        const closeModal = () => {
            if (modalOverlay.parentNode) modalOverlay.parentNode.removeChild(modalOverlay);
        };

        modalOverlay.querySelector('.recrm-col-close').onclick = closeModal;
        modalOverlay.querySelector('.recrm-col-cancel').onclick = closeModal;
        modalOverlay.onclick = (e) => { if (e.target === modalOverlay) closeModal(); };

        const form = modalOverlay.querySelector('#recrm-collect-inv-form');
        form.onsubmit = async (e) => {
            e.preventDefault();
            const amount = parseFloat(document.getElementById('col-inv-amount').value);
            const method = document.getElementById('col-inv-method').value;
            const ref = document.getElementById('col-inv-ref').value;
            const notes = document.getElementById('col-inv-notes').value;

            try {
                await apiRequest(`/api/v1/invoices/${encodeURIComponent(invoiceId)}/collect`, {
                    method: 'POST',
                    body: JSON.stringify({
                        amount: amount,
                        payment_method: method,
                        payment_reference: ref,
                        notes: notes
                    })
                });

                closeModal();
                showToast(
                    isAr ? 'تم تحصيل الفاتورة بنجاح وتسجيل العملية في سجل الأنشطة والتدقيق!' : 'Invoice collected successfully and logged in audit activities!',
                    'success'
                );

                // Refresh situation modal
                openSituationModal({ leadId, oppId });
            } catch (err) {
                showToast(
                    (isAr ? 'فشل تحصيل الفاتورة: ' : 'Failed to collect invoice: ') + (err.message || err),
                    'error'
                );
            }
        };
    }

    async function generateDealFeeInvoices(leadId, oppId) {
        const isAr = (typeof currentLang !== 'undefined' && currentLang === 'ar') || 
                     (typeof window.currentLang !== 'undefined' && window.currentLang === 'ar') || 
                     (localStorage.getItem('recrm_lang') !== 'en');

        try {
            const endpoint = oppId 
                ? `/api/v1/opportunities/${encodeURIComponent(oppId)}/generate-fee-invoices`
                : `/api/v1/leads/${encodeURIComponent(leadId)}/generate-fee-invoices`;

            await apiRequest(endpoint, {
                method: 'POST',
                body: JSON.stringify({})
            });

            showToast(
                isAr ? 'تم إصدار فواتير الرسوم والضرائب النظامية بنجاح وتوليد مهمة التحصيل للمحاسب!' : 'Statutory fee invoices generated and accountant collection task spawned successfully!',
                'success'
            );

            // Refresh situation modal
            openSituationModal({ leadId, oppId });
        } catch (err) {
            showToast(
                (isAr ? 'فشل إصدار الفواتير: ' : 'Failed to generate fee invoices: ') + (err.message || err),
                'error'
            );
        }
    }

    async function approveSituationCommission(commId, leadId, oppId) {
        if (!commId) return;
        const isAr = (typeof currentLang !== 'undefined' && currentLang === 'ar') || 
                     (typeof window.currentLang !== 'undefined' && window.currentLang === 'ar') || 
                     (localStorage.getItem('recrm_lang') !== 'en');
        try {
            await apiRequest(`/api/v1/commissions/${encodeURIComponent(commId)}/approve`, { method: 'POST' });
            showToast(isAr ? 'تم اعتماد العمولة بنجاح وجاهزة لأمر الصرف!' : 'Commission approved successfully and ready for payout!', 'success');
            openSituationModal({ leadId, oppId });
        } catch (err) {
            showToast((isAr ? 'فشل اعتماد العمولة: ' : 'Failed to approve: ') + (err.message || err), 'error');
        }
    }

    async function payoutSituationCommission(commId, leadId, oppId) {
        if (!commId) return;
        const isAr = (typeof currentLang !== 'undefined' && currentLang === 'ar') || 
                     (typeof window.currentLang !== 'undefined' && window.currentLang === 'ar') || 
                     (localStorage.getItem('recrm_lang') !== 'en');
        try {
            await apiRequest(`/api/v1/commissions/${encodeURIComponent(commId)}/payout`, { method: 'POST' });
            showToast(isAr ? 'تم صرف العمولة للوسيط وإغلاق المهمة المحاسبية بنجاح!' : 'Commission paid out and accounting task closed successfully!', 'success');
            openSituationModal({ leadId, oppId });
        } catch (err) {
            showToast((isAr ? 'فشل صرف العمولة: ' : 'Failed to pay out: ') + (err.message || err), 'error');
        }
    }

    // -------------------------------------------------------------------------
    // 10. Global Omnibar (Search + Alert Bell + 10-Domain Reports) & Mobile CSS
    // -------------------------------------------------------------------------
    function injectGlobalResponsiveAndOmnibar() {
        if (!document.getElementById('recrm-global-responsive-css')) {
            const st = document.createElement('style');
            st.id = 'recrm-global-responsive-css';
            st.textContent = `
                #recrm-global-omnibar {
                    background: #0f172a;
                    border-bottom: 1px solid #1e293b;
                    padding: 6px 18px;
                    display: flex;
                    align-items: center;
                    justify-content: space-between;
                    gap: 12px;
                    flex-wrap: wrap;
                    color: #f8fafc;
                    font-size: 0.85em;
                    position: relative;
                    z-index: 950;
                }
                #recrm-global-search-input {
                    background: #1e293b;
                    border: 1px solid #334155;
                    color: #fff;
                    border-radius: 6px;
                    padding: 5px 12px;
                    min-width: 240px;
                    font-size: 0.92em;
                }
                #recrm-global-search-results, #recrm-alert-dropdown {
                    position: absolute;
                    top: 38px;
                    background: #ffffff;
                    color: #0f172a;
                    border: 1px solid #cbd5e1;
                    border-radius: 8px;
                    box-shadow: 0 12px 28px rgba(0,0,0,0.22);
                    min-width: 320px;
                    max-width: 420px;
                    max-height: 360px;
                    overflow-y: auto;
                    display: none;
                    z-index: 9999;
                }
                @media (max-width: 768px) {
                    .table-responsive table, table.mobile-cards {
                        display: block;
                        width: 100%;
                        overflow-x: auto;
                        -webkit-overflow-scrolling: touch;
                    }
                    .toolbar, .filters, .form-row {
                        flex-direction: column !important;
                        align-items: stretch !important;
                    }
                    #recrm-global-search-input {
                        min-width: 150px;
                        flex: 1;
                    }
                }
            `;
            document.head.appendChild(st);
        }

        if (document.getElementById('recrm-global-omnibar') || !document.body) return;
        const isAr = (localStorage.getItem('recrm_lang') || 'ar') === 'ar';
        const bar = document.createElement('div');
        bar.id = 'recrm-global-omnibar';
        bar.innerHTML = `
            <div style="position:relative; display:flex; align-items:center; gap:8px;">
                <span>🔍</span>
                <input type="search" id="recrm-global-search-input" placeholder="${isAr ? 'بحث شامل (عميل، طلب، وحدة، عقد، صيانة)...' : 'Global search (Customer, Lead, Unit, Contract)...'}" autocomplete="off">
                <div id="recrm-global-search-results"></div>
            </div>
            <div style="display:flex; align-items:center; gap:10px; position:relative;">
                <button type="button" onclick="window.RECRM.ui.openDomainReportsModal()" style="background:#1e293b; color:#e2e8f0; border:1px solid #334155; border-radius:6px; padding:4px 10px; cursor:pointer; font-weight:600;">
                    📊 ${isAr ? 'التقارير والتصدير CSV' : 'Reports & CSV'}
                </button>
                <button type="button" id="recrm-alert-bell-btn" style="background:#1e293b; color:#fff; border:1px solid #334155; border-radius:6px; padding:4px 10px; cursor:pointer; position:relative;">
                    🔔 <span id="recrm-alert-badge" style="background:#ef4444; color:#fff; border-radius:999px; padding:1px 6px; font-size:0.75em; font-weight:700; display:none;">0</span>
                </button>
                <div id="recrm-alert-dropdown" style="inset-inline-end:0;"></div>
            </div>
        `;
        document.body.insertBefore(bar, document.body.firstChild);

        const sInput = document.getElementById('recrm-global-search-input');
        const sBox = document.getElementById('recrm-global-search-results');
        sInput.addEventListener('input', utils.debounce(async () => {
            const q = (sInput.value || '').trim();
            if (!q) { sBox.style.display = 'none'; return; }
            try {
                const res = await apiRequest(`/api/v1/search?q=${encodeURIComponent(q)}`);
                const items = (res.data && res.data.results) || [];
                sBox.innerHTML = items.length ? items.map(it => `
                    <a href="${it.url}" style="display:block; padding:8px 12px; border-bottom:1px solid #f1f5f9; text-decoration:none; color:#0f172a;">
                        <div style="font-size:0.75em; font-weight:700; color:#2563eb;">${it.entity} • ${it.id}</div>
                        <div style="font-weight:700; font-size:0.9em;">${utils.escapeHtml(it.title || '')}</div>
                        <div style="font-size:0.78em; color:#64748b;">${utils.escapeHtml(it.subtitle || '')}</div>
                    </a>
                `).join('') : `<div style="padding:12px; color:#94a3b8; text-align:center;">No matches</div>`;
                sBox.style.display = 'block';
            } catch (_) {}
        }, 260));

        const bellBtn = document.getElementById('recrm-alert-bell-btn');
        const alertDrop = document.getElementById('recrm-alert-dropdown');
        const badge = document.getElementById('recrm-alert-badge');
        async function refreshAlerts() {
            try {
                const res = await apiRequest('/api/v1/notifications/alerts');
                const alerts = (res.data && res.data.alerts) || [];
                if (alerts.length > 0) {
                    badge.textContent = alerts.length;
                    badge.style.display = 'inline-block';
                } else {
                    badge.style.display = 'none';
                }
                alertDrop.innerHTML = alerts.length ? alerts.map(a => `
                    <a href="${a.url}" style="display:block; padding:9px 12px; border-bottom:1px solid #f1f5f9; text-decoration:none; color:#0f172a;">
                        <div style="font-size:0.74em; font-weight:700; color:${a.severity === 'HIGH' ? '#dc2626' : '#d97706'};">${a.type}</div>
                        <div style="font-size:0.88em; font-weight:600;">${utils.escapeHtml(a.title)}</div>
                    </a>
                `).join('') : `<div style="padding:14px; color:#64748b; text-align:center;">✓ All SLA & compliance queues clear</div>`;
            } catch (_) {}
        }
        bellBtn.onclick = () => {
            alertDrop.style.display = alertDrop.style.display === 'block' ? 'none' : 'block';
        };
        document.addEventListener('click', (ev) => {
            if (!bar.contains(ev.target)) {
                sBox.style.display = 'none';
                alertDrop.style.display = 'none';
            }
        });
        refreshAlerts();
    }

    async function openDomainReportsModal() {
        let overlay = document.getElementById('recrm-reports-hub-modal');
        if (!overlay) {
            overlay = document.createElement('div');
            overlay.id = 'recrm-reports-hub-modal';
            overlay.style.cssText = 'position:fixed; inset:0; background:rgba(15,23,42,0.65); display:flex; align-items:center; justify-content:center; z-index:99998;';
            document.body.appendChild(overlay);
        }
        const domains = [
            { id: 'leads', label: 'العملاء المحتملين (Leads)' },
            { id: 'pipeline', label: 'مسار الصفقات (Pipeline)' },
            { id: 'inventory', label: 'المخزون والوحدات (Inventory)' },
            { id: 'sales', label: 'المبيعات والعقود (Sales)' },
            { id: 'maintenance', label: 'الصيانة وأوامر العمل (Maintenance)' },
            { id: 'collections', label: 'التحصيلات الإيجارية (Collections)' },
            { id: 'commissions', label: 'العمولات والسعي (Commissions)' },
            { id: 'marketing', label: 'الحملات التسويقية (Marketing)' },
            { id: 'security', label: 'الأمان وسجلات الدخول (Security)' },
            { id: 'integrations/health', label: 'صحة التكاملات (Integrations Health)' },
        ];
        overlay.innerHTML = `
            <div dir="rtl" style="background:#fff; border-radius:12px; max-width:900px; width:95%; max-height:88vh; overflow-y:auto; padding:20px;">
                <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:12px;">
                    <h3 style="margin:0;">📊 مركز التقارير التنفيذية وتصدير Excel / CSV</h3>
                    <button type="button" onclick="document.getElementById('recrm-reports-hub-modal').style.display='none'" style="border:none; background:#e2e8f0; border-radius:6px; padding:4px 10px; cursor:pointer;">✕</button>
                </div>
                <div style="display:flex; gap:8px; flex-wrap:wrap; margin-bottom:14px;">
                    <select id="rep-domain-sel" style="padding:6px 10px; border:1px solid #cbd5e1; border-radius:6px;">
                        ${domains.map(d => `<option value="${d.id}">${d.label}</option>`).join('')}
                    </select>
                    <input type="date" id="rep-from" style="padding:6px; border:1px solid #cbd5e1; border-radius:6px;">
                    <input type="date" id="rep-to" style="padding:6px; border:1px solid #cbd5e1; border-radius:6px;">
                    <button type="button" id="rep-run-btn" style="background:#2563eb; color:#fff; border:none; border-radius:6px; padding:6px 14px; cursor:pointer; font-weight:700;">تشغيل التقرير</button>
                    <button type="button" id="rep-xlsx-btn" style="background:#15803d; color:#fff; border:none; border-radius:6px; padding:6px 14px; cursor:pointer; font-weight:700;">📊 تصدير Excel (.xlsx)</button>
                    <button type="button" id="rep-csv-btn" style="background:#0f172a; color:#fff; border:none; border-radius:6px; padding:6px 14px; cursor:pointer; font-weight:700;">⬇ تصدير CSV</button>
                </div>
                <pre id="rep-summary-box" dir="ltr" style="background:#f8fafc; border:1px solid #e2e8f0; border-radius:8px; padding:12px; font-size:0.84em; overflow-x:auto;">اختر التقرير ثم اضغط تشغيل التقرير أو التصدير بصيغة Excel / CSV.</pre>
            </div>
        `;
        overlay.style.display = 'flex';
        const buildParams = (fmt) => {
            const f = document.getElementById('rep-from').value;
            const t = document.getElementById('rep-to').value;
            const q = new URLSearchParams({ format: fmt });
            if (f) q.set('date_from', f);
            if (t) q.set('date_to', t);
            return q.toString();
        };
        document.getElementById('rep-run-btn').onclick = async () => {
            const dom = document.getElementById('rep-domain-sel').value;
            const res = await apiRequest(`/api/v1/reports/${dom}?${buildParams('json')}`);
            document.getElementById('rep-summary-box').textContent = JSON.stringify(res.data.summary, null, 2) + `\n\nSample Rows (${res.data.count}):\n` + JSON.stringify((res.data.rows || []).slice(0, 5), null, 2);
        };
        document.getElementById('rep-xlsx-btn').onclick = () => {
            const dom = document.getElementById('rep-domain-sel').value;
            window.open(`${getApiBase()}/api/v1/reports/${dom}?${buildParams('xlsx')}`, '_blank');
        };
        document.getElementById('rep-csv-btn').onclick = () => {
            const dom = document.getElementById('rep-domain-sel').value;
            window.open(`${getApiBase()}/api/v1/reports/${dom}?${buildParams('csv')}`, '_blank');
        };
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', injectGlobalResponsiveAndOmnibar);
    } else {
        setTimeout(injectGlobalResponsiveAndOmnibar, 0);
    }

    // -------------------------------------------------------------------------
    // 11. Global Namespace Export
    // -------------------------------------------------------------------------
    const RECRM = {
        api,
        apiRequest,
        showToast,
        ui: {
            toast: showToast,
            confirm: confirmDialog,
            renderPagination,
            openSituationModal,
            openDomainReportsModal,
            showEditViewingModal,
            showViewingsManagerModal,
            collectSituationInvoice,
            generateDealFeeInvoices,
            approveSituationCommission,
            payoutSituationCommission
        },
        format,
        utils
    };

    window.RECRM = RECRM;

    // Backward compatibility globals
    window.apiRequest = apiRequest;
    window.showToast = showToast;
    window.copyId = utils.copyToClipboard;
    window.formatCurrency = format.currency;
    window.formatDate = format.date;
    window.openSituationModal = openSituationModal;
    window.showSituationModal = openSituationModal;
    window.showEditViewingModal = showEditViewingModal;
    window.showViewingsManagerModal = showViewingsManagerModal;
    window.openEditViewingModal = showEditViewingModal;
    window.openViewingsManagerModal = showViewingsManagerModal;
    window.collectSituationInvoice = collectSituationInvoice;
    window.generateDealFeeInvoices = generateDealFeeInvoices;
    window.approveSituationCommission = approveSituationCommission;
    window.payoutSituationCommission = payoutSituationCommission;

})(window);
