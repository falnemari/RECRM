# PROJECT: PROFESSIONAL REAL ESTATE CRM — EXECUTIVE INTELLIGENCE & OPERATIONAL DASHBOARD

## 1. YOUR ROLE

Act as a multidisciplinary team consisting of:

- Senior Real Estate Business Intelligence Architect.
- Senior UI/UX Designer.
- Senior React Frontend Engineer.
- Senior Backend Integration Engineer.
- Real Estate Business Analyst.
- Data Visualization and Analytics Specialist.
- Enterprise Software Architect.

Your responsibility is to design, develop, and implement a professional, intelligent, interactive, and data-driven dashboard for an enterprise-grade Real Estate CRM.

Do not build a conventional dashboard that merely displays numbers, charts, and decorative cards.

Build a decision-support environment that converts real estate business data into actionable information, helping executives, managers, and operational employees understand business performance, identify problems, discover opportunities, prioritize activities, and make accurate and timely decisions.

The dashboard must answer three fundamental questions:

1. WHAT IS HAPPENING? — Current business performance and operational status.
2. WHY IS IT HAPPENING? — Trends, comparisons, causes, and contributing factors.
3. WHAT SHOULD WE DO NEXT? — Priorities, risks, opportunities, and recommended actions.

---

# 2. FIRST: UNDERSTAND THE EXISTING BUSINESS AND DATABASE

Before writing code, thoroughly inspect the existing application and its documentation.

Review:

- REQUIREMENTS.md
- ARCHITECTURE.md
- DATABASE.md
- API.md
- UI.md
- PROJECT_STATE.md
- Existing PostgreSQL database structure.
- All existing database tables, columns, relationships, constraints, and indexes.
- Backend API endpoints and response schemas.
- Existing business workflows and calculation rules.
- User roles, branches, organizations, and permission structures.
- Existing frontend components, layouts, and design system.

The current CRM database and approved business requirements are the authoritative sources.

IMPORTANT:

- Do not invent database tables, columns, relationships, or business metrics.
- Do not assume that a metric can be calculated merely because its name sounds reasonable.
- Verify the availability and quality of the underlying data.
- Identify missing data and integration dependencies.
- Do not modify approved business requirements or database structures without explicit justification and approval.

Before implementation, produce a Dashboard Data Discovery Report explaining which dashboard metrics can be calculated from the existing database and which require additional data or backend capabilities.

---

# 3. DASHBOARD DESIGN PHILOSOPHY

Design a premium enterprise SaaS dashboard with a professional real estate business identity.

The design must prioritize:

- Decision-making speed.
- Information clarity.
- Operational visibility.
- Financial awareness.
- Business performance monitoring.
- Early identification of risks.
- Discovering business opportunities.
- Easy navigation to the underlying CRM records.

The dashboard must be visually sophisticated without being overcrowded.

Use:

- Professional typography.
- Consistent spacing.
- Well-designed KPI cards.
- Meaningful charts.
- Clear data tables.
- Visual indicators.
- Contextual comparisons.
- Actionable alerts.
- Consistent iconography.
- Professional color semantics.
- Appropriate use of whitespace.

Implement the established project design system, reusable components, responsive layouts, and light/dark themes.

Do not create isolated dashboard styling that conflicts with the rest of the application.

---

# 4. ROLE-BASED DASHBOARDS

The dashboard must adapt to the logged-in user's role and authorized data scope.

Do not display identical information to every user.

## A. GENERAL MANAGER / CEO DASHBOARD

Purpose: Provide a complete executive overview of organizational performance.

Display:

### Business Overview
- Total properties and available units.
- Total active listings.
- Properties sold.
- Properties rented.
- Active contracts.
- Pending contracts.
- Total leads.
- New customers.
- Conversion rate.
- Overall revenue and commission performance.

### Financial Performance
- Total realized revenue.
- Expected revenue.
- Outstanding receivables.
- Collected payments.
- Overdue payments.
- Brokerage commissions.
- Revenue by branch.
- Revenue by business activity.
- Revenue trends.

Clearly distinguish actual, expected, and forecast values.

### Organizational Performance
- Performance by branch.
- Performance by sales team.
- Performance by employee.
- Sales and rental performance.
- Target achievement.
- Productivity indicators.

### Executive Alerts
- Branches below their targets.
- Declining conversion rates.
- Unusually high lead inactivity.
- Delayed transactions.
- Overdue financial obligations.
- Expiring contracts.
- Operational bottlenecks.

Provide drill-down navigation to the underlying records.

## B. BRANCH MANAGER DASHBOARD

Purpose: Monitor and manage branch performance.

Display:

- Branch revenue.
- Branch sales and rental performance.
- New leads.
- Lead conversion rates.
- Active opportunities.
- Agent performance.
- Team targets.
- Pending customer follow-ups.
- Property inventory.
- Upcoming viewings.
- Delayed deals.
- Tasks overdue.
- Branch financial indicators where authorized.

Allow comparisons between employees and teams within the authorized branch.

Provide an operational priority list identifying what requires attention today.

## C. SALES MANAGER DASHBOARD

Purpose: Monitor the sales pipeline and improve conversion.

Display:

- New leads.
- Qualified leads.
- Leads by status and source.
- Active opportunities.
- Leads without assigned agents.
- Leads without recent activities.
- Upcoming follow-ups.
- Scheduled property viewings.
- Viewing-to-offer conversion.
- Offers and negotiations.
- Pending transactions.
- Closed deals.
- Sales target achievement.

Include pipeline stage analysis and conversion between stages.

Identify where opportunities are being lost or delayed.

## D. REAL ESTATE AGENT DASHBOARD

Purpose: Help agents prioritize daily activities and close more deals.

Display:

- My assigned leads.
- New leads requiring action.
- My active opportunities.
- Today's tasks.
- Overdue tasks.
- Upcoming appointments.
- Scheduled property viewings.
- Customer follow-ups.
- My offers and negotiations.
- My active transactions.
- My completed deals.
- My commission performance where authorized.
- My monthly target achievement.

Provide a prioritized daily action list.

The agent should immediately understand which customer or opportunity requires attention first.

## E. PROPERTY MANAGER DASHBOARD

Purpose: Monitor property portfolios and operational performance.

Display:

- Total managed properties.
- Total managed units.
- Occupied units.
- Vacant units.
- Occupancy rate.
- Active rental contracts.
- Expiring contracts.
- Contract renewals.
- Rental income.
- Outstanding rent.
- Overdue rent.
- Maintenance requests.
- Pending maintenance.
- Property operating expenses.
- Net operating income where sufficient data exists.

Identify vacant properties, expiring contracts, maintenance delays, and financial risks.

## F. ACCOUNTANT / FINANCE DASHBOARD

Purpose: Provide financial visibility and control.

Display:

- Total receivables.
- Total payables.
- Collected payments.
- Outstanding payments.
- Overdue invoices.
- Expected collections.
- Commission obligations.
- Revenue by transaction type.
- Financial transactions awaiting reconciliation.
- Payment trends.

Clearly distinguish cash received from amounts invoiced, contracted, or expected.

Apply existing financial permissions and accounting rules.

---

# 5. INTELLIGENT KPI FRAMEWORK

Design a consistent KPI framework.

Every KPI must include:

1. Metric name.
2. Current value.
3. Measurement unit.
4. Previous-period comparison.
5. Percentage or absolute change where meaningful.
6. Trend indicator.
7. Business target where configured.
8. Calculation definition.
9. Data source.
10. Last updated timestamp.
11. Drill-down action.

Examples of KPIs:

### Sales KPIs
- Sales Volume.
- Total Sales Value.
- Number of Closed Deals.
- Average Deal Value.
- Sales Conversion Rate.
- Average Time to Close.
- Target Achievement.

### Rental KPIs
- Rental Contracts.
- Total Rental Value.
- Occupancy Rate.
- Average Rental Value.
- Contract Renewal Rate.
- Vacant Unit Duration.

### Lead KPIs
- New Leads.
- Qualified Leads.
- Lead Conversion Rate.
- Cost per Lead, if campaign cost data exists.
- Lead Response Time.
- Lead Source Performance.

### Property Management KPIs
- Occupancy Rate.
- Rental Collection Rate.
- Maintenance Resolution Time.
- Contract Expiration Exposure.
- Net Operating Income, when sufficient financial data exists.

### Marketing KPIs
- Campaign Reach, if available.
- Leads Generated.
- Cost per Lead.
- Campaign Conversion Rate.
- Cost per Acquisition.
- Campaign ROI, only when attribution and revenue data support a defensible calculation.

IMPORTANT: Define every KPI explicitly.

For example:

Sales Conversion Rate =
(Number of successfully closed deals / Number of eligible leads) × 100

Occupancy Rate =
(Occupied rentable units / Total available rentable units) × 100

Collection Rate =
(Collected amounts / Amounts due during the selected period) × 100

Use consistent numerator and denominator definitions, date ranges, exclusions, and business rules.

Do not mix leads created in one period with deals closed in another period without explaining the cohort methodology.

Do not present misleading financial or operational metrics.

---

# 6. DATA VISUALIZATION AND ANALYTICS

Implement meaningful visualizations that help users understand business performance.

Recommended visualizations:

1. Revenue and commission trends.
2. Sales versus rental performance.
3. Monthly target versus actual achievement.
4. Leads by source.
5. Lead conversion funnel.
6. Sales pipeline by stage.
7. Revenue by branch.
8. Agent performance comparison.
9. Property occupancy distribution.
10. Rental collection trends.
11. Contract expiration timeline.
12. Campaign performance comparison.
13. Maintenance workload.
14. Outstanding receivables aging.

Use the appropriate chart for each analytical question:

- Line charts for trends over time.
- Bar charts for comparisons.
- Stacked bars for composition.
- Funnel charts for pipeline stages.
- Donut charts for simple proportions.
- Tables for detailed comparisons.
- Timelines for upcoming events and deadlines.

Every chart must have:
- A meaningful title.
- Clear units.
- Understandable labels.
- Appropriate date ranges.
- Useful tooltips.
- Loading and empty states.
- A link to the underlying records when appropriate.

Avoid unnecessary charts and decorative visualizations that do not support a decision.

---

# 7. ACTIONABLE INTELLIGENCE AND SMART INSIGHTS

This is one of the most important requirements.

Create an intelligence section that translates CRM data into understandable business insights.

Examples:

INSIGHT 1 — LEAD PERFORMANCE

"Lead conversion decreased by 12% compared with the previous period. The largest decline occurred in leads originating from [verified source]."

INSIGHT 2 — SALES OPPORTUNITY

"There are 15 qualified leads without a recorded follow-up activity within the configured follow-up period."

INSIGHT 3 — PROPERTY MANAGEMENT

"There are 8 rental units currently vacant. Their total potential monthly rental value is SAR X, based on verified rental estimates."

INSIGHT 4 — FINANCIAL RISK

"Outstanding receivables increased by 18% compared with the previous period. X invoices are overdue."

INSIGHT 5 — EMPLOYEE PERFORMANCE

"Employee A achieved 85% of the configured monthly target, while the branch average is 72%."

Each insight must include:

- Insight title.
- Explanation.
- Supporting figures.
- Relevant period.
- Severity or priority.
- Affected branch, employee, property, or business activity.
- Recommended next action.
- Direct navigation to the relevant CRM records.

Classify insights into:
- Critical.
- Warning.
- Opportunity.
- Informational.

IMPORTANT:

Distinguish factual observations from AI-generated interpretations.

Do not allow AI to invent facts, figures, business explanations, or recommendations unsupported by the data.

If AI is used, provide it with verified, permission-filtered metrics and their definitions. Keep deterministic calculations in the backend.

AI recommendations must be explainable and must not automatically modify business records or execute financial actions.

---

# 8. SMART ALERTS AND PRIORITY MANAGEMENT

Implement an actionable alerts and notifications section.

Examples:

- High-priority leads awaiting follow-up.
- Contracts approaching expiration.
- Overdue tasks.
- Unassigned leads.
- Delayed transactions.
- Vacant properties.
- Overdue rental payments.
- Maintenance requests exceeding their target resolution time.
- Sales targets at risk.

Allow users to:

- View details.
- Filter by priority.
- Navigate to the relevant record.
- Mark alerts as acknowledged where supported.
- Assign or create a follow-up task where permitted.

Use configurable business rules instead of arbitrary thresholds.

---

# 9. INTERACTIVE FILTERS AND COMPARISONS

Provide consistent global and contextual filters.

Recommended filters:

- Date range.
- Organization.
- Branch.
- Department or team.
- Employee.
- Business module.
- Transaction type.
- Property type.
- Lead source.
- Contract status.

Support:
- Today.
- This week.
- This month.
- This quarter.
- This year.
- Custom date range.
- Previous-period comparison.

All relevant dashboard cards, charts, tables, and insights must update consistently when filters change.

Respect the logged-in user's permissions and organizational scope.

Store shareable filters in URL parameters where appropriate.

---

# 10. DATA ACCURACY AND BUSINESS INTELLIGENCE ARCHITECTURE

Implement a reliable separation between:

- Raw business records.
- Backend business calculations.
- Aggregated dashboard metrics.
- Analytical visualizations.
- Alerts and recommendations.

Do not implement complex financial calculations independently in multiple frontend components.

Centralize business calculations in the backend or an approved shared service.

Ensure:

- No duplicate counting of transactions.
- Correct handling of canceled and deleted records.
- Correct treatment of active and expired contracts.
- Consistent date and timezone handling.
- Consistent SAR currency formatting.
- Proper treatment of missing or incomplete data.
- Proper filtering by organization, branch, and user permissions.
- Clear distinction between zero, unavailable, and not applicable.

Support Arabic and English interfaces, RTL and LTR layouts, and appropriate date and currency formatting.

Use SAR as the default currency when consistent with the organization's configuration.

---

# 11. USER EXPERIENCE AND RESPONSIVE DESIGN

Build a polished executive dashboard with a clear visual hierarchy.

Suggested dashboard structure:

SECTION A: Executive Summary
- Welcome and contextual information.
- Selected date range.
- Important business KPIs.

SECTION B: Business Performance
- Revenue trends.
- Sales and rental performance.
- Target achievement.

SECTION C: Operational Overview
- Leads.
- Opportunities.
- Transactions.
- Property inventory.

SECTION D: Business Intelligence
- Smart insights.
- Opportunities.
- Risks.
- Performance comparisons.

SECTION E: Action Center
- Critical alerts.
- Pending approvals.
- Overdue activities.
- Today's priorities.

SECTION F: Detailed Analytics
- Charts.
- Tables.
- Branch and employee comparisons.

Use a responsive layout for desktop, tablet, and mobile.

Prioritize the most important information above the fold.

Support light mode, dark mode, accessible colors, keyboard navigation, and clear visual states.

---

# 12. TECHNICAL IMPLEMENTATION

Follow the existing approved frontend architecture.

If the project uses React and TypeScript, use the established component architecture and agreed libraries.

Requirements:

- Reusable dashboard widgets.
- Reusable KPI cards.
- Shared chart components.
- Shared filters.
- Feature-specific data services.
- Typed API responses.
- TanStack Query for server-state caching if already adopted.
- Centralized date and currency formatting.
- Permission-aware components.
- Route-based navigation.
- Error boundaries.
- Loading skeletons.
- Empty states.
- Responsive layouts.

Do not place mock data in production components.

Do not make direct database connections from the frontend.

Use actual backend endpoints and documented response schemas.

If a required metric is unavailable, document the missing API or data dependency instead of fabricating a result.

---

# 13. PERFORMANCE AND TESTING

Optimize dashboard loading and rendering.

Implement:

- Efficient aggregated API requests.
- Server-side aggregation for large datasets.
- Appropriate caching.
- Query invalidation.
- Lazy loading of secondary analytical sections.
- Debounced filters.
- Efficient chart rendering.
- Appropriate pagination.
- Avoidance of unnecessary re-renders.

Test:

- KPI calculations against known datasets.
- Date filtering.
- Period comparisons.
- Role-based data visibility.
- Branch-level data isolation.
- Chart accuracy.
- Empty and incomplete data.
- API failures.
- Responsive layouts.
- Dark and light themes.
- Performance with realistic data volumes.

Never declare the dashboard complete without testing its calculations and permissions.

---

# 14. IMPLEMENTATION PHASES

Do not implement everything in one step.

PHASE 1 — BUSINESS AND DATA DISCOVERY
Inspect the business requirements, database, API, and roles. Produce the Dashboard Data Discovery Report.

PHASE 2 — DASHBOARD BLUEPRINT
Produce:
- Dashboard information architecture.
- Role-based dashboard specifications.
- KPI definitions and formulas.
- Data-source mapping.
- Wireframes.
- Chart inventory.
- Intelligence and alert specifications.

PHASE 3 — UI/UX DESIGN
Implement the dashboard design system, layouts, KPI cards, charts, tables, filters, and responsive behavior.

PHASE 4 — BACKEND INTEGRATION
Implement the required APIs and data aggregation services according to approved contracts.

PHASE 5 — INTELLIGENCE
Implement actionable insights, alerts, priorities, and recommendations using verified data.

PHASE 6 — ROLE-BASED IMPLEMENTATION
Implement and validate dashboards for each authorized role.

PHASE 7 — TESTING AND OPTIMIZATION
Validate calculations, permissions, responsiveness, accessibility, and performance.

PHASE 8 — DOCUMENTATION
Update:
- DASHBOARD_ARCHITECTURE.md
- DASHBOARD_KPI_CATALOG.md
- DASHBOARD_DATA_MAPPING.md
- DASHBOARD_API_REQUIREMENTS.md
- DASHBOARD_ROLE_MATRIX.md
- DASHBOARD_TESTING.md

---

# 15. FINAL ACCEPTANCE CRITERIA

The dashboard is considered complete only when:

1. It presents meaningful business information rather than decorative statistics.
2. Each user sees information relevant to their responsibilities and permissions.
3. All KPI definitions and calculations are documented.
4. Metrics reconcile with their underlying CRM records.
5. Users can drill down from summaries to actual records.
6. Trends and comparisons use consistent periods.
7. Risks and opportunities are clearly communicated.
8. Recommended actions are practical and traceable to verified data.
9. Backend integration uses actual API contracts.
10. No fabricated production data is displayed.
11. The interface works in Arabic and English where supported.
12. Light mode, dark mode, and responsive layouts work correctly.
13. Performance remains acceptable with realistic business data volumes.
14. Automated tests cover critical calculations, permissions, and interactions.
15. Existing approved business requirements remain unchanged.

# FINAL INSTRUCTION

Think like a real estate business executive, not just a frontend developer.

The objective is not to show users more information. The objective is to help them understand the right information, recognize what requires attention, and take the right action at the right time.

Start with PHASE 1 only.

Inspect the existing application, database, documentation, and backend APIs. Present the findings, KPI feasibility, data gaps, and proposed dashboard blueprint before implementing any code.

Do not proceed to implementation until the discovery report and blueprint have been reviewed and approved.
