import logging

from django.conf import settings
from django.db import transaction as db_transaction
from django.db.models import Count, F, Max, Sum
from django.db.models.functions import TruncMonth
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from jars.models import Jar, Transaction
from jars.permissions import IsJarOwner
from jars.serializers import (
    JarDetailSerializer,
    JarSerializer,
    MonthlySummaryItemSerializer,
    TransactionSerializer,
)
from jars.services import calculate_roundup

logger = logging.getLogger(__name__)


def _enforce_jar_ownership(view: APIView, request: Request, jar: Jar) -> None:
    permission = IsJarOwner()
    if not permission.has_object_permission(request, view, jar):
        view.permission_denied(request, message=permission.message)




class JarCreateView(APIView):
    def post(self, request: Request) -> Response:
        serializer = JarSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        jar = serializer.save(user=request.user)

        return Response(JarSerializer(jar).data, status=status.HTTP_201_CREATED)


class JarDetailView(APIView):
    def get(self, request: Request, jar_id: int) -> Response:
        jar = get_object_or_404(Jar, pk=jar_id)
        _enforce_jar_ownership(self, request, jar)

        jar = Jar.objects.prefetch_related("transactions").get(pk=jar_id)

        return Response(JarDetailSerializer(jar).data, status=status.HTTP_200_OK)


class TransactionView(APIView):
    def post(self, request: Request, jar_id: int) -> Response:
        jar = get_object_or_404(Jar, pk=jar_id)
        _enforce_jar_ownership(self, request, jar)

        serializer = TransactionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        validated = serializer.validated_data
        roundup = calculate_roundup(validated["amount"])

        with db_transaction.atomic():
            # select_for_update locks the row so concurrent requests cannot
            # both read the same old_balance and corrupt the final total.
            jar = Jar.objects.select_for_update().get(pk=jar_id)
            old_balance = jar.balance

            Transaction.objects.create(
                jar=jar,
                merchant=validated["merchant"],
                amount=validated["amount"],
                rounded_up_to=roundup["rounded_up_to"],
                roundup_amount=roundup["roundup_amount"],
            )

            # F() keeps the addition inside the DB — avoids the lost-update
            # race that would occur if we fetched the balance into Python first.
            Jar.objects.filter(pk=jar_id).update(
                balance=F("balance") + roundup["roundup_amount"]
            )

            jar.refresh_from_db()

        new_balance = jar.balance


        if roundup["roundup_amount"] == 0:
            message = f"No round-up — ₹{validated['amount']} is already a round number."
        else:
            message = f"₹{roundup['roundup_amount']} added to {jar.name}."

        return Response(
            {
                "merchant": validated["merchant"],
                "amount": str(validated["amount"]),
                "rounded_up_to": str(roundup["rounded_up_to"]),
                "roundup_amount": str(roundup["roundup_amount"]),
                "jar_balance": str(new_balance),
                "message": message,
            },
            status=status.HTTP_200_OK,
        )


class JarSummaryView(APIView):
    def get(self, request: Request, jar_id: int) -> Response:
        jar = get_object_or_404(Jar, pk=jar_id)
        _enforce_jar_ownership(self, request, jar)

        monthly_data = (
            Transaction.objects
            .filter(jar=jar)
            .annotate(month=TruncMonth("created_at"))
            .values("month")
            .annotate(
                total_saved=Sum("roundup_amount"),
                transaction_count=Count("id"),
                largest_roundup=Max("roundup_amount"),
            )
            .order_by("-month")
        )

        summary_items = [
            {
                "month": row["month"].strftime("%B %Y"),
                "total_saved": row["total_saved"],
                "transaction_count": row["transaction_count"],
                "largest_roundup": row["largest_roundup"],
            }
            for row in monthly_data
        ]

        serializer = MonthlySummaryItemSerializer(summary_items, many=True)

        return Response(
            {
                "jar": jar.name,
                "total_balance": str(jar.balance),
                "summary": serializer.data,
            },
            status=status.HTTP_200_OK,
        )
