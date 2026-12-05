import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_valid_production_configuration():

    settings = Settings(
        groq_api_key="test-key",
        app_env="production",
        review_retention_days=90,
        memory_retention_days=180,
        memory_min_confidence=0.70,
    )

    assert settings.app_env == "production"
    assert settings.review_retention_days == 90
    assert settings.memory_retention_days == 180
    assert settings.memory_min_confidence == 0.70


def test_invalid_app_environment():

    with pytest.raises(ValidationError):

        Settings(
            groq_api_key="test-key",
            app_env="invalid",
        )


def test_invalid_review_retention():

    with pytest.raises(ValidationError):

        Settings(
            groq_api_key="test-key",
            review_retention_days=0,
        )


def test_invalid_memory_retention():

    with pytest.raises(ValidationError):

        Settings(
            groq_api_key="test-key",
            memory_retention_days=-1,
        )


def test_invalid_memory_confidence():

    with pytest.raises(ValidationError):

        Settings(
            groq_api_key="test-key",
            memory_min_confidence=1.5,
        )


def test_negative_memory_confidence():

    with pytest.raises(ValidationError):

        Settings(
            groq_api_key="test-key",
            memory_min_confidence=-0.1,
        )