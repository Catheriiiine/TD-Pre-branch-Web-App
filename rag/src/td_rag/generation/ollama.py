"""Local Ollama generation with negotiated format and strict local validation."""

import asyncio
from dataclasses import dataclass, field
from functools import cached_property
from time import perf_counter

import httpx

from td_rag.config import (
    CONNECT_TIMEOUT,
    Settings,
)
from td_rag.generation.prompts import preparePrompt
from td_rag.generation.validation import (
    composeExplanation,
    definitionOptions,
    validateAnswer,
)
from td_rag.schemas import GeneratedAnswer, RagError, RagRequest, RagResponse
from td_rag.timing import measurements, recordTime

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

    @cached_property
    def client(self) -> httpx.AsyncClient:
        """Reuse one loopback client for the pipeline lifetime."""
        return httpx.AsyncClient(
            transport=self.transport,
            trust_env=False,
            base_url=self.settings.ollama_url,
            timeout=httpx.Timeout(
                self.settings.generation_timeout, connect=CONNECT_TIMEOUT
            ),
        )

    async def warmUp(self) -> None:
        """Request local model loading once before the interactive prompt."""
        result = await self.client.post(
            "/api/chat",
            json={
                "model": self.settings.ollama_model,
                "messages": [
                    {"role": "user", "content": "Return an empty JSON object."}
                ],
                "format": {
                    "type": "object",
                    "properties": {},
                    "additionalProperties": False,
                },
                "think": False,
                "stream": False,
                "keep_alive": "15m",
                "options": {"num_ctx": self.settings.context_tokens, "num_predict": 4},
            },
            timeout=httpx.Timeout(120, connect=CONNECT_TIMEOUT),
        )
        self.schema_supported = not formatUnavailable(result)
        if self.schema_supported:
            result.raise_for_status()

    async def generate(self, request: RagRequest, response: RagResponse) -> RagResponse:
        """Retry once without schema enforcement only if the runtime rejects it."""
        warnings = list(response.warnings)
        try:
            start = perf_counter()
            prompt = preparePrompt(
                request,
                response,
                context_tokens=self.settings.context_tokens,
                output_tokens=self.settings.output_tokens,
            )
            recordTime("prompt", start)
            if prompt.history_trimmed:
                warnings.append(
                    "context_trimmed: older history omitted; evidence preserved"
                )
            payload = {
                "model": self.settings.ollama_model,
                "stream": False,
                "keep_alive": "15m",
                "think": self.settings.ollama_think,
                "messages": prompt.messages,
                "options": {
                    "temperature": 0,
                    "num_ctx": self.settings.context_tokens,
                    "num_predict": self.settings.output_tokens,
                },
            }
            if self.schema_supported is not False:
                schema = GeneratedAnswer.model_json_schema()
                schema["properties"]["source_ids"]["items"]["enum"] = [
                    source.chunk_id for source in response.sources
                ]
                if response.question_type == "definition":
                    schema["properties"]["answer"]["enum"] = definitionOptions(response)
                elif response.guidance and response.guidance.reason:
                    # Legacy single-answer calls can introduce the steps with the
                    # reviewed channel reason. Repeating the full list exhausted
                    # the short output budget and duplicated the Python steps.
                    schema["properties"]["answer"]["enum"] = [response.guidance.reason]
                    schema["properties"]["source_ids"]["maxItems"] = 1
                payload["format"] = schema
            async with asyncio.timeout(self.settings.generation_timeout):
                start = perf_counter()
                result = await self.client.post("/api/chat", json=payload)
                if "format" in payload and formatUnavailable(result):
                    self.schema_supported = False
                    payload.pop("format")
                    result = await self.client.post("/api/chat", json=payload)
                recordTime("ollama", start)
                result.raise_for_status()
                if "format" in payload:
                    self.schema_supported = True
                try:
                    envelope = result.json()
                except ValueError as exc:
                    raise RagError(
                        "invalid_envelope", "Ollama returned a non-JSON envelope"
                    ) from exc
                start = perf_counter()
                answer = validateAnswer(envelope, response.sources)
                if answer.answer.casefold() == request.question.casefold():
                    raise RagError(
                        "echoed_request", "Model repeated the request without answering"
                    )
                content = composeExplanation(response, answer.answer)
                recordTime("validation", start)
                stats = measurements.get()
                if stats is not None:
                    for key in (
                        "load_duration",
                        "prompt_eval_duration",
                        "eval_duration",
                    ):
                        if key in envelope:
                            stats[key] = envelope[key] / 1e9
            if self.schema_supported is False:
                warnings.append(
                    "ollama_format: prompt_json; response validated locally"
                )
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
