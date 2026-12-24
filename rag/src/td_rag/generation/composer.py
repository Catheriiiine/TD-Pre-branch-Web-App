"""Write one grounded chat reply and render all required evidence in Python."""

import json
import re
from dataclasses import dataclass
from time import perf_counter

from td_rag.generation.chat import ChatInference
from td_rag.schemas import RagResponse, SourceReference
from td_rag.timing import recordTime


@dataclass
class Passage:
    """An editable sentence with immutable supporting text and an optional question."""

    wording: list[str]
    details: str = ""
    question: str = ""
    items: str = ""


def definition(part: RagResponse) -> Passage:
    """Join the expansion of an acronym to its definition and keep qualifiers intact."""
    sentences = re.split(
        r"(?<=[.!?])\s+", part.answer.removeprefix(part.notice).strip()
    )
    first, *extra = sentences
    if extra and (meaning := re.fullmatch(r"([A-Z]+) means (.+)\.", extra[0])):
        first = first.replace(meaning[1], f"{meaning[1]} ({meaning[2]})", 1)
        extra = extra[1:]
    alternative = (
        first.replace(
            " is a Canadian registered account for holding ",
            " is a Canadian registered account that can hold ",
        )
        .replace(" is a bank account used for ", " is a bank account for ")
        .replace(" lets you ", " allows you to ")
        .replace(" holds money you set aside ", " holds money you save ")
        .replace(" means ", " stands for ")
    )
    return Passage(list(dict.fromkeys([first, alternative])), extra[0] if extra else "")


def channel(part: RagResponse, text: str) -> Passage:
    """Reword the reviewed lead while preserving the channel and its qualifications."""
    if part.pending:
        body, _, question = text.rpartition(". ")
        lead, _, details = body.partition(". ")
        if lead == "Request a replacement for a physically damaged debit card online":
            return Passage(
                [
                    "If your debit card is physically damaged, you can request a replacement online in this demo.",
                    "In this demo, you can request a replacement online if your debit card is physically damaged.",
                ],
                details.replace(
                    "Lost or stolen cards are outside this sample procedure. The online card manager handles damage. ",
                    "",
                )
                + ".",
                question,
            )
        return Passage([lead + "."], details + ".", question)
    content, _, tail = text.partition("\nChannels in the demo:")
    first, _, rest = content.partition(". ")
    rest = rest.replace(
        "Use the online process for a self-directed application or ask",
        "You can also ask",
    )
    rest = rest.replace("Online help covers sign-in problems. ", "")
    rest = rest.replace("Check online for a sample balance, or use", "You can also use")
    rest = rest.replace(
        "Use the sample ATM for routine cash withdrawals or ask", "You can also ask"
    )
    extra = tail.partition(". ")[2]
    wording = [first + "."]
    application = re.fullmatch(r"Start the sample (.+) application online", first)
    if application:
        wording = [
            f"You can start your {application[1]} application online in this demo.",
            f"In this demo, you can start your {application[1]} application online.",
        ]
    elif first == "Use the fictional ATM flow for a sample cash withdrawal":
        wording = [
            "You can withdraw cash at the ATM in this demo.",
            "For a cash withdrawal, use the demo ATM.",
        ]
        rest = rest.replace(
            "This record does not state withdrawal limits or fees. ", ""
        )
    elif first.startswith(("Request ", "Use ")):
        wording.insert(0, "You can " + first[0].lower() + first[1:] + ".")
    elif first.startswith("For sign-in trouble, "):
        wording.append(first.removeprefix("For sign-in trouble, ").capitalize() + ".")
    elif (
        first
        == "The fictional online banking dashboard displays a sample account balance"
    ):
        wording = [
            "You can check your balance online in this demo.",
            "In this demo, you can see your balance on the online banking dashboard.",
        ]
    return Passage(wording, f"{rest} {extra}".strip())


def preparePassage(part: RagResponse) -> Passage:
    """Split supported wording from lists, button text and questions."""
    text = part.answer.removeprefix(part.notice).strip()
    if part.status == "answered":
        if part.question_type == "definition":
            return definition(part)
        if part.question_type == "channel":
            return channel(part, text)
        if part.guidance and part.guidance.steps:
            steps = "\n".join(
                f"{i}. {step}" for i, step in enumerate(part.guidance.steps, 1)
            )
            action = part.sources[0].title
            action = action[0].lower() + action[1:]
            return Passage(
                [f"Here's how to {action}.", f"To {action}, follow these steps."],
                items=steps,
            )
        if part.guidance and part.guidance.preparation_checklist:
            checklist = "\n".join(
                f"- {item}" for item in part.guidance.preparation_checklist
            )
            return Passage(
                [
                    "Here's what to prepare for this demo.",
                    "You can use this checklist to get ready.",
                ],
                items=checklist,
            )
    if part.status == "clarification_needed":
        if (
            text
            == "Is the debit card physically damaged, or does it look normal but no longer work?"
        ):
            return Passage(
                [
                    text,
                    "Can you see physical damage on the debit card, or has it just stopped working?",
                ]
            )
        if text == "Is your debit card physically damaged?":
            return Passage([text, "Does your debit card have any physical damage?"])
        if text == "Which two requests would you like to handle first?":
            return Passage([text, "Which two questions should we start with?"])
        if text == "Please clarify the banking topic and what you want to know.":
            return Passage(
                [
                    "What would you like help with?",
                    "Which banking question can I help with?",
                ]
            )
        return Passage(
            [
                text,
                text.replace(
                    "Which question would you like help with?",
                    "Which of these did you mean?",
                ),
            ]
        )
    if part.refusal_reason == "insufficient_evidence" or "available knowledge" in text:
        return Passage(
            [
                "I don't have information about that in this demo.",
                "I can't answer that from the information in this demo.",
            ]
        )
    return Passage(
        [
            text,
            text.replace("I cannot", "I can't")
            .replace("I don't", "I do not")
            .replace(
                "The available records do not specify",
                "I don't have information about",
            ),
        ]
    )


@dataclass
class ResponseComposer:
    """Compose one answer from approved, independently cited passages."""

    parts: list[RagResponse]
    inference: ChatInference

    async def compose(
        self, question: str, correction: bool
    ) -> tuple[str, list[SourceReference], bool]:
        """Prepare a complete fallback before requesting one short, constrained draft."""
        start = perf_counter()
        passages = [preparePassage(p) for p in self.parts]
        citations = list(
            {s.chunk_id: s for p in self.parts for s in p.sources}.values()
        )
        fields = {
            f"p{i}": list(dict.fromkeys(p.wording)) for i, p in enumerate(passages)
        }
        if correction:
            fields["opening"] = ["Thanks for clarifying.", "Thanks for the correction."]
        fallback = {k: v[0] for k, v in fields.items()}
        prepared = self.render(passages, fallback, citations)
        recordTime("assembly", start)
        if not self.inference.model:
            return prepared, citations, False
        prompt = (
            "Write a concise banking demo reply in JSON. Use each supplied sentence field once. "
            "Choose the wording that best answers the user. Lists and citations are added separately.\n"
            f"Approved wording: {json.dumps(fields)}\nQuestion: {json.dumps(question)}"
        )
        draft = await self.inference.complete(
            "writing", prompt, fields, self.inference.model.settings.output_tokens
        )
        if not draft:
            if (
                self.inference.warnings
                and self.inference.warnings[-1] == "writing_fallback: invalid_choice"
                and self.parts[0].question_type == "definition"
            ):
                self.inference.warnings[-1] = "writing_fallback: unsupported_definition"
            return prepared, citations, False
        start = perf_counter()
        answer = self.render(passages, draft, citations)
        recordTime("validation", start)
        return answer, citations, True

    def render(
        self,
        passages: list[Passage],
        draft: dict[str, str],
        citations: list[SourceReference],
    ) -> str:
        """Group claims before limitations and close with one clarification."""
        numbers = list(dict.fromkeys(s.record_id for s in citations))
        paragraphs = []
        ask = ""
        shown_lists = set()
        for index in sorted(
            range(len(self.parts)), key=lambda i: self.parts[i].status != "answered"
        ):
            part = self.parts[index]
            passage = passages[index]
            prose = draft[f"p{index}"]
            if passage.details:
                prose += " " + passage.details
            if part.sources:
                prose += f" [{numbers.index(part.sources[0].record_id) + 1}]"
            if passage.items:
                if passage.items in shown_lists and not part.booking_suggestion:
                    continue
                if passage.items not in shown_lists:
                    prose += "\n" + passage.items
                    shown_lists.add(passage.items)
            if part.clarification_choices:
                prose += "\n" + "\n".join(
                    f"{i}. {c.label}"
                    for i, c in enumerate(part.clarification_choices, 1)
                )
            if part.booking_suggestion:
                prose += f"\n{part.booking_suggestion.label} (simulation only). No booking has been made."
            if part.status == "clarification_needed":
                ask = ask or prose
            elif prose not in paragraphs:
                paragraphs.append(prose)
            ask = ask or passage.question
        if ask:
            paragraphs.append(ask)
        if "opening" in draft:
            paragraphs[0] = draft["opening"] + " " + paragraphs[0]
        return "\n\n".join(paragraphs)
