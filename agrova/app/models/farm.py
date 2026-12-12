from datetime import datetime, date, timedelta
from ..extensions import db

class FarmerProfile(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), unique=True, nullable=False)
    location = db.Column(db.String(160), nullable=False)
    user = db.relationship("User", back_populates="profile")
    farm = db.relationship("Farm", uselist=False, back_populates="profile", cascade="all, delete-orphan")

class Farm(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    profile_id = db.Column(db.Integer, db.ForeignKey("farmer_profile.id"), unique=True, nullable=False)
    name = db.Column(db.String(160), nullable=False)
    location = db.Column(db.String(160), nullable=False)
    area_acres = db.Column(db.Float)
    has_sample_data = db.Column(db.Boolean, default=False)
    profile = db.relationship("FarmerProfile", back_populates="farm")
    crops = db.relationship("Crop", cascade="all, delete-orphan", order_by="Crop.planted_on")
    activities = db.relationship("Activity", cascade="all, delete-orphan")
    expenses = db.relationship("Expense", cascade="all, delete-orphan")
    soils = db.relationship("SoilRecord", cascade="all, delete-orphan", order_by="desc(SoilRecord.tested_on)")
    fertilizers = db.relationship("FertilizerRecord", cascade="all, delete-orphan", order_by="desc(FertilizerRecord.applied_on)")
    pests = db.relationship("PestDiseaseRecord", cascade="all, delete-orphan", order_by="desc(PestDiseaseRecord.observed_on)")
    irrigations = db.relationship("IrrigationRecord", cascade="all, delete-orphan", order_by="desc(IrrigationRecord.irrigated_on)")
    inventory = db.relationship("InventoryItem", cascade="all, delete-orphan", order_by="InventoryItem.name")
    sales = db.relationship("Sale", cascade="all, delete-orphan", order_by="desc(Sale.sold_on)")
    journal_entries = db.relationship("FarmJournalEntry", cascade="all, delete-orphan", order_by="desc(FarmJournalEntry.entry_date)")

class Crop(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    farm_id = db.Column(db.Integer, db.ForeignKey("farm.id"), nullable=False)
    name = db.Column(db.String(80), nullable=False)
    area_acres = db.Column(db.Float, nullable=False)
    planted_on = db.Column(db.Date, nullable=False)
    harvest_on = db.Column(db.Date, nullable=False)
    status = db.Column(db.String(20), default="Growing")
    expected_yield_q = db.Column(db.Float, default=0)
    sample = db.Column(db.Boolean, default=False)

    @property
    def progress(self):
        total = (self.harvest_on - self.planted_on).days or 1
        return max(0, min(100, round((date.today() - self.planted_on).days / total * 100)))

class Activity(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    farm_id = db.Column(db.Integer, db.ForeignKey("farm.id"), nullable=False)
    kind = db.Column(db.String(20), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    on_date = db.Column(db.Date, nullable=False)
    done = db.Column(db.Boolean, default=True)
    sample = db.Column(db.Boolean, default=False)

class Expense(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    farm_id = db.Column(db.Integer, db.ForeignKey("farm.id"), nullable=False)
    category = db.Column(db.String(60), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    on_date = db.Column(db.Date, nullable=False)
    sample = db.Column(db.Boolean, default=False)

class SoilRecord(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    farm_id = db.Column(db.Integer, db.ForeignKey("farm.id"), nullable=False)
    tested_on = db.Column(db.Date, nullable=False)
    soil_type = db.Column(db.String(80), nullable=False)
    ph = db.Column(db.Float)
    nitrogen = db.Column(db.Float)
    phosphorus = db.Column(db.Float)
    potassium = db.Column(db.Float)
    organic_matter = db.Column(db.Float)
    notes = db.Column(db.String(300))
    sample = db.Column(db.Boolean, default=False)

class FertilizerRecord(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    farm_id = db.Column(db.Integer, db.ForeignKey("farm.id"), nullable=False)
    applied_on = db.Column(db.Date, nullable=False)
    name = db.Column(db.String(120), nullable=False)
    quantity_kg = db.Column(db.Float, nullable=False)
    crop = db.Column(db.String(80), nullable=False)
    method = db.Column(db.String(80), nullable=False)
    notes = db.Column(db.String(300))
    sample = db.Column(db.Boolean, default=False)

class PestDiseaseRecord(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    farm_id = db.Column(db.Integer, db.ForeignKey("farm.id"), nullable=False)
    observed_on = db.Column(db.Date, nullable=False)
    crop = db.Column(db.String(80), nullable=False)
    pest_disease = db.Column(db.String(120), nullable=False)
    severity = db.Column(db.String(20), nullable=False)
    treatment = db.Column(db.String(200), nullable=False)
    status = db.Column(db.String(20), nullable=False)
    sample = db.Column(db.Boolean, default=False)

class IrrigationRecord(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    farm_id = db.Column(db.Integer, db.ForeignKey("farm.id"), nullable=False)
    irrigated_on = db.Column(db.Date, nullable=False)
    crop = db.Column(db.String(80), nullable=False)
    method = db.Column(db.String(80), nullable=False)
    water_mm = db.Column(db.Float, nullable=False)
    duration_minutes = db.Column(db.Integer)
    notes = db.Column(db.String(300))
    sample = db.Column(db.Boolean, default=False)

class InventoryItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    farm_id = db.Column(db.Integer, db.ForeignKey("farm.id"), nullable=False)
    name = db.Column(db.String(120), nullable=False)
    category = db.Column(db.String(60), nullable=False)
    quantity = db.Column(db.Float, nullable=False)
    unit = db.Column(db.String(30), nullable=False)
    reorder_level = db.Column(db.Float, default=0)
    notes = db.Column(db.String(300))
    sample = db.Column(db.Boolean, default=False)

class Sale(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    farm_id = db.Column(db.Integer, db.ForeignKey("farm.id"), nullable=False)
    sold_on = db.Column(db.Date, nullable=False)
    crop = db.Column(db.String(80), nullable=False)
    quantity_q = db.Column(db.Float, nullable=False)
    price_per_q = db.Column(db.Float, nullable=False)
    buyer = db.Column(db.String(120), nullable=False)
    status = db.Column(db.String(20), default="Completed")
    sample = db.Column(db.Boolean, default=False)

    @property
    def total(self):
        return (self.quantity_q or 0) * (self.price_per_q or 0)

class FarmJournalEntry(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    farm_id = db.Column(db.Integer, db.ForeignKey("farm.id"), nullable=False)
    entry_date = db.Column(db.Date, nullable=False)
    category = db.Column(db.String(40), nullable=False)
    title = db.Column(db.String(160), nullable=False)
    crop = db.Column(db.String(80))
    priority = db.Column(db.String(20), nullable=False, default="Normal")
    weather = db.Column(db.String(40))
    details = db.Column(db.String(1000), nullable=False)
    status = db.Column(db.String(20), nullable=False, default="Open")
    sample = db.Column(db.Boolean, default=False)

def seed_sample(farm):
    """Fill a farm with clearly-flagged demonstration records."""
    t = date.today(); d = lambda n: t + timedelta(days=n)
    farm.area_acres = 12.5; farm.has_sample_data = True
    for n, a, p, h, s, y in [("Paddy", 5, -70, 50, "Growing", 110), ("Tomato", 2.5, -45, 25, "Flowering", 60),
                             ("Banana", 3, -150, 90, "Growing", 75), ("Turmeric", 2, -20, 160, "Seedling", 40)]:
        farm.crops.append(Crop(name=n, area_acres=a, planted_on=d(p), harvest_on=d(h), status=s, expected_yield_q=y, sample=True))
    for k, ti, o, done in [("fertilizer", "Applied urea to paddy field", -1, True), ("irrigation", "Drip irrigation – tomato block", -2, True),
                           ("harvest", "First banana bunches harvested", -4, True), ("planting", "Planted turmeric rhizomes", -20, True),
                           ("irrigation", "Irrigate tomato block", 1, False), ("fertilizer", "Apply potash to banana", 3, False),
                           ("inspection", "Inspect paddy for pests", 5, False), ("harvest", "Tomato harvest begins", 25, False)]:
        farm.activities.append(Activity(kind=k, title=ti, on_date=d(o), done=done, sample=True))
    for c, a in [("Seeds", 4200), ("Fertilizer", 6800), ("Labour", 9500), ("Water", 3100), ("Fuel", 2400)]:
        farm.expenses.append(Expense(category=c, amount=a, on_date=t, sample=True))
    farm.soils.append(SoilRecord(tested_on=d(-15), soil_type="Loamy", ph=6.8, nitrogen=42, phosphorus=31, potassium=38, organic_matter=3.2, notes="Good structure with moderate fertility.", sample=True))
    for name, q, crop, method in [("Urea", 35, "Paddy", "Broadcast"), ("MOP", 18, "Banana", "Ring placement")]:
        farm.fertilizers.append(FertilizerRecord(applied_on=d(-2 if name == "Urea" else -8), name=name, quantity_kg=q, crop=crop, method=method, notes="Follow label and soil-test guidance.", sample=True))
    farm.pests.append(PestDiseaseRecord(observed_on=d(-6), crop="Tomato", pest_disease="Early blight", severity="Moderate", treatment="Remove infected leaves; apply approved fungicide.", status="Monitoring", sample=True))
    for off, crop, method, mm, mins in [(-2, "Tomato", "Drip", 18, 55), (-5, "Paddy", "Flood", 32, 90)]:
        farm.irrigations.append(IrrigationRecord(irrigated_on=d(off), crop=crop, method=method, water_mm=mm, duration_minutes=mins, notes="Applied based on recent rainfall.", sample=True))
    for name, category, quantity, unit, reorder in [("Urea 50 kg", "Fertilizer", 2, "bags", 1), ("Tomato seeds", "Seeds", 5, "packets", 2), ("Neem oil", "Crop protection", 8, "litres", 3), ("Drip emitters", "Irrigation", 120, "pieces", 30)]:
        farm.inventory.append(InventoryItem(name=name, category=category, quantity=quantity, unit=unit, reorder_level=reorder, notes="Sample stock record", sample=True))
    for off, crop, qty, price, buyer in [(-12, "Paddy", 18, 2450, "Green Grain Traders"), (-30, "Tomato", 8.5, 3100, "Erode Market Yard")]:
        farm.sales.append(Sale(sold_on=d(off), crop=crop, quantity_q=qty, price_per_q=price, buyer=buyer, status="Completed", sample=True))
