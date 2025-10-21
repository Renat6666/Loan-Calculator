from decimal import Decimal

from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase


class LoanApiTests(APITestCase):
    def setUp(self):
        self.base_url = "/api/loans/"

    # POST tests
    def test_create_loan_success_dd_mm_yyyy(self):
        payload = {
            "amount": 1000,
            "loan_start_date": "10-01-2024",
            "number_of_payments": 4,
            "periodicity": "1m",
            "interest_rate": 0.1,
        }
        resp = self.client.post(self.base_url, data=payload, format="json")
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        data = resp.json()
        self.assertIn("payments", data)
        self.assertEqual(len(data["payments"]), 4)

    def test_create_loan_invalid_date_format(self):
        payload = {
            "amount": 1000,
            "loan_start_date": "2024-01-10",  # not accepted
            "number_of_payments": 4,
            "periodicity": "1m",
            "interest_rate": 0.1,
        }
        resp = self.client.post(self.base_url, data=payload, format="json")
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("loan_start_date", resp.json())

    def test_create_loan_invalid_periodicity(self):
        payload = {
            "amount": 1000,
            "loan_start_date": "10-01-2024",
            "number_of_payments": 4,
            "periodicity": "1x",  # invalid unit
            "interest_rate": 0.1,
        }
        resp = self.client.post(self.base_url, data=payload, format="json")
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("periodicity", resp.json())

    def test_create_loan_zero_interest(self):
        payload = {
            "amount": 1000,
            "loan_start_date": "10-01-2024",
            "number_of_payments": 4,
            "periodicity": "1m",
            "interest_rate": 0.0,
        }
        resp = self.client.post(self.base_url, data=payload, format="json")
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        data = resp.json()
        interests = [Decimal(p["interest"]) for p in data["payments"]]
        self.assertTrue(all(i == Decimal("0.00") for i in interests))
        principals = [Decimal(p["principal"]) for p in data["payments"]]
        self.assertEqual(sum(principals), Decimal("1000.00"))

    def test_create_loan_interest_declines_over_time(self):
        payload = {
            "amount": 1000,
            "loan_start_date": "10-01-2024",
            "number_of_payments": 4,
            "periodicity": "1m",
            "interest_rate": 0.1,
        }
        resp = self.client.post(self.base_url, data=payload, format="json")
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        data = resp.json()
        interests = [Decimal(p["interest"]) for p in data["payments"]]
        self.assertGreater(interests[0], interests[-1])

    # Helper to create a loan for PATCH/GET tests
    def _create_basic_loan(self):
        payload = {
            "amount": 1000,
            "loan_start_date": "10-01-2024",
            "number_of_payments": 4,
            "periodicity": "1m",
            "interest_rate": 0.1,
        }
        resp = self.client.post(self.base_url, data=payload, format="json")
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        return resp.json()["id"]

    # PATCH tests
    def test_reduce_payment_success(self):
        payload = {
            "amount": 1000,
            "loan_start_date": "10-01-2024",
            "number_of_payments": 4,
            "periodicity": "1m",
            "interest_rate": 0.1,
        }
        create_resp = self.client.post(self.base_url, data=payload, format="json")
        self.assertEqual(create_resp.status_code, status.HTTP_201_CREATED)
        loan_id = create_resp.json()["id"]
        old_p2_principal = Decimal(create_resp.json()["payments"][1]["principal"])  # sequence 2

        url = f"/api/loans/{loan_id}/payments/2/reduce/"
        resp = self.client.patch(url, data={"reduce_by": 50}, format="json")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        data = resp.json()
        p2 = next(p for p in data["payments"] if p["sequence"] == 2)
        self.assertEqual(Decimal(p2["principal"]), old_p2_principal - Decimal("50.00"))
        self.assertTrue(p2["fixed_principal"])

    def test_reduce_payment_missing_body(self):
        loan_id = self._create_basic_loan()
        url = f"/api/loans/{loan_id}/payments/2/reduce/"
        resp = self.client.patch(url, data={}, format="json")
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_reduce_payment_negative_amount(self):
        loan_id = self._create_basic_loan()
        url = f"/api/loans/{loan_id}/payments/2/reduce/"
        resp = self.client.patch(url, data={"reduce_by": -10}, format="json")
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_reduce_payment_loan_not_found(self):
        url = "/api/loans/9999/payments/2/reduce/"
        resp = self.client.patch(url, data={"reduce_by": 10}, format="json")
        self.assertEqual(resp.status_code, status.HTTP_404_NOT_FOUND)

    def test_reduce_payment_not_found(self):
        loan_id = self._create_basic_loan()
        url = f"/api/loans/{loan_id}/payments/999/reduce/"
        resp = self.client.patch(url, data={"reduce_by": 10}, format="json")
        self.assertEqual(resp.status_code, status.HTTP_404_NOT_FOUND)

    # GET test
    def test_get_loan_details(self):
        loan_id = self._create_basic_loan()
        url = f"/api/loans/{loan_id}/"
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        data = resp.json()
        self.assertIn("payments", data)
        self.assertEqual(len(data["payments"]), data["number_of_payments"])
