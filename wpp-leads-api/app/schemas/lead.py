from pydantic import BaseModel, Field


class LeadCreate(BaseModel):
    name: str | None = None
    email: str | None = None
    phone: str = Field(
        ...,
        description="Telefone em formato internacional. Ex: 5544999999999",
    )
    source: str | None = None
    product_interest: str | None = None
    has_opt_in: bool = False
    lead_date: str | None = None
    lead_time: str | None = None
    campaign_name: str | None = None
    adset_name: str | None = None
    ad_name: str | None = None
    placement: str | None = None
    forms: str | None = None
    company_name: str | None = None


class LeadResponse(BaseModel):
    lead_id: str
    name: str | None = None
    email: str | None = None
    phone: str
    source: str | None = None
    product_interest: str | None = None
    has_opt_in: bool
    opt_out: bool
    created_at: str
    lead_date: str | None = None
    lead_time: str | None = None
    campaign_name: str | None = None
    adset_name: str | None = None
    ad_name: str | None = None
    placement: str | None = None
    forms: str | None = None
    company_name: str | None = None
