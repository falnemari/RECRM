"""
Migration to add direct optional campaign_id and listing_id attribution columns on leads.
Enables single-entry lead capture from Ads & Marketing Campaigns and automatic CRM/Marketing sync.
"""
import asyncio
import os
from pathlib import Path
import asyncpg
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")


async def run_migration(db_name: str):
    conn = await asyncpg.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", "5432")),
        user=os.getenv("DB_USER", "postgres"),
        password=os.getenv("DB_PASSWORD", ""),
        database=db_name,
    )
    try:
        async with conn.transaction():
            await conn.execute("""
                ALTER TABLE leads
                    ADD COLUMN IF NOT EXISTS campaign_id VARCHAR REFERENCES campaigns(campaign_id) ON UPDATE CASCADE ON DELETE SET NULL,
                    ADD COLUMN IF NOT EXISTS listing_id VARCHAR REFERENCES listings(listing_id) ON UPDATE CASCADE ON DELETE SET NULL;
            """)
            await conn.execute("CREATE INDEX IF NOT EXISTS idx_leads_campaign_id ON leads (campaign_id);")
            await conn.execute("CREATE INDEX IF NOT EXISTS idx_leads_listing_id ON leads (listing_id);")

            # Backfill leads.campaign_id from existing campaign_leads rows when empty
            await conn.execute("""
                UPDATE leads l
                SET campaign_id = sub.campaign_id
                FROM (
                    SELECT DISTINCT ON (lead_id) lead_id, campaign_id
                    FROM campaign_leads
                    ORDER BY lead_id, captured_at DESC
                ) sub
                WHERE l.lead_id = sub.lead_id
                  AND l.campaign_id IS NULL;
            """)
        print(f"[{db_name}] Migrated leads table with campaign_id & listing_id attribution.")
    finally:
        await conn.close()


if __name__ == "__main__":
    target = os.getenv("DB_NAME", "re_db")
    asyncio.run(run_migration(target))
