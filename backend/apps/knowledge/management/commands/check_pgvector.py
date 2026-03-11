"""
pgvector 拡張が有効かどうか、および KnowledgeChunk.embedding が利用可能かを確認する。

成功時: exit 0
失敗時: メッセージを stderr に出力し exit 1

例:
  python manage.py check_pgvector
"""
from django.core.management.base import BaseCommand
from django.db import connection


class Command(BaseCommand):
    help = "pgvector 拡張と KnowledgeChunk.embedding の利用可否を確認する"

    def handle(self, *args, **options):
        with connection.cursor() as cur:
            # 拡張の有無
            cur.execute(
                "SELECT 1 FROM pg_extension WHERE extname = 'vector'"
            )
            if not cur.fetchone():
                self.stderr.write(
                    self.style.ERROR(
                        "pgvector 拡張が有効ではありません。"
                        " PostgreSQL で CREATE EXTENSION vector; を実行するか、"
                        " pgvector 付きイメージ（例: pgvector/pgvector:pg16）を使用してください。"
                    )
                )
                return
            self.stdout.write(self.style.SUCCESS("pgvector 拡張: 有効"))

            # テーブル・カラムの存在（migration 適用済みなら embedding がある）
            cur.execute("""
                SELECT 1 FROM information_schema.columns
                WHERE table_name = 'knowledge_knowledgechunk' AND column_name = 'embedding'
            """)
            if not cur.fetchone():
                self.stderr.write(
                    self.style.ERROR(
                        "knowledge_knowledgechunk.embedding が存在しません。"
                        " python manage.py migrate knowledge を実行してください。"
                    )
                )
                return
            self.stdout.write(self.style.SUCCESS("KnowledgeChunk.embedding: 利用可能"))
        self.stdout.write(self.style.SUCCESS("pgvector の利用準備ができています。"))
