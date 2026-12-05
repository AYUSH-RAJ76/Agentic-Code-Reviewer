from typing import Any

from groq import AsyncGroq

from app.core.config import get_settings


class LLMService:
    def __init__(self) -> None:
        settings = get_settings()

        self.provider = settings.llm_provider
        self.model = settings.groq_model

        if self.provider != "groq":
            raise ValueError(
                f"Unsupported LLM provider: {self.provider}"
            )

        self.client = AsyncGroq(
            api_key=settings.groq_api_key
        )

    async def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.0,
        response_format: dict[str, Any] | None = None,
    ) -> str:

        kwargs: dict[str, Any] = {
            "model": self.model,
            "temperature": temperature,
            "messages": [
                {
                    "role": "system",
                    "content": system_prompt,
                },
                {
                    "role": "user",
                    "content": user_prompt,
                },
            ],
        }

        if response_format is not None:
            kwargs["response_format"] = response_format

        response = await self.client.chat.completions.create(
            **kwargs
        )

        content = response.choices[0].message.content

        if not content:
            raise RuntimeError(
                "LLM returned an empty response"
            )

        return content