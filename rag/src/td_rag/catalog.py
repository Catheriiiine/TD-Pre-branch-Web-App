"""Data-owned topic/task catalogue and bounded local content-file selection."""

import re
import unicodedata
from pathlib import Path

from pydantic import Field, ValidationError, model_validator

from td_rag.config import Settings
from td_rag.schemas import RagError, RagRequest, Schema, Task, Topic


class TopicEntry(Schema):
    """Names and literal aliases identify a topic without supplying answer facts."""

    id: Topic
    name: str = Field(min_length=1)
    aliases: list[str] = Field(min_length=1)
    channel_modifier: bool = False

    @model_validator(mode="after")
    def validateAliases(self) -> "TopicEntry":
        """Reject empty or duplicate aliases after case and Unicode normalization."""
        normalized = [normalizeAlias(alias) for alias in self.aliases]
        if any(not value for value in normalized) or len(set(normalized)) != len(
            normalized
        ):
            raise ValueError("aliases must be nonblank and unique")
        return self


class TaskEntry(Schema):
    """One stable task ID belongs to one registered topic."""

    id: Task
    name: str = Field(min_length=1)
    topic: Topic


class KnowledgeCatalog(Schema):
    """Versioned authoring contract; all references are checked before indexing."""

    format_version: int = Field(default=1, ge=1, le=1)
    files: list[str] = Field(min_length=1)
    topics: list[TopicEntry] = Field(min_length=1)
    tasks: list[TaskEntry] = Field(default_factory=list)

    @model_validator(mode="after")
    def validateReferences(self) -> "KnowledgeCatalog":
        """Reject duplicate IDs, alias collisions and unresolved task topics."""
        for field_name, values in (
            ("files", self.files),
            ("topics", [t.id for t in self.topics]),
            ("tasks", [t.id for t in self.tasks]),
        ):
            if any(not value.strip() for value in values) or len(values) != len(
                set(values)
            ):
                raise ValueError(f"{field_name}: values must be nonblank and unique")
        topics = {topic.id for topic in self.topics}
        if any(task.topic not in topics for task in self.tasks):
            raise ValueError("tasks.topic: unknown topic reference")
        aliases = [
            normalizeAlias(alias) for topic in self.topics for alias in topic.aliases
        ]
        if len(aliases) != len(set(aliases)):
            raise ValueError(
                "topics.aliases: the same alias cannot name different topics"
            )
        return self

    def topicForTask(self, task_id: Task | None) -> Topic | None:
        """Resolve a task without a Python product registry."""
        return next((task.topic for task in self.tasks if task.id == task_id), None)

    def topicName(self, topic_id: Topic) -> str:
        """Use the authored name, rather than an opaque ID, in follow-up searches."""
        return next(
            (topic.name for topic in self.topics if topic.id == topic_id),
            topic_id.replace("_", " "),
        )

    def validContext(self, request: RagRequest) -> bool:
        """Require registered, consistent caller-owned topic and task context."""
        topics = {topic.id for topic in self.topics}
        task_topic = self.topicForTask(request.active_task)
        return not (
            (request.active_task is not None and task_topic is None)
            or (request.active_topic is not None and request.active_topic not in topics)
            or (
                request.active_task
                and request.active_topic
                and task_topic != request.active_topic
            )
        )

    def matchTopics(self, question: str) -> list[Topic]:
        """Match literal phrases; prefer longer overlapping names over their parts."""
        text = normalizeAlias(question)
        matches = []
        for topic in self.topics:
            for alias in topic.aliases:
                pattern = r"(?<!\w)" + re.escape(normalizeAlias(alias)) + r"(?!\w)"
                matches.extend(
                    (match.start(), match.end(), topic.id)
                    for match in re.finditer(pattern, text)
                )
        selected = []
        for start, end, topic in sorted(
            matches, key=lambda match: (-(match[1] - match[0]), match[0], match[2])
        ):
            if not any(
                start < other_end and end > other_start
                for other_start, other_end, _ in selected
            ):
                selected.append((start, end, topic))
        topics = list(dict.fromkeys(topic for _, _, topic in sorted(selected)))
        if len(topics) > 1:
            modifiers = {topic.id for topic in self.topics if topic.channel_modifier}
            specific = [topic for topic in topics if topic not in modifiers]
            if specific:
                topics = specific
        return topics


def normalizeAlias(value: str) -> str:
    """Use the same whitespace, Unicode and case treatment for names and queries."""
    return " ".join(unicodedata.normalize("NFKC", value).casefold().split())


def loadCatalog(path: Path) -> KnowledgeCatalog:
    """Read a catalogue without importing model dependencies or fetching URLs."""
    try:
        return KnowledgeCatalog.model_validate_json(path.read_bytes())
    except (OSError, ValidationError, ValueError) as exc:
        raise RagError("invalid_catalog", f"{path}: {exc}") from exc


def defaultCatalog() -> KnowledgeCatalog:
    """Load the configured catalogue for standalone helpers and Python callers."""
    return loadCatalog(Settings().catalog_path)


def catalogFiles(catalog: KnowledgeCatalog, path: Path) -> list[Path]:
    """Limit source files to distinct JSON paths inside the catalogue directory."""
    root = path.parent.resolve()
    files = []
    for name in catalog.files:
        relative = Path(name)
        candidate = (root / relative).resolve()
        if (
            ":" in name
            or relative.is_absolute()
            or not candidate.is_relative_to(root)
            or candidate.suffix != ".json"
            or {"templates", "drafts"}.intersection(candidate.relative_to(root).parts)
        ):
            raise RagError(
                "invalid_catalog", f"{path}: files: disallowed content path {name}"
            )
        if candidate in files:
            raise RagError(
                "invalid_catalog", f"{path}: files: duplicate resolved path {name}"
            )
        files.append(candidate)
    return files
