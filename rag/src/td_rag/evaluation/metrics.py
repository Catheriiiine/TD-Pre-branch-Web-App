"""Small, inspectable evaluation contracts and metrics."""

from typing import Literal

from pydantic import Field

from td_rag.schemas import Facet, QuestionType, RagRequest, Schema, Task, Topic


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

    def request(self) -> RagRequest:
        """Construct a request without exposing labels to the pipeline."""
        return RagRequest(
            question=self.question,
            active_task=self.active_task,
            active_topic=self.active_topic,
        )


class CaseResult(Schema):
    """Observed behavior including citation validity and retrieval quality."""

    id: str
    expected_status: str
    actual_status: str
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
