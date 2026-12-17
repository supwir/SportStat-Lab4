from datetime import date, datetime
from typing import Literal
from pydantic import BaseModel, Field, ConfigDict, EmailStr, model_validator, field_validator
from uuid import UUID

class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)

class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)
    full_name: str = Field(min_length=2, max_length=150)
    role: Literal['athlete', 'coach'] = 'athlete'
    personal_data_consent: bool
    health_data_consent: bool = False
    consent_version: str

    @model_validator(mode='after')
    def require_consent(self):
        if not self.personal_data_consent:
            raise ValueError('Необходимо отдельное согласие на обработку персональных данных')
        return self

    @field_validator('password')
    @classmethod
    def limit_bcrypt_bytes(cls, password: str) -> str:
        if len(password.encode('utf-8')) > 72:
            raise ValueError('Пароль не должен превышать 72 байта в UTF-8')
        return password

class LoginIn(BaseModel):
    email: EmailStr
    password: str

class UserOut(ORMModel):
    id: UUID
    email: str
    role: str
    full_name: str

class TokenOut(BaseModel):
    access_token: str
    token_type: str = 'bearer'
    user: UserOut
    refresh_token: str | None = None

class ProfileIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    birth_date: date | None = None
    sport_type_id: int | None = None
    about: str = Field(default='', max_length=1500)

class MeasurementIn(BaseModel):
    metric_type: Literal['weight_kg', 'height_cm', 'resting_hr_bpm']
    value: float = Field(gt=0, le=400)
    measured_at: datetime | None = None

class ExerciseSetIn(BaseModel):
    repetitions: int | None = Field(default=None, ge=0, le=10000)
    weight_kg: float | None = Field(default=None, ge=0, le=1500)
    duration_sec: int | None = Field(default=None, ge=0, le=86400)
    distance_m: float | None = Field(default=None, ge=0, le=1000000)

class TrainingExerciseIn(BaseModel):
    exercise_name: str = Field(min_length=2, max_length=120)
    note: str = Field(default='', max_length=1000)
    sets: list[ExerciseSetIn] = Field(default_factory=list, max_length=30)

class TrainingMetricIn(BaseModel):
    metric_type: Literal['distance_km', 'duration_min', 'avg_hr_bpm', 'calories_kcal', 'pace_min_km', 'elevation_m']
    value: float = Field(ge=0, le=1000000)

class CompetitionResultIn(BaseModel):
    discipline: str = Field(min_length=2, max_length=100)
    result_value: float = Field(ge=0, le=1000000000)
    unit: Literal['сек', 'мин', 'м', 'км', 'кг', 'очки', 'повт.']
    place: int | None = Field(default=None, ge=1, le=1000000)
    rank_name: str = Field(default='', max_length=80)

class ActivityIn(BaseModel):
    activity_type: Literal['training', 'competition']
    sport_type_id: int
    occurred_at: date
    title: str = Field(min_length=2, max_length=180)
    note: str = Field(default='', max_length=2000)
    location: str = Field(default='', max_length=150)
    duration_min: float | None = Field(default=None, ge=0, le=100000)
    exercises: list[TrainingExerciseIn] = Field(default_factory=list, max_length=60)
    metrics: list[TrainingMetricIn] = Field(default_factory=list, max_length=30)
    competition_result: CompetitionResultIn | None = None

    @model_validator(mode='after')
    def check_type(self):
        if self.activity_type == 'competition':
            if self.competition_result is None:
                raise ValueError('Для соревнования необходим итоговый результат')
            if self.exercises or self.metrics:
                raise ValueError('У соревнования нет тренировочных упражнений или метрик')
        else:
            if self.competition_result is not None:
                raise ValueError('У тренировки нет результата соревнования')
        return self


class RefreshIn(BaseModel):
    refresh_token: str = Field(min_length=30)

class DeleteAccountIn(BaseModel):
    password: str = Field(min_length=1)


class ConsentAcceptIn(BaseModel):
    consent_type: Literal['personal_data', 'health_data']
    consent_version: str
    accepted: bool


# Athlete–coach connection (SportStat v0.5)
class CoachDiscoverabilityIn(BaseModel):
    discoverable: bool

class CoachLinkRequestIn(BaseModel):
    coach_id: UUID

class CoachLinkResponseIn(BaseModel):
    action: Literal['accept', 'decline']

class CoachLinkPermissionsIn(BaseModel):
    share_trainings: bool
    share_competitions: bool

class CoachRecommendationIn(BaseModel):
    title: str = Field(min_length=2, max_length=120)
    body: str = Field(min_length=3, max_length=2000)

    @field_validator('title', 'body')
    @classmethod
    def no_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError('Поле не может состоять только из пробелов')
        return value
