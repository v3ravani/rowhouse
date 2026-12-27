# Sample Dataset

Rowhouse ships with a synthetic retail sales dataset at `samples/retail_sales.csv` generated reproducibly with `scripts/generate_sample.py` (fixed seed `42`).

> **Note:** All values in `samples/retail_sales.csv` are synthetic and generated for exploration and testing.

## Regenerating

```bash
python scripts/generate_sample.py
```

Produces 3,228 rows (3,200 base orders + 28 deterministic duplicate rows) spanning `2025-01-01` through `2026-06-30` with mild Q4 seasonality.

## Columns

| Column | Type | Description |
| --- | --- | --- |
| `order_id` | text | Unique synthetic order identifier (`RH-YYYY-NNNNN`) |
| `order_date` | date | ISO order date |
| `region` | categorical | `West`, `North`, `South`, `East` |
| `city` | categorical | City within region (small number of missing values) |
| `category` | categorical | `Technology`, `Furniture`, `Office Supplies`, `Home Living` |
| `subcategory` | categorical | Product subcategory |
| `product` | categorical | Product name |
| `quantity` | integer | Units ordered (includes 5 bulk outliers) |
| `unit_price` | float | Unit price with realistic variance |
| `revenue` | float | `quantity * unit_price * (1 - discount)` |
| `discount` | float | Discount fraction (`0.0`–`0.40`, small number missing) |
| `profit` | float | Derived from category margin minus discount pressure (includes negative-profit orders) |
| `payment_method` | categorical | `Credit Card`, `UPI`, `Bank Transfer`, `Debit Card`, `Net Banking` |
| `customer_segment` | categorical | `Consumer`, `Small Business`, `Enterprise` |

## Example Analyses

- Which region generated the most revenue?
- Compare monthly revenue trends across 2025 and 2026.
- Which orders or discounts produced negative profit?
- Use Data Cleaning to preview and remove the 28 duplicate rows, then undo back to `v1`.
