import uuid

from sqlalchemy import JSON, Uuid
from sqlalchemy.dialects.postgresql import JSONB as _PGJSONB
from sqlalchemy.dialects.postgresql import UUID as _PGUUID

# Portable types: use the PostgreSQL-native type on PG, and a portable
# fallback on other dialects (e.g. SQLite used by the test suite).
JSONB = JSON().with_variant(_PGJSONB, "postgresql")


def UUID(as_uuid: bool = True):
    return Uuid(as_uuid=as_uuid).with_variant(_PGUUID(as_uuid=as_uuid), "postgresql")


def generate_uuid() -> uuid.UUID:
    return uuid.uuid4()