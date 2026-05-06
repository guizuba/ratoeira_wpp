from pathlib import Path


BASE_DIR = Path.cwd()


def write_file(relative_path: str, content: str) -> None:
    path = BASE_DIR / relative_path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


write_file(
    "app/repositories/campaign_messages_repository.py",
    """from datetime import UTC, datetime
from typing import Any

from app.database.sqlite import get_connection


class CampaignMessagesRepository:
    def get_next_pending_message(
        self,
        campaign_id: str,
        force_send: bool = False,
    ) -> dict[str, Any] | None:
        conditions = [
            "cm.campaign_id = ?",
            "cm.status = 'pending'",
            "cm.channel = 'whatsapp'",
        ]

        params: list[Any] = [campaign_id]

        if not force_send:
            conditions.append("cm.scheduled_at <= ?")
            params.append(datetime.now(UTC).isoformat())

        query = f'''
            SELECT
                cm.campaign_message_id,
                cm.campaign_id,
                cm.lead_id,
                l.name AS lead_name,
                cm.phone,
                cm.step_id,
                cs.step_code,
                cm.channel,
                cm.message_variant,
                cm.message_text,
                cm.status,
                cm.scheduled_at,
                cm.created_at
            FROM campaign_messages cm
            INNER JOIN campaign_steps cs
                ON cm.step_id = cs.step_id
            INNER JOIN leads l
                ON cm.lead_id = l.lead_id
            WHERE {' AND '.join(conditions)}
            ORDER BY cm.scheduled_at ASC
            LIMIT 1
        '''

        with get_connection() as connection:
            row = connection.execute(query, params).fetchone()

        if row is None:
            return None

        return dict(row)

    def mark_sent(
        self,
        campaign_message_id: str,
        whatsapp_message_id: str | None,
    ) -> None:
        with get_connection() as connection:
            connection.execute(
                '''
                UPDATE campaign_messages
                SET
                    status = 'sent',
                    sent_at = ?,
                    whatsapp_message_id = ?,
                    error_message = NULL
                WHERE campaign_message_id = ?
                ''',
                (
                    datetime.now(UTC).isoformat(),
                    whatsapp_message_id,
                    campaign_message_id,
                ),
            )
            connection.commit()

    def mark_failed(
        self,
        campaign_message_id: str,
        error_message: str,
    ) -> None:
        with get_connection() as connection:
            connection.execute(
                '''
                UPDATE campaign_messages
                SET
                    status = 'failed',
                    error_message = ?
                WHERE campaign_message_id = ?
                ''',
                (
                    error_message[:1000],
                    campaign_message_id,
                ),
            )
            connection.commit()


campaign_messages_repository = CampaignMessagesRepository()
""",
)

write_file(
    "app/schemas/send.py",
    """from pydantic import BaseModel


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
""",
)

write_file(
    "app/api/campaigns.py",
    """from fastapi import APIRouter, HTTPException

from app.repositories.campaign_messages_repository import campaign_messages_repository
from app.repositories.campaigns_repository import campaigns_repository
from app.schemas.campaign import (
    CampaignAttachLeadsRequest,
    CampaignAttachLeadsResponse,
    CampaignCreate,
    CampaignMessageResponse,
    CampaignResponse,
    CampaignStepCreate,
    CampaignStepResponse,
    ReplyRuleCreate,
    ReplyRuleResponse,
)
from app.schemas.send import SendOnePendingRequest, SendOnePendingResponse
from app.services.whatsapp import whatsapp_service


router = APIRouter()


@router.post("", response_model=CampaignResponse)
def create_campaign(payload: CampaignCreate):
    return campaigns_repository.create_campaign(payload.model_dump())


@router.get("", response_model=list[CampaignResponse])
def list_campaigns():
    return campaigns_repository.list_campaigns()


@router.get("/{campaign_id}", response_model=CampaignResponse)
def get_campaign(campaign_id: str):
    campaign = campaigns_repository.get_campaign(campaign_id)

    if campaign is None:
        raise HTTPException(status_code=404, detail="Campanha não encontrada")

    return campaign


@router.post("/{campaign_id}/steps", response_model=CampaignStepResponse)
def create_campaign_step(campaign_id: str, payload: CampaignStepCreate):
    campaign = campaigns_repository.get_campaign(campaign_id)

    if campaign is None:
        raise HTTPException(status_code=404, detail="Campanha não encontrada")

    return campaigns_repository.create_step(
        campaign_id=campaign_id,
        data=payload.model_dump(),
    )


@router.get("/{campaign_id}/steps", response_model=list[CampaignStepResponse])
def list_campaign_steps(campaign_id: str):
    campaign = campaigns_repository.get_campaign(campaign_id)

    if campaign is None:
        raise HTTPException(status_code=404, detail="Campanha não encontrada")

    return campaigns_repository.list_steps(campaign_id)


@router.post("/{campaign_id}/reply-rules", response_model=ReplyRuleResponse)
def create_reply_rule(campaign_id: str, payload: ReplyRuleCreate):
    campaign = campaigns_repository.get_campaign(campaign_id)

    if campaign is None:
        raise HTTPException(status_code=404, detail="Campanha não encontrada")

    return campaigns_repository.create_reply_rule(
        campaign_id=campaign_id,
        data=payload.model_dump(),
    )


@router.get("/{campaign_id}/reply-rules", response_model=list[ReplyRuleResponse])
def list_reply_rules(campaign_id: str):
    campaign = campaigns_repository.get_campaign(campaign_id)

    if campaign is None:
        raise HTTPException(status_code=404, detail="Campanha não encontrada")

    return campaigns_repository.list_reply_rules(campaign_id)


@router.post("/{campaign_id}/attach-leads", response_model=CampaignAttachLeadsResponse)
def attach_leads_to_campaign(
    campaign_id: str,
    payload: CampaignAttachLeadsRequest,
):
    campaign = campaigns_repository.get_campaign(campaign_id)

    if campaign is None:
        raise HTTPException(status_code=404, detail="Campanha não encontrada")

    return campaigns_repository.attach_leads(
        campaign_id=campaign_id,
        only_has_opt_in=payload.only_has_opt_in,
        exclude_opt_out=payload.exclude_opt_out,
        include_email_steps=payload.include_email_steps,
        limit=payload.limit,
    )


@router.get("/{campaign_id}/messages", response_model=list[CampaignMessageResponse])
def list_campaign_messages(campaign_id: str):
    campaign = campaigns_repository.get_campaign(campaign_id)

    if campaign is None:
        raise HTTPException(status_code=404, detail="Campanha não encontrada")

    return campaigns_repository.list_campaign_messages(campaign_id)


@router.post("/{campaign_id}/send-one-pending", response_model=SendOnePendingResponse)
async def send_one_pending_message(
    campaign_id: str,
    payload: SendOnePendingRequest,
):
    campaign = campaigns_repository.get_campaign(campaign_id)

    if campaign is None:
        raise HTTPException(status_code=404, detail="Campanha não encontrada")

    message = campaign_messages_repository.get_next_pending_message(
        campaign_id=campaign_id,
        force_send=payload.force_send,
    )

    if message is None:
        return {
            "campaign_id": campaign_id,
            "campaign_message_id": None,
            "status": "no_pending_message",
            "dry_run": payload.dry_run,
            "error_message": "Nenhuma mensagem pending encontrada para envio.",
        }

    if payload.dry_run:
        return {
            "campaign_id": campaign_id,
            "campaign_message_id": message["campaign_message_id"],
            "status": "dry_run",
            "dry_run": True,
            "phone": message["phone"],
            "lead_name": message["lead_name"],
            "step_code": message["step_code"],
            "message_variant": message["message_variant"],
            "scheduled_at": message["scheduled_at"],
            "message_text": message["message_text"],
        }

    try:
        result = await whatsapp_service.send_text_message(
            to_phone=message["phone"],
            message=message["message_text"],
        )

        whatsapp_message_id = None

        if result.get("messages"):
            whatsapp_message_id = result["messages"][0].get("id")

        campaign_messages_repository.mark_sent(
            campaign_message_id=message["campaign_message_id"],
            whatsapp_message_id=whatsapp_message_id,
        )

        return {
            "campaign_id": campaign_id,
            "campaign_message_id": message["campaign_message_id"],
            "status": "sent",
            "dry_run": False,
            "phone": message["phone"],
            "lead_name": message["lead_name"],
            "step_code": message["step_code"],
            "message_variant": message["message_variant"],
            "scheduled_at": message["scheduled_at"],
            "message_text": message["message_text"],
            "whatsapp_message_id": whatsapp_message_id,
        }

    except Exception as exc:
        error_message = str(exc)

        campaign_messages_repository.mark_failed(
            campaign_message_id=message["campaign_message_id"],
            error_message=error_message,
        )

        return {
            "campaign_id": campaign_id,
            "campaign_message_id": message["campaign_message_id"],
            "status": "failed",
            "dry_run": False,
            "phone": message["phone"],
            "lead_name": message["lead_name"],
            "step_code": message["step_code"],
            "message_variant": message["message_variant"],
            "scheduled_at": message["scheduled_at"],
            "message_text": message["message_text"],
            "error_message": error_message,
        }
""",
)

print("Bloco 8 aplicado com sucesso.")
print("Rota criada:")
print("POST /campaigns/{campaign_id}/send-one-pending")
print("Modo seguro disponível: dry_run = true")