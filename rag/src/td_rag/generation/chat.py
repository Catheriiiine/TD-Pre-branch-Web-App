"""One inference allowance for both interpretation and conversational writing."""

import asyncio
import json
from dataclasses import dataclass, field
from time import perf_counter

import httpx

from td_rag.generation.ollama import OllamaGenerator
from td_rag.schemas import RagError
from td_rag.timing import PROCESSING_SECONDS, measurements, recordTime

INFERENCE_SECONDS = 6.5
MIN_WRITING_SECONDS = 3.0


@dataclass
class ChatInference:
    """Charge all Ollama calls to the same user turn, including queue time."""

    model: OllamaGenerator | None
    started: float
    spent: float = 0
    warnings: list[str] = field(default_factory=list)

    def remaining(self) -> float:
        """Leave time to validate and render the prepared response."""
        return min(
            INFERENCE_SECONDS - self.spent,
            self.started + PROCESSING_SECONDS - perf_counter(),
        )

    async def complete(
        self, stage: str, prompt: str, fields: dict[str, list[str]], tokens: int
    ) -> dict | None:
        """Request a short constrained completion without restarting the clock or retrying."""
        if not self.model:
            return None
        settings = self.model.settings
        remaining = self.remaining()
        if remaining <= 0 or (stage == "writing" and remaining < MIN_WRITING_SECONDS):
            self.warnings.append(f"{stage}_skipped: budget")
            return None
        schema = {
            "type": "object",
            "properties": {
                key: {"type": "string", "enum": choices}
                for key, choices in fields.items()
            },
            "required": list(fields),
            "additionalProperties": False,
        }
        payload = {
            "model": settings.ollama_model,
            "messages": [{"role": "user", "content": prompt}],
            "stream": False,
            "think": False,
            "keep_alive": "15m",
            "options": {
                "num_ctx": settings.context_tokens,
                "temperature": 0,
                "num_predict": tokens,
            },
        }
        if self.model.schema_supported is False:
            payload["messages"][0]["content"] += "\nReturn JSON matching " + json.dumps(
                schema
            )
        else:
            payload["format"] = schema
        start = perf_counter()
        try:
            response = await self.postWithinBudget(
                payload, min(remaining, settings.generation_timeout)
            )
            response.raise_for_status()
            envelope = response.json()
            if envelope["done"] is not True or envelope.get("done_reason") == "length":
                raise RagError("incomplete_output", "Incomplete response")
            stats = measurements.get()
            if stats is not None:
                for name in (
                    "load_duration",
                    "prompt_eval_duration",
                    "eval_duration",
                ):
                    if name in envelope:
                        stats[f"{stage}_{name}"] = envelope[name] / 1e9
            result = json.loads(envelope["message"]["content"])
            if (
                not isinstance(result, dict)
                or result.keys() != fields.keys()
                or any(result[key] not in choices for key, choices in fields.items())
            ):
                raise RagError("invalid_choice", "Unrecognized model response")
            return result
        except (TimeoutError, httpx.TimeoutException):
            reason = "timeout"
            self.model = None
        except httpx.HTTPError:
            reason = "connection_error"
            self.model = None
        except (ValueError, TypeError, KeyError, AttributeError):
            reason = "invalid_output"
        except RagError as exc:
            reason = exc.code
        finally:
            self.spent += perf_counter() - start
            recordTime(stage, start)
        self.warnings.append(f"{stage}_fallback: {reason}")
        return None

    async def postWithinBudget(self, payload: dict, seconds: float) -> httpx.Response:
        """Release the reply at the deadline even if the transport is still closing."""
        pending = asyncio.create_task(self.model.client.post("/api/chat", json=payload))
        try:
            done, _ = await asyncio.wait({pending}, timeout=seconds)
            if not done:
                raise TimeoutError
            return pending.result()
        finally:
            if not pending.done():
                pending.cancel()
                pending.add_done_callback(discardLateResponse)


def discardLateResponse(task: asyncio.Task) -> None:
    """Consume any transport error raised after a timed-out turn has returned."""
    if not task.cancelled():
        task.exception()
