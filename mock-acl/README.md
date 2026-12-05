# Mock C# ACL

A small ASP.NET Core minimal API (.NET 10) that plays the C# **Anti-Corruption Layer**:
the system of record for work orders. The Python service calls it from Class 1 onward.
Data lives in memory and is lost on restart.

## Run it

```bash
# From the repo root, with Docker:
docker compose up -d --build mock-acl
docker compose logs -f mock-acl

# Or with the .NET 10 SDK:
cd mock-acl && dotnet run --urls http://localhost:8080
```

Then open `MockAcl.http` or use curl:

```bash
curl http://localhost:8080/acl/v1/health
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
