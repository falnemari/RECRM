import unittest
from datetime import date, timedelta
import asyncpg
from fastapi.testclient import TestClient
from app.main import app
from app.config import settings


class TestCustomerBankAccountsSlice(unittest.IsolatedAsyncioTestCase):
    async def test_customer_bank_iban_crud_and_owner_payout_autofill(self):
        """
        TASK-00: Verify customer bank_name and bank_iban persist on create/patch,
        appear in Customer 360, auto-populate owner yield distributions, and clean up.
        """
        created_cust_id = None
        created_unit_id = None
        created_prj_id = None
        created_pmc_id = None
        created_dist_id = None

        try:
            with TestClient(app) as client:
                # 1. Create owner customer with bank details
                c_res = client.post("/api/v1/customers", json={
                    "customer_type": "INDIVIDUAL",
                    "first_name": "سعد",
                    "last_name": "المالكي",
                    "mobile": "+966591239876",
                    "bank_name": "مصرف الإنماء",
                    "bank_iban": "SA5505000068201234567000"
                })
                self.assertEqual(c_res.status_code, 201, c_res.text)
                cust = c_res.json()["data"]
                created_cust_id = cust["customer_id"]
                self.assertEqual(cust["bank_name"], "مصرف الإنماء")
                self.assertEqual(cust["bank_iban"], "SA5505000068201234567000")

                # 2. Patch customer bank details
                p_res = client.patch(f"/api/v1/customers/{created_cust_id}", json={
                    "bank_name": "البنك الأهلي السعودي",
                    "bank_iban": "SA4410000001234567890001"
                })
                self.assertEqual(p_res.status_code, 200, p_res.text)
                self.assertEqual(p_res.json()["data"]["bank_name"], "البنك الأهلي السعودي")
                self.assertEqual(p_res.json()["data"]["bank_iban"], "SA4410000001234567890001")

                # 3. Verify Customer 360 profile returns updated bank account
                c360_res = client.get(f"/api/v1/customers/{created_cust_id}/360")
                self.assertEqual(c360_res.status_code, 200)
                self.assertEqual(c360_res.json()["data"]["profile"]["bank_iban"], "SA4410000001234567890001")

                # 4. Create project, unit & FIXED management contract and verify yield preview/distribution auto-fills IBAN
                prj_res = client.post("/api/v1/projects", json={
                    "name_ar": "عمارة اختبار الآيبان",
                    "name_en": "IBAN Test Building",
                    "developer_customer_id": created_cust_id,
                    "status": "ACTIVE"
                })
                self.assertEqual(prj_res.status_code, 201)
                created_prj_id = prj_res.json()["data"]["project_id"]

                u_res = client.post("/api/v1/units", json={
                    "project_id": created_prj_id,
                    "unit_number": "APT-IBAN-101",
                    "rent_price": 36000.0,
                    "listing_purpose": "RENT",
                    "status": "AVAILABLE"
                })
                self.assertEqual(u_res.status_code, 201)
                created_unit_id = u_res.json()["data"]["unit_id"]

                today = date.today()
                pmc_res = client.post("/api/v1/management-contracts", json={
                    "customer_id": created_cust_id,
                    "start_date": today.isoformat(),
                    "end_date": (today + timedelta(days=365)).isoformat(),
                    "fee_type": "FIXED",
                    "fee_rate": 5000.0,
                    "unit_ids": [created_unit_id]
                })
                self.assertEqual(pmc_res.status_code, 201, pmc_res.text)
                created_pmc_id = pmc_res.json()["data"]["management_contract_id"]

                dist_res = client.post("/api/v1/owner-distributions", json={
                    "management_contract_id": created_pmc_id,
                    "period_start": today.isoformat(),
                    "period_end": (today + timedelta(days=90)).isoformat()
                })
                self.assertEqual(dist_res.status_code, 201, dist_res.text)
                dist_data = dist_res.json()["data"]
                created_dist_id = dist_data["distribution_id"]
                self.assertEqual(dist_data["bank_name"], "البنك الأهلي السعودي")
                self.assertEqual(dist_data["iban"], "SA4410000001234567890001")
        finally:
            conn = await asyncpg.connect(settings.asyncpg_dsn)
            try:
                if created_dist_id:
                    await conn.execute("DELETE FROM owner_yield_distributions WHERE distribution_id = $1", created_dist_id)
                if created_cust_id:
                    await conn.execute("DELETE FROM invoices WHERE payer_customer_id = $1", created_cust_id)
                if created_pmc_id:
                    await conn.execute("DELETE FROM managed_units WHERE management_contract_id = $1", created_pmc_id)
                    await conn.execute("DELETE FROM management_contracts WHERE management_contract_id = $1", created_pmc_id)
                if created_unit_id:
                    await conn.execute("DELETE FROM unit_status_history WHERE unit_id = $1", created_unit_id)
                    await conn.execute("DELETE FROM units WHERE unit_id = $1", created_unit_id)
                if created_prj_id:
                    await conn.execute("DELETE FROM projects WHERE project_id = $1", created_prj_id)
                if created_cust_id:
                    await conn.execute("DELETE FROM customers WHERE customer_id = $1", created_cust_id)
            finally:
                await conn.close()
