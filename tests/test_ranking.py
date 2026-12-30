from langchain_core.documents import Document

from triage_agent.backend.ranking import (
    deduplicate_results,
    extract_error_signatures,
    metadata_relevance,
    rank_by_fusion,
    reciprocal_rank_fusion,
)


def doc(ticket_id, **metadata):
    return Document(page_content=f"text {ticket_id}", metadata={"ticket_id": ticket_id, **metadata})


def test_fusion_prefers_documents_found_by_both_searches():
    fused = reciprocal_rank_fusion([doc("A"), doc("B")], [doc("B"), doc("C")])
    assert [r["document"].metadata["ticket_id"] for r in fused] == ["B", "A", "C"]
    assert fused[0]["rrf_score"] == 1 / 62 + 1 / 61


def test_duplicates_are_removed_in_order():
    results = [{"metadata": {"ticket_id": i}, "content": ""} for i in ("A", "B", "A")]
    assert [r["metadata"]["ticket_id"] for r in deduplicate_results(results)] == ["A", "B"]


def test_error_codes_are_found():
    assert "SCHEMA_MISMATCH" in extract_error_signatures("Sync failed with SCHEMA_MISMATCH today")


def test_matching_product_scores_higher():
    query = "Stockroom connection timeout"
    assert metadata_relevance(query, doc("A", product="Stockroom")) > metadata_relevance(query, doc("B", product="TillPoint"))


def test_without_the_reranker_the_best_fused_results_are_kept():
    candidates = [{"document": doc(f"T{i}"), "rrf_score": score} for i, score in enumerate([0.01, 2 / 61, 0.02])]
    results = rank_by_fusion(candidates, top_k=2)
    assert [r["metadata"]["ticket_id"] for r in results] == ["T1", "T2"]
    assert results[0]["relevance_score"] == 1
