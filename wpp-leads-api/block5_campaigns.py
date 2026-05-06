from pathlib import Path


BASE_DIR = Path.cwd()


def write_file(relative_path: str, content: str) -> None:
    path = BASE_DIR / relative_path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


write_file(
    "app/database/sqlite.py",
    """import sqlite3
from pathlib import Path


DB_PATH = Path("wpp_leads.db")


def get_connection() -> sqlite3.Connection:
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def _column_exists(connection: sqlite3.Connection, table: str, column: str) -> bool:
    rows = connection.execute(f"PRAGMA table_info({table})").fetchall()
    return any(row["name"] == column for row in rows)


def _add_column_if_missing(
    connection: sqlite3.Connection,
    table: str,
    column: str,
    column_type: str,
) -> None:
    if not _column_exists(connection, table, column):
        connection.execute(f"ALTER TABLE {table} ADD COLUMN {column} {column_type}")


def init_db() -> None:
    with get_connection() as connection:
        connection.execute(
            '''
            CREATE TABLE IF NOT EXISTS leads (
                lead_id TEXT PRIMARY KEY,
                name TEXT,
                phone TEXT NOT NULL,
                source TEXT,
                product_interest TEXT,
                has_opt_in INTEGER NOT NULL DEFAULT 0,
                opt_out INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            )
            '''
        )

        lead_extra_columns = {
            "email": "TEXT",
            "lead_date": "TEXT",
            "lead_time": "TEXT",
            "campaign_name": "TEXT",
            "adset_name": "TEXT",
            "ad_name": "TEXT",
            "placement": "TEXT",
            "forms": "TEXT",
            "company_name": "TEXT",
            "raw_payload": "TEXT",
        }

        for column, column_type in lead_extra_columns.items():
            _add_column_if_missing(connection, "leads", column, column_type)

        connection.execute(
            '''
            CREATE TABLE IF NOT EXISTS campaigns (
                campaign_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                description TEXT,
                status TEXT NOT NULL DEFAULT 'draft',
                created_at TEXT NOT NULL
            )
            '''
        )

        connection.execute(
            '''
            CREATE TABLE IF NOT EXISTS campaign_steps (
                step_id TEXT PRIMARY KEY,
                campaign_id TEXT NOT NULL,
                step_code TEXT NOT NULL,
                step_order INTEGER NOT NULL,
                delay_minutes INTEGER NOT NULL DEFAULT 0,
                message_variant TEXT,
                message_text TEXT NOT NULL,
                channel TEXT NOT NULL DEFAULT 'whatsapp',
                status TEXT NOT NULL DEFAULT 'active',
                created_at TEXT NOT NULL,
                FOREIGN KEY (campaign_id) REFERENCES campaigns (campaign_id)
            )
            '''
        )

        connection.execute(
            '''
            CREATE TABLE IF NOT EXISTS reply_rules (
                reply_rule_id TEXT PRIMARY KEY,
                campaign_id TEXT NOT NULL,
                intent_name TEXT NOT NULL,
                keywords_json TEXT NOT NULL,
                reply_text TEXT NOT NULL,
                next_action TEXT,
                status TEXT NOT NULL DEFAULT 'active',
                created_at TEXT NOT NULL,
                FOREIGN KEY (campaign_id) REFERENCES campaigns (campaign_id)
            )
            '''
        )

        connection.commit()
""",
)

write_file(
    "app/schemas/campaign.py",
    """from pydantic import BaseModel, Field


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
""",
)

write_file(
    "app/repositories/campaigns_repository.py",
    """import json
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from app.database.sqlite import get_connection


class CampaignsRepository:
    def create_campaign(self, data: dict[str, Any]) -> dict[str, Any]:
        campaign = {
            "campaign_id": str(uuid4()),
            "name": data["name"],
            "description": data.get("description"),
            "status": data.get("status", "draft"),
            "created_at": datetime.now(UTC).isoformat(),
        }

        with get_connection() as connection:
            connection.execute(
                '''
                INSERT INTO campaigns (
                    campaign_id,
                    name,
                    description,
                    status,
                    created_at
                )
                VALUES (?, ?, ?, ?, ?)
                ''',
                (
                    campaign["campaign_id"],
                    campaign["name"],
                    campaign["description"],
                    campaign["status"],
                    campaign["created_at"],
                ),
            )
            connection.commit()

        return campaign

    def list_campaigns(self) -> list[dict[str, Any]]:
        with get_connection() as connection:
            rows = connection.execute(
                '''
                SELECT
                    campaign_id,
                    name,
                    description,
                    status,
                    created_at
                FROM campaigns
                ORDER BY created_at DESC
                '''
            ).fetchall()

        return [dict(row) for row in rows]

    def get_campaign(self, campaign_id: str) -> dict[str, Any] | None:
        with get_connection() as connection:
            row = connection.execute(
                '''
                SELECT
                    campaign_id,
                    name,
                    description,
                    status,
                    created_at
                FROM campaigns
                WHERE campaign_id = ?
                ''',
                (campaign_id,),
            ).fetchone()

        if row is None:
            return None

        return dict(row)

    def create_step(
        self,
        campaign_id: str,
        data: dict[str, Any],
    ) -> dict[str, Any]:
        step = {
            "step_id": str(uuid4()),
            "campaign_id": campaign_id,
            "step_code": data["step_code"],
            "step_order": data["step_order"],
            "delay_minutes": data.get("delay_minutes", 0),
            "message_variant": data.get("message_variant"),
            "message_text": data["message_text"],
            "channel": data.get("channel", "whatsapp"),
            "status": data.get("status", "active"),
            "created_at": datetime.now(UTC).isoformat(),
        }

        with get_connection() as connection:
            connection.execute(
                '''
                INSERT INTO campaign_steps (
                    step_id,
                    campaign_id,
                    step_code,
                    step_order,
                    delay_minutes,
                    message_variant,
                    message_text,
                    channel,
                    status,
                    created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''',
                (
                    step["step_id"],
                    step["campaign_id"],
                    step["step_code"],
                    step["step_order"],
                    step["delay_minutes"],
                    step["message_variant"],
                    step["message_text"],
                    step["channel"],
                    step["status"],
                    step["created_at"],
                ),
            )
            connection.commit()

        return step

    def list_steps(self, campaign_id: str) -> list[dict[str, Any]]:
        with get_connection() as connection:
            rows = connection.execute(
                '''
                SELECT
                    step_id,
                    campaign_id,
                    step_code,
                    step_order,
                    delay_minutes,
                    message_variant,
                    message_text,
                    channel,
                    status,
                    created_at
                FROM campaign_steps
                WHERE campaign_id = ?
                ORDER BY step_order ASC
                ''',
                (campaign_id,),
            ).fetchall()

        return [dict(row) for row in rows]

    def create_reply_rule(
        self,
        campaign_id: str,
        data: dict[str, Any],
    ) -> dict[str, Any]:
        keywords = data.get("keywords", [])

        reply_rule = {
            "reply_rule_id": str(uuid4()),
            "campaign_id": campaign_id,
            "intent_name": data["intent_name"],
            "keywords": keywords,
            "reply_text": data["reply_text"],
            "next_action": data.get("next_action"),
            "status": data.get("status", "active"),
            "created_at": datetime.now(UTC).isoformat(),
        }

        with get_connection() as connection:
            connection.execute(
                '''
                INSERT INTO reply_rules (
                    reply_rule_id,
                    campaign_id,
                    intent_name,
                    keywords_json,
                    reply_text,
                    next_action,
                    status,
                    created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ''',
                (
                    reply_rule["reply_rule_id"],
                    reply_rule["campaign_id"],
                    reply_rule["intent_name"],
                    json.dumps(reply_rule["keywords"], ensure_ascii=False),
                    reply_rule["reply_text"],
                    reply_rule["next_action"],
                    reply_rule["status"],
                    reply_rule["created_at"],
                ),
            )
            connection.commit()

        return reply_rule

    def list_reply_rules(self, campaign_id: str) -> list[dict[str, Any]]:
        with get_connection() as connection:
            rows = connection.execute(
                '''
                SELECT
                    reply_rule_id,
                    campaign_id,
                    intent_name,
                    keywords_json,
                    reply_text,
                    next_action,
                    status,
                    created_at
                FROM reply_rules
                WHERE campaign_id = ?
                ORDER BY created_at ASC
                ''',
                (campaign_id,),
            ).fetchall()

        return [self._reply_rule_row_to_dict(row) for row in rows]

    def _reply_rule_row_to_dict(self, row: Any) -> dict[str, Any]:
        return {
            "reply_rule_id": row["reply_rule_id"],
            "campaign_id": row["campaign_id"],
            "intent_name": row["intent_name"],
            "keywords": json.loads(row["keywords_json"]),
            "reply_text": row["reply_text"],
            "next_action": row["next_action"],
            "status": row["status"],
            "created_at": row["created_at"],
        }


campaigns_repository = CampaignsRepository()
""",
)

write_file(
    "app/api/campaigns.py",
    """from fastapi import APIRouter, HTTPException

from app.repositories.campaigns_repository import campaigns_repository
from app.schemas.campaign import (
    CampaignCreate,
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
""",
)

write_file(
    "app/main.py",
    """from fastapi import FastAPI

from app.api.campaigns import router as campaigns_router
from app.api.leads import router as leads_router
from app.api.webhook import router as webhook_router
from app.database.sqlite import init_db


app = FastAPI(
    title="WPP Leads API",
    description="API para campanhas e disparos via WhatsApp Business Cloud API.",
    version="0.1.0",
)


@app.on_event("startup")
def startup_event():
    init_db()


app.include_router(webhook_router, prefix="/webhook", tags=["Webhook"])
app.include_router(leads_router, prefix="/leads", tags=["Leads"])
app.include_router(campaigns_router, prefix="/campaigns", tags=["Campaigns"])


@app.get("/health")
def health_check():
    return {
        "status": "ok",
        "service": "wpp-leads-api",
    }
""",
)

print("Bloco 5 aplicado com sucesso.")
print("Rotas criadas:")
print("POST /campaigns")
print("GET /campaigns")
print("GET /campaigns/{campaign_id}")
print("POST /campaigns/{campaign_id}/steps")
print("GET /campaigns/{campaign_id}/steps")
print("POST /campaigns/{campaign_id}/reply-rules")
print("GET /campaigns/{campaign_id}/reply-rules")