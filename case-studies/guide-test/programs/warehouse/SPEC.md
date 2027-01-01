# warehouse

`python program.py data/` replays the events of a day, decides which warehouse serves each order, and writes a report to standard output.

**Input.** `warehouses.csv`, `stock.csv` (units at the start; repeated rows add up, rows with an unknown warehouse or without a whole number are ignored) and `events.jsonl` with orders, deliveries, returns and corrections. Files are UTF-8, and the CSV files may begin with a byte order mark. Times without an offset are UTC. Numbers may be strings. Event lines that are broken, empty or incomplete are counted as malformed, as are quantities below 1, except in corrections.

**Order of events.** By time, then by position in the file. Reservations that end at or before the time of an event are handled before it, by their end, then by order `id`. An order `id` that was seen before is ignored.

**Choice.** An order is shipped whole from one warehouse. Available are the units in stock that aren't reserved, less 2 that are left for express orders. Among the warehouses that have everything, the lowest cost wins, then the lowest `id`. The cost is the distance in km plus 0.5 km (express: 2) per minute of work that the warehouse still has open, rounded to 3 decimals.

**Shipping** takes the units from the stock at once. The warehouse works on one order after the other, `seconds_per_line` for each different product. The truck drives at 60 km/h, rounded to whole minutes. An order is late if it takes more than 24 hours (express: 8).

**Waiting.** If no warehouse has everything, the order waits in the one that has the most units of it (then lowest cost, then `id`) and reserves what is available. Units that arrive or become free there are reserved for the waiting orders, the longest waiting first. A complete order is shipped at once. After 90 minutes (express: 30) the reservation ends: the order is shipped from any warehouse that has everything by then, or canceled. Only then do other orders get the units.

**Corrections** can't take reserved units. The report counts what was really taken.

**Report.** Late orders are sorted by delay, then `id`, and shown in full minutes. Hours are in UTC, sorted by units moved in either direction, then by time.

The tests use `EXPRESS`, `STANDARD`, `Order`, `StockChange`, `Warehouse`, `parse_time`, `distance_km`, `read_warehouses`, `read_events`, `describe_orders`, and of `Simulation` the method `handle` and the attributes `warehouses`, `shipments`, `canceled` and `movements`.
