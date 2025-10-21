from rest_framework.response import Response
from rest_framework import status
from rest_framework.decorators import api_view
from datetime import datetime
from decimal import Decimal
from .models import Loan, Payment
from .serializers import LoanSerializer
from .schedules import generate_schedule, rate_per_period


@api_view(["POST"])
def create_loan(request):
    data = request.data
    serializer = LoanSerializer(data=data)
    if serializer.is_valid():
        loan = serializer.save()
        schedule = generate_schedule(
            P=Decimal(loan.amount),
            annual_r=Decimal(loan.interest_rate),
            start_date=loan.loan_start_date,
            n=loan.number_of_payments,
            periodicity=loan.periodicity,
        )
        payments = []
        for item in schedule:
            payments.append(
                Payment(
                    loan=loan,
                    sequence=int(item["id"]),
                    date=item["date"],
                    principal=item["principal"],
                    interest=item["interest"],
                    outstanding_before=item["outstanding_before"],
                )
            )
        Payment.objects.bulk_create(payments)
        loan.refresh_from_db()
        return Response(LoanSerializer(loan).data, status=status.HTTP_201_CREATED)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(["GET"])
def get_loan(request, pk):
    try:
        loan = Loan.objects.get(pk=pk)
    except Loan.DoesNotExist:
        return Response({"error": "Loan not found"}, status=status.HTTP_404_NOT_FOUND)

    return Response(LoanSerializer(loan).data)


def _recalculate_from(loan: Loan, start_sequence: int):
    payments = list(loan.payments.order_by("sequence"))
    n = loan.number_of_payments
    periodicity = loan.periodicity
    i = rate_per_period(Decimal(loan.interest_rate), periodicity)

    if start_sequence == 1:
        outstanding = Decimal(loan.amount)
    else:
        prev = payments[start_sequence - 2]
        outstanding = (prev.outstanding_before - prev.principal).quantize(Decimal("0.01"))

    for idx in range(start_sequence - 1, n):
        pmt = payments[idx]
        pmt.outstanding_before = outstanding
        if pmt.fixed_principal:
            pmt.interest = (outstanding * i).quantize(Decimal("0.01"))
            if pmt.principal > outstanding:
                pmt.principal = outstanding
            outstanding = (outstanding - pmt.principal).quantize(Decimal("0.01"))
            continue
        remaining_unfixed_indices = [j for j in range(idx, n) if not payments[j].fixed_principal]
        remaining_unfixed = len(remaining_unfixed_indices)

        if remaining_unfixed <= 0:
            break

        if i == 0:
            principal = (outstanding / Decimal(remaining_unfixed)).quantize(Decimal("0.01"))
            if idx == remaining_unfixed_indices[-1]:
                principal = outstanding
            interest = Decimal("0.00")
        else:
            one_plus_i_pow_minus_n = (Decimal(1) + i) ** Decimal(-remaining_unfixed)
            EMI = (i * outstanding) / (Decimal(1) - one_plus_i_pow_minus_n)
            EMI = EMI.quantize(Decimal("0.01"))
            interest = (outstanding * i).quantize(Decimal("0.01"))
            principal = (EMI - interest).quantize(Decimal("0.01"))
            if idx == remaining_unfixed_indices[-1]:
                principal = outstanding
                interest = (EMI - principal).quantize(Decimal("0.01"))

        pmt.interest = interest
        pmt.principal = principal
        outstanding = (outstanding - principal).quantize(Decimal("0.01"))

    Payment.objects.bulk_update(payments, ["outstanding_before", "interest", "principal"])


@api_view(["PATCH"])
def reduce_payment_principal(request, pk, sequence):
    try:
        loan = Loan.objects.get(pk=pk)
    except Loan.DoesNotExist:
        return Response({"error": "Loan not found"}, status=status.HTTP_404_NOT_FOUND)

    try:
        pmt = loan.payments.get(sequence=sequence)
    except Payment.DoesNotExist:
        return Response({"error": "Payment not found"}, status=status.HTTP_404_NOT_FOUND)

    reduce_by = request.data.get("reduce_by")
    if reduce_by is None:
        return Response({"error": "Field 'reduce_by' is required"}, status=status.HTTP_400_BAD_REQUEST)

    try:
        reduce_by = Decimal(str(reduce_by))
    except Exception:
        return Response({"error": "Invalid 'reduce_by'"}, status=status.HTTP_400_BAD_REQUEST)

    if reduce_by <= 0:
        return Response({"error": "'reduce_by' must be positive"}, status=status.HTTP_400_BAD_REQUEST)

    new_principal = (Decimal(pmt.principal) - reduce_by).quantize(Decimal("0.01"))
    if new_principal < Decimal("0.00"):
        new_principal = Decimal("0.00")

    i = rate_per_period(Decimal(loan.interest_rate), loan.periodicity)
    pmt.fixed_principal = True
    pmt.principal = new_principal
    pmt.interest = (Decimal(pmt.outstanding_before) * i).quantize(Decimal("0.01"))
    pmt.save(update_fields=["fixed_principal", "principal", "interest"])

    _recalculate_from(loan, sequence + 1)

    loan.refresh_from_db()
    return Response(LoanSerializer(loan).data)
