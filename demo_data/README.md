# Demonstration data

All readings are invented and stations use rounded public geographic coordinates, not the developer's saved locations or personal records. Never use these measurements as real weather observations.

To load them on a desktop, close the app and use a fresh checkout with no existing `data/` directory:

```sh
mkdir data && cp demo_data/*.json data/
```

The command deliberately refuses to copy if the data directory already exists. Demo data is not automatically installed or included in the Android app. Select All time in reports/history when available to view older records.
