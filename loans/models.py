from django.db import models

class Loan(models.Model):
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    loan_start_date = models.DateField()
    number_of_payments = models.PositiveIntegerField()
    periodicity = models.CharField(max_length=5)
    interest_rate = models.DecimalField(max_digits=5, decimal_places=4)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Loan #{self.id} ({self.amount})"


class Payment(models.Model):
    loan = models.ForeignKey(Loan, on_delete=models.CASCADE, related_name="payments")
    sequence = models.PositiveIntegerField()
    date = models.DateField()
    principal = models.DecimalField(max_digits=12, decimal_places=2)
    interest = models.DecimalField(max_digits=12, decimal_places=2)
    outstanding_before = models.DecimalField(max_digits=12, decimal_places=2)
    fixed_principal = models.BooleanField(default=False)

    def __str__(self):
        return f"Payment {self.sequence} for Loan #{self.loan_id}"
