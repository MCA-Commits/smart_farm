import os
import re
import unittest
from datetime import date, timedelta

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
    Sale,
    FarmJournalEntry,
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

    def test_dashboard_operational_summary(self):
        today = date.today()
        with app.app_context():
            farm = Farm.query.one()
            farm.crops.append(Crop(
                name="Paddy",
                area_acres=2,
                planted_on=today - timedelta(days=30),
                harvest_on=today + timedelta(days=10),
                status="Growing",
                expected_yield_q=20,
            ))
            farm.activities.append(Activity(
                kind="irrigation",
                title="Overdue irrigation",
                on_date=today - timedelta(days=2),
                done=False,
            ))
            farm.inventory.append(InventoryItem(
                name="Urea",
                category="Fertilizer",
                quantity=1,
                unit="bags",
                reorder_level=3,
            ))
            farm.expenses.append(Expense(category="Seeds", amount=200, on_date=today))
            farm.sales.append(Sale(
                sold_on=today,
                crop="Paddy",
                quantity_q=5,
                price_per_q=100,
                buyer="Local market",
                status="Completed",
            ))
            db.session.commit()

        response = self.client.get("/dashboard/")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Net this month", response.data)
        self.assertIn(b"1 overdue task", response.data)
        self.assertIn(b"1 low-stock item", response.data)
        self.assertIn(b"Paddy", response.data)
        self.assertIn(b"10 days", response.data)

    def test_farm_journal_add_filter_complete_and_delete(self):
        data = {
            "csrf_token": self.csrf,
            "entry_date": date.today().isoformat(),
            "category": "Observation",
            "title": "Inspect north field",
            "crop": "Paddy",
            "priority": "High",
            "weather": "Sunny",
            "details": "Leaves look healthy; check drainage next week.",
            "status": "Open",
        }
        response = self.client.post("/dashboard/farm-journal", data=data, follow_redirects=True)
        self.assertIn(b"Farm journal entry saved", response.data)
        with app.app_context():
            entry = FarmJournalEntry.query.one()
            entry_id = entry.id

        response = self.client.get("/dashboard/farm-journal?q=Paddy&priority=High")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Inspect north field", response.data)

        response = self.client.post(
            f"/dashboard/journal/{entry_id}/complete",
            data={"csrf_token": self.csrf},
            follow_redirects=True,
        )
        self.assertIn(b"marked completed", response.data)
        with app.app_context():
            self.assertEqual(FarmJournalEntry.query.one().status, "Completed")

        response = self.client.post(
            f"/dashboard/journal/{entry_id}/delete",
            data={"csrf_token": self.csrf},
            follow_redirects=True,
        )
        self.assertIn(b"Journal entry removed", response.data)
        with app.app_context():
            self.assertEqual(FarmJournalEntry.query.count(), 0)

    def test_all_module_pages_render(self):
        slugs = (
            "farm-profile", "crop-management", "crop-calendar", "farm-journal", "soil-information",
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

    def test_weather_module_explains_watering_timing(self):
        response = self.client.get("/dashboard/weather")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"When should I water my plants?", response.data)
        self.assertIn(b"Water in the cool early morning", response.data)
        self.assertIn(b"Rain is likely. Delay watering", response.data)
        self.assertIn(b"not connected to a live weather service", response.data)


if __name__ == "__main__":
    unittest.main()
