# Mock C# ACL. Built and started by `docker compose up mock-acl` from the repo root.

# 1) Build stage: full SDK, restore and publish.
FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY MockAcl.csproj ./
RUN dotnet restore
COPY . ./
RUN dotnet publish -c Release -o /app --no-restore

# 2) Runtime stage: just the ASP.NET Core runtime and our published files.
FROM mcr.microsoft.com/dotnet/aspnet:10.0
WORKDIR /app
COPY --from=build /app ./
ENV ASPNETCORE_HTTP_PORTS=8080
EXPOSE 8080
# The aspnet image ships a non-root "app" user.
USER $APP_UID
ENTRYPOINT ["dotnet", "MockAcl.dll"]
