"""Reproducible generator for Rowhouse's bundled synthetic retail sales dataset.

Generates samples/retail_sales.csv with a fixed random seed (42), consistent
financial formulas, realistic seasonality across 18 months, a small number of
missing values, duplicate rows, negative-profit orders, and numeric outliers.
"""

from __future__ import annotations

import csv
import random
from datetime import date, timedelta
from pathlib import Path

SEED = 42
BASE_ROW_COUNT = 3200
DUPLICATE_COUNT = 28

REGIONS: dict[str, list[str]] = {
    "West": ["Mumbai", "Pune", "Ahmedabad", "Surat"],
    "North": ["Delhi", "Jaipur", "Chandigarh", "Lucknow"],
    "South": ["Bengaluru", "Hyderabad", "Chennai", "Kochi"],
    "East": ["Kolkata", "Bhubaneswar", "Guwahati", "Patna"],
}

CATALOG: list[tuple[str, str, str, float, float]] = [
    # (category, subcategory, product, base_price, base_margin)
    ("Technology", "Accessories", "USB-C Multiport Hub", 48.0, 0.34),
    ("Technology", "Accessories", "Wireless Ergonomic Mouse", 36.0, 0.32),
    ("Technology", "Peripherals", "Mechanical Keyboard TKL", 112.0, 0.28),
    ("Technology", "Displays", "27-inch IPS Monitor", 315.0, 0.21),
    ("Technology", "Audio", "Noise-Canceling Headset", 145.0, 0.26),
    ("Furniture", "Seating", "Mesh Task Chair", 260.0, 0.22),
    ("Furniture", "Desks", "Standing Desk Frame", 440.0, 0.19),
    ("Furniture", "Storage", "Steel Filing Cabinet", 175.0, 0.24),
    ("Furniture", "Lighting", "LED Architect Desk Lamp", 64.0, 0.35),
    ("Office Supplies", "Paper", "Recycled Copy Paper Case", 42.0, 0.30),
    ("Office Supplies", "Writing", "Fine-Tip Gel Pen Pack", 18.0, 0.44),
    ("Office Supplies", "Organization", "Modular Desk Organizer", 29.0, 0.39),
    ("Office Supplies", "Binders", "Heavy-Duty Archive Binders", 24.0, 0.41),
    ("Home Living", "Kitchen", "Thermal Travel Carafe", 38.0, 0.33),
    ("Home Living", "Decor", "Minimalist Wall Clock", 54.0, 0.36),
    ("Home Living", "Utility", "Smart Power Strip", 34.0, 0.29),
]

PAYMENT_METHODS = ["Credit Card", "UPI", "Bank Transfer", "Debit Card", "Net Banking"]
PAYMENT_WEIGHTS = [0.34, 0.28, 0.16, 0.14, 0.08]

SEGMENTS = ["Consumer", "Small Business", "Enterprise"]
SEGMENT_WEIGHTS = [0.54, 0.30, 0.16]

REGION_WEIGHTS = [0.31, 0.24, 0.29, 0.16]

DISCOUNT_CHOICES = [0.0, 0.0, 0.0, 0.05, 0.10, 0.15, 0.20, 0.30, 0.40]


def generate_rows() -> list[dict[str, object]]:
    rng = random.Random(SEED)
    start_date = date(2025, 1, 1)
    end_date = date(2026, 6, 30)
    span_days = (end_date - start_date).days

    region_names = list(REGIONS.keys())
    rows: list[dict[str, object]] = []

    for i in range(1, BASE_ROW_COUNT + 1):
        # Introduce mild seasonality favoring Q4 (Oct–Dec) and March
        while True:
            day_offset = rng.randint(0, span_days)
            order_dt = start_date + timedelta(days=day_offset)
            season_weight = 1.0
            if order_dt.month in (10, 11, 12):
                season_weight = 1.45
            elif order_dt.month in (3, 6):
                season_weight = 1.15
            elif order_dt.month in (1, 2):
                season_weight = 0.8
            if rng.random() < season_weight / 1.45:
                break

        region = rng.choices(region_names, weights=REGION_WEIGHTS, k=1)[0]
        city = rng.choice(REGIONS[region])
        segment = rng.choices(SEGMENTS, weights=SEGMENT_WEIGHTS, k=1)[0]
        payment = rng.choices(PAYMENT_METHODS, weights=PAYMENT_WEIGHTS, k=1)[0]
        category, subcategory, product, base_price, base_margin = rng.choice(CATALOG)

        # Enterprise orders tend to have larger quantities
        if segment == "Enterprise":
            quantity = rng.choices([2, 4, 6, 8, 12, 16], weights=[0.18, 0.24, 0.24, 0.18, 0.10, 0.06], k=1)[0]
        elif segment == "Small Business":
            quantity = rng.choices([1, 2, 3, 4, 5, 8], weights=[0.22, 0.28, 0.22, 0.14, 0.10, 0.04], k=1)[0]
        else:
            quantity = rng.choices([1, 2, 3, 4], weights=[0.52, 0.30, 0.12, 0.06], k=1)[0]

        unit_price = round(base_price * rng.uniform(0.93, 1.09), 2)
        discount = rng.choice(DISCOUNT_CHOICES)

        # Occasional high-value bulk outliers
        if i in (185, 642, 1290, 2104, 2755):
            quantity = rng.randint(28, 45)
            discount = rng.choice([0.05, 0.10])

        revenue = round(quantity * unit_price * (1.0 - discount), 2)

        # Profit reflects product margin minus discount pressure + small cost noise
        effective_margin = base_margin - (discount * 0.72) + rng.uniform(-0.04, 0.05)
        # Ensure heavy discounts reliably create realistic negative-profit orders
        if discount >= 0.35:
            effective_margin = min(effective_margin, rng.uniform(-0.18, -0.02))
        profit = round(revenue * effective_margin, 2)

        rows.append(
            {
                "order_id": f"RH-{order_dt.year}-{i:05d}",
                "order_date": order_dt.isoformat(),
                "region": region,
                "city": city,
                "category": category,
                "subcategory": subcategory,
                "product": product,
                "quantity": quantity,
                "unit_price": unit_price,
                "revenue": revenue,
                "discount": discount,
                "profit": profit,
                "payment_method": payment,
                "customer_segment": segment,
            }
        )

    # Inject a small, realistic set of missing values (never break order_id/order_date)
    for idx in rng.sample(range(len(rows)), 46):
        col = rng.choice(["city", "payment_method", "customer_segment", "discount"])
        rows[idx][col] = ""

    # Inject deterministic duplicate rows to support cleaning demos
    duplicate_indices = rng.sample(range(len(rows)), DUPLICATE_COUNT)
    for idx in duplicate_indices:
        rows.append(dict(rows[idx]))

    # Sort mostly by date while keeping duplicates near the end/scattered reproducibly
    rows.sort(key=lambda r: (str(r["order_date"]), str(r["order_id"])))
    return rows


def main() -> None:
    repo_root = Path(__file__).resolve().parents[1]
    output_path = repo_root / "samples" / "retail_sales.csv"
    output_path.parent.mkdir(parents=True, exist_ok=True)

    rows = generate_rows()
    fieldnames = [
        "order_id",
        "order_date",
        "region",
        "city",
        "category",
        "subcategory",
        "product",
        "quantity",
        "unit_price",
        "revenue",
        "discount",
        "profit",
        "payment_method",
        "customer_segment",
    ]
    with output_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"Generated {len(rows)} rows at {output_path} (seed={SEED}, duplicates={DUPLICATE_COUNT})")


if __name__ == "__main__":
    main()
