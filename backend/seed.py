import hashlib
import hmac
import json
import os
from pathlib import Path

from models import Dish, Restaurant, SessionLocal, User, init_db

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"

CITY_COORDS = {
    "Bengaluru": (12.9716, 77.5946),
    "Mumbai": (19.0760, 72.8777),
    "Delhi": (28.6139, 77.2090),
    "Hyderabad": (17.3850, 78.4867),
    "Pune": (18.5204, 73.8567),
    "Chennai": (13.0827, 80.2707),
}


def hash_password(password: str) -> str:
    salt = os.urandom(16).hex()
    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 100_000).hex()
    return f"{salt}${dk}"


def verify_password(password: str, stored: str) -> bool:
    try:
        salt, expected = stored.split("$", 1)
    except ValueError:
        return False
    actual = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 100_000).hex()
    return hmac.compare_digest(actual, expected)


def seed():
    init_db()
    db = SessionLocal()
    try:
        # 1. Restaurants
        with open(DATA_DIR / "restaurants.json", "r", encoding="utf-8") as f:
            restaurants = json.load(f)
        for r in restaurants:
            if not db.get(Restaurant, r["id"]):
                db.add(Restaurant(
                    id=r["id"],
                    name=r["name"],
                    city=r["city"],
                    cuisine=r["cuisine"],
                    description=r.get("description", ""),
                    lat=r["lat"],
                    lng=r["lng"],
                    rating=r["rating"],
                    open_hours=r.get("open_hours", "10:00-23:00"),
                    is_open=bool(r.get("is_open", True)),
                    price_band=r.get("price_band", 2),
                ))

        # 2. Dishes
        with open(DATA_DIR / "dishes.json", "r", encoding="utf-8") as f:
            dishes = json.load(f)
        for d in dishes:
            if not db.get(Dish, d["id"]):
                db.add(Dish(
                    id=d["id"],
                    restaurant_id=d["restaurant_id"],
                    name=d["name"],
                    veg_type=d["veg_type"],
                    jain_friendly=bool(d.get("jain_friendly", False)),
                    spice_level=int(d.get("spice_level", 1)),
                    allergens=json.dumps(d.get("allergens", [])),
                    price=int(d["price"]),
                    prep_minutes=int(d.get("prep_minutes", 20)),
                    rating=float(d.get("rating", 4.0)),
                ))

        # 3. Demo user for manual testing / README
        demo = db.query(User).filter(User.email == "demo@twiggy.app").first()
        if not demo:
            lat, lng = CITY_COORDS["Bengaluru"]
            db.add(User(
                email="demo@twiggy.app",
                password_hash=hash_password("twiggy123"),
                name="Demo User",
                address="MG Road, Bengaluru",
                city="Bengaluru",
                lat=lat,
                lng=lng,
                diet="veg",
                allergens=json.dumps(["peanut"]),
                default_budget=500,
                is_eval_user=False,
            ))

        db.commit()
        print(f"Seeded {db.query(Restaurant).count()} restaurants, "
              f"{db.query(Dish).count()} dishes, "
              f"{db.query(User).count()} users.")
    finally:
        db.close()


if __name__ == "__main__":
    seed()
