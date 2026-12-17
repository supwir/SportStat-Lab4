import uuid
from datetime import date, datetime, timezone
from sqlalchemy import String, Text, ForeignKey, Date, DateTime, Float, Integer, Boolean, UniqueConstraint, CheckConstraint, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .database import Base


def uuid4():
    return uuid.uuid4()

class User(Base):
    __tablename__ = 'users'
    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20), default='athlete')
    display_name: Mapped[str] = mapped_column(String(150), default='')
    token_version: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default='0')
    coach_discoverable: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default='false')
    sent_coach_requests: Mapped[list['CoachLink']] = relationship(back_populates='athlete_user', foreign_keys='CoachLink.athlete_user_id', passive_deletes='all')
    received_coach_requests: Mapped[list['CoachLink']] = relationship(back_populates='coach_user', foreign_keys='CoachLink.coach_user_id', passive_deletes='all')
    __table_args__ = (CheckConstraint("role IN ('athlete','coach','admin')", name='ck_user_role'),)
    consents: Mapped[list['UserConsent']] = relationship(back_populates='user', cascade='all, delete-orphan')
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    athlete: Mapped['Athlete'] = relationship(back_populates='user', uselist=False, cascade='all, delete-orphan')

class SportType(Base):
    __tablename__ = 'sport_types'
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    measurement_unit: Mapped[str] = mapped_column(String(24), default='')

class Athlete(Base):
    __tablename__ = 'athletes'
    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), unique=True)
    full_name: Mapped[str] = mapped_column(String(150))
    birth_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    sport_type_id: Mapped[int | None] = mapped_column(ForeignKey('sport_types.id'), nullable=True)
    about: Mapped[str] = mapped_column(Text, default='')
    user: Mapped[User] = relationship(back_populates='athlete')
    measurements: Mapped[list['AthleteMeasurement']] = relationship(back_populates='athlete', cascade='all, delete-orphan')
    activities: Mapped[list['ActivityRecord']] = relationship(back_populates='athlete', cascade='all, delete-orphan')

class AthleteMeasurement(Base):
    __tablename__ = 'athlete_measurements'
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    athlete_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('athletes.id', ondelete='CASCADE'))
    measured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    metric_type: Mapped[str] = mapped_column(String(50))
    value: Mapped[float] = mapped_column(Float)
    unit: Mapped[str] = mapped_column(String(24))
    athlete: Mapped[Athlete] = relationship(back_populates='measurements')

class ActivityRecord(Base):
    __tablename__ = 'activity_records'
    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    athlete_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('athletes.id', ondelete='CASCADE'), index=True)
    sport_type_id: Mapped[int] = mapped_column(ForeignKey('sport_types.id'))
    activity_type: Mapped[str] = mapped_column(String(20), index=True)
    occurred_at: Mapped[date] = mapped_column(Date, index=True)
    title: Mapped[str] = mapped_column(String(180))
    note: Mapped[str] = mapped_column(Text, default='')
    location: Mapped[str] = mapped_column(String(150), default='')
    duration_min: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    athlete: Mapped[Athlete] = relationship(back_populates='activities')
    sport_type: Mapped[SportType] = relationship()
    exercises: Mapped[list['TrainingExercise']] = relationship(back_populates='activity', cascade='all, delete-orphan', order_by='TrainingExercise.order_no')
    metrics: Mapped[list['TrainingMetric']] = relationship(back_populates='activity', cascade='all, delete-orphan')
    competition_result: Mapped['CompetitionResult | None'] = relationship(back_populates='activity', uselist=False, cascade='all, delete-orphan')
    imports: Mapped[list['ImportRecord']] = relationship(back_populates='activity', cascade='all, delete-orphan')

class TrainingExercise(Base):
    __tablename__ = 'training_exercises'
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    activity_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('activity_records.id', ondelete='CASCADE'))
    exercise_name: Mapped[str] = mapped_column(String(120))
    order_no: Mapped[int] = mapped_column(Integer, default=0)
    note: Mapped[str] = mapped_column(Text, default='')
    activity: Mapped[ActivityRecord] = relationship(back_populates='exercises')
    sets: Mapped[list['ExerciseSet']] = relationship(back_populates='exercise', cascade='all, delete-orphan', order_by='ExerciseSet.set_no')

class ExerciseSet(Base):
    __tablename__ = 'exercise_sets'
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    exercise_id: Mapped[int] = mapped_column(ForeignKey('training_exercises.id', ondelete='CASCADE'))
    set_no: Mapped[int] = mapped_column(Integer)
    repetitions: Mapped[int | None] = mapped_column(Integer, nullable=True)
    weight_kg: Mapped[float | None] = mapped_column(Float, nullable=True)
    duration_sec: Mapped[int | None] = mapped_column(Integer, nullable=True)
    distance_m: Mapped[float | None] = mapped_column(Float, nullable=True)
    exercise: Mapped[TrainingExercise] = relationship(back_populates='sets')

class TrainingMetric(Base):
    __tablename__ = 'training_metrics'
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    activity_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('activity_records.id', ondelete='CASCADE'))
    metric_type: Mapped[str] = mapped_column(String(50))
    value: Mapped[float] = mapped_column(Float)
    unit: Mapped[str] = mapped_column(String(24))
    source: Mapped[str] = mapped_column(String(50), default='manual')
    activity: Mapped[ActivityRecord] = relationship(back_populates='metrics')

class CompetitionResult(Base):
    __tablename__ = 'competition_results'
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    activity_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('activity_records.id', ondelete='CASCADE'), unique=True)
    discipline: Mapped[str] = mapped_column(String(100))
    result_value: Mapped[float] = mapped_column(Float)
    unit: Mapped[str] = mapped_column(String(24))
    place: Mapped[int | None] = mapped_column(Integer, nullable=True)
    rank_name: Mapped[str] = mapped_column(String(80), default='')
    activity: Mapped[ActivityRecord] = relationship(back_populates='competition_result')

class ImportRecord(Base):
    __tablename__ = 'imports'
    __table_args__ = (UniqueConstraint('activity_id', 'source_type', 'external_id', name='uq_activity_source_external'),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    athlete_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('athletes.id', ondelete='CASCADE'))
    activity_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('activity_records.id', ondelete='CASCADE'))
    source_type: Mapped[str] = mapped_column(String(50), default='csv')
    external_id: Mapped[str] = mapped_column(String(180))
    imported_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    status: Mapped[str] = mapped_column(String(30), default='done')
    activity: Mapped[ActivityRecord] = relationship(back_populates='imports')

class ExerciseCatalog(Base):
    __tablename__ = 'exercise_catalog'
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120))
    sport_type_id: Mapped[int | None] = mapped_column(ForeignKey('sport_types.id'), nullable=True)
    muscle_group: Mapped[str] = mapped_column(String(80), default='')
    __table_args__ = (UniqueConstraint('name', 'sport_type_id', name='uq_exercise_sport'),)


class AuditEvent(Base):
    """Security-relevant event; never stores passwords or JWTs."""
    __tablename__ = 'audit_events'
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey('users.id', ondelete='SET NULL'), nullable=True, index=True)
    event_type: Mapped[str] = mapped_column(String(60), index=True)
    resource_type: Mapped[str] = mapped_column(String(60), default='')
    resource_id: Mapped[str] = mapped_column(String(80), default='')
    ip_address: Mapped[str] = mapped_column(String(45), default='', server_default='')
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class UserConsent(Base):
    """Versioned audit record of explicitly accepted data processing scope."""
    __tablename__ = 'user_consents'
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), index=True)
    consent_type: Mapped[str] = mapped_column(String(32), index=True)
    document_version: Mapped[str] = mapped_column(String(32))
    document_hash: Mapped[str] = mapped_column(String(64))
    ip_address: Mapped[str] = mapped_column(String(45), default='', server_default='')
    accepted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    user: Mapped[User] = relationship(back_populates='consents')


class CoachLink(Base):
    """Explicit athlete-initiated relationship; accepted link grants NO data access."""
    __tablename__ = 'coach_links'
    __table_args__ = (
        UniqueConstraint('athlete_user_id', 'coach_user_id', name='uq_coach_links_pair'),
        CheckConstraint("status IN ('pending','accepted','declined','revoked')", name='ck_coach_link_status'),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    athlete_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), index=True)
    coach_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), index=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default='pending', server_default='pending')
    share_trainings: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default='false')
    share_competitions: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default='false')
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    responded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))
    athlete_user: Mapped[User] = relationship(back_populates='sent_coach_requests', foreign_keys=[athlete_user_id])
    coach_user: Mapped[User] = relationship(back_populates='received_coach_requests', foreign_keys=[coach_user_id])
    recommendations: Mapped[list['CoachRecommendation']] = relationship(back_populates='link', passive_deletes='all')
    permission_events: Mapped[list['CoachPermissionEvent']] = relationship(back_populates='link', passive_deletes='all')


class CoachRecommendation(Base):
    """Coach-authored advice, readable by athlete even after access is revoked."""
    __tablename__ = 'coach_recommendations'
    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    link_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('coach_links.id', ondelete='CASCADE'), index=True)
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    link: Mapped[CoachLink] = relationship(back_populates='recommendations')


class CoachPermissionEvent(Base):
    """Append-only proof of athlete's scope grants/revocations, no medical details."""
    __tablename__ = 'coach_permission_events'
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    link_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('coach_links.id', ondelete='CASCADE'), index=True)
    action: Mapped[str] = mapped_column(String(24), nullable=False)
    share_trainings: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    share_competitions: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    ip_address: Mapped[str] = mapped_column(String(45), default='')
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    link: Mapped[CoachLink] = relationship(back_populates='permission_events')
