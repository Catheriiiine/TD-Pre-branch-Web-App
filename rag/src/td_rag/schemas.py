"""Public contracts independent of FastAPI and old backend drafts."""

from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from td_rag.config import MAX_HISTORY, MAX_MESSAGE, MOCK_NOTICE

Channel = Literal["online", "atm", "phone", "branch"]
Identifier = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]{0,63}$")]
Task = Identifier
Topic = Identifier
Facet = Literal["definition", "overview", "procedure", "preparation"]
QuestionType = Literal[
    "definition", "procedure", "channel", "preparation", "appointment", "unknown"
]
Provenance = Literal["mock", "public_education"]


class KnowledgeSection(BaseModel):
    """One authored section whose qualifiers stay with its evidence."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    type: Facet
    text: str = Field(min_length=1)


class Schema(BaseModel):
    """Reject extra fields and strip accidental surrounding whitespace."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


ScopePhrase = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class RequiredCondition(Schema):
    """One source prerequisite, with alternative ways a customer can state it."""

    phrases: list[ScopePhrase] = Field(min_length=1)
    question: ScopePhrase


class ProcedureScope(Schema):
    """Literal action cues and conditions used after semantic retrieval."""

    actions: list[ScopePhrase] = Field(min_length=1)
    excludes: list[ScopePhrase] = Field(default_factory=list)
    condition: RequiredCondition | None = None


class KnowledgeRecord(Schema):
    """Normalize legacy mock procedures and reviewed educational documents."""

    id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    kind: Literal["procedure", "education"] = "procedure"
    topic: Topic | None = None
    task: Task | None = None
    keywords: list[str] = Field(min_length=1)
    scope: ProcedureScope | None = None
    content: str = ""
    recommended_channel: Channel | None = None
    alternative_channels: list[Channel] = Field(default_factory=list)
    channel_reason: str = ""
    steps: list[str] = Field(default_factory=list)
    preparation_checklist: list[str] = Field(default_factory=list)
    appointment_purpose: Task | None = None
    sections: list[KnowledgeSection] = Field(default_factory=list)
    coverage: list[str] = Field(default_factory=list)
    exclusions: list[str] = Field(default_factory=list)
    provenance: Provenance
    version: str = Field(min_length=1)
    review_status: Literal["sample_reviewed", "source_reviewed", "draft"]
    source_reference: str = Field(min_length=1)
    source_title: str = ""
    reviewed_at: date | None = None
    published_at: date | None = None

    @model_validator(mode="after")
    def validateDocument(self) -> "KnowledgeRecord":
        """Keep real education separate from fictional task instructions."""
        if self.kind == "procedure":
            if not (
                self.task
                and self.content
                and self.recommended_channel
                and self.channel_reason
                and self.steps
                and self.preparation_checklist
            ):
                raise ValueError(
                    "Mock procedures require task, channel, steps and preparation"
                )
            if self.provenance != "mock" or self.review_status not in {
                "sample_reviewed",
                "draft",
            }:
                raise ValueError("Procedures must retain mock provenance")
            if self.recommended_channel in self.alternative_channels or len(
                set(self.alternative_channels)
            ) != len(self.alternative_channels):
                raise ValueError(
                    "Alternative channels must be distinct from each other and the primary channel"
                )
            if self.sections:
                raise ValueError("Legacy procedure fields define its sections")
        else:
            if self.review_status != "draft" and not self.reviewed_at:
                raise ValueError(
                    "reviewed_at: reviewed education requires a review date"
                )
            if (
                self.provenance != "public_education"
                or not self.topic
                or not self.sections
                or not self.source_title
                or not self.source_reference.startswith("https://")
                or self.review_status not in {"source_reviewed", "draft"}
            ):
                raise ValueError(
                    "Education requires reviewed public-source metadata and sections"
                )
            if (
                self.task
                or self.recommended_channel
                or self.alternative_channels
                or self.steps
                or self.preparation_checklist
                or self.appointment_purpose
                or self.content
                or self.channel_reason
            ):
                raise ValueError(
                    "Education cannot contain mock procedure or booking fields"
                )
            if any(section.type != "definition" for section in self.sections):
                raise ValueError("This education milestone supports definitions only")
        for values in (
            self.keywords,
            self.steps,
            self.preparation_checklist,
            self.coverage,
            self.exclusions,
        ):
            if any(not value.strip() for value in values):
                raise ValueError("Document lists cannot contain blank items")
        return self


class Chunk(Schema):
    """A source section and its stable citation identifier."""

    id: str
    record_id: str
    task: Task | None
    facet: Facet
    text: str
    topic: Topic
    kind: Literal["procedure", "education"]
    provenance: Provenance
    version: str
    search_text: str


class ConversationTurn(Schema):
    """Caller-supplied recent context, never stored by the pipeline."""

    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=MAX_MESSAGE)


class ClarificationChoice(Schema):
    """A supported question that the caller may select explicitly."""

    id: str
    label: str
    question: str


class InterpretedRequest(Schema):
    """A requested detail, independent of the evidence eventually returned."""

    topic: Topic | None = None
    candidate_task: Task | None = None
    intent: QuestionType | Literal["check_functionality"] = "unknown"


class MessageInterpretation(Schema):
    """Bounded caller-owned interpretation. A possible condition cannot authorize a task."""

    requests: list[InterpretedRequest] = Field(max_length=2)
    mentioned_topics: list[Topic] = Field(default_factory=list)
    topic_changed: bool = False
    correction: bool = False
    use_previous_context: bool = False
    reported_condition: (
        Literal["possible_damage", "physical_damage", "malfunction"] | None
    ) = None
    missing_information: list[str] = Field(default_factory=list)
    resolution_method: Literal["python", "ollama"] = "python"


class PendingClarification(Schema):
    """A question with scoped choices or a missing procedure prerequisite."""

    question: str
    missing: Literal["card_type", "physical_damage", "access_problem"] | None = None
    task: Task | None = None
    topic: Topic | None = None
    choices: list[ClarificationChoice] = Field(default_factory=list, max_length=3)


class ConversationContext(Schema):
    """Bounded context passed back by the caller for the next turn."""

    interpretation: MessageInterpretation | None = None
    pending: PendingClarification | None = None
    booking_declined: bool = False
    confirmed_condition: Task | None = None
    active_task: Task | None = None
    active_topic: Topic | None = None
    history: list[ConversationTurn] = Field(
        default_factory=list, max_length=MAX_HISTORY
    )


class RagRequest(ConversationContext):
    """One question with optional caller-owned context."""

    question: str = Field(min_length=1, max_length=MAX_MESSAGE)


class SourceReference(Schema):
    """Application-owned source metadata; not generated by the language model."""

    record_id: str
    chunk_id: str
    title: str
    excerpt: str
    source_reference: str
    provenance: Provenance = "mock"
    source_title: str = ""
    reviewed_at: date | None = None
    version: str = "1"
    section: Facet = "overview"


class Guidance(Schema):
    """Canonical facts copied from a validated record."""

    recommended_channel: Channel | None = None
    alternative_channels: list[Channel] = Field(default_factory=list)
    reason: str = ""
    steps: list[str] = Field(default_factory=list)
    preparation_checklist: list[str] = Field(default_factory=list)


class BookingSuggestion(Schema):
    """Advisory request only; does not reserve or confirm an appointment."""

    type: Literal["suggest_booking"] = "suggest_booking"
    label: Literal["Request appointment"] = "Request appointment"
    purpose: Task
    source_ids: list[str]


class SecurityGuidance(Schema):
    """Application-owned safety message, separate from procedure evidence."""

    rule_id: str
    message: str
    version: str
    provenance: Literal["mock"] = "mock"


class RagResponse(Schema):
    """Stable result contract for CLI and future backend integration."""

    status: Literal["answered", "clarification_needed", "unsupported"]
    answer: str
    refusal_reason: str | None = None
    security_guidance: SecurityGuidance | None = None
    resolved_task: Task | None = None
    resolved_topic: Topic | None = None
    question_type: QuestionType = "unknown"
    pending: PendingClarification | None = None
    clarification_choices: list[ClarificationChoice] = Field(default_factory=list)
    guidance: Guidance | None = None
    sources: list[SourceReference] = Field(default_factory=list)
    booking_suggestion: BookingSuggestion | None = None
    generation_mode: Literal["template", "ollama"] = "template"
    warnings: list[str] = Field(default_factory=list)
    notice: str = MOCK_NOTICE


class RagTurnResponse(Schema):
    """Ordered responses with independent sources and a single next context."""

    parts: list[RagResponse] = Field(min_length=1, max_length=2)
    next_context: ConversationContext
    answer: str = ""
    citations: list[SourceReference] = Field(default_factory=list)
    response_mode: Literal["template", "ollama"] = "template"
    intent_method: Literal["python", "ollama"] = "python"


class GeneratedAnswer(Schema):
    """Only prose and citations are requested from Ollama."""

    answer: str = Field(min_length=1, max_length=MAX_MESSAGE)
    source_ids: list[str] = Field(min_length=1)


class RagError(Exception):
    """Operational error that a backend can map to its own error response."""

    def __init__(self, code: str, message: str):
        """Attach a stable machine-readable code without exposing request text."""
        self.code = code
        super().__init__(message)
