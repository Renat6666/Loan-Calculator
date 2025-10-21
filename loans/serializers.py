from rest_framework import serializers
from .models import Loan, Payment
from datetime import datetime
from decimal import Decimal, InvalidOperation
import re


class PaymentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Payment
        fields = [
            "id",
            "sequence",
            "date",
            "principal",
            "interest",
            "outstanding_before",
            "fixed_principal",
        ]


class LoanSerializer(serializers.ModelSerializer):
    payments = PaymentSerializer(many=True, read_only=True)
    loan_start_date = serializers.DateField(input_formats=["%d-%m-%Y"])

    class Meta:
        model = Loan
        fields = [
            "id",
            "amount",
            "loan_start_date",
            "number_of_payments",
            "periodicity",
            "interest_rate",
            "created_at",
            "payments",
        ]

    def validate_amount(self, value):
        if value is None:
            raise serializers.ValidationError("amount is required")
        if value <= 0:
            raise serializers.ValidationError("amount must be positive")
        return value

    def validate_interest_rate(self, value):
        if value is None:
            raise serializers.ValidationError("interest_rate is required")
        if value < 0:
            raise serializers.ValidationError("interest_rate must be >= 0")
        return value

    def validate_number_of_payments(self, value):
        if value is None or value <= 0:
            raise serializers.ValidationError("number_of_payments must be > 0")
        return value

    def validate_periodicity(self, value):
        if not isinstance(value, str):
            raise serializers.ValidationError("periodicity must be string like '1m', '2w', '5d'")
        if not re.match(r"^\d+[dwm]$", value):
            raise serializers.ValidationError("periodicity must match ^\\d+[dwm]$")
        return value

    # Додаткова ручна валідація дати не потрібна, оскільки input_formats вже це забезпечує
