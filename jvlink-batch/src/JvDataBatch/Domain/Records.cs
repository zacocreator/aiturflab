namespace JvDataBatch.Domain;

public sealed record RaceRecord(
    string RaceId,
    DateOnly Date,
    string CourseCode,
    string CourseName,
    int RaceNo,
    string RaceName,
    int Distance,
    string Surface,
    string Turn,
    string Weather,
    string TrackCondition,
    string ClassName,
    string? PostTime,
    int FieldSize,
    DateTimeOffset FetchedAt);

public sealed record RaceLapRecord(
    string RaceId,
    int LapIndex,
    decimal LapTime,
    DateTimeOffset FetchedAt);

public sealed record RacePaceMetricRecord(
    string RaceId,
    decimal? First3F,
    decimal? First4F,
    decimal? Last3F,
    decimal? Last4F,
    DateTimeOffset FetchedAt);

public sealed record HorseRecord(
    string HorseId,
    string HorseName,
    string Sex,
    int? BirthYear,
    string? TrainerName,
    string? OwnerName,
    string? BreederName,
    string? SireName,
    string? DamName,
    string? DamsireName,
    DateTimeOffset FetchedAt);

public sealed record PedigreeAncestorRecord(
    string HorseId,
    int AncestorIndex,
    string? AncestorRegistrationNumber,
    string? AncestorName,
    DateTimeOffset FetchedAt);

public sealed record EntryRecord(
    string RaceId,
    string HorseId,
    int FrameNo,
    int HorseNo,
    string JockeyName,
    string? JockeyCode,
    string? TrainerName,
    string? TrainerCode,
    int? Age,
    string? SexCode,
    decimal CarriedWeight,
    int? BodyWeight,
    int? BodyWeightDiff,
    string? ApprenticeCode,
    string? Blinkers,
    string? RunningStyleCode,
    string? MiningPredictionTime,
    int? MiningPredictionRank,
    decimal? MiningPredictionConfidencePlus,
    decimal? MiningPredictionConfidenceMinus,
    string Status,
    DateTimeOffset FetchedAt);

public sealed record RacecardSnapshotRecord(
    string SnapshotId,
    string RaceId,
    string SourceDataspec,
    string? SourceRecordTypes,
    DateTimeOffset CapturedAt,
    string? JvFromTime,
    int? JvOption,
    string Status,
    int EntryCount,
    string? Note,
    DateTimeOffset CreatedAt,
    DateTimeOffset UpdatedAt);

public sealed record RacecardEntryRecord(
    string SnapshotId,
    string RaceId,
    string HorseId,
    int? FrameNo,
    int HorseNo,
    string? HorseName,
    string? JockeyName,
    string? JockeyCode,
    string? TrainerName,
    string? TrainerCode,
    int? Age,
    string? SexCode,
    decimal? CarriedWeight,
    string? ApprenticeCode,
    string? Blinkers,
    string? RunningStyleCode,
    string EntryStatus,
    string? RawStatus,
    string? MiningPredictionTime,
    int? MiningPredictionRank,
    decimal? MiningPredictionConfidencePlus,
    decimal? MiningPredictionConfidenceMinus,
    DateTimeOffset SourceFetchedAt,
    DateTimeOffset CreatedAt,
    DateTimeOffset UpdatedAt);

public sealed record ResultRecord(
    string RaceId,
    string HorseId,
    int? FinishPosition,
    string? FinishTime,
    decimal? Margin,
    string? CornerOrder,
    decimal? Last3F,
    int? Popularity,
    decimal? WinOdds,
    string PayoutStatus,
    DateTimeOffset FetchedAt);

public sealed record BodyWeightRecord(
    string RaceId,
    string? HorseId,
    int? HorseNo,
    string? HorseName,
    int BodyWeight,
    int BodyWeightDiff,
    DateTimeOffset FetchedAt);

public sealed record WorkoutRecord(
    string TrainingType,
    string HorseId,
    DateOnly TrainingDate,
    string? TrainingTime,
    string? TrainingCenter,
    string? Course,
    string? CourseAround,
    decimal? Total10F,
    decimal? Lap10F,
    decimal? Total9F,
    decimal? Lap9F,
    decimal? Total8F,
    decimal? Lap8F,
    decimal? Total7F,
    decimal? Lap7F,
    decimal? Total6F,
    decimal? Lap6F,
    decimal? Total5F,
    decimal? Lap5F,
    decimal? Total4F,
    decimal? Lap4F,
    decimal? Total3F,
    decimal? Lap3F,
    decimal? Total2F,
    decimal? Lap2F,
    decimal? Lap1F,
    DateTimeOffset FetchedAt);

public sealed record OddsSnapshotRecord(
    string BetType,
    string RaceId,
    string SelectionKey,
    string? HorseId,
    string? HorseId1,
    string? HorseId2,
    string? HorseId3,
    decimal? WinOdds,
    decimal? PlaceOddsMin,
    decimal? PlaceOddsMax,
    decimal? Odds,
    DateTimeOffset CapturedAt);

public sealed record PayoutRecord(
    string BetType,
    string RaceId,
    string SelectionKey,
    int Payout,
    DateTimeOffset FetchedAt);

public sealed record QuickResultSnapshotRecord(
    string QuickResultSnapshotId,
    string RaceId,
    string SourceName,
    string? SourceUrl,
    DateTimeOffset CapturedAt,
    string Status,
    string? Note,
    string? RawPayloadJson,
    DateTimeOffset CreatedAt,
    DateTimeOffset UpdatedAt);

public sealed record QuickResultRunnerRecord(
    string QuickResultSnapshotId,
    string RaceId,
    string? HorseId,
    int? HorseNo,
    string? HorseName,
    int? FinishPosition,
    string? FinishPositionRaw,
    int? Popularity,
    decimal? WinOdds,
    string? Status,
    DateTimeOffset CreatedAt);

public sealed record QuickResultPayoutRecord(
    string QuickResultSnapshotId,
    string RaceId,
    string BetType,
    string SelectionKey,
    int? Payout,
    int? Popularity,
    DateTimeOffset CreatedAt);
