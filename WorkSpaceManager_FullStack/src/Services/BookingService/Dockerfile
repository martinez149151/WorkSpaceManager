# Contexto de construccion: WorkSpaceManager_FullStack/src
FROM mcr.microsoft.com/dotnet/sdk:8.0 AS build
WORKDIR /src
COPY Shared/ Shared/
COPY Services/BookingService/ Services/BookingService/
RUN dotnet restore Services/BookingService/BookingService.csproj
RUN dotnet publish Services/BookingService/BookingService.csproj -c Release -o /app/publish --no-restore

FROM mcr.microsoft.com/dotnet/aspnet:8.0
WORKDIR /app
COPY --from=build /app/publish .
ENV ASPNETCORE_URLS=http://+:8080
EXPOSE 8080
USER $APP_UID
ENTRYPOINT ["dotnet", "WorkSpaceManager.BookingService.dll"]
