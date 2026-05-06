import hashlib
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
