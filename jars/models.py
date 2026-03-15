from django.contrib.auth.models import User
from django.db import models


class Jar(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="jars")
    name = models.CharField(max_length=100)
    # DecimalField, not FloatField — float arithmetic produces precision errors on money.
    balance = models.DecimalField(max_digits=10, decimal_places=2, default="0.00")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.name} ({self.user.username}) — ₹{self.balance}"


class Transaction(models.Model):
    jar = models.ForeignKey(Jar, on_delete=models.CASCADE, related_name="transactions")
    merchant = models.CharField(max_length=100)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    rounded_up_to = models.DecimalField(max_digits=10, decimal_places=2)
    roundup_amount = models.DecimalField(max_digits=10, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.merchant} ₹{self.amount} → +₹{self.roundup_amount}"
