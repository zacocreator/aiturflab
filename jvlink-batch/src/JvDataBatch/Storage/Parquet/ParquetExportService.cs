using JvDataBatch.Config;
using Microsoft.Data.Sqlite;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

namespace JvDataBatch.Storage.Parquet;

public sealed class ParquetExportService
{
    private readonly string _connectionString;
    private readonly string _outputDirectory;
    private readonly ILogger<ParquetExportService> _logger;

    public ParquetExportService(IOptions<AppSettings> settings, ILogger<ParquetExportService> logger)
    {
        _connectionString = $"Data Source={AppPathResolver.Resolve(settings.Value.Storage.SqlitePath)}";
        _outputDirectory = AppPathResolver.Resolve(settings.Value.Storage.ParquetDirectory);
        _logger = logger;
    }

    public async Task ExportAllAsync(CancellationToken cancellationToken)
    {
        Directory.CreateDirectory(_outputDirectory);
        var tables = new[] { "races", "horses", "pedigree_ancestors", "entries", "results", "body_weights", "workouts", "payouts" };

        await using var connection = new SqliteConnection(_connectionString);
        await connection.OpenAsync(cancellationToken);

        foreach (var table in tables)
        {
            await using var command = connection.CreateCommand();
            command.CommandText = $"SELECT * FROM {table}";
            await using var reader = await command.ExecuteReaderAsync(cancellationToken);
            var targetPath = Path.Combine(_outputDirectory, $"{table}.csv");

            await using var writer = new StreamWriter(targetPath, false);
            for (var index = 0; index < reader.FieldCount; index++)
            {
                if (index > 0)
                {
                    await writer.WriteAsync(",");
                }

                await writer.WriteAsync(reader.GetName(index));
            }

            await writer.WriteLineAsync();

            while (await reader.ReadAsync(cancellationToken))
            {
                for (var index = 0; index < reader.FieldCount; index++)
                {
                    if (index > 0)
                    {
                        await writer.WriteAsync(",");
                    }

                    var value = reader.IsDBNull(index) ? string.Empty : reader.GetValue(index)?.ToString() ?? string.Empty;
                    await writer.WriteAsync(value.Replace(",", " "));
                }

                await writer.WriteLineAsync();
            }

            _logger.LogInformation("Exported {Table} to {Path}", table, targetPath);
        }
    }
}
