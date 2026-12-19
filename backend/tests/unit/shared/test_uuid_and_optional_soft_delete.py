"""UUIDv7 generation plus composable entity/ORM mixins.

Phase 2 (``specs/079-phase2-async-core-outbox-worker`` task T021) deleted the
legacy generic ``app.shared.infrastructure.base_repository.BaseRepository``, so
the repository CRUD flows that used to live here are gone. The composable
mixins themselves are still production code, so the checks kept here operate on
the domain entity mixins, the ORM mixin column definitions, and direct
SQLAlchemy sessions (no shared base repository).
"""

import time
from uuid import UUID

import pytest
from sqlalchemy import Integer, String, create_engine, select
from sqlalchemy.orm import (
    DeclarativeBase,
    Mapped,
    Session,
    mapped_column,
    sessionmaker,
)

from app.shared.domain.base_entity import (
    BaseEntity,
    BaseUuidEntity,
    SoftDeleteEntityMixin,
)
from app.shared.domain.uuid_utils import uuid7
from app.shared.infrastructure.base_model import (
    SQLAlchemyIntPrimaryKeyMixin,
    SQLAlchemySoftDeleteMixin,
    SQLAlchemyTimestampMixin,
    SQLAlchemyTimestampOnlyMixin,
    SQLAlchemyUuidPrimaryKeyMixin,
)

# ==============================================================================
# In-Memory Test Models & Entities Setup
# ==============================================================================


class InMemoryBase(DeclarativeBase):
    pass


# Dummy User table to satisfy ForeignKey("users.id") in Audit mixin
class UserDummyModel(InMemoryBase):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(String, default="tester")


# 1. New Model: UUID PK, only timestamps (NO is_deleted, NO audit)
class TransientLogEntity(BaseUuidEntity):
    message: str


class TransientLogModel(
    SQLAlchemyUuidPrimaryKeyMixin,
    SQLAlchemyTimestampOnlyMixin,
    InMemoryBase,
):
    __tablename__ = "transient_logs"
    message: Mapped[str] = mapped_column(String)

    @classmethod
    def from_entity(cls, entity: TransientLogEntity) -> "TransientLogModel":
        return cls(id=entity.id, message=entity.message)

    def to_entity(self) -> TransientLogEntity:
        return TransientLogEntity(
            id=self.id,
            message=self.message,
            created_at=self.created_at,
            updated_at=self.updated_at,
        )


# 2. New Model: UUID PK, timestamps, AND soft-delete
class ProjectEntity(BaseUuidEntity, SoftDeleteEntityMixin):
    title: str


class ProjectModel(
    SQLAlchemyUuidPrimaryKeyMixin,
    SQLAlchemyTimestampOnlyMixin,
    SQLAlchemySoftDeleteMixin,
    InMemoryBase,
):
    __tablename__ = "test_projects"
    title: Mapped[str] = mapped_column(String)

    @classmethod
    def from_entity(cls, entity: ProjectEntity) -> "ProjectModel":
        return cls(id=entity.id, title=entity.title, is_deleted=entity.is_deleted)

    def to_entity(self) -> ProjectEntity:
        return ProjectEntity(
            id=self.id,
            title=self.title,
            is_deleted=self.is_deleted,
            created_at=self.created_at,
            updated_at=self.updated_at,
        )


# 3. Legacy Model: Int PK, legacy composite timestamp mixin (has is_deleted & audit)
class LegacyArticleEntity(BaseEntity):
    name: str


class LegacyArticleModel(
    SQLAlchemyIntPrimaryKeyMixin, SQLAlchemyTimestampMixin, InMemoryBase
):
    __tablename__ = "legacy_articles"
    name: Mapped[str] = mapped_column(String)

    @classmethod
    def from_entity(cls, entity: LegacyArticleEntity) -> "LegacyArticleModel":
        return cls(id=entity.id, name=entity.name, is_deleted=entity.is_deleted)

    def to_entity(self) -> LegacyArticleEntity:
        return LegacyArticleEntity(
            id=self.id,
            name=self.name,
            is_deleted=self.is_deleted,
            created_at=self.created_at,
            updated_at=self.updated_at,
            created_by=self.created_by,
            updated_by=self.updated_by,
        )


@pytest.fixture
def db_session():
    """In-memory SQLite session for exercising the ORM mixin column contracts."""
    engine = create_engine("sqlite:///:memory:")
    InMemoryBase.metadata.create_all(engine)
    with sessionmaker(bind=engine, expire_on_commit=False)() as session:
        yield session


# ==============================================================================
# Phase 1: UUIDv7 Generation Tests
# ==============================================================================


def test_uuid7_basic_properties():
    """Verify UUIDv7 adheres to RFC 9562 version and variant."""
    u = uuid7()
    assert isinstance(u, UUID)
    assert u.version == 7
    assert u.variant == "specified in RFC 4122"


def test_uuid7_monotonic_time_ordering():
    """Verify UUIDv7 generates sequentially ordered values across time."""
    uuids = []
    for _ in range(10):
        uuids.append(uuid7())
        time.sleep(0.002)

    for i in range(len(uuids) - 1):
        assert uuids[i] < uuids[i + 1]


def test_uuid7_timestamp_precision():
    """Verify extracted timestamp from 48 bits matches current system time."""
    now_ms = int(time.time() * 1000)
    u = uuid7()
    extracted_ms = (u.int >> 80) & 0xFFFFFFFFFFFF
    assert abs(now_ms - extracted_ms) < 1000


# ==============================================================================
# Phase 2: UUID primary key support (entity mixin + ORM mixin)
# ==============================================================================


def test_uuid_entity_defaults_to_uuid7_primary_key():
    """Domain entities built on ``BaseUuidEntity`` always own a UUIDv7 id."""
    entity = TransientLogEntity(message="System started")
    assert isinstance(entity.id, UUID)
    assert entity.id.version == 7


def test_uuid_primary_key_mixin_column_contract():
    """``SQLAlchemyUuidPrimaryKeyMixin`` declares a UUID primary key defaulting to uuid7."""
    id_column = TransientLogModel.__table__.columns["id"]
    assert id_column.primary_key is True
    assert id_column.default is not None
    generated = id_column.default.arg(None)
    assert isinstance(generated, UUID)
    assert generated.version == 7


def test_uuid_entity_and_model_round_trip(db_session: Session):
    """Verify adding and re-reading a row keeps the UUIDv7 primary key intact."""
    entity = TransientLogEntity(message="System started")
    model = TransientLogModel.from_entity(entity)
    db_session.add(model)
    db_session.flush()

    fetched = db_session.get(TransientLogModel, entity.id)
    assert fetched is not None
    assert fetched.id == entity.id
    assert fetched.message == "System started"
    assert fetched.to_entity().id == entity.id


# ==============================================================================
# Phase 3: Decoupled & optional soft-deletion
# ==============================================================================


def test_soft_delete_column_is_opt_in_per_model():
    """Models composed without ``SQLAlchemySoftDeleteMixin`` expose no ``is_deleted``."""
    assert "is_deleted" not in TransientLogModel.__table__.columns
    assert "is_deleted" in ProjectModel.__table__.columns

    log_columns = {column.name for column in TransientLogModel.__table__.columns}
    assert {"created_at", "updated_at"} <= log_columns

    project_columns = {column.name for column in ProjectModel.__table__.columns}
    assert {"created_at", "updated_at", "is_deleted"} <= project_columns


def test_model_without_soft_delete_supports_hard_delete(db_session: Session):
    """A model without ``is_deleted`` is removed physically by ``Session.delete``."""
    log1 = TransientLogModel.from_entity(TransientLogEntity(message="log 1"))
    log2 = TransientLogModel.from_entity(TransientLogEntity(message="log 2"))
    db_session.add_all([log1, log2])
    db_session.flush()

    assert len(db_session.scalars(select(TransientLogModel)).all()) == 2

    db_session.delete(log1)
    db_session.flush()

    assert db_session.get(TransientLogModel, log1.id) is None
    remaining = db_session.scalars(select(TransientLogModel)).all()
    assert len(remaining) == 1
    assert remaining[0].id == log2.id


def test_model_with_soft_delete_lifecycle(db_session: Session):
    """Models opting into ``SQLAlchemySoftDeleteMixin`` round-trip the flag."""
    project = ProjectModel.from_entity(ProjectEntity(title="AI Platform"))
    db_session.add(project)
    db_session.flush()

    stored = db_session.get(ProjectModel, project.id)
    assert stored is not None
    assert stored.is_deleted is False

    stored.is_deleted = True
    db_session.flush()
    assert db_session.get(ProjectModel, project.id).is_deleted is True

    visible = db_session.scalars(
        select(ProjectModel).where(ProjectModel.is_deleted.is_(False))
    ).all()
    assert visible == []

    stored.is_deleted = False
    db_session.flush()
    assert (
        db_session.scalars(
            select(ProjectModel).where(ProjectModel.is_deleted.is_(False))
        ).all()
        == [stored]
    )

    db_session.delete(stored)
    db_session.flush()
    assert db_session.get(ProjectModel, project.id) is None


# ==============================================================================
# Phase 4: Backward compatibility for legacy models
# ==============================================================================


def test_legacy_model_backward_compatibility(db_session: Session):
    """Legacy int-PK models on the composite timestamp mixin keep audit + soft-delete."""
    columns = LegacyArticleModel.__table__.columns
    assert columns["id"].primary_key is True
    assert "is_deleted" in columns
    assert "created_by" in columns
    assert "updated_by" in columns

    model = LegacyArticleModel.from_entity(LegacyArticleEntity(name="Old Post"))
    db_session.add(model)
    db_session.flush()

    assert isinstance(model.id, int)
    assert model.is_deleted is False

    model.is_deleted = True
    db_session.flush()

    entity = model.to_entity()
    assert entity.id == model.id
    assert entity.is_deleted is True

    active = db_session.scalars(
        select(LegacyArticleModel).where(LegacyArticleModel.is_deleted.is_(False))
    ).all()
    assert active == []

    deleted = db_session.scalars(
        select(LegacyArticleModel).where(LegacyArticleModel.is_deleted.is_(True))
    ).all()
    assert [row.id for row in deleted] == [model.id]
