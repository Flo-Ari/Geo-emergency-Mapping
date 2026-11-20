from datetime import datetime
from sqlalchemy import String, Integer, DateTime, ForeignKey, func, UniqueConstraint, Text, BigInteger, LargeBinary
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.dialects.postgresql import JSONB
from geoalchemy2 import Geometry


class Base(DeclarativeBase):
    pass


class Dataset(Base):
    __tablename__ = 'datasets'
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    source: Mapped[str] = mapped_column(String(500))
    checksum: Mapped[str] = mapped_column(String(64), unique=True)
    srid: Mapped[int] = mapped_column(Integer, default=4326)
    feature_count: Mapped[int] = mapped_column(Integer)
    imported_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class POI(Base):
    __tablename__ = 'pois'
    id: Mapped[int] = mapped_column(primary_key=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey('datasets.id'), index=True)
    name: Mapped[str] = mapped_column(String(200))
    category: Mapped[str] = mapped_column(String(80), index=True)
    properties: Mapped[dict] = mapped_column(JSONB, default=dict)
    geom: Mapped[object] = mapped_column(Geometry('POINT', srid=4326, spatial_index=True))


class FetchArtifact(Base):
    __tablename__ = 'fetch_artifacts'
    __table_args__ = (UniqueConstraint('job_id', 'name', name='uq_fetch_artifact'),)
    id: Mapped[int] = mapped_column(primary_key=True)
    job_id: Mapped[str] = mapped_column(String(64))
    name: Mapped[str] = mapped_column(Text)
    bytes: Mapped[int] = mapped_column(BigInteger)
    sha256: Mapped[str] = mapped_column(String(64))
    saved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class FetchArtifactChunk(Base):
    __tablename__ = 'fetch_artifact_chunks'
    artifact_id: Mapped[int] = mapped_column(ForeignKey('fetch_artifacts.id', ondelete='CASCADE'), primary_key=True)
    sequence: Mapped[int] = mapped_column(primary_key=True)
    content: Mapped[bytes] = mapped_column(LargeBinary)


class WorkspaceData(Base):
    __tablename__ = 'workspace_data'
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    source: Mapped[str] = mapped_column(String(500))
    checksum: Mapped[str] = mapped_column(String(64), unique=True)
    payload: Mapped[dict] = mapped_column(JSONB, deferred=True)
    meta: Mapped[dict] = mapped_column(JSONB, default=dict, server_default='{}')
    imported_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class SpatialIndexState(Base):
    __tablename__ = 'layer_spatial_indexes'
    key: Mapped[str] = mapped_column(String(120),primary_key=True)
    signature: Mapped[str] = mapped_column(String(160))


class LayerFeature(Base):
    __tablename__ = 'layer_features'
    source: Mapped[str] = mapped_column(String(120),primary_key=True)
    feature_id: Mapped[int] = mapped_column(primary_key=True)
    properties: Mapped[dict] = mapped_column(JSONB)
    geom: Mapped[object] = mapped_column(Geometry('GEOMETRY',srid=4326,spatial_index=True))


class ExternalResource(Base):
    __tablename__ = 'external_resources'
    id: Mapped[int] = mapped_column(primary_key=True)
    key: Mapped[str] = mapped_column(String(120), unique=True)
    name: Mapped[str] = mapped_column(String(200))
    importer: Mapped[str] = mapped_column(String(120))
    resource_type: Mapped[str] = mapped_column(String(30))
    origin: Mapped[str] = mapped_column(String(30), index=True)
    content: Mapped[str] = mapped_column(Text, default='')
    category: Mapped[str] = mapped_column(String(30), default='damage')
    location: Mapped[dict] = mapped_column(JSONB, default=dict)
    meta: Mapped[dict] = mapped_column(JSONB, default=dict)
    layer_id: Mapped[int | None] = mapped_column(ForeignKey('workspace_data.id'), nullable=True)
    discovered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    imported_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class UserAccount(Base):
    __tablename__ = 'user_accounts'
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str | None] = mapped_column(String(80),unique=True,nullable=True)
    password_hash: Mapped[str | None] = mapped_column(Text,nullable=True)
    device_hash: Mapped[str | None] = mapped_column(String(64),unique=True,nullable=True)
    active_model_id: Mapped[int | None] = mapped_column(Integer,nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True),server_default=func.now())


class UserLogin(Base):
    __tablename__ = 'user_logins'
    token_hash: Mapped[str] = mapped_column(String(64),primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey('user_accounts.id',ondelete='CASCADE'),index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True),server_default=func.now())


class UserModel(Base):
    __tablename__ = 'user_models'
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey('user_accounts.id',ondelete='CASCADE'),index=True)
    base_url: Mapped[str] = mapped_column(String(500))
    model: Mapped[str] = mapped_column(String(160))
    provider: Mapped[str] = mapped_column(String(40))
    protocol: Mapped[str] = mapped_column(String(20))
    encrypted_key: Mapped[str] = mapped_column(Text)
    send_reasoning: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True),server_default=func.now())


class PlatformTask(Base):
    __tablename__='platform_tasks'
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey('user_accounts.id',ondelete='CASCADE'),index=True)
    action: Mapped[str] = mapped_column(String(80))
    status: Mapped[str] = mapped_column(String(20),default='pending')
    arguments: Mapped[dict] = mapped_column(JSONB,default=dict)
    result: Mapped[dict] = mapped_column(JSONB,default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True),server_default=func.now())
