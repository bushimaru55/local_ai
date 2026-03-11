"""
KnowledgeSource 保存時に chunk を自動再生成する。
"""
from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import KnowledgeSource
from .services import rebuild_chunks_for_knowledge_source


@receiver(post_save, sender=KnowledgeSource)
def rebuild_chunks_on_source_save(sender, instance, **kwargs):
    """KnowledgeSource 保存後に chunk を再構築する。"""
    if kwargs.get("raw"):
        return
    rebuild_chunks_for_knowledge_source(instance)
