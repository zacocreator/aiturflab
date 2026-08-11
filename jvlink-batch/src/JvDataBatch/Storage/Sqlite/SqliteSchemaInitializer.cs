using JvDataBatch.Config;
using Microsoft.Data.Sqlite;
using Microsoft.Extensions.Options;

namespace JvDataBatch.Storage.Sqlite;

public sealed class SqliteSchemaInitializer
{
    private readonly string _connectionString;

    public SqliteSchemaInitializer(IOptions<AppSettings> settings)
    {
        var sqlitePath = AppPathResolver.Resolve(settings.Value.Storage.SqlitePath);
        Directory.CreateDirectory(Path.GetDirectoryName(sqlitePath) ?? ".");
        _connectionString = $"Data Source={sqlitePath}";
    }

    public async Task InitializeAsync(CancellationToken cancellationToken)
    {
        await using var connection = new SqliteConnection(_connectionString);
        await connection.OpenAsync(cancellationToken);
        var sql = await File.ReadAllTextAsync(Path.Combine(AppContext.BaseDirectory, "schema.sql"), cancellationToken);
        await using var command = connection.CreateCommand();
        command.CommandText = sql;
        await command.ExecuteNonQueryAsync(cancellationToken);

        await EnsureColumnAsync(connection, "entries", "jockey_code", "TEXT NULL", cancellationToken);
        await EnsureColumnAsync(connection, "entries", "trainer_name", "TEXT NULL", cancellationToken);
        await EnsureColumnAsync(connection, "entries", "trainer_code", "TEXT NULL", cancellationToken);
        await EnsureColumnAsync(connection, "entries", "age", "INTEGER NULL", cancellationToken);
        await EnsureColumnAsync(connection, "entries", "sex_code", "TEXT NULL", cancellationToken);
        await EnsureColumnAsync(connection, "entries", "apprentice_code", "TEXT NULL", cancellationToken);
        await EnsureColumnAsync(connection, "entries", "blinkers", "TEXT NULL", cancellationToken);
        await EnsureColumnAsync(connection, "entries", "running_style_code", "TEXT NULL", cancellationToken);
        await EnsureColumnAsync(connection, "entries", "mining_prediction_time", "TEXT NULL", cancellationToken);
        await EnsureColumnAsync(connection, "entries", "mining_prediction_rank", "INTEGER NULL", cancellationToken);
        await EnsureColumnAsync(connection, "entries", "mining_prediction_confidence_plus", "REAL NULL", cancellationToken);
        await EnsureColumnAsync(connection, "entries", "mining_prediction_confidence_minus", "REAL NULL", cancellationToken);
    }

    private static async Task EnsureColumnAsync(
        SqliteConnection connection,
        string tableName,
        string columnName,
        string columnDefinition,
        CancellationToken cancellationToken)
    {
        await using (var pragma = connection.CreateCommand())
        {
            pragma.CommandText = $"PRAGMA table_info({tableName});";
            await using var reader = await pragma.ExecuteReaderAsync(cancellationToken);
            while (await reader.ReadAsync(cancellationToken))
            {
                if (string.Equals(reader.GetString(1), columnName, StringComparison.OrdinalIgnoreCase))
                {
                    return;
                }
            }
        }

        await using var alter = connection.CreateCommand();
        alter.CommandText = $"ALTER TABLE {tableName} ADD COLUMN {columnName} {columnDefinition};";
        await alter.ExecuteNonQueryAsync(cancellationToken);
    }
}
