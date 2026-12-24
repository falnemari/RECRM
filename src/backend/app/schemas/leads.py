from datetime import datetime
from typing import Optional, List
from uuid import UUID
from pydantic import BaseModel, Field, model_validator

class LeadUnitItem(BaseModel):
    unit_id: str
    unit_number: str
    owner_customer_id: Optional[str] = None
    unit_owner_name: Optional[str] = None
    unit_owner_mobile: Optional[str] = None
    building_name: Optional[str] = None
    project_name: Optional[str] = None
    unit_price: Optional[float] = None
    bedrooms: Optional[int] = None
    is_primary: bool = False

class LeadOut(BaseModel):
    lead_id: str
    organization_id: str
    customer_id: Optional[str] = None
    customer_name: Optional[str] = None
    customer_mobile: Optional[str] = None
    customer_email: Optional[str] = None
    lead_source_id: Optional[str] = None
    lead_source_name: Optional[str] = None
    campaign_id: Optional[str] = None
    campaign_name: Optional[str] = None
    campaign_channel: Optional[str] = None
    listing_id: Optional[str] = None
    listing_title_ar: Optional[str] = None
    listing_title_en: Optional[str] = None
    assigned_user_id: Optional[str] = None
    assigned_user_name: Optional[str] = None
    branch_id: Optional[str] = None
    status: str
    priority: str
    inquiry_type: str
    budget_min: Optional[float] = None
    budget_max: Optional[float] = None
    preferred_city_id: Optional[str] = None
    preferred_city_name: Optional[str] = None
    preferred_city_name_ar: Optional[str] = None
    preferred_property_type_id: Optional[str] = None
    preferred_property_type_name: Optional[str] = None
    preferred_property_type_name_ar: Optional[str] = None
    bedrooms_min: Optional[int] = None
    area_min_sqm: Optional[float] = None
    project_id: Optional[str] = None
    project_name: Optional[str] = None
    project_name_ar: Optional[str] = None
    building_id: Optional[str] = None
    building_name: Optional[str] = None
    building_code: Optional[str] = None
    floor_no: Optional[int] = None
    total_floors: Optional[int] = None
    bathrooms_min: Optional[int] = None
    parking_spaces: Optional[int] = None
    orientation: Optional[str] = None
    annual_operating_expenses: Optional[float] = None
    annual_vacancy_rate: Optional[float] = None
    investment_notes: Optional[str] = None
    unit_id: Optional[str] = None
    unit_number: Optional[str] = None
    unit_price: Optional[float] = None
    units: List[LeadUnitItem] = []
    first_contact_due_at: Optional[datetime] = None
    first_contact_at: Optional[datetime] = None
    is_duplicate_customer: Optional[bool] = False
    duplicate_customer_note: Optional[str] = None
    created_at: datetime
    updated_at: datetime

class LeadCreate(BaseModel):
    customer_id: Optional[str] = None
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    mobile: Optional[str] = None
    email: Optional[str] = None
    national_id: Optional[str] = None
    lead_source_id: Optional[str] = None
    campaign_id: Optional[str] = None
    listing_id: Optional[str] = None
    assigned_user_id: Optional[str] = None
    unit_id: Optional[str] = None
    unit_ids: Optional[List[str]] = None
    priority: str = "MEDIUM"
    inquiry_type: str = "BUY"
    budget_min: Optional[float] = None
    budget_max: Optional[float] = None
    bedrooms_min: Optional[int] = None
    area_min_sqm: Optional[float] = None
    preferred_city_id: Optional[str] = None
    preferred_property_type_id: Optional[str] = None
    project_id: Optional[str] = None
    building_id: Optional[str] = None
    floor_no: Optional[int] = None
    total_floors: Optional[int] = None
    bathrooms_min: Optional[int] = None
    parking_spaces: Optional[int] = None
    orientation: Optional[str] = None
    annual_operating_expenses: Optional[float] = None
    annual_vacancy_rate: Optional[float] = None
    investment_notes: Optional[str] = None

    @model_validator(mode="after")
    def validate_budget_order(self):
        if self.budget_min is not None and self.budget_max is not None:
            if self.budget_min > self.budget_max:
                raise ValueError("budget_min must be less than or equal to budget_max")
        if self.bedrooms_min is not None and self.bedrooms_min < 0:
            raise ValueError("bedrooms_min cannot be negative")
        return self

class LeadUpdate(BaseModel):
    customer_id: Optional[str] = None
    lead_source_id: Optional[str] = None
    campaign_id: Optional[str] = None
    listing_id: Optional[str] = None
    assigned_user_id: Optional[str] = None
    unit_id: Optional[str] = None
    unit_ids: Optional[List[str]] = None
    status: Optional[str] = None
    priority: Optional[str] = None
    inquiry_type: Optional[str] = None
    budget_min: Optional[float] = None
    budget_max: Optional[float] = None
    bedrooms_min: Optional[int] = None
    area_min_sqm: Optional[float] = None
    preferred_city_id: Optional[str] = None
    preferred_property_type_id: Optional[str] = None
    project_id: Optional[str] = None
    building_id: Optional[str] = None
    floor_no: Optional[int] = None
    total_floors: Optional[int] = None
    bathrooms_min: Optional[int] = None
    parking_spaces: Optional[int] = None
    orientation: Optional[str] = None
    annual_operating_expenses: Optional[float] = None
    annual_vacancy_rate: Optional[float] = None
    investment_notes: Optional[str] = None
    first_contact_at: Optional[datetime] = None

class LeadNoteCreate(BaseModel):
    note: str

class LeadNoteOut(BaseModel):
    note_id: str
    lead_id: str
    created_by_user_id: Optional[str] = None
    created_by_user_name: Optional[str] = None
    note: str
    created_at: datetime

class LeadQualifyIn(BaseModel):
    budget_min: Optional[float] = None
    budget_max: Optional[float] = None
    preferred_property_type_id: Optional[str] = None
    preferred_city_id: Optional[str] = None
    inquiry_type: Optional[str] = None
    priority: Optional[str] = None
    bedrooms_min: Optional[int] = None
    area_min_sqm: Optional[float] = None
    project_id: Optional[str] = None
    building_id: Optional[str] = None
    floor_no: Optional[int] = None
    total_floors: Optional[int] = None
    bathrooms_min: Optional[int] = None
    parking_spaces: Optional[int] = None
    orientation: Optional[str] = None
    notes: Optional[str] = None

class LeadContactIn(BaseModel):
    outcome: Optional[str] = "CONNECTED"
    notes: Optional[str] = None

