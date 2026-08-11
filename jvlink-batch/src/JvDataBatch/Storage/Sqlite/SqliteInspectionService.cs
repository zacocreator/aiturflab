using JvDataBatch.Config;
using Microsoft.Data.Sqlite;
using Microsoft.Extensions.Options;

namespace JvDataBatch.Storage.Sqlite;

public sealed class SqliteInspectionService
{
    private readonly string _connectionString;

    public SqliteInspectionService(IOptions<AppSettings> settings)
    {
        _connectionString = $"Data Source={AppPathResolver.Resolve(settings.Value.Storage.SqlitePath)}";
    }

    public async Task<IReadOnlyList<TableSummary>> GetTableSummariesAsync(CancellationToken cancellationToken)
    {
        var tableNames = new[]
        {
            "races",
            "race_laps",
            "race_pace_metrics",
            "horses",
            "pedigree_ancestors",
            "entries",
            "racecard_snapshots",
            "racecard_entries",
            "results",
            "body_weights",
            "workouts",
            "odds_snapshots",
            "quick_result_snapshots",
            "quick_result_runners",
            "quick_result_payouts",
            "quick_validation_runs",
            "quick_validation_results",
            "payouts",
            "checkpoints",
        };

        var summaries = new List<TableSummary>(tableNames.Length);
        await using var connection = new SqliteConnection(_connectionString);
        await connection.OpenAsync(cancellationToken);

        foreach (var tableName in tableNames)
        {
            await using var command = connection.CreateCommand();
            command.CommandText = $"SELECT COUNT(*) FROM {tableName}";
            var rowCount = Convert.ToInt64(await command.ExecuteScalarAsync(cancellationToken) ?? 0L);
            summaries.Add(new TableSummary(tableName, rowCount));
        }

        return summaries;
    }
}

public sealed record TableSummary(string TableName, long RowCount);
