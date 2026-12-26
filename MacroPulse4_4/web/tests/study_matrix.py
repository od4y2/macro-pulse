"""Feed the local comparison adapter with the frozen public data only."""

import json
from itertools import permutations

from web.comparison import handle
from web.frozen import frozen

batch = frozen().batch
print(json.dumps({"batch": batch.batch_id, "countries": batch.countries}))
for key, info in batch.meta.items():
    if info["frequency"] != "annual" or info["unit"] == "constant_local_currency":
        continue
    for a, b in permutations(batch.countries, 2):
        dates = (
            {"cmp_from": "2014", "cmp_through": "2024"} if a < b else {"range": "All"}
        )
        data = handle(
            batch,
            dict(
                country=a,
                countries=a + "," + b,
                metric=key,
                annual="0",
                view="comparison",
                **dates,
            ),
        )
        data["cells"] = [[{"value": x["value"]} for x in row] for row in data["cells"]]
        print(
            json.dumps(
                {
                    "id": key,
                    "dates": dates,
                    "data": {
                        k: data[k]
                        for k in (
                            "countries",
                            "frequency",
                            "raw_unit",
                            "common",
                            "periods",
                            "cells",
                            "cross_currency",
                        )
                    },
                }
            )
        )
