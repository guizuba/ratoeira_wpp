from fastapi import APIRouter, HTTPException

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
