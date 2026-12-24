"""HTTP adapter tests without a running Ollama service."""

import json

import httpx
import pytest
from td_rag.config import Settings
from td_rag.generation.ollama import OllamaGenerator
from td_rag.schemas import RagRequest


async def test_structured_ollama_response_preserves_canonical_fields(make_pipeline):
    def handle(request):
        """Return one valid cited answer and inspect the outgoing contract."""
        payload = json.loads(request.content)
        assert payload["model"] == Settings().ollama_model
        assert payload["stream"] is False
        assert payload["format"]["additionalProperties"] is False
        assert payload["format"]["properties"]["answer"]["enum"] == [
            pipeline.records["mock-tfsa"].channel_reason
        ]
        assert set(payload["format"]["properties"]["source_ids"]["items"]["enum"]) == {
            "mock-tfsa:overview:0",
            "mock-tfsa:procedure:0",
        }
        return httpx.Response(
            200,
            json={
                "done": True,
                "message": {
                    "content": json.dumps(
                        {
                            "answer": "This sample TFSA procedure starts online.",
                            "source_ids": ["mock-tfsa:overview:0"],
                        }
                    )
                },
            },
        )

    generator = OllamaGenerator(Settings(), httpx.MockTransport(handle))
    pipeline = make_pipeline(generator=generator)
    result = await pipeline.answer(RagRequest(question="Open a TFSA"))
    assert result.generation_mode == "ollama"
    assert result.guidance.recommended_channel == "online"
    assert result.notice.startswith("Simulated")


@pytest.mark.parametrize(
    "fault", ["timeout", "unavailable", "bad_json", "invented_source", "truncated"]
)
async def test_bad_model_output_uses_visible_fallback(make_pipeline, fault):
    def handle(request):
        """Simulate each provider failure independently."""
        if fault == "timeout":
            raise httpx.ReadTimeout("slow")
        if fault == "unavailable":
            return httpx.Response(503)
        content = (
            "invalid"
            if fault == "bad_json"
            else json.dumps(
                {
                    "answer": "Example",
                    "source_ids": ["invented"],
                }
            )
        )
        return httpx.Response(
            200, json={"done": fault != "truncated", "message": {"content": content}}
        )

    generator = OllamaGenerator(Settings(), httpx.MockTransport(handle))
    response = await make_pipeline(generator=generator).answer(
        RagRequest(question="Open a TFSA")
    )
    assert response.generation_mode == "template"
    assert response.warnings
    assert "sample" in response.answer.lower()


@pytest.mark.parametrize(
    "content",
    [
        {
            "answer": "Your appointment is confirmed.",
            "source_ids": ["mock-tfsa:overview:0"],
        },
        {
            "answer": "This is verified TD policy.",
            "source_ids": ["mock-tfsa:overview:0"],
        },
    ],
)
async def test_authority_and_booking_claims_are_rejected(make_pipeline, content):
    def handle(request):
        """Return a syntactically valid answer that violates the booking boundary."""
        return httpx.Response(
            200, json={"done": True, "message": {"content": json.dumps(content)}}
        )

    response = await make_pipeline(
        generator=OllamaGenerator(Settings(), httpx.MockTransport(handle))
    ).answer(RagRequest(question="Open a TFSA"))
    assert response.generation_mode == "template"
    assert response.warnings


async def test_non_object_envelope_falls_back(make_pipeline):
    def handle(request):
        """Return invalid envelope structure instead of raising an HTTP error."""
        return httpx.Response(200, json=[])

    result = await make_pipeline(
        generator=OllamaGenerator(Settings(), httpx.MockTransport(handle))
    ).answer(RagRequest(question="Open a TFSA"))
    assert result.generation_mode == "template"
    assert result.warnings


async def test_oversized_prompt_does_not_call_ollama(make_pipeline):
    def handle(request):
        """Fail if prompt limits are not checked before issuing HTTP."""
        raise AssertionError("Oversized prompts must not reach Ollama")

    result = await make_pipeline(
        generator=OllamaGenerator(
            Settings(context_tokens=2048), httpx.MockTransport(handle)
        )
    ).answer(
        RagRequest(
            question="Open a TFSA? " + "x" * 1980,
        )
    )
    assert result.generation_mode == "template"
    assert result.warnings


async def test_history_is_trimmed_instead_of_losing_generation(make_pipeline):
    from td_rag.schemas import ConversationTurn

    def handle(request):
        """Check that essential evidence survives history eviction."""
        body = json.loads(request.content)
        payload = json.loads(body["messages"][1]["content"])
        assert payload["history"] == []
        assert payload["evidence"]
        assert payload["question"] == "Open a TFSA"
        assert body["think"] is False
        return httpx.Response(
            200,
            json={
                "done": True,
                "message": {
                    "content": json.dumps(
                        {
                            "answer": "The sample starts online.",
                            "source_ids": ["mock-tfsa:overview:0"],
                        }
                    )
                },
            },
        )

    generator = OllamaGenerator(Settings(), httpx.MockTransport(handle))
    result = await make_pipeline(generator=generator).answer(
        RagRequest(
            question="Open a TFSA",
            history=[ConversationTurn(role="user", content="x" * 2000)],
        )
    )
    assert result.generation_mode == "ollama"
    assert any(w.startswith("context_trimmed:") for w in result.warnings)


async def test_unsupported_schema_retries_once_and_remembers_runtime(make_pipeline):
    requests = []

    def handle(request):
        """Require negotiation once and local JSON validation on later calls."""
        body = json.loads(request.content)
        requests.append(body)
        if "format" in body:
            return httpx.Response(
                501, json={"error": "structured output is unavailable"}
            )
        return httpx.Response(
            200,
            json={
                "done": True,
                "message": {
                    "content": json.dumps(
                        {
                            "answer": "This is not verified TD policy. The sample starts online.",
                            "source_ids": ["mock-tfsa:overview:0"],
                        }
                    )
                },
            },
        )

    generator = OllamaGenerator(Settings(), httpx.MockTransport(handle))
    pipeline = make_pipeline(generator=generator)
    for _ in range(2):
        result = await pipeline.answer(RagRequest(question="Open a TFSA"))
        assert result.generation_mode == "ollama"
        assert any(w.startswith("ollama_format:") for w in result.warnings)
    assert len(requests) == 3
    assert "format" in requests[0]
    assert all("format" not in body for body in requests[1:])


@pytest.mark.parametrize("status", [400, 500, 501, 503])
async def test_generic_server_failures_do_not_disable_validation(make_pipeline, status):
    calls = []

    def handle(request):
        """An unrelated server error is not permission to change response format."""
        calls.append(request)
        return httpx.Response(status, json={"error": "unrelated server failure"})

    result = await make_pipeline(
        generator=OllamaGenerator(Settings(), httpx.MockTransport(handle))
    ).answer(RagRequest(question="Open a TFSA"))
    assert len(calls) == 1
    assert f"http_{status}" in result.warnings[-1]


@pytest.mark.parametrize(
    "answer,reason",
    [
        ({"answer": "Fake answer", "source_ids": ["invented"]}, "unknown_source"),
        (
            {
                "answer": "Your booking is confirmed.",
                "source_ids": ["mock-tfsa:overview:0"],
            },
            "unsupported_claim",
        ),
        (
            {
                "answer": "Not only is this official, it is verified.",
                "source_ids": ["mock-tfsa:overview:0"],
            },
            "unsupported_claim",
        ),
    ],
)
async def test_prompt_json_mode_keeps_validation(make_pipeline, answer, reason):
    def handle(request):
        """Return JSON that parses but is not an acceptable sourced answer."""
        return httpx.Response(
            200, json={"done": True, "message": {"content": json.dumps(answer)}}
        )

    generator = OllamaGenerator(Settings(), httpx.MockTransport(handle))
    generator.schema_supported = False
    result = await make_pipeline(generator=generator).answer(
        RagRequest(question="Open a TFSA")
    )
    assert result.generation_mode == "template"
    assert reason in result.warnings[-1]
