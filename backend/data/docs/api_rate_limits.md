# API Rate Limits & Quotas

- **Free Tier:** 30 requests/minute, 1,000 requests/day, max payload size 1 MB. Burst allowance: 10 requests in 5 seconds.
- **Pro Tier:** 300 requests/minute, 50,000 requests/day, max payload size 10 MB. Supports batch inference up to 50 items/call.
- **Enterprise Tier:** 3,000 requests/minute with dedicated burst pools and custom SLAs (99.95% uptime).
- **Rate-Limit Headers:** Every response returns `X-RateLimit-Limit`, `X-RateLimit-Remaining`, and `X-RateLimit-Reset` (UTC epoch seconds).
- **429 Retry Policy:** Clients receiving HTTP `429 Too Many Requests` must honor the `Retry-After` header using exponential backoff with jitter (base 500 ms, max 32 s, up to 5 retries).
- **Idempotency & Concurrency:** Mutating `POST` requests accept an `Idempotency-Key` header (24h TTL); concurrent in-flight connections are capped at 10 (Free), 50 (Pro), and 500 (Enterprise).
