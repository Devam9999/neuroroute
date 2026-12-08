# Production Deployment Checklist

1. **Automated Tests:** All unit, integration, and contract tests must pass with zero skipped security assertions.
2. **Database Migrations:** Verify backward-compatible schema migrations and run a dry-run backup snapshot before applying.
3. **Environment & Secrets:** Confirm `.env` / secret manager keys are rotated and never hardcoded in source or container layers.
4. **Canary Rollout:** Deploy to 5% of production traffic for 15 minutes; monitor p95 latency (< 350 ms) and 5xx error rate (< 0.1%).
5. **Rollback Plan:** Tag the previous stable release and verify one-command rollback works before promoting to 100% traffic.
6. **Observability Sign-Off:** Confirm `/api/health`, structured error logs, and p95 latency alerts are green in the monitoring dashboard for 30 minutes post-release.
