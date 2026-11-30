# On-call incident lab — detect, diagnose, repair, verify

## Mission

You are on call for a simulated deployment. The existing customer lane remains
unchanged; a separate synthetic canary uses real requests through Orders and
Inventory before any customer is routed to the candidate. The lab introduces
degraded Inventory behavior automatically after establishing a measured baseline.
This is an isolated teaching exercise, not a real production deployment.

## Run the drill

1. Update to the release or current main, create the local venv if necessary,
   run the launcher with the same Docker option as before, and open
   http://127.0.0.1:18003/hub?tab=oncall .
   **Use start, not update**: the upgrade changes workload code and alert rules,
   not only Studio. Stop the old lab first to reload its monitoring configuration.
2. Stop normal or incident traffic for a clean exercise. Click **Start drill**.
   Enable live refresh if necessary. Watch the baseline and candidate probe.
3. Wait for **CanaryLatencyWarning**. The probe is HTTP 200 but exceeds 250 ms.
   Prometheus requires a sustained fresh signal for 10 seconds. Alertmanager
   must independently report the warning before investigation becomes available.
4. Open the warning, slow logs and the correlated trace. The same trace ID must
   appear in Loki and Tempo. Allow time for ingestion, then click
   **Collect actual Loki + Tempo evidence**. Compare the Orders and Inventory
   spans. An HTTP 200 alone does not imply acceptable performance.
5. Select the diagnosis supported by the evidence. Incorrect choices do not
   advance the exercise. Then choose a bounded corrective action. The rollback
   switches only the synthetic request path back to known-good behavior; it
   does not alter Kubernetes, Docker, real deployments or customer data.
6. Wait for three new successful fast probes, fresh Prometheus samples and
   actual warning resolution. Click **Verify recovery**. Only then does the
   result display PASS and measured detection / detection-to-verification time.
7. Use **Stop exercise** if you want to cancel. The worker is bounded to five
   minutes and stops generating probes on completion, expiry or cancellation.
   The final result is retained in Studio memory until a new run or restart.

## How the evidence fits together

- Prometheus: last synthetic latency, HTTP status and completion timestamp.
  A missing or stale sample is unknown, not a healthy result. The warning
  requires latency >250 ms, a successful response, a healthy scrape and a
  sample less than 15 seconds old.
- Alertmanager: independent local receipt and resolution of the warning.
- Loki: an actual slow request with HTTP 200 and the same trace ID.
- Tempo: four correlated spans pinpointing where the time was spent.
- Studio: an allowlisted, token-protected same-origin control surface. No shell,
  arbitrary destination, Docker socket, cloud credentials or external alerts.
- The synthetic lane has its own metrics and does not increment customer RED
  counters or consume the customer SLO. Existing historical telemetry remains.

If the backend is unavailable, ingestion is delayed or the alert cannot be
confirmed, the drill stays pending or fails; it cannot fabricate a PASS.
Do not silence alerts or restart monitoring to claim a service repair.
The warning is only proactive evidence about this synthetic candidate: it does
not guarantee detection of every future production incident.
