using JvDataBatch.App;
using JvDataBatch.Config;
using JvDataBatch.JvLink.Models;
using JvDataBatch.Normalize;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Globalization;
using System.Linq;

namespace JvDataBatch.JvLink.Interop;

public sealed class RealJvLinkClient : IJvLinkClient
{
    private static readonly Guid JvLinkClsid = new("2AB1774D-0C41-11D7-916F-0003479BEB3F");
    private const string DefaultFromTime = "19860101000000";

    private readonly JvLinkSettings _settings;
    private readonly string _savePath;
    private readonly JvRecordParser _parser;
    private readonly ILogger<RealJvLinkClient> _logger;
    private object? _comObject;

    public RealJvLinkClient(
        IOptions<AppSettings> settings,
        JvRecordParser parser,
        ILogger<RealJvLinkClient> logger)
    {
        _settings = settings.Value.JvLink;
        _savePath = AppPathResolver.Resolve(_settings.SavePath);
        _parser = parser;
        _logger = logger;
    }

    public Task InitializeAsync(CancellationToken cancellationToken)
    {
        try
        {
            var comType = Type.GetTypeFromCLSID(JvLinkClsid, throwOnError: false);
            if (comType is null)
            {
                throw BuildClassNotRegisteredException();
            }

            _comObject = Activator.CreateInstance(comType);
            if (_comObject is null)
            {
                throw new InvalidOperationException(
                    "JV-Link COM instance could not be created. " +
                    "Confirm that JV-Link is installed and registered, and that this process runs as x86.");
            }
        }
        catch (COMException ex) when ((uint)ex.HResult == 0x80040154)
        {
            throw BuildClassNotRegisteredException(ex);
        }

        Directory.CreateDirectory(_savePath);
        Invoke("JVSetSavePath", _savePath);
        _logger.LogInformation("JV-Link save path: {SavePath}", _savePath);

        if (!string.IsNullOrWhiteSpace(_settings.ServiceKey))
        {
            Invoke("JVSetServiceKey", _settings.ServiceKey);
        }

        var returnCode = Convert.ToInt32(Invoke("JVInit", _settings.Sid));
        if (returnCode != 0)
        {
            throw BuildJvInitException(returnCode);
        }

        _logger.LogInformation("JV-Link initialized.");
        return Task.CompletedTask;
    }

    public async IAsyncEnumerable<NormalizedRecordBatch> ReadAsync(
        SyncRequest request,
        [System.Runtime.CompilerServices.EnumeratorCancellation] CancellationToken cancellationToken)
    {
        EnsureInitialized();

        var dataspecs = ResolveDataspecs(request);

        _logger.LogInformation("Configured dataspecs: {Dataspecs}", string.Join(", ", dataspecs));

        foreach (var dataspec in dataspecs)
        {
            cancellationToken.ThrowIfCancellationRequested();

            ValidateDataspec(dataspec);
            var fromTime = BuildFromTime(request);
            var openOption = ResolveOpenOption(request.Mode);
            try
            {
                var openArgs = new object?[] { dataspec, fromTime, openOption, 0, 0, string.Empty };
                var openResult = Convert.ToInt32(Invoke("JVOpen", openArgs, 3, 4, 5));
                if (openResult != 0)
                {
                    if (openResult == -1)
                    {
                        _logger.LogWarning(
                            "Skipping dataspec because JVOpen returned RC=-1. Dataspec={Dataspec} FromTime={FromTime} Option={Option}",
                            dataspec,
                            fromTime,
                            openOption);
                        continue;
                    }

                    if (openResult == -116)
                    {
                        _logger.LogWarning(
                            "Skipping dataspec because JV-Link does not allow this combination. Dataspec={Dataspec} FromTime={FromTime} Option={Option} RC={RC}",
                            dataspec,
                            fromTime,
                            openOption,
                            openResult);
                        continue;
                    }

                    throw BuildJvOpenException(dataspec, fromTime, openOption, openResult);
                }

                var readCount = Convert.ToInt32(openArgs[3] ?? 0);
                var downloadCount = Convert.ToInt32(openArgs[4] ?? 0);
                var lastTimestamp = openArgs[5]?.ToString();
                _logger.LogInformation(
                    "JVOpen succeeded. Dataspec={Dataspec} ReadCount={ReadCount} DownloadCount={DownloadCount} LastFile={LastFile}",
                    dataspec,
                    readCount,
                    downloadCount,
                    lastTimestamp);

                if (downloadCount > 0)
                {
                    await WaitForDownloadAsync(dataspec, downloadCount, cancellationToken);
                }

                if (readCount == 0)
                {
                    _logger.LogInformation(
                        "JVOpen reported ReadCount=0. Continuing to JVGets because COM by-ref counts may be unavailable in late binding. Dataspec={Dataspec}",
                        dataspec);
                }

                while (true)
                {
                    cancellationToken.ThrowIfCancellationRequested();
                    var readArgs = new object?[] { string.Empty, 110_000, string.Empty };
                    var rc = Convert.ToInt32(Invoke("JVRead", readArgs, 0, 1, 2));

                    if (rc > 0)
                    {
                        var text = readArgs[0]?.ToString() ?? string.Empty;
                        var batch = _parser.ParseText(dataspec, text);
                        if (!batch.IsEmpty)
                        {
                            yield return batch;
                        }
                    }
                    else if (rc == -1)
                    {
                        _logger.LogDebug("Reached JV file boundary. Dataspec={Dataspec}", dataspec);
                        continue;
                    }
                    else if (rc == 0)
                    {
                        _logger.LogInformation("JVRead completed. Dataspec={Dataspec}", dataspec);
                        break;
                    }
                    else
                    {
                        throw new InvalidOperationException($"JVGets failed. Dataspec={dataspec} RC={rc}");
                    }

                    await Task.Yield();
                }
            }
            finally
            {
                Invoke("JVClose");
            }
        }
    }

    public async IAsyncEnumerable<NormalizedRecordBatch> ReadRealtimeAsync(
        string dataspec,
        string key,
        [System.Runtime.CompilerServices.EnumeratorCancellation] CancellationToken cancellationToken)
    {
        if (_comObject is null)
        {
            throw new InvalidOperationException("JV-Link is not initialized.");
        }

        var normalizedKey = string.IsNullOrWhiteSpace(key) ? string.Empty : key.Trim();
        try
        {
            var openCode = Convert.ToInt32(Invoke("JVRTOpen", dataspec, normalizedKey));
            if (openCode != 0)
            {
                throw new InvalidOperationException($"JVRTOpen failed. Dataspec={dataspec} Key={normalizedKey} RC={openCode}");
            }

            while (true)
            {
                cancellationToken.ThrowIfCancellationRequested();
                var readArgs = new object?[] { string.Empty, 110_000, string.Empty };
                var rc = Convert.ToInt32(Invoke("JVRead", readArgs, 0, 1, 2));
                if (rc > 0)
                {
                    var text = readArgs[0]?.ToString() ?? string.Empty;
                    var batch = _parser.ParseText(dataspec, text);
                    if (!batch.IsEmpty)
                    {
                        yield return batch;
                    }
                }
                else if (rc == -1)
                {
                    continue;
                }
                else if (rc == 0)
                {
                    break;
                }
                else
                {
                    throw new InvalidOperationException($"JVRead failed after JVRTOpen. Dataspec={dataspec} Key={normalizedKey} RC={rc}");
                }

                await Task.Yield();
            }
        }
        finally
        {
            Invoke("JVClose");
        }
    }

    public Task CloseAsync(CancellationToken cancellationToken)
    {
        if (_comObject is not null)
        {
            System.Runtime.InteropServices.Marshal.FinalReleaseComObject(_comObject);
            _comObject = null;
        }

        return Task.CompletedTask;
    }

    private int ResolveOpenOption(string mode) =>
        mode.ToLowerInvariant() switch
        {
            "race-day" => 2,
            "setup" => 3,
            "history" => 1,
            _ => 1,
        };

    private string[] ResolveDataspecs(SyncRequest request)
    {
        if (!string.IsNullOrWhiteSpace(request.DataspecOverride))
        {
            return request.DataspecOverride
                .Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries)
                .Where(value => !string.IsNullOrWhiteSpace(value))
                .Distinct(StringComparer.OrdinalIgnoreCase)
                .ToArray();
        }

        var configured = _settings.Dataspecs
            .Where(value => !string.IsNullOrWhiteSpace(value))
            .Distinct(StringComparer.OrdinalIgnoreCase)
            .ToList();

        var modeDefaults = new[] { "RACE" };

        foreach (var dataspec in modeDefaults)
        {
            if (!configured.Contains(dataspec, StringComparer.OrdinalIgnoreCase))
            {
                configured.Add(dataspec);
            }
        }

        return configured.ToArray();
    }

    private static void ValidateDataspec(string dataspec)
    {
        if (string.IsNullOrWhiteSpace(dataspec) || dataspec.Length % 4 != 0)
        {
            throw new InvalidOperationException(
                $"Invalid dataspec '{dataspec}'. JVOpen dataspec must be a 4-character ID or a concatenation of 4-character IDs, such as 'RACE'.");
        }
    }

    private static string BuildFromTime(SyncRequest request)
    {
        if ((request.Mode.Equals("history", StringComparison.OrdinalIgnoreCase)
                || request.Mode.Equals("race-day", StringComparison.OrdinalIgnoreCase))
            && !string.IsNullOrWhiteSpace(request.From))
        {
            return NormalizeBoundary(request.From, isEnd: false);
        }

        if (string.IsNullOrWhiteSpace(request.To) && string.IsNullOrWhiteSpace(request.From))
        {
            var today = DateTime.Today;
            return request.Mode.ToLowerInvariant() switch
            {
                "race-day" => today.ToString("yyyyMMdd") + "000000",
                "incremental" => today.AddDays(-30).ToString("yyyyMMdd") + "000000",
                "history" => DefaultFromTime,
                _ => DefaultFromTime,
            };
        }

        if (string.IsNullOrWhiteSpace(request.From) && !string.IsNullOrWhiteSpace(request.To))
        {
            throw new InvalidOperationException("`--to` を使う場合は `--from` も指定してください。");
        }

        var from = NormalizeBoundary(request.From!, isEnd: false);
        if (string.IsNullOrWhiteSpace(request.To))
        {
            return from;
        }

        var to = NormalizeBoundary(request.To!, isEnd: true);
        return $"{from}-{to}";
    }

    private static string NormalizeBoundary(string value, bool isEnd)
    {
        var trimmed = value.Trim();
        var exactFormats = new[]
        {
            "yyyyMMddHHmmss",
            "yyyy-MM-dd HH:mm:ss",
            "yyyy/MM/dd HH:mm:ss",
            "yyyy-MM-ddTHH:mm:ss",
            "yyyyMMdd",
            "yyyy-MM-dd",
            "yyyy/MM/dd",
        };

        if (!DateTime.TryParseExact(
                trimmed,
                exactFormats,
                CultureInfo.InvariantCulture,
                DateTimeStyles.None,
                out var parsed))
        {
            throw new InvalidOperationException(
                $"Invalid from/to value '{value}'. Use yyyy-MM-dd, yyyyMMdd, or yyyyMMddHHmmss.");
        }

        var hasTime =
            trimmed.Contains(':')
            || trimmed.Contains('T')
            || trimmed.Length == 14;

        if (!hasTime)
        {
            parsed = isEnd
                ? parsed.Date.AddHours(23).AddMinutes(59).AddSeconds(59)
                : parsed.Date;
        }

        return parsed.ToString("yyyyMMddHHmmss", CultureInfo.InvariantCulture);
    }

    private object? Invoke(string methodName, params object?[] args)
        => Invoke(methodName, args, Array.Empty<int>());

    private object? Invoke(string methodName, object?[] args, params int[] byRefIndices)
    {
        EnsureInitialized();
        ParameterModifier[]? parameterModifiers = null;
        if (byRefIndices.Length > 0)
        {
            var modifier = new ParameterModifier(args.Length);
            foreach (var index in byRefIndices)
            {
                modifier[index] = true;
            }

            parameterModifiers = new[] { modifier };
        }

        return _comObject!.GetType().InvokeMember(
            methodName,
            BindingFlags.InvokeMethod,
            binder: null,
            target: _comObject,
            args: args,
            modifiers: parameterModifiers,
            culture: CultureInfo.InvariantCulture,
            namedParameters: null);
    }

    private async Task WaitForDownloadAsync(string dataspec, int downloadCount, CancellationToken cancellationToken)
    {
        _logger.LogInformation(
            "JV-Link download pending. Dataspec={Dataspec} DownloadCount={DownloadCount}",
            dataspec,
            downloadCount);

        while (true)
        {
            cancellationToken.ThrowIfCancellationRequested();
            var status = Convert.ToInt32(Invoke("JVStatus"));
            if (status < 0)
            {
                throw new InvalidOperationException($"JVStatus failed. Dataspec={dataspec} RC={status}");
            }

            if (status >= downloadCount)
            {
                _logger.LogInformation(
                    "JV-Link download completed. Dataspec={Dataspec} Downloaded={Downloaded}",
                    dataspec,
                    status);
                return;
            }

            _logger.LogInformation(
                "JV-Link downloading. Dataspec={Dataspec} Downloaded={Downloaded}/{DownloadCount}",
                dataspec,
                status,
                downloadCount);

            await Task.Delay(TimeSpan.FromSeconds(1), cancellationToken);
        }
    }

    private void EnsureInitialized()
    {
        if (_comObject is null)
        {
            throw new InvalidOperationException("JV-Link is not initialized.");
        }
    }

    private InvalidOperationException BuildClassNotRegisteredException(COMException? innerException = null)
    {
        var message =
            "JV-Link COM could not be created because the class is not registered (REGDB_E_CLASSNOTREG / 0x80040154). " +
            "Likely causes: 1) JV-Link is not installed, 2) COM registration is missing, 3) the process bitness does not match the COM component. " +
            "This batch is configured to run as x86, so next confirm that JV-Link itself is installed and registered on this Windows machine.";

        return new InvalidOperationException(message, innerException);
    }

    private InvalidOperationException BuildJvInitException(int returnCode)
    {
        var message = returnCode switch
        {
            -103 =>
                "JVInit failed with return code -103. " +
                "The most likely cause is that the JRA-VAN service key is not configured. " +
                "The JV-Link specification says m_servicekey is empty by default and authentication cannot succeed until a valid 17-digit service key is set. " +
                "Set JvLink:ServiceKey in appsettings.json, or register it through JV-Link settings / JVSetUIProperties, then retry.",
            _ =>
                $"JVInit failed with return code {returnCode}. Check JV-Link installation, service key, and local JRA-VAN settings."
        };

        return new InvalidOperationException(message);
    }

    private InvalidOperationException BuildJvOpenException(string dataspec, string fromTime, int option, int returnCode)
    {
        var message = returnCode switch
        {
            -111 =>
                $"JVOpen failed with return code -111. dataspec '{dataspec}' is invalid. " +
                "JVOpen dataspec must be a 4-character ID such as 'RACE'.",
            -112 =>
                $"JVOpen failed with return code -112. fromtime '{fromTime}' is invalid. " +
                "JV-Link requires fromtime to be `yyyyMMddHHmmss` or `yyyyMMddHHmmss-yyyyMMddHHmmss`. " +
                $"When no `--from` is specified, this batch now uses the default `{DefaultFromTime}`.",
            -115 =>
                $"JVOpen failed with return code -115. option '{option}' is invalid.",
            -116 =>
                $"JVOpen failed with return code -116. dataspec '{dataspec}' cannot be used with option '{option}'.",
            _ =>
                $"JVOpen failed. Dataspec={dataspec} FromTime={fromTime} Option={option} RC={returnCode}"
        };

        return new InvalidOperationException(message);
    }
}
