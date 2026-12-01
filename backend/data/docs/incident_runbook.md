# Production Incident Runbook

- **Severity 1 (Critical Outage):** Complete service unavailability or data loss risk. Acknowledge within 5 minutes, open war-room bridge, page On-Call Lead.
- **Severity 2 (Degraded Performance):** Latency > 2x SLA or error rate > 2%. Acknowledge within 15 minutes; enable circuit breakers / fallback simulation mode if upstream LLM provider is throttled.
- **Triage Steps:**
  1. Check `/api/health` and upstream dependency status.
  2. Inspect recent deployment commits and error logs.
  3. Roll back recent changes or shift traffic away from degraded region.
- **Post-Mortem:** Blameless RCA document must be published within 48 hours of Sev-1/Sev-2 resolution with concrete action items.
- **SLA & Escalation Matrix:** Sev-1 pages Secondary On-Call after 10 minutes unacknowledged; customer status page updates are required every 30 minutes until resolved.
