using Xunit;
using System.ComponentModel.DataAnnotations;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging.Abstractions;
using WorkSpaceManager.BookingService.Data;
using WorkSpaceManager.Shared.Common;
using WorkSpaceManager.Shared.DTOs;
using Svc = WorkSpaceManager.BookingService.Services.BookingService;

namespace Tests.Unit.Booking;

public class BookingServiceTests
{
    // Las validaciones iniciales de CreateBookingAsync no acceden a la base de datos,
    // asi que basta una cadena de conexion ficticia.
    private static Svc CreateService()
    {
        var options = new DbContextOptionsBuilder<BookingDbContext>()
            .UseSqlServer("Server=none;Database=none;User Id=x;Password=x;TrustServerCertificate=True")
            .Options;
        return new Svc(new BookingDbContext(options), NullLogger<Svc>.Instance);
    }

    [Fact]
    public async Task CreateBooking_sin_escritorio_ni_sala_devuelve_error()
    {
        var request = new CreateBookingRequest
        {
            BookingDate = DateTime.Today,
            StartTime = TimeSpan.FromHours(9),
            EndTime = TimeSpan.FromHours(10)
        };

        var result = await CreateService().CreateBookingAsync(Guid.NewGuid(), Guid.NewGuid(), request);

        Assert.False(result.Success);
        Assert.Contains("DeskId or MeetingRoomId", result.Message);
    }

    [Fact]
    public async Task CreateBooking_con_escritorio_y_sala_devuelve_error()
    {
        var request = new CreateBookingRequest
        {
            DeskId = Guid.NewGuid(),
            MeetingRoomId = Guid.NewGuid(),
            BookingDate = DateTime.Today,
            StartTime = TimeSpan.FromHours(9),
            EndTime = TimeSpan.FromHours(10)
        };

        var result = await CreateService().CreateBookingAsync(Guid.NewGuid(), Guid.NewGuid(), request);

        Assert.False(result.Success);
        Assert.Contains("Cannot book both", result.Message);
    }

    [Fact]
    public async Task CreateBooking_con_fin_anterior_al_inicio_devuelve_error()
    {
        var request = new CreateBookingRequest
        {
            DeskId = Guid.NewGuid(),
            BookingDate = DateTime.Today,
            StartTime = TimeSpan.FromHours(10),
            EndTime = TimeSpan.FromHours(9)
        };

        var result = await CreateService().CreateBookingAsync(Guid.NewGuid(), Guid.NewGuid(), request);

        Assert.False(result.Success);
        Assert.Contains("End time must be after start time", result.Message);
    }

    [Fact]
    public void CreateBookingRequest_sin_escritorio_no_supera_la_validacion_de_datos()
    {
        var request = new CreateBookingRequest { BookingDate = DateTime.Today };
        var results = new List<ValidationResult>();

        var valid = Validator.TryValidateObject(request, new ValidationContext(request), results, true);

        Assert.False(valid);
        Assert.Contains(results, r => r.MemberNames.Contains(nameof(CreateBookingRequest.DeskId)));
    }

    [Fact]
    public void ApiResponse_correcta_y_de_error()
    {
        var ok = ApiResponse<string>.SuccessResponse("dato");
        var error = ApiResponse<string>.ErrorResponse("fallo", "detalle");

        Assert.True(ok.Success);
        Assert.Equal("dato", ok.Data);
        Assert.False(error.Success);
        Assert.Contains("detalle", error.Errors);
    }
}
