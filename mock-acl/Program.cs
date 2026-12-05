// Mock of the C# Anti-Corruption Layer (ACL): the system of record for work orders.
// The Python service calls it in Class 1. Everything is kept in memory and lost on restart.
// Contract: see README.md in this folder. Try it with MockAcl.http or curl.

using System.Collections.Concurrent;
using System.Text.RegularExpressions;
using Microsoft.AspNetCore.Mvc;

var builder = WebApplication.CreateBuilder(args);
builder.Logging.AddSimpleConsole(options =>
{
    options.SingleLine = true;
    options.TimestampFormat = "HH:mm:ss ";
});
builder.Services.AddProblemDetails();          // RFC 9457 bodies for errors
builder.Services.AddSingleton<WorkOrderStore>(); // in-memory "database"

var app = builder.Build();
app.UseExceptionHandler();
app.UseStatusCodePages();

// Request logging + correlation id, and the X-Mock-Delay-Ms chaos header (applies to every route).
app.Use(async (context, next) =>
{
    var logger = context.RequestServices.GetRequiredService<ILogger<Program>>();
    var correlationId = context.Request.Headers["X-Correlation-ID"].FirstOrDefault() ?? "-";
    context.Response.Headers["X-Correlation-ID"] = correlationId;

    try
    {
        if (int.TryParse(context.Request.Headers["X-Mock-Delay-Ms"], out var delayMs) && delayMs > 0)
        {
            await Task.Delay(delayMs, context.RequestAborted); // the caller may give up first
        }
        await next(context);
    }
    finally
    {
        var status = context.RequestAborted.IsCancellationRequested
            ? "aborted by caller (timeout?)"
            : context.Response.StatusCode.ToString();
        logger.LogInformation("correlationId={CorrelationId} {Method} {Path} -> {Status} key={Key}",
            correlationId, context.Request.Method, context.Request.Path, status,
            context.Request.Headers["Idempotency-Key"].FirstOrDefault() ?? "-");
    }
});

var acl = app.MapGroup("/acl/v1");

acl.MapGet("/health", () => Results.Ok(new { status = "ok" }));

acl.MapPost("/work-orders", (
    WorkOrderCreate body,
    WorkOrderStore store,
    [FromHeader(Name = "Idempotency-Key")] string? idempotencyKey,
    [FromHeader(Name = "X-Mock-Fail-Times")] int? failTimes) =>
{
    if (string.IsNullOrWhiteSpace(idempotencyKey))
    {
        return Results.Problem(statusCode: 400, title: "Missing Idempotency-Key header",
            detail: "Send a unique Idempotency-Key so retries can't create duplicate work orders.");
    }

    // Chaos: the first N attempts for this key fail with 503, to exercise client retries.
    var attempt = store.CountAttempt(idempotencyKey);
    if (failTimes is > 0 && attempt <= failTimes)
    {
        return Results.Problem(statusCode: 503, title: "Work-order service is busy",
            detail: $"Simulated failure {attempt} of {failTimes}. Try again.");
    }

    // Idempotent replay: same key -> same work order, with 200 instead of 201.
    if (store.TryGetByKey(idempotencyKey, out var existing))
    {
        return Results.Ok(existing);
    }

    if (!WorkOrderStore.IsKnownSite(body.SiteId))
    {
        return Results.Problem(statusCode: 404, title: "Unknown site",
            detail: $"Site '{body.SiteId}' is not registered. Known sites: SITE-0001 to SITE-0099.");
    }

    var created = store.Create(idempotencyKey);
    return Results.Created($"/acl/v1/work-orders/{created.WorkOrderId}", created);
});

acl.MapGet("/work-orders/{id}", (string id, WorkOrderStore store) =>
    store.TryGetById(id, out var workOrder)
        ? Results.Ok(workOrder)
        : Results.Problem(statusCode: 404, title: "Work order not found", detail: $"No work order '{id}'."));

app.Run();

// ---- Contract types (System.Text.Json uses camelCase on the wire by default) ----

record WorkOrderCreate(Guid InspectionId, string SiteId, string EquipmentSerial, string Priority, string Summary);

record WorkOrder(string WorkOrderId, string Status, DateTimeOffset CreatedAt);

// Thread-safe in-memory store. Registered as a singleton, so all requests share it.
sealed partial class WorkOrderStore
{
    private readonly ConcurrentDictionary<string, WorkOrder> _byKey = new();
    private readonly ConcurrentDictionary<string, WorkOrder> _byId = new();
    private readonly ConcurrentDictionary<string, int> _attempts = new();
    private readonly Lock _createLock = new();
    private int _lastNumber = 100;

    [GeneratedRegex(@"^SITE-00(0[1-9]|[1-9]\d)$")]
    private static partial Regex KnownSitePattern();

    public static bool IsKnownSite(string? siteId) => siteId is not null && KnownSitePattern().IsMatch(siteId);

    public int CountAttempt(string key) => _attempts.AddOrUpdate(key, 1, (_, count) => count + 1);

    public bool TryGetByKey(string key, out WorkOrder workOrder) => _byKey.TryGetValue(key, out workOrder!);

    public bool TryGetById(string id, out WorkOrder workOrder) => _byId.TryGetValue(id, out workOrder!);

    public WorkOrder Create(string key)
    {
        lock (_createLock) // two concurrent calls with the same key must get the same work order
        {
            if (_byKey.TryGetValue(key, out var existing)) return existing;
            var workOrder = new WorkOrder($"WO-{++_lastNumber:D6}", "open", DateTimeOffset.UtcNow);
            _byKey[key] = workOrder;
            _byId[workOrder.WorkOrderId] = workOrder;
            return workOrder;
        }
    }
}
