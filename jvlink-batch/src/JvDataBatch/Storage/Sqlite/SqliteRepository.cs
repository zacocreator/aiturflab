using JvDataBatch.Config;
using JvDataBatch.Domain;
using JvDataBatch.JvLink.Models;
using Microsoft.Data.Sqlite;
using Microsoft.Extensions.Options;

namespace JvDataBatch.Storage.Sqlite;

public sealed class SqliteRepository
{
    private readonly string _connectionString;
    private readonly int _minRaceYear;
    private SqliteConnection? _batchConnection;
    private SqliteTransaction? _batchTransaction;

    public SqliteRepository(IOptions<AppSettings> settings)
    {
        _connectionString = $"Data Source={AppPathResolver.Resolve(settings.Value.Storage.SqlitePath)}";
        _minRaceYear = settings.Value.Storage.MinRaceYear;
    }

    public async Task UpsertBatchAsync(NormalizedRecordBatch batch, CancellationToken cancellationToken)
    {
        if (batch.IsEmpty)
        {
            return;
        }

        await using var connection = new SqliteConnection(_connectionString);
        await connection.OpenAsync(cancellationToken);
        await using var transaction = await connection.BeginTransactionAsync(cancellationToken);

        _batchConnection = connection;
        _batchTransaction = (SqliteTransaction)transaction;

        try
        {
            foreach (var race in batch.Races)
            {
                await UpsertRaceAsync(race, cancellationToken);
            }

            foreach (var raceLap in batch.RaceLaps)
            {
                await UpsertRaceLapAsync(raceLap, cancellationToken);
            }

            foreach (var racePaceMetric in batch.RacePaceMetrics)
            {
                await UpsertRacePaceMetricAsync(racePaceMetric, cancellationToken);
            }

            foreach (var horse in batch.Horses)
            {
                await UpsertHorseAsync(horse, cancellationToken);
            }

            foreach (var pedigreeAncestor in batch.PedigreeAncestors)
            {
                await UpsertPedigreeAncestorAsync(pedigreeAncestor, cancellationToken);
            }

            foreach (var entry in batch.Entries)
            {
                await UpsertEntryAsync(entry, cancellationToken);
            }

            foreach (var result in batch.Results)
            {
                await UpsertResultAsync(result, cancellationToken);
            }

            foreach (var bodyWeight in batch.BodyWeights)
            {
                await UpsertBodyWeightAsync(bodyWeight, cancellationToken);
            }

            foreach (var workout in batch.Workouts)
            {
                await UpsertWorkoutAsync(workout, cancellationToken);
            }

            foreach (var oddsSnapshot in batch.OddsSnapshots)
            {
                await InsertOddsAsync(oddsSnapshot, cancellationToken);
            }

            foreach (var payout in batch.Payouts)
            {
                await UpsertPayoutAsync(payout, cancellationToken);
            }

            await transaction.CommitAsync(cancellationToken);
        }
        finally
        {
            _batchConnection = null;
            _batchTransaction = null;
        }
    }

    public Task UpsertRaceAsync(RaceRecord record, CancellationToken cancellationToken)
    {
        if (record.Date.Year < _minRaceYear)
        {
            return Task.CompletedTask;
        }

        return ExecuteAsync(
            """
            INSERT INTO races (
              race_id, date, course_code, course_name, race_no, race_name, distance, surface, turn,
              weather, track_condition, class_name, post_time, field_size, fetched_at
            ) VALUES (
              $race_id, $date, $course_code, $course_name, $race_no, $race_name, $distance, $surface, $turn,
              $weather, $track_condition, $class_name, $post_time, $field_size, $fetched_at
            )
            ON CONFLICT(race_id) DO UPDATE SET
              date=excluded.date,
              course_code=excluded.course_code,
              course_name=excluded.course_name,
              race_no=excluded.race_no,
              race_name=excluded.race_name,
              distance=excluded.distance,
              surface=excluded.surface,
              turn=excluded.turn,
              weather=excluded.weather,
              track_condition=excluded.track_condition,
              class_name=excluded.class_name,
              post_time=excluded.post_time,
              field_size=excluded.field_size,
              fetched_at=excluded.fetched_at;
            """,
            command =>
            {
                Bind(command, "$race_id", record.RaceId);
                Bind(command, "$date", record.Date.ToString("yyyy-MM-dd"));
                Bind(command, "$course_code", record.CourseCode);
                Bind(command, "$course_name", record.CourseName);
                Bind(command, "$race_no", record.RaceNo);
                Bind(command, "$race_name", record.RaceName);
                Bind(command, "$distance", record.Distance);
                Bind(command, "$surface", record.Surface);
                Bind(command, "$turn", record.Turn);
                Bind(command, "$weather", record.Weather);
                Bind(command, "$track_condition", record.TrackCondition);
                Bind(command, "$class_name", record.ClassName);
                Bind(command, "$post_time", record.PostTime);
                Bind(command, "$field_size", record.FieldSize);
                Bind(command, "$fetched_at", record.FetchedAt.UtcDateTime);
            },
            cancellationToken);
    }

    public Task UpsertHorseAsync(HorseRecord record, CancellationToken cancellationToken) =>
        ExecuteAsync(
            """
            INSERT INTO horses (
              horse_id, horse_name, sex, birth_year, trainer_name, owner_name, breeder_name,
              sire_name, dam_name, damsire_name, fetched_at
            ) VALUES (
              $horse_id, $horse_name, $sex, $birth_year, $trainer_name, $owner_name, $breeder_name,
              $sire_name, $dam_name, $damsire_name, $fetched_at
            )
            ON CONFLICT(horse_id) DO UPDATE SET
              horse_name=excluded.horse_name,
              sex=excluded.sex,
              birth_year=excluded.birth_year,
              trainer_name=excluded.trainer_name,
              owner_name=excluded.owner_name,
              breeder_name=excluded.breeder_name,
              sire_name=excluded.sire_name,
              dam_name=excluded.dam_name,
              damsire_name=excluded.damsire_name,
              fetched_at=excluded.fetched_at;
            """,
            command =>
            {
                Bind(command, "$horse_id", record.HorseId);
                Bind(command, "$horse_name", record.HorseName);
                Bind(command, "$sex", record.Sex);
                Bind(command, "$birth_year", record.BirthYear);
                Bind(command, "$trainer_name", record.TrainerName);
                Bind(command, "$owner_name", record.OwnerName);
                Bind(command, "$breeder_name", record.BreederName);
                Bind(command, "$sire_name", record.SireName);
                Bind(command, "$dam_name", record.DamName);
                Bind(command, "$damsire_name", record.DamsireName);
                Bind(command, "$fetched_at", record.FetchedAt.UtcDateTime);
            },
            cancellationToken);

    public Task UpsertRaceLapAsync(RaceLapRecord record, CancellationToken cancellationToken)
    {
        if (!ShouldKeepRaceId(record.RaceId))
        {
            return Task.CompletedTask;
        }

        return ExecuteAsync(
            """
            INSERT INTO race_laps (race_id, lap_index, lap_time, fetched_at)
            VALUES ($race_id, $lap_index, $lap_time, $fetched_at)
            ON CONFLICT(race_id, lap_index) DO UPDATE SET
              lap_time=excluded.lap_time,
              fetched_at=excluded.fetched_at;
            """,
            command =>
            {
                Bind(command, "$race_id", record.RaceId);
                Bind(command, "$lap_index", record.LapIndex);
                Bind(command, "$lap_time", record.LapTime);
                Bind(command, "$fetched_at", record.FetchedAt.UtcDateTime);
            },
            cancellationToken);
    }

    public Task UpsertRacePaceMetricAsync(RacePaceMetricRecord record, CancellationToken cancellationToken)
    {
        if (!ShouldKeepRaceId(record.RaceId))
        {
            return Task.CompletedTask;
        }

        return ExecuteAsync(
            """
            INSERT INTO race_pace_metrics (race_id, first3f, first4f, last3f, last4f, fetched_at)
            VALUES ($race_id, $first3f, $first4f, $last3f, $last4f, $fetched_at)
            ON CONFLICT(race_id) DO UPDATE SET
              first3f=excluded.first3f,
              first4f=excluded.first4f,
              last3f=excluded.last3f,
              last4f=excluded.last4f,
              fetched_at=excluded.fetched_at;
            """,
            command =>
            {
                Bind(command, "$race_id", record.RaceId);
                Bind(command, "$first3f", record.First3F);
                Bind(command, "$first4f", record.First4F);
                Bind(command, "$last3f", record.Last3F);
                Bind(command, "$last4f", record.Last4F);
                Bind(command, "$fetched_at", record.FetchedAt.UtcDateTime);
            },
            cancellationToken);
    }

    public Task UpsertEntryAsync(EntryRecord record, CancellationToken cancellationToken)
    {
        if (!ShouldKeepRaceId(record.RaceId))
        {
            return Task.CompletedTask;
        }

        return ExecuteAsync(
            """
            INSERT INTO entries (
              race_id, horse_id, frame_no, horse_no, jockey_name, jockey_code, trainer_name, trainer_code,
              age, sex_code, carried_weight, body_weight, body_weight_diff, apprentice_code, blinkers,
              running_style_code, mining_prediction_time, mining_prediction_rank,
              mining_prediction_confidence_plus, mining_prediction_confidence_minus, status, fetched_at
            ) VALUES (
              $race_id, $horse_id, $frame_no, $horse_no, $jockey_name, $jockey_code, $trainer_name, $trainer_code,
              $age, $sex_code, $carried_weight, $body_weight, $body_weight_diff, $apprentice_code, $blinkers,
              $running_style_code, $mining_prediction_time, $mining_prediction_rank,
              $mining_prediction_confidence_plus, $mining_prediction_confidence_minus, $status, $fetched_at
            )
            ON CONFLICT(race_id, horse_id) DO UPDATE SET
              frame_no=excluded.frame_no,
              horse_no=excluded.horse_no,
              jockey_name=excluded.jockey_name,
              jockey_code=excluded.jockey_code,
              trainer_name=excluded.trainer_name,
              trainer_code=excluded.trainer_code,
              age=excluded.age,
              sex_code=excluded.sex_code,
              carried_weight=excluded.carried_weight,
              body_weight=excluded.body_weight,
              body_weight_diff=excluded.body_weight_diff,
              apprentice_code=excluded.apprentice_code,
              blinkers=excluded.blinkers,
              running_style_code=excluded.running_style_code,
              mining_prediction_time=excluded.mining_prediction_time,
              mining_prediction_rank=excluded.mining_prediction_rank,
              mining_prediction_confidence_plus=excluded.mining_prediction_confidence_plus,
              mining_prediction_confidence_minus=excluded.mining_prediction_confidence_minus,
              status=excluded.status,
              fetched_at=excluded.fetched_at;
            """,
            command =>
            {
                Bind(command, "$race_id", record.RaceId);
                Bind(command, "$horse_id", record.HorseId);
                Bind(command, "$frame_no", record.FrameNo);
                Bind(command, "$horse_no", record.HorseNo);
                Bind(command, "$jockey_name", record.JockeyName);
                Bind(command, "$jockey_code", record.JockeyCode);
                Bind(command, "$trainer_name", record.TrainerName);
                Bind(command, "$trainer_code", record.TrainerCode);
                Bind(command, "$age", record.Age);
                Bind(command, "$sex_code", record.SexCode);
                Bind(command, "$carried_weight", record.CarriedWeight);
                Bind(command, "$body_weight", record.BodyWeight);
                Bind(command, "$body_weight_diff", record.BodyWeightDiff);
                Bind(command, "$apprentice_code", record.ApprenticeCode);
                Bind(command, "$blinkers", record.Blinkers);
                Bind(command, "$running_style_code", record.RunningStyleCode);
                Bind(command, "$mining_prediction_time", record.MiningPredictionTime);
                Bind(command, "$mining_prediction_rank", record.MiningPredictionRank);
                Bind(command, "$mining_prediction_confidence_plus", record.MiningPredictionConfidencePlus);
                Bind(command, "$mining_prediction_confidence_minus", record.MiningPredictionConfidenceMinus);
                Bind(command, "$status", record.Status);
                Bind(command, "$fetched_at", record.FetchedAt.UtcDateTime);
            },
            cancellationToken);
    }

    public Task UpsertPedigreeAncestorAsync(PedigreeAncestorRecord record, CancellationToken cancellationToken) =>
        ExecuteAsync(
            """
            INSERT INTO pedigree_ancestors (
              horse_id, ancestor_index, ancestor_registration_number, ancestor_name, fetched_at
            ) VALUES (
              $horse_id, $ancestor_index, $ancestor_registration_number, $ancestor_name, $fetched_at
            )
            ON CONFLICT(horse_id, ancestor_index) DO UPDATE SET
              ancestor_registration_number=excluded.ancestor_registration_number,
              ancestor_name=excluded.ancestor_name,
              fetched_at=excluded.fetched_at;
            """,
            command =>
            {
                Bind(command, "$horse_id", record.HorseId);
                Bind(command, "$ancestor_index", record.AncestorIndex);
                Bind(command, "$ancestor_registration_number", record.AncestorRegistrationNumber);
                Bind(command, "$ancestor_name", record.AncestorName);
                Bind(command, "$fetched_at", record.FetchedAt.UtcDateTime);
            },
            cancellationToken);

    public async Task UpsertRacecardAsync(
        IReadOnlyList<RaceRecord> races,
        IReadOnlyList<HorseRecord> horses,
        IReadOnlyList<RacecardSnapshotRecord> snapshots,
        IReadOnlyList<RacecardEntryRecord> entries,
        CancellationToken cancellationToken)
    {
        await using var connection = new SqliteConnection(_connectionString);
        await connection.OpenAsync(cancellationToken);
        await using var transaction = await connection.BeginTransactionAsync(cancellationToken);

        _batchConnection = connection;
        _batchTransaction = (SqliteTransaction)transaction;

        try
        {
            foreach (var race in races)
            {
                await UpsertRaceAsync(race, cancellationToken);
            }

            foreach (var horse in horses)
            {
                await UpsertHorseAsync(horse, cancellationToken);
            }

            foreach (var snapshot in snapshots)
            {
                await UpsertRacecardSnapshotAsync(snapshot, cancellationToken);
            }

            foreach (var entry in entries)
            {
                await UpsertRacecardEntryAsync(entry, cancellationToken);
            }

            await transaction.CommitAsync(cancellationToken);
        }
        finally
        {
            _batchConnection = null;
            _batchTransaction = null;
        }
    }

    private Task UpsertRacecardSnapshotAsync(RacecardSnapshotRecord record, CancellationToken cancellationToken)
    {
        if (!ShouldKeepRaceId(record.RaceId))
        {
            return Task.CompletedTask;
        }

        return ExecuteAsync(
            """
            INSERT INTO racecard_snapshots (
              snapshot_id, race_id, source_dataspec, source_record_types, captured_at,
              jv_from_time, jv_option, status, entry_count, note, created_at, updated_at
            ) VALUES (
              $snapshot_id, $race_id, $source_dataspec, $source_record_types, $captured_at,
              $jv_from_time, $jv_option, $status, $entry_count, $note, $created_at, $updated_at
            )
            ON CONFLICT(snapshot_id) DO UPDATE SET
              race_id=excluded.race_id,
              source_dataspec=excluded.source_dataspec,
              source_record_types=excluded.source_record_types,
              captured_at=excluded.captured_at,
              jv_from_time=excluded.jv_from_time,
              jv_option=excluded.jv_option,
              status=excluded.status,
              entry_count=excluded.entry_count,
              note=excluded.note,
              updated_at=excluded.updated_at;
            """,
            command =>
            {
                Bind(command, "$snapshot_id", record.SnapshotId);
                Bind(command, "$race_id", record.RaceId);
                Bind(command, "$source_dataspec", record.SourceDataspec);
                Bind(command, "$source_record_types", record.SourceRecordTypes);
                Bind(command, "$captured_at", record.CapturedAt.UtcDateTime);
                Bind(command, "$jv_from_time", record.JvFromTime);
                Bind(command, "$jv_option", record.JvOption);
                Bind(command, "$status", record.Status);
                Bind(command, "$entry_count", record.EntryCount);
                Bind(command, "$note", record.Note);
                Bind(command, "$created_at", record.CreatedAt.UtcDateTime);
                Bind(command, "$updated_at", record.UpdatedAt.UtcDateTime);
            },
            cancellationToken);
    }

    private Task UpsertRacecardEntryAsync(RacecardEntryRecord record, CancellationToken cancellationToken)
    {
        if (!ShouldKeepRaceId(record.RaceId))
        {
            return Task.CompletedTask;
        }

        return ExecuteAsync(
            """
            INSERT INTO racecard_entries (
              snapshot_id, race_id, horse_id, frame_no, horse_no, horse_name,
              jockey_name, jockey_code, trainer_name, trainer_code, age, sex_code,
              carried_weight, apprentice_code, blinkers, running_style_code,
              entry_status, raw_status, mining_prediction_time, mining_prediction_rank,
              mining_prediction_confidence_plus, mining_prediction_confidence_minus,
              source_fetched_at, created_at, updated_at
            ) VALUES (
              $snapshot_id, $race_id, $horse_id, $frame_no, $horse_no, $horse_name,
              $jockey_name, $jockey_code, $trainer_name, $trainer_code, $age, $sex_code,
              $carried_weight, $apprentice_code, $blinkers, $running_style_code,
              $entry_status, $raw_status, $mining_prediction_time, $mining_prediction_rank,
              $mining_prediction_confidence_plus, $mining_prediction_confidence_minus,
              $source_fetched_at, $created_at, $updated_at
            )
            ON CONFLICT(snapshot_id, horse_id) DO UPDATE SET
              race_id=excluded.race_id,
              frame_no=excluded.frame_no,
              horse_no=excluded.horse_no,
              horse_name=excluded.horse_name,
              jockey_name=excluded.jockey_name,
              jockey_code=excluded.jockey_code,
              trainer_name=excluded.trainer_name,
              trainer_code=excluded.trainer_code,
              age=excluded.age,
              sex_code=excluded.sex_code,
              carried_weight=excluded.carried_weight,
              apprentice_code=excluded.apprentice_code,
              blinkers=excluded.blinkers,
              running_style_code=excluded.running_style_code,
              entry_status=excluded.entry_status,
              raw_status=excluded.raw_status,
              mining_prediction_time=excluded.mining_prediction_time,
              mining_prediction_rank=excluded.mining_prediction_rank,
              mining_prediction_confidence_plus=excluded.mining_prediction_confidence_plus,
              mining_prediction_confidence_minus=excluded.mining_prediction_confidence_minus,
              source_fetched_at=excluded.source_fetched_at,
              updated_at=excluded.updated_at;
            """,
            command =>
            {
                Bind(command, "$snapshot_id", record.SnapshotId);
                Bind(command, "$race_id", record.RaceId);
                Bind(command, "$horse_id", record.HorseId);
                Bind(command, "$frame_no", record.FrameNo);
                Bind(command, "$horse_no", record.HorseNo);
                Bind(command, "$horse_name", record.HorseName);
                Bind(command, "$jockey_name", record.JockeyName);
                Bind(command, "$jockey_code", record.JockeyCode);
                Bind(command, "$trainer_name", record.TrainerName);
                Bind(command, "$trainer_code", record.TrainerCode);
                Bind(command, "$age", record.Age);
                Bind(command, "$sex_code", record.SexCode);
                Bind(command, "$carried_weight", record.CarriedWeight);
                Bind(command, "$apprentice_code", record.ApprenticeCode);
                Bind(command, "$blinkers", record.Blinkers);
                Bind(command, "$running_style_code", record.RunningStyleCode);
                Bind(command, "$entry_status", record.EntryStatus);
                Bind(command, "$raw_status", record.RawStatus);
                Bind(command, "$mining_prediction_time", record.MiningPredictionTime);
                Bind(command, "$mining_prediction_rank", record.MiningPredictionRank);
                Bind(command, "$mining_prediction_confidence_plus", record.MiningPredictionConfidencePlus);
                Bind(command, "$mining_prediction_confidence_minus", record.MiningPredictionConfidenceMinus);
                Bind(command, "$source_fetched_at", record.SourceFetchedAt.UtcDateTime);
                Bind(command, "$created_at", record.CreatedAt.UtcDateTime);
                Bind(command, "$updated_at", record.UpdatedAt.UtcDateTime);
            },
            cancellationToken);
    }

    public Task UpsertResultAsync(ResultRecord record, CancellationToken cancellationToken)
    {
        if (!ShouldKeepRaceId(record.RaceId))
        {
            return Task.CompletedTask;
        }

        return ExecuteAsync(
            """
            INSERT INTO results (
              race_id, horse_id, finish_position, finish_time, margin, corner_order,
              last3f, popularity, win_odds, payout_status, fetched_at
            ) VALUES (
              $race_id, $horse_id, $finish_position, $finish_time, $margin, $corner_order,
              $last3f, $popularity, $win_odds, $payout_status, $fetched_at
            )
            ON CONFLICT(race_id, horse_id) DO UPDATE SET
              finish_position=excluded.finish_position,
              finish_time=excluded.finish_time,
              margin=excluded.margin,
              corner_order=excluded.corner_order,
              last3f=excluded.last3f,
              popularity=excluded.popularity,
              win_odds=excluded.win_odds,
              payout_status=excluded.payout_status,
              fetched_at=excluded.fetched_at;
            """,
            command =>
            {
                Bind(command, "$race_id", record.RaceId);
                Bind(command, "$horse_id", record.HorseId);
                Bind(command, "$finish_position", record.FinishPosition);
                Bind(command, "$finish_time", record.FinishTime);
                Bind(command, "$margin", record.Margin);
                Bind(command, "$corner_order", record.CornerOrder);
                Bind(command, "$last3f", record.Last3F);
                Bind(command, "$popularity", record.Popularity);
                Bind(command, "$win_odds", record.WinOdds);
                Bind(command, "$payout_status", record.PayoutStatus);
                Bind(command, "$fetched_at", record.FetchedAt.UtcDateTime);
            },
            cancellationToken);
    }

    public Task UpsertBodyWeightAsync(BodyWeightRecord record, CancellationToken cancellationToken)
    {
        if (!ShouldKeepRaceId(record.RaceId))
        {
            return Task.CompletedTask;
        }

        return ExecuteAsync(
            """
            INSERT INTO body_weights (race_id, horse_id, horse_no, horse_name, body_weight, body_weight_diff, fetched_at)
            VALUES ($race_id, $horse_id, $horse_no, $horse_name, $body_weight, $body_weight_diff, $fetched_at)
            ON CONFLICT(race_id, horse_no) DO UPDATE SET
              horse_id=excluded.horse_id,
              horse_name=excluded.horse_name,
              body_weight=excluded.body_weight,
              body_weight_diff=excluded.body_weight_diff,
              fetched_at=excluded.fetched_at;
            """,
            command =>
            {
                Bind(command, "$race_id", record.RaceId);
                Bind(command, "$horse_id", record.HorseId);
                Bind(command, "$horse_no", record.HorseNo);
                Bind(command, "$horse_name", record.HorseName);
                Bind(command, "$body_weight", record.BodyWeight);
                Bind(command, "$body_weight_diff", record.BodyWeightDiff);
                Bind(command, "$fetched_at", record.FetchedAt.UtcDateTime);
            },
            cancellationToken);
    }

    public Task UpsertWorkoutAsync(WorkoutRecord record, CancellationToken cancellationToken) =>
        ExecuteAsync(
            """
            INSERT INTO workouts (
              training_type, horse_id, training_date, training_time, training_center, course, course_around,
              total_10f, lap_10f, total_9f, lap_9f, total_8f, lap_8f, total_7f, lap_7f,
              total_6f, lap_6f, total_5f, lap_5f, total_4f, lap_4f, total_3f, lap_3f,
              total_2f, lap_2f, lap_1f, fetched_at
            ) VALUES (
              $training_type, $horse_id, $training_date, $training_time, $training_center, $course, $course_around,
              $total_10f, $lap_10f, $total_9f, $lap_9f, $total_8f, $lap_8f, $total_7f, $lap_7f,
              $total_6f, $lap_6f, $total_5f, $lap_5f, $total_4f, $lap_4f, $total_3f, $lap_3f,
              $total_2f, $lap_2f, $lap_1f, $fetched_at
            )
            ON CONFLICT(training_type, horse_id, training_date, training_time) DO UPDATE SET
              training_center=excluded.training_center,
              course=excluded.course,
              course_around=excluded.course_around,
              total_10f=excluded.total_10f,
              lap_10f=excluded.lap_10f,
              total_9f=excluded.total_9f,
              lap_9f=excluded.lap_9f,
              total_8f=excluded.total_8f,
              lap_8f=excluded.lap_8f,
              total_7f=excluded.total_7f,
              lap_7f=excluded.lap_7f,
              total_6f=excluded.total_6f,
              lap_6f=excluded.lap_6f,
              total_5f=excluded.total_5f,
              lap_5f=excluded.lap_5f,
              total_4f=excluded.total_4f,
              lap_4f=excluded.lap_4f,
              total_3f=excluded.total_3f,
              lap_3f=excluded.lap_3f,
              total_2f=excluded.total_2f,
              lap_2f=excluded.lap_2f,
              lap_1f=excluded.lap_1f,
              fetched_at=excluded.fetched_at;
            """,
            command =>
            {
                Bind(command, "$training_type", record.TrainingType);
                Bind(command, "$horse_id", record.HorseId);
                Bind(command, "$training_date", record.TrainingDate.ToString("yyyy-MM-dd"));
                Bind(command, "$training_time", record.TrainingTime);
                Bind(command, "$training_center", record.TrainingCenter);
                Bind(command, "$course", record.Course);
                Bind(command, "$course_around", record.CourseAround);
                Bind(command, "$total_10f", record.Total10F);
                Bind(command, "$lap_10f", record.Lap10F);
                Bind(command, "$total_9f", record.Total9F);
                Bind(command, "$lap_9f", record.Lap9F);
                Bind(command, "$total_8f", record.Total8F);
                Bind(command, "$lap_8f", record.Lap8F);
                Bind(command, "$total_7f", record.Total7F);
                Bind(command, "$lap_7f", record.Lap7F);
                Bind(command, "$total_6f", record.Total6F);
                Bind(command, "$lap_6f", record.Lap6F);
                Bind(command, "$total_5f", record.Total5F);
                Bind(command, "$lap_5f", record.Lap5F);
                Bind(command, "$total_4f", record.Total4F);
                Bind(command, "$lap_4f", record.Lap4F);
                Bind(command, "$total_3f", record.Total3F);
                Bind(command, "$lap_3f", record.Lap3F);
                Bind(command, "$total_2f", record.Total2F);
                Bind(command, "$lap_2f", record.Lap2F);
                Bind(command, "$lap_1f", record.Lap1F);
                Bind(command, "$fetched_at", record.FetchedAt.UtcDateTime);
            },
            cancellationToken);

    public Task InsertOddsAsync(OddsSnapshotRecord record, CancellationToken cancellationToken)
    {
        if (!ShouldKeepRaceId(record.RaceId))
        {
            return Task.CompletedTask;
        }

        return ExecuteAsync(
            """
            INSERT OR REPLACE INTO odds_snapshots (
              bet_type, race_id, selection_key, horse_id, horse_id_1, horse_id_2, horse_id_3,
              win_odds, place_odds_min, place_odds_max, odds, captured_at
            ) VALUES (
              $bet_type, $race_id, $selection_key, $horse_id, $horse_id_1, $horse_id_2, $horse_id_3,
              $win_odds, $place_odds_min, $place_odds_max, $odds, $captured_at
            );
            """,
            command =>
            {
                Bind(command, "$bet_type", record.BetType);
                Bind(command, "$race_id", record.RaceId);
                Bind(command, "$selection_key", record.SelectionKey);
                Bind(command, "$horse_id", record.HorseId);
                Bind(command, "$horse_id_1", record.HorseId1);
                Bind(command, "$horse_id_2", record.HorseId2);
                Bind(command, "$horse_id_3", record.HorseId3);
                Bind(command, "$win_odds", record.WinOdds);
                Bind(command, "$place_odds_min", record.PlaceOddsMin);
                Bind(command, "$place_odds_max", record.PlaceOddsMax);
                Bind(command, "$odds", record.Odds);
                Bind(command, "$captured_at", record.CapturedAt.UtcDateTime);
            },
            cancellationToken);
    }

    public async Task UpsertQuickResultsAsync(
        IReadOnlyList<QuickResultSnapshotRecord> snapshots,
        IReadOnlyList<QuickResultRunnerRecord> runners,
        IReadOnlyList<QuickResultPayoutRecord> payouts,
        CancellationToken cancellationToken)
    {
        await using var connection = new SqliteConnection(_connectionString);
        await connection.OpenAsync(cancellationToken);
        await using var transaction = await connection.BeginTransactionAsync(cancellationToken);

        _batchConnection = connection;
        _batchTransaction = (SqliteTransaction)transaction;

        try
        {
            foreach (var snapshot in snapshots)
            {
                await UpsertQuickResultSnapshotAsync(snapshot, cancellationToken);
            }

            foreach (var runner in runners)
            {
                await UpsertQuickResultRunnerAsync(runner, cancellationToken);
            }

            foreach (var payout in payouts)
            {
                await UpsertQuickResultPayoutAsync(payout, cancellationToken);
            }

            await transaction.CommitAsync(cancellationToken);
        }
        finally
        {
            _batchConnection = null;
            _batchTransaction = null;
        }
    }

    private Task UpsertQuickResultSnapshotAsync(QuickResultSnapshotRecord record, CancellationToken cancellationToken)
    {
        if (!ShouldKeepRaceId(record.RaceId))
        {
            return Task.CompletedTask;
        }

        return ExecuteAsync(
            """
            INSERT INTO quick_result_snapshots (
              quick_result_snapshot_id, race_id, source_name, source_url, captured_at,
              status, note, raw_payload_json, created_at, updated_at
            ) VALUES (
              $quick_result_snapshot_id, $race_id, $source_name, $source_url, $captured_at,
              $status, $note, $raw_payload_json, $created_at, $updated_at
            )
            ON CONFLICT(quick_result_snapshot_id) DO UPDATE SET
              race_id=excluded.race_id,
              source_name=excluded.source_name,
              source_url=excluded.source_url,
              captured_at=excluded.captured_at,
              status=excluded.status,
              note=excluded.note,
              raw_payload_json=excluded.raw_payload_json,
              updated_at=excluded.updated_at;
            """,
            command =>
            {
                Bind(command, "$quick_result_snapshot_id", record.QuickResultSnapshotId);
                Bind(command, "$race_id", record.RaceId);
                Bind(command, "$source_name", record.SourceName);
                Bind(command, "$source_url", record.SourceUrl);
                Bind(command, "$captured_at", record.CapturedAt.UtcDateTime);
                Bind(command, "$status", record.Status);
                Bind(command, "$note", record.Note);
                Bind(command, "$raw_payload_json", record.RawPayloadJson);
                Bind(command, "$created_at", record.CreatedAt.UtcDateTime);
                Bind(command, "$updated_at", record.UpdatedAt.UtcDateTime);
            },
            cancellationToken);
    }

    private Task UpsertQuickResultRunnerAsync(QuickResultRunnerRecord record, CancellationToken cancellationToken)
    {
        if (!ShouldKeepRaceId(record.RaceId))
        {
            return Task.CompletedTask;
        }

        return ExecuteAsync(
            """
            INSERT INTO quick_result_runners (
              quick_result_snapshot_id, race_id, horse_id, horse_no, horse_name,
              finish_position, finish_position_raw, popularity, win_odds, status, created_at
            ) VALUES (
              $quick_result_snapshot_id, $race_id, $horse_id, $horse_no, $horse_name,
              $finish_position, $finish_position_raw, $popularity, $win_odds, $status, $created_at
            )
            ON CONFLICT(quick_result_snapshot_id, race_id, horse_no) DO UPDATE SET
              horse_id=excluded.horse_id,
              horse_name=excluded.horse_name,
              finish_position=excluded.finish_position,
              finish_position_raw=excluded.finish_position_raw,
              popularity=excluded.popularity,
              win_odds=excluded.win_odds,
              status=excluded.status,
              created_at=excluded.created_at;
            """,
            command =>
            {
                Bind(command, "$quick_result_snapshot_id", record.QuickResultSnapshotId);
                Bind(command, "$race_id", record.RaceId);
                Bind(command, "$horse_id", record.HorseId);
                Bind(command, "$horse_no", record.HorseNo);
                Bind(command, "$horse_name", record.HorseName);
                Bind(command, "$finish_position", record.FinishPosition);
                Bind(command, "$finish_position_raw", record.FinishPositionRaw);
                Bind(command, "$popularity", record.Popularity);
                Bind(command, "$win_odds", record.WinOdds);
                Bind(command, "$status", record.Status);
                Bind(command, "$created_at", record.CreatedAt.UtcDateTime);
            },
            cancellationToken);
    }

    private Task UpsertQuickResultPayoutAsync(QuickResultPayoutRecord record, CancellationToken cancellationToken)
    {
        if (!ShouldKeepRaceId(record.RaceId))
        {
            return Task.CompletedTask;
        }

        return ExecuteAsync(
            """
            INSERT INTO quick_result_payouts (
              quick_result_snapshot_id, race_id, bet_type, selection_key, payout, popularity, created_at
            ) VALUES (
              $quick_result_snapshot_id, $race_id, $bet_type, $selection_key, $payout, $popularity, $created_at
            )
            ON CONFLICT(quick_result_snapshot_id, race_id, bet_type, selection_key) DO UPDATE SET
              payout=excluded.payout,
              popularity=excluded.popularity,
              created_at=excluded.created_at;
            """,
            command =>
            {
                Bind(command, "$quick_result_snapshot_id", record.QuickResultSnapshotId);
                Bind(command, "$race_id", record.RaceId);
                Bind(command, "$bet_type", record.BetType);
                Bind(command, "$selection_key", record.SelectionKey);
                Bind(command, "$payout", record.Payout);
                Bind(command, "$popularity", record.Popularity);
                Bind(command, "$created_at", record.CreatedAt.UtcDateTime);
            },
            cancellationToken);
    }

    public Task UpsertPayoutAsync(PayoutRecord record, CancellationToken cancellationToken)
    {
        if (!ShouldKeepRaceId(record.RaceId))
        {
            return Task.CompletedTask;
        }

        return ExecuteAsync(
            """
            INSERT INTO payouts (bet_type, race_id, selection_key, payout, fetched_at)
            VALUES ($bet_type, $race_id, $selection_key, $payout, $fetched_at)
            ON CONFLICT(bet_type, race_id, selection_key) DO UPDATE SET
              payout=excluded.payout,
              fetched_at=excluded.fetched_at;
            """,
            command =>
            {
                Bind(command, "$bet_type", record.BetType);
                Bind(command, "$race_id", record.RaceId);
                Bind(command, "$selection_key", record.SelectionKey);
                Bind(command, "$payout", record.Payout);
                Bind(command, "$fetched_at", record.FetchedAt.UtcDateTime);
            },
            cancellationToken);
    }

    public async Task PruneBeforeYearAsync(int minRaceYear, CancellationToken cancellationToken)
    {
        await using var connection = new SqliteConnection(_connectionString);
        await connection.OpenAsync(cancellationToken);

        var statements = new[]
        {
            "DELETE FROM payouts WHERE CAST(substr(race_id, 1, 4) AS INTEGER) < $min_year;",
            "DELETE FROM body_weights WHERE CAST(substr(race_id, 1, 4) AS INTEGER) < $min_year;",
            "DELETE FROM workouts WHERE CAST(substr(training_date, 1, 4) AS INTEGER) < $min_year;",
            "DELETE FROM race_laps WHERE CAST(substr(race_id, 1, 4) AS INTEGER) < $min_year;",
            "DELETE FROM race_pace_metrics WHERE CAST(substr(race_id, 1, 4) AS INTEGER) < $min_year;",
            "DELETE FROM results WHERE CAST(substr(race_id, 1, 4) AS INTEGER) < $min_year;",
            "DELETE FROM entries WHERE CAST(substr(race_id, 1, 4) AS INTEGER) < $min_year;",
            "DELETE FROM races WHERE CAST(substr(race_id, 1, 4) AS INTEGER) < $min_year;",
            """
            DELETE FROM pedigree_ancestors
            WHERE horse_id NOT IN (
              SELECT DISTINCT horse_id FROM entries WHERE horse_id IS NOT NULL
              UNION
              SELECT DISTINCT horse_id FROM results WHERE horse_id IS NOT NULL
              UNION
              SELECT DISTINCT horse_id FROM body_weights WHERE horse_id IS NOT NULL
              UNION
              SELECT DISTINCT horse_id FROM workouts WHERE horse_id IS NOT NULL
            );
            """,
            """
            DELETE FROM horses
            WHERE horse_id NOT IN (
              SELECT DISTINCT horse_id FROM entries WHERE horse_id IS NOT NULL
              UNION
              SELECT DISTINCT horse_id FROM results WHERE horse_id IS NOT NULL
              UNION
              SELECT DISTINCT horse_id FROM body_weights WHERE horse_id IS NOT NULL
              UNION
              SELECT DISTINCT horse_id FROM workouts WHERE horse_id IS NOT NULL
            );
            """,
            "VACUUM;"
        };

        foreach (var sql in statements)
        {
            await using var command = connection.CreateCommand();
            command.CommandText = sql;
            if (sql.Contains("$min_year", StringComparison.Ordinal))
            {
                Bind(command, "$min_year", minRaceYear);
            }

            await command.ExecuteNonQueryAsync(cancellationToken);
        }
    }

    public Task VacuumAsync(CancellationToken cancellationToken) =>
        ExecuteNonQueryAsync("VACUUM;", cancellationToken);

    private async Task ExecuteNonQueryAsync(string sql, CancellationToken cancellationToken)
    {
        await using var connection = new SqliteConnection(_connectionString);
        await connection.OpenAsync(cancellationToken);
        await using var command = connection.CreateCommand();
        command.CommandText = sql;
        await command.ExecuteNonQueryAsync(cancellationToken);
    }

    private async Task ExecuteAsync(string sql, Action<SqliteCommand> bind, CancellationToken cancellationToken)
    {
        if (_batchConnection is not null)
        {
            await using var batchCommand = _batchConnection.CreateCommand();
            batchCommand.Transaction = _batchTransaction;
            batchCommand.CommandText = sql;
            bind(batchCommand);
            await batchCommand.ExecuteNonQueryAsync(cancellationToken);
            return;
        }

        await using var connection = new SqliteConnection(_connectionString);
        await connection.OpenAsync(cancellationToken);
        await using var command = connection.CreateCommand();
        command.CommandText = sql;
        bind(command);
        await command.ExecuteNonQueryAsync(cancellationToken);
    }

    private static void Bind(SqliteCommand command, string name, object? value)
    {
        command.Parameters.AddWithValue(name, value ?? DBNull.Value);
    }

    private bool ShouldKeepRaceId(string raceId)
    {
        if (string.IsNullOrWhiteSpace(raceId) || raceId.Length < 4)
        {
            return false;
        }

        return int.TryParse(raceId[..4], out var year) && year >= _minRaceYear;
    }
}
