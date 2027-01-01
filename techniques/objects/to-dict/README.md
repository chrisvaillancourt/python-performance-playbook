# Write out the dict instead of calling `dataclasses.asdict`

`dataclasses.asdict` took 0.8 µs for a record with three fields. A function that writes out the dict did the same about 9× faster, and about 6× faster for a record with a list of other records. `asdict` runs in Python and looks at the type of every value.

```python
def item_to_dict(item):
    return {"sku": item.sku, "quantity": item.quantity, "price": item.price}
```

To cover all fields without naming them, `{name: getattr(item, name) for name in NAMES}` with the names from `dataclasses.fields` was still 5 to 6× faster. It doesn't go into nested records.

## Use it when

- You turn thousands of records into dicts, for JSON or a database.

## Don't use it when

- You convert a few objects, such as settings. `asdict` never forgets a new field.
- The next step is JSON and you may add a package. [msgspec and orjson](../../io/json-encoders/README.md) write such records directly.
- You use `vars(item).copy()` for speed. It works only without `slots=True`.
- The caller changes the result. `asdict` copies lists and dicts inside the record. The function here copies only what you write.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| flat records | `dataclasses.asdict(item)` | 807 µs ±18%, baseline | 662 µs ±8%, baseline | 773 µs ±3%, baseline |
| flat records | `a dict display` | 84.5 µs ±19%, 9.55× faster | 80.2 µs ±23%, 8.26× faster | 90.2 µs ±10%, 8.57× faster |
| flat records | `vars(item).copy()` | 91.8 µs ±23%, 8.78× faster | 90.3 µs ±27%, 7.33× faster | 95.5 µs ±8%, 8.09× faster |
| flat records | `getattr for each field name` | 134 µs ±7%, 6.02× faster | 121 µs ±18%, 5.47× faster | 187 µs ±24%, 4.14× faster |
| records with a list of others | `dataclasses.asdict(order)` | 3.81 ms ±23%, baseline | 2.96 ms ±7%, baseline | 3.54 ms ±20%, baseline |
| records with a list of others | `a function for each class` | 589 µs ±19%, 6.46× faster | 498 µs ±4%, 5.95× faster | 530 µs ±26%, 6.68× faster |

Each variant converts 1,000 records. More than half of the timings vary by more than 10%, and did so in a second run on another day. That one gave 9.45× for the dict, 4.96× for `getattr` and 5.68× for the nested records.

## Sources

- [`dataclasses.asdict`](https://docs.python.org/3.15/library/dataclasses.html#dataclasses.asdict), which goes into dataclasses, dicts, lists and tuples, and copies other objects with `copy.deepcopy`
