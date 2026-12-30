from datetime import datetime, date
from typing import Optional, List
from uuid import UUID
from pydantic import BaseModel, Field

class OpportunityOut(BaseModel):
    opportunity_id: str
    lead_id: Optional[str] = None
    customer_id: str
    customer_name: Optional[str] = None
    customer_mobile: Optional[str] = None
    assigned_user_id: Optional[str] = None
    assigned_user_name: Optional[str] = None
    stage: str
    expected_value: Optional[float] = None
    expected_close_date: Optional[date] = None
    inquiry_type: Optional[str] = None
    budget_min: Optional[float] = None
    budget_max: Optional[float] = None
    bedrooms_min: Optional[int] = None
    area_min_sqm: Optional[float] = None
    preferred_property_type_id: Optional[str] = None
    preferred_property_type_name: Optional[str] = None
    preferred_property_type_name_ar: Optional[str] = None
    preferred_city_id: Optional[str] = None
    preferred_city_name: Optional[str] = None
    preferred_city_name_ar: Optional[str] = None
    created_at: datetime
    updated_at: datetime

class OpportunityUpdate(BaseModel):
    stage: Optional[str] = None
    expected_value: Optional[float] = None
    expected_close_date: Optional[date] = None
    assigned_user_id: Optional[str] = None

class OpportunityCreateIn(BaseModel):
    customer_id: str
    lead_id: Optional[str] = None
    assigned_user_id: Optional[str] = None
    stage: Optional[str] = "QUALIFIED"
    expected_value: Optional[float] = 0.0
    expected_close_date: Optional[date] = None

class ViewingOut(BaseModel):
    viewing_id: str
    opportunity_id: str
    lead_id: Optional[str] = None
    unit_id: str
    unit_ids: Optional[List[str]] = None
    units_count: Optional[int] = 1
    unit_number: Optional[str] = None
    project_name: Optional[str] = None
    building_name: Optional[str] = None
    customer_id: Optional[str] = None
    customer_name: Optional[str] = None
    agent_user_id: Optional[str] = None
    agent_user_name: Optional[str] = None
    scheduled_start: datetime
    scheduled_end: Optional[datetime] = None
    status: str
    outcome: Optional[str] = None
    notes: Optional[str] = None
    feedback: Optional[str] = None
    owner_customer_id: Optional[str] = None
    unit_owner_name: Optional[str] = None
    unit_owner_mobile: Optional[str] = None
    updated_at: Optional[datetime] = None

class ViewingCreateIn(BaseModel):
    unit_id: Optional[str] = None
    unit_ids: Optional[List[str]] = None
    scheduled_start: datetime
    scheduled_end: Optional[datetime] = None
    opportunity_id: Optional[str] = None
    lead_id: Optional[str] = None
    customer_id: Optional[str] = None
    agent_user_id: Optional[str] = None
    task_id: Optional[str] = None
    notes: Optional[str] = None
    status: Optional[str] = "SCHEDULED"

class ReservationOut(BaseModel):
    reservation_id: str
    opportunity_id: str
    lead_id: Optional[str] = None
    unit_id: str
    unit_ids: Optional[List[str]] = None
    units_count: Optional[int] = 1
    unit_number: Optional[str] = None
    owner_customer_id: Optional[str] = None
    unit_owner_name: Optional[str] = None
    unit_owner_mobile: Optional[str] = None
    reservation_number: str
    reserved_at: datetime
    expires_at: Optional[datetime] = None
    deposit_amount: Optional[float] = None
    status: str
    customer_id: Optional[str] = None
    customer_name: Optional[str] = None
    customer_mobile: Optional[str] = None
    customer_email: Optional[str] = None
    national_id: Optional[str] = None
    project_name: Optional[str] = None
    building_name: Optional[str] = None
    property_type: Optional[str] = None
    bedrooms: Optional[int] = None
    bathrooms: Optional[int] = None
    area_sqm: Optional[float] = None
    floor_no: Optional[int] = None
    asking_price: Optional[float] = None
    agreed_price: Optional[float] = None
    accepted_offer_amount: Optional[float] = None
    offer_id: Optional[str] = None
    unit_status: Optional[str] = None
    assigned_agent_id: Optional[str] = None
    assigned_agent_name: Optional[str] = None
    contract_id: Optional[str] = None
    contract_number: Optional[str] = None
    contract_value: Optional[float] = None
    payment_method: Optional[str] = None
    payment_ref: Optional[str] = None
    receipt_number: Optional[str] = None
    deposit_paid_at: Optional[datetime] = None

class OfferOut(BaseModel):
    offer_id: str
    opportunity_id: str
    unit_id: str
    customer_id: Optional[str] = None
    unit_number: Optional[str] = None
    unit_status: Optional[str] = None
    owner_customer_id: Optional[str] = None
    unit_owner_name: Optional[str] = None
    unit_owner_mobile: Optional[str] = None
    customer_name: Optional[str] = None
    offer_amount: float
    submitted_at: datetime
    valid_until: Optional[datetime] = None
    status: str
    concession_types: Optional[str] = None
    concessions_details: Optional[str] = None
    approval_justification: Optional[str] = None

class OfferCreateIn(BaseModel):
    opportunity_id: str
    unit_id: str
    offer_amount: float
    valid_until: Optional[datetime] = None
    status: str = "SUBMITTED"
    concession_types: Optional[str] = None
    concessions_details: Optional[str] = None
    approval_justification: Optional[str] = None

class OfferUpdateIn(BaseModel):
    offer_amount: Optional[float] = None
    valid_until: Optional[datetime] = None
    status: Optional[str] = None

class OfferDecisionIn(BaseModel):
    decision: str # ACCEPTED, REJECTED, COUNTERED, APPROVED
    counter_amount: Optional[float] = None
    notes: Optional[str] = None

class ReservationCreateIn(BaseModel):
    opportunity_id: str
    unit_id: str
    customer_id: Optional[str] = None
    deposit_amount: Optional[float] = None
    expiry_hours: int = 48
    notes: Optional[str] = None

class ReservationDepositVerifyIn(BaseModel):
    amount_received: float
    payment_method: str = "BANK_TRANSFER"
    payment_reference: Optional[str] = None
    notes: Optional[str] = None

class OpportunityUnitOut(BaseModel):
    opportunity_id: str
    unit_id: str
    unit_ids: Optional[List[str]] = None
    units_count: Optional[int] = 1
    unit_number: Optional[str] = None
    owner_customer_id: Optional[str] = None
    unit_owner_name: Optional[str] = None
    unit_owner_mobile: Optional[str] = None
    is_primary: bool
    offered_price: Optional[float] = None
    asking_price: Optional[float] = None
    rent_price: Optional[float] = None
    bedrooms: Optional[int] = None
    bathrooms: Optional[int] = None
    area_sqm: Optional[float] = None
    floor_no: Optional[int] = None
    floor_label: Optional[str] = None
    status: Optional[str] = None
    property_type_name_ar: Optional[str] = None
    property_type_name_en: Optional[str] = None
    city_id: Optional[str] = None
    city_name_ar: Optional[str] = None
    city_name_en: Optional[str] = None
    listing_purpose: Optional[str] = "ALL"

class OpportunityUnitCreateIn(BaseModel):
    unit_id: str
    is_primary: bool = False
    offered_price: Optional[float] = None

class TaskCancelIn(BaseModel):
    reason: str = Field(..., description="Reason code: PROPERTY_UNAVAILABLE, CLIENT_WITHDREW, NO_RESPONSE, FINANCE, PRICE, OTHER")
    notes: Optional[str] = None
    cancel_opportunity: Optional[bool] = False

class OpportunityCancelIn(BaseModel):
    reason: str = Field(..., description="Mandatory reason code: PROPERTY_UNAVAILABLE, CLIENT_WITHDREW, FINANCE, PRICE, COMPETITOR, TIMING, OTHER")
    notes: Optional[str] = None
    force_skip_settlement: Optional[bool] = False

class RemediationTaskItem(BaseModel):
    task_id: str
    template_id: str
    title: str
    assigned_user_id: Optional[str] = None
    owner_role: Optional[str] = None
    status: str

class OpportunityCancelOut(BaseModel):
    opportunity_id: str
    stage: str
    is_settlement_required: bool
    loss_reason_code: str
    loss_reason_name: Optional[str] = None
    remediation_tasks: List[RemediationTaskItem] = []
    cancelled_tasks_count: int = 0
    message_ar: str
    message_en: str



