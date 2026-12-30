from datetime import datetime, date
from typing import Optional, List, Dict, Any
from uuid import UUID
from pydantic import BaseModel, Field

class ChannelMetric(BaseModel):
    channel: str
    campaigns_count: int
    total_budget: float
    actual_spend: float = 0.0
    total_leads: int
    qualified_leads: int
    agency_net_profit: float = 0.0
    net_agency_roi_pct: float = 0.0

class MarketingSummaryOut(BaseModel):
    total_campaigns: int
    active_campaigns: int
    total_budget: float
    total_actual_spend: float = 0.0
    total_leads_captured: int
    qualified_leads_count: int
    overall_conversion_rate: float
    total_won_deals_value: Optional[float] = 0.0
    overall_roas: Optional[float] = 0.0
    total_agency_revenue: float = 0.0
    total_broker_commissions: float = 0.0
    net_agency_profit: float = 0.0
    net_agency_roi_pct: float = 0.0
    pending_vendor_payables: float = 0.0
    pending_owner_receivables: float = 0.0
    channel_breakdown: List[ChannelMetric]

class CampaignOut(BaseModel):
    campaign_id: str
    organization_id: str
    name: str
    channel: Optional[str] = None
    utm_source: Optional[str] = None
    utm_medium: Optional[str] = None
    utm_campaign: Optional[str] = None
    target_property_id: Optional[str] = None
    target_city_id: Optional[str] = None
    owner_customer_id: Optional[str] = None
    owner_name: Optional[str] = None
    management_contract_id: Optional[str] = None
    management_contract_number: Optional[str] = None
    project_id: Optional[str] = None
    project_name: Optional[str] = None
    building_id: Optional[str] = None
    building_name: Optional[str] = None
    vendor_id: Optional[str] = None
    vendor_name: Optional[str] = None
    funding_source: str = "AGENCY"
    owner_share_percent: float = 0.0
    payment_terms: str = "PREPAID"
    payment_terms_notes: Optional[str] = None
    actual_spend: float = 0.0
    rega_ad_license_number: Optional[str] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    budget: Optional[float] = 0.0
    status: str
    impressions_count: Optional[int] = 0
    clicks_count: Optional[int] = 0
    ctr_pct: float = 0.0
    cpc: Optional[float] = None
    cpql: Optional[float] = None
    leads_count: int = 0
    qualified_leads_count: int = 0
    lost_leads_count: int = 0
    won_deals_count: Optional[int] = 0
    won_deals_value: Optional[float] = 0.0
    listings_count: int = 0
    open_tasks_count: int = 0
    current_task_id: Optional[str] = None
    current_task_title: Optional[str] = None
    agency_brokerage_revenue: float = 0.0
    agency_pmc_revenue: float = 0.0
    owner_ad_revenue: float = 0.0
    total_agency_revenue: float = 0.0
    effective_ad_cost: float = 0.0
    broker_commissions_cost: float = 0.0
    net_agency_profit: float = 0.0
    net_agency_roi_pct: float = 0.0
    roas: Optional[float] = 0.0
    conversion_rate: float = 0.0
    cost_per_lead: Optional[float] = None
    tracking_url: Optional[str] = None

class CampaignCreateIn(BaseModel):
    name: str = Field(..., min_length=2, description="Campaign name")
    channel: Optional[str] = Field("AQAR", description="Marketing channel (AQAR, BAYUT, SAHEM, SNAPCHAT_ADS, TIKTOK_ADS, GOOGLE_SEARCH, META_INSTAGRAM, WHATSAPP_CAMPAIGN)")
    utm_source: Optional[str] = None
    utm_medium: Optional[str] = None
    target_property_id: Optional[str] = None
    target_city_id: Optional[str] = None
    owner_customer_id: Optional[str] = None
    management_contract_id: Optional[str] = None
    project_id: Optional[str] = None
    building_id: Optional[str] = None
    vendor_id: Optional[str] = None
    funding_source: Optional[str] = Field("AGENCY", description="AGENCY, OWNER, or SHARED")
    owner_share_percent: Optional[float] = Field(0.0, ge=0, le=100)
    payment_terms: Optional[str] = Field("PREPAID", description="PREPAID, POSTPAID, or WALLET")
    payment_terms_notes: Optional[str] = None
    actual_spend: Optional[float] = Field(0.0, ge=0)
    rega_ad_license_number: Optional[str] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    budget: Optional[float] = Field(0.0, ge=0)
    status: Optional[str] = Field("ACTIVE", description="Campaign status (ACTIVE, PAUSED, COMPLETED)")
    start_guided_workflow: Optional[bool] = False

class CampaignUpdateIn(BaseModel):
    name: Optional[str] = None
    channel: Optional[str] = None
    utm_source: Optional[str] = None
    utm_medium: Optional[str] = None
    target_property_id: Optional[str] = None
    target_city_id: Optional[str] = None
    owner_customer_id: Optional[str] = None
    management_contract_id: Optional[str] = None
    project_id: Optional[str] = None
    building_id: Optional[str] = None
    vendor_id: Optional[str] = None
    funding_source: Optional[str] = None
    owner_share_percent: Optional[float] = Field(None, ge=0, le=100)
    payment_terms: Optional[str] = None
    payment_terms_notes: Optional[str] = None
    actual_spend: Optional[float] = Field(None, ge=0)
    rega_ad_license_number: Optional[str] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    budget: Optional[float] = Field(None, ge=0)
    status: Optional[str] = None
    impressions_count: Optional[int] = None
    clicks_count: Optional[int] = None

class CampaignBillingGenerateIn(BaseModel):
    force_regenerate: Optional[bool] = False
    notes: Optional[str] = None

class CampaignTrackingUrlGenerateIn(BaseModel):
    base_url: Optional[str] = "https://recrm.sa/landing"
    unit_id: Optional[str] = None
    custom_utm_content: Optional[str] = None

class CampaignTrackingUrlOut(BaseModel):
    campaign_id: str
    channel: str
    full_url: str
    utm_source: str
    utm_medium: str
    utm_campaign: str
    utm_content: Optional[str] = None

class CampaignLeadOut(BaseModel):
    campaign_id: str
    campaign_name: Optional[str] = None
    campaign_channel: Optional[str] = None
    lead_id: str
    captured_at: datetime
    customer_id: Optional[str] = None
    customer_name: Optional[str] = None
    customer_mobile: Optional[str] = None
    customer_email: Optional[str] = None
    lead_status: Optional[str] = None
    lead_priority: Optional[str] = None
    inquiry_type: Optional[str] = None
    assigned_agent_name: Optional[str] = None
    listing_id: Optional[str] = None
    listing_title: Optional[str] = None
    conversion_stage: Optional[str] = None
    opportunity_stage: Optional[str] = None
    deal_value: Optional[float] = None
    contract_number: Optional[str] = None

class CampaignLeadAttachIn(BaseModel):
    lead_id: str
    captured_at: Optional[datetime] = None

class LeadEventOut(BaseModel):
    lead_event_id: str
    lead_id: str
    event_type: str
    event_at: datetime
    metadata_json: Optional[Dict[str, Any]] = None
    customer_name: Optional[str] = None
    customer_mobile: Optional[str] = None
    lead_status: Optional[str] = None
    campaign_id: Optional[str] = None
    campaign_name: Optional[str] = None

class LeadEventCreateIn(BaseModel):
    lead_id: Optional[str] = None
    event_type: str = Field(..., min_length=2, description="Type of event (CONTACTED, STATUS_CHANGED, VIEWED_LISTING, CREATED, NOTE_ADDED)")
    event_at: Optional[datetime] = None
    metadata_json: Optional[Dict[str, Any]] = None

