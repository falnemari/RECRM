from datetime import datetime, date
from typing import Optional, List, Any
from uuid import UUID
from pydantic import BaseModel, Field, field_validator, model_validator

class ProjectOut(BaseModel):
    project_id: str
    organization_id: str
    name_ar: str
    name_en: str
    project_code: Optional[str] = None
    project_type: Optional[str] = "MIXED_USE"
    owner_customer_id: Optional[str] = None
    owner_name: Optional[str] = None
    city_id: Optional[str] = None
    city_name: Optional[str] = None
    city_name_ar: Optional[str] = None
    district_name: Optional[str] = None
    developer_customer_id: Optional[str] = None
    developer_name: Optional[str] = None
    total_land_area_sqm: Optional[float] = None
    total_built_up_area_sqm: Optional[float] = None
    planned_buildings_count: Optional[int] = None
    planned_units_count: Optional[int] = None
    title_deed_number: Optional[str] = None
    wafi_license_number: Optional[str] = None
    building_permit_number: Optional[str] = None
    estimated_budget_sar: Optional[float] = None
    expected_annual_yield_percent: Optional[float] = None
    facilities_amenities: Optional[str] = None
    description_ar: Optional[str] = None
    buildings_count: Optional[int] = 0
    units_count: Optional[int] = 0
    registered_area_sqm: Optional[float] = 0.0
    available_units_count: Optional[int] = 0
    rented_units_count: Optional[int] = 0
    sold_units_count: Optional[int] = 0
    expected_annual_rent_sar: Optional[float] = 0.0
    occupancy_rate: Optional[float] = 0.0
    status: str
    start_date: Optional[date] = None
    completion_date: Optional[date] = None
    end_date: Optional[date] = None

class ProjectCreateIn(BaseModel):
    name_ar: str
    name_en: str
    project_code: Optional[str] = None
    project_type: Optional[str] = "MIXED_USE"
    owner_customer_id: Optional[str] = None
    city_id: Optional[str] = None
    district_name: Optional[str] = None
    status: Optional[str] = "ACTIVE"
    developer_customer_id: Optional[str] = None
    total_land_area_sqm: Optional[float] = None
    total_built_up_area_sqm: Optional[float] = None
    planned_buildings_count: Optional[int] = None
    planned_units_count: Optional[int] = None
    title_deed_number: Optional[str] = None
    wafi_license_number: Optional[str] = None
    building_permit_number: Optional[str] = None
    estimated_budget_sar: Optional[float] = None
    expected_annual_yield_percent: Optional[float] = None
    facilities_amenities: Optional[str] = None
    description_ar: Optional[str] = None
    start_date: Optional[date] = None
    completion_date: Optional[date] = None
    end_date: Optional[date] = None

    @field_validator("start_date", "completion_date", "end_date", mode="before")
    @classmethod
    def parse_optional_date(cls, v: Any) -> Optional[date]:
        if v is None or v == "" or (isinstance(v, str) and not v.strip()):
            return None
        if isinstance(v, str):
            return date.fromisoformat(v.strip()[:10])
        return v

    @field_validator(
        "developer_customer_id", "owner_customer_id", "city_id", "district_name",
        "project_code", "project_type", "title_deed_number", "wafi_license_number",
        "building_permit_number", "facilities_amenities", "description_ar", mode="before"
    )
    @classmethod
    def clean_empty_strings(cls, v: Any) -> Optional[str]:
        if v is None or (isinstance(v, str) and not v.strip()):
            return None
        return v.strip() if isinstance(v, str) else v

    @field_validator("planned_buildings_count", "planned_units_count", mode="before")
    @classmethod
    def parse_proj_int(cls, v: Any) -> Optional[int]:
        if v is None or v == "" or (isinstance(v, str) and not v.strip()):
            return None
        return int(v)

    @field_validator("total_land_area_sqm", "total_built_up_area_sqm", "estimated_budget_sar", "expected_annual_yield_percent", mode="before")
    @classmethod
    def parse_proj_float(cls, v: Any) -> Optional[float]:
        if v is None or v == "" or (isinstance(v, str) and not v.strip()):
            return None
        return float(v)

    @model_validator(mode="after")
    def unify_end_date(self) -> "ProjectCreateIn":
        if self.end_date and not self.completion_date:
            self.completion_date = self.end_date
        elif self.completion_date and not self.end_date:
            self.end_date = self.completion_date
        return self

class BuildingCreateIn(BaseModel):
    project_id: Optional[str] = None
    city_id: Optional[str] = None
    district_name: Optional[str] = None
    owner_customer_id: Optional[str] = None
    developer_customer_id: Optional[str] = None
    building_code: str
    name: Optional[str] = None
    building_type: Optional[str] = "MIXED_USE"
    status: Optional[str] = "ACTIVE"
    floors_count: Optional[int] = None
    basements_count: Optional[int] = None
    has_ground_floor: Optional[bool] = None
    upper_floors_count: Optional[int] = None
    has_annex: Optional[bool] = None
    land_area_sqm: Optional[float] = None
    total_built_area_sqm: Optional[float] = None
    leasable_area_sqm: Optional[float] = None
    planned_units_count: Optional[int] = None
    elevators_count: Optional[int] = None
    parking_spaces_count: Optional[int] = None
    construction_year: Optional[int] = None
    electricity_meters_count: Optional[int] = None
    water_meters_count: Optional[int] = None
    title_deed_number: Optional[str] = None
    building_permit_number: Optional[str] = None
    asking_price_sar: Optional[float] = None
    expected_annual_rent_sar: Optional[float] = None
    annual_operating_expenses_sar: Optional[float] = None
    notes: Optional[str] = None

    @field_validator(
        "floors_count", "basements_count", "upper_floors_count",
        "planned_units_count", "elevators_count", "parking_spaces_count",
        "construction_year", "electricity_meters_count", "water_meters_count", mode="before"
    )
    @classmethod
    def parse_optional_int(cls, v: Any) -> Optional[int]:
        if v is None or v == "" or (isinstance(v, str) and not v.strip()):
            return None
        return int(v)

    @field_validator(
        "land_area_sqm", "total_built_area_sqm", "leasable_area_sqm",
        "asking_price_sar", "expected_annual_rent_sar", "annual_operating_expenses_sar", mode="before"
    )
    @classmethod
    def parse_optional_float(cls, v: Any) -> Optional[float]:
        if v is None or v == "" or (isinstance(v, str) and not v.strip()):
            return None
        return float(v)

    @field_validator(
        "name", "building_code", "project_id", "city_id", "district_name",
        "owner_customer_id", "developer_customer_id", "building_type", "status",
        "title_deed_number", "building_permit_number", "notes", mode="before"
    )
    @classmethod
    def clean_str(cls, v: Any) -> Optional[str]:
        if v is None or (isinstance(v, str) and not v.strip()):
            return None
        return v.strip() if isinstance(v, str) else v

class ProjectUpdateIn(BaseModel):
    name_ar: Optional[str] = None
    name_en: Optional[str] = None
    project_code: Optional[str] = None
    project_type: Optional[str] = None
    owner_customer_id: Optional[str] = None
    city_id: Optional[str] = None
    district_name: Optional[str] = None
    status: Optional[str] = None
    developer_customer_id: Optional[str] = None
    total_land_area_sqm: Optional[float] = None
    total_built_up_area_sqm: Optional[float] = None
    planned_buildings_count: Optional[int] = None
    planned_units_count: Optional[int] = None
    title_deed_number: Optional[str] = None
    wafi_license_number: Optional[str] = None
    building_permit_number: Optional[str] = None
    estimated_budget_sar: Optional[float] = None
    expected_annual_yield_percent: Optional[float] = None
    facilities_amenities: Optional[str] = None
    description_ar: Optional[str] = None
    start_date: Optional[date] = None
    completion_date: Optional[date] = None
    end_date: Optional[date] = None

    @field_validator("start_date", "completion_date", "end_date", mode="before")
    @classmethod
    def parse_optional_date(cls, v: Any) -> Optional[date]:
        if v is None or v == "" or (isinstance(v, str) and not v.strip()):
            return None
        if isinstance(v, str):
            return date.fromisoformat(v.strip()[:10])
        return v

    @field_validator(
        "developer_customer_id", "owner_customer_id", "city_id", "district_name",
        "project_code", "project_type", "title_deed_number", "wafi_license_number",
        "building_permit_number", "facilities_amenities", "description_ar", mode="before"
    )
    @classmethod
    def clean_empty_strings(cls, v: Any) -> Optional[str]:
        if v is None or (isinstance(v, str) and not v.strip()):
            return None
        return v.strip() if isinstance(v, str) else v

    @field_validator("planned_buildings_count", "planned_units_count", mode="before")
    @classmethod
    def parse_proj_upd_int(cls, v: Any) -> Optional[int]:
        if v is None or v == "" or (isinstance(v, str) and not v.strip()):
            return None
        return int(v)

    @field_validator("total_land_area_sqm", "total_built_up_area_sqm", "estimated_budget_sar", "expected_annual_yield_percent", mode="before")
    @classmethod
    def parse_proj_upd_float(cls, v: Any) -> Optional[float]:
        if v is None or v == "" or (isinstance(v, str) and not v.strip()):
            return None
        return float(v)

    @model_validator(mode="after")
    def unify_end_date(self) -> "ProjectUpdateIn":
        if self.end_date is not None and self.completion_date is None:
            self.completion_date = self.end_date
        elif self.completion_date is not None and self.end_date is None:
            self.end_date = self.completion_date
        return self

class BuildingUpdateIn(BaseModel):
    project_id: Optional[str] = None
    city_id: Optional[str] = None
    district_name: Optional[str] = None
    owner_customer_id: Optional[str] = None
    developer_customer_id: Optional[str] = None
    building_code: Optional[str] = None
    name: Optional[str] = None
    building_type: Optional[str] = None
    status: Optional[str] = None
    floors_count: Optional[int] = None
    basements_count: Optional[int] = None
    has_ground_floor: Optional[bool] = None
    upper_floors_count: Optional[int] = None
    has_annex: Optional[bool] = None
    land_area_sqm: Optional[float] = None
    total_built_area_sqm: Optional[float] = None
    leasable_area_sqm: Optional[float] = None
    planned_units_count: Optional[int] = None
    elevators_count: Optional[int] = None
    parking_spaces_count: Optional[int] = None
    construction_year: Optional[int] = None
    electricity_meters_count: Optional[int] = None
    water_meters_count: Optional[int] = None
    title_deed_number: Optional[str] = None
    building_permit_number: Optional[str] = None
    asking_price_sar: Optional[float] = None
    expected_annual_rent_sar: Optional[float] = None
    annual_operating_expenses_sar: Optional[float] = None
    notes: Optional[str] = None

    @field_validator(
        "floors_count", "basements_count", "upper_floors_count",
        "planned_units_count", "elevators_count", "parking_spaces_count",
        "construction_year", "electricity_meters_count", "water_meters_count", mode="before"
    )
    @classmethod
    def parse_optional_int(cls, v: Any) -> Optional[int]:
        if v is None or v == "" or (isinstance(v, str) and not v.strip()):
            return None
        return int(v)

    @field_validator(
        "land_area_sqm", "total_built_area_sqm", "leasable_area_sqm",
        "asking_price_sar", "expected_annual_rent_sar", "annual_operating_expenses_sar", mode="before"
    )
    @classmethod
    def parse_optional_float(cls, v: Any) -> Optional[float]:
        if v is None or v == "" or (isinstance(v, str) and not v.strip()):
            return None
        return float(v)

    @field_validator(
        "name", "building_code", "project_id", "city_id", "district_name",
        "owner_customer_id", "developer_customer_id", "building_type", "status",
        "title_deed_number", "building_permit_number", "notes", mode="before"
    )
    @classmethod
    def clean_str(cls, v: Any) -> Optional[str]:
        if v is None or (isinstance(v, str) and not v.strip()):
            return None
        return v.strip() if isinstance(v, str) else v

class UnitOut(BaseModel):
    unit_id: str
    building_id: Optional[str] = None
    building_name: Optional[str] = None
    building_code: Optional[str] = None
    project_id: Optional[str] = None
    project_name_ar: Optional[str] = None
    project_name_en: Optional[str] = None
    city_id: Optional[str] = None
    city_name: Optional[str] = None
    city_name_ar: Optional[str] = None
    city_name_en: Optional[str] = None
    district_name: Optional[str] = None
    unit_number: str
    unit_name: Optional[str] = None
    description: Optional[str] = None
    floor_no: Optional[int] = None
    floor_label: Optional[str] = None
    total_floors: Optional[int] = None
    building_floors_count: Optional[int] = None
    area_sqm: Optional[float] = None
    bedrooms: Optional[int] = None
    bathrooms: Optional[int] = None
    parking_spaces: Optional[int] = None
    orientation: Optional[str] = None
    property_type_id: Optional[str] = None
    property_type_name: Optional[str] = None
    property_type_name_en: Optional[str] = None
    property_type_name_ar: Optional[str] = None
    asking_price: Optional[float] = None
    rent_price: Optional[float] = None
    annual_operating_expenses: Optional[float] = None
    annual_vacancy_rate: Optional[float] = None
    investment_notes: Optional[str] = None
    listing_purpose: Optional[str] = "ALL"
    status: str
    owner_customer_id: Optional[str] = None
    direct_owner_customer_id: Optional[str] = None
    owner_name: Optional[str] = None
    owner_mobile: Optional[str] = None
    developer_customer_id: Optional[str] = None
    developer_name: Optional[str] = None
    electricity_meter_no: Optional[str] = None
    water_meter_no: Optional[str] = None
    title_deed_number: Optional[str] = None
    civil_defense_license_no: Optional[str] = None
    civil_defense_license_expiry: Optional[date] = None
    health_license_no: Optional[str] = None
    health_license_expiry: Optional[date] = None
    furnishing_status: Optional[str] = "UNFURNISHED"
    assigned_user_id: Optional[str] = None
    created_at: datetime
    updated_at: datetime

class UnitCreateIn(BaseModel):
    project_id: Optional[str] = None
    building_id: Optional[str] = None
    city_id: Optional[str] = None
    district_name: Optional[str] = None
    unit_number: str
    unit_name: Optional[str] = None
    description: Optional[str] = None
    property_type_id: Optional[str] = None
    floor_no: Optional[int] = None
    floor_label: Optional[str] = None
    total_floors: Optional[int] = None
    area_sqm: Optional[float] = None
    bedrooms: Optional[int] = None
    bathrooms: Optional[int] = None
    parking_spaces: Optional[int] = None
    orientation: Optional[str] = None
    asking_price: Optional[float] = None
    rent_price: Optional[float] = None
    annual_operating_expenses: Optional[float] = None
    annual_vacancy_rate: Optional[float] = None
    investment_notes: Optional[str] = None
    listing_purpose: Optional[str] = "ALL"
    status: Optional[str] = "AVAILABLE"
    owner_customer_id: Optional[str] = None
    developer_customer_id: Optional[str] = None
    assigned_user_id: Optional[str] = None
    electricity_meter_no: Optional[str] = None
    water_meter_no: Optional[str] = None
    title_deed_number: Optional[str] = None
    civil_defense_license_no: Optional[str] = None
    civil_defense_license_expiry: Optional[date] = None
    health_license_no: Optional[str] = None
    health_license_expiry: Optional[date] = None
    furnishing_status: Optional[str] = "UNFURNISHED"

    @field_validator("civil_defense_license_expiry", "health_license_expiry", mode="before")
    @classmethod
    def parse_unit_license_dates(cls, v: Any) -> Optional[date]:
        if v is None or v == "" or (isinstance(v, str) and not v.strip()):
            return None
        if isinstance(v, str):
            return date.fromisoformat(v.strip()[:10])
        return v

    @field_validator("project_id", "building_id", "city_id", "district_name", "unit_name", "description", "property_type_id", "owner_customer_id", "developer_customer_id", "assigned_user_id", "floor_label", "electricity_meter_no", "water_meter_no", "title_deed_number", "civil_defense_license_no", "health_license_no", "furnishing_status", mode="before")
    @classmethod
    def clean_optional_ids(cls, v: Any) -> Optional[str]:
        if v is None or (isinstance(v, str) and not v.strip()):
            return None
        return v.strip() if isinstance(v, str) else v

class UnitUpdateIn(BaseModel):
    project_id: Optional[str] = None
    building_id: Optional[str] = None
    city_id: Optional[str] = None
    district_name: Optional[str] = None
    unit_number: Optional[str] = None
    unit_name: Optional[str] = None
    description: Optional[str] = None
    property_type_id: Optional[str] = None
    floor_no: Optional[int] = None
    floor_label: Optional[str] = None
    total_floors: Optional[int] = None
    area_sqm: Optional[float] = None
    bedrooms: Optional[int] = None
    bathrooms: Optional[int] = None
    parking_spaces: Optional[int] = None
    orientation: Optional[str] = None
    asking_price: Optional[float] = None
    rent_price: Optional[float] = None
    annual_operating_expenses: Optional[float] = None
    annual_vacancy_rate: Optional[float] = None
    investment_notes: Optional[str] = None
    listing_purpose: Optional[str] = None
    status: Optional[str] = None
    owner_customer_id: Optional[str] = None
    developer_customer_id: Optional[str] = None
    assigned_user_id: Optional[str] = None
    electricity_meter_no: Optional[str] = None
    water_meter_no: Optional[str] = None
    title_deed_number: Optional[str] = None
    civil_defense_license_no: Optional[str] = None
    civil_defense_license_expiry: Optional[date] = None
    health_license_no: Optional[str] = None
    health_license_expiry: Optional[date] = None
    furnishing_status: Optional[str] = None

    @field_validator("civil_defense_license_expiry", "health_license_expiry", mode="before")
    @classmethod
    def parse_unit_upd_license_dates(cls, v: Any) -> Optional[date]:
        if v is None or v == "" or (isinstance(v, str) and not v.strip()):
            return None
        if isinstance(v, str):
            return date.fromisoformat(v.strip()[:10])
        return v

    @field_validator("project_id", "building_id", "city_id", "district_name", "unit_name", "description", "property_type_id", "owner_customer_id", "developer_customer_id", "assigned_user_id", "floor_label", "electricity_meter_no", "water_meter_no", "title_deed_number", "civil_defense_license_no", "health_license_no", "furnishing_status", mode="before")
    @classmethod
    def clean_optional_ids_upd(cls, v: Any) -> Optional[str]:
        if v is None or (isinstance(v, str) and not v.strip()):
            return None
        return v.strip() if isinstance(v, str) else v

class BuildingOut(BaseModel):
    building_id: str
    project_id: Optional[str] = None
    project_name_ar: Optional[str] = None
    project_name_en: Optional[str] = None
    city_id: Optional[str] = None
    city_name: Optional[str] = None
    city_name_ar: Optional[str] = None
    district_name: Optional[str] = None
    owner_customer_id: Optional[str] = None
    owner_name: Optional[str] = None
    developer_customer_id: Optional[str] = None
    developer_name: Optional[str] = None
    building_code: str
    building_name: Optional[str] = None
    building_type: Optional[str] = "MIXED_USE"
    status: Optional[str] = "ACTIVE"
    floors_count: Optional[int] = None
    basements_count: Optional[int] = 0
    has_ground_floor: Optional[bool] = True
    upper_floors_count: Optional[int] = None
    has_annex: Optional[bool] = False
    floor_options: Optional[List[Any]] = None
    land_area_sqm: Optional[float] = None
    total_built_area_sqm: Optional[float] = None
    leasable_area_sqm: Optional[float] = None
    planned_units_count: Optional[int] = None
    elevators_count: Optional[int] = 0
    parking_spaces_count: Optional[int] = 0
    construction_year: Optional[int] = None
    electricity_meters_count: Optional[int] = 0
    water_meters_count: Optional[int] = 0
    title_deed_number: Optional[str] = None
    building_permit_number: Optional[str] = None
    asking_price_sar: Optional[float] = None
    expected_annual_rent_sar: Optional[float] = None
    annual_operating_expenses_sar: Optional[float] = 0.0
    notes: Optional[str] = None
    units_count: Optional[int] = 0
    registered_area_sqm: Optional[float] = 0.0
    available_units_count: Optional[int] = 0
    rented_units_count: Optional[int] = 0
    sold_units_count: Optional[int] = 0
    registered_rent_potential_sar: Optional[float] = 0.0
    occupancy_rate: Optional[float] = 0.0

class UnitStatusUpdate(BaseModel):
    status: str
    reason: Optional[str] = None

class UnitSearchCriteria(BaseModel):
    city_id: Optional[str] = None
    property_type_id: Optional[str] = None
    status: Optional[str] = None
    bedrooms: Optional[int] = None
    min_price: Optional[float] = None
    max_price: Optional[float] = None
    min_area: Optional[float] = None


class UnitStatusHistoryOut(BaseModel):
    unit_status_history_id: str
    unit_id: str
    old_status: Optional[str] = None
    new_status: str
    changed_by_user_id: Optional[str] = None
    changed_by_user_name: Optional[str] = None
    changed_at: datetime
    reason: Optional[str] = None


class PropertyMediaOut(BaseModel):
    media_id: str
    unit_id: Optional[str] = None
    building_id: Optional[str] = None
    project_id: Optional[str] = None
    asset_level: str = "UNIT"
    media_type: str
    storage_uri: str
    file_hash: Optional[str] = None
    sort_order: int = 0
    is_inherited: bool = False
    source_label: Optional[str] = None
    created_at: datetime


class AssetOwnershipIn(BaseModel):
    asset_level: str = Field(..., pattern="^(PROJECT|BUILDING|UNIT)$")
    project_id: Optional[str] = None
    building_id: Optional[str] = None
    unit_id: Optional[str] = None
    customer_id: str
    role_type: str = "OWNER"
    ownership_share_percent: Optional[float] = 100.0
    representative_for_customer_id: Optional[str] = None
    poa_number: Optional[str] = None
    poa_date: Optional[date] = None
    poa_expiry_date: Optional[date] = None
    poa_scope: Optional[str] = None
    id_document_id: Optional[str] = None
    poa_document_id: Optional[str] = None
    is_primary: bool = False
    notes: Optional[str] = None


class AssetOwnershipOut(BaseModel):
    ownership_id: str
    asset_level: str
    project_id: Optional[str] = None
    building_id: Optional[str] = None
    unit_id: Optional[str] = None
    customer_id: str
    customer_name: Optional[str] = None
    role_type: str
    role_label: Optional[str] = None
    ownership_share_percent: Optional[float] = 100.0
    representative_for_customer_id: Optional[str] = None
    representative_for_name: Optional[str] = None
    poa_number: Optional[str] = None
    poa_date: Optional[date] = None
    poa_expiry_date: Optional[date] = None
    poa_scope: Optional[str] = None
    id_document_id: Optional[str] = None
    poa_document_id: Optional[str] = None
    is_primary: bool = False
    status: str = "ACTIVE"
    notes: Optional[str] = None
    is_inherited: bool = False
    source_label: Optional[str] = None
    created_at: datetime


class AssetDeedIn(BaseModel):
    asset_level: str = Field(..., pattern="^(PROJECT|BUILDING|UNIT)$")
    project_id: Optional[str] = None
    building_id: Optional[str] = None
    unit_id: Optional[str] = None
    deed_number: str = Field(..., min_length=2)
    deed_type: str = "ELECTRONIC_DEED"
    deed_date: Optional[date] = None
    issuing_authority: Optional[str] = None
    area_sqm: Optional[float] = None
    encumbrance_status: str = "CLEAR"
    mortgage_holder: Optional[str] = None
    encumbrance_details: Optional[str] = None
    disputes_disclosure: Optional[str] = None
    easements_rights: Optional[str] = None
    utilities_services_status: Optional[str] = None
    material_facts_disclosure: Optional[str] = None
    document_id: Optional[str] = None
    is_primary: bool = False


class AssetDeedOut(BaseModel):
    deed_id: str
    asset_level: str
    project_id: Optional[str] = None
    building_id: Optional[str] = None
    unit_id: Optional[str] = None
    deed_number: str
    deed_type: str
    deed_date: Optional[date] = None
    issuing_authority: Optional[str] = None
    area_sqm: Optional[float] = None
    encumbrance_status: str
    mortgage_holder: Optional[str] = None
    encumbrance_details: Optional[str] = None
    disputes_disclosure: Optional[str] = None
    easements_rights: Optional[str] = None
    utilities_services_status: Optional[str] = None
    material_facts_disclosure: Optional[str] = None
    document_id: Optional[str] = None
    is_primary: bool = False
    status: str = "ACTIVE"
    is_inherited: bool = False
    source_label: Optional[str] = None
    created_at: datetime


