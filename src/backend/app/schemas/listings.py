from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field


class ListingSourceMetric(BaseModel):
    source: str
    total_listings: int
    published_count: int


class ListingsSummaryOut(BaseModel):
    total_listings: int
    published_listings: int
    paused_listings: int
    expired_listings: int
    portal_listings: int
    website_listings: int
    sources: List[ListingSourceMetric]


class ListingMediaOut(BaseModel):
    media_id: str
    storage_uri: str
    media_type: str
    sort_order: int
    asset_level: Optional[str] = "UNIT"
    is_inherited: bool = False
    source_label: Optional[str] = None


class ListingUnitBriefOut(BaseModel):
    unit_id: str
    unit_number: str
    floor_no: Optional[int] = None
    floor_label: Optional[str] = None
    area_sqm: Optional[float] = None
    asking_price: Optional[float] = None
    rent_price: Optional[float] = None
    status: Optional[str] = None
    property_type_ar: Optional[str] = None
    property_type_en: Optional[str] = None
    building_name: Optional[str] = None


class ListingOut(BaseModel):
    listing_id: str
    target_scope: str = "UNIT"
    unit_id: Optional[str] = None
    unit_number: Optional[str] = None
    building_id: Optional[str] = None
    project_id: Optional[str] = None
    campaign_id: Optional[str] = None
    campaign_name: Optional[str] = None
    campaign_channel: Optional[str] = None
    listing_source: str
    external_listing_id: Optional[str] = None
    title_ar: Optional[str] = None
    title_en: Optional[str] = None
    description_ar: Optional[str] = None
    description_en: Optional[str] = None
    published_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    status: str
    price_override: Optional[float] = None
    asking_price: Optional[float] = None
    rent_price: Optional[float] = None
    total_asking_price: Optional[float] = None
    total_rent_price: Optional[float] = None
    available_asking_price: Optional[float] = None
    available_rent_price: Optional[float] = None
    available_area_sqm: Optional[float] = None
    min_asking_price: Optional[float] = None
    min_rent_price: Optional[float] = None
    unit_status: Optional[str] = None
    bedrooms: Optional[int] = None
    bathrooms: Optional[int] = None
    area_sqm: Optional[float] = None
    total_area_sqm: Optional[float] = None
    units_count: int = 0
    available_units_count: int = 0
    property_type_en: Optional[str] = None
    property_type_ar: Optional[str] = None
    building_name: Optional[str] = None
    project_name_en: Optional[str] = None
    project_name_ar: Optional[str] = None
    city_name_en: Optional[str] = None
    city_name_ar: Optional[str] = None
    district_name: Optional[str] = None
    floor_no: Optional[int] = None
    floor_label: Optional[str] = None
    developer_name: Optional[str] = None
    owner_name: Optional[str] = None
    units: List[ListingUnitBriefOut] = []
    media: List[ListingMediaOut] = []


class ListingCreateIn(BaseModel):
    target_scope: Optional[str] = Field(None, description="Target scope: UNIT, MULTI_UNIT, BUILDING, PROJECT")
    unit_id: Optional[str] = None
    unit_ids: Optional[List[str]] = None
    building_id: Optional[str] = None
    project_id: Optional[str] = None
    campaign_id: Optional[str] = None
    price_override: Optional[float] = Field(None, ge=0)
    listing_source: str = Field("WEBSITE", description="Listing channel: WEBSITE, PORTAL_A, PORTAL_B, etc.")
    external_listing_id: Optional[str] = None
    title_ar: Optional[str] = None
    title_en: Optional[str] = None
    description_ar: Optional[str] = None
    description_en: Optional[str] = None
    expires_at: Optional[datetime] = None
    status: Optional[str] = Field("PUBLISHED", description="PUBLISHED, PAUSED, DRAFT")


class ListingUpdateIn(BaseModel):
    target_scope: Optional[str] = None
    unit_id: Optional[str] = None
    unit_ids: Optional[List[str]] = None
    building_id: Optional[str] = None
    project_id: Optional[str] = None
    campaign_id: Optional[str] = None
    price_override: Optional[float] = Field(None, ge=0)
    title_ar: Optional[str] = None
    title_en: Optional[str] = None
    description_ar: Optional[str] = None
    description_en: Optional[str] = None
    listing_source: Optional[str] = None
    external_listing_id: Optional[str] = None
    expires_at: Optional[datetime] = None
    status: Optional[str] = None
