from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from .models import KnowledgeSource
from .serializers import KnowledgeSourceSerializer


class KnowledgeSourceViewSet(viewsets.ModelViewSet):
    """ナレッジソースの CRUD。管理用途。"""
    queryset = KnowledgeSource.objects.all().prefetch_related("chunks")
    serializer_class = KnowledgeSourceSerializer
    permission_classes = [IsAuthenticated]
    lookup_field = "slug"
    lookup_url_kwarg = "slug"
