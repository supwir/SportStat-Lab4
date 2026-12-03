"""Pure Pydantic validation tests for core user flows."""
from datetime import date
import pytest
from pydantic import ValidationError
from app.schemas import ActivityIn, ExerciseSetIn, RegisterIn


def test_competition_must_have_result():
    with pytest.raises(ValidationError):
        ActivityIn(activity_type='competition',sport_type_id=1,title='Старт',occurred_at=date(2026,11,1))


def test_negative_weight_rejected():
    with pytest.raises(ValidationError):
        ExerciseSetIn(weight_kg=-10)


def test_short_password_rejected():
    with pytest.raises(ValidationError):
        RegisterIn(email='a@example.com',password='short',full_name='Тест')
