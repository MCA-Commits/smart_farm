import os
import re
import unittest
from datetime import date

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["AGROVA_SECRET"] = "test-secret"

from app.extensions import db
from app.models import (
    FarmerProfile,
    Farm,
    User,
    Crop,
    SoilRecord,
    Expense,
    Activity,
    PestDiseaseRecord,
    InventoryItem,
)
from run import app


class CropValidationTests(unittest.TestCase):
    def setUp(self):
        app.config.update(TESTING=True)
        with app.app_context():
            db.drop_all()
            db.create_all()
            user = User(name="Test Farmer", email="test@example.com", phone="9876543210")
            user.set_password("FarmSafe123")
            user.profile = FarmerProfile(location="Erode")
            user.profile.farm = Farm(name="Test Farm", location="Erode")
            db.session.add(user)
            db.session.commit()

        self.client = app.test_client()
        login_page = self.client.get("/login")
        csrf = re.search(rb'name="csrf_token" value="([^"]+)"', login_page.data).group(1).decode()
        self.client.post("/login", data={
            "csrf_token": csrf,
            "email": "test@example.com",
            "password": "FarmSafe123",
        })
        dashboard = self.client.get("/dashboard/")
        self.csrf = re.search(rb'name="csrf_token" value="([^"]+)"', dashboard.data).group(1).decode()

    def crop_data(self):
        return {
            "csrf_token": self.csrf,
            "name": "Paddy",
            "area": "1.5",
            "planted": "2026-12-01",
            "harvest": "2027-03-01",
            "yield": "2",
            "status": "Growing",
        }

    def test_rejects_non_finite_area_and_yield(self):
        for field, value in (("area", "NaN"), ("area", "Infinity"), ("yield", "NaN"), ("yield", "Infinity")):
            with self.subTest(field=field, value=value):
                data = self.crop_data()
                data[field] = value
                response = self.client.post("/dashboard/crops", data=data, follow_redirects=True)
                self.assertIn(b"Could not add the crop", response.data)
                with app.app_context():
                    self.assertEqual(Crop.query.count(), 0)

    def test_accepts_finite_crop_values(self):
        response = self.client.post("/dashboard/crops", data=self.crop_data(), follow_redirects=True)
        self.assertIn(b"Paddy", response.data)
        with app.app_context():
            crop = Crop.query.one()
            self.assertEqual(crop.area_acres, 1.5)
            self.assertEqual(crop.expected_yield_q, 2)

    def test_accepts_and_validates_soil_record(self):
        invalid = {
            "csrf_token": self.csrf,
            "tested": "2026-12-12",
            "soil_type": "Loamy",
            "ph": "12",
            "organic_matter": "3",
            "nitrogen": "40",
            "phosphorus": "30",
            "potassium": "35",
        }
        response = self.client.post("/dashboard/soil-information", data=invalid, follow_redirects=True)
        self.assertIn(b"Could not add soil information", response.data)
        with app.app_context():
            self.assertEqual(SoilRecord.query.count(), 0)

        invalid["ph"] = "6.8"
        response = self.client.post("/dashboard/soil-information", data=invalid, follow_redirects=True)
        self.assertIn(b"Soil test record added", response.data)
        with app.app_context():
            record = SoilRecord.query.one()
            self.assertEqual(record.ph, 6.8)

    def test_expense_persists_and_deletes(self):
        data = {
            "csrf_token": self.csrf,
            "date": "2026-12-12",
            "category": "Seeds",
            "amount": "1250.50",
        }
        response = self.client.post("/dashboard/expenses", data=data, follow_redirects=True)
        self.assertIn(b"Expense added", response.data)
        with app.app_context():
            expense = Expense.query.one()
            expense_id = expense.id
        response = self.client.post(
            f"/dashboard/expenses/{expense_id}/delete",
            data={"csrf_token": self.csrf},
            follow_redirects=True,
        )
        self.assertIn(b"Expense removed", response.data)
        with app.app_context():
            self.assertEqual(Expense.query.count(), 0)

    def test_all_module_pages_render(self):
        slugs = (
            "farm-profile", "crop-management", "crop-calendar", "soil-information",
            "fertilizer-management", "pest-disease", "weather", "irrigation",
            "inventory", "expenses", "market-prices", "sales",
            "ai-recommendations", "reports", "settings",
        )
        for slug in slugs:
            with self.subTest(slug=slug):
                response = self.client.get(f"/dashboard/{slug}")
                self.assertEqual(response.status_code, 200)
                self.assertNotIn(b"Coming soon", response.data)

    def test_dashboard_farm_health_status(self):
        with app.app_context():
            farm = Farm.query.one()
            farm.activities.append(Activity(
                kind="inspection",
                title="Overdue field inspection",
                on_date=date(2020, 1, 1),
                done=False,
            ))
            farm.pests.append(PestDiseaseRecord(
                observed_on=date.today(),
                crop="Paddy",
                pest_disease="Leaf spot",
                severity="High",
                treatment="Inspect and isolate affected plants",
                status="Monitoring",
            ))
            farm.inventory.append(InventoryItem(
                name="Neem oil",
                category="Crop protection",
                quantity=1,
                unit="litres",
                reorder_level=3,
            ))
            db.session.commit()

        response = self.client.get("/dashboard/")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Farm Health", response.data)
        self.assertIn(b"76%", response.data)
        self.assertIn(b"Needs attention", response.data)


if __name__ == "__main__":
    unittest.main()
