"""Strategy embeddings for research memory similarity search."""

import math
import re
from typing import Any

from quantos.core.enums import StrategyCategory
from quantos.models.domain import ResearchMemory, StrategyEmbedding, StrategyGenome

# Category dimensions for strategy vector space
CATEGORY_DIMENSIONS = [
    "momentum",
    "mean_reversion",
    "volatility",
    "options",
    "macro",
    "stat_arb",
    "trend_following",
    "event_driven",
]

EMBEDDING_DIM: int = len(CATEGORY_DIMENSIONS)


class EmbeddingEngine:
    """Generates and searches strategy embeddings without external ML deps."""

    def embed_genome(self, genome: StrategyGenome, outcome: str = "") -> StrategyEmbedding:
        text = f"{genome.hypothesis} {' '.join(genome.entry_rules)} {' '.join(genome.signals)}"
        category_vector = self._category_vector(genome)
        embedding = self._text_to_vector(text, category_vector)

        return StrategyEmbedding(
            strategy_id=genome.id,
            genome_name=genome.name,
            embedding=embedding,
            category_vector=category_vector,
            hypothesis=genome.hypothesis,
            outcome=outcome,
        )

    def embed_memory(self, memory: ResearchMemory) -> list[float]:
        text = f"{memory.hypothesis} {memory.lesson} {memory.summary}"
        cat_vec = self._infer_category_from_text(text)
        return self._text_to_vector(text, cat_vec)

    def find_similar(
        self,
        query_embedding: list[float],
        corpus: list[StrategyEmbedding],
        top_k: int = 5,
        threshold: float = 0.5,
    ) -> list[tuple[StrategyEmbedding, float]]:
        scored = []
        for item in corpus:
            sim = cosine_similarity(query_embedding, item.embedding)
            if sim >= threshold:
                scored.append((item, sim))
        scored.sort(key=lambda x: x[1], reverse=True)
        return scored[:top_k]

    def find_similar_memories(
        self,
        query_embedding: list[float],
        memories: list[ResearchMemory],
        top_k: int = 5,
    ) -> list[tuple[ResearchMemory, float]]:
        scored = []
        for mem in memories:
            emb = mem.embedding or self.embed_memory(mem)
            sim = cosine_similarity(query_embedding, emb)
            scored.append((mem, sim))
        scored.sort(key=lambda x: x[1], reverse=True)
        return scored[:top_k]

    def _category_vector(self, genome: StrategyGenome) -> dict[str, float]:
        vec = {d: 0.0 for d in CATEGORY_DIMENSIONS}
        mapping = {
            StrategyCategory.MOMENTUM: {"momentum": 1.0, "trend_following": 0.8},
            StrategyCategory.MEAN_REVERSION: {"mean_reversion": 1.0},
            StrategyCategory.VOLATILITY: {"volatility": 1.0},
            StrategyCategory.OPTIONS: {"options": 1.0, "volatility": 0.5},
            StrategyCategory.EVENT: {"event_driven": 1.0, "macro": 0.5},
            StrategyCategory.STAT_ARB: {"stat_arb": 1.0, "mean_reversion": 0.5},
            StrategyCategory.RELATIVE_VALUE: {"stat_arb": 0.8, "mean_reversion": 0.5},
        }

        for dim, weight in mapping.get(genome.category, {}).items():
            vec[dim] = weight

        text = " ".join(genome.signals + genome.entry_rules).lower()
        if "vix" in text or "vol" in text:
            vec["volatility"] = max(vec["volatility"], 0.7)
        if "rsi" in text or "oversold" in text:
            vec["mean_reversion"] = max(vec["mean_reversion"], 0.8)
        if "trend" in text or "ma" in text:
            vec["trend_following"] = max(vec["trend_following"], 0.8)

        return vec

    def _infer_category_from_text(self, text: str) -> dict[str, float]:
        text = text.lower()
        vec = {d: 0.0 for d in CATEGORY_DIMENSIONS}
        keywords = {
            "momentum": ["momentum", "trend", "breakout", "strength"],
            "mean_reversion": ["reversion", "oversold", "rsi", "mean-revert"],
            "volatility": ["volatility", "vix", "vol ", "ivr"],
            "options": ["option", "call", "put", "spread", "theta"],
            "macro": ["fed", "fomc", "rates", "inflation", "macro"],
            "stat_arb": ["pairs", "cointegration", "spread", "arb"],
            "trend_following": ["200-day", "moving average", "trend follow"],
            "event_driven": ["earnings", "event", "announcement"],
        }
        for dim, words in keywords.items():
            for w in words:
                if w in text:
                    vec[dim] = min(1.0, vec[dim] + 0.4)
        return vec

    def _text_to_vector(self, text: str, category_vector: dict[str, float]) -> list[float]:
        words = re.findall(r"\w+", text.lower())
        vec = [category_vector.get(d, 0.0) for d in CATEGORY_DIMENSIONS]

        for word in words:
            h = hash(word) % EMBEDDING_DIM
            vec[h] += 0.1

        magnitude = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [round(v / magnitude, 6) for v in vec]


def cosine_similarity(a: list[float], b: list[float]) -> float:
    if len(a) != len(b) or not a:
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    mag_a = math.sqrt(sum(x * x for x in a))
    mag_b = math.sqrt(sum(x * x for x in b))
    if mag_a == 0 or mag_b == 0:
        return 0.0
    return dot / (mag_a * mag_b)
