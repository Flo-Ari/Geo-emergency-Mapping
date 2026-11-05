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
