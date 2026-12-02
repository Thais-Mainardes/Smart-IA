# Microsserviço de cadastros — C# + ASP.NET Core 8
FROM mcr.microsoft.com/dotnet/sdk:8.0 AS build
WORKDIR /src
COPY src/SmartStock.Cadastros/SmartStock.Cadastros.csproj src/SmartStock.Cadastros/
RUN dotnet restore src/SmartStock.Cadastros/SmartStock.Cadastros.csproj
COPY src ./src
RUN dotnet publish src/SmartStock.Cadastros/SmartStock.Cadastros.csproj -c Release -o /app --no-restore

FROM mcr.microsoft.com/dotnet/aspnet:8.0
WORKDIR /app
COPY --from=build /app .
ENV PORT=8082
EXPOSE 8082
USER 1000
ENTRYPOINT ["dotnet", "SmartStock.Cadastros.dll"]
