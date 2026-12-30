import json
import logging
from hashlib import sha256
from uuid import uuid4

from asgiref.sync import sync_to_async
from django.http import JsonResponse
from django.utils.decorators import method_decorator
from django.views import View
from django.views.decorators.csrf import csrf_exempt
from rest_framework import serializers
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.authentication import JWTAuthentication

from .service import ask

logger = logging.getLogger(__name__)


class QuerySerializer(serializers.Serializer):
    question = serializers.CharField()
    session_id = serializers.CharField(
        max_length=100, required=False, allow_null=True, allow_blank=True
    )


def conversation_key(request, session_id):
    auth = JWTAuthentication().authenticate(request)
    if request.headers.get("Authorization") and not auth:
        raise AuthenticationFailed()
    owner = f"user:{auth[0].pk}" if auth else "guest"
    return sha256(f"{owner}:{session_id}".encode()).hexdigest()


@method_decorator(csrf_exempt, name="dispatch")
class ChatbotView(View):
    http_method_names = ["post", "options"]

    async def post(self, request):
        if request.content_type != "application/json":
            return JsonResponse({"detail": "JSON 요청이 필요합니다."}, status=415)
        try:
            payload = json.loads(request.body)
        except (ValueError, UnicodeError):
            return JsonResponse({"detail": "JSON 형식을 확인해 주세요."}, status=400)

        serializer = QuerySerializer(data=payload)
        if not serializer.is_valid():
            return JsonResponse(serializer.errors, status=400)

        data = serializer.validated_data
        session_id = data.get("session_id") or str(uuid4())
        try:
            key = await sync_to_async(conversation_key)(request, session_id)
            result = await ask(data["question"], key)
            result["session_id"] = session_id
            return JsonResponse(result)
        except AuthenticationFailed:
            return JsonResponse({"detail": "다시 로그인해 주세요."}, status=401)
        except Exception:
            logger.exception("챗봇 요청 처리 실패")
            return JsonResponse(
                {"detail": "챗봇 요청을 처리하지 못했습니다."}, status=503
            )
