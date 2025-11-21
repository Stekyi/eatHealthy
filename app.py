import datetime as dt
from typing import Dict, Any, List

import streamlit as st

from firebase_service import (
    create_or_update_customer,
    get_customer_by_phone,
    create_order,
    update_order,
    list_orders,
    get_db,
)
from email_service import send_email


# --- Basic configuration ---

st.set_page_config(
    page_title="Pressed & Fresh - Cold Press Juices",
    page_icon="",
    layout="centered",
)


# --- Constants / simple pricing model ---

BASE_OPTIONS = ["Cucumber", "Pineapple", "Orange", "Coconut"]
ADDITION_OPTIONS = [
    "Apple",
    "Ginger",
    "Beetroot",
    "Carrot",
    "Spinach",
    "Kale",
    "Lemon",
    "Celery",
]

BASE_PRICE = 4.0  # base juice price
ADDITION_PRICE = 0.75  # per addition

MANAGER_EMAIL = "manager@example.com"  # override via env + .env in production if you like


# --- Session state helpers ---


def init_session_state() -> None:
    if "messages" not in st.session_state:
        st.session_state.messages: List[Dict[str, Any]] = [
            {
                "role": "assistant",
                "content": (
                    "Hi, I'm your cold-press concierge. \n\n"
                    "You can order a *Cold Press Juice* or subscribe to our *Low Carb Meal Plan* for the week.\n"
                    "What would you like to do today? (type 'juice' or 'meal plan')"
                ),
            }
        ]
    if "conversation_state" not in st.session_state:
        st.session_state.conversation_state = "choose_flow"  # other states below
    if "basket" not in st.session_state:
        st.session_state.basket: List[Dict[str, Any]] = []
    if "current_item" not in st.session_state:
        st.session_state.current_item: Dict[str, Any] = {}
    if "current_order_type" not in st.session_state:
        st.session_state.current_order_type = None  # "juice" or "meal_plan"
    if "customer" not in st.session_state:
        st.session_state.customer: Dict[str, Any] = {}
    if "active_order_id" not in st.session_state:
        st.session_state.active_order_id = None


# --- Chat helpers ---


def add_message(role: str, content: str) -> None:
    st.session_state.messages.append({"role": role, "content": content})


def render_chat_history() -> None:
    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])


# --- Pricing / invoice helpers ---


def calculate_item_price(item: Dict[str, Any]) -> float:
    base = BASE_PRICE
    additions_count = len(item.get("additions", []))
    return base + additions_count * ADDITION_PRICE


def build_proforma_text(order_data: Dict[str, Any]) -> str:
    lines = ["Pressed & Fresh - Pro Forma Invoice", ""]
    customer = order_data.get("customer", {})
    if customer:
        lines.append(f"Customer: {customer.get('name', 'N/A')} ({customer.get('phone')})")
        if customer.get("address"):
            lines.append(f"Address: {customer['address']}")
        lines.append("")

    lines.append(f"Order type: {order_data.get('order_type', 'N/A').title()}")
    lines.append(f"Created at: {order_data.get('created_at')}")
    lines.append("")

    total = 0.0
    if order_data.get("order_type") == "juice":
        lines.append("Items:")
        for idx, item in enumerate(order_data.get("items", []), start=1):
            price = calculate_item_price(item) * item.get("quantity", 1)
            total += price
            additions = ", ".join(item.get("additions", [])) or "(none)"
            lines.append(
                f"  {idx}. {item['quantity']} x {item['base']} juice + [{additions}]  -  ${price:0.2f}"
            )
    elif order_data.get("order_type") == "meal_plan":
        plan = order_data.get("meal_plan", {})
        weeks = plan.get("weeks", 1)
        price_per_week = plan.get("price_per_week", 25.0)
        total = weeks * price_per_week
        lines.append("Low Carb Meal Plan subscription:")
        lines.append(f"  Weeks: {weeks}")
        lines.append(f"  Price per week: ${price_per_week:0.2f}")
        lines.append(f"  Subtotal: ${total:0.2f}")

    lines.append("")
    lines.append(f"TOTAL (estimate): ${total:0.2f}")
    lines.append("")
    lines.append("Please confirm this pro forma invoice so we can book your order.")
    return "\n".join(lines)


# --- Core conversation logic ---


def handle_choose_flow(user_text: str) -> None:
    text = user_text.strip().lower()
    if "meal" in text:
        st.session_state.current_order_type = "meal_plan"
        st.session_state.conversation_state = "meal_plan_details"
        add_message(
            "assistant",
            "Great! Our *Low Carb Meal Plan* runs weekly. \n"
            "How many weeks would you like to subscribe for? (e.g. 1, 2, 4)",
        )
    elif "juice" in text:
        st.session_state.current_order_type = "juice"
        st.session_state.conversation_state = "juice_ask_base"
        add_message(
            "assistant",
            "Awesome, let's craft your cold press juice.\n\n"
            "First, choose a *base* (required): cucumber, pineapple, orange, or coconut.",
        )
    else:
        add_message(
            "assistant",
            "Please type either 'juice' to order a cold press juice or 'meal plan' to subscribe."
        )


def handle_meal_plan_details(user_text: str) -> None:
    text = user_text.strip()
    try:
        weeks = int(text)
        if weeks <= 0:
            raise ValueError
    except ValueError:
        add_message("assistant", "Please enter a valid number of weeks (e.g. 1, 2, 4).")
        return

    st.session_state.basket.clear()
    st.session_state.current_item.clear()
    st.session_state.current_item["weeks"] = weeks
    st.session_state.conversation_state = "ask_phone"

    add_message(
        "assistant",
        "Perfect. Now, let's confirm your identity.\n"
        "Please type your *telephone number* (this will be your customer ID).",
    )


def parse_base(text: str) -> str | None:
    text_l = text.lower()
    for base in BASE_OPTIONS:
        if base.lower() in text_l:
            return base
    return None


def handle_juice_base(user_text: str) -> None:
    base = parse_base(user_text)
    if not base:
        add_message(
            "assistant",
            "I didn't catch that base. Please choose one of: cucumber, pineapple, orange, or coconut.",
        )
        return

    st.session_state.current_item = {"base": base, "additions": [], "quantity": 1}
    st.session_state.conversation_state = "juice_ask_additions"
    add_message(
        "assistant",
        "Nice choice! Now add 2 or 3 fruits/veggies.\n"
        "Examples: apple, ginger, beetroot, carrot, spinach, kale, lemon, celery.\n"
        "Type them separated by commas (e.g. 'apple, ginger, lemon').",
    )


def parse_additions(text: str) -> List[str]:
    items = [p.strip().title() for p in text.split(",") if p.strip()]
    # map to known options where possible
    normalized: List[str] = []
    for item in items:
        for opt in ADDITION_OPTIONS:
            if item.lower() == opt.lower():
                normalized.append(opt)
                break
        else:
            normalized.append(item)
    return normalized


def handle_juice_additions(user_text: str) -> None:
    additions = parse_additions(user_text)
    if len(additions) < 2 or len(additions) > 3:
        add_message(
            "assistant",
            "Please choose *2 or 3* different fruits/vegetables as additions, separated by commas.",
        )
        return
    st.session_state.current_item["additions"] = additions
    st.session_state.conversation_state = "juice_ask_quantity"
    add_message("assistant", "Great combo! How many bottles of this juice would you like? (e.g. 1, 3, 6)")


def handle_juice_quantity(user_text: str) -> None:
    try:
        qty = int(user_text.strip())
        if qty <= 0:
            raise ValueError
    except ValueError:
        add_message("assistant", "Please enter a valid positive number for quantity.")
        return

    st.session_state.current_item["quantity"] = qty
    st.session_state.basket.append(st.session_state.current_item.copy())
    st.session_state.current_item.clear()

    st.session_state.conversation_state = "juice_add_more_or_checkout"
    add_message(
        "assistant",
        "Got it! I've added that to your basket.\n"
        "Would you like to *add another juice* (type 'add') or *proceed to checkout* (type 'checkout')?",
    )


def handle_juice_add_more_or_checkout(user_text: str) -> None:
    text = user_text.strip().lower()
    if text.startswith("add"):
        st.session_state.conversation_state = "juice_ask_base"
        add_message(
            "assistant",
            "Let's build another juice. Pick your base again: cucumber, pineapple, orange, or coconut.",
        )
    elif text.startswith("checkout"):
        st.session_state.conversation_state = "ask_phone"
        add_message(
            "assistant",
            "Great, let's confirm your identity before we book the order.\n"
            "Please type your *telephone number* (this will be your customer ID).",
        )
    else:
        add_message(
            "assistant",
            "Please type 'add' to add another juice or 'checkout' to continue.",
        )


def handle_phone(user_text: str) -> None:
    phone = "".join(ch for ch in user_text if ch.isdigit() or ch in ["+", "-"])  # basic cleanup
    if len(phone) < 5:
        add_message("assistant", "That doesn't look like a valid phone number. Please re-enter your telephone number.")
        return

    st.session_state.customer["phone"] = phone
    customer = get_customer_by_phone(phone)
    if customer:
        st.session_state.customer.update(customer)
        st.session_state.conversation_state = "confirm_or_build_invoice"
        add_message(
            "assistant",
            f"Welcome back, {customer.get('name', 'friend')}! I'll now prepare a pro forma invoice for you.\n"
            "Type 'confirm' to see it.",
        )
    else:
        st.session_state.conversation_state = "collect_customer_details"
        add_message(
            "assistant",
            "I don't have you in our records yet.\n"
            "Please type your *full name*.",
        )


def handle_collect_customer_details(user_text: str) -> None:
    customer = st.session_state.customer
    if "name" not in customer or not customer.get("name"):
        customer["name"] = user_text.strip()
        add_message("assistant", "Thanks! What's your *gender*? (e.g. male, female, non-binary)")
        return

    if "gender" not in customer or not customer.get("gender"):
        customer["gender"] = user_text.strip()
        add_message(
            "assistant",
            "Got it. Please share your *GPS location or delivery address*.",
        )
        return

    if "address" not in customer or not customer.get("address"):
        customer["address"] = user_text.strip()
        st.session_state.conversation_state = "confirm_or_build_invoice"
        add_message(
            "assistant",
            "Perfect, your customer record is ready. Type 'confirm' so I can generate your pro forma invoice.",
        )


def build_order_payload() -> Dict[str, Any]:
    now = dt.datetime.utcnow().isoformat()
    customer = st.session_state.customer.copy()

    if st.session_state.current_order_type == "juice":
        order = {
            "order_type": "juice",
            "items": st.session_state.basket.copy(),
            "status": "proforma_pending_confirmation",
            "created_at": now,
            "customer_phone": customer.get("phone"),
            "customer": customer,
        }
    else:  # meal_plan
        weeks = st.session_state.current_item.get("weeks") or st.session_state.current_item.get("weeks", 1)
        order = {
            "order_type": "meal_plan",
            "meal_plan": {
                "weeks": weeks,
                "price_per_week": 25.0,
            },
            "status": "proforma_pending_confirmation",
            "created_at": now,
            "customer_phone": customer.get("phone"),
            "customer": customer,
        }

    return order


def handle_confirm_or_build_invoice(user_text: str) -> None:
    text = user_text.strip().lower()
    if "confirm" not in text:
        add_message("assistant", "Type 'confirm' when you're ready to see your pro forma invoice.")
        return

    # Ensure customer is persisted
    customer = create_or_update_customer(st.session_state.customer["phone"], st.session_state.customer)
    st.session_state.customer = customer

    order_data = build_order_payload()
    proforma_text = build_proforma_text(order_data)

    # Save order in DB with status "proforma_sent"
    order_data["status"] = "proforma_sent"
    order_id = create_order(order_data)
    st.session_state.active_order_id = order_id

    # Notify manager by email
    try:
        send_email(
            to_email=MANAGER_EMAIL,
            subject=f"New order pending confirmation - {order_id}",
            body=proforma_text,
        )
    except Exception as e:  # noqa: BLE001
        print("Failed to send manager email:", e)

    st.session_state.conversation_state = "final_customer_confirmation"
    add_message(
        "assistant",
        proforma_text + "\n\nIf everything looks good, please type 'book' to confirm this order.",
    )


def handle_final_customer_confirmation(user_text: str) -> None:
    text = user_text.strip().lower()
    if "book" not in text:
        add_message("assistant", "If you are happy with the pro forma invoice, please type 'book' to confirm.")
        return

    order_id = st.session_state.active_order_id
    if not order_id:
        add_message("assistant", "I couldn't find your active order. Please start again.")
        st.session_state.conversation_state = "choose_flow"
        return

    update_order(order_id, {"status": "booked"})

    add_message(
        "assistant",
        "Your order is now *booked*! \n"
        "Our team will review it. You will receive a payment request soon.\n\n"
        "After payment, our manager will mark it as paid and you'll receive a final invoice with delivery details.",
    )
    st.session_state.conversation_state = "done"


def route_user_input(user_text: str) -> None:
    state = st.session_state.conversation_state

    if state == "choose_flow":
        handle_choose_flow(user_text)
    elif state == "meal_plan_details":
        handle_meal_plan_details(user_text)
    elif state == "juice_ask_base":
        handle_juice_base(user_text)
    elif state == "juice_ask_additions":
        handle_juice_additions(user_text)
    elif state == "juice_ask_quantity":
        handle_juice_quantity(user_text)
    elif state == "juice_add_more_or_checkout":
        handle_juice_add_more_or_checkout(user_text)
    elif state == "ask_phone":
        handle_phone(user_text)
    elif state == "collect_customer_details":
        handle_collect_customer_details(user_text)
    elif state == "confirm_or_build_invoice":
        handle_confirm_or_build_invoice(user_text)
    elif state == "final_customer_confirmation":
        handle_final_customer_confirmation(user_text)
    elif state == "done":
        add_message("assistant", "If you want to start a new order, please refresh the page.")
    else:
        add_message("assistant", "I'm a bit confused. Let's start over. Please type 'juice' or 'meal plan'.")
        st.session_state.conversation_state = "choose_flow"


# --- Manager console ---


def render_manager_console() -> None:
    st.header("Manager Console")

    status_filter = st.selectbox(
        "Filter orders by status",
        ["booked", "proforma_sent", "paid", "all"],
        index=1,
    )

    if status_filter == "all":
        orders = list_orders()
    else:
        orders = list_orders(status=status_filter)

    st.subheader(f"Orders ({len(orders)})")

    for order in orders:
        with st.expander(f"Order {order['id']} - {order.get('order_type')} - {order.get('status')}"):
            st.json(order)

            if order.get("status") != "booked":
                continue

            st.markdown("### Mark as paid")
            delivery_date = st.date_input(
                "Delivery date", value=dt.date.today(), key=f"delivery_{order['id']}",
            )
            rider = st.text_input(
                "Assigned rider", key=f"rider_{order['id']}",
            )
            customer_email = st.text_input(
                "Customer email (optional, if you want to email invoice)",
                key=f"email_{order['id']}",
            )

            if st.button("Mark as paid & notify customer", key=f"pay_{order['id']}"):
                update_order(
                    order["id"],
                    {
                        "status": "paid",
                        "delivery_date": delivery_date.isoformat(),
                        "rider": rider,
                    },
                )

                invoice_text = build_proforma_text(order)
                invoice_text += (
                    f"\n\nStatus: PAID\nDelivery date: {delivery_date.isoformat()}\nRider: {rider or 'TBD'}"
                )

                if customer_email:
                    try:
                        send_email(
                            to_email=customer_email,
                            subject=f"Your Pressed & Fresh invoice - {order['id']}",
                            body=invoice_text,
                        )
                    except Exception as e:  # noqa: BLE001
                        st.error(f"Failed to send email: {e}")

                st.success("Order marked as paid. Customer notified (if email provided).")


# --- Main app entrypoint ---


def main() -> None:
    with st.sidebar:
        st.markdown("### Database status")
        try:
            db = get_db()
            db.command("ping")
            st.success(f"MongoDB: connected ({db.name})")
        except Exception as e:  # noqa: BLE001
            st.error("MongoDB: not connected")
            st.caption(str(e))
        st.markdown("---")
        mode = st.radio("Mode", ["Customer chat", "Manager console"])

    if mode == "Manager console":
        render_manager_console()
        return

    # Customer chat mode
    st.title("Pressed & Fresh")
    st.caption("Cold press juices & low carb meal plans, ordered via chat.")

    init_session_state()
    render_chat_history()

    if prompt := st.chat_input("Type your message here..."):
        add_message("user", prompt)
        route_user_input(prompt)

        # Re-render messages after handling
        st.rerun()


if __name__ == "__main__":
    main()
