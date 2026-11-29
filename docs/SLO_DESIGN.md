# Request availability SLO and error budget

## Policy

The local lab target is 99.9% request availability over a rolling five-minute
teaching window. This is not a production SLA or a monthly commitment. Eligible
events are completed workload requests returning 2xx or 5xx. Client errors (4xx),
health checks, scrapes and unknown routes are excluded. A separate scrape alert
detects service outages; a request SLI cannot count requests that never arrive.

| Signal | Definition |
| --- | --- |
| Eligible | Estimated increase of 2xx + 5xx counters |
| Error ratio | 5xx / eligible |
| Availability | 1 - error ratio |
| Allowed error ratio | 0.001 |
| Burn rate | error ratio / 0.001 |
| Remaining budget (%) | 100 * (1 - burn rate), including negative values |

A 1x burn uses the full allowed error fraction; a 10x burn uses ten times
that fraction. No traffic or a failed scrape yields no SLI sample, never a
fabricated 100%. Prometheus increase handles counter resets and extrapolates;
the result is an estimate, not an exact billing counter. The window is
deliberately short for learning. Real production SLOs need a longer policy
window, client-side evidence of unreachable requests and tuned multiwindow alerts.

SLOFastBurn requires both 1m and 5m burn above 10x, at least five eligible
requests in the short window, and a ten-second hold. This is an educational
alert policy, not a standard production paging threshold. WorkloadDown is
independent. Existing alerts remain enabled.

## Run the drill

On a dedicated local lab after verified CI, open
http://127.0.0.1:13000/d/observability-slo and http://127.0.0.1:19093/ .
Generate traffic separately:

```bash
python3 scripts/generate_traffic.py healthy --count 12
python3 scripts/integration-observability.py slo-healthy
python3 scripts/generate_traffic.py failure --count 12
python3 scripts/integration-observability.py slo-burn
```

For the healthy drill, begin with a fresh or idle five-minute window without
earlier failures. The live verifier polls the real recording rules, queries
Grafana's provisioned Prometheus datasource and checks active alert delivery.
It does not push synthetic metric samples. The unit fixtures are deliberately
synthetic and separate from live integration. Watch the rolling window age
out; alert recovery does not restore failures outside that window.

Security: no new published port, secret, writable host mount or external
network destination. Grafana remains a local read-only viewer.
