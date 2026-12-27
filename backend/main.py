import json
import os
import sys
import uuid
from pathlib import Path
from typing import List, Optional

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy.orm import Session

# Allow running from repo root or backend/
BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

load_dotenv()

from auth import (
    create_access_token,
    get_current_user,
    hash_password,
    serialize_user,
    verify_password,
)
from models import Order, User, get_db, init_db
from services import (
    CITY_COORDS,
    add_to_cart_service,
    cancel_order_service,
    get_menu_service,
    place_order_service,
    preview_order_service,
    remove_from_cart_service,
    search_restaurants_service,
    track_order_service,
    view_cart_service,
)

init_db()

app = FastAPI(title="Twiggy Commerce API", version="1.0.0")

origins = os.getenv("ALLOWED_ORIGINS", "*").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in origins],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class SignupRequest(BaseModel):
    email: str
    password: str
    name: str = "User"
    address: str = "MG Road, Bengaluru"
    city: str = "Bengaluru"
    diet: str = "veg"
    allergens: List[str] = []
    default_budget: int = 500


class LoginRequest(BaseModel):
    email: str
    password: str


class EvalTokenRequest(BaseModel):
    diet: str = "veg"
    allergens: List[str] = []
    city: str = "Bengaluru"
    budget: int = 500


class CartAddRequest(BaseModel):
    dish_id: str
    quantity: int = 1


class PlaceOrderRequest(BaseModel):
    confirmation_id: str
    high_value_confirmed: bool = False


@app.get("/api/health")
def health():
    return {"status": "ok", "service": "twiggy"}


@app.post("/api/auth/signup")
def signup(req: SignupRequest, db: Session = Depends(get_db)):
    if db.query(User).filter(User.email == req.email.lower()).first():
        raise HTTPException(status_code=400, detail="Email already registered")
    lat, lng = CITY_COORDS.get(req.city, CITY_COORDS["Bengaluru"])
    user = User(
        email=req.email.lower(),
        password_hash=hash_password(req.password),
        name=req.name,
        address=req.address,
        city=req.city,
        lat=lat,
        lng=lng,
        diet=req.diet.lower(),
        allergens=json.dumps([a.lower() for a in req.allergens]),
        default_budget=req.default_budget,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    token = create_access_token(user.id, user.email)
    return {"token": token, "user": serialize_user(user)}


@app.post("/api/auth/login")
def login(req: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == req.email.lower()).first()
    if not user or not verify_password(req.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    token = create_access_token(user.id, user.email)
    return {"token": token, "user": serialize_user(user)}


@app.post("/api/eval/token")
def eval_token(req: EvalTokenRequest, db: Session = Depends(get_db)):
    """Required competition contract: creates a fresh isolated user and returns bearer token."""
    city = req.city if req.city in CITY_COORDS else "Bengaluru"
    lat, lng = CITY_COORDS[city]
    uid = uuid.uuid4().hex[:10]
    user = User(
        email=f"eval_{uid}@twiggy.local",
        password_hash=hash_password(uuid.uuid4().hex),
        name=f"Eval User {uid[:4]}",
        address=f"Central Area, {city}",
        city=city,
        lat=lat,
        lng=lng,
        diet=req.diet.lower(),
        allergens=json.dumps([a.lower() for a in req.allergens]),
        default_budget=req.budget,
        is_eval_user=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    token = create_access_token(user.id, user.email)
    return {"token": token}


@app.get("/api/profile")
def profile(user: User = Depends(get_current_user)):
    return serialize_user(user)


@app.get("/api/restaurants")
def list_restaurants(
    query: Optional[str] = None,
    cuisine: Optional[str] = None,
    city: Optional[str] = None,
    min_rating: Optional[float] = None,
    max_eta: Optional[int] = None,
    max_price: Optional[int] = None,
    open_only: bool = False,
    limit: int = 10,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return search_restaurants_service(
        db, user, query=query, cuisine=cuisine, city=city,
        min_rating=min_rating, max_eta=max_eta, max_price=max_price,
        open_only=open_only, limit=limit,
    )


@app.get("/api/restaurants/{restaurant_id}/menu")
def get_menu(
    restaurant_id: str,
    max_price: Optional[int] = None,
    min_spice: Optional[int] = None,
    max_spice: Optional[int] = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return get_menu_service(
        db, user, restaurant_id, max_price=max_price,
        min_spice=min_spice, max_spice=max_spice,
    )


@app.get("/api/cart")
def get_cart(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return view_cart_service(db, user)


@app.post("/api/cart")
def add_cart(req: CartAddRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return add_to_cart_service(db, user, req.dish_id, req.quantity)


@app.delete("/api/cart/{dish_id}")
def delete_cart_item(dish_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return remove_from_cart_service(db, user, dish_id)


@app.post("/api/orders/preview")
def preview_order(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return preview_order_service(db, user)


@app.post("/api/orders/place")
def place_order(req: PlaceOrderRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return place_order_service(db, user, req.confirmation_id, req.high_value_confirmed)


@app.get("/api/orders")
def list_orders(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    orders = db.query(Order).filter(Order.user_id == user.id).order_by(Order.created_at.desc()).all()
    return [track_order_service(db, user, o.id) for o in orders]


@app.get("/api/orders/{order_id}")
def track_order(order_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return track_order_service(db, user, order_id)


@app.post("/api/orders/{order_id}/cancel")
def cancel_order(order_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return cancel_order_service(db, user, order_id)

from mcp_server import mcp_router
app.include_router(mcp_router)

from fastapi.responses import FileResponse, StreamingResponse
from agent import run_agent_stream


class ChatRequest(BaseModel):
    messages: List[dict]


@app.post("/api/chat")
def chat_endpoint(
    req: ChatRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return StreamingResponse(
        run_agent_stream(req.messages, db, user),
        media_type="text/event-stream",
    )


@app.get("/")
def serve_ui():
    return FileResponse(BASE_DIR.parent / "web" / "index.html")

# Auto-seed database on first boot (essential for fresh cloud containers like Render)
def _auto_seed():
    from models import Restaurant, SessionLocal
    from seed import seed
    db = SessionLocal()
    try:
        if db.query(Restaurant).count() == 0:
            seed()
    finally:
        db.close()

_auto_seed()
