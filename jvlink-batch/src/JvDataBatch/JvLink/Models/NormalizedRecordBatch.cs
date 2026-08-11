using JvDataBatch.Domain;

namespace JvDataBatch.JvLink.Models;

public sealed class NormalizedRecordBatch
{
    public IReadOnlyList<RaceRecord> Races { get; init; } = Array.Empty<RaceRecord>();
    public IReadOnlyList<RaceLapRecord> RaceLaps { get; init; } = Array.Empty<RaceLapRecord>();
    public IReadOnlyList<RacePaceMetricRecord> RacePaceMetrics { get; init; } = Array.Empty<RacePaceMetricRecord>();
    public IReadOnlyList<HorseRecord> Horses { get; init; } = Array.Empty<HorseRecord>();
    public IReadOnlyList<EntryRecord> Entries { get; init; } = Array.Empty<EntryRecord>();
    public IReadOnlyList<ResultRecord> Results { get; init; } = Array.Empty<ResultRecord>();
    public IReadOnlyList<PedigreeAncestorRecord> PedigreeAncestors { get; init; } = Array.Empty<PedigreeAncestorRecord>();
    public IReadOnlyList<BodyWeightRecord> BodyWeights { get; init; } = Array.Empty<BodyWeightRecord>();
    public IReadOnlyList<WorkoutRecord> Workouts { get; init; } = Array.Empty<WorkoutRecord>();
    public IReadOnlyList<OddsSnapshotRecord> OddsSnapshots { get; init; } = Array.Empty<OddsSnapshotRecord>();
    public IReadOnlyList<PayoutRecord> Payouts { get; init; } = Array.Empty<PayoutRecord>();

    public bool IsEmpty =>
        Races.Count == 0 &&
        RaceLaps.Count == 0 &&
        RacePaceMetrics.Count == 0 &&
        Horses.Count == 0 &&
        Entries.Count == 0 &&
        Results.Count == 0 &&
        PedigreeAncestors.Count == 0 &&
        BodyWeights.Count == 0 &&
        Workouts.Count == 0 &&
        OddsSnapshots.Count == 0 &&
        Payouts.Count == 0;
}
