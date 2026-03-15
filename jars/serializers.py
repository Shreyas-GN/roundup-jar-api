from django.contrib.auth import authenticate
from django.contrib.auth.models import User
from rest_framework import serializers
from rest_framework_simplejwt.tokens import RefreshToken

from jars.models import Jar, Transaction


class RegisterSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, min_length=8)

    def validate_username(self, value: str) -> str:
        if User.objects.filter(username=value).exists():
            raise serializers.ValidationError("A user with this username already exists.")
        return value

    def validate_email(self, value: str) -> str:
        if User.objects.filter(email=value).exists():
            raise serializers.ValidationError("A user with this email already exists.")
        return value

    def create(self, validated_data: dict) -> User:
        return User.objects.create_user(
            username=validated_data["username"],
            email=validated_data["email"],
            password=validated_data["password"],
        )


class LoginSerializer(serializers.Serializer):
    username = serializers.CharField()
    password = serializers.CharField(write_only=True)

    def validate(self, data: dict) -> dict:
        user = authenticate(username=data["username"], password=data["password"])
        if user is None:
            raise serializers.ValidationError("Invalid credentials.")
        data["user"] = user
        return data

    def get_tokens(self, user: User) -> dict:
        refresh = RefreshToken.for_user(user)
        return {
            "access": str(refresh.access_token),
            "token_type": "Bearer",
        }


class JarSerializer(serializers.ModelSerializer):
    class Meta:
        model = Jar
        fields = ["id", "name", "balance", "created_at"]
        read_only_fields = ["id", "balance", "created_at"]

    def validate_name(self, value: str) -> str:
        if not value.strip():
            raise serializers.ValidationError("Jar name cannot be blank.")
        return value.strip()


class TransactionSerializer(serializers.Serializer):
    """
    Input-only serializer for transaction creation.

    Not a ModelSerializer because the computed fields (rounded_up_to,
    roundup_amount) come from services.py — they are never submitted.
    """

    merchant = serializers.CharField(max_length=100)
    amount = serializers.DecimalField(max_digits=10, decimal_places=2)

    def validate_merchant(self, value: str) -> str:
        if not value.strip():
            raise serializers.ValidationError("Merchant name cannot be blank.")
        return value.strip()

    def validate_amount(self, value) -> object:
        if value <= 0:
            raise serializers.ValidationError("Amount must be greater than 0.")
        return value


class TransactionReadSerializer(serializers.ModelSerializer):
    class Meta:
        model = Transaction
        fields = ["id", "merchant", "amount", "rounded_up_to", "roundup_amount", "created_at"]


class JarDetailSerializer(serializers.ModelSerializer):
    transactions = TransactionReadSerializer(many=True, read_only=True)
    total_transactions = serializers.SerializerMethodField()

    class Meta:
        model = Jar
        fields = ["id", "name", "balance", "total_transactions", "transactions"]

    def get_total_transactions(self, obj: Jar) -> int:
        return obj.transactions.count()


class MonthlySummaryItemSerializer(serializers.Serializer):
    month = serializers.CharField()
    total_saved = serializers.DecimalField(max_digits=10, decimal_places=2)
    transaction_count = serializers.IntegerField()
    largest_roundup = serializers.DecimalField(max_digits=10, decimal_places=2)
