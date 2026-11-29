"""Static learning content. Commands are displayed, never executed by Studio."""

MISSIONS = (
    (
        "metrics",
        "01 / Metrics",
        "Can Prometheus reach the workload?",
        "Prometheus scrapes /metrics every five seconds. Up means a scrape "
        "succeeded, not that all requests work.",
        "python3 scripts/integration-observability.py healthy\n"
        "python3 scripts/generate_traffic.py healthy --count 12",
        "Refresh Overview; confirm the API is reachable and inspect traffic. "
        "The evidence check verifies scrape reachability, not request success.",
    ),
    (
        "errors",
        "02 / Logs",
        "Find a failed request",
        "A metric is an aggregate. Loki stores the individual JSON event "
        "collected by Alloy.",
        "python3 scripts/generate_traffic.py failure --count 12",
        "Open the HTTP 503 log filter; find the route and timestamp.",
    ),
    (
        "slow",
        "03 / Latency",
        "Find a slow request",
        "A histogram summarizes latency. A log reveals the actual duration of "
        "one request.",
        "python3 scripts/generate_traffic.py slow --count 6",
        "Find a measured duration of at least 300 ms in the slow view.",
    ),
    (
        "traces",
        "04 / Tracing",
        "Locate the slow service",
        "OpenTelemetry propagates a trace ID across orders and inventory. Tempo "
        "stores their linked spans.",
        "python3 scripts/verify-traces.py",
        "Open a matching Trace ID; find inventory.check and its duration.",
    ),
    (
        "budget",
        "05 / SLO",
        "Exhaust the error budget",
        "At 99.9% availability, the permitted error ratio is 0.001. A burn rate "
        "of 10 means ten times that ratio.",
        "python3 scripts/generate_traffic.py failure --count 12\npython3 "
        "scripts/integration-observability.py slo-burn",
        "Compare the SLO graph, negative budget and active SLOFastBurn.",
    ),
    (
        "outage",
        "06 / Incident",
        "Detect a real service outage",
        "Prometheus detects a failed scrape. Alertmanager receives WorkloadDown.",
        "docker compose ps\ndocker compose stop starter\npython3 "
        "scripts/integration-observability.py down",
        "Only in your dedicated local lab. Verify Down and WorkloadDown. Then "
        "restore immediately.",
    ),
    (
        "recovery",
        "07 / Recovery",
        "Restore and confirm",
        "A recovered scrape and cleared outage alert show current recovery "
        "conditions; the full drill proves the transition.",
        "docker compose start starter\npython3 "
        "scripts/integration-observability.py recovered",
        "Confirm Up and no active WorkloadDown. Past failed requests can still "
        "affect the rolling budget.",
    ),
)

QUESTIONS = (
    (
        "What does Prometheus primarily store?",
        ["Time series of measurements", "Full request bodies", "Docker images"],
        0,
        "Prometheus scrapes numeric time series. Loki stores log events.",
    ),
    (
        "The scrape is up=1. What does this prove?",
        ["Every order succeeded", "The scrape succeeded", "There were no alerts"],
        1,
        "A reachable service can still return HTTP 503 or respond slowly.",
    ),
    (
        "Which tool collects the workload JSON file?",
        ["Grafana", "Tempo", "Alloy"],
        2,
        "Alloy reads the dedicated file and forwards events to Loki.",
    ),
    (
        "Which tool displays the RED metrics dashboard?",
        ["Grafana", "Alertmanager", "Loki"],
        0,
        "Grafana queries Prometheus and visualizes rate, errors and duration.",
    ),
    (
        "Which field links the same request across services and logs?",
        ["HTTP port", "Trace ID", "CPU usage"],
        1,
        "The trace ID links spans in Tempo and the matching Loki event.",
    ),
    (
        "Who evaluates rules and who receives the alerts?",
        [
            "Grafana evaluates, Loki receives",
            "Tempo evaluates, Alloy receives",
            "Prometheus evaluates, Alertmanager receives",
        ],
        2,
        "Prometheus evaluates alert rules; Alertmanager groups and tracks alerts.",
    ),
    (
        "At 99.9% SLO, how many errors are allowed in 10,000 eligible requests?",
        ["10", "100", "1,000"],
        0,
        "The error allowance is 0.1%: 10,000 times 0.001 equals 10.",
    ),
    (
        "No eligible requests arrived. What is availability?",
        ["100%", "Unknown / no data", "0%"],
        1,
        "Without eligible events there is no request availability evidence.",
    ),
    (
        "Why are Loki and Tempo not published on host ports?",
        [
            "To make queries faster",
            "To hide all vulnerabilities",
            "To reduce the exposed surface",
        ],
        2,
        "Local trust boundaries and fixed queries reduce exposure; they do not "
        "make the lab production-ready.",
    ),
    (
        "What does a green CI run prove?",
        [
            "The defined checks passed for that revision",
            "The software is invulnerable",
            "Every OS is certified",
        ],
        0,
        "CI proves its specific checks, not universal security or platform "
        "compatibility.",
    ),
)
