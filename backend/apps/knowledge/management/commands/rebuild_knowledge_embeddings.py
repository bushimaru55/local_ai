"""
KnowledgeChunk の embedding を一括または source 単位で再生成する。

例:
  python manage.py rebuild_knowledge_embeddings --all
  python manage.py rebuild_knowledge_embeddings --source_id=1
"""
from django.core.management.base import BaseCommand

from apps.knowledge.models import KnowledgeSource
from apps.knowledge.services import (
    rebuild_embeddings_for_all_chunks,
    rebuild_embeddings_for_source,
)


class Command(BaseCommand):
    help = "KnowledgeChunk の embedding を再生成する（--all または --source_id=N）"

    def add_arguments(self, parser):
        parser.add_argument(
            "--all",
            action="store_true",
            help="全 chunk の embedding を再生成する",
        )
        parser.add_argument(
            "--source_id",
            type=int,
            metavar="ID",
            help="指定した KnowledgeSource に属する chunk のみ再生成する",
        )

    def handle(self, *args, **options):
        if options["all"]:
            result = rebuild_embeddings_for_all_chunks()
            self.stdout.write(
                self.style.SUCCESS(
                    f"Embedding 再生成: updated={result['updated']}, failed={result['failed']}"
                )
            )
            return
        if options.get("source_id") is not None:
            sid = options["source_id"]
            try:
                source = KnowledgeSource.objects.get(pk=sid)
            except KnowledgeSource.DoesNotExist:
                self.stderr.write(self.style.ERROR(f"KnowledgeSource id={sid} が存在しません"))
                return
            n = rebuild_embeddings_for_source(source)
            self.stdout.write(
                self.style.SUCCESS(
                    f"Source id={sid} ({source.title}): {n} 件の chunk の embedding を再生成しました"
                )
            )
            return
        self.stderr.write(
            self.style.ERROR("--all または --source_id=N のいずれかを指定してください")
        )
