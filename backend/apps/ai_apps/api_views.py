from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import AppDefinition, AppPromptProfile
from .serializers import AppDefinitionSerializer, AppPromptProfileSerializer
from django.conf import settings as django_settings
from apps.knowledge.services import (
    MAX_KNOWLEDGE_CONTEXT_CHARS,
    extract_query_terms,
    get_active_chunks_for_sources,
    render_knowledge_context_from_chunks,
    render_knowledge_context_from_sources,
    search_relevant_chunks_hybrid,
    select_relevant_knowledge_sources,
)


class AppDefinitionViewSet(viewsets.ModelViewSet):
    """AIアプリ定義の CRUD。一覧は is_active のみも可能。"""
    queryset = AppDefinition.objects.all().prefetch_related("prompt_profile", "knowledge_sources")
    serializer_class = AppDefinitionSerializer
    permission_classes = [IsAuthenticated]
    lookup_field = "slug"
    lookup_url_kwarg = "slug"

    def get_queryset(self):
        qs = AppDefinition.objects.all().prefetch_related("prompt_profile", "knowledge_sources")
        if self.request.query_params.get("active_only") == "1":
            qs = qs.filter(is_active=True)
        return qs

    @action(detail=True, methods=["get", "put", "patch"], url_path="prompt-profile")
    def prompt_profile_action(self, request, slug=None):
        """
        GET: このアプリに紐づく AppPromptProfile を返す。無ければ 404。
        PUT/PATCH: 更新。無ければ作成する。
        """
        app = self.get_object()
        profile = getattr(app, "prompt_profile", None)

        if request.method == "GET":
            if profile is None:
                return Response({"detail": "Prompt profile not found."}, status=status.HTTP_404_NOT_FOUND)
            return Response(AppPromptProfileSerializer(profile).data)

        # PUT / PATCH
        if profile is None:
            profile = AppPromptProfile(app_definition=app)
        ser = AppPromptProfileSerializer(profile, data=request.data, partial=(request.method == "PATCH"))
        ser.is_valid(raise_exception=True)
        ser.save()
        return Response(AppPromptProfileSerializer(profile).data)

    @action(detail=True, methods=["get"], url_path="knowledge-context-preview")
    def knowledge_context_preview(self, request, slug=None):
        """
        GET ?query=料金プランを教えて
        指定 query で hybrid search（vector + keyword）の結果と組み立て後の context を返す。管理用途。
        フェーズ7.6: search_mode, search_reason, threshold, selected_chunks（vector_similarity, keyword_score, final_score, matched_by）を返す。
        """
        app = self.get_object()
        query = (request.query_params.get("query") or "").strip()
        sources = list(
            app.knowledge_sources.filter(is_active=True).exclude(content="")
        )
        terms = extract_query_terms(query)
        chunks = get_active_chunks_for_sources(sources)
        threshold = float(getattr(django_settings, "RAG_VECTOR_MIN_SIMILARITY", 0.25))

        if chunks:
            ranked, search_mode, search_reason = search_relevant_chunks_hybrid(
                sources, query or " ", terms, chunks
            )
            if not ranked:
                return Response({
                    "query": query,
                    "search_mode": search_mode,
                    "search_reason": search_reason,
                    "threshold": threshold,
                    "selected_chunks": [],
                    "rendered_context": "",
                })
            selected_chunks_payload = [
                {
                    "id": c["chunk"].id,
                    "knowledge_source_id": c["chunk"].knowledge_source_id,
                    "knowledge_source_title": getattr(
                        c["chunk"].knowledge_source, "title", ""
                    ),
                    "chunk_index": getattr(c["chunk"], "chunk_index", 0),
                    "vector_similarity": c.get("vector_similarity"),
                    "keyword_score": c.get("keyword_score"),
                    "final_score": c.get("final_score"),
                    "matched_by": c.get("matched_by", ""),
                }
                for c in ranked
            ]
            chunk_score_pairs = [(c["chunk"], c["final_score"]) for c in ranked]
            rendered = render_knowledge_context_from_chunks(
                chunk_score_pairs, MAX_KNOWLEDGE_CONTEXT_CHARS
            )
            return Response({
                "query": query,
                "search_mode": search_mode,
                "search_reason": search_reason,
                "threshold": threshold,
                "selected_chunks": selected_chunks_payload,
                "rendered_context": rendered,
            })

        # chunk 未生成: source 単位（ヒット 0 なら search_mode "none"）
        selected_with_scores = select_relevant_knowledge_sources(sources, terms)
        if not selected_with_scores:
            return Response({
                "query": query,
                "search_mode": "none",
                "search_reason": "no source hit",
                "threshold": threshold,
                "selected_chunks": [],
                "selected_knowledge_sources": [],
                "rendered_context": "",
            })
        selected_sources = [s for s, _ in selected_with_scores]
        rendered = render_knowledge_context_from_sources(
            selected_sources, MAX_KNOWLEDGE_CONTEXT_CHARS
        )
        return Response({
            "query": query,
            "search_mode": "source",
            "search_reason": "source fallback (no chunks)",
            "threshold": threshold,
            "selected_chunks": [],
            "selected_knowledge_sources": [
                {"id": s.id, "title": getattr(s, "title", ""), "score": sc}
                for s, sc in selected_with_scores
            ],
            "rendered_context": rendered,
        })
