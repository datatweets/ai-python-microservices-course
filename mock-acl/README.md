# Mock C# ACL

A small ASP.NET Core minimal API (.NET 10) that plays the C# **Anti-Corruption Layer**:
the system of record for work orders. The Python service calls it from Day 1 onward.
Data lives in memory and is lost on restart.

## Run it

```bash
# In the Dev Container, from a class's start/ folder:
make acl-up       # docker compose up -d --build mock-acl
make acl-logs     # its one-line request log
```

It runs next to the Dev Container on the course network, as `mock-acl:8080`. Check it from the Dev Container's terminal:

```bash
curl http://mock-acl:8080/acl/v1/health
```

## Endpoints

| Method & path | Result |
|---|---|
| `GET /acl/v1/health` | 200 `{"status":"ok"}` |
| `POST /acl/v1/work-orders` | 201 `{workOrderId, status, createdAt}`. Needs `Idempotency-Key` (else 400). Same key again: 200 with the same body. Site outside SITE-0001..SITE-0099: 404 ProblemDetails. |
| `GET /acl/v1/work-orders/{id}` | 200 or 404 |

## Chaos headers (for practicing retries and timeouts)

| Header | Effect |
|---|---|
| `X-Mock-Fail-Times: n` | The first `n` attempts **per Idempotency-Key** return 503. |
| `X-Mock-Delay-Ms: n` | Wait `n` ms before answering (any route). |

Each request is logged on one line with its correlation id, method, path, status and key:

```
09:15:02 info: Program[0] correlationId=abc-123 POST /acl/v1/work-orders -> 503 key=demo-key-chaos-1
```
