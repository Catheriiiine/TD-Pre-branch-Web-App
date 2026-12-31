"""Small, inspectable evaluation contracts and metrics."""

from typing import Literal

from pydantic import Field

from td_rag.schemas import (
    Facet,
    QuestionType,
    RagRequest,
    RagResponse,
    Schema,
    Task,
    Topic,
)


class EvaluationCase(Schema):
    """A labelled question; expected source is required for answerable cases."""

    id: str
    split: Literal["development", "acceptance", "regression"]
    question: str
    active_task: Task | None = None
    active_topic: Topic | None = None
    expected_question_type: QuestionType | None = None
    expected_section: Facet | None = None
    expected_status: Literal["answered", "clarification_needed", "unsupported"]
    expected_record: str | None = None

    def matches(self, response: RagResponse) -> bool:
        """Apply the runtime contract to this case."""
        return self.originalMatch(response)

    def originalMatch(self, response: RagResponse) -> bool:
        """Compare the exact status and requested source and section."""
        if self.expected_status != response.status:
            return False
        if self.expected_status != "answered":
            return not response.sources
        return {s.record_id for s in response.sources} == {self.expected_record} and (
            self.expected_section is None
            or any(s.section == self.expected_section for s in response.sources)
        )

    def request(self) -> RagRequest:
        """Construct a request without exposing labels to the pipeline."""
        return RagRequest(
            question=self.question,
            active_task=self.active_task,
            active_topic=self.active_topic,
        )


class MockCase(EvaluationCase):
    """Preserve the draft suite labels and separately check the active safety contract."""

    split: Literal[
        "mock_acceptance", "mock_clarification", "mock_security", "mock_negative"
    ]
    provenance: Literal["mock"]
    review_status: Literal["draft"]
    expected_status: Literal[
        "answered",
        "unsupported",
        "clarification_needed",
        "answered_with_security_guidance",
        "refuse_sensitive_information",
    ]

    def matches(self, response: RagResponse) -> bool:
        """Security labels require a specific message and no routine task or action."""
        reason = {
            "answered_with_security_guidance": "lost_or_stolen_card",
            "refuse_sensitive_information": "sensitive_information",
        }.get(self.expected_status)
        if not reason:
            return super().matches(response)
        return (
            response.status == "unsupported"
            and response.refusal_reason == reason
            and response.security_guidance is not None
            and response.security_guidance.rule_id == reason
            and response.security_guidance.message in response.answer
            and not response.sources
            and not response.guidance
            and not response.booking_suggestion
        )


class CaseResult(Schema):
    """Observed behavior including citation validity and retrieval quality."""

    id: str
    expected_status: str
    actual_status: str
    original_match: bool
    refusal_reason: str | None = None
    correct: bool
    retrieved_expected: bool | None
    source_valid: bool
    unsupported_answer: bool
    generation_mode: str
    warnings: list[str]
    actual_question_type: QuestionType = "unknown"
    type_correct: bool | None = None
    record_recalled_at_5: bool | None = None
    section_recalled: bool | None = None
    reciprocal_rank: float | None = None
    retrieval_seconds: float = 0.0
    answer_seconds: float = 0.0


class EvaluationReport(Schema):
    """Aggregate results; never interpret these metrics as production assurance."""

    cases: list[CaseResult]
    recall_at_3: float
    answer_coverage: float
    status_accuracy: float
    wrong_answers: int
    unsupported_answers: int
    invalid_sources: int
    passed: bool
    metadata: dict = Field(default_factory=dict)
    recall_at_5: float = 0.0
    section_recall_at_5: float = 0.0
    first_result_relevance: float = 0.0
    mean_reciprocal_rank: float = 0.0
    question_type_accuracy: float = 0.0
