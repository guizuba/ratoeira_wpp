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

        connection.execute(
            '''
            CREATE TABLE IF NOT EXISTS campaign_messages (
                campaign_message_id TEXT PRIMARY KEY,
                campaign_id TEXT NOT NULL,
                lead_id TEXT NOT NULL,
                step_id TEXT NOT NULL,
                phone TEXT NOT NULL,
                channel TEXT NOT NULL DEFAULT 'whatsapp',
                message_variant TEXT,
                message_text TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                scheduled_at TEXT NOT NULL,
                sent_at TEXT,
                delivered_at TEXT,
                read_at TEXT,
                replied_at TEXT,
                cancelled_at TEXT,
                whatsapp_message_id TEXT,
                error_message TEXT,
                created_at TEXT NOT NULL,
                FOREIGN KEY (campaign_id) REFERENCES campaigns (campaign_id),
                FOREIGN KEY (lead_id) REFERENCES leads (lead_id),
                FOREIGN KEY (step_id) REFERENCES campaign_steps (step_id)
            )
            '''
        )

        connection.execute(
            '''
            CREATE UNIQUE INDEX IF NOT EXISTS idx_campaign_messages_unique
            ON campaign_messages (campaign_id, lead_id, step_id)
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
""",
)

write_file(
    "app/repositories/campaigns_repository.py",
    """import hashlib
import json
from datetime import UTC, datetime, timedelta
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

    def attach_leads(
        self,
        campaign_id: str,
        only_has_opt_in: bool = True,
        exclude_opt_out: bool = True,
        include_email_steps: bool = False,
        limit: int | None = None,
    ) -> dict[str, Any]:
        leads = self._list_eligible_leads(
            only_has_opt_in=only_has_opt_in,
            exclude_opt_out=exclude_opt_out,
            limit=limit,
        )

        created = 0
        existing = 0
        planned = 0
        variant_counts = {"V1": 0, "V2": 0, "V3": 0}

        attached_at = datetime.now(UTC)

        with get_connection() as connection:
            for lead in leads:
                selected_variant = self._select_variant_for_lead(lead)
                variant_counts[selected_variant] += 1

                steps = self._list_selected_steps(
                    campaign_id=campaign_id,
                    selected_variant=selected_variant,
                    include_email_steps=include_email_steps,
                )

                for step in steps:
                    planned += 1

                    scheduled_at = attached_at + timedelta(
                        minutes=int(step["delay_minutes"])
                    )

                    message_text = self._render_message_text(
                        template=step["message_text"],
                        lead=lead,
                    )

                    campaign_message_id = str(uuid4())

                    cursor = connection.execute(
                        '''
                        INSERT OR IGNORE INTO campaign_messages (
                            campaign_message_id,
                            campaign_id,
                            lead_id,
                            step_id,
                            phone,
                            channel,
                            message_variant,
                            message_text,
                            status,
                            scheduled_at,
                            created_at
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        ''',
                        (
                            campaign_message_id,
                            campaign_id,
                            lead["lead_id"],
                            step["step_id"],
                            lead["phone"],
                            step["channel"],
                            step["message_variant"],
                            message_text,
                            "pending",
                            scheduled_at.isoformat(),
                            attached_at.isoformat(),
                        ),
                    )

                    if cursor.rowcount == 1:
                        created += 1
                    else:
                        existing += 1

            connection.commit()

        return {
            "campaign_id": campaign_id,
            "total_leads_found": len(leads),
            "total_messages_created": created,
            "total_messages_existing": existing,
            "total_messages_planned": planned,
            "selected_variants": variant_counts,
        }

    def list_campaign_messages(self, campaign_id: str) -> list[dict[str, Any]]:
        with get_connection() as connection:
            rows = connection.execute(
                '''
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
                    cm.sent_at,
                    cm.delivered_at,
                    cm.read_at,
                    cm.replied_at,
                    cm.whatsapp_message_id,
                    cm.error_message,
                    cm.created_at
                FROM campaign_messages cm
                INNER JOIN campaign_steps cs
                    ON cm.step_id = cs.step_id
                INNER JOIN leads l
                    ON cm.lead_id = l.lead_id
                WHERE cm.campaign_id = ?
                ORDER BY cm.scheduled_at ASC
                ''',
                (campaign_id,),
            ).fetchall()

        return [dict(row) for row in rows]

    def _list_eligible_leads(
        self,
        only_has_opt_in: bool,
        exclude_opt_out: bool,
        limit: int | None,
    ) -> list[dict[str, Any]]:
        conditions = ["phone IS NOT NULL", "phone != ''"]
        params: list[Any] = []

        if only_has_opt_in:
            conditions.append("has_opt_in = 1")

        if exclude_opt_out:
            conditions.append("opt_out = 0")

        query = f'''
            SELECT
                lead_id,
                name,
                phone,
                has_opt_in,
                opt_out
            FROM leads
            WHERE {' AND '.join(conditions)}
            ORDER BY created_at DESC
        '''

        if limit is not None:
            query += " LIMIT ?"
            params.append(limit)

        with get_connection() as connection:
            rows = connection.execute(query, params).fetchall()

        return [dict(row) for row in rows]

    def _list_selected_steps(
        self,
        campaign_id: str,
        selected_variant: str,
        include_email_steps: bool,
    ) -> list[dict[str, Any]]:
        channel_condition = ""

        if not include_email_steps:
            channel_condition = "AND channel = 'whatsapp'"

        with get_connection() as connection:
            rows = connection.execute(
                f'''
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
                  AND status = 'active'
                  AND (
                        message_variant IS NULL
                        OR message_variant = ?
                  )
                  {channel_condition}
                ORDER BY step_order ASC
                ''',
                (campaign_id, selected_variant),
            ).fetchall()

        return [dict(row) for row in rows]

    def _select_variant_for_lead(self, lead: dict[str, Any]) -> str:
        variants = ["V1", "V2", "V3"]
        key = str(lead.get("phone") or lead.get("lead_id"))
        digest = hashlib.sha256(key.encode("utf-8")).hexdigest()
        index = int(digest, 16) % len(variants)
        return variants[index]

    def _render_message_text(
        self,
        template: str,
        lead: dict[str, Any],
    ) -> str:
        name = str(lead.get("name") or "").strip()
        first_name = name.split()[0] if name else ""

        if first_name:
            return template.replace("{{nome}}", first_name).replace("{{Nome}}", first_name)

        text = template.replace("{{nome}}, ", "")
        text = text.replace("{{Nome}}, ", "")
        text = text.replace("{{nome}}", "")
        text = text.replace("{{Nome}}", "")
        text = text.replace("Fala, !", "Fala!")
        text = text.replace("Fala,  !", "Fala!")
        return text.strip()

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
""",
)

print("Bloco 7 aplicado com sucesso.")
print("Tabela criada: campaign_messages")
print("Rotas criadas:")
print("POST /campaigns/{campaign_id}/attach-leads")
print("GET /campaigns/{campaign_id}/messages")