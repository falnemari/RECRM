from contextvars import ContextVar
from email.parser import BytesParser
from email.policy import default as default_email_policy
from typing import Generic, TypeVar, Optional, List, Dict, Any, Tuple
from pydantic import BaseModel, Field


def parse_multipart_form_body(content_type: str, raw_body: bytes) -> Tuple[Dict[str, str], Dict[str, Tuple[str, bytes, str]]]:
    """Zero-dependency RFC-2046 multipart/form-data parser using Python stdlib email.parser."""
    header = f"Content-Type: {content_type}\r\nMIME-Version: 1.0\r\n\r\n".encode("utf-8")
    msg = BytesParser(policy=default_email_policy).parsebytes(header + raw_body)
    fields: Dict[str, str] = {}
    files: Dict[str, Tuple[str, bytes, str]] = {}
    if msg.is_multipart():
        for part in msg.iter_parts():
            name = part.get_param("name", header="content-disposition")
            filename = part.get_filename()
            payload = part.get_payload(decode=True) or b""
            if filename is not None:
                files[name or "file"] = (filename, payload, part.get_content_type())
            elif name:
                fields[name] = payload.decode("utf-8", errors="replace")
    return fields, files

DataT = TypeVar("DataT")

current_request_id: ContextVar[Optional[str]] = ContextVar("current_request_id", default=None)
current_actor_id: ContextVar[Optional[str]] = ContextVar("current_actor_id", default=None)
current_client_ip: ContextVar[Optional[str]] = ContextVar("current_client_ip", default=None)
current_user_agent: ContextVar[Optional[str]] = ContextVar("current_user_agent", default=None)

class BaseMeta(BaseModel):
    request_id: Optional[str] = Field(default_factory=lambda: current_request_id.get())

class CollectionMeta(BaseMeta):
    page: int = 1
    page_size: int = 50
    total: int = 0

class ResponseEnvelope(BaseModel, Generic[DataT]):
    data: DataT
    meta: BaseMeta = Field(default_factory=BaseMeta)

class CollectionEnvelope(BaseModel, Generic[DataT]):
    data: List[DataT]
    meta: CollectionMeta

class ErrorDetail(BaseModel):
    code: str
    message: str
    request_id: Optional[str] = None
    fields: Optional[Dict[str, List[str]]] = None

class ErrorEnvelope(BaseModel):
    error: ErrorDetail


def format_customer_display_name(
    row: Optional[Any],
    fallback: Optional[str] = None,
    include_rep: bool = False,
) -> Optional[str]:
    """
    Resolve display name for a customer record/dict:
      - For COMPANY: prioritize company_name; optionally append authorized representative if present.
      - For INDIVIDUAL: prioritize first_name + last_name, falling back to company_name.
    """
    if not row:
        return fallback
    getter = row.get if isinstance(row, dict) else lambda k, d=None: row[k] if k in row else d
    c_type = (getter("customer_type") or "").upper()
    comp = (getter("company_name") or "").strip()
    fn = (getter("first_name") or "").strip()
    ln = (getter("last_name") or "").strip()
    person = f"{fn} {ln}".strip()
    if person.lower() == "new customer" and (c_type == "COMPANY" or comp):
        person = ""
    if c_type == "COMPANY" or (comp and not person):
        if comp:
            if include_rep and person:
                return f"{comp} (المفوض: {person})"
            return comp
        return person or fallback
    return person or comp or fallback


