import enum
import uuid
from sqlalchemy import Column, String, Integer, Boolean, ForeignKey, Text, JSON, DateTime, Enum as SQLAlchemyEnum
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from sqlalchemy.dialects.postgresql import UUID

from app.core.database import Base

class ImpairmentLevel(str, enum.Enum):
    normal = "normal"
    mild_impairment = "mild_impairment"
    moderate_impairment = "moderate_impairment"
    severe_impairment = "severe_impairment"

class FlagType(str, enum.Enum):
    pairwise_interaction = "pairwise_interaction"
    anticholinergic_burden = "anticholinergic_burden"
    sedative_load = "sedative_load"
    duplicate_therapy = "duplicate_therapy"
    clearance_clustering = "clearance_clustering"

class Patient(Base):
    __tablename__ = "patients"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String, nullable=False)  # Fictional demo data
    age = Column(Integer, nullable=False)
    sex = Column(String, nullable=False)
    renal_function = Column(
        SQLAlchemyEnum(ImpairmentLevel, name="impairment_level"),
        nullable=False,
        default=ImpairmentLevel.normal
    )
    hepatic_function = Column(
        SQLAlchemyEnum(ImpairmentLevel, name="impairment_level", inherit_schema=True),
        nullable=False,
        default=ImpairmentLevel.normal
    )
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    # Relationships
    medications = relationship("Medication", back_populates="patient", cascade="all, delete-orphan")
    interaction_flags = relationship("InteractionFlag", back_populates="patient", cascade="all, delete-orphan")
    reviews = relationship("Review", back_populates="patient", cascade="all, delete-orphan")


class Medication(Base):
    __tablename__ = "medications"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    patient_id = Column(UUID(as_uuid=True), ForeignKey("patients.id", ondelete="CASCADE"), nullable=False)
    drug_name_raw = Column(String, nullable=False)
    rxnorm_cui = Column(String, nullable=True)
    dose = Column(String, nullable=False)
    frequency = Column(String, nullable=False)
    added_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    # Relationships
    patient = relationship("Patient", back_populates="medications")


class DrugReference(Base):
    __tablename__ = "drug_references"

    rxnorm_cui = Column(String, primary_key=True)
    generic_name = Column(String, nullable=False)
    drug_class = Column(String, nullable=False)
    anticholinergic_score = Column(Integer, nullable=False)  # 0 to 3
    is_sedative = Column(Boolean, nullable=False, default=False)
    is_renally_cleared = Column(Boolean, nullable=False, default=False)
    is_hepatically_cleared = Column(Boolean, nullable=False, default=False)


class InteractionFlag(Base):
    __tablename__ = "interaction_flags"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    patient_id = Column(UUID(as_uuid=True), ForeignKey("patients.id", ondelete="CASCADE"), nullable=False)
    flag_type = Column(
        SQLAlchemyEnum(FlagType, name="flag_type"),
        nullable=False
    )
    severity = Column(Integer, nullable=False)  # 0 to 100
    involved_medication_ids = Column(JSON, nullable=False)  # JSON Array of UUID strings
    description = Column(Text, nullable=False)
    evidence = Column(JSON, nullable=False)  # Detail references or reasons

    # Relationships
    patient = relationship("Patient", back_populates="interaction_flags")


class Review(Base):
    __tablename__ = "reviews"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    patient_id = Column(UUID(as_uuid=True), ForeignKey("patients.id", ondelete="CASCADE"), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    overall_risk_score = Column(Integer, nullable=True)  # Overall polypharmacy risk score (0-100)
    report_json = Column(JSON, nullable=True)  # Full report output

    # Relationships
    patient = relationship("Patient", back_populates="reviews")
