"""Pure text and ranking helpers used by retrieval. No models or database."""

from __future__ import annotations

import re

from langchain_core.documents import Document

from .schemas import TicketInput

RETRIEVAL_K = 10

RRF_K = 60

# The score of a document that both searches put first.
BEST_RRF_SCORE = 2 / (RRF_K + 1)


def rank_by_fusion(candidates: list[dict], top_k: int) -> list[dict]:
    """Keep the order of the two searches. Used when the reranker is turned off."""
    ranked = sorted(candidates, key=lambda c: c["rrf_score"], reverse=True)
    return [
        {
            "content": c["document"].page_content,
            "metadata": c["document"].metadata or {},
            "rrf_score": c["rrf_score"],
            "rerank_score": 0.0,
            "metadata_score": 0.0,
            "relevance_score": min(c["rrf_score"] / BEST_RRF_SCORE, 1.0),
        }
        for c in ranked[:top_k]
    ]


# ============================================================
# TEXT NORMALIZATION
# ============================================================

def normalize_text(
    text: str,
) -> str:

    return re.sub(
        r"\s+",
        " ",
        text.lower(),
    ).strip()

# ============================================================
# EXTRACT ERROR SIGNATURES
# ============================================================

def extract_error_signatures(
    text: str,
) -> list[str]:

    patterns = [
        r"\b[A-Z][A-Z0-9_]+(?:_[A-Z0-9]+)+\b",

        r"\bERR[_A-Z0-9-]+\b",

        r"\b[A-Z]+_MISMATCH\b",

        r"\b[A-Z]+_TIMEOUT\b",

        r"\b[A-Z]+_UNAVAILABLE\b",
    ]

    found = []

    for pattern in patterns:

        matches = re.findall(
            pattern,
            text,
            flags=re.IGNORECASE,
        )

        for match in matches:

            value = match.strip()

            if value not in found:

                found.append(value)

    return found

# ============================================================
# IMPORTANT TERMS
# ============================================================

def extract_important_terms(
    ticket: TicketInput,
) -> list[str]:

    text = (
        f"{ticket.subject} "
        f"{ticket.body}"
    )

    errors = extract_error_signatures(
        text
    )

    terms = []

    if ticket.product:

        terms.append(
            ticket.product
        )

    terms.extend(
        errors
    )

    # Important technical terms.
    keywords = [
        "production",
        "connector",
        "connectors",
        "pipeline",
        "webhook",
        "authentication",
        "sso",
        "timeout",
        "connection",
        "permission",
        "permissions",
        "failed",
        "failure",
        "unreachable",
        "corrupted",
        "missing",
        "blocked",
    ]

    normalized = normalize_text(
        text
    )

    for keyword in keywords:

        if keyword in normalized:

            terms.append(
                keyword
            )

    # Remove duplicates.

    output = []

    for term in terms:

        if term and term not in output:

            output.append(term)

    return output

# ============================================================
# QUERY CONSTRUCTION
# ============================================================

def ticket_to_query(
    ticket: TicketInput,
) -> str:

    terms = extract_important_terms(
        ticket
    )

    return f"""
Subject:
{ticket.subject}

Body:
{ticket.body}

Product:
{ticket.product or "Unknown"}

Important technical terms:
{", ".join(terms)}
""".strip()

# ============================================================
# RERANKING TEXT
# ============================================================

def build_reranker_text(
    document: Document,
) -> str:

    metadata = (
        document.metadata
        or {}
    )

    metadata_parts = []

    preferred_fields = [
        "ticket_id",
        "product",
        "product_area",
        "category",
        "urgency",
        "status",
        "source",
        "section",
        "section_title",
        "file_path",
    ]

    for field in preferred_fields:

        value = metadata.get(
            field
        )

        if value:

            metadata_parts.append(
                f"{field}: {value}"
            )

    metadata_text = "\n".join(
        metadata_parts
    )

    return f"""
{metadata_text}

Document:
{document.page_content}
""".strip()

# ============================================================
# DOCUMENT KEY
# ============================================================

def document_key(
    document: Document,
) -> str:

    metadata = (
        document.metadata
        or {}
    )

    ticket_id = metadata.get(
        "ticket_id"
    )

    if ticket_id:

        return (
            f"ticket:{ticket_id}"
        )

    source = (
        metadata.get("source")
        or metadata.get("file_path")
        or ""
    )

    section = (
        metadata.get("section")
        or metadata.get(
            "section_title"
        )
        or ""
    )

    return (
        f"kb:{source}:{section}:"
        f"{document.page_content[:100]}"
    )

# ============================================================
# RRF
# ============================================================

def reciprocal_rank_fusion(
    dense_results: list[Document],
    bm25_results: list[Document],
) -> list[dict]:

    scores = {}

    documents = {}

    for rank, document in enumerate(
        dense_results,
        start=1,
    ):

        key = document_key(
            document
        )

        documents[key] = document

        scores[key] = (
            scores.get(
                key,
                0.0,
            )
            + 1.0
            / (
                RRF_K
                + rank
            )
        )

    for rank, document in enumerate(
        bm25_results,
        start=1,
    ):

        key = document_key(
            document
        )

        documents[key] = document

        scores[key] = (
            scores.get(
                key,
                0.0,
            )
            + 1.0
            / (
                RRF_K
                + rank
            )
        )

    ranked = sorted(
        scores.items(),
        key=lambda x: x[1],
        reverse=True,
    )

    results = []

    for key, score in ranked[
        :RETRIEVAL_K
    ]:

        results.append(
            {
                "document":
                    documents[key],

                "rrf_score":
                    score,
            }
        )

    return results

# ============================================================
# METADATA RELEVANCE
# ============================================================

def metadata_relevance(
    query: str,
    document: Document,
) -> float:

    metadata = (
        document.metadata
        or {}
    )

    query_normalized = normalize_text(
        query
    )

    score = 0.0

    # --------------------------------------------------------
    # Product
    # --------------------------------------------------------

    product = metadata.get(
        "product"
    )

    if product:

        if normalize_text(
            str(product)
        ) in query_normalized:

            score += 0.30


    # --------------------------------------------------------
    # Product area
    # --------------------------------------------------------

    product_area = metadata.get(
        "product_area"
    )

    if product_area:

        if normalize_text(
            str(product_area)
        ) in query_normalized:

            score += 0.20


    # --------------------------------------------------------
    # Error signatures
    # --------------------------------------------------------

    query_errors = (
        extract_error_signatures(
            query
        )
    )

    document_text = normalize_text(
        build_reranker_text(
            document
        )
    )

    for error in query_errors:

        if normalize_text(
            error
        ) in document_text:

            score += 0.25


    # --------------------------------------------------------
    # Exact important words
    # --------------------------------------------------------

    important_words = [
        "timeout",
        "connection",
        "pipeline",
        "production",
        "webhook",
        "authentication",
        "sso",
        "permission",
        "connector",
        "connectors",
    ]

    matches = 0

    for word in important_words:

        if (
            word in query_normalized
            and word in document_text
        ):

            matches += 1


    score += min(
        matches * 0.025,
        0.15,
    )


    return min(
        score,
        1.0,
    )

# ============================================================
# DEDUPLICATE
# ============================================================

def deduplicate_results(
    results: list[dict],
) -> list[dict]:

    seen = set()

    output = []

    for result in results:

        metadata = (
            result.get(
                "metadata",
                {},
            )
        )

        ticket_id = metadata.get(
            "ticket_id"
        )

        if ticket_id:

            key = (
                "ticket:"
                + str(ticket_id)
            )

        else:

            key = (
                str(
                    metadata.get(
                        "source"
                    )
                    or metadata.get(
                        "file_path"
                    )
                    or ""
                )
                + "|"
                + str(
                    metadata.get(
                        "section"
                    )
                    or metadata.get(
                        "section_title"
                    )
                    or ""
                )
                + "|"
                + result.get(
                    "content",
                    "",
                )[:100]
            )

        if key in seen:

            continue

        seen.add(key)

        output.append(
            result
        )

    return output
