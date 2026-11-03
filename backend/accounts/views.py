from rest_framework import status
from drf_spectacular.utils import extend_schema, inline_serializer, OpenApiParameter
from drf_spectacular.types import OpenApiTypes
from rest_framework import serializers as drf_serializers
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import AllowAny
from rest_framework_simplejwt.tokens import RefreshToken
from .models import User
from .permissions import IsTeacher
from .serializers import UserSerializer, RegisterSerializer, LoginSerializer


def tokens_for(user):
    refresh = RefreshToken.for_user(user)
    return {"access": str(refresh.access_token), "refresh": str(refresh)}


class RegisterView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(tags=["Auth"], request=RegisterSerializer, responses={201: OpenApiTypes.OBJECT})
    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        if serializer.is_valid():
            user = serializer.save()
            return Response({
                "message": "User registered successfully",
                "user": UserSerializer(user).data,
                "tokens": tokens_for(user),
            }, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class LoginView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(tags=["Auth"], request=LoginSerializer, responses={200: OpenApiTypes.OBJECT})
    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        if serializer.is_valid():
            user = serializer.validated_data['user']
            return Response({
                "message": "Login successful",
                "user": UserSerializer(user).data,
                "tokens": tokens_for(user),
            }, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class LogoutView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(tags=["Auth"], request=None, responses={200: OpenApiTypes.OBJECT})
    def post(self, request):
        return Response({"message": "Logged out successfully"})


class CurrentUserView(APIView):
    @extend_schema(tags=["Auth"], responses={200: OpenApiTypes.OBJECT})
    def get(self, request):
        return Response({"authenticated": True, "user": UserSerializer(request.user).data})


class UserListView(APIView):
    permission_classes = [IsTeacher]

    @extend_schema(tags=["Auth"], parameters=[OpenApiParameter("role", str, description="STUDENT / TEACHER / ADMIN")], responses=UserSerializer(many=True))
    def get(self, request):
        users = User.objects.all().order_by('-id')
        role_filter = request.query_params.get('role')
        if role_filter:
            users = users.filter(role=role_filter)
        return Response(UserSerializer(users, many=True).data)
