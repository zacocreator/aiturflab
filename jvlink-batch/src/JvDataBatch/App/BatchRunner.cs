using JvDataBatch.Domain;
using JvDataBatch.JvLink;
using JvDataBatch.JvLink.Models;
using JvDataBatch.Storage.Parquet;
using JvDataBatch.Storage.Sqlite;
using Microsoft.Extensions.Logging;
using System.Globalization;
using System.Text.Json;

namespace JvDataBatch.App;

public sealed class BatchRunner
{
    private const int FlushRecordThreshold = 1000;

    private readonly IJvLinkClient _jvLinkClient;
    private readonly SqliteSchemaInitializer _schemaInitializer;
    private readonly SqliteRepository _repository;
    private readonly ParquetExportService _parquetExportService;
    private readonly CheckpointStore _checkpointStore;
    private readonly ILogger<BatchRunner> _logger;

    public BatchRunner(
        IJvLinkClient jvLinkClient,
        SqliteSchemaInitializer schemaInitializer,
        SqliteRepository repository,
        ParquetExportService parquetExportService,
        CheckpointStore checkpointStore,
        ILogger<BatchRunner> logger)
    {
        _jvLinkClient = jvLinkClient;
        _schemaInitializer = schemaInitializer;
        _repository = repository;
        _parquetExportService = parquetExportService;
        _checkpointStore = checkpointStore;
        _logger = logger;
    }

    public async Task RunSyncAsync(SyncRequest request, CancellationToken cancellationToken)
    {
        await _schemaInitializer.InitializeAsync(cancellationToken);

        _logger.LogInformation("Starting JV-Link sync. Mode={Mode} From={From} To={To}", request.Mode, request.From, request.To);

        await _jvLinkClient.InitializeAsync(cancellationToken);

        try
        {
            var buffer = new BatchBuffer();
            var chunkRange = TryBuildChunkRange(request);
            await foreach (var batch in _jvLinkClient.ReadAsync(request, cancellationToken))
            {
                var rangeFilteredBatch = chunkRange.HasValue
                    ? FilterBatchToRange(batch, chunkRange.Value.Start, chunkRange.Value.End)
                    : batch;
                var effectiveBatch = FilterBatchByDataspec(rangeFilteredBatch, request);

                if (chunkRange.HasValue && IsBatchBeyondRange(batch, chunkRange.Value.End))
                {
                    _logger.LogInformation(
                        "Stopping JVRead because batch moved past chunk end. ChunkStart={ChunkStart} ChunkEnd={ChunkEnd}",
                        chunkRange.Value.Start,
                        chunkRange.Value.End);

                    if (!effectiveBatch.IsEmpty)
                    {
                        buffer.Add(effectiveBatch);
                    }

                    break;
                }

                if (effectiveBatch.IsEmpty)
                {
                    continue;
                }

                buffer.Add(effectiveBatch);

                if (buffer.Count >= FlushRecordThreshold)
                {
                    await _repository.UpsertBatchAsync(buffer.ToBatch(), cancellationToken);
                    buffer.Clear();
                }
            }

            if (buffer.Count > 0)
            {
                await _repository.UpsertBatchAsync(buffer.ToBatch(), cancellationToken);
            }

            await _checkpointStore.SaveAsync("sync", DateTimeOffset.UtcNow, cancellationToken);
        }
        finally
        {
            await _jvLinkClient.CloseAsync(cancellationToken);
        }
    }

    public async Task RunRacecardSyncAsync(SyncRequest request, CancellationToken cancellationToken)
    {
        await _schemaInitializer.InitializeAsync(cancellationToken);

        var effectiveRequest = request with
        {
            Mode = "race-day",
            DataspecOverride = string.IsNullOrWhiteSpace(request.DataspecOverride) ? "RACE" : request.DataspecOverride,
            OpenOptionOverride = request.OpenOptionOverride ?? 2,
        };
        var capturedAt = DateTimeOffset.UtcNow;
        var captureStamp = capturedAt.ToString("yyyyMMddHHmmss", CultureInfo.InvariantCulture);
        var range = TryBuildOptionalDateRange(effectiveRequest.From, effectiveRequest.To);

        _logger.LogInformation(
            "Starting racecard sync. Dataspec={Dataspec} From={From} To={To} Option={Option}",
            effectiveRequest.DataspecOverride,
            effectiveRequest.From,
            effectiveRequest.To,
            effectiveRequest.OpenOptionOverride);

        await _jvLinkClient.InitializeAsync(cancellationToken);

        var racesById = new Dictionary<string, RaceRecord>(StringComparer.Ordinal);
        var horsesById = new Dictionary<string, HorseRecord>(StringComparer.Ordinal);
        var entries = new List<EntryRecord>();

        try
        {
            await foreach (var batch in _jvLinkClient.ReadAsync(effectiveRequest, cancellationToken))
            {
                foreach (var race in batch.Races)
                {
                    if (IsRaceInOptionalRange(race.RaceId, range))
                    {
                        racesById[race.RaceId] = race;
                    }
                }

                foreach (var horse in batch.Horses)
                {
                    if (!string.IsNullOrWhiteSpace(horse.HorseId))
                    {
                        horsesById[horse.HorseId] = horse;
                    }
                }

                foreach (var entry in batch.Entries)
                {
                    if (IsRaceInOptionalRange(entry.RaceId, range))
                    {
                        entries.Add(entry);
                    }
                }
            }
        }
        finally
        {
            await _jvLinkClient.CloseAsync(cancellationToken);
        }

        var entriesByRace = entries
            .GroupBy(item => item.RaceId, StringComparer.Ordinal)
            .ToArray();

        var racecardSnapshots = new List<RacecardSnapshotRecord>();
        var racecardEntries = new List<RacecardEntryRecord>();
        foreach (var raceGroup in entriesByRace)
        {
            var raceId = raceGroup.Key;
            var snapshotId = $"racecard_{raceId}_{effectiveRequest.DataspecOverride}_{captureStamp}";
            var orderedEntries = raceGroup
                .GroupBy(item => item.HorseId, StringComparer.Ordinal)
                .Select(item => item.OrderByDescending(entry => entry.FetchedAt).First())
                .OrderBy(item => item.HorseNo)
                .ThenBy(item => item.FrameNo)
                .ThenBy(item => item.HorseId)
                .ToArray();

            racecardSnapshots.Add(new RacecardSnapshotRecord(
                snapshotId,
                raceId,
                effectiveRequest.DataspecOverride ?? "RACE",
                "RA,SE,JG",
                capturedAt,
                effectiveRequest.From,
                effectiveRequest.OpenOptionOverride,
                "active",
                orderedEntries.Length,
                "RACE option=2 racecard snapshot. Results are intentionally not saved here.",
                capturedAt,
                capturedAt));

            foreach (var entry in orderedEntries)
            {
                horsesById.TryGetValue(entry.HorseId, out var horse);
                racecardEntries.Add(new RacecardEntryRecord(
                    snapshotId,
                    entry.RaceId,
                    entry.HorseId,
                    entry.FrameNo,
                    entry.HorseNo,
                    horse?.HorseName,
                    entry.JockeyName,
                    entry.JockeyCode,
                    entry.TrainerName,
                    entry.TrainerCode,
                    entry.Age,
                    entry.SexCode,
                    entry.CarriedWeight,
                    entry.ApprenticeCode,
                    entry.Blinkers,
                    entry.RunningStyleCode,
                    MapRacecardEntryStatus(entry.Status),
                    entry.Status,
                    entry.MiningPredictionTime,
                    entry.MiningPredictionRank,
                    entry.MiningPredictionConfidencePlus,
                    entry.MiningPredictionConfidenceMinus,
                    entry.FetchedAt,
                    capturedAt,
                    capturedAt));
            }
        }

        var races = racesById.Values
            .Where(item => entriesByRace.Any(group => group.Key == item.RaceId))
            .ToArray();
        var horses = horsesById.Values
            .Where(item => entries.Any(entry => entry.HorseId == item.HorseId))
            .ToArray();

        await _repository.UpsertRacecardAsync(races, horses, racecardSnapshots, racecardEntries, cancellationToken);
        await _checkpointStore.SaveAsync("sync-entries", DateTimeOffset.UtcNow, cancellationToken);

        _logger.LogInformation(
            "Racecard sync completed. Races={RaceCount} Snapshots={SnapshotCount} Entries={EntryCount}",
            races.Length,
            racecardSnapshots.Count,
            racecardEntries.Count);
    }

    public async Task RunOddsSyncAsync(
        IReadOnlyList<string> raceIds,
        string dataspec,
        CancellationToken cancellationToken)
    {
        await _schemaInitializer.InitializeAsync(cancellationToken);

        var effectiveDataspec = string.IsNullOrWhiteSpace(dataspec) ? "0B30" : dataspec.Trim();
        var distinctRaceIds = raceIds
            .Where(item => !string.IsNullOrWhiteSpace(item))
            .Select(item => item.Trim())
            .Distinct(StringComparer.Ordinal)
            .ToArray();

        if (distinctRaceIds.Length == 0)
        {
            throw new InvalidOperationException("At least one race_id is required for sync-odds.");
        }

        _logger.LogInformation(
            "Starting odds sync. Dataspec={Dataspec} RaceCount={RaceCount}",
            effectiveDataspec,
            distinctRaceIds.Length);

        await _jvLinkClient.InitializeAsync(cancellationToken);

        var totalOddsRows = 0;
        try
        {
            foreach (var raceId in distinctRaceIds)
            {
                var buffer = new BatchBuffer();
                await foreach (var batch in _jvLinkClient.ReadRealtimeAsync(effectiveDataspec, raceId, cancellationToken))
                {
                    if (batch.OddsSnapshots.Count == 0)
                    {
                        continue;
                    }

                    var filtered = new NormalizedRecordBatch
                    {
                        OddsSnapshots = batch.OddsSnapshots
                            .Where(item => item.RaceId == raceId)
                            .ToArray()
                    };
                    if (filtered.OddsSnapshots.Count == 0)
                    {
                        continue;
                    }

                    buffer.Add(filtered);
                    totalOddsRows += filtered.OddsSnapshots.Count;
                }

                if (buffer.Count > 0)
                {
                    await _repository.UpsertBatchAsync(buffer.ToBatch(), cancellationToken);
                }
            }
        }
        finally
        {
            await _jvLinkClient.CloseAsync(cancellationToken);
        }

        await _checkpointStore.SaveAsync("sync-odds", DateTimeOffset.UtcNow, cancellationToken);
        _logger.LogInformation(
            "Odds sync completed. Dataspec={Dataspec} RaceCount={RaceCount} OddsRows={OddsRows}",
            effectiveDataspec,
            distinctRaceIds.Length,
            totalOddsRows);
    }

    public async Task RunQuickResultSyncAsync(
        IReadOnlyList<string> raceIds,
        string dataspec,
        CancellationToken cancellationToken)
    {
        await _schemaInitializer.InitializeAsync(cancellationToken);

        var effectiveDataspec = string.IsNullOrWhiteSpace(dataspec) ? "0B12" : dataspec.Trim();
        var distinctRaceIds = raceIds
            .Where(item => !string.IsNullOrWhiteSpace(item))
            .Select(item => item.Trim())
            .Distinct(StringComparer.Ordinal)
            .ToArray();

        if (distinctRaceIds.Length == 0)
        {
            throw new InvalidOperationException("At least one race_id is required for sync-quick-results.");
        }

        _logger.LogInformation(
            "Starting quick result sync. Dataspec={Dataspec} RaceCount={RaceCount}",
            effectiveDataspec,
            distinctRaceIds.Length);

        await _jvLinkClient.InitializeAsync(cancellationToken);

        var totalSnapshots = 0;
        var totalRunners = 0;
        var totalPayouts = 0;
        try
        {
            foreach (var raceId in distinctRaceIds)
            {
                var races = new List<RaceRecord>();
                var horses = new Dictionary<string, HorseRecord>(StringComparer.Ordinal);
                var entries = new List<EntryRecord>();
                var results = new List<ResultRecord>();
                var payouts = new List<PayoutRecord>();

                await foreach (var batch in _jvLinkClient.ReadRealtimeAsync(effectiveDataspec, raceId, cancellationToken))
                {
                    races.AddRange(batch.Races.Where(item => item.RaceId == raceId));
                    foreach (var horse in batch.Horses.Where(item => !string.IsNullOrWhiteSpace(item.HorseId)))
                    {
                        horses[horse.HorseId] = horse;
                    }

                    entries.AddRange(batch.Entries.Where(item => item.RaceId == raceId));
                    results.AddRange(batch.Results.Where(item => item.RaceId == raceId));
                    payouts.AddRange(batch.Payouts.Where(item => item.RaceId == raceId));
                }

                var capturedAt = DateTimeOffset.UtcNow;
                var captureStamp = capturedAt.ToString("yyyyMMddHHmmss", CultureInfo.InvariantCulture);
                var snapshotId = $"quick_result_{raceId}_{effectiveDataspec}_{captureStamp}";
                var resultByHorse = results
                    .GroupBy(item => item.HorseId, StringComparer.Ordinal)
                    .ToDictionary(
                        item => item.Key,
                        item => item.OrderByDescending(result => result.FetchedAt).First(),
                        StringComparer.Ordinal);
                var entriesByHorse = entries
                    .GroupBy(item => item.HorseId, StringComparer.Ordinal)
                    .Select(item => item.OrderByDescending(entry => entry.FetchedAt).First())
                    .OrderBy(item => item.HorseNo)
                    .ThenBy(item => item.FrameNo)
                    .ThenBy(item => item.HorseId)
                    .ToArray();

                var quickRunners = entriesByHorse
                    .Select(entry =>
                    {
                        resultByHorse.TryGetValue(entry.HorseId, out var result);
                        horses.TryGetValue(entry.HorseId, out var horse);
                        return new QuickResultRunnerRecord(
                            snapshotId,
                            raceId,
                            entry.HorseId,
                            entry.HorseNo,
                            horse?.HorseName,
                            result?.FinishPosition,
                            result?.FinishPosition?.ToString(CultureInfo.InvariantCulture),
                            result?.Popularity,
                            result?.WinOdds,
                            result?.PayoutStatus ?? entry.Status,
                            capturedAt);
                    })
                    .ToArray();

                var quickPayouts = payouts
                    .GroupBy(item => $"{item.BetType}\t{item.SelectionKey}", StringComparer.Ordinal)
                    .Select(item =>
                    {
                        var payout = item.OrderByDescending(row => row.FetchedAt).First();
                        return new QuickResultPayoutRecord(
                            snapshotId,
                            raceId,
                            payout.BetType,
                            payout.SelectionKey,
                            payout.Payout,
                            null,
                            capturedAt);
                    })
                    .ToArray();

                var snapshotStatus = quickRunners.Length > 0 || quickPayouts.Length > 0 ? "parsed" : "captured";
                var rawPayloadJson = JsonSerializer.Serialize(new
                {
                    dataspec = effectiveDataspec,
                    race_id = raceId,
                    race_count = races.Count,
                    entry_count = entries.Count,
                    result_count = results.Count,
                    payout_count = payouts.Count,
                    source_record_types = new[] { "RA", "SE", "HR" },
                });
                var snapshot = new QuickResultSnapshotRecord(
                    snapshotId,
                    raceId,
                    $"JRA-VAN {effectiveDataspec}",
                    null,
                    capturedAt,
                    snapshotStatus,
                    "JRA-VAN realtime quick race result. Stored separately from Core results/payouts.",
                    rawPayloadJson,
                    capturedAt,
                    capturedAt);

                await _repository.UpsertQuickResultsAsync(new[] { snapshot }, quickRunners, quickPayouts, cancellationToken);
                totalSnapshots++;
                totalRunners += quickRunners.Length;
                totalPayouts += quickPayouts.Length;
            }
        }
        finally
        {
            await _jvLinkClient.CloseAsync(cancellationToken);
        }

        await _checkpointStore.SaveAsync("sync-quick-results", DateTimeOffset.UtcNow, cancellationToken);
        _logger.LogInformation(
            "Quick result sync completed. Dataspec={Dataspec} RaceCount={RaceCount} Snapshots={SnapshotCount} Runners={RunnerCount} Payouts={PayoutCount}",
            effectiveDataspec,
            distinctRaceIds.Length,
            totalSnapshots,
            totalRunners,
            totalPayouts);
    }

    public async Task ExportParquetAsync(CancellationToken cancellationToken)
    {
        await _parquetExportService.ExportAllAsync(cancellationToken);
    }

    private static (DateOnly? Start, DateOnly? End) TryBuildOptionalDateRange(string? from, string? to)
    {
        DateOnly? start = string.IsNullOrWhiteSpace(from) ? null : ParseDateOnlyArgument(from);
        DateOnly? end = string.IsNullOrWhiteSpace(to) ? null : ParseDateOnlyArgument(to);
        return (start, end);
    }

    private static DateOnly ParseDateOnlyArgument(string value)
    {
        var trimmed = value.Trim();
        var dateFormats = new[] { "yyyyMMdd", "yyyy-MM-dd", "yyyy/MM/dd" };
        if (DateOnly.TryParseExact(trimmed, dateFormats, CultureInfo.InvariantCulture, DateTimeStyles.None, out var parsed))
        {
            return parsed;
        }

        var dateTimeFormats = new[] { "yyyyMMddHHmmss", "yyyy-MM-dd HH:mm:ss", "yyyy/MM/dd HH:mm:ss" };
        if (DateTime.TryParseExact(trimmed, dateTimeFormats, CultureInfo.InvariantCulture, DateTimeStyles.None, out var parsedDateTime))
        {
            return DateOnly.FromDateTime(parsedDateTime);
        }

        throw new InvalidOperationException($"Invalid date value '{value}'. Use yyyy-MM-dd, yyyyMMdd, or yyyyMMddHHmmss.");
    }

    private static bool IsRaceInOptionalRange(string raceId, (DateOnly? Start, DateOnly? End) range)
    {
        var date = ParseRaceDateFromRaceId(raceId);
        if (!date.HasValue)
        {
            return false;
        }

        if (range.Start.HasValue && date.Value < range.Start.Value)
        {
            return false;
        }

        if (range.End.HasValue && date.Value > range.End.Value)
        {
            return false;
        }

        return true;
    }

    private static string MapRacecardEntryStatus(string? rawStatus)
    {
        if (string.IsNullOrWhiteSpace(rawStatus) || rawStatus.Trim() == "0")
        {
            return "entered";
        }

        return "changed";
    }

    private static (DateOnly Start, DateOnly End)? TryBuildChunkRange(SyncRequest request)
    {
        if (!request.Mode.Equals("history", StringComparison.OrdinalIgnoreCase)
            || string.IsNullOrWhiteSpace(request.From)
            || string.IsNullOrWhiteSpace(request.To))
        {
            return null;
        }

        if (!string.IsNullOrWhiteSpace(request.DataspecOverride)
            && !request.DataspecOverride
                .Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries)
                .Any(item => item.Equals("RACE", StringComparison.OrdinalIgnoreCase)))
        {
            return null;
        }

        return (DateOnly.Parse(request.From), DateOnly.Parse(request.To));
    }

    private static NormalizedRecordBatch FilterBatchToRange(NormalizedRecordBatch batch, DateOnly start, DateOnly end)
    {
        if (batch.Races.Count == 0
            && batch.Entries.Count == 0
            && batch.Results.Count == 0
            && batch.BodyWeights.Count == 0
            && batch.Payouts.Count == 0
            && batch.RaceLaps.Count == 0
            && batch.RacePaceMetrics.Count == 0)
        {
            return batch;
        }

        var races = batch.Races
            .Where(item => item.Date >= start && item.Date <= end)
            .ToArray();
        var raceIds = races.Select(item => item.RaceId).ToHashSet(StringComparer.Ordinal);

        var entries = batch.Entries
            .Where(item => IsRaceIdWithinRange(item.RaceId, start, end))
            .ToArray();
        var results = batch.Results
            .Where(item => IsRaceIdWithinRange(item.RaceId, start, end))
            .ToArray();
        var bodyWeights = batch.BodyWeights
            .Where(item => IsRaceIdWithinRange(item.RaceId, start, end))
            .ToArray();
        var payouts = batch.Payouts
            .Where(item => IsRaceIdWithinRange(item.RaceId, start, end))
            .ToArray();

        foreach (var raceId in entries.Select(item => item.RaceId))
        {
            raceIds.Add(raceId);
        }

        foreach (var raceId in results.Select(item => item.RaceId))
        {
            raceIds.Add(raceId);
        }

        foreach (var raceId in bodyWeights.Select(item => item.RaceId))
        {
            raceIds.Add(raceId);
        }

        foreach (var raceId in payouts.Select(item => item.RaceId))
        {
            raceIds.Add(raceId);
        }

        var horseIds = entries.Select(item => item.HorseId)
            .Concat(results.Select(item => item.HorseId))
            .Where(item => !string.IsNullOrWhiteSpace(item))
            .ToHashSet(StringComparer.Ordinal);

        return new NormalizedRecordBatch
        {
            Races = races,
            RaceLaps = batch.RaceLaps.Where(item => raceIds.Contains(item.RaceId)).ToArray(),
            RacePaceMetrics = batch.RacePaceMetrics.Where(item => raceIds.Contains(item.RaceId)).ToArray(),
            Horses = batch.Horses.Where(item => horseIds.Contains(item.HorseId)).ToArray(),
            Entries = entries,
            Results = results,
            PedigreeAncestors = Array.Empty<PedigreeAncestorRecord>(),
            BodyWeights = bodyWeights,
            Workouts = Array.Empty<WorkoutRecord>(),
            Payouts = payouts,
        };
    }

    private static NormalizedRecordBatch FilterBatchByDataspec(NormalizedRecordBatch batch, SyncRequest request)
    {
        var dataspecs = request.DataspecOverride?
            .Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries);

        if (dataspecs is null || dataspecs.Length != 1)
        {
            return batch;
        }

        if (!dataspecs[0].Equals("DIFN", StringComparison.OrdinalIgnoreCase))
        {
            return batch;
        }

        return new NormalizedRecordBatch
        {
            Horses = batch.Horses,
            PedigreeAncestors = batch.PedigreeAncestors,
        };
    }

    private static bool IsBatchBeyondRange(NormalizedRecordBatch batch, DateOnly end)
    {
        var dates = batch.Races.Select(item => item.Date)
            .Concat(batch.Entries.Select(item => ParseRaceDateFromRaceId(item.RaceId)).Where(item => item.HasValue).Select(item => item!.Value))
            .Concat(batch.Results.Select(item => ParseRaceDateFromRaceId(item.RaceId)).Where(item => item.HasValue).Select(item => item!.Value))
            .Concat(batch.BodyWeights.Select(item => ParseRaceDateFromRaceId(item.RaceId)).Where(item => item.HasValue).Select(item => item!.Value))
            .Concat(batch.Payouts.Select(item => ParseRaceDateFromRaceId(item.RaceId)).Where(item => item.HasValue).Select(item => item!.Value))
            .ToArray();

        return dates.Length > 0 && dates.All(item => item > end);
    }

    private static bool IsRaceIdWithinRange(string raceId, DateOnly start, DateOnly end)
    {
        var raceDate = ParseRaceDateFromRaceId(raceId);
        return raceDate.HasValue && raceDate.Value >= start && raceDate.Value <= end;
    }

    private static DateOnly? ParseRaceDateFromRaceId(string raceId)
    {
        if (string.IsNullOrWhiteSpace(raceId) || raceId.Length < 8)
        {
            return null;
        }

        return DateOnly.TryParseExact(raceId[..8], "yyyyMMdd", CultureInfo.InvariantCulture, DateTimeStyles.None, out var parsed)
            ? parsed
            : null;
    }

    private sealed class BatchBuffer
    {
        private readonly List<RaceRecord> _races = [];
        private readonly List<RaceLapRecord> _raceLaps = [];
        private readonly List<RacePaceMetricRecord> _racePaceMetrics = [];
        private readonly List<HorseRecord> _horses = [];
        private readonly List<EntryRecord> _entries = [];
        private readonly List<ResultRecord> _results = [];
        private readonly List<PedigreeAncestorRecord> _pedigreeAncestors = [];
        private readonly List<BodyWeightRecord> _bodyWeights = [];
        private readonly List<WorkoutRecord> _workouts = [];
        private readonly List<OddsSnapshotRecord> _oddsSnapshots = [];
        private readonly List<PayoutRecord> _payouts = [];

        public int Count { get; private set; }

        public void Add(NormalizedRecordBatch batch)
        {
            _races.AddRange(batch.Races);
            _raceLaps.AddRange(batch.RaceLaps);
            _racePaceMetrics.AddRange(batch.RacePaceMetrics);
            _horses.AddRange(batch.Horses);
            _entries.AddRange(batch.Entries);
            _results.AddRange(batch.Results);
            _pedigreeAncestors.AddRange(batch.PedigreeAncestors);
            _bodyWeights.AddRange(batch.BodyWeights);
            _workouts.AddRange(batch.Workouts);
            _oddsSnapshots.AddRange(batch.OddsSnapshots);
            _payouts.AddRange(batch.Payouts);
            Count +=
                batch.Races.Count
                + batch.RaceLaps.Count
                + batch.RacePaceMetrics.Count
                + batch.Horses.Count
                + batch.Entries.Count
                + batch.Results.Count
                + batch.PedigreeAncestors.Count
                + batch.BodyWeights.Count
                + batch.Workouts.Count
                + batch.OddsSnapshots.Count
                + batch.Payouts.Count;
        }

        public NormalizedRecordBatch ToBatch() => new()
        {
            Races = _races.ToArray(),
            RaceLaps = _raceLaps.ToArray(),
            RacePaceMetrics = _racePaceMetrics.ToArray(),
            Horses = _horses.ToArray(),
            Entries = _entries.ToArray(),
            Results = _results.ToArray(),
            PedigreeAncestors = _pedigreeAncestors.ToArray(),
            BodyWeights = _bodyWeights.ToArray(),
            Workouts = _workouts.ToArray(),
            OddsSnapshots = _oddsSnapshots.ToArray(),
            Payouts = _payouts.ToArray(),
        };

        public void Clear()
        {
            _races.Clear();
            _raceLaps.Clear();
            _racePaceMetrics.Clear();
            _horses.Clear();
            _entries.Clear();
            _results.Clear();
            _pedigreeAncestors.Clear();
            _bodyWeights.Clear();
            _workouts.Clear();
            _oddsSnapshots.Clear();
            _payouts.Clear();
            Count = 0;
        }
    }
}
