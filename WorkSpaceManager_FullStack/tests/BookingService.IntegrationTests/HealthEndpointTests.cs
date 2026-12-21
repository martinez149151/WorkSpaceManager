using Xunit;
using System.Net;
using Microsoft.AspNetCore.Hosting;
using Microsoft.AspNetCore.Mvc.Testing;
using Microsoft.Data.SqlClient;

namespace Tests.Integration.Booking;

// Arranca la API real de Booking contra un SQL Server (el de la variable TEST_DB_CONNECTION).
public class BookingApiFactory : WebApplicationFactory<Program>
{
    public static string? ConnectionString => Environment.GetEnvironmentVariable("TEST_DB_CONNECTION");

    protected override void ConfigureWebHost(IWebHostBuilder builder)
    {
        builder.UseEnvironment("Testing");
        if (!string.IsNullOrEmpty(ConnectionString))
        {
            builder.UseSetting("ConnectionStrings:DefaultConnection", ConnectionString);
        }
    }
}

public class HealthEndpointTests
{
    private static async Task CreateDatabaseIfMissingAsync(string connectionString)
    {
        var builder = new SqlConnectionStringBuilder(connectionString);
        var database = builder.InitialCatalog;
        builder.InitialCatalog = "master";

        await using var connection = new SqlConnection(builder.ConnectionString);
        await connection.OpenAsync();
        await using var command = connection.CreateCommand();
        command.CommandText = $"IF DB_ID('{database}') IS NULL CREATE DATABASE [{database}]";
        await command.ExecuteNonQueryAsync();
    }

    [SkippableFact]
    public async Task Health_responde_200_con_la_base_de_datos_disponible()
    {
        Skip.If(string.IsNullOrEmpty(BookingApiFactory.ConnectionString),
            "Define TEST_DB_CONNECTION para ejecutar esta prueba");

        await CreateDatabaseIfMissingAsync(BookingApiFactory.ConnectionString!);

        using var factory = new BookingApiFactory();
        using var client = factory.CreateClient();
        var response = await client.GetAsync("/health");

        Assert.Equal(HttpStatusCode.OK, response.StatusCode);
    }
}
