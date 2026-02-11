from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.config import get_settings

settings = get_settings()

engine = create_async_engine(settings.DATABASE_URL, echo=False)
async_session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


async def get_db() -> AsyncSession:
    async with async_session() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


async def init_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

        # 기존 DB 마이그레이션: cafe_accounts에 writer_id 컬럼 추가
        from sqlalchemy import text
        try:
            result = await conn.execute(text("PRAGMA table_info(cafe_accounts)"))
            columns = [row[1] for row in result]
            if "writer_id" not in columns:
                await conn.execute(
                    text("ALTER TABLE cafe_accounts ADD COLUMN writer_id VARCHAR(100) DEFAULT NULL")
                )
        except Exception:
            pass  # 테이블이 아직 없는 경우 무시 (create_all로 생성됨)
