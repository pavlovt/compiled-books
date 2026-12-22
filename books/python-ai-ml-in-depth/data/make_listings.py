"""Write data/listings.csv: made-up apartment listings.

The data is synthetic and deliberately messy. The same seed
always writes the same file.
"""

import csv
import random
from datetime import date, timedelta
from pathlib import Path

# district: (typical price per square metre in EUR, weight)
DISTRICTS = {
    "Centre": (3200, 2),
    "Old Town": (2900, 1),
    "Riverside": (2400, 3),
    "Parkside": (2100, 3),
    "Station": (1700, 2),
    "Hillview": (1500, 1),
}
HEATING = {"district": 1.0, "gas": 0.97, "electric": 0.93}
COLUMNS = [
    "listing_id", "listed_on", "district", "area_m2", "rooms",
    "floor", "year_built", "heating", "elevator", "price_eur",
]


def make_row(rng: random.Random, number: int) -> dict[str, str]:
    names = list(DISTRICTS)
    weights = [DISTRICTS[n][1] for n in names]
    district = rng.choices(names, weights)[0]
    area = max(25.0, round(rng.gauss(72, 24), 1))
    rooms = max(1, min(5, round(area / 28 + rng.gauss(0, 0.5))))
    floor = rng.randint(0, 11)
    year = rng.randint(1955, 2026)
    heating = rng.choices(list(HEATING), [5, 3, 2])[0]
    elevator = floor > 4 or rng.random() < 0.3

    price = area * DISTRICTS[district][0] * HEATING[heating]
    price *= 1 + (year - 1990) * 0.004
    if floor == 0:
        price *= 0.92
    elif floor > 4 and not elevator:
        price *= 0.9
    price *= rng.lognormvariate(0, 0.12)
    price = int(round(price, -2))

    listed = date(2026, 1, 1) + timedelta(rng.randrange(330))
    row = {
        "listing_id": f"A{number:04d}",
        "listed_on": listed.isoformat(),
        "district": district,
        "area_m2": f"{area}",
        "rooms": f"{rooms}",
        "floor": f"{floor}",
        "year_built": f"{year}",
        "heating": heating,
        "elevator": "yes" if elevator else "no",
        "price_eur": f"{price}",
    }
    add_mess(rng, row, listed, price)
    return row


def add_mess(
    rng: random.Random,
    row: dict[str, str],
    listed: date,
    price: int,
) -> None:
    if rng.random() < 0.15:
        row["listed_on"] = listed.strftime("%d.%m.%Y")
    if rng.random() < 0.10:
        row["district"] = row["district"].upper()
    if rng.random() < 0.06:
        row["district"] = f" {row['district']} "
    if rng.random() < 0.08:
        row["area_m2"] += " m2"
    if rng.random() < 0.12:
        row["year_built"] = ""
    if rng.random() < 0.07:
        row["heating"] = ""
    if rng.random() < 0.10:
        short = "Y" if row["elevator"] == "yes" else "N"
        row["elevator"] = rng.choice([short, short, ""])
    if rng.random() < 0.10:
        row["price_eur"] = f"{price:,}"
    if rng.random() < 0.01:
        row["price_eur"] = f"{price * 10}"  # a typing slip
    if rng.random() < 0.02:
        row["price_eur"] = ""


def main() -> None:
    rng = random.Random(42)
    rows = [make_row(rng, n) for n in range(1, 1201)]
    rows += rng.sample(rows, 30)  # listings entered twice
    rng.shuffle(rows)

    path = Path("data/listings.csv")
    path.parent.mkdir(exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    print(f"wrote {len(rows)} rows to {path}")


if __name__ == "__main__":
    main()
