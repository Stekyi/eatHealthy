import os
from typing import Optional, Dict, Any, List

from pymongo import MongoClient
from pymongo.collection import Collection
from pymongo.database import Database
from bson import ObjectId


_MONGO_CLIENT: Optional[MongoClient] = None


def get_db() -> Database:
    """Return a MongoDB database handle.

    Uses MONGODB_URI (default: mongodb://localhost:27017) and
    MONGODB_DB (default: pressed_fresh).
    """
    global _MONGO_CLIENT
    if _MONGO_CLIENT is None:
        uri = os.getenv("MONGODB_URI", "mongodb://localhost:27017")
        _MONGO_CLIENT = MongoClient(uri)
    db_name = os.getenv("MONGODB_DB", "pressed_fresh")
    return _MONGO_CLIENT[db_name]


# ---- Collection helpers ----

CUSTOMERS_COLLECTION = "customers"
ORDERS_COLLECTION = "orders"


def _customers_col() -> Collection:
    return get_db()[CUSTOMERS_COLLECTION]


def _orders_col() -> Collection:
    return get_db()[ORDERS_COLLECTION]


# ---- Customer helpers ----


def get_customer_by_phone(phone: str) -> Optional[Dict[str, Any]]:
    doc = _customers_col().find_one({"phone": phone})
    if not doc:
        return None
    doc["id"] = str(doc.get("_id"))
    return doc


def create_or_update_customer(phone: str, data: Dict[str, Any]) -> Dict[str, Any]:
    """Create or update a customer identified by phone number.

    The phone number is used as the logical ID (stored in the document).
    """
    col = _customers_col()
    payload = {**data, "phone": phone}
    col.update_one({"phone": phone}, {"$set": payload}, upsert=True)
    doc = col.find_one({"phone": phone})
    if doc:
        doc["id"] = str(doc.get("_id"))
        return doc
    return payload


# ---- Order helpers ----


def create_order(data: Dict[str, Any]) -> str:
    """Create a new order document and return its ID (as a string)."""
    col = _orders_col()
    res = col.insert_one(data)
    return str(res.inserted_id)


def update_order(order_id: str, data: Dict[str, Any]) -> None:
    col = _orders_col()
    try:
        oid = ObjectId(order_id)
        col.update_one({"_id": oid}, {"$set": data})
    except Exception:
        # Fallback: try matching by custom id field
        col.update_one({"id": order_id}, {"$set": data})


def get_order(order_id: str) -> Optional[Dict[str, Any]]:
    col = _orders_col()
    try:
        oid = ObjectId(order_id)
        doc = col.find_one({"_id": oid})
    except Exception:
        doc = col.find_one({"id": order_id})
    if not doc:
        return None
    doc["id"] = str(doc.get("_id"))
    return doc


def list_orders(status: Optional[str] = None, limit: int = 50) -> List[Dict[str, Any]]:
    col = _orders_col()
    query: Dict[str, Any] = {}
    if status:
        query["status"] = status

    cursor = col.find(query).sort("created_at", -1).limit(limit)
    results: List[Dict[str, Any]] = []
    for d in cursor:
        d["id"] = str(d.get("_id"))
        results.append(d)
    return results
