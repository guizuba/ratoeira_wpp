from pydantic import BaseModel


class SendOnePendingRequest(BaseModel):
    force_send: bool = False
    dry_run: bool = True


class SendOnePendingResponse(BaseModel):
    campaign_id: str
    campaign_message_id: str | None = None
    status: str
    dry_run: bool
    phone: str | None = None
    lead_name: str | None = None
    step_code: str | None = None
    message_variant: str | None = None
    scheduled_at: str | None = None
    message_text: str | None = None
    whatsapp_message_id: str | None = None
    error_message: str | None = None
