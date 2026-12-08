import asyncio
from functools import wraps
import asyncpg
from typing import AsyncGenerator, Optional
import logging
from app.config import settings
from app.schemas.common import current_actor_id

logger = logging.getLogger("recrm.database")

pool: Optional[asyncpg.Pool] = None


def retry_on_deadlock(max_attempts: int = 3, base_delay: float = 0.08):
    """Retries async DB operations on PostgreSQL DeadlockDetectedError / SerializationError."""
    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            for attempt in range(max_attempts):
                try:
                    return await func(*args, **kwargs)
                except (asyncpg.DeadlockDetectedError, asyncpg.SerializationError):
                    if attempt == max_attempts - 1:
                        raise
                    await asyncio.sleep(base_delay * (2 ** attempt))
        return wrapper
    return decorator

async def init_db_pool() -> asyncpg.Pool:
    global pool
    try:
        pool = await asyncpg.create_pool(
            user=settings.DB_USER,
            password=settings.DB_PASSWORD,
            host=settings.DB_HOST,
            port=settings.DB_PORT,
            database=settings.DB_NAME,
            min_size=2,
            max_size=20,
            command_timeout=60,
        )
        logger.info("PostgreSQL asyncpg connection pool initialized successfully.")
        return pool
    except Exception as e:
        logger.error(f"Failed to initialize PostgreSQL pool: {e}")
        raise

async def close_db_pool() -> None:
    global pool
    if pool:
        await pool.close()
        logger.info("PostgreSQL asyncpg connection pool closed.")

async def get_db() -> AsyncGenerator[asyncpg.Connection, None]:
    """Dependency that yields a database connection from the pool and propagates actor context."""
    if pool is None:
        raise RuntimeError("Database connection pool is not initialized")
    async with pool.acquire() as conn:
        actor = current_actor_id.get()
        try:
            await conn.execute("SELECT set_config('app.current_user_id', $1, false)", actor or "")
        except Exception:
            pass
        yield conn

async def get_next_id(conn: asyncpg.Connection, table_name: str, prefix: str) -> str:
    """Generate next sequential ID for table using PostgreSQL sequence, e.g. customer-125."""
    seq_name = f"seq_{table_name}_id"
    val = await conn.fetchval(f"SELECT nextval('{seq_name}')")
    return f"{prefix}-{val}"


