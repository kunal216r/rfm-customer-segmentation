"""
Generate a realistic synthetic retail transaction dataset for RFM analysis.

The simulator gives every customer a latent buying behaviour (archetype), then
draws their last purchase date, order count and order history around it. This
produces a natural spread of recency / frequency / monetary values and all 11
RFM segments, without using any personal data.

Usage:
    python src/generate_data.py [--customers 4000] [--seed 42]
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"

SNAPSHOT_DATE = pd.Timestamp("2026-12-01")
HISTORY_START = pd.Timestamp("2023-01-01")

CATEGORY_PRODUCTS: dict[str, list[tuple[str, float]]] = {
    "Electronics": [
        ("Aurora Wireless Earbuds", 129), ("Pulse Smart Watch", 229),
        ("Boom Bluetooth Speaker", 89), ("ClearView 4K Webcam", 119),
        ("Tactile Mechanical Keyboard", 149), ("QuietPro Headphones", 279),
        ("Vault Portable SSD 1TB", 139), ("Glow Smart Bulb Pack", 49),
        ("Slate Tablet 10\"", 329), ("Volt Power Bank", 59),
    ],
    "Home": [
        ("Ember Ceramic Cookware Set", 149), ("Cloud Linen Bedding Set", 119),
        ("PureAir Purifier", 219), ("Daily Coffee Grinder", 79),
        ("Arc Floor Lamp", 89), ("Nest Storage Baskets", 39),
        ("Hearth Throw Blanket", 59), ("Sweep Robot Vacuum", 349),
        ("Fresh Glass Food Containers", 45), ("Cedar Scented Candle", 29),
    ],
    "Fashion": [
        ("Merino Wool Sweater", 89), ("Slim Fit Jeans", 69),
        ("Everyday Canvas Sneakers", 59), ("Classic Leather Belt", 45),
        ("Storm Rain Jacket", 129), ("Essential Cotton T-Shirt", 25),
        ("Breeze Linen Shirt", 55), ("Trail Running Shorts", 39),
        ("Highland Wool Scarf", 35), ("Metro Crossbody Bag", 79),
    ],
    "Beauty": [
        ("Glow Vitamin C Serum", 39), ("Dew Hydrating Moisturizer", 29),
        ("Clay Detox Mask", 19), ("Gentle Facial Cleanser", 22),
        ("Shield Sunscreen SPF50", 24), ("Soft Lip Balm Set", 14),
        ("Silk Hair Oil", 26), ("Bloom Perfume 30ml", 69),
        ("Velvet Body Lotion", 18), ("Studio Makeup Brush Set", 35),
    ],
    "Sports": [
        ("Balance Yoga Mat", 45), ("Forge Adjustable Dumbbells", 199),
        ("Flex Resistance Bands", 25), ("Stride Running Shoes", 119),
        ("Aero Cycling Helmet", 79), ("Hydro Water Bottle", 29),
        ("Recovery Foam Roller", 35), ("Ace Tennis Racket", 89),
        ("Summit Hiking Backpack", 109), ("Pulse Fitness Tracker", 79),
    ],
    "Grocery": [
        ("Morning Organic Coffee Beans", 18), ("Zen Green Tea Pack", 12),
        ("Grove Olive Oil 500ml", 16), ("Cocoa Dark Chocolate Box", 14),
        ("Harvest Granola", 9), ("Wildflower Honey", 11),
        ("Crunch Almonds 500g", 13), ("Nonna Pasta Variety Pack", 10),
        ("Fizz Sparkling Water 12pk", 8), ("Fuel Protein Bars 12pk", 22),
    ],
    "Toys": [
        ("BrickWorks Building Set", 49), ("Skyline Puzzle 1000pc", 25),
        ("Turbo Remote Car", 59), ("Quest Board Game", 39),
        ("Cuddle Plush Bear", 22), ("Little Artist Supply Kit", 29),
        ("RoboLab STEM Kit", 79), ("Maple Dollhouse", 89),
        ("Squish Play Dough Set", 18), ("Pocket Drone Mini", 69),
    ],
}

CATEGORY_WEIGHTS = {
    "champion":     [0.26, 0.20, 0.14, 0.08, 0.16, 0.03, 0.13],
    "loyal":        [0.20, 0.20, 0.18, 0.10, 0.13, 0.05, 0.14],
    "potential":    [0.14, 0.18, 0.22, 0.14, 0.10, 0.10, 0.12],
    "new":          [0.16, 0.16, 0.24, 0.14, 0.08, 0.12, 0.10],
    "promising":    [0.15, 0.17, 0.22, 0.13, 0.10, 0.12, 0.11],
    "attention":    [0.12, 0.18, 0.22, 0.14, 0.08, 0.16, 0.10],
    "about_sleep":  [0.10, 0.18, 0.20, 0.18, 0.06, 0.20, 0.08],
    "at_risk":      [0.18, 0.19, 0.15, 0.10, 0.14, 0.14, 0.10],
    "cannot_lose":  [0.28, 0.21, 0.13, 0.08, 0.15, 0.04, 0.11],
    "hibernating":  [0.08, 0.17, 0.18, 0.20, 0.05, 0.24, 0.08],
    "lost":         [0.07, 0.16, 0.18, 0.21, 0.05, 0.25, 0.08],
}

ARCHETYPES = {
    #                    weight  recency(days)   orders   avg gap  discount  email
    "champion":    dict(p=0.07, recency=(1, 22),  orders=(14, 16.0), gap=26, disc=(0.03, 0.14), email=0.86),
    "loyal":       dict(p=0.12, recency=(4, 45),  orders=(8, 10.0),  gap=36, disc=(0.05, 0.18), email=0.78),
    "potential":   dict(p=0.13, recency=(8, 65),  orders=(4, 5.0),   gap=50, disc=(0.06, 0.22), email=0.66),
    "new":         dict(p=0.11, recency=(2, 40),  orders=(1, 1.8),   gap=22, disc=(0.08, 0.24), email=0.72),
    "promising":   dict(p=0.09, recency=(12, 75), orders=(3, 4.0),   gap=55, disc=(0.07, 0.24), email=0.62),
    "attention":   dict(p=0.10, recency=(48, 105), orders=(4, 5.0),  gap=62, disc=(0.08, 0.26), email=0.52),
    "about_sleep": dict(p=0.09, recency=(80, 135), orders=(2, 3.2),  gap=70, disc=(0.10, 0.30), email=0.41),
    "at_risk":     dict(p=0.10, recency=(125, 235), orders=(6, 7.5), gap=46, disc=(0.08, 0.28), email=0.38),
    "cannot_lose": dict(p=0.05, recency=(125, 290), orders=(10, 12.0), gap=38, disc=(0.04, 0.20), email=0.58),
    "hibernating": dict(p=0.08, recency=(160, 320), orders=(2, 2.8), gap=95, disc=(0.12, 0.34), email=0.24),
    "lost":        dict(p=0.06, recency=(300, 720), orders=(3, 4.5),  gap=110, disc=(0.12, 0.38), email=0.16),
}

COUNTRIES = ["United States", "United Kingdom", "Germany", "France", "Canada",
             "Australia", "India", "Singapore", "Netherlands", "Brazil"]
COUNTRY_P = np.array([0.34, 0.11, 0.09, 0.07, 0.08, 0.06, 0.10, 0.05, 0.04, 0.06])

CHANNELS = ["Web", "Mobile App", "Store", "Marketplace"]
CHANNEL_P = np.array([0.40, 0.28, 0.22, 0.10])

ACQUISITION = ["Organic Search", "Paid Social", "Email", "Referral", "Marketplace", "Offline"]
ACQUISITION_P = np.array([0.27, 0.22, 0.15, 0.13, 0.15, 0.08])

AGE_BANDS = ["18-24", "25-34", "35-44", "45-54", "55-64", "65+"]
AGE_P = np.array([0.14, 0.31, 0.24, 0.16, 0.10, 0.05])

FIRST_NAMES = [
    "Ava", "Liam", "Mia", "Noah", "Sofia", "Ethan", "Isla", "Lucas", "Amara", "Oliver",
    "Elena", "Mateo", "Priya", "Jonas", "Chloe", "Aiden", "Nadia", "Felix", "Grace", "Omar",
    "Lena", "Hugo", "Yuki", "Daniel", "Zara", "Marcus", "Ines", "Theo", "Aisha", "Ravi",
    "Clara", "Samuel", "Mei", "Diego", "Freya", "Adam", "Lucia", "Kai", "Nora", "Victor",
    "Sara", "Elias", "Maya", "Tomas", "Ruby", "Arjun", "Alice", "Ben", "Leila", "Marco",
]
LAST_NAMES = [
    "Chen", "Patel", "Novak", "Silva", "Kim", "Muller", "Rossi", "Dubois", "Nielsen", "Kowalski",
    "Okafor", "Tanaka", "Garcia", "Smith", "Johnson", "Brown", "Lopez", "Martin", "Andersson", "Singh",
    "Costa", "Wang", "Ivanov", "Haddad", "Fischer", "Moreau", "Bianchi", "Jensen", "Ali", "Reyes",
    "Park", "Nguyen", "Weber", "Sato", "Mensah", "Larsen", "Cruz", "Hughes", "Diaz", "Bauer",
]

MONTH_FACTOR = np.array([0.86, 0.90, 1.00, 1.00, 1.03, 1.00, 0.92, 0.96, 1.02, 1.06, 1.28, 1.34])


def _customer_names(rng: np.random.Generator, n: int) -> list[str]:
    first = rng.choice(FIRST_NAMES, size=n)
    last = rng.choice(LAST_NAMES, size=n)
    return [f"{f} {l}" for f, l in zip(first, last)]


def _order_dates(
    rng: np.random.Generator, first: pd.Timestamp, last: pd.Timestamp, n_orders: int
) -> list[pd.Timestamp]:
    """Pick n distinct order days between first and last, seasonally weighted."""
    days = pd.date_range(first, last, freq="D")
    if n_orders >= len(days):
        return list(days)
    weight = np.array(
        [MONTH_FACTOR[d.month - 1] * (1.18 if d.weekday() >= 5 else 1.0) for d in days],
        dtype=float,
    )
    weight /= weight.sum()
    idx = rng.choice(len(days), size=n_orders, replace=False, p=weight)
    return sorted(days[i] for i in idx)


def generate(customers: int = 4000, seed: int = 42) -> tuple[pd.DataFrame, pd.DataFrame]:
    rng = np.random.default_rng(seed)

    archetype_names = list(ARCHETYPES)
    archetype_p = np.array([ARCHETYPES[a]["p"] for a in archetype_names])
    archetype_p /= archetype_p.sum()
    archetypes = rng.choice(archetype_names, size=customers, p=archetype_p)

    names = _customer_names(rng, customers)
    countries = rng.choice(COUNTRIES, size=customers, p=COUNTRY_P)
    ages = rng.choice(AGE_BANDS, size=customers, p=AGE_P)
    genders = rng.choice(["Female", "Male", "Other"], size=customers, p=[0.49, 0.49, 0.02])
    acquisition = rng.choice(ACQUISITION, size=customers, p=ACQUISITION_P)

    # Product lookup
    cat_names = list(CATEGORY_PRODUCTS)
    catalog: list[dict] = []
    for cat in cat_names:
        for prod, price in CATEGORY_PRODUCTS[cat]:
            catalog.append(dict(category=cat, product=prod, price=float(price)))
    catalog_df = pd.DataFrame(catalog)
    cat_idx = {c: i for i, c in enumerate(cat_names)}

    customer_rows: list[dict] = []
    order_records: list[dict] = []
    order_seq = 0
    order_line_seq = 0

    signup_dates: list[pd.Timestamp | None] = [None] * customers
    first_purchase_dates: list[pd.Timestamp | None] = [None] * customers
    last_purchase_dates: list[pd.Timestamp | None] = [None] * customers
    order_counts = np.zeros(customers, dtype=int)

    for i in range(customers):
        arch = str(archetypes[i])
        cfg = ARCHETYPES[arch]
        cid = f"CUST-{i + 1:05d}"

        recency_lo, recency_hi = cfg["recency"]
        recency_days = int(rng.integers(recency_lo, recency_hi + 1))
        last = SNAPSHOT_DATE - pd.Timedelta(days=recency_days)

        n_mean, n_sd = cfg["orders"]
        n_orders = int(max(1, round(rng.normal(n_mean, n_sd * 0.45))))

        # How far back does this customer's order history stretch?
        gap = cfg["gap"] * rng.uniform(0.75, 1.3)
        span_days = int(max((n_orders - 1) * gap, n_orders - 1))
        first = last - pd.Timedelta(days=span_days)
        if first < HISTORY_START:
            first = HISTORY_START
            available = (last - first).days + 1
            n_orders = int(min(n_orders, max(1, available)))
        order_counts[i] = n_orders

        order_days = _order_dates(rng, first, last, n_orders)
        first_actual = order_days[0]
        signup = first_actual - pd.Timedelta(days=int(rng.integers(2, 41)))
        signup = max(signup, HISTORY_START)

        signup_dates[i] = signup
        first_purchase_dates[i] = first_actual
        last_purchase_dates[i] = order_days[-1]

        # Stable-ish preferences per customer
        base = np.array(CATEGORY_WEIGHTS[arch], dtype=float)
        cat_pref = rng.dirichlet(base * 9)
        home_channel = str(rng.choice(CHANNELS, p=CHANNEL_P))
        loyalty = bool(rng.random() < (0.72 if arch in ("champion", "loyal", "cannot_lose") else 0.24))
        email_opt_in = bool(rng.random() < cfg["email"])
        discount_lo, discount_hi = cfg["disc"]

        for day in order_days:
            order_seq += 1
            order_id = f"ORD-{order_seq:07d}"
            channel = home_channel if rng.random() < 0.75 else str(rng.choice(CHANNELS, p=CHANNEL_P))
            n_lines = int(rng.choice([1, 2, 3, 4], p=[0.44, 0.31, 0.17, 0.08]))
            for _ in range(n_lines):
                order_line_seq += 1
                c = str(rng.choice(cat_names, p=cat_pref))
                products = catalog_df[catalog_df["category"] == c]
                p = products.iloc[int(rng.integers(0, len(products)))]
                qty = int(rng.choice([1, 2, 3], p=[0.68, 0.22, 0.10]))
                disc = 0.0 if rng.random() < 0.58 else round(float(rng.uniform(discount_lo, discount_hi)), 2)
                revenue = round(qty * float(p["price"]) * (1 - disc), 2)
                order_records.append({
                    "order_id": order_id,
                    "order_line_id": f"{order_id}-{order_line_seq:07d}",
                    "order_date": day,
                    "customer_id": cid,
                    "product_id": f"SKU-{cat_idx[c] + 1:02d}-{int(products.index[0]) % 10 + 1:02d}",
                    "product_name": p["product"],
                    "category": c,
                    "channel": channel,
                    "quantity": qty,
                    "unit_price": float(p["price"]),
                    "discount_pct": disc,
                    "revenue": revenue,
                    "country": countries[i],
                })

        customer_rows.append({
            "customer_id": cid,
            "customer_name": names[i],
            "email": f"{names[i].split()[0].lower()}.{names[i].split()[1].lower()}{i + 1}@example.com",
            "country": countries[i],
            "gender": genders[i],
            "age_band": ages[i],
            "acquisition_channel": acquisition[i],
            "email_opt_in": email_opt_in,
            "loyalty_member": loyalty,
            "signup_date": signup,
            "source_archetype": arch,  # simulator ground truth - never export to Power BI
        })

    customers_df = pd.DataFrame(customer_rows)
    tx = pd.DataFrame(order_records)
    tx["order_date"] = pd.to_datetime(tx["order_date"])
    tx = tx.sort_values(["order_date", "order_id", "order_line_id"]).reset_index(drop=True)

    # Attach stable customer attributes used by dashboards
    attrs = customers_df[["customer_id", "customer_name", "country", "gender", "age_band",
                          "acquisition_channel", "email_opt_in", "loyalty_member", "signup_date"]]
    tx = tx.drop(columns=["country"]).merge(attrs, on="customer_id", how="left")

    return tx, customers_df


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate synthetic retail transactions for RFM.")
    parser.add_argument("--customers", type=int, default=4000)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    tx, customers = generate(args.customers, args.seed)

    tx_path = DATA_DIR / "transactions.csv"
    cust_path = DATA_DIR / "customers.csv"
    tx.to_csv(tx_path, index=False, date_format="%Y-%m-%d")
    customers.to_csv(cust_path, index=False, date_format="%Y-%m-%d")

    revenue = tx["revenue"].sum()
    orders = tx["order_id"].nunique()
    print(f"Customers : {len(customers):,}")
    print(f"Orders    : {orders:,}")
    print(f"Lines     : {len(tx):,}")
    print(f"Revenue   : ${revenue:,.0f}")
    print(f"AOV       : ${revenue / orders:,.2f}")
    print(f"Window    : {tx['order_date'].min():%Y-%m-%d} -> {tx['order_date'].max():%Y-%m-%d}")
    print(f"Written   : {tx_path}")
    print(f"Written   : {cust_path}")


if __name__ == "__main__":
    main()
