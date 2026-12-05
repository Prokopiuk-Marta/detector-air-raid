import logging

from drf_spectacular.utils import OpenApiExample, extend_schema, inline_serializer
from rest_framework import serializers, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import (
    TokenBlacklistView,
    TokenObtainPairView,
    TokenRefreshView,
)

from monitoring.schema import AUTH_401, VALIDATION_400, error_response

from .serializers import ProfileSerializer, RegisterSerializer, UserSerializer
from .throttles import LoginRateThrottle, RegisterRateThrottle, throttled_error

logger = logging.getLogger(__name__)

AUTH = ["Автентифікація"]


TOO_MANY_429 = error_response(
    429, "Забагато спроб з цієї адреси.", "Забагато спроб. Спробуйте знову через 60 с."
)


class RegisterView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [RegisterRateThrottle]
    serializer_class = RegisterSerializer

    @extend_schema(
        tags=AUTH,
        summary="Реєстрація",
        description=(
            "Обов'язкові: username, email, password, password_confirm. "
            "Пароль — щонайменше 8 символів, не лише цифри, не схожий на username "
            "чи email. Email має бути унікальним (без урахування регістру)."
        ),
        request=RegisterSerializer,
        responses={201: UserSerializer, 400: VALIDATION_400, 429: TOO_MANY_429},
        examples=[
            OpenApiExample(
                "Нова користувачка",
                value={
                    "username": "marta",
                    "email": "marta@example.com",
                    "first_name": "Марта",
                    "password": "Svitlo2026!",
                    "password_confirm": "Svitlo2026!",
                },
                request_only=True,
            )
        ],
    )
    def throttled(self, request, wait):
        raise throttled_error(wait)

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        logger.info("Зареєстровано користувача %s (id %s)", user.username, user.id)
        return Response(UserSerializer(user).data, status=status.HTTP_201_CREATED)


class LoginView(TokenObtainPairView):
    throttle_classes = [LoginRateThrottle]

    @extend_schema(
        tags=AUTH,
        summary="Вхід: отримати JWT",
        description=(
            "Повертає access-токен (живе 15 хв) і refresh-токен (1 доба). "
            "Access передають у заголовку Authorization: Bearer <access>."
        ),
        responses={
            200: inline_serializer(
                name="TokenPair",
                fields={
                    "access": serializers.CharField(),
                    "refresh": serializers.CharField(),
                },
            ),
            401: error_response(
                401, "Неправильний логін або пароль.", "Неправильний логін або пароль."
            ),
            429: TOO_MANY_429,
        },
    )
    def throttled(self, request, wait):
        raise throttled_error(wait)

    def post(self, request, *args, **kwargs):
        response = super().post(request, *args, **kwargs)
        logger.info("Успішний вхід: %s", request.data.get("username"))
        return response


class RefreshView(TokenRefreshView):
    @extend_schema(
        tags=AUTH,
        summary="Оновити access-токен",
        description="Приймає refresh-токен і повертає новий access-токен.",
        responses={
            200: inline_serializer(
                name="AccessToken", fields={"access": serializers.CharField()}
            ),
            401: error_response(
                401,
                "Refresh-токен недійсний або прострочений.",
                "Токен недійсний або прострочений. Оновіть access-токен через "
                "/api/v1/auth/token/refresh/ або увійдіть знову.",
            ),
        },
    )
    def post(self, request, *args, **kwargs):
        return super().post(request, *args, **kwargs)


class LogoutView(TokenBlacklistView):
    @extend_schema(
        tags=AUTH,
        summary="Вихід: відкликати refresh-токен",
        description=(
            "Вносить refresh-токен у чорний список: оновити ним access-токен "
            "більше не вийде. Access-токен у заголовку не потрібен. Уже виданий "
            "access-токен діє до кінця свого строку (до 15 хв)."
        ),
        request=inline_serializer(
            name="LogoutRequest", fields={"refresh": serializers.CharField()}
        ),
        responses={
            200: inline_serializer(name="LogoutResponse", fields={}),
            400: VALIDATION_400,
            401: error_response(
                401,
                "Refresh-токен недійсний, прострочений або вже відкликаний.",
                "Токен недійсний або прострочений. Оновіть access-токен через "
                "/api/v1/auth/token/refresh/ або увійдіть знову.",
            ),
        },
    )
    def post(self, request, *args, **kwargs):
        response = super().post(request, *args, **kwargs)
        # Токен уже перевірено й відкликано вище, тут лише читаємо, чий він.
        token = RefreshToken(request.data["refresh"], verify=False)
        logger.info(
            "Вихід: refresh-токен користувача id %s відкликано", token["user_id"]
        )
        return response


class MeView(APIView):
    permission_classes = [IsAuthenticated]
    serializer_class = UserSerializer

    @extend_schema(
        tags=AUTH,
        summary="Поточний користувач",
        responses={200: UserSerializer, 401: AUTH_401},
    )
    def get(self, request):
        return Response(UserSerializer(request.user).data)


class ProfileView(APIView):
    permission_classes = [IsAuthenticated]
    serializer_class = ProfileSerializer

    @extend_schema(
        tags=AUTH,
        summary="Мій профіль",
        responses={200: ProfileSerializer, 401: AUTH_401},
    )
    def get(self, request):
        return Response(ProfileSerializer(request.user).data)

    @extend_schema(
        tags=AUTH,
        summary="Змінити мій профіль",
        description=(
            "Можна змінити email, first_name і last_name. username змінити не можна: "
            "якщо його передати, він ігнорується. Email має бути унікальним "
            "без урахування регістру."
        ),
        request=ProfileSerializer,
        responses={200: ProfileSerializer, 400: VALIDATION_400, 401: AUTH_401},
    )
    def patch(self, request):
        serializer = ProfileSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        logger.info(
            "Користувач %s оновив профіль: %s",
            request.user.username,
            sorted(serializer.validated_data),
        )
        return Response(serializer.data)
