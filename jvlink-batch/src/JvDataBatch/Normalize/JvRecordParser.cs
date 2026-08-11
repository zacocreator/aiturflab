using JvDataBatch.Domain;
using JvDataBatch.JvLink.Models;
using System.Text;

namespace JvDataBatch.Normalize;

public sealed class JvRecordParser
{
    private static readonly Encoding ShiftJis = Encoding.GetEncoding(932);
    private static readonly Encoding Windows1252 = Encoding.GetEncoding(1252);
    private static int _dumpCount;

    public NormalizedRecordBatch Parse(string dataspec, byte[] buffer)
        => ParseText(dataspec, ShiftJis.GetString(buffer));

    public NormalizedRecordBatch ParseText(string dataspec, string rawText)
    {
        var text = DecodeByteLikeText(rawText);
        DumpTextSample(dataspec, rawText, text);
        if (text.Length < 2)
        {
            return new NormalizedRecordBatch();
        }

        var recordSpec = text[..2];
        return recordSpec switch
        {
            "RA" => ParseRace(text),
            "SE" => ParseRaceEntry(text),
            "UM" => ParseHorse(text),
            "HC" => ParseHanroWorkout(text),
            "WH" => ParseBodyWeight(text),
            "WC" => ParseWoodWorkout(text),
            "O1" => ParseOddsO1(text),
            "O2" => ParseOddsO2(text),
            "O5" => ParseOddsO5(text),
            "O6" => ParseOddsO6(text),
            "HR" => ParsePayout(text),
            _ => new NormalizedRecordBatch(),
        };
    }

    private static NormalizedRecordBatch ParseRace(string text)
    {
        var record = new JVData_Struct.JV_RA_RACE();
        record.SetDataB(ref text);
        var raceId = MakeRaceId(record.id);
        var fetchedAt = DateTimeOffset.UtcNow;
        return new NormalizedRecordBatch
        {
            Races = [new RaceRecord(
                raceId,
                ParseRaceDate(record.id),
                Clean(record.id.JyoCD),
                MapCourseName(record.id.JyoCD),
                ParseInt(record.id.RaceNum),
                FirstNonEmpty(record.RaceInfo.Hondai, record.RaceInfo.Ryakusyo10, "UNKNOWN RACE"),
                ParseInt(record.Kyori),
                Clean(record.TrackCD),
                Clean(record.CourseKubunCD),
                Clean(record.TenkoBaba.TenkoCD),
                FirstNonEmpty(Clean(record.TenkoBaba.SibaBabaCD), Clean(record.TenkoBaba.DirtBabaCD)),
                FirstNonEmpty(
                    MapRaceConditionName(record.JyokenInfo.JyokenCD),
                    Clean(record.JyokenName),
                    MapRaceKindName(record.JyokenInfo.SyubetuCD)),
                ParseHm(record.HassoTime),
                ParseInt(record.SyussoTosu),
                fetchedAt)],
            RaceLaps = BuildRaceLaps(raceId, record.LapTime, fetchedAt),
            RacePaceMetrics = [new RacePaceMetricRecord(
                raceId,
                ParsePositiveDecimalNullable(record.HaronTimeS3, scale: 10),
                ParsePositiveDecimalNullable(record.HaronTimeS4, scale: 10),
                ParsePositiveDecimalNullable(record.HaronTimeL3, scale: 10),
                ParsePositiveDecimalNullable(record.HaronTimeL4, scale: 10),
                fetchedAt)]
        };
    }

    private static NormalizedRecordBatch ParseRaceEntry(string text)
    {
        var record = new JVData_Struct.JV_SE_RACE_UMA();
        record.SetDataB(ref text);

        var raceId = MakeRaceId(record.id);
        var horseId = Clean(record.KettoNum);
        var fetchedAt = DateTimeOffset.UtcNow;
        var bodyWeight = ParseIntNullable(record.BaTaijyu);
        var bodyWeightDiff = ParseSignedWeight(record.ZogenFugo, record.ZogenSa);

        var entry = new EntryRecord(
            raceId,
            horseId,
            ParseInt(record.Wakuban),
            ParseInt(record.Umaban),
            FirstNonEmpty(Clean(record.KisyuRyakusyo), Clean(record.KisyuCode)),
            Clean(record.KisyuCode),
            Clean(record.ChokyosiRyakusyo),
            Clean(record.ChokyosiCode),
            ParseIntNullable(record.Barei),
            Clean(record.SexCD),
            ParseDecimal(record.Futan, scale: 1),
            bodyWeight,
            bodyWeightDiff,
            Clean(record.MinaraiCD),
            Clean(record.Blinker),
            Clean(record.KyakusituKubun),
            ParseTime(record.DMTime),
            ParsePositiveIntNullable(record.DMJyuni),
            ParseDecimalNullable(record.DMGosaP, scale: 10),
            ParseDecimalNullable(record.DMGosaM, scale: 10),
            Clean(record.IJyoCD),
            fetchedAt);

        var horse = new HorseRecord(
            horseId,
            FirstNonEmpty(Clean(record.Bamei), horseId),
            Clean(record.SexCD),
            null,
            Clean(record.ChokyosiRyakusyo),
            Clean(record.BanusiName),
            null,
            null,
            null,
            null,
            fetchedAt);

        var finishPosition = ParsePositiveIntNullable(record.KakuteiJyuni);
        var popularity = ParsePositiveIntNullable(record.Ninki);
        var winOdds = ParsePositiveDecimalNullable(record.Odds, scale: 10);
        var finishTime = ParseTime(record.Time);
        var margin = ParseDecimalNullable(record.TimeDiff, scale: 10);
        var cornerOrder = JoinNonEmpty("-", record.Jyuni1c, record.Jyuni2c, record.Jyuni3c, record.Jyuni4c);
        var last3F = ParsePositiveDecimalNullable(record.HaronTimeL3, scale: 10);

        var result = new ResultRecord(
            raceId,
            horseId,
            finishPosition,
            finishTime,
            margin,
            cornerOrder,
            last3F,
            popularity,
            winOdds,
            Clean(record.IJyoCD),
            fetchedAt);

        var weights = bodyWeight.HasValue
            ? new[]
            {
                new BodyWeightRecord(raceId, horseId, ParseInt(record.Umaban), Clean(record.Bamei), bodyWeight.Value, bodyWeightDiff ?? 0, fetchedAt),
            }
            : Array.Empty<BodyWeightRecord>();

        return new NormalizedRecordBatch
        {
            Horses = [horse],
            Entries = [entry],
            Results = HasResultData(result) ? [result] : Array.Empty<ResultRecord>(),
            BodyWeights = weights,
        };
    }

    private static NormalizedRecordBatch ParseHorse(string text)
    {
        var record = new JVData_Struct.JV_UM_UMA();
        record.SetDataB(ref text);
        var horseId = Clean(record.KettoNum);
        var fetchedAt = DateTimeOffset.UtcNow;

        return new NormalizedRecordBatch
        {
            Horses =
            [
                new HorseRecord(
                    horseId,
                    FirstNonEmpty(Clean(record.Bamei), horseId),
                    Clean(record.SexCD),
                    ParseIntNullable(record.BirthDate.Year),
                    Clean(record.ChokyosiRyakusyo),
                    Clean(record.BanusiName),
                    Clean(record.BreederName),
                    record.Ketto3Info.Length > 0 ? Clean(record.Ketto3Info[0].Bamei) : null,
                    record.Ketto3Info.Length > 1 ? Clean(record.Ketto3Info[1].Bamei) : null,
                    record.Ketto3Info.Length > 2 ? Clean(record.Ketto3Info[2].Bamei) : null,
                    fetchedAt),
            ],
            PedigreeAncestors = record.Ketto3Info
                .Select((item, index) => new PedigreeAncestorRecord(
                    horseId,
                    index + 1,
                    Clean(item.HansyokuNum),
                    Clean(item.Bamei),
                    fetchedAt))
                .Where(item => !string.IsNullOrWhiteSpace(item.AncestorRegistrationNumber) || !string.IsNullOrWhiteSpace(item.AncestorName))
                .ToArray(),
        };
    }

    private static NormalizedRecordBatch ParseHanroWorkout(string text)
    {
        var record = new JVData_Struct.JV_HC_HANRO();
        record.SetDataB(ref text);

        return new NormalizedRecordBatch
        {
            Workouts =
            [
                new WorkoutRecord(
                    "HANRO",
                    Clean(record.KettoNum),
                    ParseDate(record.ChokyoDate),
                    ParseTrainingTime(record.ChokyoTime),
                    MapTrainingCenter(record.TresenKubun),
                    null,
                    null,
                    null,
                    null,
                    null,
                    null,
                    null,
                    null,
                    null,
                    null,
                    null,
                    null,
                    null,
                    null,
                    ParseDecimalNullable(record.HaronTime4, scale: 10),
                    ParseDecimalNullable(record.LapTime4, scale: 10),
                    ParseDecimalNullable(record.HaronTime3, scale: 10),
                    ParseDecimalNullable(record.LapTime3, scale: 10),
                    ParseDecimalNullable(record.HaronTime2, scale: 10),
                    ParseDecimalNullable(record.LapTime2, scale: 10),
                    ParseDecimalNullable(record.LapTime1, scale: 10),
                    DateTimeOffset.UtcNow),
            ]
        };
    }

    private static NormalizedRecordBatch ParseWoodWorkout(string text)
    {
        var record = new JVData_Struct.JV_WC_WOOD();
        record.SetDataB(ref text);

        return new NormalizedRecordBatch
        {
            Workouts =
            [
                new WorkoutRecord(
                    "WOOD",
                    Clean(record.KettoNum),
                    ParseDate(record.ChokyoDate),
                    ParseTrainingTime(record.ChokyoTime),
                    MapTrainingCenter(record.TresenKubun),
                    Clean(record.Course),
                    Clean(record.BabaAround),
                    ParseDecimalNullable(record.HaronTime10, scale: 10),
                    ParseDecimalNullable(record.LapTime10, scale: 10),
                    ParseDecimalNullable(record.HaronTime9, scale: 10),
                    ParseDecimalNullable(record.LapTime9, scale: 10),
                    ParseDecimalNullable(record.HaronTime8, scale: 10),
                    ParseDecimalNullable(record.LapTime8, scale: 10),
                    ParseDecimalNullable(record.HaronTime7, scale: 10),
                    ParseDecimalNullable(record.LapTime7, scale: 10),
                    ParseDecimalNullable(record.HaronTime6, scale: 10),
                    ParseDecimalNullable(record.LapTime6, scale: 10),
                    ParseDecimalNullable(record.HaronTime5, scale: 10),
                    ParseDecimalNullable(record.LapTime5, scale: 10),
                    ParseDecimalNullable(record.HaronTime4, scale: 10),
                    ParseDecimalNullable(record.LapTime4, scale: 10),
                    ParseDecimalNullable(record.HaronTime3, scale: 10),
                    ParseDecimalNullable(record.LapTime3, scale: 10),
                    ParseDecimalNullable(record.HaronTime2, scale: 10),
                    ParseDecimalNullable(record.LapTime2, scale: 10),
                    ParseDecimalNullable(record.LapTime1, scale: 10),
                    DateTimeOffset.UtcNow),
            ]
        };
    }

    private static NormalizedRecordBatch ParseBodyWeight(string text)
    {
        var record = new JVData_Struct.JV_WH_BATAIJYU();
        record.SetDataB(ref text);
        var raceId = MakeRaceId(record.id);
        var capturedAt = ParseCapturedAt(record.id.Year, record.HappyoTime);

        var weights = record.BataijyuInfo
            .Where(item => !string.IsNullOrWhiteSpace(item.Umaban))
            .Select(item => new BodyWeightRecord(
                raceId,
                null,
                ParseInt(item.Umaban),
                Clean(item.Bamei),
                ParseInt(item.BaTaijyu),
                ParseSignedWeight(item.ZogenFugo, item.ZogenSa) ?? 0,
                capturedAt))
            .ToArray();

        return new NormalizedRecordBatch { BodyWeights = weights };
    }

    private static NormalizedRecordBatch ParseOddsO1(string text)
    {
        var record = new JVData_Struct.JV_O1_ODDS_TANFUKUWAKU();
        record.SetDataB(ref text);
        var raceId = MakeRaceId(record.id);
        var capturedAt = ParseCapturedAt(record.id.Year, record.HappyoTime);
        var odds = new List<OddsSnapshotRecord>();

        foreach (var item in record.OddsTansyoInfo.Where(item => !string.IsNullOrWhiteSpace(item.Umaban)))
        {
            odds.Add(new OddsSnapshotRecord(
                "WIN",
                raceId,
                Clean(item.Umaban),
                null,
                null,
                null,
                null,
                ParseDecimalNullable(item.Odds, scale: 10),
                null,
                null,
                null,
                capturedAt));
        }

        foreach (var item in record.OddsFukusyoInfo.Where(item => !string.IsNullOrWhiteSpace(item.Umaban)))
        {
            odds.Add(new OddsSnapshotRecord(
                "PLACE",
                raceId,
                Clean(item.Umaban),
                null,
                null,
                null,
                null,
                null,
                ParseDecimalNullable(item.OddsLow, scale: 10),
                ParseDecimalNullable(item.OddsHigh, scale: 10),
                null,
                capturedAt));
        }

        return new NormalizedRecordBatch { OddsSnapshots = odds };
    }

    private static NormalizedRecordBatch ParseOddsO2(string text)
    {
        var record = new JVData_Struct.JV_O2_ODDS_UMAREN();
        record.SetDataB(ref text);
        return new NormalizedRecordBatch
        {
            OddsSnapshots = record.OddsUmarenInfo
                .Where(item => !string.IsNullOrWhiteSpace(item.Kumi))
                .Select(item => new OddsSnapshotRecord(
                    "QUINELLA",
                    MakeRaceId(record.id),
                    NormalizeCombination(item.Kumi, 2),
                    null,
                    null,
                    null,
                    null,
                    null,
                    null,
                    null,
                    ParseDecimalNullable(item.Odds, scale: 10),
                    ParseCapturedAt(record.id.Year, record.HappyoTime)))
                .ToArray()
        };
    }

    private static NormalizedRecordBatch ParseOddsO5(string text)
    {
        var record = new JVData_Struct.JV_O5_ODDS_SANREN();
        record.SetDataB(ref text);
        return new NormalizedRecordBatch
        {
            OddsSnapshots = record.OddsSanrenInfo
                .Where(item => !string.IsNullOrWhiteSpace(item.Kumi))
                .Select(item => new OddsSnapshotRecord(
                    "TRIO",
                    MakeRaceId(record.id),
                    NormalizeCombination(item.Kumi, 3),
                    null,
                    null,
                    null,
                    null,
                    null,
                    null,
                    null,
                    ParseDecimalNullable(item.Odds, scale: 10),
                    ParseCapturedAt(record.id.Year, record.HappyoTime)))
                .ToArray()
        };
    }

    private static NormalizedRecordBatch ParseOddsO6(string text)
    {
        var record = new JVData_Struct.JV_O6_ODDS_SANRENTAN();
        record.SetDataB(ref text);
        return new NormalizedRecordBatch
        {
            OddsSnapshots = record.OddsSanrentanInfo
                .Where(item => !string.IsNullOrWhiteSpace(item.Kumi))
                .Select(item => new OddsSnapshotRecord(
                    "TRIFECTA",
                    MakeRaceId(record.id),
                    NormalizeCombination(item.Kumi, 3),
                    null,
                    null,
                    null,
                    null,
                    null,
                    null,
                    null,
                    ParseDecimalNullable(item.Odds, scale: 10),
                    ParseCapturedAt(record.id.Year, record.HappyoTime)))
                .ToArray()
        };
    }

    private static NormalizedRecordBatch ParsePayout(string text)
    {
        var record = new JVData_Struct.JV_HR_PAY();
        record.SetDataB(ref text);
        var raceId = MakeRaceId(record.id);
        var fetchedAt = DateTimeOffset.UtcNow;
        var payouts = new List<PayoutRecord>();

        payouts.AddRange(record.PayTansyo.Where(item => HasPayout(item.Pay)).Select(item => new PayoutRecord("WIN", raceId, Clean(item.Umaban), ParseInt(item.Pay), fetchedAt)));
        payouts.AddRange(record.PayFukusyo.Where(item => HasPayout(item.Pay)).Select(item => new PayoutRecord("PLACE", raceId, Clean(item.Umaban), ParseInt(item.Pay), fetchedAt)));
        payouts.AddRange(record.PayUmaren.Where(item => HasPayout(item.Pay)).Select(item => new PayoutRecord("QUINELLA", raceId, NormalizeCombination(item.Kumi, 2), ParseInt(item.Pay), fetchedAt)));
        payouts.AddRange(record.PaySanrenpuku.Where(item => HasPayout(item.Pay)).Select(item => new PayoutRecord("TRIO", raceId, NormalizeCombination(item.Kumi, 3), ParseInt(item.Pay), fetchedAt)));
        payouts.AddRange(record.PayUmatan.Where(item => HasPayout(item.Pay)).Select(item => new PayoutRecord("EXACTA", raceId, NormalizeCombination(item.Kumi, 2), ParseInt(item.Pay), fetchedAt)));
        payouts.AddRange(record.PaySanrentan.Where(item => HasPayout(item.Pay)).Select(item => new PayoutRecord("TRIFECTA", raceId, NormalizeCombination(item.Kumi, 3), ParseInt(item.Pay), fetchedAt)));

        return new NormalizedRecordBatch { Payouts = payouts };
    }

    private static string MakeRaceId(JVData_Struct.RACE_ID id) =>
        $"{Clean(id.Year)}{Clean(id.MonthDay)}{Clean(id.JyoCD)}{Clean(id.Kaiji)}{Clean(id.Nichiji)}{Clean(id.RaceNum)}";

    private static IReadOnlyList<RaceLapRecord> BuildRaceLaps(
        string raceId,
        IEnumerable<string>? rawLapTimes,
        DateTimeOffset fetchedAt)
    {
        if (rawLapTimes is null)
        {
            return Array.Empty<RaceLapRecord>();
        }

        var records = new List<RaceLapRecord>();
        var lapIndex = 1;
        foreach (var rawLapTime in rawLapTimes)
        {
            var lapTime = ParsePositiveDecimalNullable(rawLapTime, scale: 10);
            if (lapTime.HasValue)
            {
                records.Add(new RaceLapRecord(raceId, lapIndex, lapTime.Value, fetchedAt));
            }

            lapIndex++;
        }

        return records;
    }

    private static DateOnly ParseRaceDate(JVData_Struct.RACE_ID id)
    {
        var year = ParseYear(id.Year);
        var monthDay = Clean(id.MonthDay).PadLeft(4, '0');
        var month = Clamp(ParseInt(monthDay[..2]), 1, 12);
        var day = Clamp(ParseInt(monthDay[2..]), 1, DateTime.DaysInMonth(year, month));
        return new DateOnly(year, month, day);
    }

    private static DateTimeOffset ParseCapturedAt(string year, JVData_Struct.MDHM mdhm)
    {
        var normalizedYear = ParseYear(year);
        var month = Clamp(ParseInt(mdhm.Month), 1, 12);
        var day = Clamp(ParseInt(mdhm.Day), 1, DateTime.DaysInMonth(normalizedYear, month));
        var hour = Clamp(ParseInt(mdhm.Hour), 0, 23);
        var minute = Clamp(ParseInt(mdhm.Minute), 0, 59);

        return new DateTimeOffset(
            normalizedYear,
            month,
            day,
            hour,
            minute,
            0,
            TimeSpan.FromHours(9));
    }

    private static DateOnly ParseDate(JVData_Struct.YMD ymd)
    {
        var year = ParseYear(ymd.Year);
        var month = Clamp(ParseInt(ymd.Month), 1, 12);
        var day = Clamp(ParseInt(ymd.Day), 1, DateTime.DaysInMonth(year, month));
        return new DateOnly(year, month, day);
    }

    private static string? ParseHm(string value)
    {
        var cleaned = Clean(value);
        return cleaned.Length == 4 ? $"{cleaned[..2]}:{cleaned[2..]}" : null;
    }

    private static string? ParseTime(string value)
    {
        var cleaned = Clean(value);
        return string.IsNullOrWhiteSpace(cleaned) ? null : cleaned;
    }

    private static string? ParseTrainingTime(string value)
    {
        var cleaned = Clean(value);
        return cleaned.Length == 4 ? $"{cleaned[..2]}:{cleaned[2..]}" : null;
    }

    private static string NormalizeCombination(string value, int parts)
    {
        var cleaned = Clean(value).PadLeft(parts * 2, '0');
        return string.Join("|", Enumerable.Range(0, parts).Select(index => cleaned.Substring(index * 2, 2)));
    }

    private static string FirstNonEmpty(params string?[] values) =>
        values.Select(Clean).FirstOrDefault(value => !string.IsNullOrWhiteSpace(value)) ?? string.Empty;

    private static string MapRaceConditionName(string[]? conditionCodes)
    {
        if (conditionCodes is null || conditionCodes.Length == 0)
        {
            return string.Empty;
        }

        var labels = conditionCodes
            .Select(code => MapRaceConditionCode(Clean(code)))
            .Where(label => !string.IsNullOrWhiteSpace(label))
            .Distinct()
            .ToArray();

        return labels.Length == 0 ? string.Empty : string.Join(" / ", labels);
    }

    private static string MapRaceConditionCode(string code) =>
        code switch
        {
            "005" => "1勝クラス",
            "010" => "2勝クラス",
            "016" => "3勝クラス",
            "701" => "新馬",
            "702" => "未出走",
            "703" => "未勝利",
            "999" => "オープン",
            _ => string.Empty,
        };

    private static string MapRaceKindName(string? code) =>
        Clean(code) switch
        {
            "11" => "2歳",
            "12" => "3歳",
            "13" => "3歳以上",
            "14" => "4歳以上",
            "18" => "障害3歳以上",
            "19" => "障害4歳以上",
            _ => string.Empty,
        };

    private static string JoinNonEmpty(string separator, params string?[] values) =>
        string.Join(separator, values.Select(Clean).Where(value => !string.IsNullOrWhiteSpace(value)));

    private static string DecodeByteLikeText(string? rawText)
    {
        var text = rawText?.TrimEnd('\0') ?? string.Empty;
        if (string.IsNullOrEmpty(text))
        {
            return text;
        }

        if (text.Count(IsJapaneseCharacter) > 0)
        {
            return text;
        }

        var bytes = Windows1252.GetBytes(text);
        if (!bytes.Any(value => value >= 0x80))
        {
            return text;
        }

        var decoded = ShiftJis.GetString(bytes);
        var decodedJapaneseCount = decoded.Count(IsJapaneseCharacter);
        var decodedByteLikeCount = decoded.Count(ch => ch is >= '\u0080' and <= '\u00ff');
        var originalByteLikeCount = text.Count(ch => ch >= '\u0080');
        return decodedJapaneseCount > 0 || decodedByteLikeCount < originalByteLikeCount ? decoded : text;
    }

    private static void DumpTextSample(string dataspec, string rawText, string normalizedText)
    {
        var dumpDir = Environment.GetEnvironmentVariable("JVDATABATCH_DUMP_RAW_DIR");
        if (string.IsNullOrWhiteSpace(dumpDir))
        {
            return;
        }

        var recordType = rawText.Length >= 2 ? rawText[..2] : "NA";

        if (Interlocked.Increment(ref _dumpCount) > 12)
        {
            return;
        }

        Directory.CreateDirectory(dumpDir);
        var path = Path.Combine(dumpDir, $"{_dumpCount:00}_{dataspec}_{recordType}_{DateTimeOffset.UtcNow:yyyyMMddHHmmssfff}.txt");
        File.WriteAllText(
            path,
            string.Join(
                Environment.NewLine,
                [
                    "RAW",
                    rawText[..Math.Min(rawText.Length, 800)],
                    "",
                    "RAW_CODEPOINTS",
                    string.Join(" ", rawText.Take(160).Select(ch => ((int)ch).ToString("X4"))),
                    "",
                    "NORMALIZED",
                    normalizedText[..Math.Min(normalizedText.Length, 800)],
                    "",
                    "NORMALIZED_CODEPOINTS",
                    string.Join(" ", normalizedText.Take(160).Select(ch => ((int)ch).ToString("X4"))),
                ]),
            Encoding.UTF8);
    }

    private static bool IsJapaneseCharacter(char value)
        => value is (>= '\u3000' and <= '\u303f')
            or (>= '\u3040' and <= '\u30ff')
            or (>= '\u3400' and <= '\u9fff')
            or (>= '\uf900' and <= '\ufaff')
            or (>= '\uff00' and <= '\uffef');

    private static string Clean(string? value) => DecodeByteLikeText(value).Trim();

    private static int ParseInt(string? value) => int.TryParse(Clean(value), out var parsed) ? parsed : 0;

    private static int Clamp(int value, int min, int max) => Math.Min(Math.Max(value, min), max);

    private static int ParseYear(string? value)
    {
        var parsed = ParseInt(value);
        return parsed is >= 1900 and <= 2100 ? parsed : 2000;
    }

    private static int? ParseIntNullable(string? value) => int.TryParse(Clean(value), out var parsed) ? parsed : null;

    private static int? ParsePositiveIntNullable(string? value)
    {
        var parsed = ParseIntNullable(value);
        return parsed is > 0 ? parsed : null;
    }

    private static decimal ParseDecimal(string? value, int scale = 0) => ParseDecimalNullable(value, scale) ?? 0m;

    private static decimal? ParseDecimalNullable(string? value, int scale = 0)
    {
        if (!decimal.TryParse(Clean(value), out var parsed))
        {
            return null;
        }

        return scale > 0 ? parsed / scale : parsed;
    }

    private static decimal? ParsePositiveDecimalNullable(string? value, int scale = 0)
    {
        var parsed = ParseDecimalNullable(value, scale);
        return parsed is > 0 ? parsed : null;
    }

    private static int? ParseSignedWeight(string sign, string diff)
    {
        var value = ParseIntNullable(diff);
        if (!value.HasValue)
        {
            return null;
        }

        return Clean(sign) == "-" ? -value.Value : value.Value;
    }

    private static bool HasPayout(string? value) => ParseInt(value) > 0;

    private static bool HasResultData(ResultRecord result) =>
        result.FinishPosition.HasValue
        || !string.IsNullOrWhiteSpace(result.FinishTime)
        || result.Margin.HasValue
        || !string.IsNullOrWhiteSpace(result.CornerOrder)
        || result.Last3F.HasValue
        || result.Popularity.HasValue
        || result.WinOdds.HasValue;

    private static string MapCourseName(string code) =>
        Clean(code) switch
        {
            "01" => "Sapporo",
            "02" => "Hakodate",
            "03" => "Fukushima",
            "04" => "Niigata",
            "05" => "Tokyo",
            "06" => "Nakayama",
            "07" => "Chukyo",
            "08" => "Kyoto",
            "09" => "Hanshin",
            "10" => "Kokura",
            _ => Clean(code),
        };

    private static string MapTrainingCenter(string code) =>
        Clean(code) switch
        {
            "1" => "Miho",
            "2" => "Ritto",
            _ => Clean(code),
        };
}
