"""Write small warehouse inputs in which one wrong decision changes the report."""

import json
import sys
from pathlib import Path


def order(id, time, lon, express=False, lat=0, **units):
    lines = [{"sku": sku, "quantity": n} for sku, n in units.items()]
    return dict(
        type="order",
        id=id,
        time=time,
        latitude=lat,
        longitude=lon,
        customer=id,
        express=express,
        lines=lines,
    )


def change(type, time, warehouse, sku, quantity):
    return dict(type=type, time=time, warehouse=warehouse, sku=sku, quantity=quantity)


D = "2026-03-13"
CASES = {  # name: (rows of stock.csv, events)
    "fractions of a second": (
        "A,X,1",
        [
            change("correction", f"{D}T08:00:00.900Z", "A", "X", -1),
            order("1", f"{D}T08:00:00.200Z", 0, True, X=1),
        ],
    ),
    "expires at the time of an event": (
        "A,X,1",
        [
            order("1", f"{D}T08:00:00Z", 0, True, X=2),
            change("delivery", f"{D}T08:30:00Z", "A", "X", 1),
        ],
    ),
    "two expire together": (
        "A,X,0",
        [
            order("b", f"{D}T08:00:00Z", 0, True, X=1),
            order("a", f"{D}T08:00:00Z", 0, True, X=1),
            change("delivery", f"{D}T08:10:00Z", "B", "X", 1),
            change("return", f"{D}T12:00:00Z", "A", "Y", 1),
        ],
    ),
    "equal cost when rounded": (
        "A,X,9\nB,X,9",
        [
            order("1", f"{D}T08:00:00Z", 10.0000005, X=1),
            order("2", f"{D}T09:00:00Z", 10.0000005, X=1),
        ],
    ),
    "correction of reserved units": (
        "A,X,1",
        [
            order("1", f"{D}T08:00:00Z", 0, True, X=2),
            change("correction", f"{D}T08:05:00Z", "A", "X", -5),
        ],
    ),
    "other offsets and formats": (
        "A,X,9\nB,X,9",
        [
            order("1", f"{D}T13:30:00+05:30", 1, X=1),
            order("2", "2026-03-12T23:59:59-08:00", 1, X=1),
            order("3", f"{D} 10:00", 19, X=1),
            order("4", "20260313T110000Z", 19, X=1),
        ],
    ),
}
root = Path(sys.argv[1])
for name, (stock, events) in CASES.items():
    folder = root / name.replace(" ", "-")
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "warehouses.csv").write_text(
        "id,name,latitude,longitude,seconds_per_line\nB,b,0,20,60\nA,a,0,0,60\n"
    )
    (folder / "stock.csv").write_text(f"warehouse,sku,quantity\n{stock}\n")
    (folder / "events.jsonl").write_bytes("".join(json.dumps(e) + "\r\n" for e in events).encode())
