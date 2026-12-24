from datetime import datetime
from typing import Optional, List, Any
from uuid import UUID
from pydantic import BaseModel, Field

class CustomerOut(BaseModel):
    customer_id: str
    organization_id: str
    customer_type: str
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    full_name: Optional[str] = None
    authorized_person_name: Optional[str] = None
    company_name: Optional[str] = None
    nationality_code: Optional[str] = None
    preferred_language: str
    mobile: Optional[str] = None
    email: Optional[str] = None
    national_id_hash: Optional[str] = None
    is_duplicate: Optional[bool] = False
    duplicate_note: Optional[str] = None
    bank_name: Optional[str] = None
    bank_iban: Optional[str] = None
    status: str
    created_at: datetime
    updated_at: datetime

class CustomerCreate(BaseModel):
    customer_type: str = "INDIVIDUAL"
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    company_name: Optional[str] = None
    nationality_code: Optional[str] = "SA"
    preferred_language: str = "ar"
    mobile: Optional[str] = None
    email: Optional[str] = None
    national_id: Optional[str] = None
    bank_name: Optional[str] = None
    bank_iban: Optional[str] = None

class CustomerUpdate(BaseModel):
    customer_type: Optional[str] = None
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    company_name: Optional[str] = None
    nationality_code: Optional[str] = None
    preferred_language: Optional[str] = None
    mobile: Optional[str] = None
    email: Optional[str] = None
    national_id: Optional[str] = None
    bank_name: Optional[str] = None
    bank_iban: Optional[str] = None
    status: Optional[str] = None

class Customer360Out(BaseModel):
    profile: CustomerOut
    leads: List[Any] = []
    opportunities: List[Any] = []
    viewings: List[Any] = []
    offers: List[Any] = []
    reservations: List[Any] = []
    contracts: List[Any] = []
    tenancies: List[Any] = []
    management_contracts: List[Any] = []
    owned_units: List[Any] = []
    payments: List[Any] = []
    rent_collections: List[Any] = []
    communications: List[Any] = []
    tasks: List[Any] = []
    activities: List[Any] = []
    documents: List[Any] = []
    tickets: List[Any] = []
    audit_history: List[Any] = []
