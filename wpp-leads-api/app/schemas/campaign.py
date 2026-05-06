from pydantic import BaseModel, Field


class CampaignCreate(BaseModel):
    name: str = Field(..., description="Nome da campanha")
    description: str | None = None
    status: str = "draft"


class CampaignResponse(BaseModel):
    campaign_id: str
    name: str
    description: str | None = None
    status: str
    created_at: str


class CampaignStepCreate(BaseModel):
    step_code: str = Field(..., description="Ex: D1_5MIN_V1, D2_48H, D8_ENCERRAMENTO")
    step_order: int = Field(..., description="Ordem da etapa dentro da régua")
    delay_minutes: int = Field(0, description="Delay em minutos após entrada do lead ou etapa anterior")
    message_variant: str | None = None
    message_text: str
    channel: str = "whatsapp"
    status: str = "active"


class CampaignStepResponse(BaseModel):
    step_id: str
    campaign_id: str
    step_code: str
    step_order: int
    delay_minutes: int
    message_variant: str | None = None
    message_text: str
    channel: str
    status: str
    created_at: str


class ReplyRuleCreate(BaseModel):
    intent_name: str = Field(..., description="Ex: usa_planilha, quanto_custa, nao_tenho_interesse")
    keywords: list[str] = Field(default_factory=list)
    reply_text: str
    next_action: str | None = None
    status: str = "active"


class ReplyRuleResponse(BaseModel):
    reply_rule_id: str
    campaign_id: str
    intent_name: str
    keywords: list[str]
    reply_text: str
    next_action: str | None = None
    status: str
    created_at: str


class CampaignAttachLeadsRequest(BaseModel):
    only_has_opt_in: bool = True
    exclude_opt_out: bool = True
    include_email_steps: bool = False
    limit: int | None = None


class CampaignAttachLeadsResponse(BaseModel):
    campaign_id: str
    total_leads_found: int
    total_messages_created: int
    total_messages_existing: int
    total_messages_planned: int
    selected_variants: dict[str, int]


class CampaignMessageResponse(BaseModel):
    campaign_message_id: str
    campaign_id: str
    lead_id: str
    lead_name: str | None = None
    phone: str
    step_id: str
    step_code: str
    channel: str
    message_variant: str | None = None
    message_text: str
    status: str
    scheduled_at: str
    sent_at: str | None = None
    delivered_at: str | None = None
    read_at: str | None = None
    replied_at: str | None = None
    whatsapp_message_id: str | None = None
    error_message: str | None = None
    created_at: str
