"""Record variants share Pydantic validation with editor JSON Schema output."""

from datetime import date
from typing import Annotated, Literal

from pydantic import ConfigDict, Field, TypeAdapter

from td_rag.schemas import (
    Channel,
    KnowledgeRecord,
    KnowledgeSection,
    ProcedureScope,
    Task,
    Topic,
)


class DefinitionSection(KnowledgeSection):
    """The supported educational section type."""

    type: Literal["definition"]


class ProcedureRecord(KnowledgeRecord):
    """A mock procedure; its topic can be resolved through the task catalogue."""

    kind: Literal["procedure"] = "procedure"
    task: Task
    scope: ProcedureScope
    content: str = Field(min_length=1)
    recommended_channel: Channel
    channel_reason: str = Field(min_length=1)
    steps: list[str] = Field(min_length=1)
    preparation_checklist: list[str] = Field(min_length=1)
    sections: list[KnowledgeSection] = Field(default_factory=list, max_length=0)
    provenance: Literal["mock"]
    review_status: Literal["sample_reviewed", "draft"]
    source_reference: str = Field(pattern=r"^mock://.+")


class EducationRecord(KnowledgeRecord):
    """A sourced definition, with no procedural or booking fields."""

    kind: Literal["education"]
    topic: Topic
    scope: None = None
    task: None = None
    content: Literal[""] = ""
    channel_reason: Literal[""] = ""
    recommended_channel: None = None
    alternative_channels: list[Channel] = Field(default_factory=list, max_length=0)
    appointment_purpose: None = None
    steps: list[str] = Field(default_factory=list, max_length=0)
    preparation_checklist: list[str] = Field(default_factory=list, max_length=0)
    sections: list[DefinitionSection] = Field(min_length=1)
    provenance: Literal["public_education"]
    review_status: Literal["source_reviewed", "draft"]
    source_reference: str = Field(pattern=r"^https://[^/\s]+(?:/.*)?$")
    source_title: str = Field(min_length=1)
    reviewed_at: date | None = None
    model_config = ConfigDict(
        json_schema_extra={
            "allOf": [
                {
                    "if": {
                        "properties": {"review_status": {"const": "source_reviewed"}},
                        "required": ["review_status"],
                    },
                    "then": {
                        "required": ["reviewed_at"],
                        "properties": {
                            "reviewed_at": {"type": "string", "format": "date"}
                        },
                    },
                }
            ]
        }
    )


RECORD_ADAPTER = TypeAdapter(
    Annotated[ProcedureRecord | EducationRecord, Field(discriminator="kind")]
)


def recordSchema() -> dict:
    """Export the array contract, including legacy procedures without a kind field."""
    return TypeAdapter(list[ProcedureRecord | EducationRecord]).json_schema() | {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "minItems": 1,
    }
