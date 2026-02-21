import random
from datetime import datetime, timedelta, timezone

import pandas as pd

random.seed(7)

def make_events(n_events=200_000):
    start = datetime.now(timezone.utc) - timedelta(hours=2)

    customers = [f"cust_{i:03d}" for i in range(1, 101)]
    tiers = {c: ("enterprise" if int(c.split("_")[1]) <= 20 else "pro") for c in customers}
    regions = ["us-west", "us-east", "eu-central"]
    services = ["api", "checkout", "search"]
    releases = ["v1.1", "v1.2"]

    rows = []
    for i in range(n_events):
        ts = start + timedelta(seconds=i % 7200)
        customer_id = random.choice(customers)
        tier = tiers[customer_id]
        region = random.choice(regions)
        service = random.choice(services)
        release = random.choices(releases, weights=[0.55, 0.45])[0]

        base = 45 if service == "api" else 70 if service == "search" else 90
        latency = random.gauss(base, 12)

        # Inject regression: only enterprise + us-west + checkout on v1.2
        if release == "v1.2" and tier == "enterprise" and region == "us-west" and service == "checkout":
            latency *= 1.55

        error_prob = 0.003
        if release == "v1.2" and tier == "enterprise" and region == "us-west" and service == "checkout":
            error_prob = 0.02

        status_code = 500 if random.random() < error_prob else 200

        rows.append(
            {
                "ts": ts.isoformat(),
                "customer_id": customer_id,
                "tier": tier,
                "region": region,
                "service": service,
                "release": release,
                "latency_ms": max(1.0, float(latency)),
                "status_code": status_code,
                "request_id": f"req_{i:07d}",
            }
        )

    return pd.DataFrame(rows)

if __name__ == "__main__":
    df = make_events()
    df.to_parquet("telemetry.parquet", index=False)
    print(f"Wrote telemetry.parquet with {len(df):,} events")