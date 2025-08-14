import os
import json
import asyncio
from functools import lru_cache
from typing import Any, Dict, List, Optional, Sequence, Union


try:
    # New Google AI Python SDK
    from google import genai
except Exception as exc:  # pragma: no cover
    raise ImportError(
        "google-genai is required. Add 'google-genai' to requirements.txt and install it."
    ) from exc


DEFAULT_GEMINI_MODEL = os.getenv("GEMINI_MODEL_NAME", "gemini-2.5-flash")
DEFAULT_VERTEX_LOCATION = os.getenv("VERTEX_LOCATION", os.getenv("LOCATION", "us-central1"))
DEFAULT_PROJECT_ID = os.getenv("PROJECT_ID")


def _create_genai_client(
    project_id: Optional[str], location: Optional[str]
) -> "genai.Client":
    """Create a google-genai client targeting Vertex AI with project/location."""
    return genai.Client(
        vertexai=True,
        project=project_id or DEFAULT_PROJECT_ID,
        location=location or DEFAULT_VERTEX_LOCATION,
    )


class GeminiTextService:
    """
    Service wrapper around Vertex AI Gemini models for text processing.

    Provides async methods that offload sync SDK calls to a thread to avoid blocking event loop.
    """

    def __init__(
        self,
        model_name: str | None = None,
        *,
        project_id: str | None = None,
        location: str | None = None,
    ) -> None:
        self.model_name = model_name or DEFAULT_GEMINI_MODEL
        self._client = _create_genai_client(project_id, location)

    # --------------------
    # Public async methods
    # --------------------
    async def generate_text(
        self,
        prompt: Union[str, Sequence[Union[str, Dict[str, Any]]]],
        *,
        system_instruction: Optional[str] = None,
        temperature: float = 0.4,
        top_p: Optional[float] = None,
        top_k: Optional[int] = None,
        max_output_tokens: Optional[int] = 8192,
        json_mode: bool = False,
        response_schema: Optional[Dict[str, Any]] = None,
        safety_settings: Optional[List[Any]] = None,
    ) -> Union[str, Dict[str, Any]]:
        """
        Generate a text (or JSON) response from Gemini via google-genai.

        If json_mode=True, attempts to return parsed JSON. If parsing fails, returns the raw text.
        """

        return await asyncio.to_thread(
            self._generate_text_sync,
            prompt,
            system_instruction=system_instruction,
            temperature=temperature,
            top_p=top_p,
            top_k=top_k,
            max_output_tokens=max_output_tokens,
            json_mode=json_mode,
            response_schema=response_schema,
            safety_settings=safety_settings,
        )

    # ---------------
    # Sync internals
    # ---------------
    def _generate_text_sync(
        self,
        prompt: Union[str, Sequence[Union[str, Dict[str, Any]]]],
        *,
        system_instruction: Optional[str] = None,
        temperature: float = 0.4,
        top_p: Optional[float] = None,
        top_k: Optional[int] = None,
        max_output_tokens: Optional[int] = 8192,
        json_mode: bool = False,
        response_schema: Optional[Dict[str, Any]] = None,
        safety_settings: Optional[List[Any]] = None,
    ) -> Union[str, Dict[str, Any]]:
        # Build generation config compatible with google-genai
        config: Dict[str, Any] = {
            "temperature": temperature,
            "max_output_tokens": max_output_tokens,
        }
        if top_p is not None:
            config["top_p"] = top_p
        if top_k is not None:
            config["top_k"] = top_k
        if json_mode:
            # Prefer structured JSON responses
            config["response_mime_type"] = "application/json"
        if response_schema is not None:
            config["response_schema"] = response_schema
        if safety_settings is not None:
            config["safety_settings"] = safety_settings

        # Prepare arguments for generate_content
        kwargs: Dict[str, Any] = {
            "model": self.model_name,
            "contents": prompt,
            "config": config,
        }
        if system_instruction:
            kwargs["system_instruction"] = system_instruction

        response = self._client.models.generate_content(**kwargs)
        output_text: str = getattr(response, "text", None) or ""

        if json_mode:
            # Try to parse JSON; if fails, return raw text
            try:
                return json.loads(output_text)
            except Exception:
                return output_text

        return output_text


@lru_cache(maxsize=1)
def get_gemini_text_service(
    model_name: str | None = None,
    *,
    project_id: str | None = None,
    location: str | None = None,
) -> GeminiTextService:
    """Convenience accessor for a singleton GeminiTextService instance."""
    return GeminiTextService(model_name=model_name, project_id=project_id, location=location)


