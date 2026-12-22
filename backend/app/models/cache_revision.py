from sqlalchemy import BigInteger, Column, Integer, String, Table

from app.db.base import Base


cache_revisions = Table(
    "schoolix_cache_revisions", Base.metadata,
    Column("organization_id", Integer, primary_key=True),
    Column("scope", String(32), primary_key=True),
    Column("revision", String(36), nullable=False),
    Column("transaction_id", BigInteger, nullable=False),
)
