"""
maḥṣūl — Complete PostgreSQL database models
All tables use UUID PKs, timestamptz, FK constraints, indexes.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import (
    BigInteger, Boolean, CheckConstraint, Column, DateTime, Float,
    ForeignKey, Index, Integer, Numeric, String, Text, UniqueConstraint,
    JSON, Enum as SAEnum
)
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship, mapped_column, Mapped
from sqlalchemy.sql import func

from app.database.connection import Base


def _uuid() -> str:
    return str(uuid.uuid4())


def _now() -> datetime:
    return datetime.now(timezone.utc)


# ============================================================
# ENUMS
# ============================================================

import enum


class SystemType(str, enum.Enum):
    hydroponics = "hydroponics"
    aeroponics = "aeroponics"
    unknown = "unknown"


class SystemSubtype(str, enum.Enum):
    nft = "nft"
    dwc = "dwc"
    ebb_flow = "ebb_flow"
    drip = "drip"
    wick = "wick"
    high_pressure_aeroponics = "high_pressure_aeroponics"
    low_pressure_aeroponics = "low_pressure_aeroponics"
    fogponics = "fogponics"
    other = "other"


class WaterSourceType(str, enum.Enum):
    groundwater = "groundwater"
    municipal = "municipal"
    desalinated = "desalinated"
    ro_treated = "ro_treated"
    recycled = "recycled"
    rainwater = "rainwater"
    other = "other"
    unknown = "unknown"


class AppRole(str, enum.Enum):
    farmer = "farmer"
    researcher = "researcher"
    administrator = "administrator"


class DataMode(str, enum.Enum):
    live = "live"
    research = "research"
    synthetic = "synthetic"


class QualityState(str, enum.Enum):
    confirmed = "confirmed"
    suspect = "suspect"
    missing = "missing"
    imputed = "imputed"
    stale = "stale"


class SourceType(str, enum.Enum):
    measured = "measured"
    reported = "reported"
    ocr = "ocr"
    weather = "weather"
    estimated = "estimated"
    research = "research"
    synthetic = "synthetic"


class AnalyticsStatus(str, enum.Enum):
    ok = "ok"
    provisional = "provisional"
    insufficient_data = "insufficient_data"
    out_of_domain = "out_of_domain"
    reference_estimate = "reference_estimate"
    illustrative_simulation = "illustrative_simulation"
    unavailable = "unavailable"


class AlertSeverity(str, enum.Enum):
    stable = "stable"
    attention = "attention"
    high = "high"
    critical = "critical"
    unknown = "unknown"


class CycleStatus(str, enum.Enum):
    active = "active"
    completed = "completed"
    cancelled = "cancelled"


class MediaKind(str, enum.Enum):
    crop_photo = "crop_photo"
    meter_photo = "meter_photo"
    voice_recording = "voice_recording"
    csv_upload = "csv_upload"
    other = "other"


class ImportStatus(str, enum.Enum):
    pending = "pending"
    preview = "preview"
    mapping = "mapping"
    confirmed = "confirmed"
    imported = "imported"
    failed = "failed"


class InterventionStatus(str, enum.Enum):
    applied = "applied"
    dismissed = "dismissed"
    not_possible = "not_possible"
    pending = "pending"


# ============================================================
# USER MANAGEMENT
# ============================================================

class Profile(Base):
    __tablename__ = "profiles"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    firebase_uid: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    full_name: Mapped[Optional[str]] = mapped_column(String(255))
    email: Mapped[Optional[str]] = mapped_column(String(320), index=True)
    preferred_language: Mapped[str] = mapped_column(String(10), default="en")
    role: Mapped[str] = mapped_column(
        SAEnum(AppRole, name="app_role"), default=AppRole.farmer, nullable=False
    )
    country: Mapped[Optional[str]] = mapped_column(String(100))
    region: Mapped[Optional[str]] = mapped_column(String(200))
    city: Mapped[Optional[str]] = mapped_column(String(200))
    timezone: Mapped[str] = mapped_column(String(64), default="Asia/Riyadh")
    email_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    consent_data_use: Mapped[bool] = mapped_column(Boolean, default=False)
    consent_model_training: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)

    # Relationships
    farms_owned: Mapped[list["Farm"]] = relationship("Farm", back_populates="owner", foreign_keys="Farm.owner_id")
    farm_memberships: Mapped[list["FarmMember"]] = relationship("FarmMember", back_populates="user")


class UserPreferences(Base):
    __tablename__ = "user_preferences"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(UUID(as_uuid=False), ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False, unique=True)
    preferred_units: Mapped[str] = mapped_column(String(10), default="metric")  # metric | imperial
    dashboard_layout: Mapped[Optional[dict]] = mapped_column(JSONB)
    notification_prefs: Mapped[Optional[dict]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)


# ============================================================
# FARM MANAGEMENT
# ============================================================

class Farm(Base):
    __tablename__ = "farms"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    owner_id: Mapped[str] = mapped_column(UUID(as_uuid=False), ForeignKey("profiles.id", ondelete="RESTRICT"), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    country: Mapped[str] = mapped_column(String(100), default="SA")
    region: Mapped[Optional[str]] = mapped_column(String(200))
    city: Mapped[Optional[str]] = mapped_column(String(200))
    latitude: Mapped[Optional[float]] = mapped_column(Numeric(10, 7))
    longitude: Mapped[Optional[float]] = mapped_column(Numeric(10, 7))
    location_id: Mapped[Optional[str]] = mapped_column(UUID(as_uuid=False), ForeignKey("regional_locations.id"), nullable=True)
    timezone: Mapped[str] = mapped_column(String(64), default="Asia/Riyadh")
    system_type: Mapped[str] = mapped_column(SAEnum(SystemType, name="system_type"), default=SystemType.hydroponics)
    system_subtype: Mapped[Optional[str]] = mapped_column(SAEnum(SystemSubtype, name="system_subtype"))
    water_source_type: Mapped[str] = mapped_column(SAEnum(WaterSourceType, name="water_source_type"), default=WaterSourceType.unknown)
    water_treatment: Mapped[Optional[str]] = mapped_column(String(255))
    capacity_l: Mapped[Optional[float]] = mapped_column(Numeric(12, 2), CheckConstraint("capacity_l > 0"))
    area_m2: Mapped[Optional[float]] = mapped_column(Numeric(10, 2))
    water_price_per_l: Mapped[Optional[float]] = mapped_column(Numeric(10, 6))
    currency: Mapped[str] = mapped_column(String(3), default="SAR")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)

    # Relationships
    owner: Mapped["Profile"] = relationship("Profile", back_populates="farms_owned", foreign_keys=[owner_id])
    members: Mapped[list["FarmMember"]] = relationship("FarmMember", back_populates="farm")
    zones: Mapped[list["Zone"]] = relationship("Zone", back_populates="farm")
    crop_cycles: Mapped[list["CropCycle"]] = relationship("CropCycle", back_populates="farm")

    __table_args__ = (
        Index("ix_farms_owner_id", "owner_id"),
        CheckConstraint("latitude >= -90 AND latitude <= 90", name="ck_farms_latitude"),
        CheckConstraint("longitude >= -180 AND longitude <= 180", name="ck_farms_longitude"),
    )


class FarmMember(Base):
    __tablename__ = "farm_members"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    farm_id: Mapped[str] = mapped_column(UUID(as_uuid=False), ForeignKey("farms.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[str] = mapped_column(UUID(as_uuid=False), ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False)
    role: Mapped[str] = mapped_column(String(50), default="member")  # owner, admin, member, viewer
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    farm: Mapped["Farm"] = relationship("Farm", back_populates="members")
    user: Mapped["Profile"] = relationship("Profile", back_populates="farm_memberships")

    __table_args__ = (
        UniqueConstraint("farm_id", "user_id", name="uq_farm_members"),
        Index("ix_farm_members_user_id", "user_id"),
        Index("ix_farm_members_farm_id", "farm_id"),
    )


class Zone(Base):
    __tablename__ = "zones"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    farm_id: Mapped[str] = mapped_column(UUID(as_uuid=False), ForeignKey("farms.id", ondelete="CASCADE"), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    reservoir_capacity_l: Mapped[Optional[float]] = mapped_column(Numeric(12, 2))
    area_m2: Mapped[Optional[float]] = mapped_column(Numeric(10, 2))
    system_type: Mapped[Optional[str]] = mapped_column(SAEnum(SystemType, name="system_type"))
    system_subtype: Mapped[Optional[str]] = mapped_column(SAEnum(SystemSubtype, name="system_subtype"))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)

    farm: Mapped["Farm"] = relationship("Farm", back_populates="zones")

    __table_args__ = (
        Index("ix_zones_farm_id", "farm_id"),
    )


# ============================================================
# CROP MANAGEMENT
# ============================================================

class CropProfile(Base):
    """Reference crop requirements — immutable revisions."""
    __tablename__ = "crop_profiles"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    crop: Mapped[str] = mapped_column(String(100), nullable=False)
    cultivar: Mapped[Optional[str]] = mapped_column(String(100))
    system_type: Mapped[Optional[str]] = mapped_column(SAEnum(SystemType, name="system_type"))
    stage: Mapped[Optional[str]] = mapped_column(String(100))
    parameter: Mapped[str] = mapped_column(String(100), nullable=False)
    min_value: Mapped[Optional[float]] = mapped_column(Numeric(12, 4))
    target_value: Mapped[Optional[float]] = mapped_column(Numeric(12, 4))
    max_value: Mapped[Optional[float]] = mapped_column(Numeric(12, 4))
    unit: Mapped[str] = mapped_column(String(50))
    source_url: Mapped[Optional[str]] = mapped_column(Text)
    source_note: Mapped[Optional[str]] = mapped_column(Text)
    revision: Mapped[int] = mapped_column(Integer, default=1)
    verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    __table_args__ = (
        Index("ix_crop_profiles_crop_system", "crop", "system_type"),
    )


class CropCycle(Base):
    __tablename__ = "crop_cycles"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    farm_id: Mapped[str] = mapped_column(UUID(as_uuid=False), ForeignKey("farms.id", ondelete="CASCADE"), nullable=False)
    zone_id: Mapped[Optional[str]] = mapped_column(UUID(as_uuid=False), ForeignKey("zones.id", ondelete="SET NULL"))
    crop: Mapped[str] = mapped_column(String(100), nullable=False)
    cultivar: Mapped[Optional[str]] = mapped_column(String(100))
    plant_count: Mapped[Optional[int]] = mapped_column(Integer, CheckConstraint("plant_count > 0"))
    planted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    transplant_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    expected_harvest_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(SAEnum(CycleStatus, name="cycle_status"), default=CycleStatus.active)
    profile_revision: Mapped[Optional[int]] = mapped_column(Integer)
    user_confirmed_stage: Mapped[Optional[str]] = mapped_column(String(100))
    notes: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)

    farm: Mapped["Farm"] = relationship("Farm", back_populates="crop_cycles")
    observations: Mapped[list["Observation"]] = relationship("Observation", back_populates="cycle")
    growth_measurements: Mapped[list["GrowthMeasurement"]] = relationship("GrowthMeasurement", back_populates="cycle")
    harvests: Mapped[list["Harvest"]] = relationship("Harvest", back_populates="cycle")

    __table_args__ = (
        Index("ix_crop_cycles_farm_id_status", "farm_id", "status"),
    )


# ============================================================
# OBSERVATIONS & RESOURCE EVENTS
# ============================================================

class ObservationDraft(Base):
    """Unconfirmed extracted observations — not used in analytics."""
    __tablename__ = "observation_drafts"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    farm_id: Mapped[str] = mapped_column(UUID(as_uuid=False), ForeignKey("farms.id", ondelete="CASCADE"), nullable=False)
    cycle_id: Mapped[Optional[str]] = mapped_column(UUID(as_uuid=False), ForeignKey("crop_cycles.id", ondelete="SET NULL"))
    raw_message_id: Mapped[Optional[str]] = mapped_column(UUID(as_uuid=False))
    extraction_json: Mapped[Optional[dict]] = mapped_column(JSONB)
    review_state: Mapped[str] = mapped_column(String(50), default="pending")
    validation_errors: Mapped[Optional[dict]] = mapped_column(JSONB)
    idempotency_key: Mapped[Optional[str]] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)

    __table_args__ = (
        UniqueConstraint("farm_id", "idempotency_key", name="uq_drafts_idempotency"),
        Index("ix_drafts_farm_id", "farm_id"),
    )


class Observation(Base):
    """Confirmed single-parameter measurements."""
    __tablename__ = "observations"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    farm_id: Mapped[str] = mapped_column(UUID(as_uuid=False), ForeignKey("farms.id", ondelete="CASCADE"), nullable=False)
    cycle_id: Mapped[Optional[str]] = mapped_column(UUID(as_uuid=False), ForeignKey("crop_cycles.id", ondelete="SET NULL"))
    zone_id: Mapped[Optional[str]] = mapped_column(UUID(as_uuid=False), ForeignKey("zones.id", ondelete="SET NULL"))
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    parameter: Mapped[str] = mapped_column(String(100), nullable=False)
    value_num: Mapped[Optional[float]] = mapped_column(Numeric(18, 6))
    value_text: Mapped[Optional[str]] = mapped_column(Text)
    unit: Mapped[Optional[str]] = mapped_column(String(50))
    scope: Mapped[Optional[str]] = mapped_column(String(100))  # reservoir, indoor_air, outdoor, etc.
    source_type: Mapped[str] = mapped_column(SAEnum(SourceType, name="source_type"), default=SourceType.reported)
    source_ref: Mapped[Optional[str]] = mapped_column(String(255))
    quality_state: Mapped[str] = mapped_column(SAEnum(QualityState, name="quality_state"), default=QualityState.confirmed)
    data_mode: Mapped[str] = mapped_column(SAEnum(DataMode, name="data_mode"), default=DataMode.live)
    original_value: Mapped[Optional[float]] = mapped_column(Numeric(18, 6))
    original_unit: Mapped[Optional[str]] = mapped_column(String(50))
    confirmed_by: Mapped[Optional[str]] = mapped_column(UUID(as_uuid=False))
    supersedes_id: Mapped[Optional[str]] = mapped_column(UUID(as_uuid=False), ForeignKey("observations.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    cycle: Mapped[Optional["CropCycle"]] = relationship("CropCycle", back_populates="observations")

    __table_args__ = (
        Index("ix_obs_farm_cycle_at_param", "farm_id", "cycle_id", "observed_at", "parameter"),
        Index("ix_obs_farm_at", "farm_id", "observed_at"),
    )


class ResourceEvent(Base):
    """Water additions, discharges, nutrient additions, etc."""
    __tablename__ = "resource_events"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    farm_id: Mapped[str] = mapped_column(UUID(as_uuid=False), ForeignKey("farms.id", ondelete="CASCADE"), nullable=False)
    cycle_id: Mapped[Optional[str]] = mapped_column(UUID(as_uuid=False), ForeignKey("crop_cycles.id", ondelete="SET NULL"))
    zone_id: Mapped[Optional[str]] = mapped_column(UUID(as_uuid=False), ForeignKey("zones.id", ondelete="SET NULL"))
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    event_type: Mapped[str] = mapped_column(String(100), nullable=False)  # water_added, water_discharged, water_recovered, nutrient_added
    volume_l: Mapped[Optional[float]] = mapped_column(Numeric(12, 3), CheckConstraint("volume_l >= 0"))
    mass_g: Mapped[Optional[float]] = mapped_column(Numeric(12, 3), CheckConstraint("mass_g >= 0"))
    element: Mapped[Optional[str]] = mapped_column(String(50))
    product_name: Mapped[Optional[str]] = mapped_column(String(255))
    cost: Mapped[Optional[float]] = mapped_column(Numeric(12, 4))
    currency: Mapped[str] = mapped_column(String(3), default="SAR")
    source_ref: Mapped[Optional[str]] = mapped_column(String(255))
    data_mode: Mapped[str] = mapped_column(SAEnum(DataMode, name="data_mode"), default=DataMode.live)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    __table_args__ = (
        Index("ix_resource_events_farm_occurred", "farm_id", "occurred_at"),
    )


class GrowthMeasurement(Base):
    __tablename__ = "growth_measurements"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    cycle_id: Mapped[str] = mapped_column(UUID(as_uuid=False), ForeignKey("crop_cycles.id", ondelete="CASCADE"), nullable=False)
    plant_or_sample_id: Mapped[Optional[str]] = mapped_column(String(100))
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    biomass_g: Mapped[Optional[float]] = mapped_column(Numeric(12, 3))
    plant_height_cm: Mapped[Optional[float]] = mapped_column(Numeric(8, 2))
    canopy_area_cm2: Mapped[Optional[float]] = mapped_column(Numeric(10, 2))
    leaf_count: Mapped[Optional[int]] = mapped_column(Integer)
    image_ref: Mapped[Optional[str]] = mapped_column(String(255))
    measured_or_estimated: Mapped[str] = mapped_column(String(20), default="measured")
    data_mode: Mapped[str] = mapped_column(SAEnum(DataMode, name="data_mode"), default=DataMode.live)
    notes: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    cycle: Mapped["CropCycle"] = relationship("CropCycle", back_populates="growth_measurements")

    __table_args__ = (
        Index("ix_growth_cycle_at", "cycle_id", "observed_at"),
    )


class Harvest(Base):
    __tablename__ = "harvests"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    cycle_id: Mapped[str] = mapped_column(UUID(as_uuid=False), ForeignKey("crop_cycles.id", ondelete="CASCADE"), nullable=False)
    farm_id: Mapped[str] = mapped_column(UUID(as_uuid=False), ForeignKey("farms.id", ondelete="CASCADE"), nullable=False)
    harvested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    marketable_kg: Mapped[Optional[float]] = mapped_column(Numeric(10, 3), CheckConstraint("marketable_kg >= 0"))
    total_kg: Mapped[Optional[float]] = mapped_column(Numeric(10, 3), CheckConstraint("total_kg >= 0"))
    harvested_count: Mapped[Optional[int]] = mapped_column(Integer, CheckConstraint("harvested_count >= 0"))
    scope: Mapped[Optional[str]] = mapped_column(String(100))
    source_ref: Mapped[Optional[str]] = mapped_column(String(255))
    data_mode: Mapped[str] = mapped_column(SAEnum(DataMode, name="data_mode"), default=DataMode.live)
    notes: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    cycle: Mapped["CropCycle"] = relationship("CropCycle", back_populates="harvests")

    __table_args__ = (
        Index("ix_harvests_cycle_id", "cycle_id"),
        Index("ix_harvests_farm_id", "farm_id"),
    )


# ============================================================
# REGIONAL INTELLIGENCE
# ============================================================

class Region(Base):
    __tablename__ = "regions"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    name_ar: Mapped[Optional[str]] = mapped_column(String(255))
    country: Mapped[str] = mapped_column(String(10), default="SA")
    admin_code: Mapped[Optional[str]] = mapped_column(String(50))
    geometry_ref: Mapped[Optional[str]] = mapped_column(Text)  # path to GeoJSON file
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    locations: Mapped[list["RegionalLocation"]] = relationship("RegionalLocation", back_populates="region")


class RegionalLocation(Base):
    __tablename__ = "regional_locations"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    region_id: Mapped[Optional[str]] = mapped_column(UUID(as_uuid=False), ForeignKey("regions.id", ondelete="SET NULL"))
    city: Mapped[str] = mapped_column(String(255), nullable=False)
    city_ar: Mapped[Optional[str]] = mapped_column(String(255))
    country: Mapped[str] = mapped_column(String(10), default="SA")
    latitude: Mapped[float] = mapped_column(Numeric(10, 7), nullable=False)
    longitude: Mapped[float] = mapped_column(Numeric(10, 7), nullable=False)
    elevation_m: Mapped[Optional[float]] = mapped_column(Numeric(8, 2))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    region: Mapped[Optional["Region"]] = relationship("Region", back_populates="locations")
    climate_obs: Mapped[list["RegionalClimate"]] = relationship("RegionalClimate", back_populates="location")
    air_quality_obs: Mapped[list["RegionalAirQuality"]] = relationship("RegionalAirQuality", back_populates="location")
    water_profiles: Mapped[list["WaterSourceProfile"]] = relationship("WaterSourceProfile", back_populates="location")


class RegionalClimate(Base):
    """Daily/monthly climate observations for Saudi locations."""
    __tablename__ = "regional_climate"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    location_id: Mapped[str] = mapped_column(UUID(as_uuid=False), ForeignKey("regional_locations.id", ondelete="CASCADE"), nullable=False)
    source_id: Mapped[Optional[str]] = mapped_column(UUID(as_uuid=False), ForeignKey("dataset_registry.id"))
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    metric: Mapped[str] = mapped_column(String(100), nullable=False)
    value: Mapped[Optional[float]] = mapped_column(Numeric(18, 6))
    unit: Mapped[str] = mapped_column(String(50))
    quality: Mapped[str] = mapped_column(SAEnum(QualityState, name="quality_state"), default=QualityState.confirmed)
    data_mode: Mapped[str] = mapped_column(SAEnum(DataMode, name="data_mode"), default=DataMode.research)

    location: Mapped["RegionalLocation"] = relationship("RegionalLocation", back_populates="climate_obs")

    __table_args__ = (
        Index("ix_regional_climate_loc_at_metric", "location_id", "at", "metric"),
        UniqueConstraint("location_id", "source_id", "at", "metric", name="uq_regional_climate"),
    )


class RegionalAirQuality(Base):
    """Air quality observations."""
    __tablename__ = "regional_air_quality"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    location_id: Mapped[str] = mapped_column(UUID(as_uuid=False), ForeignKey("regional_locations.id", ondelete="CASCADE"), nullable=False)
    source_id: Mapped[Optional[str]] = mapped_column(UUID(as_uuid=False), ForeignKey("dataset_registry.id"))
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    metric: Mapped[str] = mapped_column(String(100), nullable=False)  # pm25, pm10, ozone, no2, so2, aod
    value: Mapped[Optional[float]] = mapped_column(Numeric(18, 6))
    unit: Mapped[str] = mapped_column(String(50))
    quality: Mapped[str] = mapped_column(SAEnum(QualityState, name="quality_state"), default=QualityState.confirmed)

    location: Mapped["RegionalLocation"] = relationship("RegionalLocation", back_populates="air_quality_obs")

    __table_args__ = (
        Index("ix_regional_aq_loc_at", "location_id", "at"),
    )


class WaterSourceProfile(Base):
    """Regional water chemistry research data."""
    __tablename__ = "water_source_profiles"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    location_id: Mapped[str] = mapped_column(UUID(as_uuid=False), ForeignKey("regional_locations.id", ondelete="CASCADE"), nullable=False)
    source_id: Mapped[Optional[str]] = mapped_column(UUID(as_uuid=False), ForeignKey("dataset_registry.id"))
    source_type: Mapped[str] = mapped_column(SAEnum(WaterSourceType, name="water_source_type"))
    sample_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    parameter: Mapped[str] = mapped_column(String(100), nullable=False)
    min_value: Mapped[Optional[float]] = mapped_column(Numeric(18, 6))
    max_value: Mapped[Optional[float]] = mapped_column(Numeric(18, 6))
    value: Mapped[Optional[float]] = mapped_column(Numeric(18, 6))
    unit: Mapped[str] = mapped_column(String(50))
    sample_count: Mapped[Optional[int]] = mapped_column(Integer)
    basis: Mapped[Optional[str]] = mapped_column(String(100))  # e.g. "as CaCO3"
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    location: Mapped["RegionalLocation"] = relationship("RegionalLocation", back_populates="water_profiles")

    __table_args__ = (
        Index("ix_water_profile_loc_param", "location_id", "parameter"),
    )


# ============================================================
# MEDIA & STORAGE
# ============================================================

class MediaAsset(Base):
    __tablename__ = "media_assets"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    farm_id: Mapped[str] = mapped_column(UUID(as_uuid=False), ForeignKey("farms.id", ondelete="CASCADE"), nullable=False)
    uploader_id: Mapped[str] = mapped_column(UUID(as_uuid=False), ForeignKey("profiles.id", ondelete="RESTRICT"), nullable=False)
    private_path: Mapped[str] = mapped_column(Text, nullable=False)
    storage_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(100))
    size_bytes: Mapped[Optional[int]] = mapped_column(BigInteger)
    sha256: Mapped[Optional[str]] = mapped_column(String(64))
    kind: Mapped[str] = mapped_column(SAEnum(MediaKind, name="media_kind"), default=MediaKind.other)
    retention_until: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    __table_args__ = (
        Index("ix_media_assets_farm_id", "farm_id"),
    )


# ============================================================
# CSV IMPORTS
# ============================================================

class CSVImportJob(Base):
    __tablename__ = "csv_import_jobs"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    farm_id: Mapped[str] = mapped_column(UUID(as_uuid=False), ForeignKey("farms.id", ondelete="CASCADE"), nullable=False)
    cycle_id: Mapped[Optional[str]] = mapped_column(UUID(as_uuid=False), ForeignKey("crop_cycles.id", ondelete="SET NULL"))
    uploader_id: Mapped[str] = mapped_column(UUID(as_uuid=False), ForeignKey("profiles.id"), nullable=False)
    original_filename: Mapped[str] = mapped_column(String(500))
    storage_path: Mapped[str] = mapped_column(Text)
    file_sha256: Mapped[str] = mapped_column(String(64))
    row_count: Mapped[Optional[int]] = mapped_column(Integer)
    column_count: Mapped[Optional[int]] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(SAEnum(ImportStatus, name="import_status"), default=ImportStatus.pending)
    column_mapping: Mapped[Optional[dict]] = mapped_column(JSONB)
    validation_summary: Mapped[Optional[dict]] = mapped_column(JSONB)
    imported_rows: Mapped[int] = mapped_column(Integer, default=0)
    error_rows: Mapped[int] = mapped_column(Integer, default=0)
    idempotency_key: Mapped[Optional[str]] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)

    errors: Mapped[list["CSVImportError"]] = relationship("CSVImportError", back_populates="job")

    __table_args__ = (
        UniqueConstraint("farm_id", "file_sha256", name="uq_csv_import_sha256"),
        Index("ix_csv_imports_farm_id", "farm_id"),
    )


class CSVImportError(Base):
    __tablename__ = "csv_import_errors"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    job_id: Mapped[str] = mapped_column(UUID(as_uuid=False), ForeignKey("csv_import_jobs.id", ondelete="CASCADE"), nullable=False)
    row_number: Mapped[int] = mapped_column(Integer)
    column_name: Mapped[Optional[str]] = mapped_column(String(255))
    error_code: Mapped[str] = mapped_column(String(100))
    error_message: Mapped[str] = mapped_column(Text)
    raw_value: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    job: Mapped["CSVImportJob"] = relationship("CSVImportJob", back_populates="errors")


# ============================================================
# DATASET REGISTRY
# ============================================================

class DatasetRegistry(Base):
    __tablename__ = "dataset_registry"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    dataset_id: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)  # D1, D2, etc.
    name: Mapped[str] = mapped_column(String(500), nullable=False)
    source_url: Mapped[Optional[str]] = mapped_column(Text)
    doi: Mapped[Optional[str]] = mapped_column(String(255))
    license: Mapped[Optional[str]] = mapped_column(String(255))
    version: Mapped[Optional[str]] = mapped_column(String(50))
    download_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    file_sha256: Mapped[Optional[str]] = mapped_column(String(64))
    geographical_coverage: Mapped[Optional[str]] = mapped_column(Text)
    temporal_coverage: Mapped[Optional[str]] = mapped_column(Text)
    row_count: Mapped[Optional[int]] = mapped_column(Integer)
    column_count: Mapped[Optional[int]] = mapped_column(Integer)
    available_features: Mapped[Optional[dict]] = mapped_column(JSONB)
    target_variables: Mapped[Optional[dict]] = mapped_column(JSONB)
    measurement_units: Mapped[Optional[dict]] = mapped_column(JSONB)
    missing_values_pct: Mapped[Optional[float]] = mapped_column(Numeric(5, 2))
    experimental_conditions: Mapped[Optional[str]] = mapped_column(Text)
    known_limitations: Mapped[Optional[str]] = mapped_column(Text)
    processing_status: Mapped[str] = mapped_column(String(50), default="pending")
    metadata_json: Mapped[Optional[dict]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)


# ============================================================
# AI & ANALYTICS
# ============================================================

class WeatherSnapshot(Base):
    __tablename__ = "weather_snapshots"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    farm_id: Mapped[str] = mapped_column(UUID(as_uuid=False), ForeignKey("farms.id", ondelete="CASCADE"), nullable=False)
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    valid_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    provider: Mapped[str] = mapped_column(String(100))
    payload: Mapped[Optional[dict]] = mapped_column(JSONB)
    latitude: Mapped[float] = mapped_column(Numeric(10, 7))
    longitude: Mapped[float] = mapped_column(Numeric(10, 7))
    data_mode: Mapped[str] = mapped_column(SAEnum(DataMode, name="data_mode"), default=DataMode.live)

    __table_args__ = (
        Index("ix_weather_farm_valid_at", "farm_id", "valid_at"),
    )


class FeatureSnapshot(Base):
    __tablename__ = "feature_snapshots"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    farm_id: Mapped[str] = mapped_column(UUID(as_uuid=False), ForeignKey("farms.id", ondelete="CASCADE"), nullable=False)
    cycle_id: Mapped[Optional[str]] = mapped_column(UUID(as_uuid=False), ForeignKey("crop_cycles.id", ondelete="SET NULL"))
    as_of: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    schema_version: Mapped[int] = mapped_column(Integer, default=1)
    feature_json: Mapped[Optional[dict]] = mapped_column(JSONB)
    coverage_json: Mapped[Optional[dict]] = mapped_column(JSONB)
    data_mode: Mapped[str] = mapped_column(SAEnum(DataMode, name="data_mode"), default=DataMode.live)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    __table_args__ = (
        Index("ix_feature_snapshots_farm_cycle_as_of", "farm_id", "cycle_id", "as_of"),
    )


class AnalysisRun(Base):
    __tablename__ = "analysis_runs"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    farm_id: Mapped[str] = mapped_column(UUID(as_uuid=False), ForeignKey("farms.id", ondelete="CASCADE"), nullable=False)
    cycle_id: Mapped[Optional[str]] = mapped_column(UUID(as_uuid=False), ForeignKey("crop_cycles.id", ondelete="SET NULL"))
    as_of: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    snapshot_id: Mapped[Optional[str]] = mapped_column(UUID(as_uuid=False), ForeignKey("feature_snapshots.id"))
    model_manifest: Mapped[Optional[dict]] = mapped_column(JSONB)
    results_json: Mapped[Optional[dict]] = mapped_column(JSONB)
    data_mode: Mapped[str] = mapped_column(SAEnum(DataMode, name="data_mode"), default=DataMode.live)
    status: Mapped[str] = mapped_column(SAEnum(AnalyticsStatus, name="analytics_status"), default=AnalyticsStatus.ok)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    __table_args__ = (
        Index("ix_analysis_runs_farm_cycle_as_of", "farm_id", "cycle_id", "as_of"),
    )


class Alert(Base):
    __tablename__ = "alerts"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    farm_id: Mapped[str] = mapped_column(UUID(as_uuid=False), ForeignKey("farms.id", ondelete="CASCADE"), nullable=False)
    cycle_id: Mapped[Optional[str]] = mapped_column(UUID(as_uuid=False), ForeignKey("crop_cycles.id", ondelete="SET NULL"))
    analysis_id: Mapped[Optional[str]] = mapped_column(UUID(as_uuid=False), ForeignKey("analysis_runs.id", ondelete="SET NULL"))
    severity: Mapped[str] = mapped_column(SAEnum(AlertSeverity, name="alert_severity"), default=AlertSeverity.attention)
    metric: Mapped[str] = mapped_column(String(100))
    evidence_json: Mapped[Optional[dict]] = mapped_column(JSONB)
    status: Mapped[str] = mapped_column(String(50), default="active")
    acknowledged_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    __table_args__ = (
        Index("ix_alerts_farm_id_status", "farm_id", "status"),
    )


class Recommendation(Base):
    __tablename__ = "recommendations"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    farm_id: Mapped[str] = mapped_column(UUID(as_uuid=False), ForeignKey("farms.id", ondelete="CASCADE"), nullable=False)
    cycle_id: Mapped[Optional[str]] = mapped_column(UUID(as_uuid=False), ForeignKey("crop_cycles.id", ondelete="SET NULL"))
    analysis_id: Mapped[Optional[str]] = mapped_column(UUID(as_uuid=False), ForeignKey("analysis_runs.id", ondelete="SET NULL"))
    action_code: Mapped[str] = mapped_column(String(100))
    action_text: Mapped[str] = mapped_column(Text)
    rationale: Mapped[Optional[str]] = mapped_column(Text)
    prerequisites: Mapped[Optional[dict]] = mapped_column(JSONB)
    urgency: Mapped[str] = mapped_column(String(50), default="normal")
    source_urls: Mapped[Optional[dict]] = mapped_column(JSONB)
    status: Mapped[str] = mapped_column(String(50), default="active")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    interventions: Mapped[list["Intervention"]] = relationship("Intervention", back_populates="recommendation")


# ============================================================
# INTERVENTIONS
# ============================================================

class Intervention(Base):
    __tablename__ = "interventions"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    farm_id: Mapped[str] = mapped_column(UUID(as_uuid=False), ForeignKey("farms.id", ondelete="CASCADE"), nullable=False)
    cycle_id: Mapped[Optional[str]] = mapped_column(UUID(as_uuid=False), ForeignKey("crop_cycles.id", ondelete="SET NULL"))
    recommendation_id: Mapped[Optional[str]] = mapped_column(UUID(as_uuid=False), ForeignKey("recommendations.id", ondelete="SET NULL"))
    action_code: Mapped[str] = mapped_column(String(100))
    applied_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    details_json: Mapped[Optional[dict]] = mapped_column(JSONB)
    status: Mapped[str] = mapped_column(SAEnum(InterventionStatus, name="intervention_status"), default=InterventionStatus.applied)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    recommendation: Mapped[Optional["Recommendation"]] = relationship("Recommendation", back_populates="interventions")
    outcomes: Mapped[list["InterventionOutcome"]] = relationship("InterventionOutcome", back_populates="intervention")

    __table_args__ = (
        Index("ix_interventions_farm_id", "farm_id"),
    )


class InterventionOutcome(Base):
    __tablename__ = "intervention_outcomes"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    intervention_id: Mapped[str] = mapped_column(UUID(as_uuid=False), ForeignKey("interventions.id", ondelete="CASCADE"), nullable=False)
    assessed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    metric: Mapped[str] = mapped_column(String(100))
    before_value: Mapped[Optional[float]] = mapped_column(Numeric(18, 6))
    after_value: Mapped[Optional[float]] = mapped_column(Numeric(18, 6))
    confounders_json: Mapped[Optional[dict]] = mapped_column(JSONB)
    status: Mapped[str] = mapped_column(String(50), default="association_only")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    intervention: Mapped["Intervention"] = relationship("Intervention", back_populates="outcomes")


# ============================================================
# CHAT / CONVERSATIONAL INTELLIGENCE
# ============================================================

class ChatSession(Base):
    __tablename__ = "chat_sessions"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    farm_id: Mapped[str] = mapped_column(UUID(as_uuid=False), ForeignKey("farms.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[str] = mapped_column(UUID(as_uuid=False), ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False)
    cycle_id: Mapped[Optional[str]] = mapped_column(UUID(as_uuid=False), ForeignKey("crop_cycles.id", ondelete="SET NULL"))
    language: Mapped[str] = mapped_column(String(10), default="en")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)

    messages: Mapped[list["ChatMessage"]] = relationship("ChatMessage", back_populates="session")


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    session_id: Mapped[str] = mapped_column(UUID(as_uuid=False), ForeignKey("chat_sessions.id", ondelete="CASCADE"), nullable=False)
    farm_id: Mapped[str] = mapped_column(UUID(as_uuid=False), ForeignKey("farms.id", ondelete="CASCADE"), nullable=False)
    actor: Mapped[str] = mapped_column(String(20))  # user, assistant
    language: Mapped[str] = mapped_column(String(10), default="en")
    content: Mapped[Optional[str]] = mapped_column(Text)
    attachment_ids: Mapped[Optional[dict]] = mapped_column(JSONB)
    draft_id: Mapped[Optional[str]] = mapped_column(UUID(as_uuid=False), ForeignKey("observation_drafts.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    session: Mapped["ChatSession"] = relationship("ChatSession", back_populates="messages")


# ============================================================
# ML MODEL REGISTRY
# ============================================================

class ModelRegistry(Base):
    __tablename__ = "model_registry"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    model_id: Mapped[str] = mapped_column(String(100), nullable=False)
    version: Mapped[str] = mapped_column(String(50), nullable=False)
    task: Mapped[str] = mapped_column(String(100))  # biomass_prediction, yield_estimation, etc.
    system_type: Mapped[Optional[str]] = mapped_column(SAEnum(SystemType, name="system_type"))
    crop: Mapped[Optional[str]] = mapped_column(String(100))
    supported_domain: Mapped[Optional[dict]] = mapped_column(JSONB)
    training_manifest: Mapped[Optional[dict]] = mapped_column(JSONB)
    metrics_json: Mapped[Optional[dict]] = mapped_column(JSONB)
    artifact_uri: Mapped[Optional[str]] = mapped_column(Text)
    validation_status: Mapped[str] = mapped_column(String(50), default="pending")
    is_active: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    __table_args__ = (
        UniqueConstraint("model_id", "version", name="uq_model_registry"),
    )


# ============================================================
# SCENARIO & OPTIMIZATION
# ============================================================

class ScenarioRun(Base):
    __tablename__ = "scenario_runs"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    farm_id: Mapped[str] = mapped_column(UUID(as_uuid=False), ForeignKey("farms.id", ondelete="CASCADE"), nullable=False)
    cycle_id: Mapped[Optional[str]] = mapped_column(UUID(as_uuid=False), ForeignKey("crop_cycles.id", ondelete="SET NULL"))
    analysis_id: Mapped[Optional[str]] = mapped_column(UUID(as_uuid=False), ForeignKey("analysis_runs.id", ondelete="SET NULL"))
    inputs_json: Mapped[Optional[dict]] = mapped_column(JSONB)
    results_json: Mapped[Optional[dict]] = mapped_column(JSONB)
    model_version: Mapped[Optional[str]] = mapped_column(String(50))
    data_mode: Mapped[str] = mapped_column(SAEnum(DataMode, name="data_mode"), default=DataMode.live)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class OptimizationRun(Base):
    __tablename__ = "optimization_runs"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    farm_id: Mapped[str] = mapped_column(UUID(as_uuid=False), ForeignKey("farms.id", ondelete="CASCADE"), nullable=False)
    cycle_id: Mapped[Optional[str]] = mapped_column(UUID(as_uuid=False), ForeignKey("crop_cycles.id", ondelete="SET NULL"))
    inputs_json: Mapped[Optional[dict]] = mapped_column(JSONB)
    results_json: Mapped[Optional[dict]] = mapped_column(JSONB)
    feasible_count: Mapped[int] = mapped_column(Integer, default=0)
    data_mode: Mapped[str] = mapped_column(SAEnum(DataMode, name="data_mode"), default=DataMode.live)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
