import os
from datetime import datetime, timezone
from sqlalchemy import (
    Boolean, Column, DateTime, Float, ForeignKey, Integer, String, Text, create_engine
)
from sqlalchemy.orm import declarative_base, relationship, sessionmaker

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./twiggy.db")

connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def utcnow():
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    password_hash = Column(String, nullable=False)
    name = Column(String, default="User")
    address = Column(String, default="MG Road, Bengaluru")
    city = Column(String, default="Bengaluru")
    lat = Column(Float, default=12.9716)
    lng = Column(Float, default=77.5946)
    diet = Column(String, default="veg")          # veg | jain | eggetarian | nonveg
    allergens = Column(Text, default="[]")        # JSON list of allergen strings
    default_budget = Column(Integer, default=500)
    is_eval_user = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class Restaurant(Base):
    __tablename__ = "restaurants"
    id = Column(String, primary_key=True)         # Keeps exact R001..R120
    name = Column(String, nullable=False, index=True)
    city = Column(String, nullable=False, index=True)
    cuisine = Column(String, nullable=False, index=True)
    description = Column(Text, default="")
    lat = Column(Float, nullable=False)
    lng = Column(Float, nullable=False)
    rating = Column(Float, default=4.0)
    open_hours = Column(String, default="10:00-23:00")
    is_open = Column(Boolean, default=True)
    price_band = Column(Integer, default=2)

    dishes = relationship("Dish", back_populates="restaurant")


class Dish(Base):
    __tablename__ = "dishes"
    id = Column(String, primary_key=True)         # Keeps exact D0001..D3000
    restaurant_id = Column(String, ForeignKey("restaurants.id"), index=True, nullable=False)
    name = Column(String, nullable=False)
    veg_type = Column(String, nullable=False)     # veg | egg | nonveg
    jain_friendly = Column(Boolean, default=False)
    spice_level = Column(Integer, default=1)      # 0..5 in actual dataset
    allergens = Column(Text, default="[]")        # JSON list
    price = Column(Integer, nullable=False)
    prep_minutes = Column(Integer, default=20)
    rating = Column(Float, default=4.0)

    restaurant = relationship("Restaurant", back_populates="dishes")


class CartItem(Base):
    __tablename__ = "cart_items"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    dish_id = Column(String, ForeignKey("dishes.id"), nullable=False)
    quantity = Column(Integer, default=1, nullable=False)
    added_at = Column(DateTime(timezone=True), default=utcnow)

    dish = relationship("Dish")


class OrderConfirmation(Base):
    __tablename__ = "order_confirmations"
    confirmation_id = Column(String, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    total_amount = Column(Integer, nullable=False)
    snapshot_json = Column(Text, nullable=False)  # Cart snapshot at preview time
    requires_high_value_confirm = Column(Boolean, default=False)
    used = Column(Boolean, default=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class Order(Base):
    __tablename__ = "orders"
    id = Column(String, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    restaurant_id = Column(String, ForeignKey("restaurants.id"), nullable=False)
    status = Column(String, default="PLACED")     # PLACED -> ACCEPTED -> PREPARING -> OUT_FOR_DELIVERY -> DELIVERED | CANCELLED
    total_amount = Column(Integer, nullable=False)
    delivery_address = Column(String, nullable=False)
    eta_minutes = Column(Integer, default=30)
    confirmation_id = Column(String, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow)

    items = relationship("OrderItem", back_populates="order")


class OrderItem(Base):
    __tablename__ = "order_items"
    id = Column(Integer, primary_key=True, index=True)
    order_id = Column(String, ForeignKey("orders.id"), index=True, nullable=False)
    dish_id = Column(String, ForeignKey("dishes.id"), nullable=False)
    dish_name = Column(String, nullable=False)
    price = Column(Integer, nullable=False)
    quantity = Column(Integer, nullable=False)

    order = relationship("Order", back_populates="items")


def init_db():
    Base.metadata.create_all(bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
