import math
import re
from dataclasses import dataclass

import numpy as np
from django.conf import settings
from django.db import connection

from documents.models import ChunkEmbedding, Document, DocumentChunk, ImageAsset
from documents.permissions import get_accessible_documents_queryset
from .client import generate_embedding


TOKEN_RE = re.compile(r"[a-zA-Z0-9_]+")

# Academic source authority hierarchy (Section 6.4)
SOURCE_AUTHORITY_WEIGHTS = {
    Document.Category.SYLLABUS: 1.15,
    Document.Category.UNIVERSITY_PAPER: 1.10,
    Document.Category.PYQ: 1.10,
    Document.Category.REFERENCE: 1.05,
    Document.Category.NOTES: 1.00,
    Document.Category.ASSIGNMENT: 0.98,
    Document.Category.OTHER: 0.95,
}


@dataclass
class RetrievedChunk:
    chunk: DocumentChunk
    document_id: str
    document_name: str
    page_number: int
    chunk_index: int
    score: float
    snippet: str
    chunk_id: str = ""
    document_category: str = "notes"

    def __post_init__(self):
        if not self.chunk_id and self.chunk is not None:
            self.chunk_id = str(self.chunk.id)
        if self.chunk is not None and getattr(self.chunk, "document", None):
            self.document_category = self.chunk.document.document_category


def _tokenize(text: str) -> set[str]:
    return {t.lower() for t in TOKEN_RE.findall(text or "") if len(t) > 2}


def _cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0
    a = np.asarray(vec_a, dtype=np.float32)
    b = np.asarray(vec_b, dtype=np.float32)
    denom = float(np.linalg.norm(a) * np.linalg.norm(b))
    if denom == 0.0 or math.isnan(denom):
        return 0.0
    return float(np.dot(a, b) / denom)


def _hierarchy_weight(category: str) -> float:
    return SOURCE_AUTHORITY_WEIGHTS.get(category, 1.0)


def _make_snippet(content: str, limit: int = 280) -> str:
    snippet = (content or "")[:limit].strip()
    if len(content or "") > limit:
        snippet += "..."
    return snippet


def _retrieve_postgres_hybrid(
    doc_ids: list,
    query: str,
    query_embedding: list[float],
    top_k: int,
    threshold: float,
) -> list[RetrievedChunk]:
    """Native PostgreSQL pgvector cosine + tsvector FTS hybrid search fused via Reciprocal Rank Fusion (RRF)."""
    from django.contrib.postgres.search import SearchQuery, SearchRank
    from django.db.models import F
    from pgvector.django import CosineDistance

    model_name = getattr(
        settings,
        "EMBEDDING_MODEL_NAME",
        getattr(settings, "GEMINI_EMBEDDING_MODEL", "gemini-embedding-001"),
    )
    model_version = getattr(settings, "EMBEDDING_MODEL_VERSION", "v1")
    candidate_k = max(top_k * 3, 18)

    vec_candidates = list(
        ChunkEmbedding.objects.filter(
            chunk__document_id__in=doc_ids,
            embedding_model=model_name,
            embedding_version=model_version,
            vector__isnull=False,
        )
        .select_related("chunk", "chunk__document")
        .annotate(distance=CosineDistance("vector", query_embedding))
        .order_by("distance")[:candidate_k]
    )

    search_query = SearchQuery(query, config="english")
    fts_candidates = list(
        DocumentChunk.objects.filter(document_id__in=doc_ids, search_vector=search_query)
        .select_related("document")
        .annotate(fts_rank=SearchRank(F("search_vector"), search_query))
        .order_by("-fts_rank")[:candidate_k]
    )

    rrf_scores: dict[str, float] = {}
    chunk_map: dict[str, DocumentChunk] = {}
    cos_map: dict[str, float] = {}

    for rank, emb in enumerate(vec_candidates, start=1):
        cid = str(emb.chunk_id)
        cos_sim = max(0.0, 1.0 - float(emb.distance or 1.0))
        chunk_map[cid] = emb.chunk
        cos_map[cid] = cos_sim
        rrf_scores[cid] = rrf_scores.get(cid, 0.0) + (1.0 / (60 + rank))

    for rank, ch in enumerate(fts_candidates, start=1):
        cid = str(ch.id)
        chunk_map[cid] = ch
        rrf_scores[cid] = rrf_scores.get(cid, 0.0) + (0.8 / (60 + rank))

    scored: list[RetrievedChunk] = []
    for cid, ch in chunk_map.items():
        cos_sim = cos_map.get(cid, 0.0)
        rrf = rrf_scores.get(cid, 0.0) * 35.0
        combined = max(cos_sim, min(1.0, rrf)) * _hierarchy_weight(ch.document.document_category)
        if combined >= threshold or cos_sim >= threshold:
            scored.append(
                RetrievedChunk(
                    chunk=ch,
                    chunk_id=cid,
                    document_id=str(ch.document_id),
                    document_name=ch.document.original_filename,
                    document_category=ch.document.document_category,
                    page_number=ch.page_number,
                    chunk_index=ch.chunk_index,
                    score=round(combined, 4),
                    snippet=_make_snippet(ch.content),
                )
            )

    scored.sort(key=lambda item: item.score, reverse=True)
    return scored[:top_k]


def retrieve_relevant_chunks(
    user,
    query: str,
    subject_id: str | None = None,
    document_ids: list[str] | None = None,
    top_k: int | None = None,
    min_similarity: float | None = None,
) -> list[RetrievedChunk]:
    """
    Permission-filtered semantic + keyword hybrid retrieval with Reciprocal Rank Fusion (RRF)
    and Academic Source Hierarchy ranking.
    Guarantees that chunks are ONLY retrieved from documents the user owns or has valid access to.
    """
    k = top_k or getattr(settings, "RAG_TOP_K", 6)
    threshold = min_similarity if min_similarity is not None else getattr(settings, "RAG_MIN_SIMILARITY", 0.25)

    accessible_docs = get_accessible_documents_queryset(user).filter(
        processing_status=Document.ProcessingStatus.COMPLETED
    )

    if document_ids:
        accessible_docs = accessible_docs.filter(id__in=document_ids)
    elif subject_id:
        accessible_docs = accessible_docs.filter(subject_id=subject_id)

    doc_ids = list(accessible_docs.values_list("id", flat=True))
    if not doc_ids:
        return []

    chunks = list(
        DocumentChunk.objects.filter(document_id__in=doc_ids)
        .select_related("document", "subject")
        .order_by("document_id", "chunk_index")
    )
    if not chunks:
        return []

    # 1. Local deterministic keyword match first to avoid unnecessary AI embedding calls
    query_tokens = _tokenize(query)
    keyword_ranked: list[tuple[DocumentChunk, float]] = []
    for chunk in chunks:
        kw_score = 0.0
        if query_tokens:
            chunk_tokens = _tokenize(chunk.content)
            if chunk_tokens:
                overlap = len(query_tokens & chunk_tokens)
                kw_score = overlap / max(len(query_tokens), 1)
        keyword_ranked.append((chunk, kw_score))

    keyword_ranked.sort(key=lambda pair: pair[1], reverse=True)
    top_kw_score = keyword_ranked[0][1] if keyword_ranked else 0.0

    # If local keyword search already finds strong matches, skip external embedding API call
    strong_local_hits = [
        (ch, kw * _hierarchy_weight(ch.document.document_category))
        for ch, kw in keyword_ranked
        if kw >= 0.55
    ]
    if len(strong_local_hits) >= 2 or top_kw_score >= 0.75:
        return [
            RetrievedChunk(
                chunk=ch,
                chunk_id=str(ch.id),
                document_id=str(ch.document_id),
                document_name=ch.document.original_filename,
                document_category=ch.document.document_category,
                page_number=ch.page_number,
                chunk_index=ch.chunk_index,
                score=round(score, 4),
                snippet=_make_snippet(ch.content),
            )
            for ch, score in strong_local_hits[:k]
        ]

    # 2. Only call external embedding API when stored embeddings exist for these docs
    has_stored_embeddings = (
        ChunkEmbedding.objects.filter(chunk__document_id__in=doc_ids).exists()
        or any(bool(ch.embedding) for ch in chunks[:5])
    )
    query_embedding: list[float] = []
    if has_stored_embeddings:
        try:
            query_embedding = generate_embedding(query)
        except Exception:
            query_embedding = []

    if connection.vendor == "postgresql" and query_embedding:
        try:
            pg_results = _retrieve_postgres_hybrid(doc_ids, query, query_embedding, k, threshold)
            if pg_results:
                return pg_results
        except Exception:
            pass

    model_name = getattr(
        settings,
        "EMBEDDING_MODEL_NAME",
        getattr(settings, "GEMINI_EMBEDDING_MODEL", "gemini-embedding-001"),
    )
    model_version = getattr(settings, "EMBEDDING_MODEL_VERSION", "v1")
    versioned_map = (
        {
            str(e.chunk_id): e.vector_json
            for e in ChunkEmbedding.objects.filter(
                chunk_id__in=[c.id for c in chunks],
                embedding_model=model_name,
                embedding_version=model_version,
            )
        }
        if query_embedding
        else {}
    )

    vector_ranked: list[tuple[DocumentChunk, float]] = []
    for chunk in chunks:
        if query_embedding:
            vec = versioned_map.get(str(chunk.id)) or chunk.embedding or []
            cos_sim = _cosine_similarity(query_embedding, vec)
        else:
            cos_sim = 0.0
        vector_ranked.append((chunk, cos_sim))

    vector_ranked.sort(key=lambda pair: pair[1], reverse=True)

    vec_rank_idx = {str(ch.id): idx for idx, (ch, _) in enumerate(vector_ranked, start=1)}
    kw_rank_idx = {str(ch.id): idx for idx, (ch, score) in enumerate(keyword_ranked, start=1) if score > 0}
    cos_map = {str(ch.id): sim for ch, sim in vector_ranked}
    kw_map = {str(ch.id): kw for ch, kw in keyword_ranked}

    scored: list[RetrievedChunk] = []
    for chunk in chunks:
        cid = str(chunk.id)
        cos_sim = cos_map[cid]
        kw_score = kw_map[cid]
        if query_embedding:
            rrf_bonus = (1.0 / (60 + vec_rank_idx[cid])) + (
                0.7 / (60 + kw_rank_idx[cid]) if cid in kw_rank_idx else 0.0
            )
            base_score = (0.80 * cos_sim) + (0.15 * kw_score) + (1.5 * rrf_bonus)
        else:
            base_score = kw_score
        combined_score = base_score * _hierarchy_weight(chunk.document.document_category)

        if combined_score >= threshold or cos_sim >= threshold:
            scored.append(
                RetrievedChunk(
                    chunk=chunk,
                    chunk_id=cid,
                    document_id=str(chunk.document_id),
                    document_name=chunk.document.original_filename,
                    document_category=chunk.document.document_category,
                    page_number=chunk.page_number,
                    chunk_index=chunk.chunk_index,
                    score=round(combined_score, 4),
                    snippet=_make_snippet(chunk.content),
                )
            )

    scored.sort(key=lambda item: item.score, reverse=True)
    return rerank_chunks(query, scored)[:k]


def rerank_chunks(query: str, candidates: list[RetrievedChunk]) -> list[RetrievedChunk]:
    """
    Lightweight local lexical & structural reranker:
    boosts exact multi-word phrase matches, section-heading matches, and academic source authority.
    """
    if len(candidates) <= 1:
        return candidates
    q_norm = " ".join((query or "").lower().split())
    q_tokens = _tokenize(query)

    for item in candidates:
        content_lower = (getattr(item.chunk, "content", "") or "").lower()
        heading_lower = (getattr(item.chunk, "section_heading", "") or "").lower()
        boost = 0.0
        if len(q_norm) >= 6 and q_norm in content_lower:
            boost += 0.18
        if heading_lower and q_tokens:
            h_tokens = _tokenize(heading_lower)
            if h_tokens:
                boost += 0.12 * (len(q_tokens & h_tokens) / max(len(q_tokens), 1))
        item.score = round((item.score + boost), 4)

    candidates.sort(key=lambda item: item.score, reverse=True)
    return candidates


def get_candidate_image_assets(user, chunks: list[RetrievedChunk], limit: int = 4) -> list[ImageAsset]:
    """
    Return permitted original ImageAsset candidates linked to the retrieved chunk pages.
    Enforces document access permissions before any asset reaches generation or export.
    """
    if not chunks:
        return []
    accessible_doc_ids = set(
        str(did)
        for did in get_accessible_documents_queryset(user)
        .filter(processing_status=Document.ProcessingStatus.COMPLETED)
        .values_list("id", flat=True)
    )
    page_pairs = {
        (c.document_id, c.page_number)
        for c in chunks
        if c.document_id in accessible_doc_ids
    }
    if not page_pairs:
        return []

    doc_ids = list({d for d, _ in page_pairs})
    pages = list({p for _, p in page_pairs})
    assets = list(
        ImageAsset.objects.filter(document_id__in=doc_ids, page_number__in=pages)
        .select_related("document")
        .order_by("page_number", "created_at")[: limit * 2]
    )
    matched = [a for a in assets if (str(a.document_id), a.page_number) in page_pairs]
    return matched[:limit]


def validate_image_asset_ids(
    user,
    requested_ids: list[str],
    candidate_assets: list[ImageAsset],
    *,
    require_redistribution: bool = False,
) -> list[ImageAsset]:
    """Validate that AI-referenced asset IDs exist in retrieved candidates and pass access/licence checks."""
    if not requested_ids or not candidate_assets:
        return []
    candidate_map = {str(a.id): a for a in candidate_assets}
    accessible_ids = set(
        str(did)
        for did in get_accessible_documents_queryset(user).values_list("id", flat=True)
    )
    valid: list[ImageAsset] = []
    for aid in requested_ids:
        asset = candidate_map.get(str(aid))
        if not asset or str(asset.document_id) not in accessible_ids:
            continue
        if require_redistribution and not asset.allow_redistribution:
            continue
        valid.append(asset)
    return valid


def get_document_chunks_for_summary(
    user,
    document_id: str | None = None,
    subject_id: str | None = None,
    max_chunks: int = 18,
) -> list[RetrievedChunk]:
    """
    Fetch ordered chunks from permitted completed documents for document/subject summarisation,
    MCQs, revision notes, or structured mock exam generation.
    """
    accessible_docs = get_accessible_documents_queryset(user).filter(
        processing_status=Document.ProcessingStatus.COMPLETED
    )
    if document_id:
        accessible_docs = accessible_docs.filter(id=document_id)
    elif subject_id:
        accessible_docs = accessible_docs.filter(subject_id=subject_id)

    doc_ids = list(accessible_docs.values_list("id", flat=True))
    if not doc_ids:
        return []

    chunks = (
        DocumentChunk.objects.filter(document_id__in=doc_ids)
        .select_related("document")
        .order_by("document_id", "chunk_index")[:max_chunks]
    )
    return [
        RetrievedChunk(
            chunk=c,
            chunk_id=str(c.id),
            document_id=str(c.document_id),
            document_name=c.document.original_filename,
            document_category=c.document.document_category,
            page_number=c.page_number,
            chunk_index=c.chunk_index,
            score=1.0,
            snippet=_make_snippet(c.content),
        )
        for c in chunks
    ]
