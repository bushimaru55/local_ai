from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response

from .models import Room, Message
from .serializers import (
    RoomSerializer,
    RoomCreateUpdateSerializer,
    MessageSerializer,
    MessageCreateSerializer,
    SendMessageResponseSerializer,
)
from .services import send_message_and_generate_reply


class RoomViewSet(viewsets.ModelViewSet):
    """チャットルームの一覧・作成・取得・更新・削除。自分のルームのみ。"""
    def get_queryset(self):
        return Room.objects.filter(owner=self.request.user)

    def get_serializer_class(self):
        if self.action in ("list", "retrieve"):
            return RoomSerializer
        return RoomCreateUpdateSerializer

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)

    @action(detail=True, methods=["post"], url_path="messages")
    def add_message(self, request, pk=None):
        """
        ルームにメッセージを1件追加。
        content のみ、または role=user + content のときは user メッセージ保存後に LLM で返答を生成し、
        assistant メッセージと実行ログを保存して両方返す。それ以外は従来どおり1件だけ保存。
        """
        room = self.get_object()
        data = request.data or {}
        content = data.get("content")
        role = data.get("role")

        if content is not None and (role is None or str(role).lower() == "user"):
            try:
                result = send_message_and_generate_reply(room, content, request.user)
            except ValueError as e:
                return Response({"detail": str(e)}, status=status.HTTP_400_BAD_REQUEST)
            resp_ser = SendMessageResponseSerializer(result)
            return Response(resp_ser.data, status=status.HTTP_201_CREATED)

        ser = MessageCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        ser.save(room=room)
        return Response(MessageSerializer(ser.instance).data, status=status.HTTP_201_CREATED)


class MessageViewSet(viewsets.ReadOnlyModelViewSet):
    """メッセージの一覧・取得のみ。?room=<id> でルーム指定可能。"""
    serializer_class = MessageSerializer

    def get_queryset(self):
        qs = Message.objects.filter(room__owner=self.request.user)
        room_id = self.request.query_params.get("room")
        if room_id:
            qs = qs.filter(room_id=room_id)
        return qs
