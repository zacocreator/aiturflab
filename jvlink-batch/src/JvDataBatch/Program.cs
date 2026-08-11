using JvDataBatch.App;
using JvDataBatch.Config;
using JvDataBatch.JvLink;
using JvDataBatch.JvLink.Interop;
using JvDataBatch.Normalize;
using JvDataBatch.Storage.Parquet;
using JvDataBatch.Storage.Sqlite;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using System.CommandLine;
using System.Text;
using System.Globalization;

namespace JvDataBatch;

internal static class Program
{
    [STAThread]
    public static Task<int> Main(string[] args)
        => MainCoreAsync(args);

    private static async Task<int> MainCoreAsync(string[] args)
    {
        var customConfigPath = FindConfigPath(args);

        Encoding.RegisterProvider(CodePagesEncodingProvider.Instance);
        AppContext.SetSwitch("System.Runtime.Serialization.EnableUnsafeBinaryFormatterSerialization", true);

        var builder = new ConfigurationBuilder()
            .SetBasePath(AppContext.BaseDirectory)
            .AddJsonFile("appsettings.example.json", optional: false)
            .AddJsonFile("appsettings.local.json", optional: true);

        if (!string.IsNullOrWhiteSpace(customConfigPath))
        {
            builder.AddJsonFile(AppPathResolver.Resolve(customConfigPath), optional: false);
        }

        builder.AddEnvironmentVariables(prefix: "JVBATCH_");

        var configuration = builder.Build();

        var services = new ServiceCollection();
        services.AddLogging(logging =>
        {
            logging.AddSimpleConsole(options => options.TimestampFormat = "yyyy-MM-dd HH:mm:ss ");
            logging.SetMinimumLevel(LogLevel.Information);
        });
        services.Configure<AppSettings>(configuration);
        services.AddSingleton<JvRecordParser>();
        services.AddSingleton<AxHostJvLinkClient>();
        services.AddSingleton<IJvLinkClient>(provider => provider.GetRequiredService<AxHostJvLinkClient>());
        services.AddSingleton<SqliteSchemaInitializer>();
        services.AddSingleton<SqliteRepository>();
        services.AddSingleton<SqliteInspectionService>();
        services.AddSingleton<ParquetExportService>();
        services.AddSingleton<CheckpointStore>();
        services.AddSingleton<BatchRunner>();

        var serviceProvider = services.BuildServiceProvider();

        var root = new RootCommand("JV-Link batch for JRA-VAN Data Lab.");

        var configOption = new Option<string?>(
            name: "--config",
            description: "Optional path to appsettings.json");

        var syncCommand = new Command("sync", "Fetch and persist JV-Link data");
        var modeOption = new Option<string>("--mode", () => "incremental", "incremental | race-day | setup (all modes now default to dataspec RACE; setup is only for first-time initialization of a new JV-Link cache path)");
        var fromOption = new Option<string?>("--from", "Start time: yyyyMMddHHmmss, yyyy-MM-dd, or yyyy-MM-dd HH:mm:ss");
        var toOption = new Option<string?>("--to", "End time: yyyyMMddHHmmss, yyyy-MM-dd, or yyyy-MM-dd HH:mm:ss");
        var dataspecOption = new Option<string?>("--dataspec", "Optional JV-Link dataspec override. Default is RACE. Use only when you intentionally need a different SDK dataspec.");
        var syncOptionOption = new Option<int?>("--option", "Optional JVOpen option override.");
        syncCommand.AddOption(modeOption);
        syncCommand.AddOption(fromOption);
        syncCommand.AddOption(toOption);
        syncCommand.AddOption(dataspecOption);
        syncCommand.AddOption(syncOptionOption);
        syncCommand.AddOption(configOption);
        syncCommand.SetHandler(async (string mode, string? from, string? to, string? dataspecOverride, int? openOptionOverride) =>
        {
            var runner = serviceProvider.GetRequiredService<BatchRunner>();
            await runner.RunSyncAsync(new SyncRequest(mode, from, to, dataspecOverride, openOptionOverride), CancellationToken.None);
        }, modeOption, fromOption, toOption, dataspecOption, syncOptionOption);

        var syncEntriesCommand = new Command("sync-entries", "Fetch latest race cards / entries for prediction");
        var entriesFromOption = new Option<string?>("--from", "Start time for latest entries: yyyyMMddHHmmss, yyyy-MM-dd, or yyyy-MM-dd HH:mm:ss. Defaults to today.");
        var entriesToOption = new Option<string?>("--to", "Optional end time for latest entries.");
        var entriesDataspecOption = new Option<string?>("--dataspec", () => "RACE", "JV-Link dataspec for race cards. Default is RACE.");
        var entriesOptionOption = new Option<int?>("--option", () => 2, "JVOpen option for race cards. Default is option=2 current-week data.");
        syncEntriesCommand.AddOption(entriesFromOption);
        syncEntriesCommand.AddOption(entriesToOption);
        syncEntriesCommand.AddOption(entriesDataspecOption);
        syncEntriesCommand.AddOption(entriesOptionOption);
        syncEntriesCommand.AddOption(configOption);
        syncEntriesCommand.SetHandler(async (string? from, string? to, string? dataspecOverride, int? openOptionOverride) =>
        {
            var runner = serviceProvider.GetRequiredService<BatchRunner>();
            await runner.RunRacecardSyncAsync(new SyncRequest("race-day", from, to, dataspecOverride, openOptionOverride), CancellationToken.None);
        }, entriesFromOption, entriesToOption, entriesDataspecOption, entriesOptionOption);

        var syncOddsCommand = new Command("sync-odds", "Fetch realtime odds snapshots for racecard prediction");
        var oddsRaceIdOption = new Option<string>("--race-id", "Race id or comma-separated race ids.");
        var oddsDataspecOption = new Option<string>("--dataspec", () => "0B30", "Realtime odds dataspec. Default is 0B30 for O1 win/place odds.");
        syncOddsCommand.AddOption(oddsRaceIdOption);
        syncOddsCommand.AddOption(oddsDataspecOption);
        syncOddsCommand.AddOption(configOption);
        syncOddsCommand.SetHandler(async (string raceId, string dataspec) =>
        {
            var runner = serviceProvider.GetRequiredService<BatchRunner>();
            await runner.RunOddsSyncAsync(SplitCsv(raceId), dataspec, CancellationToken.None);
        }, oddsRaceIdOption, oddsDataspecOption);

        var syncQuickResultsCommand = new Command("sync-quick-results", "Fetch realtime quick race results and payouts without updating Core results");
        var quickResultRaceIdOption = new Option<string>("--race-id", "Race id or comma-separated race ids.");
        var quickResultDataspecOption = new Option<string>("--dataspec", () => "0B12", "Realtime result dataspec. Default is 0B12 for quick race result after confirmation.");
        syncQuickResultsCommand.AddOption(quickResultRaceIdOption);
        syncQuickResultsCommand.AddOption(quickResultDataspecOption);
        syncQuickResultsCommand.AddOption(configOption);
        syncQuickResultsCommand.SetHandler(async (string raceId, string dataspec) =>
        {
            var runner = serviceProvider.GetRequiredService<BatchRunner>();
            await runner.RunQuickResultSyncAsync(SplitCsv(raceId), dataspec, CancellationToken.None);
        }, quickResultRaceIdOption, quickResultDataspecOption);

        var syncRangeCommand = new Command("sync-range", "Fetch historical JV-Link data over a date range in smaller chunks");
        var rangeFromOption = new Option<string>("--from", "Range start: yyyy-MM-dd or yyyyMMdd");
        var rangeToOption = new Option<string>("--to", "Range end: yyyy-MM-dd or yyyyMMdd");
        var chunkDaysOption = new Option<int>("--chunk-days", () => 31, "Chunk size in days for each JVOpen request");
        var rangeDataspecOption = new Option<string?>("--dataspec", "Optional JV-Link dataspec override. Default is RACE.");
        var rangeOptionOption = new Option<int?>("--option", "Optional JVOpen option override for each chunk.");
        syncRangeCommand.AddOption(rangeFromOption);
        syncRangeCommand.AddOption(rangeToOption);
        syncRangeCommand.AddOption(chunkDaysOption);
        syncRangeCommand.AddOption(rangeDataspecOption);
        syncRangeCommand.AddOption(rangeOptionOption);
        syncRangeCommand.AddOption(configOption);
        syncRangeCommand.SetHandler(async (string from, string to, int chunkDays, string? dataspecOverride, int? openOptionOverride) =>
        {
            if (chunkDays <= 0)
            {
                throw new InvalidOperationException("--chunk-days must be greater than 0.");
            }

            var runner = serviceProvider.GetRequiredService<BatchRunner>();
            var current = ParseDateOnlyBoundary(from);
            var end = ParseDateOnlyBoundary(to);
            if (end < current)
            {
                throw new InvalidOperationException("--to must be on or after --from.");
            }

            while (current <= end)
            {
                var chunkEnd = current.AddDays(chunkDays - 1);
                if (chunkEnd > end)
                {
                    chunkEnd = end;
                }

                var chunkFrom = current.ToString("yyyy-MM-dd", CultureInfo.InvariantCulture);
                var chunkTo = chunkEnd.ToString("yyyy-MM-dd", CultureInfo.InvariantCulture);

                Console.WriteLine($"Syncing chunk {chunkFrom} - {chunkTo}");
                await runner.RunSyncAsync(
                    new SyncRequest("history", chunkFrom, chunkTo, dataspecOverride, openOptionOverride),
                    CancellationToken.None);

                current = chunkEnd.AddDays(1);
            }
        }, rangeFromOption, rangeToOption, chunkDaysOption, rangeDataspecOption, rangeOptionOption);

        var exportCommand = new Command("export-parquet", "Export SQLite tables to Parquet");
        exportCommand.AddOption(configOption);
        exportCommand.SetHandler(async () =>
        {
            var runner = serviceProvider.GetRequiredService<BatchRunner>();
            await runner.ExportParquetAsync(CancellationToken.None);
        });

        var initCommand = new Command("init-db", "Create SQLite schema");
        initCommand.AddOption(configOption);
        initCommand.SetHandler(async () =>
        {
            var schema = serviceProvider.GetRequiredService<SqliteSchemaInitializer>();
            await schema.InitializeAsync(CancellationToken.None);
        });

        var summaryCommand = new Command("db-summary", "Show SQLite table row counts");
        summaryCommand.AddOption(configOption);
        summaryCommand.SetHandler(async () =>
        {
            var schema = serviceProvider.GetRequiredService<SqliteSchemaInitializer>();
            var inspector = serviceProvider.GetRequiredService<SqliteInspectionService>();
            await schema.InitializeAsync(CancellationToken.None);
            var summaries = await inspector.GetTableSummariesAsync(CancellationToken.None);

            Console.WriteLine("table,row_count");
            foreach (var summary in summaries)
            {
                Console.WriteLine($"{summary.TableName},{summary.RowCount}");
            }
        });

        var pruneCommand = new Command("prune-db", "Delete old race-linked data from SQLite");
        var minYearOption = new Option<int?>("--min-year", "Keep races from this year onward");
        pruneCommand.AddOption(minYearOption);
        pruneCommand.AddOption(configOption);
        pruneCommand.SetHandler(async (int? minYear) =>
        {
            var settings = serviceProvider.GetRequiredService<Microsoft.Extensions.Options.IOptions<AppSettings>>().Value;
            var repository = serviceProvider.GetRequiredService<SqliteRepository>();
            var effectiveMinYear = minYear ?? settings.Storage.MinRaceYear;
            await repository.PruneBeforeYearAsync(effectiveMinYear, CancellationToken.None);
            Console.WriteLine($"Pruned SQLite data before {effectiveMinYear}.");
        }, minYearOption);

        var vacuumCommand = new Command("vacuum-db", "Run VACUUM on the SQLite database");
        vacuumCommand.AddOption(configOption);
        vacuumCommand.SetHandler(async () =>
        {
            var repository = serviceProvider.GetRequiredService<SqliteRepository>();
            await repository.VacuumAsync(CancellationToken.None);
            Console.WriteLine("VACUUM completed.");
        });

        var probeCommand = new Command("probe-jvopen", "Probe JVOpen combinations without reading records");
        var probeDataspecOption = new Option<string>("--dataspec", "Dataspec or comma-separated dataspecs");
        var probeFromOption = new Option<string?>(
            aliases: new[] { "--from", "--from-time" },
            getDefaultValue: () => null,
            description: "fromtime or comma-separated values. Use empty string for blank.");
        var probeOptionOption = new Option<string>("--option", () => "1", "Open option or comma-separated options, e.g. 1,2,3");
        probeCommand.AddOption(probeDataspecOption);
        probeCommand.AddOption(probeFromOption);
        probeCommand.AddOption(probeOptionOption);
        probeCommand.AddOption(configOption);
        probeCommand.SetHandler(async (string dataspec, string? from, string options) =>
        {
            var client = serviceProvider.GetRequiredService<AxHostJvLinkClient>();
            await client.InitializeAsync(CancellationToken.None);
            try
            {
                var dataspecs = SplitCsv(dataspec);
                var fromValues = SplitCsvAllowBlank(from);
                var optionValues = SplitCsv(options)
                    .Select(value => int.Parse(value))
                    .ToArray();

                Console.WriteLine("dataspec,fromtime,option,rc,read_count,download_count,last_file");
                foreach (var ds in dataspecs)
                {
                    foreach (var fromValue in fromValues)
                    {
                        foreach (var optionValue in optionValues)
                        {
                            var result = await client.ProbeOpenAsync(ds, fromValue, optionValue, CancellationToken.None);
                            Console.WriteLine($"{ds},{fromValue},{optionValue},{result.ReturnCode},{result.ReadCount},{result.DownloadCount},{result.LastTimestamp}");
                        }
                    }
                }
            }
            finally
            {
                await client.CloseAsync(CancellationToken.None);
            }
        }, probeDataspecOption, probeFromOption, probeOptionOption);

        var probeRtCommand = new Command("probe-jvrtopen", "Probe JVRTOpen combinations without reading records");
        var probeRtDataspecOption = new Option<string>("--dataspec", "Realtime dataspec or comma-separated dataspecs");
        var probeRtKeyOption = new Option<string>("--key", "Realtime key or comma-separated keys");
        probeRtCommand.AddOption(probeRtDataspecOption);
        probeRtCommand.AddOption(probeRtKeyOption);
        probeRtCommand.AddOption(configOption);
        probeRtCommand.SetHandler(async (string dataspec, string key) =>
        {
            var client = serviceProvider.GetRequiredService<AxHostJvLinkClient>();
            await client.InitializeAsync(CancellationToken.None);
            try
            {
                var dataspecs = SplitCsv(dataspec);
                var keys = SplitCsvAllowBlank(key);

                Console.WriteLine("dataspec,key,rc");
                foreach (var ds in dataspecs)
                {
                    foreach (var keyValue in keys)
                    {
                        var result = await client.ProbeRtOpenAsync(ds, keyValue, CancellationToken.None);
                        Console.WriteLine($"{ds},{keyValue},{result.ReturnCode}");
                    }
                }
            }
            finally
            {
                await client.CloseAsync(CancellationToken.None);
            }
        }, probeRtDataspecOption, probeRtKeyOption);

        var scanRtReadTypesCommand = new Command("scan-jvrtread-types", "Open JVRTOpen and scan JVRead record types without SQLite writes");
        var scanRtDataspecOption = new Option<string>("--dataspec", "Realtime dataspec, e.g. 0B12.");
        var scanRtKeyOption = new Option<string>("--key", "Realtime key, e.g. race_id or date/race key.");
        var scanRtMaxReadsOption = new Option<int>("--max-reads", () => 200, "Maximum positive JVRead records to scan.");
        var scanRtStopTypesOption = new Option<string?>("--stop-types", "Comma-separated record types to stop on, e.g. O1,O2.");
        scanRtReadTypesCommand.AddOption(scanRtDataspecOption);
        scanRtReadTypesCommand.AddOption(scanRtKeyOption);
        scanRtReadTypesCommand.AddOption(scanRtMaxReadsOption);
        scanRtReadTypesCommand.AddOption(scanRtStopTypesOption);
        scanRtReadTypesCommand.AddOption(configOption);
        scanRtReadTypesCommand.SetHandler(async (string dataspec, string key, int maxReads, string? stopTypes) =>
        {
            var stopTypeSet = SplitCsv(stopTypes)
                .ToHashSet(StringComparer.OrdinalIgnoreCase);
            var client = serviceProvider.GetRequiredService<AxHostJvLinkClient>();
            await client.InitializeAsync(CancellationToken.None);
            try
            {
                var result = await client.ScanRtReadTypesAsync(
                    dataspec,
                    key,
                    maxReads,
                    stopTypeSet,
                    CancellationToken.None);

                Console.WriteLine("dataspec,key,open_rc,positive_reads,last_read_rc,stopped_by_record_type");
                Console.WriteLine(
                    $"{result.Dataspec},{result.FromTime},{result.OpenReturnCode},{result.PositiveReads},{result.LastReadReturnCode},{result.StoppedByRecordType}");
                Console.WriteLine("record_type,count,first_seen,source_file");
                foreach (var item in result.TypeCounts.OrderByDescending(item => item.Value).ThenBy(item => item.Key))
                {
                    result.FirstSeen.TryGetValue(item.Key, out var firstSeen);
                    result.SourceFiles.TryGetValue(item.Key, out var sourceFile);
                    Console.WriteLine($"{item.Key},{item.Value},{firstSeen},{sourceFile}");
                }
            }
            finally
            {
                await client.CloseAsync(CancellationToken.None);
            }
        }, scanRtDataspecOption, scanRtKeyOption, scanRtMaxReadsOption, scanRtStopTypesOption);

        var dumpReadCommand = new Command("dump-jvread-sample", "Open JV-Link and dump a small number of raw JVRead records without SQLite writes");
        var dumpDataspecOption = new Option<string>("--dataspec", "Dataspec, e.g. RACE");
        var dumpFromOption = new Option<string?>(
            aliases: new[] { "--from", "--from-time" },
            getDefaultValue: () => null,
            description: "fromtime. Use empty string for blank.");
        var dumpOptionOption = new Option<int>("--option", () => 1, "JVOpen option.");
        var dumpMaxReadsOption = new Option<int>("--max-reads", () => 5, "Maximum positive JVRead records to dump.");
        var dumpDirOption = new Option<string>("--dump-dir", () => @"E:\jravan\dump_racecard", "Directory to write raw text samples.");
        var dumpSkipDownloadWaitOption = new Option<bool>("--skip-download-wait", () => false, "Skip waiting for JV-Link download completion before JVRead.");
        dumpReadCommand.AddOption(dumpDataspecOption);
        dumpReadCommand.AddOption(dumpFromOption);
        dumpReadCommand.AddOption(dumpOptionOption);
        dumpReadCommand.AddOption(dumpMaxReadsOption);
        dumpReadCommand.AddOption(dumpDirOption);
        dumpReadCommand.AddOption(dumpSkipDownloadWaitOption);
        dumpReadCommand.AddOption(configOption);
        dumpReadCommand.SetHandler(async (string dataspec, string? from, int option, int maxReads, string dumpDir, bool skipDownloadWait) =>
        {
            var client = serviceProvider.GetRequiredService<AxHostJvLinkClient>();
            await client.InitializeAsync(CancellationToken.None);
            try
            {
                var rows = await client.DumpReadSamplesAsync(
                    dataspec,
                    from,
                    option,
                    maxReads,
                    dumpDir,
                    !skipDownloadWait,
                    CancellationToken.None);

                Console.WriteLine("dataspec,fromtime,option,open_rc,open_read_count,open_download_count,last_file,read_index,read_rc,record_type,source_file,dump_file");
                foreach (var row in rows)
                {
                    Console.WriteLine(
                        $"{row.Dataspec},{row.FromTime},{row.Option},{row.OpenReturnCode},{row.OpenReadCount},{row.OpenDownloadCount},{row.LastTimestamp},{row.ReadIndex},{row.ReadReturnCode},{row.RecordType},{row.SourceFileName},{row.DumpFilePath}");
                }
            }
            finally
            {
                await client.CloseAsync(CancellationToken.None);
            }
        }, dumpDataspecOption, dumpFromOption, dumpOptionOption, dumpMaxReadsOption, dumpDirOption, dumpSkipDownloadWaitOption);

        var scanReadTypesCommand = new Command("scan-jvread-types", "Open JV-Link and summarize JVRead record types without SQLite writes");
        var scanDataspecOption = new Option<string>("--dataspec", () => "RACE", "Dataspec, e.g. RACE.");
        var scanFromOption = new Option<string?>(
            aliases: new[] { "--from", "--from-time" },
            getDefaultValue: () => null,
            description: "fromtime. Use empty string for blank.");
        var scanOptionOption = new Option<int>("--option", () => 2, "JVOpen option. Default is option=2 for current-week race cards.");
        var scanMaxReadsOption = new Option<int>("--max-reads", () => 1000, "Maximum positive JVRead records to scan.");
        var scanStopTypesOption = new Option<string?>("--stop-types", () => "RA,SE", "Comma-separated record types that stop the scan when first seen. Empty means no early stop.");
        var scanSkipDownloadWaitOption = new Option<bool>("--skip-download-wait", () => false, "Skip waiting for JV-Link download completion before JVRead.");
        scanReadTypesCommand.AddOption(scanDataspecOption);
        scanReadTypesCommand.AddOption(scanFromOption);
        scanReadTypesCommand.AddOption(scanOptionOption);
        scanReadTypesCommand.AddOption(scanMaxReadsOption);
        scanReadTypesCommand.AddOption(scanStopTypesOption);
        scanReadTypesCommand.AddOption(scanSkipDownloadWaitOption);
        scanReadTypesCommand.AddOption(configOption);
        scanReadTypesCommand.SetHandler(async (string dataspec, string? from, int option, int maxReads, string? stopTypes, bool skipDownloadWait) =>
        {
            var client = serviceProvider.GetRequiredService<AxHostJvLinkClient>();
            await client.InitializeAsync(CancellationToken.None);
            try
            {
                var stopRecordTypes = SplitCsv(stopTypes).ToHashSet(StringComparer.OrdinalIgnoreCase);
                var result = await client.ScanReadTypesAsync(
                    dataspec,
                    from,
                    option,
                    maxReads,
                    !skipDownloadWait,
                    stopRecordTypes,
                    CancellationToken.None);

                Console.WriteLine("dataspec,fromtime,option,open_rc,open_read_count,open_download_count,last_file,positive_reads,last_read_rc,stopped_by_record_type");
                Console.WriteLine(
                    $"{result.Dataspec},{result.FromTime},{result.Option},{result.OpenReturnCode},{result.OpenReadCount},{result.OpenDownloadCount},{result.LastTimestamp},{result.PositiveReads},{result.LastReadReturnCode},{result.StoppedByRecordType}");
                Console.WriteLine("record_type,count,first_seen,source_file");
                foreach (var item in result.TypeCounts.OrderByDescending(item => item.Value).ThenBy(item => item.Key))
                {
                    result.FirstSeen.TryGetValue(item.Key, out var firstSeen);
                    result.SourceFiles.TryGetValue(item.Key, out var sourceFile);
                    Console.WriteLine($"{item.Key},{item.Value},{firstSeen},{sourceFile}");
                }
            }
            finally
            {
                await client.CloseAsync(CancellationToken.None);
            }
        }, scanDataspecOption, scanFromOption, scanOptionOption, scanMaxReadsOption, scanStopTypesOption, scanSkipDownloadWaitOption);

        root.Add(syncCommand);
        root.Add(syncEntriesCommand);
        root.Add(syncOddsCommand);
        root.Add(syncQuickResultsCommand);
        root.Add(syncRangeCommand);
        root.Add(exportCommand);
        root.Add(initCommand);
        root.Add(summaryCommand);
        root.Add(pruneCommand);
        root.Add(vacuumCommand);
        root.Add(probeCommand);
        root.Add(probeRtCommand);
        root.Add(dumpReadCommand);
        root.Add(scanReadTypesCommand);
        root.Add(scanRtReadTypesCommand);

        return await root.InvokeAsync(args);
    }

    private static string[] SplitCsv(string? value) =>
        (value ?? string.Empty)
            .Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries)
            .Where(item => !string.IsNullOrWhiteSpace(item))
            .ToArray();

    private static string?[] SplitCsvAllowBlank(string? value)
    {
        if (value is null)
        {
            return [null];
        }

        return value
            .Split(',', StringSplitOptions.TrimEntries)
            .Select(item => string.IsNullOrWhiteSpace(item) ? null : item)
            .ToArray();
    }

    private static string? FindConfigPath(string[] cliArgs)
    {
        for (var index = 0; index < cliArgs.Length; index++)
        {
            var arg = cliArgs[index];
            if (arg == "--config" && index + 1 < cliArgs.Length)
            {
                return cliArgs[index + 1];
            }

            const string prefix = "--config=";
            if (arg.StartsWith(prefix, StringComparison.OrdinalIgnoreCase))
            {
                return arg[prefix.Length..];
            }
        }

        return null;
    }

    private static DateOnly ParseDateOnlyBoundary(string value)
    {
        var formats = new[] { "yyyyMMdd", "yyyy-MM-dd", "yyyy/MM/dd" };
        if (!DateOnly.TryParseExact(value.Trim(), formats, CultureInfo.InvariantCulture, DateTimeStyles.None, out var parsed))
        {
            throw new InvalidOperationException($"Invalid date value '{value}'. Use yyyy-MM-dd or yyyyMMdd.");
        }

        return parsed;
    }
}
