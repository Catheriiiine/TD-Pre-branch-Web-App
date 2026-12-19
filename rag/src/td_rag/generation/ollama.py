"""Local Ollama generation with negotiated format and strict local validation."""

import asyncio
from dataclasses import dataclass, field

import httpx

from td_rag.config import (
    CONNECT_TIMEOUT,
    CONTEXT_TOKENS,
    OUTPUT_TOKENS,
    Settings,
)
from td_rag.generation.prompts import preparePrompt
from td_rag.generation.validation import validateAnswer
from td_rag.schemas import GeneratedAnswer, RagError, RagRequest, RagResponse

FORMAT_UNAVAILABLE_STATUS = 501


def formatUnavailable(result: httpx.Response) -> bool:
    """Negotiate only the known unsupported-schema error, never generic failures."""
    if result.status_code != FORMAT_UNAVAILABLE_STATUS:
        return False
    try:
        body = result.json()
    except ValueError:
        return False
    return (
        isinstance(body, dict)
        and body.get("error") == "structured output is unavailable"
    )


@dataclass
class OllamaGenerator:
    """Preserve canonical facts while validating every model-generated answer."""

    settings: Settings
    transport: httpx.AsyncBaseTransport | None = None
    schema_supported: bool | None = field(default=None, init=False)

    async def generate(self, request: RagRequest, response: RagResponse) -> RagResponse:
        """Retry once without schema enforcement only if the runtime rejects it."""
        warnings = list(response.warnings)
        try:
            prompt = preparePrompt(request, response)
            if prompt.history_trimmed:
                warnings.append(
                    "context_trimmed: older history omitted; evidence preserved"
                )
            payload = {
                "model": self.settings.ollama_model,
                "stream": False,
                "think": self.settings.ollama_think,
                "messages": prompt.messages,
                "options": {
                    "temperature": 0,
                    "num_ctx": CONTEXT_TOKENS,
                    "num_predict": OUTPUT_TOKENS,
                },
            }
            if self.schema_supported is not False:
                payload["format"] = GeneratedAnswer.model_json_schema()
            async with (
                asyncio.timeout(self.settings.generation_timeout),
                httpx.AsyncClient(
                    transport=self.transport,
                    trust_env=False,
                    timeout=httpx.Timeout(
                        self.settings.generation_timeout, connect=CONNECT_TIMEOUT
                    ),
                ) as client,
            ):
                result = await client.post(
                    f"{self.settings.ollama_url}/api/chat", json=payload
                )
                if "format" in payload and formatUnavailable(result):
                    self.schema_supported = False
                    payload.pop("format")
                    result = await client.post(
                        f"{self.settings.ollama_url}/api/chat", json=payload
                    )
                result.raise_for_status()
                if "format" in payload:
                    self.schema_supported = True
                try:
                    envelope = result.json()
                except ValueError as exc:
                    raise RagError(
                        "invalid_envelope", "Ollama returned a non-JSON envelope"
                    ) from exc
                answer = validateAnswer(envelope, response.sources)
            if self.schema_supported is False:
                warnings.append(
                    "ollama_format: prompt_json; response validated locally"
                )
            content = f"{response.notice}\n\n{answer.answer}"
            if response.booking_suggestion:
                content += "\nNo booking has been made."
            return response.model_copy(
                update={
                    "answer": content,
                    "generation_mode": "ollama",
                    "warnings": warnings,
                }
            )
        except RagError as exc:
            reason = exc.code
        except httpx.HTTPStatusError as exc:
            reason = f"http_{exc.response.status_code}"
        except (httpx.TimeoutException, TimeoutError):
            reason = "timeout"
        except httpx.HTTPError:
            reason = "connection_error"
        return response.model_copy(
            update={
                "warnings": [
                    *warnings,
                    f"ollama_fallback: {reason}; using the template answer",
                ],
                "generation_mode": "template",
            }
        )
