"""Small local BM25 index with deterministic, negation-preserving tokenization."""

import math
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from td_rag.config import BM25_B, BM25_K1


def tokenize(text: str) -> list[str]:
    """Normalize Unicode and case without removing negation or stemming terms."""
    return re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", text).casefold())


@dataclass
class LexicalIndex:
    """Store term frequencies derived from the same versioned chunks as vectors."""

    documents: list[dict[str, int]]

    @classmethod
    def build(cls, texts: list[str]) -> "LexicalIndex":
        """Create inspectable JSON-serializable lexical statistics."""
        return cls([dict(Counter(tokenize(text))) for text in texts])

    def score(self, query: str) -> NDArray[np.float32]:
        """Compute nonnegative BM25 scores; zero means no lexical evidence."""
        lengths = [sum(document.values()) for document in self.documents]
        average = (sum(lengths) / len(lengths) if lengths else 0.0) or 1.0
        scores = np.zeros(len(lengths), dtype=np.float32)
        for term in set(tokenize(query)):
            frequency = sum(term in document for document in self.documents)
            inverse = math.log(1 + (len(lengths) - frequency + 0.5) / (frequency + 0.5))
            for index, document in enumerate(self.documents):
                count = document.get(term, 0)
                norm = BM25_K1 * (1 - BM25_B + BM25_B * lengths[index] / average)
                scores[index] += inverse * count * (BM25_K1 + 1) / (count + norm)
        return scores
