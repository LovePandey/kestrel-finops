# Roadmap

Worked top to bottom, one item per pull request. Tick the box in the same PR that does the work.

- [ ] **Full-length incidents.** Exclude already-flagged days from the anomaly baseline (two passes) so the GPU incident is flagged for all 20 days. Update the test and the report text.
- [ ] **New-service detection.** Flag services with no spend in the previous 30 days and report whether they are tagged. Bedrock in October should be the only hit.
- [ ] **Next-month cloud forecast.** Forecast next month's cloud cost from the current run rate and transaction volume, backtested over 2025 like the accrual.
- [ ] **Hourly data.** Optional hourly generation so `06_idle` measures nights instead of assuming them. Daily stays the default; tests cover both.
