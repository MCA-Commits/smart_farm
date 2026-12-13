import csv
import io
import math
import re
from datetime import date, datetime, timedelta

from flask import (
    Blueprint,
    Response,
    abort,
    flash,
    g,
    redirect,
    render_template,
    request,
    url_for,
)

from ..extensions import db
from ..models import (
    Activity,
    Crop,
    Expense,
    FarmJournalEntry,
    FertilizerRecord,
    InventoryItem,
    IrrigationRecord,
    PestDiseaseRecord,
    Sale,
    SoilRecord,
)
from .auth import login_required, pw_error
# this is for the dashboard and farm management routes, including crop management, activities, soil, fertilizer, pest/disease, irrigation, inventory, expenses, sales, AI recommendations, reports, and settings.
bp = Blueprint("dashboard", __name__, url_prefix="/dashboard")
MODULES = [
    ("Farm Profile", "FP"),
    ("Crop Management", "CM"),
    ("Crop Calendar", "CC"),
    ("Farm Journal", "FJ"),
    ("Soil Information", "SI"),
    ("Fertilizer Management", "FM"),
    ("Pest & Disease", "PD"),
    ("Weather", "WX"),
    ("Irrigation", "IR"),
    ("Inventory", "IN"),
    ("Expenses", "EX"),
    ("Market Prices", "MP"),
    ("Sales", "SA"),
    ("AI Recommendations", "AI"),
    ("Reports", "RP"),
    ("Settings", "ST"),
]
SLUGS = {
    name.lower().replace(" & ", "-").replace(" ", "-"): (name, label)
    for name, label in MODULES
}
ICONS = {
    "paddy": "PDY",
    "rice": "RCE",
    "wheat": "WHT",
    "tomato": "TOM",
    "banana": "BAN",
    "turmeric": "TUR",
    "maize": "MAZ",
    "corn": "CRN",
    "potato": "POT",
    "chilli": "CHL",
    "onion": "ONI",
    "coconut": "COC",
    "mango": "MNG",
    "sugarcane": "SGC",
    "cotton": "CTN",
}
KIND = {
    "irrigation": "IR",
    "fertilizer": "FE",
    "planting": "PL",
    "harvest": "HV",
    "inspection": "IN",
}


def farm():
    return g.user.profile.farm


def pdate(value):
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except (ValueError, TypeError):
        return None


def finite_float(value, minimum=None, maximum=None):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number):
        return None
    if minimum is not None and number < minimum:
        return None
    if maximum is not None and number > maximum:
        return None
    return number


@bp.route("/")
@login_required
def index():
    f = farm()
    t = date.today()
    crops = f.crops
    recent = sorted(
        (activity for activity in f.activities if activity.done),
        key=lambda activity: activity.on_date,
        reverse=True,
    )[:6]
    upcoming = sorted(
        (activity for activity in f.activities if not activity.done),
        key=lambda activity: activity.on_date,
    )[:6]
    month_exp = [
        expense
        for expense in f.expenses
        if (expense.on_date.year, expense.on_date.month) == (t.year, t.month)
    ]
    month_sales = [
        sale
        for sale in f.sales
        if (sale.sold_on.year, sale.sold_on.month) == (t.year, t.month)
    ]
    cats = {}
    for expense in month_exp:
        cats[expense.category] = cats.get(expense.category, 0) + expense.amount
    harv = {}
    for crop in crops:
        harvest_month = crop.harvest_on.strftime("%b %Y")
        harv[harvest_month] = harv.get(harvest_month, 0) + (
            crop.expected_yield_q or 0
        )
    harvest_history = sorted(
        (datetime.strptime(month, "%b %Y"), month, value)
        for month, value in harv.items()
    )
    data = {
        "crops": {
            "labels": [crop.name for crop in crops],
            "values": [crop.area_acres for crop in crops],
        },
        "expenses": {"labels": list(cats), "values": list(cats.values())},
        "harvest": {
            "labels": [month for _, month, _ in harvest_history],
            "values": [value for _, _, value in harvest_history],
        },
    }
    h = datetime.now().hour
    future_crops = [crop for crop in crops if crop.harvest_on >= t]
    next_harvest = (
        min(future_crops, key=lambda crop: crop.harvest_on)
        if future_crops
        else None
    )
    overdue = [
        activity
        for activity in f.activities
        if not activity.done and activity.on_date < t
    ]
    low_inventory = [
        item
        for item in f.inventory
        if item.quantity <= (item.reorder_level or 0)
    ]
    unresolved_pests = [
        pest for pest in f.pests if pest.status.lower() != "resolved"
    ]
    open_journal = [
        entry for entry in f.journal_entries if entry.status != "Completed"
    ]
    farm_status = build_farm_status(f)
    return render_template(
        "dashboard.html",
        active="Dashboard",
        farm=f,
        crops=crops,
        recent=recent,
        upcoming=upcoming,
        icons=ICONS,
        kind=KIND,
        greeting="Morning" if h < 12 else "Afternoon" if h < 17 else "Evening",
        today=t.isoformat(),
        data=data,
        total_area=f.area_acres,
        cultivated=sum(crop.area_acres for crop in crops),
        est=sum(crop.expected_yield_q or 0 for crop in crops),
        month_total=sum(cats.values()),
        month_sales=sum(sale.total for sale in month_sales),
        month_net=sum(sale.total for sale in month_sales) - sum(cats.values()),
        next_harvest=next_harvest,
        harvest_days=(next_harvest.harvest_on - t).days if next_harvest else None,
        overdue=overdue,
        low_inventory=low_inventory,
        unresolved_pests=unresolved_pests,
        open_journal=open_journal,
        farm_status=farm_status,
        soon=[
            activity
            for activity in upcoming
            if activity.on_date <= t + timedelta(days=7)
        ],
    )

@bp.route("/<slug>", methods=["GET", "POST"])
@login_required
def module(slug):
    if slug not in SLUGS:
        abort(404)
    f = farm()
    active = SLUGS[slug][0]
    if request.method == "POST":
        if slug == "farm-profile":
            return update_farm_profile()
        if slug in ("crop-management", "crops"):
            return add_crop()
        if slug == "crop-calendar":
            return add_activity()
        if slug == "farm-journal":
            return add_journal_entry()
        if slug == "soil-information":
            return add_soil()
        if slug == "fertilizer-management":
            return add_fertilizer()
        if slug in ("pest-disease", "pest-&-disease"):
            return add_pest()
        if slug == "irrigation":
            return add_irrigation()
        if slug == "inventory":
            return add_inventory()
        if slug == "expenses":
            return add_expense()
        if slug == "sales":
            return add_sale()
        if slug == "settings":
            return update_settings()
        flash("This module does not accept manual entries.", "error")
        return redirect(url_for("dashboard.module", slug=slug))

    if slug == "crop-calendar":
        items = [
            {
                "date": activity.on_date,
                "title": activity.title,
                "kind": activity.kind,
                "done": activity.done,
            }
            for activity in f.activities
        ]
        items += [
            {
                "date": crop.harvest_on,
                "title": f"Harvest {crop.name}",
                "kind": "harvest",
                "done": crop.harvest_on <= date.today(),
            }
            for crop in f.crops
        ]
        items.sort(key=lambda x: x["date"])
    else:
        items = []
    context = {
        "active": active,
        "farm": f,
        "items": items,
        "soils": f.soils,
        "fertilizers": f.fertilizers,
        "pests": f.pests,
        "irrigations": f.irrigations,
        "inventory": f.inventory,
        "expenses": sorted(
            f.expenses, key=lambda expense: expense.on_date, reverse=True
        ),
        "sales": f.sales,
        "crops": f.crops,
        "kind": KIND,
        "today": date.today().isoformat(),
    }
    if slug == "farm-journal":
        entries = list(f.journal_entries)
        query = request.args.get("q", "").strip().lower()
        category = request.args.get("category", "").strip()
        priority = request.args.get("priority", "").strip()
        status = request.args.get("status", "").strip()
        if query:
            entries = [
                entry
                for entry in entries
                if query in entry.title.lower()
                or query in (entry.crop or "").lower()
                or query in entry.details.lower()
            ]
        if category:
            entries = [entry for entry in entries if entry.category == category]
        if priority:
            entries = [entry for entry in entries if entry.priority == priority]
        if status:
            entries = [entry for entry in entries if entry.status == status]
        context["journal_entries"] = entries
        context["journal_query"] = request.args.get("q", "")
        context["journal_category"] = category
        context["journal_priority"] = priority
        context["journal_status"] = status
        context["journal_categories"] = [
            "Observation",
            "Task",
            "Meeting",
            "Purchase",
            "Harvest",
            "Maintenance",
            "General",
        ]
        context["journal_summary"] = {
            "total": len(f.journal_entries),
            "open": sum(
                entry.status != "Completed" for entry in f.journal_entries
            ),
            "high": sum(
                entry.priority == "High" and entry.status != "Completed"
                for entry in f.journal_entries
            ),
            "completed": sum(
                entry.status == "Completed" for entry in f.journal_entries
            ),
        }
    if slug == "weather":
        context["forecast"] = [
            {
                "day": "Today",
                "icon": "P/C",
                "high": 31,
                "low": 23,
                "rain": 20,
                "detail": "Partly cloudy",
            },
            {
                "day": "Tomorrow",
                "icon": "SHW",
                "high": 29,
                "low": 22,
                "rain": 65,
                "detail": "Scattered showers",
            },
            {
                "day": "Thu",
                "icon": "RAIN",
                "high": 27,
                "low": 21,
                "rain": 80,
                "detail": "Rain likely",
            },
            {
                "day": "Fri",
                "icon": "SUN",
                "high": 30,
                "low": 22,
                "rain": 30,
                "detail": "Mostly sunny",
            },
            {
                "day": "Sat",
                "icon": "CLR",
                "high": 33,
                "low": 24,
                "rain": 10,
                "detail": "Clear",
            },
        ]
        for day in context["forecast"]:
            if day["rain"] >= 60:
                day["watering"] = (
                    "Rain is likely. Delay watering and check the soil after the rain."
                )
            elif day["rain"] > 30:
                day["watering"] = (
                    "Check soil moisture first; water only if the soil near the roots is dry."
                )
            else:
                day["watering"] = (
                    "Rain is unlikely. Water in the cool morning if the soil near the roots is dry."
                )
    if slug == "market-prices":
        prices = [
            {
                "crop": "Paddy",
                "market": "Erode Regulated Market",
                "price": 2450,
                "unit": "₹/quintal",
                "trend": "+2.4%",
                "up": True,
            },
            {
                "crop": "Tomato",
                "market": "Coimbatore",
                "price": 3100,
                "unit": "₹/quintal",
                "trend": "-1.8%",
                "up": False,
            },
            {
                "crop": "Banana",
                "market": "Pollachi",
                "price": 2200,
                "unit": "₹/quintal",
                "trend": "+0.8%",
                "up": True,
            },
            {
                "crop": "Turmeric",
                "market": "Sathyamangalam",
                "price": 14500,
                "unit": "₹/quintal",
                "trend": "+3.1%",
                "up": True,
            },
            {
                "crop": "Coconut",
                "market": "Coimbatore",
                "price": 38,
                "unit": "₹/piece",
                "trend": "-0.5%",
                "up": False,
            },
        ]
        query = request.args.get("q", "").strip().lower()
        if query:
            prices = [
                price
                for price in prices
                if query in price["crop"].lower()
                or query in price["market"].lower()
            ]
        context["prices"], context["market_query"] = prices, request.args.get("q", "")
    if slug == "ai-recommendations":
        context["recommendations"] = build_recommendations(f)
    if slug == "reports":
        context["summary"] = build_report_summary(f)
    return render_template("module.html", **context)

@bp.route("/crops", methods=["POST"])
@login_required
def add_crop():
    n, f = request.form.get("name", "").strip(), request.form
    a = finite_float(f.get("area"), minimum=0.000001)
    y = finite_float(f.get("yield") or 0, minimum=0)
    p, h = pdate(f.get("planted")), pdate(f.get("harvest"))
    if not n or a is None or y is None or not p or not h or h <= p:
        flash("Could not add the crop. Check the name, area (above 0) and that harvest is after planting.", "error")
    else:
        farm().crops.append(
            Crop(
                name=n[:80],
                area_acres=a,
                planted_on=p,
                harvest_on=h,
                expected_yield_q=y,
                status=f.get("status", "Growing"),
            )
        )
        db.session.commit()
        flash(f"{n} added to your farm.", "ok")
    if request.path.endswith("/crop-management"):
        return redirect(url_for("dashboard.module", slug="crop-management"))
    return redirect(url_for("dashboard.index"))

@bp.route("/activities", methods=["POST"])
@login_required
def add_activity():
    form = request.form
    activity_date = pdate(form.get("date"))
    kind = form.get("kind")
    title = form.get("title", "").strip()
    if kind not in KIND or not title or not activity_date:
        flash(
            "Could not add the activity. Choose a type, describe it and pick a date.",
            "error",
        )
    else:
        farm().activities.append(
            Activity(
                kind=kind,
                title=title[:200],
                on_date=activity_date,
                done=form.get("state") == "done",
            )
        )
        db.session.commit()
        flash("Activity added.", "ok")
    if request.path.endswith("/crop-calendar"):
        return redirect(url_for("dashboard.module", slug="crop-calendar"))
    return redirect(url_for("dashboard.index"))

def add_journal_entry():
    form = request.form
    entry_date = pdate(form.get("entry_date"))
    category = form.get("category", "").strip()
    title = form.get("title", "").strip()
    crop = form.get("crop", "").strip()
    priority = form.get("priority", "Normal").strip()
    weather = form.get("weather", "").strip()
    details = form.get("details", "").strip()
    status = form.get("status", "Open").strip()
    categories = ("Observation", "Task", "Meeting", "Purchase", "Harvest", "Maintenance", "General")
    if not entry_date or category not in categories or not title or len(details) < 3:
        flash("Could not add the journal entry. Complete the date, category, title and details.", "error")
    elif priority not in ("Low", "Normal", "High") or status not in ("Open", "In progress", "Completed"):
        flash("Could not add the journal entry. Choose a valid priority and status.", "error")
    else:
        farm().journal_entries.append(FarmJournalEntry(
            entry_date=entry_date,
            category=category,
            title=title[:160],
            crop=crop[:80] or None,
            priority=priority,
            weather=weather[:40] or None,
            details=details[:1000],
            status=status,
        ))
        db.session.commit()
        flash("Farm journal entry saved.", "ok")
    return redirect(url_for("dashboard.module", slug="farm-journal"))

@bp.route("/activities/<int:i>/done", methods=["POST"])
@login_required
def done(i):
    activity = Activity.query.filter_by(
        id=i, farm_id=farm().id
    ).first_or_404()
    activity.done = True
    if activity.on_date > date.today():
        activity.on_date = date.today()
    db.session.commit()
    flash("Marked as done.", "ok")
    return redirect(url_for("dashboard.index"))

@bp.route("/crops/<int:i>/delete", methods=["POST"])
@login_required
def delete_crop(i):
    c = Crop.query.filter_by(id=i, farm_id=farm().id).first_or_404()
    db.session.delete(c)
    db.session.commit()
    flash("Crop removed.", "ok")
    return redirect(url_for("dashboard.module", slug="crop-management"))

@bp.route("/activities/<int:i>/delete", methods=["POST"])
@login_required
def delete_activity(i):
    a = Activity.query.filter_by(id=i, farm_id=farm().id).first_or_404()
    db.session.delete(a)
    db.session.commit()
    flash("Activity removed.", "ok")
    return redirect(url_for("dashboard.module", slug="crop-calendar"))

@bp.route("/journal/<int:i>/delete", methods=["POST"])
@login_required
def delete_journal_entry(i):
    e = FarmJournalEntry.query.filter_by(id=i, farm_id=farm().id).first_or_404()
    db.session.delete(e)
    db.session.commit()
    flash("Journal entry removed.", "ok")
    return redirect(url_for("dashboard.module", slug="farm-journal"))

@bp.route("/journal/<int:i>/complete", methods=["POST"])
@login_required
def complete_journal_entry(i):
    e = FarmJournalEntry.query.filter_by(id=i, farm_id=farm().id).first_or_404()
    e.status = "Completed"
    db.session.commit()
    flash("Journal entry marked completed.", "ok")
    return redirect(url_for("dashboard.module", slug="farm-journal"))

@bp.route("/soil/<int:i>/delete", methods=["POST"])
@login_required
def delete_soil(i):
    r = SoilRecord.query.filter_by(id=i, farm_id=farm().id).first_or_404()
    db.session.delete(r)
    db.session.commit()
    flash("Soil record removed.", "ok")
    return redirect(url_for("dashboard.module", slug="soil-information"))

@bp.route("/fertilizers/<int:i>/delete", methods=["POST"])
@login_required
def delete_fertilizer(i):
    r = FertilizerRecord.query.filter_by(id=i, farm_id=farm().id).first_or_404()
    db.session.delete(r)
    db.session.commit()
    flash("Fertilizer record removed.", "ok")
    return redirect(url_for("dashboard.module", slug="fertilizer-management"))

@bp.route("/pests/<int:i>/delete", methods=["POST"])
@login_required
def delete_pest(i):
    r = PestDiseaseRecord.query.filter_by(id=i, farm_id=farm().id).first_or_404()
    db.session.delete(r)
    db.session.commit()
    flash("Pest or disease record removed.", "ok")
    return redirect(url_for("dashboard.module", slug="pest-disease"))

@bp.route("/irrigation/<int:i>/delete", methods=["POST"])
@login_required
def delete_irrigation(i):
    r = IrrigationRecord.query.filter_by(id=i, farm_id=farm().id).first_or_404()
    db.session.delete(r)
    db.session.commit()
    flash("Irrigation record removed.", "ok")
    return redirect(url_for("dashboard.module", slug="irrigation"))

@bp.route("/inventory/<int:i>/delete", methods=["POST"])
@login_required
def delete_inventory(i):
    r = InventoryItem.query.filter_by(id=i, farm_id=farm().id).first_or_404()
    db.session.delete(r)
    db.session.commit()
    flash("Inventory item removed.", "ok")
    return redirect(url_for("dashboard.module", slug="inventory"))

@bp.route("/expenses/<int:i>/delete", methods=["POST"])
@login_required
def delete_expense(i):
    r = Expense.query.filter_by(id=i, farm_id=farm().id).first_or_404()
    db.session.delete(r)
    db.session.commit()
    flash("Expense removed.", "ok")
    return redirect(url_for("dashboard.module", slug="expenses"))

@bp.route("/sales/<int:i>/delete", methods=["POST"])
@login_required
def delete_sale(i):
    r = Sale.query.filter_by(id=i, farm_id=farm().id).first_or_404()
    db.session.delete(r)
    db.session.commit()
    flash("Sale removed.", "ok")
    return redirect(url_for("dashboard.module", slug="sales"))

@bp.route("/sample/clear", methods=["POST"])
@login_required
def clear_sample():
    f = farm()
    for M in (Crop, Activity, Expense, SoilRecord, FertilizerRecord,
              PestDiseaseRecord, IrrigationRecord, InventoryItem, Sale):
        M.query.filter_by(farm_id=f.id, sample=True).delete()
    f.has_sample_data = False
    f.area_acres = None
    db.session.commit()
    flash("Sample data cleared. Your farm is ready for your own records.", "ok")
    return redirect(url_for("dashboard.index"))

def update_farm_profile():
    f, form = farm(), request.form
    name = form.get("name", "").strip()
    location = form.get("location", "").strip()
    area = finite_float(form.get("area"), minimum=0)
    if len(name) < 2 or not location or area is None:
        flash("Could not save the farm profile. Enter a name, location and a valid area.", "error")
    else:
        f.name, f.location, f.area_acres = name[:160], location[:160], area
        f.profile.location = location[:160]
        db.session.commit()
        flash("Farm profile updated.", "ok")
    return redirect(url_for("dashboard.module", slug="farm-profile"))

def add_soil():
    form = request.form
    tested = pdate(form.get("tested"))
    soil_type = form.get("soil_type", "").strip()
    ph = finite_float(form.get("ph"), 3, 11)
    nitrogen = finite_float(form.get("nitrogen"), 0)
    phosphorus = finite_float(form.get("phosphorus"), 0)
    potassium = finite_float(form.get("potassium"), 0)
    organic = finite_float(form.get("organic_matter"), 0)
    if not tested or not soil_type or ph is None or nitrogen is None or phosphorus is None or potassium is None or organic is None:
        flash("Could not add soil information. Complete the test date, soil type and nutrient values.", "error")
    else:
        farm().soils.append(SoilRecord(tested_on=tested, soil_type=soil_type[:80], ph=ph,
                                       nitrogen=nitrogen, phosphorus=phosphorus, potassium=potassium,
                                       organic_matter=organic, notes=form.get("notes", "").strip()[:300]))
        db.session.commit()
        flash("Soil test record added.", "ok")
    return redirect(url_for("dashboard.module", slug="soil-information"))

def add_fertilizer():
    form = request.form
    applied = pdate(form.get("applied"))
    name = form.get("name", "").strip()
    crop = form.get("crop", "").strip()
    quantity = finite_float(form.get("quantity"), 0.0001)
    method = form.get("method", "").strip()
    if not applied or not name or not crop or quantity is None or not method:
        flash("Could not add fertilizer application. Complete all required fields.", "error")
    else:
        farm().fertilizers.append(FertilizerRecord(applied_on=applied, name=name[:120],
                                                   quantity_kg=quantity, crop=crop[:80], method=method[:80],
                                                   notes=form.get("notes", "").strip()[:300]))
        db.session.commit()
        flash("Fertilizer application recorded.", "ok")
    return redirect(url_for("dashboard.module", slug="fertilizer-management"))

def add_pest():
    form = request.form
    observed = pdate(form.get("observed"))
    crop = form.get("crop", "").strip()
    pest = form.get("pest_disease", "").strip()
    severity = form.get("severity", "").strip()
    treatment = form.get("treatment", "").strip()
    status = form.get("status", "Monitoring").strip()
    if not observed or not crop or not pest or severity not in ("Low", "Moderate", "High") or not treatment:
        flash("Could not add the pest or disease record. Complete the required fields.", "error")
    else:
        farm().pests.append(PestDiseaseRecord(observed_on=observed, crop=crop[:80],
                                             pest_disease=pest[:120], severity=severity,
                                             treatment=treatment[:200], status=status[:20] or "Monitoring"))
        db.session.commit()
        flash("Pest or disease record added.", "ok")
    return redirect(url_for("dashboard.module", slug="pest-disease"))

def add_irrigation():
    form = request.form
    irrigated = pdate(form.get("irrigated"))
    crop = form.get("crop", "").strip()
    method = form.get("method", "").strip()
    water = finite_float(form.get("water"), 0.1)
    duration = None
    try:
        duration = int(form.get("duration") or 0)
    except (TypeError, ValueError):
        duration = 0
    if not irrigated or not crop or not method or water is None or duration < 0:
        flash("Could not add irrigation. Complete the date, crop, method and water amount.", "error")
    else:
        farm().irrigations.append(IrrigationRecord(irrigated_on=irrigated, crop=crop[:80],
                                                  method=method[:80], water_mm=water,
                                                  duration_minutes=duration or None,
                                                  notes=form.get("notes", "").strip()[:300]))
        db.session.commit()
        flash("Irrigation record added.", "ok")
    return redirect(url_for("dashboard.module", slug="irrigation"))

def add_inventory():
    form = request.form
    name = form.get("name", "").strip()
    category = form.get("category", "").strip()
    quantity = finite_float(form.get("quantity"), 0)
    unit = form.get("unit", "").strip()
    reorder = finite_float(form.get("reorder") or 0, 0)
    if not name or not category or quantity is None or not unit or reorder is None:
        flash("Could not add inventory. Enter a name, category, quantity and unit.", "error")
    else:
        farm().inventory.append(InventoryItem(name=name[:120], category=category[:60],
                                              quantity=quantity, unit=unit[:30],
                                              reorder_level=reorder,
                                              notes=form.get("notes", "").strip()[:300]))
        db.session.commit()
        flash("Inventory item saved.", "ok")
    return redirect(url_for("dashboard.module", slug="inventory"))

def add_expense():
    form = request.form
    category = form.get("category", "").strip()
    amount = finite_float(form.get("amount"), 0.01)
    on_date = pdate(form.get("date"))
    if not category or amount is None or not on_date:
        flash("Could not add expense. Complete the category, valid amount and date.", "error")
    else:
        farm().expenses.append(Expense(category=category[:60], amount=amount, on_date=on_date))
        db.session.commit()
        flash("Expense added.", "ok")
    return redirect(url_for("dashboard.module", slug="expenses"))

def add_sale():
    form = request.form
    sold = pdate(form.get("sold"))
    crop = form.get("crop", "").strip()
    quantity = finite_float(form.get("quantity"), 0.0001)
    price = finite_float(form.get("price"), 0)
    buyer = form.get("buyer", "").strip()
    status = form.get("status", "Completed").strip()
    if not sold or not crop or quantity is None or price is None or not buyer:
        flash("Could not add sale. Complete crop, quantity, price and buyer.", "error")
    else:
        farm().sales.append(Sale(sold_on=sold, crop=crop[:80], quantity_q=quantity,
                                 price_per_q=price, buyer=buyer[:120], status=status[:20] or "Completed"))
        db.session.commit()
        flash("Sale recorded.", "ok")
    return redirect(url_for("dashboard.module", slug="sales"))

def update_settings():
    form = request.form
    u = g.user
    name = form.get("name", "").strip()
    phone = re.sub(r"[\s-]", "", form.get("phone", "").strip())
    location = form.get("location", "").strip()
    farm_name = form.get("farm_name", "").strip()
    password = form.get("password", "")
    confirm = form.get("confirm", "")
    if len(name) < 2 or not re.fullmatch(r"\+?\d{10,14}", phone) or not location or len(farm_name) < 2:
        flash("Could not save settings. Check name, phone, location and farm name.", "error")
    elif password and (pw_error(password) or password != confirm):
        flash("Could not update password. Use 8+ characters with upper/lowercase letters and a number, and confirm it correctly.", "error")
    else:
        u.name, u.phone = name[:120], phone
        u.profile.location = location[:160]
        farm().name, farm().location = farm_name[:160], location[:160]
        if password:
            u.set_password(password)
        db.session.commit()
        flash("Settings updated.", "ok")
    return redirect(url_for("dashboard.module", slug="settings"))

def build_recommendations(f):
    recs = []
    paddy = [
        crop for crop in f.crops if crop.name.lower() in ("paddy", "rice")
    ]
    if paddy:
        recs.append(
            {
                "icon": "WTR",
                "title": "Manage paddy water precisely",
                "text": (
                    "Maintain shallow standing water during active growth, and "
                    "drain the field 7–10 days before the earliest expected harvest."
                ),
                "priority": "High",
            }
        )
    for pest in f.pests:
        if pest.status.lower() != "resolved":
            recs.append(
                {
                    "icon": "PEST",
                    "title": f"Monitor {pest.pest_disease}",
                    "text": (
                        f"{pest.treatment} Continue checks every 2–3 days "
                        f"for {pest.crop}."
                    ),
                    "priority": pest.severity,
                }
            )
    if f.soils:
        soil = f.soils[0]
        if soil.ph and (soil.ph < 6 or soil.ph > 7.5):
            recs.append(
                {
                    "icon": "SOIL",
                    "title": "Correct soil pH",
                    "text": (
                        f"The latest test shows pH {soil.ph:.1f}. Add lime or "
                        "sulphur only after a qualified local soil recommendation."
                    ),
                    "priority": "Medium",
                }
            )
        if soil.nitrogen is not None and soil.nitrogen < 35:
            recs.append(
                {
                    "icon": "N",
                    "title": "Review nitrogen nutrition",
                    "text": (
                        "Nitrogen is relatively low. Split fertilizer applications "
                        "and follow a soil-test-based crop plan."
                    ),
                    "priority": "Medium",
                }
            )
    low = [
        item
        for item in f.inventory
        if item.quantity <= (item.reorder_level or 0)
    ]
    if low:
        names = ", ".join(i.name for i in low[:3])
        recs.append(
            {
                "icon": "STK",
                "title": "Restock priority items",
                "text": f"At or below reorder level: {names}.",
                "priority": "High",
            }
        )
    if not recs:
        recs.append(
            {
                "icon": "INFO",
                "title": "Review crop conditions",
                "text": (
                    "No urgent rule-based alerts were found. Continue routine "
                    "scouting and record observations."
                ),
                "priority": "Low",
            }
        )
    return recs


def build_report_summary(f):
    month = date.today()
    expenses = [
        expense
        for expense in f.expenses
        if expense.on_date.year == month.year
        and expense.on_date.month == month.month
    ]
    sales = [
        sale
        for sale in f.sales
        if sale.sold_on.year == month.year and sale.sold_on.month == month.month
    ]
    return {
        "crop_count": len(f.crops),
        "cultivated_area": sum(crop.area_acres for crop in f.crops),
        "expected_yield": sum(
            crop.expected_yield_q or 0 for crop in f.crops
        ),
        "month_expenses": sum(expense.amount for expense in expenses),
        "month_sales": sum(sale.total for sale in sales),
        "open_activities": sum(
            not activity.done for activity in f.activities
        ),
        "low_inventory": sum(
            item.quantity <= (item.reorder_level or 0) for item in f.inventory
        ),
    }

def build_farm_status(f):
    today = date.today()
    overdue = sum(not activity.done and activity.on_date < today for activity in f.activities)
    unresolved = sum(pest.status.lower() != "resolved" for pest in f.pests)
    low_stock = sum(item.quantity <= (item.reorder_level or 0) for item in f.inventory)
    deductions = (overdue * 10) + (unresolved * 8) + (low_stock * 6)
    score = max(0, 100 - deductions)
    if score >= 85:
        label = "Healthy"
    elif score >= 65:
        label = "Needs attention"
    else:
        label = "Action required"
    return {
        "score": score,
        "label": label,
        "overdue": overdue,
        "unresolved": unresolved,
        "low_stock": low_stock,
    }

@bp.route("/reports/csv")
@login_required
def reports_csv():
    f = farm()
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["Agrova farm report"])
    writer.writerow(["Farm", f.name])
    writer.writerow(["Location", f.location])
    writer.writerow([])
    writer.writerow(["Crops"])
    writer.writerow(["Name", "Area (acres)", "Planted", "Harvest", "Status", "Expected yield (quintals)"])
    for c in f.crops:
        writer.writerow([c.name, c.area_acres, c.planted_on.isoformat(), c.harvest_on.isoformat(), c.status, c.expected_yield_q])
    writer.writerow([])
    writer.writerow(["Expenses"])
    writer.writerow(["Date", "Category", "Amount"])
    for e in f.expenses:
        writer.writerow([e.on_date.isoformat(), e.category, e.amount])
    writer.writerow([])
    writer.writerow(["Sales"])
    writer.writerow(["Date", "Crop", "Quantity (quintals)", "Price per quintal", "Buyer", "Total", "Status"])
    for s in f.sales:
        writer.writerow([s.sold_on.isoformat(), s.crop, s.quantity_q, s.price_per_q, s.buyer, s.total, s.status])
    response = Response(out.getvalue(), mimetype="text/csv")
    response.headers["Content-Disposition"] = "attachment; filename=agrova-farm-report.csv"
    return response

@bp.route("/journal/csv")
@login_required
def journal_csv():
    f = farm()
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["Date", "Category", "Title", "Crop", "Priority", "Weather", "Status", "Details"])
    for e in sorted(f.journal_entries, key=lambda x: x.entry_date, reverse=True):
        writer.writerow([e.entry_date.isoformat(), e.category, e.title, e.crop or "", e.priority,
                         e.weather or "", e.status, e.details])
    response = Response(out.getvalue(), mimetype="text/csv")
    response.headers["Content-Disposition"] = "attachment; filename=agrova-farm-journal.csv"
    return response
