import re
import os

DOCS_PATH = "src/ui/documents.html"

with open(DOCS_PATH, "r", encoding="utf-8") as f:
    content = f.read()

# 1. New Modernized CSS Style Block
new_style = """    <style>
        :root {
            --primary: #1e3a8a;
            --primary-dark: #0f172a;
            --primary-light: #2563eb;
            --primary-hover: #1d4ed8;
            --primary-subtle: #eff6ff;
            --primary-border: #bfdbfe;
            --secondary: #0ea5e9;
            --bg: #f8fafc;
            --card-bg: #ffffff;
            --text-main: #0f172a;
            --text-muted: #64748b;
            --border: #e2e8f0;
            --border-light: #f1f5f9;
            --success: #16a34a;
            --success-bg: #ecfdf5;
            --success-border: #a7f3d0;
            --warning: #d97706;
            --warning-bg: #fffbeb;
            --warning-border: #fde68a;
            --danger: #dc2626;
            --danger-bg: #fef2f2;
            --danger-border: #fecaca;
            --info: #0284c7;
            --info-bg: #f0f9ff;
            --info-border: #bae6fd;
            --radius-xs: 4px;
            --radius-sm: 6px;
            --radius-md: 8px;
            --radius-lg: 12px;
            --radius-xl: 16px;
            --h-control: 38px;
            --h-btn-sm: 30px;
            --h-btn-md: 38px;
            --ar-font: 'Cairo', 'Tajawal', 'Almarai', 'Sakkal Majalla', -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
        }

        /* Top-Tier Professional Arabic Typography */
        [lang="ar"], [dir="rtl"], [dir="rtl"] body, html[lang="ar"], html[dir="rtl"] {
            font-family: var(--ar-font) !important;
        }
        [dir="rtl"] button, [dir="rtl"] input, [dir="rtl"] select, [dir="rtl"] textarea,
        [dir="rtl"] .nav li a, [dir="rtl"] h1, [dir="rtl"] h2, [dir="rtl"] h3, [dir="rtl"] h4, [dir="rtl"] th, [dir="rtl"] td,
        [dir="rtl"] p, [dir="rtl"] span, [dir="rtl"] label, [dir="rtl"] strong {
            font-family: var(--ar-font) !important;
        }
        .ar-font {
            font-family: var(--ar-font) !important;
        }

        /* Global Geometric Symmetry & Single-Line Utility */
        .ellipsis-1 {
            white-space: nowrap !important;
            overflow: hidden !important;
            text-overflow: ellipsis !important;
        }

        body {
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
            margin: 0;
            padding: 0;
            background-color: var(--bg);
            color: var(--text-main);
            -webkit-font-smoothing: antialiased;
        }

        /* Header & Navigation */
        .header {
            background-color: var(--primary);
            color: white;
            padding: 12px 24px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            box-shadow: 0 2px 8px rgba(15, 23, 42, 0.15);
        }
        .logo-wrap { display: flex; align-items: center; gap: 12px; }
        .logo { font-size: 1.35em; font-weight: 800; letter-spacing: -0.5px; }
        .badge-header {
            font-size: 0.78em;
            background: rgba(255, 255, 255, 0.2);
            border: 1px solid rgba(255, 255, 255, 0.35);
            padding: 3px 10px;
            border-radius: var(--radius-sm);
            white-space: nowrap;
            font-weight: 600;
        }
        .lang-btn {
            background: rgba(255, 255, 255, 0.15);
            border: 1px solid rgba(255, 255, 255, 0.3);
            color: white;
            height: 32px;
            padding: 0 12px;
            border-radius: var(--radius-sm);
            cursor: pointer;
            font-size: 0.84em;
            font-weight: 700;
            display: inline-flex;
            align-items: center;
            gap: 6px;
            white-space: nowrap;
            transition: all 0.15s ease;
        }
        .lang-btn:hover { background: rgba(255, 255, 255, 0.25); }

        .nav { background-color: #0f172a; padding: 0 16px; border-bottom: 1px solid #1e293b; }
        .nav ul { list-style: none; margin: 0; padding: 0; display: flex; flex-wrap: wrap; }
        .nav li a {
            display: inline-block;
            padding: 11px 16px;
            color: #cbd5e1;
            text-decoration: none;
            font-size: 0.88em;
            font-weight: 600;
            white-space: nowrap;
            transition: all 0.15s ease;
        }
        .nav li a:hover, .nav li a.active {
            background-color: #1e3a8a;
            color: #ffffff;
            border-bottom: 3px solid var(--secondary);
        }

        .sub-nav-banner {
            background: #0f172a;
            border-bottom: 2px solid #3b82f6;
            color: #e2e8f0;
            padding: 8px 24px;
            display: flex;
            justify-content: space-between;
            align-items: center;
        }
        .sub-nav-banner .banner-title {
            font-size: 1.1em;
            font-weight: 700;
            color: #60a5fa;
            white-space: nowrap;
        }
        .sub-nav-banner .banner-subtitle {
            font-size: 0.8em;
            color: #94a3b8;
            white-space: nowrap;
        }

        .content {
            padding: 24px;
            max-width: 1440px;
            margin: 0 auto;
        }

        /* KPI Cards Grid - Symmetrical & Single-Line */
        .kpi-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
            gap: 16px;
            margin-bottom: 22px;
        }
        .kpi-card {
            background: var(--card-bg);
            border: 1px solid var(--border);
            border-radius: var(--radius-lg);
            padding: 16px 20px;
            box-shadow: 0 1px 3px rgba(0,0,0,0.04);
            position: relative;
            height: 108px;
            box-sizing: border-box;
            display: flex;
            flex-direction: column;
            justify-content: space-between;
            transition: transform 0.15s ease, box-shadow 0.15s ease;
        }
        .kpi-card:hover {
            transform: translateY(-2px);
            box-shadow: 0 4px 12px rgba(15, 23, 42, 0.08);
        }
        .kpi-card::before {
            content: "";
            position: absolute;
            top: 0; left: 0; right: 0;
            height: 4px;
            background: var(--primary-light);
            border-top-left-radius: var(--radius-lg);
            border-top-right-radius: var(--radius-lg);
        }
        .kpi-card.urgent::before { background: var(--danger); }
        .kpi-card.warning::before { background: var(--warning); }
        .kpi-card.success::before { background: var(--success); }
        .kpi-title {
            font-size: 0.78em;
            color: var(--text-muted);
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.5px;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
        }
        .kpi-value {
            font-size: 1.85em;
            font-weight: 800;
            line-height: 1;
            color: var(--text-main);
            margin: 4px 0;
            white-space: nowrap;
        }
        .kpi-sub {
            font-size: 0.78em;
            color: var(--text-muted);
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
        }

        /* Official Company Licenses Section - High End Architecture */
        .company-licenses-container {
            background: #ffffff;
            border: 1.5px solid #bfdbfe;
            border-radius: var(--radius-xl);
            padding: 18px 22px;
            margin-bottom: 22px;
            box-shadow: 0 4px 16px -2px rgba(30, 58, 138, 0.06);
            background: linear-gradient(180deg, #ffffff 0%, #f8faff 100%);
        }
        .company-licenses-header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 12px;
            border-bottom: 1.5px solid #dbeafe;
            padding-bottom: 14px;
        }
        .company-licenses-header-left {
            display: flex;
            align-items: center;
            gap: 12px;
        }
        .company-header-icon-box {
            width: 42px;
            height: 42px;
            min-width: 42px;
            background: #eff6ff;
            border: 1.5px solid #bfdbfe;
            border-radius: var(--radius-md);
            display: inline-flex;
            align-items: center;
            justify-content: center;
            font-size: 1.45rem;
            color: var(--primary);
        }
        .company-header-titles h3 {
            margin: 0;
            font-size: 1.12rem;
            font-weight: 800;
            color: var(--primary);
            white-space: nowrap;
        }
        .company-header-subtitle {
            font-size: 0.82rem;
            color: var(--text-muted);
            margin-top: 2px;
            white-space: nowrap;
        }
        .company-header-actions {
            display: flex;
            gap: 8px;
            align-items: center;
        }
        .btn-license-refresh {
            height: 36px;
            padding: 0 16px;
            background: #166534;
            color: #ffffff;
            font-weight: 700;
            font-size: 0.84rem;
            border: none;
            border-radius: var(--radius-md);
            cursor: pointer;
            display: inline-flex;
            align-items: center;
            gap: 6px;
            white-space: nowrap;
            box-shadow: 0 2px 4px rgba(22, 101, 52, 0.2);
            transition: all 0.15s ease;
        }
        .btn-license-refresh:hover {
            background: #14532d;
            box-shadow: 0 3px 8px rgba(22, 101, 52, 0.3);
        }
        .btn-license-toggle {
            height: 36px;
            padding: 0 14px;
            background: #ffffff;
            color: var(--primary);
            border: 1px solid var(--primary-border);
            border-radius: var(--radius-md);
            font-weight: 700;
            font-size: 0.84rem;
            cursor: pointer;
            display: inline-flex;
            align-items: center;
            gap: 6px;
            white-space: nowrap;
            transition: all 0.15s ease;
        }
        .btn-license-toggle:hover {
            background: #eff6ff;
            border-color: #93c5fd;
        }

        /* Licenses Cards Grid - Strict Symmetrical Geometry */
        .company-licenses-grid {
            display: grid;
            grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
            gap: 16px;
            margin-top: 16px;
        }
        .company-license-card {
            background: #ffffff;
            border: 1px solid #dbeafe;
            border-radius: var(--radius-lg);
            padding: 16px 18px;
            box-shadow: 0 1px 4px rgba(30, 58, 138, 0.04);
            display: flex;
            flex-direction: column;
            justify-content: space-between;
            height: 220px; /* Fixed height for absolute geometric symmetry */
            box-sizing: border-box;
            position: relative;
            overflow: hidden;
            transition: transform 0.2s cubic-bezier(0.16, 1, 0.3, 1), box-shadow 0.2s ease, border-color 0.2s ease;
        }
        .company-license-card:hover {
            border-color: #3b82f6;
            box-shadow: 0 8px 20px rgba(30, 58, 138, 0.1);
            transform: translateY(-2px);
        }
        .company-license-card::before {
            content: "";
            position: absolute;
            top: 0; left: 0; right: 0;
            height: 3.5px;
            background: #3b82f6;
        }

        /* License Card Zone 1: Header */
        .company-card-header {
            display: flex;
            justify-content: space-between;
            align-items: flex-start;
            gap: 8px;
        }
        .company-card-title-group {
            display: flex;
            align-items: center;
            gap: 10px;
            min-width: 0;
            flex: 1;
        }
        .company-icon-box {
            width: 38px;
            height: 38px;
            min-width: 38px;
            border-radius: var(--radius-md);
            display: inline-flex;
            align-items: center;
            justify-content: center;
            font-size: 1.35rem;
        }
        .company-card-titles {
            min-width: 0;
            flex: 1;
        }
        .company-lic-main-title {
            font-size: 0.92rem;
            font-weight: 800;
            color: var(--primary);
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
            line-height: 1.3;
        }
        .company-lic-sub-title {
            font-size: 0.77rem;
            color: var(--text-muted);
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
            margin-top: 2px;
        }
        .company-lic-badge {
            background: #eff6ff;
            color: #1d4ed8;
            font-size: 0.72rem;
            font-weight: 700;
            padding: 3px 8px;
            border-radius: 9999px;
            border: 1px solid #bfdbfe;
            white-space: nowrap;
            flex-shrink: 0;
        }

        /* License Card Zone 2: Data Matrix */
        .company-card-matrix {
            background: #f8fafc;
            border: 1px solid #e2e8f0;
            border-radius: var(--radius-md);
            padding: 8px 12px;
            display: flex;
            flex-direction: column;
            gap: 5px;
            margin: 6px 0;
        }
        .company-matrix-row {
            display: flex;
            justify-content: space-between;
            align-items: center;
            font-size: 0.82rem;
            white-space: nowrap;
            gap: 6px;
        }
        .matrix-label {
            color: var(--text-muted);
            font-weight: 500;
            white-space: nowrap;
        }
        .matrix-value-mono {
            font-family: ui-monospace, SFMono-Regular, monospace;
            font-weight: 800;
            color: var(--text-main);
            direction: ltr;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
        }
        .matrix-value-date {
            font-weight: 700;
            color: #334155;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
            max-width: 190px;
        }

        /* License Card Zone 3: Footer Actions */
        .company-card-footer {
            display: flex;
            justify-content: space-between;
            align-items: center;
            gap: 8px;
            border-top: 1px dashed #e2e8f0;
            padding-top: 10px;
            white-space: nowrap;
        }
        .company-actions-group {
            display: flex;
            gap: 6px;
            align-items: center;
            flex-shrink: 0;
        }
        .btn-company-preview {
            height: var(--h-btn-sm);
            padding: 0 10px;
            background: #eff6ff;
            color: #1d4ed8;
            border: 1px solid #bfdbfe;
            border-radius: var(--radius-sm);
            font-size: 0.78rem;
            font-weight: 700;
            cursor: pointer;
            display: inline-flex;
            align-items: center;
            gap: 4px;
            white-space: nowrap;
            transition: all 0.15s ease;
        }
        .btn-company-preview:hover {
            background: #dbeafe;
            border-color: #93c5fd;
        }
        .btn-company-origin {
            height: var(--h-btn-sm);
            padding: 0 10px;
            background: var(--primary);
            color: #ffffff;
            border: none;
            border-radius: var(--radius-sm);
            font-size: 0.78rem;
            font-weight: 700;
            text-decoration: none;
            display: inline-flex;
            align-items: center;
            gap: 4px;
            white-space: nowrap;
            transition: all 0.15s ease;
        }
        .btn-company-origin:hover {
            background: #1e40af;
        }

        /* Category Filter Tabs - Symmetric Single-Line Pills */
        .category-tabs {
            display: flex;
            gap: 8px;
            margin-bottom: 20px;
            overflow-x: auto;
            padding-bottom: 4px;
            scrollbar-width: thin;
        }
        .cat-pill {
            display: inline-flex;
            align-items: center;
            justify-content: center;
            gap: 6px;
            height: var(--h-control);
            padding: 0 16px;
            background: #ffffff;
            color: #334155;
            border: 1px solid var(--border);
            border-radius: var(--radius-md);
            font-size: 0.84rem;
            font-weight: 600;
            cursor: pointer;
            white-space: nowrap !important;
            flex-shrink: 0;
            transition: all 0.15s ease;
            box-sizing: border-box;
        }
        .cat-pill:hover {
            background: #f1f5f9;
            border-color: #cbd5e1;
            color: #0f172a;
        }
        .cat-pill.active {
            background: var(--primary);
            color: #ffffff;
            border-color: var(--primary);
            box-shadow: 0 2px 6px rgba(30, 58, 138, 0.25);
        }

        /* Toolbar & Controls - Equal 38px Geometric Heights */
        .toolbar {
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 12px;
            margin-bottom: 18px;
        }
        .filters {
            display: flex;
            gap: 8px;
            flex-wrap: wrap;
            align-items: center;
        }
        .search-wrap {
            position: relative;
            display: inline-flex;
            align-items: center;
        }
        .search-input {
            height: var(--h-control);
            padding: 0 34px 0 12px;
            border: 1px solid var(--border);
            border-radius: var(--radius-md);
            font-size: 0.85rem;
            width: 260px;
            box-sizing: border-box;
            background: #ffffff;
            color: var(--text-main);
            outline: none;
            transition: border-color 0.15s ease;
        }
        [dir="rtl"] .search-input {
            padding: 0 12px 0 34px;
        }
        .search-input:focus {
            border-color: var(--primary-light);
            box-shadow: 0 0 0 2px rgba(37, 99, 235, 0.12);
        }
        .search-clear-btn {
            position: absolute;
            inset-inline-end: 10px;
            background: none;
            border: none;
            color: #94a3b8;
            cursor: pointer;
            display: none;
            font-size: 14px;
            padding: 0;
            line-height: 1;
        }
        .select-filter {
            height: var(--h-control);
            padding: 0 12px;
            border: 1px solid var(--border);
            border-radius: var(--radius-md);
            font-size: 0.85rem;
            background: #ffffff;
            color: var(--text-main);
            box-sizing: border-box;
            outline: none;
            cursor: pointer;
            white-space: nowrap;
            transition: border-color 0.15s ease;
        }
        .select-filter:focus {
            border-color: var(--primary-light);
            box-shadow: 0 0 0 2px rgba(37, 99, 235, 0.12);
        }
        .checkbox-filter-wrap {
            height: var(--h-control);
            display: inline-flex;
            align-items: center;
            gap: 8px;
            padding: 0 12px;
            background: #ffffff;
            border: 1px solid var(--border);
            border-radius: var(--radius-md);
            cursor: pointer;
            font-size: 0.85rem;
            color: #334155;
            white-space: nowrap;
            user-select: none;
            box-sizing: border-box;
            transition: all 0.15s ease;
        }
        .checkbox-filter-wrap:hover {
            border-color: #cbd5e1;
            background: #f8fafc;
        }
        .page-size-wrap {
            height: var(--h-control);
            display: inline-flex;
            align-items: center;
            gap: 6px;
            white-space: nowrap;
        }
        .view-toggle-group {
            height: var(--h-control);
            display: inline-flex;
            align-items: center;
            background: #f1f5f9;
            border: 1px solid var(--border);
            border-radius: var(--radius-md);
            padding: 3px;
            box-sizing: border-box;
            gap: 2px;
        }
        .view-btn {
            height: 30px;
            background: transparent;
            border: none;
            color: #64748b;
            padding: 0 12px;
            border-radius: var(--radius-sm);
            font-size: 0.82rem;
            font-weight: 700;
            cursor: pointer;
            display: inline-flex;
            align-items: center;
            gap: 6px;
            white-space: nowrap;
            transition: all 0.15s ease;
        }
        .view-btn:hover {
            color: #0f172a;
        }
        .view-btn.active {
            background: #ffffff;
            color: var(--primary);
            box-shadow: 0 1px 3px rgba(0,0,0,0.1);
        }
        .btn-primary-action {
            height: var(--h-control);
            padding: 0 16px;
            background: var(--primary);
            color: #ffffff;
            border: none;
            border-radius: var(--radius-md);
            font-size: 0.86rem;
            font-weight: 700;
            cursor: pointer;
            display: inline-flex;
            align-items: center;
            gap: 6px;
            white-space: nowrap;
            box-shadow: 0 2px 4px rgba(30, 58, 138, 0.2);
            box-sizing: border-box;
            transition: all 0.15s ease;
        }
        .btn-primary-action:hover {
            background: #1e40af;
            box-shadow: 0 4px 8px rgba(30, 58, 138, 0.3);
        }

        /* Modern Dense Table View - Strict Vertical & Row Alignment */
        .dense-table-wrapper {
            background: #ffffff;
            border-radius: var(--radius-lg);
            border: 1px solid var(--border);
            box-shadow: 0 1px 3px rgba(0,0,0,0.04);
            overflow: hidden;
            width: 100%;
            margin-bottom: 22px;
        }
        .dense-table {
            width: 100%;
            border-collapse: separate;
            border-spacing: 0;
            table-layout: fixed;
            font-size: 0.84rem;
            text-align: right;
        }
        [dir="ltr"] .dense-table { text-align: left; }
        .dense-table th {
            background: #f8fafc;
            color: #475569;
            font-size: 0.76rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.4px;
            padding: 12px 14px;
            border-bottom: 1.5px solid var(--border);
            white-space: nowrap;
            vertical-align: middle;
        }
        .dense-table td {
            padding: 8px 12px;
            border-bottom: 1px solid #f1f5f9;
            vertical-align: middle !important;
            height: 64px; /* Uniform row height */
            box-sizing: border-box;
        }
        .dense-table tr:hover td {
            background: #f8faff;
        }
        .dense-table tr:last-child td {
            border-bottom: none;
        }

        /* Table Column 1: Document Info */
        .col-doc-info {
            min-width: 0;
        }
        .table-cell-row-1 {
            display: flex;
            align-items: center;
            gap: 6px;
            margin-bottom: 3px;
            white-space: nowrap;
            overflow: hidden;
        }
        .table-doc-filename {
            font-weight: 700;
            color: #0f172a;
            font-size: 0.88rem;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
            display: block;
            line-height: 1.3;
        }
        .table-doc-notes {
            font-size: 0.74rem;
            color: #64748b;
            margin-top: 2px;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
            display: block;
        }

        /* Table Column 2: Linked Entity Chips */
        .col-linked-entity {
            min-width: 0;
        }
        .table-chips-container {
            display: flex;
            align-items: center;
            gap: 4px;
            white-space: nowrap;
            overflow: hidden;
        }

        /* Table Column 3: Dates & Status */
        .col-dates-status {
            min-width: 0;
            white-space: nowrap;
        }
        .table-dates-line {
            font-size: 0.78rem;
            color: #475569;
            margin-bottom: 4px;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
        }
        .date-lbl { color: #94a3b8; font-weight: 500; }
        .date-sep { color: #cbd5e1; margin: 0 4px; }
        .table-status-line {
            display: flex;
            align-items: center;
            gap: 6px;
            white-space: nowrap;
        }

        /* Table Column 4: Quick Actions Ribbon (Single Line Zero Wrap) */
        .col-quick-actions {
            text-align: center;
            white-space: nowrap;
            vertical-align: middle !important;
        }
        .table-actions-ribbon {
            display: flex;
            gap: 4px;
            align-items: center;
            justify-content: center;
            flex-wrap: nowrap;
            white-space: nowrap;
            width: 100%;
        }
        .btn-table-preview {
            height: var(--h-btn-sm);
            padding: 0 10px;
            font-size: 0.78rem;
            font-weight: 700;
            white-space: nowrap;
            border-radius: var(--radius-sm);
            background: var(--primary);
            color: #ffffff;
            border: none;
            cursor: pointer;
            display: inline-flex;
            align-items: center;
            gap: 4px;
            flex-shrink: 0;
            transition: all 0.15s ease;
        }
        .btn-table-preview:hover {
            background: #1e40af;
        }
        .btn-table-icon {
            width: var(--h-btn-sm);
            height: var(--h-btn-sm);
            min-width: var(--h-btn-sm);
            border-radius: var(--radius-sm);
            border: 1px solid var(--border);
            background: #ffffff;
            color: #475569;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            font-size: 0.85rem;
            cursor: pointer;
            padding: 0;
            flex-shrink: 0;
            box-sizing: border-box;
            transition: all 0.15s ease;
        }
        .btn-table-icon:hover {
            background: #f1f5f9;
            border-color: #cbd5e1;
            color: #0f172a;
        }
        .btn-table-icon.edit:hover {
            background: #eff6ff;
            border-color: #bfdbfe;
            color: #1d4ed8;
        }
        .btn-table-icon.archive:hover {
            background: #fffbeb;
            border-color: #fde68a;
            color: #b45309;
        }
        .btn-table-icon.danger:hover {
            background: #fef2f2;
            border-color: #fecaca;
            color: #b91c1c;
        }

        /* Modern Document Cards Grid View */
        .docs-cards-grid {
            display: grid;
            grid-template-columns: repeat(auto-fill, minmax(340px, 1fr));
            gap: 16px;
            margin-bottom: 22px;
            width: 100%;
        }
        .doc-card {
            background: #ffffff;
            border: 1px solid var(--border);
            border-radius: var(--radius-lg);
            padding: 16px 18px;
            box-shadow: 0 1px 3px rgba(0,0,0,0.04);
            height: 245px; /* Symmetrical Card Height */
            box-sizing: border-box;
            display: flex;
            flex-direction: column;
            justify-content: space-between;
            position: relative;
            overflow: hidden;
            transition: transform 0.2s cubic-bezier(0.16, 1, 0.3, 1), box-shadow 0.2s ease, border-color 0.2s ease;
        }
        .doc-card:hover {
            border-color: #94a3b8;
            box-shadow: 0 8px 20px rgba(15, 23, 42, 0.08);
            transform: translateY(-2px);
        }
        .doc-card::before {
            content: "";
            position: absolute;
            top: 0; left: 0; right: 0;
            height: 3.5px;
            background: #cbd5e1;
        }
        .doc-card.card-tech::before { background: #2563eb; }
        .doc-card.card-legal::before { background: #9333ea; }
        .doc-card.card-fin::before { background: #eab308; }
        .doc-card.card-offer::before { background: #ea580c; }
        .doc-card.card-id::before { background: #10b981; }

        .doc-card-header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            gap: 8px;
            margin-bottom: 8px;
            white-space: nowrap;
        }
        .doc-card-badges {
            display: flex;
            gap: 4px;
            align-items: center;
            white-space: nowrap;
        }
        .doc-card-body {
            flex: 1;
            min-width: 0;
            display: flex;
            flex-direction: column;
            justify-content: flex-start;
        }
        .doc-card-title {
            font-size: 0.92rem;
            font-weight: 700;
            color: #0f172a;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
            margin-bottom: 4px;
            line-height: 1.35;
        }
        .doc-card-notes {
            font-size: 0.76rem;
            color: #64748b;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
            margin-bottom: 8px;
            line-height: 1.3;
        }
        .doc-card-notes-placeholder {
            height: 14px;
            margin-bottom: 8px;
        }
        .doc-chips-wrap {
            display: flex;
            align-items: center;
            gap: 4px;
            white-space: nowrap;
            overflow: hidden;
        }

        .doc-card-footer {
            margin-top: 8px;
        }
        .doc-dates-row {
            display: flex;
            justify-content: space-between;
            align-items: center;
            font-size: 0.76rem;
            color: #64748b;
            padding: 6px 0;
            border-top: 1px dashed #e2e8f0;
            border-bottom: 1px dashed #e2e8f0;
            margin-bottom: 10px;
            white-space: nowrap;
        }
        .doc-date-item {
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
        }
        .doc-card-actions {
            display: flex;
            align-items: center;
            gap: 4px;
            white-space: nowrap;
            overflow: hidden;
        }
        .btn-preview-main {
            flex: 1;
            height: 32px;
            background: var(--primary);
            color: #ffffff;
            border: none;
            padding: 0 10px;
            border-radius: var(--radius-sm);
            font-size: 0.82rem;
            font-weight: 700;
            cursor: pointer;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            gap: 5px;
            white-space: nowrap;
            transition: background 0.15s ease;
        }
        .btn-preview-main:hover {
            background: #1e40af;
        }
        .btn-icon-action {
            width: 32px;
            height: 32px;
            min-width: 32px;
            border-radius: var(--radius-sm);
            background: #ffffff;
            border: 1px solid var(--border);
            color: #475569;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            font-size: 0.85rem;
            cursor: pointer;
            padding: 0;
            flex-shrink: 0;
            box-sizing: border-box;
            transition: all 0.15s ease;
        }
        .btn-icon-action:hover {
            background: #f1f5f9;
            border-color: #cbd5e1;
            color: #0f172a;
        }
        .btn-icon-action.edit:hover {
            background: #eff6ff;
            border-color: #bfdbfe;
            color: #1d4ed8;
        }
        .btn-icon-action.archive:hover {
            background: #fffbeb;
            border-color: #fde68a;
            color: #b45309;
        }
        .btn-icon-action.danger:hover {
            background: #fef2f2;
            border-color: #fecaca;
            color: #b91c1c;
        }

        /* Universal Badges & Chips */
        .id-badge {
            font-family: ui-monospace, SFMono-Regular, monospace;
            font-size: 0.74rem;
            background: #f1f5f9;
            color: #0f172a;
            padding: 2px 6px;
            border-radius: var(--radius-xs);
            border: 1px solid #cbd5e1;
            user-select: all;
            white-space: nowrap;
            font-weight: 600;
            display: inline-block;
        }
        .badge {
            padding: 2px 8px;
            border-radius: 9999px;
            font-size: 0.74em;
            font-weight: 700;
            display: inline-flex;
            align-items: center;
            white-space: nowrap;
        }
        .badge-active { background: var(--success-bg); color: var(--success); border: 1px solid var(--success-border); }
        .badge-archived { background: #f1f5f9; color: #475569; border: 1px solid #e2e8f0; }
        .badge-expired { background: var(--danger-bg); color: var(--danger); border: 1px solid var(--danger-border); }
        .badge-expiring { background: var(--warning-bg); color: var(--warning); border: 1px solid var(--warning-border); }

        .type-tag {
            font-size: 0.76em;
            font-weight: 700;
            padding: 2px 8px;
            border-radius: var(--radius-xs);
            background: #e0f2fe;
            color: #0369a1;
            display: inline-flex;
            align-items: center;
            gap: 4px;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
            max-width: 170px;
        }
        .type-tag.legal { background: #f3e8ff; color: #6b21a8; }
        .type-tag.id { background: #ecfdf5; color: #047857; }
        .type-tag.fin { background: #fef9c3; color: #854d0e; }
        .type-tag.tech { background: #dbeafe; color: #1e40af; }
        .type-tag.offer { background: #ffedd5; color: #9a3412; }

        .doc-chip {
            background: #f8fafc;
            color: #334155;
            font-size: 0.74rem;
            font-weight: 600;
            padding: 2px 7px;
            border-radius: var(--radius-xs);
            display: inline-flex;
            align-items: center;
            gap: 4px;
            border: 1px solid #e2e8f0;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
            max-width: 150px;
        }

        /* Pagination & Search Controls */
        .pagination-container {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-top: 18px;
            padding: 12px 18px;
            background: #ffffff;
            border: 1px solid var(--border);
            border-radius: var(--radius-md);
            flex-wrap: wrap;
            gap: 12px;
            box-shadow: 0 1px 3px rgba(0,0,0,0.04);
        }
        .page-btn {
            background: #ffffff;
            border: 1px solid var(--border);
            color: var(--text-main);
            height: 32px;
            padding: 0 10px;
            border-radius: var(--radius-sm);
            font-size: 0.82rem;
            font-weight: 600;
            cursor: pointer;
            transition: all 0.15s ease;
            min-width: 32px;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            white-space: nowrap;
        }
        .page-btn:hover:not(:disabled) {
            background: #f1f5f9;
            border-color: #cbd5e1;
        }
        .page-btn.active {
            background: var(--primary);
            color: white;
            border-color: var(--primary);
        }
        .page-btn:disabled {
            opacity: 0.45;
            cursor: not-allowed;
        }

        /* Generic Modals */
        .modal-overlay {
            position: fixed;
            top: 0; left: 0; right: 0; bottom: 0;
            background: rgba(15, 23, 42, 0.65);
            display: none;
            justify-content: center;
            align-items: center;
            z-index: 1000;
            backdrop-filter: blur(2px);
        }
        .modal {
            background: white;
            border-radius: var(--radius-lg);
            width: 100%;
            max-width: 620px;
            padding: 24px;
            box-shadow: 0 15px 35px rgba(0,0,0,0.25);
            max-height: 90vh;
            overflow-y: auto;
        }
        .modal-header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 18px;
            border-bottom: 1px solid var(--border);
            padding-bottom: 12px;
        }
        .modal-header h3 { margin: 0; font-size: 1.15rem; font-weight: 800; color: var(--primary); }
        .close-btn { background: none; border: none; font-size: 1.4em; cursor: pointer; color: var(--text-muted); }
        .form-group { margin-bottom: 14px; }
        .form-group label { display: block; font-size: 0.84em; font-weight: 700; margin-bottom: 6px; color: #334155; }
        .form-group input, .form-group select, .form-group textarea {
            width: 100%;
            height: var(--h-control);
            padding: 0 12px;
            border: 1px solid var(--border);
            border-radius: var(--radius-md);
            font-size: 0.88em;
            box-sizing: border-box;
            outline: none;
            background: #ffffff;
            color: var(--text-main);
        }
        .form-group textarea {
            height: 70px;
            padding: 8px 12px;
        }
        .form-row { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
        .modal-actions {
            display: flex;
            justify-content: flex-end;
            gap: 10px;
            margin-top: 20px;
            border-top: 1px solid var(--border);
            padding-top: 14px;
        }
    </style>"""

# Replace style tag
content = re.sub(r'    <style>.*?</style>', new_style, content, flags=re.DOTALL)

# 2. Update markup for company-licenses-section, category-tabs, and toolbar
old_markup_pattern = r'<!-- Official Company Licenses & Expiry Tracking Panel -->.*?<!-- Modern Dual Views Container'
new_markup = """<!-- Official Company Licenses & Expiry Tracking Panel -->
        <div id="company-licenses-section" class="company-licenses-container">
            <div class="company-licenses-header">
                <div class="company-licenses-header-left">
                    <div class="company-header-icon-box">🏛️</div>
                    <div class="company-header-titles">
                        <h3>وثائق وتراخيص المنشأة الرسمية ومتابعة السريان والتجديد</h3>
                        <div class="company-header-subtitle">مكتب معاذ خضر النمري للخدمات العقارية &bull; سجل تجاري: 7038078296 &bull; ترخيص فال: 1200050420</div>
                    </div>
                </div>
                <div class="company-header-actions">
                    <button type="button" class="btn-license-refresh" onclick="triggerLicenseReminders()" title="فحص صلاحيات التراخيص وتوليد مهام التجديد آلياً">
                        <span>🔔</span>
                        <span>فحص وتوليد تنبيهات التجديد</span>
                    </button>
                    <button type="button" class="btn-license-toggle" onclick="toggleCompanyLicenses()" id="btn-toggle-licenses" title="إظهار أو طي بطاقات التراخيص">
                        <span>إخفاء / إظهار التراخيص ⌃</span>
                    </button>
                </div>
            </div>

            <!-- Grid of Official Licenses -->
            <div id="company-licenses-grid" class="company-licenses-grid">
                <div style="text-align: center; color: var(--text-muted); padding: 24px; grid-column: 1/-1;">جاري استدعاء التراخيص الرسمية وتواريخ السريان...</div>
            </div>
        </div>

        <!-- Category Filter Tabs -->
        <div class="category-tabs">
            <button class="cat-pill active" onclick="setDocCategory('ALL', this)">📂 كافة الوثائق والمستندات</button>
            <button class="cat-pill" onclick="setDocCategory('COMPANY', this)" style="border-color:#bfdbfe; background:#eff6ff; color:#1d4ed8; font-weight:700;">🏛️ وثائق وتراخيص المنشأة الرسمية</button>
            <button class="cat-pill" onclick="setDocCategory('INSPECTION', this)">🔍 تقارير الفحص والتقييم النافي للجهالة</button>
            <button class="cat-pill" onclick="setDocCategory('OFFERS', this)">💼 خطابات التفاوض وعروض الاستحواذ</button>
            <button class="cat-pill" onclick="setDocCategory('CONTRACTS', this)">📑 العقود والاتفاقيات الموثقة</button>
            <button class="cat-pill" onclick="setDocCategory('FINANCE', this)">💰 الفواتير وإشعارات RETT والمالية</button>
            <button class="cat-pill" onclick="setDocCategory('LEGAL', this)">🏛️ صكوك الملكية والوثائق الثبوتية</button>
        </div>

        <!-- Toolbar & Filters -->
        <div class="toolbar">
            <div class="filters">
                <div class="search-wrap">
                    <input type="text" id="doc-search" class="search-input" placeholder="Search file, customer, unit, contract..." oninput="onSearchInput(this.value)" onkeyup="if(event.key==='Enter') loadDocuments(1)">
                    <button id="search-clear-btn" class="search-clear-btn" type="button" onclick="clearSearch()">✕</button>
                </div>
                <select id="doc-type-filter" class="select-filter" onchange="loadDocuments(1)">
                    <option value="" data-i18n="opt_all_types">All Document Types</option>
                    <optgroup label="🏛️ وثائق وتراخيص المؤسسة">
                        <option value="COMMERCIAL_REGISTER">شهادة السجل التجاري والرقم الموحد (7038078296)</option>
                        <option value="FAL_LICENSE">رخصة فال العقارية للوساطة والتسويق (1200050420)</option>
                        <option value="MUNICIPAL_LICENSE">رخصة البلدية لممارسة النشاط (480325607096)</option>
                        <option value="CIVIL_DEFENSE_LICENSE">شهادة سلامة وأدوات الوقاية من الحريق (101477667)</option>
                        <option value="COMMERCIAL_ACTIVITIES">بيان أنشطة السجل التجاري المرخصة</option>
                    </optgroup>
                    <optgroup label="📋 الوثائق التشغيلية والعقود">
                        <option value="DUE_DILIGENCE_REPORT">تقرير الفحص الفني والاستثماري (Due Diligence)</option>
                        <option value="INVEST_COMPARATIVE_REPORT">تقرير المقارنة المالية والعوائد الاستثمارية للوحدات</option>
                        <option value="COUNTER_OFFER_LETTER">خطاب التفاوض وتعديل السعر (CapEx)</option>
                        <option value="COMMERCIAL_OFFER">خطاب عرض الاستحواذ / الشراء الرسمي</option>
                        <option value="BASELINE_FINANCIAL_SHEET">ورقة خط الأساس المالي والاستثماري</option>
                        <option value="TAQEEM_VALUATION">تقرير التقييم العقاري المعتمد (مقيم)</option>
                        <option value="TAX_ZAKAT_CLEARANCE">إشعار ضريبة التصرفات العقارية (RETT)</option>
                        <option value="TITLE_DEED">صك ملكية عقارية إلكتروني</option>
                        <option value="TITLE_DEED_AUDIT">تقرير التدقيق القانوني للصك والسجل العقاري</option>
                        <option value="DEFECTS_DISCLOSURE">إقرار البائع بالإفصاح عن عيوب العقار</option>
                        <option value="SOIL_ENVIRONMENTAL_REPORT">تقرير جسات التربة والسلامة الإنشائية SBC</option>
                        <option value="MORTGAGE_PREAPPROVAL">خطاب التأهيل والترشيح للتمويل البنكي</option>
                        <option value="SALE_CONTRACT">عقد بيع نهائي موثق</option>
                        <option value="LEASE">عقد إيجار موحد موثق (إيجار)</option>
                        <option value="RESERVATION">سند واتفاقية حجز الوحدة وسداد العربون</option>
                        <option value="MANAGEMENT_CONTRACT">اتفاقية إدارة أملاك</option>
                        <option value="INVOICE">فاتورة ضريبية رسمية (سداد / سعي وساطة)</option>
                        <option value="PAYMENT_RECEIPT">سند قبض مالي معتمد</option>
                        <option value="COMMISSION_SETTLEMENT">سند صرف واعتماد عمولة الوسيط فال</option>
                        <option value="HANDOVER_PROTOCOL">محضر الفحص والاستلام والتسليم النهائي</option>
                        <option value="NATIONAL_ID">الهوية الوطنية / السجل التجاري</option>
                        <option value="PASSPORT">جواز السفر</option>
                        <option value="PROPERTY_PHOTO">مخطط / صورة عقار معتمد</option>
                    </optgroup>
                </select>
                <select id="doc-status-filter" class="select-filter" onchange="loadDocuments(1)">
                    <option value="" data-i18n="opt_all_status">All Statuses</option>
                    <option value="ACTIVE" data-i18n="opt_active">Active</option>
                    <option value="ARCHIVED" data-i18n="opt_archived">Archived</option>
                </select>
                <label class="checkbox-filter-wrap">
                    <input type="checkbox" id="doc-expiring-only" onchange="loadDocuments(1)">
                    <span data-i18n="lbl_expiring_only">Expiring Soon Only</span>
                </label>
                <div class="page-size-wrap">
                    <span style="font-size: 0.85em; color: var(--text-muted); font-weight: 600;" data-i18n="lbl_page_size">عرض:</span>
                    <select id="doc-page-size" class="select-filter" style="min-width: 95px; font-weight: 600;" onchange="changePageSize()">
                        <option value="50">50</option>
                        <option value="100">100</option>
                        <option value="250">250</option>
                        <option value="500" selected>500 (الكل)</option>
                    </select>
                </div>
            </div>
            <div style="display: flex; gap: 8px; align-items: center; flex-wrap: wrap;">
                <div class="view-toggle-group">
                    <button id="view-cards-btn" type="button" class="view-btn active" onclick="switchDocView('grid')" title="عرض البطاقات الذكية العصرية">
                        🗂️ بطاقات
                    </button>
                    <button id="view-table-btn" type="button" class="view-btn" onclick="switchDocView('table')" title="عرض الجدول المدمج المتناسق هندسياً">
                        📋 جدول مدمج
                    </button>
                </div>
                <button type="button" class="btn-primary-action" onclick="openUploadModal()" data-i18n="btn_upload">
                    <span>+</span>
                    <span>إرفاق / رفع مستند</span>
                </button>
            </div>
        </div>

        <!-- Modern Dual Views Container"""

content = re.sub(old_markup_pattern, new_markup, content, flags=re.DOTALL)

# 3. Update Table Column Headers
old_thead_pattern = r'<thead>\s*<tr>\s*<th style="width: 34%;">.*?</tr>\s*</thead>'
new_thead = """<thead>
                        <tr>
                            <th style="width: 32%;">المستند والتصنيف الرسمي</th>
                            <th style="width: 22%;">الجهة المرتبطة (عميل / وحدة / معاملة)</th>
                            <th style="width: 20%;">سريان الصلاحية والحالة</th>
                            <th style="width: 26%; text-align: center;">الإجراءات السريعة المتاحة</th>
                        </tr>
                    </thead>"""

content = re.sub(old_thead_pattern, new_thead, content, flags=re.DOTALL)

# 4. Update renderDocuments in JS
old_render_docs_pattern = r'function renderDocuments\(items\)\s*\{.*?switchDocView\(currentViewMode\);\s*\}'
new_render_docs = """function renderDocuments(items) {
            const gridContainer = document.getElementById('docs-grid');
            const tbody = document.getElementById('docs-tbody');
            const roleInfo = getUserRoleInfo();

            if (items.length === 0) {
                const emptyMsg = currentLang === 'ar' ? 'لا توجد وثائق مطابقة لخيارات البحث أو الفلترة.' : 'No documents found matching the search criteria.';
                if (gridContainer) {
                    gridContainer.innerHTML = `<div style="grid-column: 1 / -1; text-align: center; padding: 48px 24px; color: var(--text-muted); background: white; border-radius: 12px; border: 1px dashed var(--border);">📭 ${emptyMsg}</div>`;
                }
                if (tbody) {
                    tbody.innerHTML = `<tr><td colspan="4" style="text-align: center; padding: 36px 20px; color: var(--text-muted);">📭 ${emptyMsg}</td></tr>`;
                }
                return;
            }

            // 1. Render Modern Symmetrical Cards Grid
            if (gridContainer) {
                gridContainer.innerHTML = items.map(d => {
                    const code = (d.document_type_code || '').toUpperCase();
                    let cardCategoryCls = 'card-legal';
                    let tagCls = 'type-tag legal';
                    let icon = '📄';

                    if (code.includes('DILIGENCE') || code.includes('TAQEEM') || code.includes('BASELINE') || code.includes('SOIL') || code.includes('DEFECT') || code.includes('COMPARATIVE')) {
                        cardCategoryCls = 'card-tech';
                        tagCls = 'type-tag tech';
                        icon = '🔍';
                    } else if (code.includes('OFFER') || code.includes('COUNTER')) {
                        cardCategoryCls = 'card-offer';
                        tagCls = 'type-tag offer';
                        icon = '💼';
                    } else if (code.includes('INVOICE') || code.includes('RECEIPT') || code.includes('TAX') || code.includes('COMMISSION')) {
                        cardCategoryCls = 'card-fin';
                        tagCls = 'type-tag fin';
                        icon = '💰';
                    } else if (code.includes('ID') || code.includes('PASSPORT')) {
                        cardCategoryCls = 'card-id';
                        tagCls = 'type-tag id';
                        icon = '🪪';
                    } else if (code.includes('DEED')) {
                        icon = '🏛️';
                    } else if (code.includes('CONTRACT') || code.includes('LEASE')) {
                        icon = '📑';
                    }

                    let statusBadge = `<span class="badge badge-active">${currentLang === 'ar' ? 'ساري ومعتمد' : d.status}</span>`;
                    if (d.status === 'ARCHIVED') statusBadge = `<span class="badge badge-archived">${currentLang === 'ar' ? 'مؤرشف' : 'Archived'}</span>`;
                    else if (d.is_expired) statusBadge = `<span class="badge badge-expired">${currentLang === 'ar' ? 'منتهي' : 'Expired'}</span>`;
                    else if (d.is_expiring_soon) statusBadge = `<span class="badge badge-expiring">${currentLang === 'ar' ? 'ينتهي قريباً' : 'Expiring Soon'}</span>`;

                    let chipsHtml = [];
                    if (d.customer_name) chipsHtml.push(`<span class="doc-chip" title="${currentLang === 'ar' ? 'العميل: ' : 'Customer: '}${d.customer_name}">👤 ${d.customer_name}</span>`);
                    if (d.unit_number) chipsHtml.push(`<span class="doc-chip" title="${currentLang === 'ar' ? 'الوحدة: ' : 'Unit: '}${d.unit_number}">🏠 وحدة ${d.unit_number}</span>`);
                    if (d.lead_id) chipsHtml.push(`<span class="doc-chip" title="${currentLang === 'ar' ? 'الطلب: ' : 'Lead: '}#${d.lead_id}">📋 #${d.lead_id}</span>`);
                    if (d.contract_number) chipsHtml.push(`<span class="doc-chip" title="${currentLang === 'ar' ? 'العقد: ' : 'Contract: '}${d.contract_number}">📄 عقد ${d.contract_number}</span>`);
                    if (chipsHtml.length === 0) chipsHtml.push(`<span class="doc-chip">📁 ${currentLang === 'ar' ? 'ملف عام' : 'General'}</span>`);

                    return `
                        <div class="doc-card ${cardCategoryCls}">
                            <div>
                                <div class="doc-card-header">
                                    <span class="${tagCls}" title="${d.document_type_name || code}">${d.document_type_name || code}</span>
                                    <div class="doc-card-badges">
                                        ${statusBadge}
                                        <span class="id-badge">${d.document_id}</span>
                                    </div>
                                </div>
                                <div class="doc-card-body">
                                    <div class="doc-card-title" title="${d.file_name}">${icon} ${d.file_name}</div>
                                    ${d.notes ? `<div class="doc-card-notes" title="${d.notes}">${d.notes}</div>` : '<div class="doc-card-notes-placeholder"></div>'}
                                    <div class="doc-chips-wrap">
                                        ${chipsHtml.join('')}
                                    </div>
                                </div>
                            </div>
                            <div class="doc-card-footer">
                                <div class="doc-dates-row">
                                    <div class="doc-date-item"><span class="date-lbl">${currentLang === 'ar' ? 'الإصدار:' : 'Issued:'}</span> <strong>${d.issued_at || '--'}</strong></div>
                                    <div class="doc-date-item"><span class="date-lbl">${currentLang === 'ar' ? 'الصلاحية:' : 'Expiry:'}</span> <strong style="${d.is_expired ? 'color:var(--danger);' : ''}">${d.expires_at || (currentLang === 'ar' ? 'دائم' : 'Never')}</strong></div>
                                </div>
                                <div class="doc-card-actions">
                                    <button type="button" class="btn-preview-main" onclick="openDocumentPreview('${d.document_id}', '${d.file_name.replace(/'/g, "\\\\'")}')" title="${currentLang === 'ar' ? 'معاينة المستند' : 'Preview'}">
                                        👁️ ${currentLang === 'ar' ? 'معاينة' : 'Preview'}
                                    </button>
                                    <button type="button" class="btn-icon-action" onclick="printDocument('${d.document_id}')" title="${currentLang === 'ar' ? 'طباعة' : 'Print'}">🖨️</button>
                                    <button type="button" class="btn-icon-action" onclick="downloadDocument('${d.document_id}')" title="${currentLang === 'ar' ? 'تنزيل' : 'Download'}">⬇</button>
                                    <button type="button" class="btn-icon-action" onclick="viewAuditLog('${d.document_id}', '${d.file_name.replace(/'/g, "\\\\'")}')" title="${currentLang === 'ar' ? 'سجل الأمان' : 'Audit'}">🛡️</button>
                                    ${roleInfo.canEdit ? `<button type="button" class="btn-icon-action edit" onclick="openEditDocModal('${d.document_id}')" title="${currentLang === 'ar' ? 'تعديل بيانات المستند' : 'Edit'}">✏️</button>` : ''}
                                    ${d.status === 'ACTIVE' ? `<button type="button" class="btn-icon-action archive" onclick="archiveDoc('${d.document_id}')" title="${currentLang === 'ar' ? 'أرشفة' : 'Archive'}">📦</button>` : ''}
                                    ${roleInfo.canDelete ? `<button type="button" class="btn-icon-action danger" onclick="deleteDoc('${d.document_id}', '${d.file_name.replace(/'/g, "\\\\'")}')" title="${currentLang === 'ar' ? 'حذف نهائي (المدير العام فقط)' : 'Delete'}">🗑️</button>` : ''}
                                </div>
                            </div>
                        </div>
                    `;
                }).join('');
            }

            // 2. Render Modern Symmetrical Dense Table with Zero-Wrap Actions Ribbon
            if (tbody) {
                tbody.innerHTML = items.map(d => {
                    const code = (d.document_type_code || '').toUpperCase();
                    let tagCls = 'type-tag';
                    let icon = '📄';

                    if (code.includes('DILIGENCE') || code.includes('TAQEEM') || code.includes('BASELINE') || code.includes('SOIL') || code.includes('DEFECT') || code.includes('COMPARATIVE')) {
                        tagCls += ' tech'; icon = '🔍';
                    } else if (code.includes('OFFER') || code.includes('COUNTER')) {
                        tagCls += ' offer'; icon = '💼';
                    } else if (code.includes('INVOICE') || code.includes('RECEIPT') || code.includes('TAX') || code.includes('COMMISSION')) {
                        tagCls += ' fin'; icon = '💰';
                    } else if (code.includes('ID') || code.includes('PASSPORT')) {
                        tagCls += ' id'; icon = '🪪';
                    } else {
                        tagCls += ' legal';
                    }

                    let statusBadge = `<span class="badge badge-active">${currentLang === 'ar' ? 'ساري ومعتمد' : d.status}</span>`;
                    if (d.status === 'ARCHIVED') statusBadge = `<span class="badge badge-archived">${currentLang === 'ar' ? 'مؤرشف' : 'Archived'}</span>`;
                    else if (d.is_expired) statusBadge = `<span class="badge badge-expired">${currentLang === 'ar' ? 'منتهي' : 'Expired'}</span>`;
                    else if (d.is_expiring_soon) statusBadge = `<span class="badge badge-expiring">${currentLang === 'ar' ? 'ينتهي قريباً' : 'Expiring Soon'}</span>`;

                    let linkedChips = [];
                    if (d.customer_name) linkedChips.push(`<span class="doc-chip" title="${currentLang === 'ar' ? 'العميل: ' : 'Customer: '}${d.customer_name}">👤 ${d.customer_name}</span>`);
                    if (d.unit_number) linkedChips.push(`<span class="doc-chip" title="${currentLang === 'ar' ? 'الوحدة: ' : 'Unit: '}${d.unit_number}">🏠 وحدة ${d.unit_number}</span>`);
                    if (d.lead_id) linkedChips.push(`<span class="doc-chip" title="${currentLang === 'ar' ? 'الطلب: ' : 'Lead: '}#${d.lead_id}">📋 #${d.lead_id}</span>`);
                    if (d.contract_number) linkedChips.push(`<span class="doc-chip" title="${currentLang === 'ar' ? 'العقد: ' : 'Contract: '}${d.contract_number}">📄 عقد ${d.contract_number}</span>`);
                    let linkedHtml = linkedChips.join('') || `<span class="doc-chip">📁 ${currentLang === 'ar' ? 'عام' : 'General'}</span>`;

                    return `
                        <tr class="table-doc-row">
                            <td class="col-doc-info">
                                <div class="table-cell-row-1">
                                    <span class="id-badge">${d.document_id}</span>
                                    <span class="${tagCls}" title="${d.document_type_name || code}">${d.document_type_name || code}</span>
                                </div>
                                <div class="table-doc-filename" title="${d.file_name}">
                                    ${icon} ${d.file_name}
                                </div>
                                ${d.notes ? `<div class="table-doc-notes" title="${d.notes}">${d.notes}</div>` : ''}
                            </td>
                            <td class="col-linked-entity">
                                <div class="table-chips-container">
                                    ${linkedHtml}
                                </div>
                            </td>
                            <td class="col-dates-status">
                                <div class="table-dates-line">
                                    <span class="date-lbl">${currentLang === 'ar' ? 'إصدار:' : 'Issued:'}</span> <strong class="date-val">${d.issued_at || '--'}</strong>
                                    <span class="date-sep">&bull;</span>
                                    <span class="date-lbl">${currentLang === 'ar' ? 'صلاحية:' : 'Expiry:'}</span> <strong class="date-val" style="${d.is_expired ? 'color:var(--danger);' : ''}">${d.expires_at || (currentLang === 'ar' ? 'دائم' : 'Never')}</strong>
                                </div>
                                <div class="table-status-line">
                                    ${statusBadge}
                                </div>
                            </td>
                            <td class="col-quick-actions">
                                <div class="table-actions-ribbon">
                                    <button type="button" class="btn-table-preview" onclick="openDocumentPreview('${d.document_id}', '${d.file_name.replace(/'/g, "\\\\'")}')" title="${currentLang === 'ar' ? 'معاينة المستند' : 'Preview'}">
                                        👁️ ${currentLang === 'ar' ? 'معاينة' : 'Preview'}
                                    </button>
                                    <button type="button" class="btn-table-icon" onclick="printDocument('${d.document_id}')" title="${currentLang === 'ar' ? 'طباعة المستند' : 'Print'}">🖨️</button>
                                    <button type="button" class="btn-table-icon" onclick="downloadDocument('${d.document_id}')" title="${currentLang === 'ar' ? 'تحميل / فتح الملف الأصلي' : 'Download'}">⬇</button>
                                    <button type="button" class="btn-table-icon" onclick="viewAuditLog('${d.document_id}', '${d.file_name.replace(/'/g, "\\\\'")}')" title="${currentLang === 'ar' ? 'سجل الأمان والوصول' : 'Audit'}">🛡️</button>
                                    ${roleInfo.canEdit ? `<button type="button" class="btn-table-icon edit" onclick="openEditDocModal('${d.document_id}')" title="${currentLang === 'ar' ? 'تعديل بيانات المستند' : 'Edit'}">✏️</button>` : ''}
                                    ${d.status === 'ACTIVE' ? `<button type="button" class="btn-table-icon archive" onclick="archiveDoc('${d.document_id}')" title="${currentLang === 'ar' ? 'أرشفة' : 'Archive'}">📦</button>` : ''}
                                    ${roleInfo.canDelete ? `<button type="button" class="btn-table-icon danger" onclick="deleteDoc('${d.document_id}', '${d.file_name.replace(/'/g, "\\\\'")}')" title="${currentLang === 'ar' ? 'حذف نهائي (المدير العام فقط)' : 'Delete'}">🗑️</button>` : ''}
                                </div>
                            </td>
                        </tr>
                    `;
                }).join('');
            }

            switchDocView(currentViewMode);
        }"""

content = re.sub(old_render_docs_pattern, new_render_docs, content, flags=re.DOTALL)

# 5. Update loadCompanyLicenses in JS
old_company_lic_pattern = r'async function loadCompanyLicenses\(\)\s*\{.*?container\.innerHTML\s*=\s*`<div style="grid-column: 1/-1; color: #b91c1c; text-align: center; padding: 15px;">.*?\}\s*\}'
new_company_lic = """async function loadCompanyLicenses() {
            const container = document.getElementById('company-licenses-grid');
            if (!container) return;

            try {
                const res = await fetch(`${API_BASE}/api/v1/documents/company-licenses`);
                if (!res.ok) throw new Error('Failed to fetch company licenses');
                const json = await res.json();
                const payload = json.data;
                const licenses = payload.licenses || [];

                if (licenses.length === 0) {
                    container.innerHTML = '<div style="grid-column: 1/-1; text-align: center; color: var(--text-muted); padding: 24px;">لا توجد تراخيص رسمية مسجلة حالياً.</div>';
                    return;
                }

                container.innerHTML = licenses.map(lic => {
                    const meta = lic.metadata || {};
                    let icon = '🏛️';
                    let codeBadge = '';
                    let authority = meta.issuer || meta.municipality || 'جهة رسمية معتمدة';
                    let numLabel = 'رقم الترخيص:';
                    let numberVal = meta.license_number || meta.cr_number || meta.certificate_number || '--';
                    let iconBg = 'background: #eff6ff; color: #1e40af; border: 1px solid #bfdbfe;';

                    if (lic.document_type_code === 'FAL_LICENSE') {
                        icon = '📜';
                        codeBadge = 'فال للوساطة والتسويق';
                        numLabel = 'ترخيص فال:';
                        iconBg = 'background: #ecfdf5; color: #047857; border: 1px solid #a7f3d0;';
                    } else if (lic.document_type_code === 'MUNICIPAL_LICENSE') {
                        icon = '🏬';
                        codeBadge = 'بلدي - رخصة نشاط';
                        numLabel = 'رقم الرخصة:';
                        authority = `${meta.municipality || 'أمانة العاصمة'} - ${meta.sub_municipality || 'العتيبية'}`;
                        iconBg = 'background: #f0fdfa; color: #0f766e; border: 1px solid #99f6e4;';
                    } else if (lic.document_type_code === 'CIVIL_DEFENSE_LICENSE') {
                        icon = '🧯';
                        codeBadge = 'سلامة - الدفاع المدني';
                        numLabel = 'شهادة سلامة:';
                        iconBg = 'background: #fff7ed; color: #c2410c; border: 1px solid #fed7aa;';
                    } else if (lic.document_type_code === 'COMMERCIAL_REGISTER') {
                        icon = '📑';
                        codeBadge = 'سجل تجاري موحد';
                        numLabel = 'الرقم الموحد:';
                        iconBg = 'background: #faf5ff; color: #7e22ce; border: 1px solid #e9d5ff;';
                    } else if (lic.document_type_code === 'COMMERCIAL_ACTIVITIES') {
                        icon = '🏢';
                        codeBadge = 'الأنشطة المعتمدة';
                        numLabel = 'عدد الأنشطة:';
                        numberVal = `${(meta.activities || []).length} أنشطة مرخصة`;
                        iconBg = 'background: #eff6ff; color: #1d4ed8; border: 1px solid #bfdbfe;';
                    }

                    // Remaining days & status badge (single line)
                    let statusPill = '';
                    if (lic.days_remaining !== null && lic.days_remaining !== undefined) {
                        if (lic.days_remaining > 60) {
                            statusPill = `<span class="badge badge-active" title="ساري ومتبقي ${lic.days_remaining} يوماً">✅ ساري (${lic.days_remaining} يوم)</span>`;
                        } else if (lic.days_remaining >= 0) {
                            statusPill = `<span class="badge badge-expiring" title="ينتهي قريباً خلال ${lic.days_remaining} يوماً">⚠️ ينتهي قريباً (${lic.days_remaining} ي)</span>`;
                        } else {
                            statusPill = `<span class="badge badge-expired" title="منتهي الصلاحية">❌ منتهي</span>`;
                        }
                    } else {
                        statusPill = `<span class="badge badge-active" title="ساري المفعول دائم">✅ نشط ودائم</span>`;
                    }

                    // Expiry display
                    let expText = lic.expires_at || 'دائم';
                    if (meta.expiry_hijri || meta.expiry_date_hijri) {
                        expText = `${lic.expires_at || ''} (${meta.expiry_hijri || meta.expiry_date_hijri} هـ)`;
                    }

                    return `
                        <div class="company-license-card">
                            <!-- Card Header (Zone 1) -->
                            <div class="company-card-header">
                                <div class="company-card-title-group">
                                    <div class="company-icon-box" style="${iconBg}">${icon}</div>
                                    <div class="company-card-titles">
                                        <div class="company-lic-main-title" title="${lic.document_type_name}">${lic.document_type_name}</div>
                                        <div class="company-lic-sub-title" title="${authority}">${authority}</div>
                                    </div>
                                </div>
                                <span class="company-lic-badge" title="${codeBadge}">${codeBadge}</span>
                            </div>

                            <!-- Card Middle Matrix (Zone 2) -->
                            <div class="company-card-matrix">
                                <div class="company-matrix-row">
                                    <span class="matrix-label">${numLabel}</span>
                                    <span class="matrix-value-mono" title="${numberVal}">${numberVal}</span>
                                </div>
                                <div class="company-matrix-row">
                                    <span class="matrix-label">الصلاحية:</span>
                                    <span class="matrix-value-date" title="${expText}">${expText}</span>
                                </div>
                            </div>

                            <!-- Card Footer Actions (Zone 3) -->
                            <div class="company-card-footer">
                                <div>${statusPill}</div>
                                <div class="company-actions-group">
                                    <button type="button" class="btn-company-preview" onclick="openDocumentPreview('${lic.document_id}', '${(lic.file_name || '').replace(/'/g, "\\\\'")}')" title="معاينة المستند الرسمي الرقمي">
                                        👁️ معاينة
                                    </button>
                                    <a href="${lic.storage_uri}" target="_blank" class="btn-company-origin" title="فتح ملف الوثيقة الأصلية المعتمدة">
                                        📄 الأصل
                                    </a>
                                </div>
                            </div>
                        </div>
                    `;
                }).join('');
            } catch (err) {
                console.error('Failed to load company licenses', err);
                container.innerHTML = `<div style="grid-column: 1/-1; color: var(--danger); text-align: center; padding: 20px;">تعذر استدعاء التراخيص الرسمية: ${err.message}</div>`;
            }
        }"""

content = re.sub(old_company_lic_pattern, new_company_lic, content, flags=re.DOTALL)

with open(DOCS_PATH, "w", encoding="utf-8") as f:
    f.write(content)

print("Successfully modernized src/ui/documents.html!")
