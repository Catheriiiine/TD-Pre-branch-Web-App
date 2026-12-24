"""Generate predictable prose from supported source fields."""

from td_rag.config import MOCK_NOTICE
from td_rag.schemas import Facet, KnowledgeRecord, RagRequest, RagResponse


def templateAnswer(record: KnowledgeRecord, facet: Facet, wants_booking: bool) -> str:
    """Render only the selected policy facet and disclose simulated booking intent."""
    if facet == "preparation":
        content = "Sample preparation checklist:\n" + "\n".join(
            f"- {item}" for item in record.preparation_checklist
        )
    elif facet == "overview":
        content = (
            f"Sample channel: {record.recommended_channel}. {record.channel_reason}"
        )
    else:
        content = f"{record.content}\n" + "\n".join(
            f"{number}. {step}" for number, step in enumerate(record.steps, 1)
        )
    if wants_booking:
        content += (
            "\nYou can request a simulated appointment. No booking has been made."
        )
    return f"{MOCK_NOTICE}\n\n{content}"


class TemplateGenerator:
    """Use the validated canonical answer assembled by the pipeline."""

    async def generate(self, request: RagRequest, response: RagResponse) -> RagResponse:
        """Return the application-owned answer without external inference."""
        return response
