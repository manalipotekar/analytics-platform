from django.conf import settings
from django.core.exceptions import ObjectDoesNotExist
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView

REFRESH = "refresh_token"
ACCESS = "access_token"
REFRESH_PATH = "/api/auth/"


def set_cookies(response):
    """Move the refresh token out of the body; copy access into a cookie for Dash."""
    common = {"httponly": True, "secure": settings.JWT_COOKIE_SECURE, "samesite": "Strict"}
    jwt = settings.SIMPLE_JWT
    response.set_cookie(REFRESH, response.data.pop("refresh"), path=REFRESH_PATH,
                        max_age=jwt["REFRESH_TOKEN_LIFETIME"], **common)
    response.set_cookie(ACCESS, response.data["access"], path="/",
                        max_age=jwt["ACCESS_TOKEN_LIFETIME"], **common)
    return response


class LoginView(TokenObtainPairView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"

    def post(self, request, *args, **kwargs):
        return set_cookies(super().post(request, *args, **kwargs))


class RefreshView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def get_authenticate_header(self, request):
        return "Bearer"  # without this DRF answers 403 instead of 401

    def post(self, request):
        serializer = TokenRefreshSerializer(data={"refresh": request.COOKIES.get(REFRESH, "")})
        try:
            serializer.is_valid(raise_exception=True)
        except TokenError as error:
            raise InvalidToken(error.args[0])
        except (ValidationError, ObjectDoesNotExist):
            raise InvalidToken("Please log in again.")
        return set_cookies(Response(dict(serializer.validated_data)))


class LogoutView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        try:
            RefreshToken(request.COOKIES.get(REFRESH, "")).blacklist()
        except TokenError:
            pass  # already invalid: still clear the cookies
        response = Response(status=204)
        response.delete_cookie(REFRESH, path=REFRESH_PATH, samesite="Strict")
        response.delete_cookie(ACCESS, path="/", samesite="Strict")
        return response
