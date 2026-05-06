from dataclasses import dataclass
from datetime import datetime


@dataclass
class Lead:
    lead_id: str
    phone: str
    name: str | None = None
    source: str | None = None
    product_interest: str | None = None
    has_opt_in: bool = False
    opt_out: bool = False
    created_at: datetime | None = None
