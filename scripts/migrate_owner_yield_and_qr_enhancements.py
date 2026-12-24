import asyncio
import asyncpg
from app.config import settings


async def migrate():
    print(f"[migrate_yield_qr] Connecting to database: {settings.DB_NAME}")
    conn = await asyncpg.connect(
        host=settings.DB_HOST,
        port=settings.DB_PORT,
        user=settings.DB_USER,
        password=settings.DB_PASSWORD,
        database=settings.DB_NAME,
    )
    try:
        async with conn.transaction():
            await conn.execute(
                """
                ALTER TABLE owner_yield_distributions
                    ADD COLUMN IF NOT EXISTS management_fee_vat_amount NUMERIC(14,2) NOT NULL DEFAULT 0,
                    ADD COLUMN IF NOT EXISTS carried_forward_deficit NUMERIC(14,2) NOT NULL DEFAULT 0,
                    ADD COLUMN IF NOT EXISTS closing_deficit_balance NUMERIC(14,2) NOT NULL DEFAULT 0,
                    ADD COLUMN IF NOT EXISTS fee_invoice_id VARCHAR(64) REFERENCES invoices(invoice_id) ON DELETE SET NULL;

                ALTER TABLE rent_collections
                    ADD COLUMN IF NOT EXISTS settlement_distribution_id VARCHAR(64) REFERENCES owner_yield_distributions(distribution_id) ON DELETE SET NULL;

                ALTER TABLE maintenance_work_orders
                    ADD COLUMN IF NOT EXISTS settlement_distribution_id VARCHAR(64) REFERENCES owner_yield_distributions(distribution_id) ON DELETE SET NULL;

                CREATE INDEX IF NOT EXISTS idx_rent_collections_settlement ON rent_collections(settlement_distribution_id);
                CREATE INDEX IF NOT EXISTS idx_mwo_settlement ON maintenance_work_orders(settlement_distribution_id);
                """
            )
        print("[migrate_yield_qr] Schema migration completed successfully.")
    finally:
        await conn.close()


if __name__ == "__main__":
    asyncio.run(migrate())
