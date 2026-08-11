namespace JvDataBatch.Config;

public static class AppPathResolver
{
    public static string Resolve(string path)
    {
        if (string.IsNullOrWhiteSpace(path))
        {
            return path;
        }

        return Path.IsPathRooted(path)
            ? path
            : Path.GetFullPath(path, Directory.GetCurrentDirectory());
    }
}

public sealed class AppSettings
{
    public JvLinkSettings JvLink { get; init; } = new();
    public StorageSettings Storage { get; init; } = new();
    public ScheduleSettings Schedule { get; init; } = new();
}

public sealed class JvLinkSettings
{
    public string Sid { get; init; } = "UNKNOWN";
    public string[] Dataspecs { get; init; } = ["RACE"];
    public string InstalledPath { get; init; } = @"C:\JRA-VAN\JV-Link";
    public string? ServiceKey { get; init; }
    public string SavePath { get; init; } = @"data\jravan\cache";
}

public sealed class StorageSettings
{
    public string SqlitePath { get; init; } = @"data\jravan\jravan.db";
    public string ParquetDirectory { get; init; } = @"data\jravan\parquet";
    public int MinRaceYear { get; init; } = 2010;
}

public sealed class ScheduleSettings
{
    public int OddsIntervalMinutes { get; init; } = 5;
    public int BodyWeightIntervalMinutes { get; init; } = 10;
}
