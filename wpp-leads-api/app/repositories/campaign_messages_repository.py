from datetime import UTC, datetime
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
