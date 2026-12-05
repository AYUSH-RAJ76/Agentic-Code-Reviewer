import pytest

from app.core.llm import LLMService


@pytest.mark.asyncio
async def test_groq_connection():
    llm = LLMService()

    response = await llm.generate(
        system_prompt="You are a helpful assistant.",
        user_prompt="Reply with exactly: Groq connection successful.",
    )

    assert response
    assert "Groq connection successful" in response