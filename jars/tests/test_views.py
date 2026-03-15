from decimal import Decimal
from datetime import datetime, timezone as tz

import pytest
from django.contrib.auth.models import User
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from jars.models import Jar, Transaction


@pytest.fixture
def client() -> APIClient:
    return APIClient()


@pytest.fixture
def user(db) -> User:
    return User.objects.create_user(
        username="shreyas",
        email="shreyas@test.com",
        password="securepass123",
    )


@pytest.fixture
def other_user(db) -> User:
    return User.objects.create_user(
        username="otheruser",
        email="other@test.com",
        password="securepass123",
    )


@pytest.fixture
def auth_client(client, user) -> APIClient:
    token = str(RefreshToken.for_user(user).access_token)
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
    return client


@pytest.fixture
def other_auth_client(client, other_user) -> APIClient:
    token = str(RefreshToken.for_user(other_user).access_token)
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
    return client


@pytest.fixture
def jar(user) -> Jar:
    return Jar.objects.create(user=user, name="Vacation Fund")


@pytest.mark.django_db
class TestJarCreateView:
    def test_creates_jar_with_zero_balance(self, auth_client):
        response = auth_client.post("/api/jars/", {"name": "Emergency Fund"}, format="json")

        assert response.status_code == 201
        assert response.data["name"] == "Emergency Fund"
        assert response.data["balance"] == "0.00"
        assert "id" in response.data

    def test_jar_is_scoped_to_requesting_user(self, auth_client, user):
        auth_client.post("/api/jars/", {"name": "My Jar"}, format="json")

        assert Jar.objects.get(name="My Jar").user == user

    def test_unauthenticated_returns_401(self, client):
        assert client.post("/api/jars/", {"name": "x"}, format="json").status_code == 401

    def test_missing_name_returns_400(self, auth_client):
        assert auth_client.post("/api/jars/", {}, format="json").status_code == 400

    def test_blank_name_returns_400(self, auth_client):
        assert auth_client.post("/api/jars/", {"name": "   "}, format="json").status_code == 400

    def test_name_too_long_returns_400(self, auth_client):
        assert auth_client.post("/api/jars/", {"name": "x" * 101}, format="json").status_code == 400


@pytest.mark.django_db
class TestJarDetailView:
    def test_empty_jar_response_shape(self, auth_client, jar):
        response = auth_client.get(f"/api/jars/{jar.pk}/")

        assert response.status_code == 200
        assert response.data["balance"] == "0.00"
        assert response.data["total_transactions"] == 0
        assert response.data["transactions"] == []

    def test_transactions_are_embedded(self, auth_client, jar):
        Transaction.objects.create(
            jar=jar,
            merchant="Zomato",
            amount=Decimal("237.00"),
            rounded_up_to=Decimal("240.00"),
            roundup_amount=Decimal("3.00"),
        )
        response = auth_client.get(f"/api/jars/{jar.pk}/")

        assert response.data["total_transactions"] == 1
        assert response.data["transactions"][0]["merchant"] == "Zomato"

    def test_other_users_jar_returns_403(self, other_auth_client, jar):
        assert other_auth_client.get(f"/api/jars/{jar.pk}/").status_code == 403

    def test_nonexistent_jar_returns_404(self, auth_client):
        assert auth_client.get("/api/jars/99999/").status_code == 404

    def test_unauthenticated_returns_401(self, client, jar):
        assert client.get(f"/api/jars/{jar.pk}/").status_code == 401


@pytest.mark.django_db
class TestTransactionView:
    def test_successful_transaction_response(self, auth_client, jar):
        response = auth_client.post(
            f"/api/jars/{jar.pk}/transact/",
            {"merchant": "Zomato", "amount": 237},
            format="json",
        )

        assert response.status_code == 200
        assert response.data["rounded_up_to"] == "240.00"
        assert response.data["roundup_amount"] == "3.00"
        assert response.data["jar_balance"] == "3.00"

    def test_balance_updated_in_database(self, auth_client, jar):
        auth_client.post(
            f"/api/jars/{jar.pk}/transact/",
            {"merchant": "Zomato", "amount": 237},
            format="json",
        )

        jar.refresh_from_db()
        assert jar.balance == Decimal("3.00")

    def test_five_transactions_accumulate_correctly(self, auth_client, jar):
        purchases = [
            {"merchant": "Zomato",  "amount": 237},  # → ₹3
            {"merchant": "Swiggy",  "amount": 183},  # → ₹7
            {"merchant": "Auto",    "amount": 54},   # → ₹6
            {"merchant": "Chai",    "amount": 22},   # → ₹8
            {"merchant": "Grocery", "amount": 461},  # → ₹9
        ]
        for p in purchases:
            auth_client.post(f"/api/jars/{jar.pk}/transact/", p, format="json")

        jar.refresh_from_db()
        assert jar.balance == Decimal("33.00")

    def test_transaction_record_persisted(self, auth_client, jar):
        auth_client.post(
            f"/api/jars/{jar.pk}/transact/",
            {"merchant": "BookMyShow", "amount": 352},
            format="json",
        )

        txn = Transaction.objects.get(jar=jar)
        assert txn.amount == Decimal("352.00")
        assert txn.rounded_up_to == Decimal("360.00")
        assert txn.roundup_amount == Decimal("8.00")

    def test_exact_multiple_returns_zero_roundup(self, auth_client, jar):
        response = auth_client.post(
            f"/api/jars/{jar.pk}/transact/",
            {"merchant": "BookMyShow", "amount": 300},
            format="json",
        )

        assert response.data["roundup_amount"] == "0.00"
        assert "already a round number" in response.data["message"]

    def test_zero_amount_returns_400(self, auth_client, jar):
        assert auth_client.post(
            f"/api/jars/{jar.pk}/transact/",
            {"merchant": "X", "amount": 0},
            format="json",
        ).status_code == 400

    def test_negative_amount_returns_400(self, auth_client, jar):
        assert auth_client.post(
            f"/api/jars/{jar.pk}/transact/",
            {"merchant": "X", "amount": -50},
            format="json",
        ).status_code == 400

    def test_non_numeric_amount_returns_400(self, auth_client, jar):
        assert auth_client.post(
            f"/api/jars/{jar.pk}/transact/",
            {"merchant": "X", "amount": "abc"},
            format="json",
        ).status_code == 400

    def test_missing_merchant_returns_400(self, auth_client, jar):
        assert auth_client.post(
            f"/api/jars/{jar.pk}/transact/",
            {"amount": 237},
            format="json",
        ).status_code == 400

    def test_blank_merchant_returns_400(self, auth_client, jar):
        assert auth_client.post(
            f"/api/jars/{jar.pk}/transact/",
            {"merchant": "   ", "amount": 237},
            format="json",
        ).status_code == 400

    def test_other_users_jar_returns_403(self, other_auth_client, jar):
        assert other_auth_client.post(
            f"/api/jars/{jar.pk}/transact/",
            {"merchant": "Zomato", "amount": 237},
            format="json",
        ).status_code == 403

    def test_nonexistent_jar_returns_404(self, auth_client):
        assert auth_client.post(
            "/api/jars/99999/transact/",
            {"merchant": "Zomato", "amount": 237},
            format="json",
        ).status_code == 404

    def test_unauthenticated_returns_401(self, client, jar):
        assert client.post(
            f"/api/jars/{jar.pk}/transact/",
            {"merchant": "Zomato", "amount": 237},
            format="json",
        ).status_code == 401


@pytest.mark.django_db
class TestJarSummaryView:
    def _txn(self, jar, merchant, amount, roundup):
        return Transaction.objects.create(
            jar=jar,
            merchant=merchant,
            amount=Decimal(amount),
            rounded_up_to=Decimal(str(int(Decimal(amount)) + int(Decimal(roundup)))),
            roundup_amount=Decimal(roundup),
        )

    def test_empty_jar_returns_empty_summary(self, auth_client, jar):
        response = auth_client.get(f"/api/jars/{jar.pk}/summary/")

        assert response.status_code == 200
        assert response.data["total_balance"] == "0.00"
        assert response.data["summary"] == []

    def test_response_shape(self, auth_client, jar):
        self._txn(jar, "Zomato", "237.00", "3.00")
        response = auth_client.get(f"/api/jars/{jar.pk}/summary/")

        entry = response.data["summary"][0]
        assert "month" in entry
        assert "total_saved" in entry
        assert "transaction_count" in entry
        assert "largest_roundup" in entry

    def test_single_month_aggregation(self, auth_client, jar):
        self._txn(jar, "Zomato",  "237.00", "3.00")
        self._txn(jar, "Swiggy",  "183.00", "7.00")
        self._txn(jar, "Auto",    "54.00",  "6.00")
        self._txn(jar, "Chai",    "22.00",  "8.00")
        self._txn(jar, "Grocery", "461.00", "9.00")

        response = auth_client.get(f"/api/jars/{jar.pk}/summary/")

        assert len(response.data["summary"]) == 1
        assert response.data["summary"][0]["transaction_count"] == 5
        assert response.data["summary"][0]["total_saved"] == "33.00"
        assert response.data["summary"][0]["largest_roundup"] == "9.00"

    def test_largest_roundup_is_max_not_last(self, auth_client, jar):
        self._txn(jar, "Zomato",  "237.00", "3.00")
        self._txn(jar, "Grocery", "461.00", "9.00")  # largest
        self._txn(jar, "Chai",    "22.00",  "8.00")  # written last

        assert auth_client.get(
            f"/api/jars/{jar.pk}/summary/"
        ).data["summary"][0]["largest_roundup"] == "9.00"

    def test_multi_month_grouping(self, auth_client, jar):
        txn_march = self._txn(jar, "Zomato", "237.00", "3.00")
        txn_feb   = self._txn(jar, "Auto",   "54.00",  "6.00")

        Transaction.objects.filter(pk=txn_feb.pk).update(
            created_at=datetime(2026, 2, 15, 12, 0, 0, tzinfo=tz.utc)
        )

        response = auth_client.get(f"/api/jars/{jar.pk}/summary/")

        assert len(response.data["summary"]) == 2
        assert response.data["summary"][0]["month"] == "March 2026"
        assert response.data["summary"][1]["month"] == "February 2026"

    def test_month_label_is_human_readable(self, auth_client, jar):
        self._txn(jar, "Zomato", "237.00", "3.00")
        label = auth_client.get(f"/api/jars/{jar.pk}/summary/").data["summary"][0]["month"]

        assert " " in label          # "March 2026", not "2026-03-01"
        assert label[0].isupper()    # starts with full month name

    def test_other_users_jar_returns_403(self, other_auth_client, jar):
        assert other_auth_client.get(f"/api/jars/{jar.pk}/summary/").status_code == 403

    def test_nonexistent_jar_returns_404(self, auth_client):
        assert auth_client.get("/api/jars/99999/summary/").status_code == 404

    def test_unauthenticated_returns_401(self, client, jar):
        assert client.get(f"/api/jars/{jar.pk}/summary/").status_code == 401
