import hashlib
import math
import re
import unicodedata

# Canonical academic synonym / concept groups to improve local semantic similarity
CONCEPT_SYNONYMS: dict[str, str] = {
    "bfs": "breadth_first_search",
    "breadth first search": "breadth_first_search",
    "dfs": "depth_first_search",
    "depth first search": "depth_first_search",
    "a*": "a_star_search",
    "a star": "a_star_search",
    "explain": "describe_concept",
    "describe": "describe_concept",
    "elaborate": "describe_concept",
    "illustrate": "describe_concept",
    "working": "operation_mechanism",
    "operates": "operation_mechanism",
    "operate": "operation_mechanism",
    "mechanism": "operation_mechanism",
    "principle": "operation_mechanism",
    "functioning": "operation_mechanism",
    "works": "operation_mechanism",
    "compare": "compare_contrast",
    "differentiate": "compare_contrast",
    "distinguish": "compare_contrast",
    "contrast": "compare_contrast",
    "advantages": "pros_cons",
    "disadvantages": "pros_cons",
    "merits": "pros_cons",
    "demerits": "pros_cons",
    "time complexity": "complexity_analysis",
    "space complexity": "complexity_analysis",
    "asymptotic": "complexity_analysis",
    "ai": "artificial_intelligence",
    "artificial intelligence": "artificial_intelligence",
    "ml": "machine_learning",
    "machine learning": "machine_learning",
    "nn": "neural_network",
    "neural network": "neural_network",
    "dbms": "database_management_system",
    "sql": "structured_query_language",
    "normalization": "database_normalization",
    "bcnf": "database_normalization",
    "acid": "transaction_acid",
    "deadlock": "concurrency_deadlock",
    "pv": "photovoltaic",
    "solar cell": "photovoltaic",
}

STOPWORDS = {
    "the", "a", "an", "is", "are", "was", "were", "of", "in", "on", "at", "to",
    "for", "with", "and", "or", "by", "from", "that", "this", "it", "how", "what",
    "which", "give", "using", "into", "their", "its", "be", "as", "step", "example",
    "suitable", "clearly",
}


def canonicalize_tokens(text: str) -> list[str]:
    norm = unicodedata.normalize("NFKC", text).lower()
    for phrase, canonical in sorted(CONCEPT_SYNONYMS.items(), key=lambda x: -len(x[0])):
        norm = re.sub(rf"\b{re.escape(phrase)}\b", f" {canonical} ", norm)
    tokens = re.findall(r"[a-z0-9_]+", norm)
    return [t for t in tokens if t not in STOPWORDS and len(t) > 1]


def compute_local_embedding(text: str, dim: int = 768) -> list[float]:
    """Generate a deterministic 768-dim L2-normalized semantic vector locally."""
    vec = [0.0] * dim
    tokens = canonicalize_tokens(text)
    if not tokens:
        tokens = [text.lower().strip() or "empty"]

    # Unigrams (weighted strongly for canonical academic concepts)
    for tok in tokens:
        weight = 4.5 if "_" in tok else 1.8
        _accumulate_hash(vec, f"u:{tok}", weight, dim)
        padded = f"^{tok}$"
        for i in range(max(1, len(padded) - 2)):
            _accumulate_hash(vec, f"c:{padded[i:i+3]}", 0.12, dim)

    # Bigrams
    for i in range(len(tokens) - 1):
        _accumulate_hash(vec, f"b:{tokens[i]}_{tokens[i+1]}", 1.0, dim)

    norm = math.sqrt(sum(v * v for v in vec))
    if norm > 0:
        vec = [round(v / norm, 6) for v in vec]
    return vec


def _accumulate_hash(vec: list[float], feature: str, weight: float, dim: int) -> None:
    digest = hashlib.blake2b(feature.encode("utf-8"), digest_size=8).digest()
    idx1 = int.from_bytes(digest[:4], "big") % dim
    idx2 = int.from_bytes(digest[4:], "big") % dim
    sign1 = 1.0 if digest[0] % 2 == 0 else -1.0
    sign2 = 1.0 if digest[1] % 2 == 0 else -1.0
    vec[idx1] += sign1 * weight
    vec[idx2] += sign2 * (weight * 0.5)


def cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0
    dot = sum(a * b for a, b in zip(vec_a, vec_b))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return max(-1.0, min(1.0, dot / (norm_a * norm_b)))
