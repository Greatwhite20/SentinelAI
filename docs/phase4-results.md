# Phase 4a results: Isolation Forest anomaly detection (offline, synthetic data)

Date: 2026-12-29

## Setup
- Data: synthetic, 5-second sampling, 3 services. Faults injected into the test set only: cpu spike, latency creep, error burst, memory leak (6 events per service per day).
- Train: 3 days, normal only (seed 1). Validation: 1 day, normal only (seed 2), used only to set the threshold. Test: 2 days with faults (seed 3), never used for training or tuning.
- Model: one Isolation Forest per service, 200 trees, 12 rolling window features computed from past data only.
- Threshold: set so 0.2% of normal validation points are flagged.
- Alert rule: at least 3 of the last 6 points flagged; alert points less than 1 minute apart merge into one alert; an alert up to 5 minutes after a fault ends still counts as catching it.

## Point level
- ROC AUC: auth 0.856, order 0.891, payment 0.866
- PR AUC: auth 0.491, order 0.643, payment 0.547
- Raw flag: precision 0.825, recall 0.258, F1 0.393
- Alert after persistence rule: precision 0.873, recall 0.244, F1 0.381

## Event level
- Events detected: 34/36 (94%). Median detection delay: 115 s (detected events only).
- False alerts on the test set: 19 over 5.9 service-days = 3.20 per service-day.

| Fault type | Events | Detected | Median delay (s) |
|---|---|---|---|
| cpu_spike | 5 | 5 | 10 |
| error_burst | 6 | 6 | 32 |
| latency_creep | 12 | 12 | 115 |
| memory_leak | 13 | 11 | 1180 |

## Limitations
- Synthetic data: these results show the method and pipeline work, not that detection will generalize to real production traffic.
- Slow faults (memory leaks) are detected late (median about 20 minutes) and 2 of 13 were missed. Point-level recall is low because labels cover whole faults, including the early minutes that look normal.
- False-alert rate on a fault-free day: ___ per service-day (fill in after running the check on data/normal2.csv).
- Some false alerts on the test set may be recovery effects after a fault ends; not yet separated from random false alarms.
