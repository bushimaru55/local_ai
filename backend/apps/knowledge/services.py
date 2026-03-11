"""
ナレッジの簡易検索・スコアリング・選択・レンダリング。
chunk 単位の検索と、source 単位のフォールバックを両立。
将来: MeCab/Sudachi や embedding / vector search に差し替えやすいよう関数分離。
"""
import logging
import re
from typing import TYPE_CHECKING

from django.conf import settings

logger = logging.getLogger(__name__)

if TYPE_CHECKING:
    from .models import KnowledgeChunk, KnowledgeSource

# 注入制限（将来: settings / env に移行しやすいよう一箇所に集約）
MAX_KNOWLEDGE_SOURCES_FOR_CONTEXT = 3
MAX_KNOWLEDGE_CONTEXT_CHARS = 12000
KNOWLEDGE_MATCH_MIN_SCORE = 1
# スコアリング対象の候補数上限（全件をスコアしないための安全策）
MAX_KNOWLEDGE_SOURCES_CANDIDATES = 20

# chunk 関連
CHUNK_MAX_CHARS = 1000
CHUNK_OVERLAP_CHARS = 150
MAX_KNOWLEDGE_CHUNKS_FOR_CONTEXT = 10
MAX_KNOWLEDGE_CHUNKS_CANDIDATES = 100  # スコアで絞る前の chunk 候補数上限

# フェーズ7.6: hybrid search と similarity threshold（settings から上書き可能）
def _rag_vector_top_k():
    return getattr(settings, "RAG_VECTOR_TOP_K", 10)


def _rag_vector_min_similarity():
    return float(getattr(settings, "RAG_VECTOR_MIN_SIMILARITY", 0.25))


def _rag_hybrid_top_k():
    return getattr(settings, "RAG_HYBRID_TOP_K", 5)


def _rag_hybrid_bonus_both():
    return float(getattr(settings, "RAG_HYBRID_BONUS_BOTH", 0.2))


def _rag_keyword_min_score():
    return getattr(settings, "RAG_KEYWORD_MIN_SCORE", 1)

# スコア重み（title > description > content）
SCORE_TITLE = 5
SCORE_DESCRIPTION = 2
SCORE_CONTENT = 1


# ---------------------------------------------------------------------------
# Chunk 分割・再構築
# ---------------------------------------------------------------------------


def split_text_into_chunks(
    text: str,
    max_chars: int | None = None,
    overlap_chars: int | None = None,
) -> list[str]:
    """
    テキストを文字数ベースでチャンクに分割する。
    段落（\\n\\n）を優先して切る。1段落が max_chars 超の場合は文字数で分割し overlap を付ける。
    """
    if not text or not isinstance(text, str):
        return []
    text = text.strip()
    if not text:
        return []
    max_chars = max_chars if max_chars is not None else CHUNK_MAX_CHARS
    overlap_chars = overlap_chars if overlap_chars is not None else CHUNK_OVERLAP_CHARS
    overlap_chars = min(overlap_chars, max_chars // 2)

    # 段落に分解
    paragraphs = [p.strip() for p in re.split(r"\n\n+", text) if p.strip()]
    if not paragraphs:
        return [text] if text else []

    chunks = []
    current = []
    current_len = 0
    for para in paragraphs:
        if current_len + len(para) + 2 <= max_chars:
            current.append(para)
            current_len += len(para) + 2
        else:
            if current:
                chunk_text = "\n\n".join(current)
                chunks.append(chunk_text)
            if len(para) > max_chars:
                # 長い段落は文字数分割（overlap 付き）
                start = 0
                while start < len(para):
                    end = min(start + max_chars, len(para))
                    sub = para[start:end]
                    chunks.append(sub)
                    start = max(start + 1, end - overlap_chars)
                current = []
                current_len = 0
            else:
                # オーバーラップ: 前チャンク末尾を次の先頭に
                if chunks and overlap_chars > 0:
                    prev = chunks[-1]
                    overlap_start = max(0, len(prev) - overlap_chars)
                    current = [prev[overlap_start:], para]
                else:
                    current = [para]
                current_len = sum(len(s) for s in current) + 2 * (len(current) - 1)
    if current:
        chunks.append("\n\n".join(current))
    return chunks


def _save_chunk_embedding(chunk, vector: list[float], model_name: str) -> None:
    """chunk に embedding とメタ情報を保存する。"""
    from django.utils import timezone

    chunk.embedding = vector
    chunk.embedding_model = model_name
    chunk.embedding_updated_at = timezone.now()
    chunk.save(update_fields=["embedding", "embedding_model", "embedding_updated_at"])


def rebuild_embedding_for_chunk(chunk) -> bool:
    """
    1件の KnowledgeChunk の content から embedding を再生成して保存する。
    成功で True、失敗で False（embedding は null のまま）。
    """
    from core.embeddings import get_embedding_provider

    content = (getattr(chunk, "content", None) or "").strip()
    if not content:
        return False
    provider = get_embedding_provider()
    emb = provider.embed_text(content)
    if not emb:
        logger.warning(
            "rebuild_embedding_for_chunk: embed failed for chunk id=%s (source_id=%s)",
            getattr(chunk, "id", None),
            getattr(chunk, "knowledge_source_id", None),
        )
        return False
    _save_chunk_embedding(chunk, emb, provider.model_name)
    return True


def rebuild_embeddings_for_source(source) -> int:
    """
    指定 KnowledgeSource に属する全 chunk の embedding を再生成する。
    戻り値: 成功した件数。
    """
    from .models import KnowledgeChunk

    chunks = list(source.chunks.filter(is_active=True))
    n = 0
    for ch in chunks:
        if rebuild_embedding_for_chunk(ch):
            n += 1
    return n


def rebuild_embeddings_for_all_chunks() -> dict[str, int]:
    """
    全 KnowledgeChunk の embedding を再生成する。
    戻り値: {"updated": 成功件数, "failed": 失敗件数}
    """
    from .models import KnowledgeChunk

    qs = KnowledgeChunk.objects.filter(is_active=True)
    updated = 0
    failed = 0
    for ch in qs:
        if rebuild_embedding_for_chunk(ch):
            updated += 1
        else:
            failed += 1
    return {"updated": updated, "failed": failed}


def rebuild_chunks_for_knowledge_source(source) -> int:
    """
    指定 KnowledgeSource の content を分割し、chunk を再生成する。
    既存 chunk は削除してから作成。作成後に embedding を生成して保存（失敗時は null のまま）。
    """
    from core.embeddings import get_embedding_provider
    from .models import KnowledgeChunk

    content = (getattr(source, "content", None) or "").strip()
    source.chunks.all().delete()
    if not content:
        return 0
    provider = get_embedding_provider()
    texts = split_text_into_chunks(content)
    for i, t in enumerate(texts):
        ch = KnowledgeChunk.objects.create(
            knowledge_source=source,
            chunk_index=i,
            content=t,
            char_count=len(t),
            is_active=True,
        )
        emb = provider.embed_text(t)
        if emb:
            _save_chunk_embedding(ch, emb, provider.model_name)
        else:
            logger.warning(
                "rebuild_chunks_for_knowledge_source: embed failed for source_id=%s chunk_index=%s",
                getattr(source, "id", None), i,
            )
    return len(texts)


def rebuild_chunks_for_all_sources() -> dict[int, int]:
    """
    全 KnowledgeSource について chunk を再構築する。
    戻り値: { source_id: chunk_count }
    """
    from .models import KnowledgeSource

    result = {}
    for source in KnowledgeSource.objects.all():
        result[source.id] = rebuild_chunks_for_knowledge_source(source)
    return result


# ---------------------------------------------------------------------------
# クエリ抽出
# ---------------------------------------------------------------------------


def extract_query_terms(text: str) -> list[str]:
    """
    検索クエリ用のトークン列を抽出する。
    英数字トークン・2文字以上の語句・記号除去・重複除去。
    将来: MeCab / Sudachi 等に差し替え可能。
    """
    if not text or not isinstance(text, str):
        return []
    text = text.strip()
    if not text:
        return []
    # 英数字の連続 or 2文字以上の非空白ブロック（日本語等）
    tokens = re.findall(r"[a-zA-Z0-9]+|[^\s\u3000]{2,}", text)
    # 2文字未満を除外し、小正規化して重複除去（順序は初出順を維持）
    seen = set()
    result = []
    for t in tokens:
        t = t.strip()
        if len(t) < 2:
            continue
        key = t.lower()
        if key in seen:
            continue
        seen.add(key)
        result.append(t)
    return result


def _count_matches(terms: list[str], field_value: str) -> int:
    """語句がフィールドに含まれる回数を返す（大文字小文字無視）。"""
    if not field_value or not terms:
        return 0
    lower = field_value.lower()
    return sum(lower.count(term.lower()) for term in terms)


def score_knowledge_source(query_terms: list[str], knowledge_source) -> int:
    """
    1件の KnowledgeSource に対する簡易スコア。
    title 一致: 高、description: 中、content: 低。複数語・複数ヒットで加点。
    """
    if not query_terms:
        return 0
    title = (getattr(knowledge_source, "title", None) or "") or ""
    description = (getattr(knowledge_source, "description", None) or "") or ""
    content = (getattr(knowledge_source, "content", None) or "") or ""

    score = 0
    score += _count_matches(query_terms, title) * SCORE_TITLE
    score += _count_matches(query_terms, description) * SCORE_DESCRIPTION
    score += _count_matches(query_terms, content) * SCORE_CONTENT
    return score


def select_relevant_knowledge_sources(
    sources: list,
    query_terms: list[str],
    top_n: int | None = None,
    min_score: int | None = None,
) -> list[tuple]:
    """
    スコアでソートし、min_score 以上で上位 top_n 件を返す。
    戻り値: [(source, score), ...]
    方針: ヒットなしの場合は fallback せず空リスト（呼び出し側で knowledge を付けない）。
    """
    top_n = top_n if top_n is not None else MAX_KNOWLEDGE_SOURCES_FOR_CONTEXT
    min_score = min_score if min_score is not None else KNOWLEDGE_MATCH_MIN_SCORE

    scored = [(s, score_knowledge_source(query_terms, s)) for s in sources]
    scored = [(s, sc) for s, sc in scored if sc >= min_score]
    scored.sort(key=lambda x: -x[1])
    return scored[:top_n]


def render_knowledge_context_from_sources(sources: list, max_chars: int | None = None) -> str:
    """
    選択済み KnowledgeSource のリストを [KNOWLEDGE] ラベル付きで連結する。
    長さは max_chars を超えないよう先頭から切り詰める。
    """
    if not sources:
        return ""
    max_chars = max_chars if max_chars is not None else MAX_KNOWLEDGE_CONTEXT_CHARS
    parts = []
    total_len = 0
    for s in sources:
        title = (getattr(s, "title", None) or "").strip() or "(無題)"
        content = (getattr(s, "content", None) or "").strip()
        if not content:
            continue
        block = f"- タイトル: {title}\n内容:\n{content}"
        if total_len + len(block) > max_chars:
            remaining = max_chars - total_len - 80
            if remaining > 0:
                block = f"- タイトル: {title}\n内容:\n{content[:remaining]}…"
                parts.append(block)
            break
        parts.append(block)
        total_len += len(block)
    if not parts:
        return ""
    return "[KNOWLEDGE]\n" + "\n---\n".join(parts)


# ---------------------------------------------------------------------------
# Chunk 単位のスコア・選択・レンダリング
# ---------------------------------------------------------------------------


def score_knowledge_chunk(
    query_terms: list[str],
    chunk,
    source=None,
) -> int:
    """
    1件の KnowledgeChunk に対するスコア。
    chunk.content を基本とし、source を渡せば title/description 一致で加点。
    """
    if not query_terms:
        return 0
    content = (getattr(chunk, "content", None) or "").strip()
    score = _count_matches(query_terms, content) * SCORE_CONTENT
    if source:
        title = (getattr(source, "title", None) or "").strip()
        desc = (getattr(source, "description", None) or "").strip()
        score += _count_matches(query_terms, title) * SCORE_TITLE
        score += _count_matches(query_terms, desc) * SCORE_DESCRIPTION
    return score


def select_relevant_knowledge_chunks(
    chunks: list,
    query_terms: list[str],
    top_n: int | None = None,
    min_score: int | None = None,
) -> list[tuple]:
    """
    chunk リストをスコアでソートし、min_score 以上で上位 top_n 件を返す。
    chunk は knowledge_source が参照できること（select_related 等）を想定。
    戻り値: [(chunk, score), ...]
    """
    top_n = top_n if top_n is not None else MAX_KNOWLEDGE_CHUNKS_FOR_CONTEXT
    min_score = min_score if min_score is not None else KNOWLEDGE_MATCH_MIN_SCORE
    scored = [
        (ch, score_knowledge_chunk(query_terms, ch, getattr(ch, "knowledge_source", None)))
        for ch in chunks
    ]
    scored = [(ch, sc) for ch, sc in scored if sc >= min_score]
    scored.sort(key=lambda x: -x[1])
    return scored[:top_n]


def get_active_chunks_for_sources(sources: list, max_chunks: int | None = None) -> list:
    """
    指定 KnowledgeSource リストに属する is_active な KnowledgeChunk を取得する。
    knowledge_source を select_related して返す（スコア・レンダリングで利用）。
    """
    if not sources:
        return []
    from .models import KnowledgeChunk

    source_ids = [getattr(s, "id", None) for s in sources if getattr(s, "id", None) is not None]
    if not source_ids:
        return []
    max_chunks = max_chunks if max_chunks is not None else MAX_KNOWLEDGE_CHUNKS_CANDIDATES
    qs = (
        KnowledgeChunk.objects.filter(
            knowledge_source_id__in=source_ids,
            is_active=True,
        )
        .select_related("knowledge_source")
        .order_by("knowledge_source_id", "chunk_index")[:max_chunks]
    )
    return list(qs)


def search_similar_chunks(
    source_ids: list[int],
    query_embedding: list[float],
    top_n: int | None = None,
) -> list[tuple]:
    """
    pgvector でコサイン類似度が高い chunk を返す。
    戻り値: [(chunk, similarity), ...]。similarity は 0〜1（1に近いほど類似）。
    embedding が null の chunk は対象外。
    """
    if not source_ids or not query_embedding:
        return []
    from pgvector.django import CosineDistance

    from .models import KnowledgeChunk

    top_n = top_n if top_n is not None else getattr(settings, "RAG_VECTOR_TOP_K", MAX_KNOWLEDGE_CHUNKS_FOR_CONTEXT)
    qs = (
        KnowledgeChunk.objects.filter(
            knowledge_source_id__in=source_ids,
            is_active=True,
        )
        .exclude(embedding__isnull=True)
        .select_related("knowledge_source")
        .annotate(distance=CosineDistance("embedding", query_embedding))
        .order_by("distance", "id")[:top_n]
    )
    # pgvector の CosineDistance は 1 - cos_sim なので、similarity = 1 - distance
    return [(ch, max(0.0, 1.0 - float(ch.distance))) for ch in qs]


def select_relevant_chunks_by_vector(
    sources: list,
    query_text: str,
    top_n: int | None = None,
) -> list[tuple] | None:
    """
    クエリ文の embedding で類似 chunk を検索する。
    失敗時（embedding 取得不可など）は None を返し、呼び出し側でキーワード検索にフォールバック。
    戻り値: [(chunk, similarity), ...] または None。
    """
    if not sources or not (query_text or "").strip():
        return None
    from core.embedding import get_embedding

    query_embedding = get_embedding(query_text.strip())
    if not query_embedding:
        logger.warning(
            "select_relevant_chunks_by_vector: query embedding failed (query truncated: %r)",
            (query_text or "").strip()[:80],
        )
        return None
    source_ids = [getattr(s, "id", None) for s in sources if getattr(s, "id", None) is not None]
    if not source_ids:
        return None
    try:
        return search_similar_chunks(source_ids, query_embedding, top_n)
    except Exception as e:
        logger.warning(
            "select_relevant_chunks_by_vector: vector search failed (source_ids=%s): %s",
            source_ids[:5], e,
            exc_info=True,
        )
        return None


# ---------------------------------------------------------------------------
# フェーズ7.6: similarity threshold と hybrid search
# ---------------------------------------------------------------------------


def filter_candidates_by_threshold(
    vector_candidates: list[tuple],
    min_similarity: float | None = None,
) -> list[tuple]:
    """
    vector 候補 [(chunk, similarity), ...] に similarity しきい値を適用する。
    戻り値: しきい値以上の候補のみ。
    """
    if not vector_candidates:
        return []
    threshold = min_similarity if min_similarity is not None else _rag_vector_min_similarity()
    passed = [(ch, sim) for ch, sim in vector_candidates if sim >= threshold]
    if len(passed) < len(vector_candidates):
        logger.debug(
            "filter_candidates_by_threshold: %s of %s passed threshold %.2f",
            len(passed), len(vector_candidates), threshold,
        )
    return passed


def merge_vector_and_keyword_candidates(
    vector_candidates: list[tuple],
    keyword_candidates: list[tuple],
    bonus_both: float | None = None,
) -> list[dict]:
    """
    vector 候補 [(chunk, sim), ...] と keyword 候補 [(chunk, score), ...] を chunk id で統合する。
    戻り値: [{"chunk", "vector_similarity", "keyword_score", "final_score", "matched_by"}, ...]
    keyword_score は正規化用に最大値で割った 0〜1 スケールを final_score に使う。
    """
    bonus = bonus_both if bonus_both is not None else _rag_hybrid_bonus_both()
    by_id = {}
    for ch, sim in vector_candidates:
        cid = getattr(ch, "id", id(ch))
        by_id[cid] = {
            "chunk": ch,
            "vector_similarity": round(sim, 4),
            "keyword_score": None,
            "final_score": round(sim, 4),
            "matched_by": "vector",
        }
    max_kw = max((sc for _, sc in keyword_candidates), default=1)
    for ch, kw_score in keyword_candidates:
        cid = getattr(ch, "id", id(ch))
        kw_norm = (kw_score / max_kw) if max_kw > 0 else 0
        if cid in by_id:
            by_id[cid]["keyword_score"] = kw_score
            by_id[cid]["final_score"] = round(
                by_id[cid]["vector_similarity"] + kw_norm + bonus, 4
            )
            by_id[cid]["matched_by"] = "both"
        else:
            by_id[cid] = {
                "chunk": ch,
                "vector_similarity": None,
                "keyword_score": kw_score,
                "final_score": round(kw_norm, 4),
                "matched_by": "keyword",
            }
    return list(by_id.values())


def rank_hybrid_candidates(
    candidates: list[dict],
    top_k: int | None = None,
) -> list[dict]:
    """final_score 降順でソートし、上位 top_k 件を返す。"""
    if not candidates:
        return []
    k = top_k if top_k is not None else _rag_hybrid_top_k()
    sorted_c = sorted(candidates, key=lambda x: -x["final_score"])
    return sorted_c[:k]


def search_relevant_chunks_hybrid(
    sources: list,
    query_text: str,
    query_terms: list[str],
    chunks: list | None = None,
) -> tuple[list[dict], str, str]:
    """
    vector と keyword を統合した hybrid search。
    戻り値: (selected_candidates, search_mode, search_reason)。
    selected_candidates は [{"chunk", "vector_similarity", "keyword_score", "final_score", "matched_by"}, ...]
    """
    if not sources:
        return [], "none", "no sources available"
    chunks = chunks or get_active_chunks_for_sources(sources)
    if not chunks:
        return [], "none", "no chunks available"

    # 1. vector 候補（しきい値適用）
    vector_raw = select_relevant_chunks_by_vector(
        sources, query_text or " ", top_n=_rag_vector_top_k()
    )
    vector_candidates = []
    if vector_raw:
        vector_candidates = filter_candidates_by_threshold(vector_raw)

    # 2. keyword 候補
    keyword_candidates = select_relevant_knowledge_chunks(
        chunks, query_terms,
        top_n=_rag_vector_top_k() * 2,
        min_score=_rag_keyword_min_score(),
    )

    # 3. 統合・ランク・上限
    merged = merge_vector_and_keyword_candidates(vector_candidates, keyword_candidates)
    ranked = rank_hybrid_candidates(merged)

    if not ranked:
        if vector_raw and not vector_candidates:
            logger.debug(
                "search_relevant_chunks_hybrid: no candidate passed vector threshold (raw=%s)",
                len(vector_raw),
            )
            return [], "none", "no candidate passed threshold"
        if not vector_raw and not keyword_candidates:
            return [], "none", "no vector or keyword hit"
        return [], "none", "no candidate after merge"

    # search_mode / search_reason の決定
    matched_by_set = {c["matched_by"] for c in ranked}
    if "both" in matched_by_set or ("vector" in matched_by_set and "keyword" in matched_by_set):
        search_mode = "hybrid"
        search_reason = "hybrid merged result"
    elif "vector" in matched_by_set:
        search_mode = "vector"
        search_reason = "vector candidates passed threshold"
    elif "keyword" in matched_by_set:
        search_mode = "keyword"
        search_reason = "keyword only hit"
    else:
        search_mode = "hybrid"
        search_reason = "hybrid merged result"

    logger.debug(
        "search_relevant_chunks_hybrid: mode=%s reason=%s count=%s",
        search_mode, search_reason, len(ranked),
    )
    return ranked, search_mode, search_reason


def render_knowledge_context_from_chunks(
    chunk_score_pairs: list[tuple],
    max_chars: int | None = None,
) -> str:
    """
    選択済み (chunk, score) のリストを [KNOWLEDGE] で連結する。
    各ブロックに「ソース: title」「チャンク: index」を付与。
    """
    if not chunk_score_pairs:
        return ""
    max_chars = max_chars if max_chars is not None else MAX_KNOWLEDGE_CONTEXT_CHARS
    parts = []
    total_len = 0
    for ch, _ in chunk_score_pairs:
        source = getattr(ch, "knowledge_source", None)
        title = (getattr(source, "title", None) or "").strip() or "(無題)" if source else "(無題)"
        idx = getattr(ch, "chunk_index", 0)
        content = (getattr(ch, "content", None) or "").strip()
        if not content:
            continue
        block = f"- ソース: {title}\n  チャンク: {idx}\n  内容:\n{content}"
        if total_len + len(block) > max_chars:
            remaining = max_chars - total_len - 80
            if remaining > 0:
                block = f"- ソース: {title}\n  チャンク: {idx}\n  内容:\n{content[:remaining]}…"
                parts.append(block)
            break
        parts.append(block)
        total_len += len(block)
    if not parts:
        return ""
    return "[KNOWLEDGE]\n" + "\n---\n".join(parts)
