using JvDataBatch.Config;
using Microsoft.Data.Sqlite;
using Microsoft.Extensions.Options;

namespace JvDataBatch.Storage.Sqlite;

public sealed class CheckpointStore
{
    private readonly string _connectionString;

    public CheckpointStore(IOptions<AppSettings> settings)
    {
        _connectionString = $"Data Source={AppPathResolver.Resolve(settings.Value.Storage.SqlitePath)}";
    }

    public async Task SaveAsync(string jobName, DateTimeOffset executedAt, CancellationToken cancellationToken)
    {
        const string sql =
            """
            INSERT INTO checkpoints (job_name, last_success_at)
            VALUES ($job_name, $last_success_at)
            ON CONFLICT(job_name) DO UPDATE SET
              last_success_at=excluded.last_success_at;
            """;

        await using var connection = new SqliteConnection(_connectionString);
        await connection.OpenAsync(cancellationToken);
        await using var command = connection.CreateCommand();
        command.CommandText = sql;
        command.Parameters.AddWithValue("$job_name", jobName);
        command.Parameters.AddWithValue("$last_success_at", executedAt.UtcDateTime);
        await command.ExecuteNonQueryAsync(cancellationToken);
    }
}
