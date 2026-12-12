"""generate_data.py: Grow orders.csv to 1,000 rows and tickets.csv to ~80 rows, preserving sample rows."""

import csv
import random
from datetime import datetime, timedelta
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

SAMPLE_ORDERS = [
    ["DB10231", "9876500011", "Asha R", "2026-11-20T10:12:00", "shipped", "Delhivery", "DL883201", "560034", "Cold Brew 6-pack x1", "540"],
    ["DB10232", "9876500022", "Rohit K", "2026-11-21T14:40:00", "delivered", "BlueDart", "BD772110", "400050", "Beans 250g x2", "798"],
    ["DB10233", "9876500011", "Asha R", "2026-11-25T09:05:00", "packed", "", "", "560034", "Instant Coffee x3", "747"],
    ["DB10234", "9876500033", "Meera S", "2026-11-18T18:22:00", "returned", "Delhivery", "DL883355", "110017", "Cold Brew 6-pack x1", "540"],
]

SAMPLE_TICKETS = [
    ["T501", "9876500011", "2026-11-26T11:00:00", "whatsapp", "where is my order??", "open"],
    ["T502", "9876500033", "2026-11-26T12:30:00", "email", "I never got my coffee, refund please", "open"],
]

FIRST_NAMES = [
    "Aarav", "Vivaan", "Aditya", "Vihaan", "Arjun", "Sai", "Reyansh", "Ayaan",
    "Ananya", "Diya", "Isha", "Kavya", "Meera", "Neha", "Pooja", "Priya",
    "Riya", "Sanya", "Tanvi", "Zoya", "Karan", "Nikhil", "Rohan", "Siddharth",
]
LAST_INITIALS = list("ABCDEFGHIJKLMNOPQRSTUVWXYZ")
PINCODES = ["560034", "400050", "110017", "500081", "600001", "411001", "700016", "380015"]
CATALOG = [
    ("Cold Brew 6-pack x1", 540),
    ("Cold Brew 6-pack x2", 1080),
    ("Hazelnut Cold Brew 6-pack x1", 590),
    ("Beans 250g x1", 399),
    ("Beans 250g x2", 798),
    ("Instant Coffee x1", 249),
    ("Instant Coffee x3", 747),
]
STATUSES = ["packed", "shipped", "delivered", "returned"]
STATUS_WEIGHTS = [0.15, 0.25, 0.50, 0.10]
COURIERS = [("Delhivery", "DL"), ("BlueDart", "BD")]
CHANNELS = ["whatsapp", "email", "instagram"]
MESSAGES = [
    "Where is my order? It has been days!",
    "Tracking link is not updating, please help.",
    "Order still not delivered, can you check?",
    "I got an SMS saying shipped but no delivery yet.",
    "Please share my AWB number.",
    "Want to know when my coffee will arrive.",
]


def main(seed=42, total_orders=1000, extra_tickets=78):
    rng = random.Random(seed)
    ref_now = datetime(2026, 12, 12, 18, 0, 0)

    # Create a pool of ~450 customers so many have repeat orders
    customers = []
    for i in range(450):
        phone = f"98765{10000 + i:05d}"
        name = f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_INITIALS)}"
        pin = rng.choice(PINCODES)
        customers.append((phone, name, pin))

    orders = list(SAMPLE_ORDERS)
    for idx in range(total_orders - len(SAMPLE_ORDERS)):
        order_id = f"DB{10235 + idx}"
        phone, name, pin = rng.choice(customers)
        days_ago = rng.randint(0, 28)
        hours_ago = rng.randint(0, 23)
        created_at = (ref_now - timedelta(days=days_ago, hours=hours_ago)).strftime("%Y-%m-%dT%H:%M:%S")
        status = rng.choices(STATUSES, weights=STATUS_WEIGHTS, k=1)[0]
        if status == "packed":
            courier, awb = "", ""
        else:
            courier_name, prefix = rng.choice(COURIERS)
            courier = courier_name
            awb = f"{prefix}{880000 + idx}"
        items, total = rng.choice(CATALOG)
        orders.append([order_id, phone, name, created_at, status, courier, awb, pin, items, str(total)])

    orders_path = BASE_DIR / "orders.csv"
    with open(orders_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["order_id", "customer_phone", "customer_name", "created_at", "status", "courier", "awb", "pincode", "items", "total"])
        writer.writerows(orders)

    # Generate tickets, ensuring some customers (including Asha R 9876500011) have >1 open ticket
    tickets = list(SAMPLE_TICKETS)
    multi_ticket_phones = ["9876500011"] + [customers[i][0] for i in range(8)]
    for idx in range(extra_tickets):
        ticket_id = f"T{503 + idx}"
        if idx < 14:
            phone = rng.choice(multi_ticket_phones)
            t_status = "open"
        else:
            phone = rng.choice(customers)[0]
            t_status = "open" if rng.random() < 0.7 else "resolved"
        created_at = (ref_now - timedelta(days=rng.randint(0, 10), hours=rng.randint(0, 23))).strftime("%Y-%m-%dT%H:%M:%S")
        tickets.append([ticket_id, phone, created_at, rng.choice(CHANNELS), rng.choice(MESSAGES), t_status])

    tickets_path = BASE_DIR / "tickets.csv"
    with open(tickets_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["ticket_id", "customer_phone", "created_at", "channel", "message", "status"])
        writer.writerows(tickets)

    print(f"Generated {len(orders)} orders -> {orders_path}")
    print(f"Generated {len(tickets)} tickets -> {tickets_path}")


if __name__ == "__main__":
    main()
