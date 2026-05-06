from typing import Any
from uuid import uuid4
from datetime import datetime, UTC

from app.database.sqlite import get_connection


class LeadsRepository:
    def create(self, data: dict[str, Any]) -> dict[str, Any]:
        lead = {
            "lead_id": str(uuid4()),
            "name": data.get("name"),
            "email": data.get("email"),
            "phone": data["phone"],
            "source": data.get("source"),
            "product_interest": data.get("product_interest"),
            "has_opt_in": bool(data.get("has_opt_in", False)),
            "opt_out": False,
            "created_at": datetime.now(UTC).isoformat(),
            "lead_date": data.get("lead_date"),
            "lead_time": data.get("lead_time"),
            "campaign_name": data.get("campaign_name"),
            "adset_name": data.get("adset_name"),
            "ad_name": data.get("ad_name"),
            "placement": data.get("placement"),
            "forms": data.get("forms"),
            "company_name": data.get("company_name"),
            "raw_payload": data.get("raw_payload"),
        }

        with get_connection() as connection:
            connection.execute(
                '''
                INSERT INTO leads (
                    lead_id,
                    name,
                    email,
                    phone,
                    source,
                    product_interest,
                    has_opt_in,
                    opt_out,
                    created_at,
                    lead_date,
                    lead_time,
                    campaign_name,
                    adset_name,
                    ad_name,
                    placement,
                    forms,
                    company_name,
                    raw_payload
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''',
                (
                    lead["lead_id"],
                    lead["name"],
                    lead["email"],
                    lead["phone"],
                    lead["source"],
                    lead["product_interest"],
                    int(lead["has_opt_in"]),
                    int(lead["opt_out"]),
                    lead["created_at"],
                    lead["lead_date"],
                    lead["lead_time"],
                    lead["campaign_name"],
                    lead["adset_name"],
                    lead["ad_name"],
                    lead["placement"],
                    lead["forms"],
                    lead["company_name"],
                    lead["raw_payload"],
                ),
            )
            connection.commit()

        return self._public_lead_dict(lead)

    def list_all(self) -> list[dict[str, Any]]:
        with get_connection() as connection:
            rows = connection.execute(
                '''
                SELECT
                    lead_id,
                    name,
                    email,
                    phone,
                    source,
                    product_interest,
                    has_opt_in,
                    opt_out,
                    created_at,
                    lead_date,
                    lead_time,
                    campaign_name,
                    adset_name,
                    ad_name,
                    placement,
                    forms,
                    company_name
                FROM leads
                ORDER BY created_at DESC
                '''
            ).fetchall()

        return [self._row_to_dict(row) for row in rows]

    def get_by_id(self, lead_id: str) -> dict[str, Any] | None:
        with get_connection() as connection:
            row = connection.execute(
                '''
                SELECT
                    lead_id,
                    name,
                    email,
                    phone,
                    source,
                    product_interest,
                    has_opt_in,
                    opt_out,
                    created_at,
                    lead_date,
                    lead_time,
                    campaign_name,
                    adset_name,
                    ad_name,
                    placement,
                    forms,
                    company_name
                FROM leads
                WHERE lead_id = ?
                ''',
                (lead_id,),
            ).fetchone()

        if row is None:
            return None

        return self._row_to_dict(row)

    def _row_to_dict(self, row: Any) -> dict[str, Any]:
        return {
            "lead_id": row["lead_id"],
            "name": row["name"],
            "email": row["email"],
            "phone": row["phone"],
            "source": row["source"],
            "product_interest": row["product_interest"],
            "has_opt_in": bool(row["has_opt_in"]),
            "opt_out": bool(row["opt_out"]),
            "created_at": row["created_at"],
            "lead_date": row["lead_date"],
            "lead_time": row["lead_time"],
            "campaign_name": row["campaign_name"],
            "adset_name": row["adset_name"],
            "ad_name": row["ad_name"],
            "placement": row["placement"],
            "forms": row["forms"],
            "company_name": row["company_name"],
        }

    def _public_lead_dict(self, lead: dict[str, Any]) -> dict[str, Any]:
        return {
            key: value
            for key, value in lead.items()
            if key != "raw_payload"
        }


leads_repository = LeadsRepository()
