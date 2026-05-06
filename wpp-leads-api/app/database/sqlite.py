import sqlite3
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
