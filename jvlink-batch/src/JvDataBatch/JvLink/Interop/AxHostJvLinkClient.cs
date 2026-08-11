using JvDataBatch.App;
using JvDataBatch.Config;
using JvDataBatch.JvLink.Models;
using JvDataBatch.Normalize;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using System.Globalization;
using System.Reflection;
using System.Runtime.Serialization.Formatters.Binary;
using System.Runtime.InteropServices;
using System.ComponentModel;
using System.Windows.Forms;

namespace JvDataBatch.JvLink.Interop;

public sealed class AxHostJvLinkClient : IJvLinkClient
{
    private const string JvLinkClassId = "2AB1774D-0C41-11D7-916F-0003479BEB3F";
    private static readonly Guid JvLinkClsid = new(JvLinkClassId);
    private const string DefaultFromTime = "19860101000000";

    private readonly JvLinkSettings _settings;
    private readonly string _savePath;
    private readonly JvRecordParser _parser;
    private readonly ILogger<AxHostJvLinkClient> _logger;

    private Thread? _uiThread;
    private TaskCompletionSource<HiddenJvLinkHostForm>? _hostReadySource;
    private TaskCompletionSource? _uiThreadExitSource;
    private HiddenJvLinkHostForm? _hostForm;
    private object? _comObject;

    public AxHostJvLinkClient(
        IOptions<AppSettings> settings,
        JvRecordParser parser,
        ILogger<AxHostJvLinkClient> logger)
    {
        _settings = settings.Value.JvLink;
        _savePath = AppPathResolver.Resolve(_settings.SavePath);
        _parser = parser;
        _logger = logger;
    }

    public async Task InitializeAsync(CancellationToken cancellationToken)
    {
        if (_hostForm is not null)
        {
            return;
        }

        try
        {
            var comType = Type.GetTypeFromCLSID(JvLinkClsid, throwOnError: false);
            if (comType is null)
            {
                throw BuildClassNotRegisteredException();
            }
        }
        catch (COMException ex) when ((uint)ex.HResult == 0x80040154)
        {
            throw BuildClassNotRegisteredException(ex);
        }

        Directory.CreateDirectory(_savePath);

        _hostReadySource = new TaskCompletionSource<HiddenJvLinkHostForm>(TaskCreationOptions.RunContinuationsAsynchronously);
        _uiThreadExitSource = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);

        _uiThread = new Thread(() =>
        {
            try
            {
                Application.SetUnhandledExceptionMode(UnhandledExceptionMode.ThrowException);
                using var host = new HiddenJvLinkHostForm(JvLinkClassId);
                _hostReadySource.TrySetResult(host);
                Application.Run(host);
            }
            catch (Exception ex)
            {
                _hostReadySource!.TrySetException(ex);
            }
            finally
            {
                _uiThreadExitSource!.TrySetResult();
            }
        })
        {
            IsBackground = true,
            Name = "JvLinkAxHostThread",
        };
        _uiThread.SetApartmentState(ApartmentState.STA);
        _uiThread.Start();

        _hostForm = await _hostReadySource.Task.WaitAsync(cancellationToken);
        _comObject = await InvokeOnUiThreadAsync(() => _hostForm.OcxObject, cancellationToken);

        await InvokeOnUiThreadAsync(() =>
        {
            if (!string.IsNullOrWhiteSpace(_settings.ServiceKey))
            {
                InvokeCom("JVSetServiceKey", _settings.ServiceKey);
            }

            var returnCode = Convert.ToInt32(InvokeCom("JVInit", _settings.Sid));
            if (returnCode != 0)
            {
                throw BuildJvInitException(returnCode);
            }

            InvokeCom("JVSetSavePath", _savePath);
            _logger.LogInformation("JV-Link save path: {SavePath}", _savePath);
            _logger.LogInformation("JV-Link initialized.");
        }, cancellationToken);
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
            var openOption = ResolveOpenOption(request);
            _logger.LogInformation(
                "Opening JV-Link. Dataspec={Dataspec} JvOpenFromTime={JvOpenFromTime} Option={Option} SavePath={SavePath} ChunkStart={ChunkStart} ChunkEnd={ChunkEnd}",
                dataspec,
                fromTime,
                openOption,
                _savePath,
                request.From ?? "<null>",
                request.To ?? "<null>");

            try
            {
                var openResult = await InvokeOnUiThreadAsync(() =>
                {
                    var openArgs = new object?[] { dataspec, fromTime, openOption, 0, 0, string.Empty };
                    var returnCode = Convert.ToInt32(InvokeCom("JVOpen", openArgs, 3, 4, 5));
                    return new JvOpenResult(
                        returnCode,
                        Convert.ToInt32(openArgs[3] ?? 0),
                        Convert.ToInt32(openArgs[4] ?? 0),
                        openArgs[5]?.ToString());
                }, cancellationToken);

                if (openResult.ReturnCode != 0)
                {
                    if (openResult.ReturnCode == -1)
                    {
                        _logger.LogWarning(
                            "Skipping dataspec because JVOpen returned RC=-1. Dataspec={Dataspec} FromTime={FromTime} Option={Option}",
                            dataspec,
                            fromTime,
                            openOption);
                        continue;
                    }

                    if (openResult.ReturnCode == -116)
                    {
                        _logger.LogWarning(
                            "Skipping dataspec because JV-Link does not allow this combination. Dataspec={Dataspec} FromTime={FromTime} Option={Option} RC={RC}",
                            dataspec,
                            fromTime,
                            openOption,
                            openResult.ReturnCode);
                        continue;
                    }

                    throw BuildJvOpenException(dataspec, fromTime, openOption, openResult.ReturnCode);
                }

                _logger.LogInformation(
                    "JVOpen succeeded. Dataspec={Dataspec} ReadCount={ReadCount} DownloadCount={DownloadCount} LastFile={LastFile}",
                    dataspec,
                    openResult.ReadCount,
                    openResult.DownloadCount,
                    openResult.LastTimestamp);

                if (openResult.DownloadCount > 0)
                {
                    await WaitForDownloadAsync(dataspec, openResult.DownloadCount, cancellationToken);
                }

                if (openResult.ReadCount == 0)
                {
                    _logger.LogInformation(
                        "JVOpen reported ReadCount=0. Continuing to JVRead. Dataspec={Dataspec}",
                        dataspec);
                }

                _logger.LogInformation("Starting JVRead loop. Dataspec={Dataspec}", dataspec);

                while (true)
                {
                    cancellationToken.ThrowIfCancellationRequested();
                    var readResult = await InvokeOnUiThreadAsync(() =>
                    {
                        var readArgs = new object?[] { string.Empty, 110_000, string.Empty };
                        var returnCode = Convert.ToInt32(InvokeCom("JVRead", readArgs, 0, 1, 2));
                        return new JvReadResult(
                            returnCode,
                            readArgs[0]?.ToString() ?? string.Empty,
                            readArgs[2]?.ToString());
                    }, cancellationToken);

                    if (readResult.ReturnCode > 0)
                    {
                        var batch = _parser.ParseText(dataspec, readResult.Text);
                        if (!batch.IsEmpty)
                        {
                            yield return batch;
                        }
                    }
                    else if (readResult.ReturnCode == -1)
                    {
                        _logger.LogDebug("Reached JV file boundary. Dataspec={Dataspec} File={FileName}", dataspec, readResult.FileName);
                        continue;
                    }
                    else if (readResult.ReturnCode == 0)
                    {
                        _logger.LogInformation("JVRead completed. Dataspec={Dataspec}", dataspec);
                        break;
                    }
                    else
                    {
                        throw new InvalidOperationException($"JVRead failed. Dataspec={dataspec} RC={readResult.ReturnCode}");
                    }

                    await Task.Yield();
                }
            }
            finally
            {
                await InvokeOnUiThreadAsync(() =>
                {
                    try
                    {
                        InvokeCom("JVClose");
                    }
                    catch
                    {
                    }
                }, cancellationToken);
            }
        }
    }

    public async IAsyncEnumerable<NormalizedRecordBatch> ReadRealtimeAsync(
        string dataspec,
        string key,
        [System.Runtime.CompilerServices.EnumeratorCancellation] CancellationToken cancellationToken)
    {
        EnsureInitialized();
        ValidateDataspec(dataspec);

        var normalizedKey = string.IsNullOrWhiteSpace(key) ? string.Empty : key.Trim();
        _logger.LogInformation(
            "Opening JV-Link realtime. Dataspec={Dataspec} Key={Key} SavePath={SavePath}",
            dataspec,
            normalizedKey,
            _savePath);

        try
        {
            var openCode = await InvokeOnUiThreadAsync(
                () => Convert.ToInt32(InvokeCom("JVRTOpen", dataspec, normalizedKey)),
                cancellationToken);

            if (openCode != 0)
            {
                throw new InvalidOperationException($"JVRTOpen failed. Dataspec={dataspec} Key={normalizedKey} RC={openCode}");
            }

            while (true)
            {
                cancellationToken.ThrowIfCancellationRequested();
                var readResult = await InvokeOnUiThreadAsync(() =>
                {
                    var readArgs = new object?[] { string.Empty, 110_000, string.Empty };
                    var returnCode = Convert.ToInt32(InvokeCom("JVRead", readArgs, 0, 1, 2));
                    return new JvReadResult(
                        returnCode,
                        readArgs[0]?.ToString() ?? string.Empty,
                        readArgs[2]?.ToString());
                }, cancellationToken);

                if (readResult.ReturnCode > 0)
                {
                    var batch = _parser.ParseText(dataspec, readResult.Text);
                    if (!batch.IsEmpty)
                    {
                        yield return batch;
                    }
                }
                else if (readResult.ReturnCode == -1)
                {
                    continue;
                }
                else if (readResult.ReturnCode == 0)
                {
                    break;
                }
                else
                {
                    throw new InvalidOperationException($"JVRead failed after JVRTOpen. Dataspec={dataspec} Key={normalizedKey} RC={readResult.ReturnCode}");
                }

                await Task.Yield();
            }
        }
        finally
        {
            await InvokeOnUiThreadAsync(() =>
            {
                try
                {
                    InvokeCom("JVClose");
                }
                catch
                {
                }
            }, cancellationToken);
        }
    }

    public async Task<JvOpenProbeResult> ProbeOpenAsync(
        string dataspec,
        string? fromTime,
        int option,
        CancellationToken cancellationToken)
    {
        EnsureInitialized();
        ValidateDataspec(dataspec);

        var normalizedFromTime = string.IsNullOrWhiteSpace(fromTime) ? string.Empty : fromTime.Trim();
        _logger.LogInformation(
            "Probing JVOpen. Dataspec={Dataspec} FromTime={FromTime} Option={Option} SavePath={SavePath}",
            dataspec,
            string.IsNullOrEmpty(normalizedFromTime) ? "<empty>" : normalizedFromTime,
            option,
            _savePath);

        try
        {
            return await InvokeOnUiThreadAsync(() =>
            {
                var openArgs = new object?[] { dataspec, normalizedFromTime, option, 0, 0, string.Empty };
                var returnCode = Convert.ToInt32(InvokeCom("JVOpen", openArgs, 3, 4, 5));
                return new JvOpenProbeResult(
                    dataspec,
                    normalizedFromTime,
                    option,
                    returnCode,
                    Convert.ToInt32(openArgs[3] ?? 0),
                    Convert.ToInt32(openArgs[4] ?? 0),
                    openArgs[5]?.ToString());
            }, cancellationToken);
        }
        finally
        {
            await InvokeOnUiThreadAsync(() =>
            {
                try
                {
                    InvokeCom("JVClose");
                }
                catch
                {
                }
            }, cancellationToken);
        }
    }

    public async Task<JvRtOpenProbeResult> ProbeRtOpenAsync(
        string dataspec,
        string key,
        CancellationToken cancellationToken)
    {
        EnsureInitialized();
        ValidateDataspec(dataspec);

        var normalizedKey = string.IsNullOrWhiteSpace(key) ? string.Empty : key.Trim();
        _logger.LogInformation(
            "Probing JVRTOpen. Dataspec={Dataspec} Key={Key} SavePath={SavePath}",
            dataspec,
            string.IsNullOrEmpty(normalizedKey) ? "<empty>" : normalizedKey,
            _savePath);

        try
        {
            return await InvokeOnUiThreadAsync(() =>
            {
                var returnCode = Convert.ToInt32(InvokeCom("JVRTOpen", dataspec, normalizedKey));
                return new JvRtOpenProbeResult(dataspec, normalizedKey, returnCode);
            }, cancellationToken);
        }
        finally
        {
            await InvokeOnUiThreadAsync(() =>
            {
                try
                {
                    InvokeCom("JVClose");
                }
                catch
                {
                }
            }, cancellationToken);
        }
    }

    public async Task<JvReadTypeScanResult> ScanRtReadTypesAsync(
        string dataspec,
        string key,
        int maxReads,
        IReadOnlySet<string> stopRecordTypes,
        CancellationToken cancellationToken)
    {
        EnsureInitialized();
        ValidateDataspec(dataspec);

        if (maxReads <= 0)
        {
            throw new InvalidOperationException("maxReads must be greater than 0.");
        }

        var normalizedKey = string.IsNullOrWhiteSpace(key) ? string.Empty : key.Trim();
        var typeCounts = new Dictionary<string, int>(StringComparer.OrdinalIgnoreCase);
        var firstSeen = new Dictionary<string, int>(StringComparer.OrdinalIgnoreCase);
        var sourceFiles = new Dictionary<string, string?>(StringComparer.OrdinalIgnoreCase);
        var stoppedByRecordType = false;
        var lastReadCode = 0;

        try
        {
            var openCode = await InvokeOnUiThreadAsync(
                () => Convert.ToInt32(InvokeCom("JVRTOpen", dataspec, normalizedKey)),
                cancellationToken);

            if (openCode != 0)
            {
                return new JvReadTypeScanResult(
                    dataspec,
                    normalizedKey,
                    0,
                    openCode,
                    0,
                    0,
                    null,
                    0,
                    lastReadCode,
                    stoppedByRecordType,
                    typeCounts,
                    firstSeen,
                    sourceFiles);
            }

            var readIndex = 0;
            for (readIndex = 1; readIndex <= maxReads; readIndex++)
            {
                cancellationToken.ThrowIfCancellationRequested();
                var readResult = await InvokeOnUiThreadAsync(() =>
                {
                    var readArgs = new object?[] { string.Empty, 110_000, string.Empty };
                    var returnCode = Convert.ToInt32(InvokeCom("JVRead", readArgs, 0, 1, 2));
                    return new JvReadResult(
                        returnCode,
                        readArgs[0]?.ToString() ?? string.Empty,
                        readArgs[2]?.ToString());
                }, cancellationToken);

                lastReadCode = readResult.ReturnCode;
                if (readResult.ReturnCode == -1)
                {
                    continue;
                }

                if (readResult.ReturnCode <= 0)
                {
                    readIndex--;
                    break;
                }

                var recordType = readResult.Text.Length >= 2 ? readResult.Text[..2] : "<short>";
                typeCounts[recordType] = typeCounts.TryGetValue(recordType, out var count) ? count + 1 : 1;
                if (!firstSeen.ContainsKey(recordType))
                {
                    firstSeen[recordType] = readIndex;
                    sourceFiles[recordType] = readResult.FileName;
                }

                if (stopRecordTypes.Contains(recordType))
                {
                    stoppedByRecordType = true;
                    break;
                }
            }

            return new JvReadTypeScanResult(
                dataspec,
                normalizedKey,
                0,
                openCode,
                0,
                0,
                null,
                Math.Min(readIndex, maxReads),
                lastReadCode,
                stoppedByRecordType,
                typeCounts,
                firstSeen,
                sourceFiles);
        }
        finally
        {
            await InvokeOnUiThreadAsync(() =>
            {
                try
                {
                    InvokeCom("JVClose");
                }
                catch
                {
                }
            }, cancellationToken);
        }
    }

    public async Task<IReadOnlyList<JvReadSampleResult>> DumpReadSamplesAsync(
        string dataspec,
        string? fromTime,
        int option,
        int maxReads,
        string dumpDirectory,
        bool waitDownload,
        CancellationToken cancellationToken)
    {
        EnsureInitialized();
        ValidateDataspec(dataspec);

        if (maxReads <= 0)
        {
            throw new InvalidOperationException("maxReads must be greater than 0.");
        }

        var normalizedFromTime = string.IsNullOrWhiteSpace(fromTime) ? string.Empty : fromTime.Trim();
        var resolvedDumpDirectory = AppPathResolver.Resolve(dumpDirectory);
        Directory.CreateDirectory(resolvedDumpDirectory);

        _logger.LogInformation(
            "Dumping JVRead samples. Dataspec={Dataspec} FromTime={FromTime} Option={Option} SavePath={SavePath} MaxReads={MaxReads} DumpDirectory={DumpDirectory}",
            dataspec,
            string.IsNullOrEmpty(normalizedFromTime) ? "<empty>" : normalizedFromTime,
            option,
            _savePath,
            maxReads,
            resolvedDumpDirectory);

        var results = new List<JvReadSampleResult>();
        try
        {
            var openResult = await InvokeOnUiThreadAsync(() =>
            {
                var openArgs = new object?[] { dataspec, normalizedFromTime, option, 0, 0, string.Empty };
                var returnCode = Convert.ToInt32(InvokeCom("JVOpen", openArgs, 3, 4, 5));
                return new JvOpenResult(
                    returnCode,
                    Convert.ToInt32(openArgs[3] ?? 0),
                    Convert.ToInt32(openArgs[4] ?? 0),
                    openArgs[5]?.ToString());
            }, cancellationToken);

            results.Add(new JvReadSampleResult(
                dataspec,
                normalizedFromTime,
                option,
                openResult.ReturnCode,
                openResult.ReadCount,
                openResult.DownloadCount,
                openResult.LastTimestamp,
                0,
                string.Empty,
                null,
                0,
                null));

            if (openResult.ReturnCode != 0)
            {
                return results;
            }

            if (openResult.DownloadCount > 0 && waitDownload)
            {
                await WaitForDownloadAsync(dataspec, openResult.DownloadCount, cancellationToken);
            }

            for (var index = 1; index <= maxReads; index++)
            {
                cancellationToken.ThrowIfCancellationRequested();
                var readResult = await InvokeOnUiThreadAsync(() =>
                {
                    var readArgs = new object?[] { string.Empty, 110_000, string.Empty };
                    var returnCode = Convert.ToInt32(InvokeCom("JVRead", readArgs, 0, 1, 2));
                    return new JvReadResult(
                        returnCode,
                        readArgs[0]?.ToString() ?? string.Empty,
                        readArgs[2]?.ToString());
                }, cancellationToken);

                if (readResult.ReturnCode <= 0)
                {
                    results.Add(new JvReadSampleResult(
                        dataspec,
                        normalizedFromTime,
                        option,
                        openResult.ReturnCode,
                        openResult.ReadCount,
                        openResult.DownloadCount,
                        openResult.LastTimestamp,
                        index,
                        string.Empty,
                        readResult.FileName,
                        readResult.ReturnCode,
                        null));
                    break;
                }

                var recordType = readResult.Text.Length >= 2 ? readResult.Text[..2] : string.Empty;
                var filePath = Path.Combine(
                    resolvedDumpDirectory,
                    $"{DateTimeOffset.Now:yyyyMMddHHmmss}_{dataspec}_{index:000}_{SanitizeFilePart(recordType)}.txt");
                await File.WriteAllTextAsync(filePath, readResult.Text, cancellationToken);

                results.Add(new JvReadSampleResult(
                    dataspec,
                    normalizedFromTime,
                    option,
                    openResult.ReturnCode,
                    openResult.ReadCount,
                    openResult.DownloadCount,
                    openResult.LastTimestamp,
                    index,
                    recordType,
                    readResult.FileName,
                    readResult.ReturnCode,
                    filePath));
            }

            return results;
        }
        finally
        {
            await InvokeOnUiThreadAsync(() =>
            {
                try
                {
                    InvokeCom("JVClose");
                }
                catch
                {
                }
            }, cancellationToken);
        }
    }

    public async Task<JvReadTypeScanResult> ScanReadTypesAsync(
        string dataspec,
        string? fromTime,
        int option,
        int maxReads,
        bool waitDownload,
        IReadOnlySet<string> stopRecordTypes,
        CancellationToken cancellationToken)
    {
        EnsureInitialized();
        ValidateDataspec(dataspec);

        if (maxReads <= 0)
        {
            throw new InvalidOperationException("maxReads must be greater than 0.");
        }

        var normalizedFromTime = string.IsNullOrWhiteSpace(fromTime) ? string.Empty : fromTime.Trim();
        _logger.LogInformation(
            "Scanning JVRead record types. Dataspec={Dataspec} FromTime={FromTime} Option={Option} SavePath={SavePath} MaxReads={MaxReads} StopRecordTypes={StopRecordTypes}",
            dataspec,
            string.IsNullOrEmpty(normalizedFromTime) ? "<empty>" : normalizedFromTime,
            option,
            _savePath,
            maxReads,
            string.Join("|", stopRecordTypes));

        var typeCounts = new Dictionary<string, int>(StringComparer.OrdinalIgnoreCase);
        var firstSeen = new Dictionary<string, int>(StringComparer.OrdinalIgnoreCase);
        var sourceFiles = new Dictionary<string, string?>(StringComparer.OrdinalIgnoreCase);
        var stoppedByRecordType = false;
        var lastReadCode = 0;

        try
        {
            var openResult = await InvokeOnUiThreadAsync(() =>
            {
                var openArgs = new object?[] { dataspec, normalizedFromTime, option, 0, 0, string.Empty };
                var returnCode = Convert.ToInt32(InvokeCom("JVOpen", openArgs, 3, 4, 5));
                return new JvOpenResult(
                    returnCode,
                    Convert.ToInt32(openArgs[3] ?? 0),
                    Convert.ToInt32(openArgs[4] ?? 0),
                    openArgs[5]?.ToString());
            }, cancellationToken);

            if (openResult.ReturnCode != 0)
            {
                return new JvReadTypeScanResult(
                    dataspec,
                    normalizedFromTime,
                    option,
                    openResult.ReturnCode,
                    openResult.ReadCount,
                    openResult.DownloadCount,
                    openResult.LastTimestamp,
                    0,
                    lastReadCode,
                    stoppedByRecordType,
                    typeCounts,
                    firstSeen,
                    sourceFiles);
            }

            if (openResult.DownloadCount > 0 && waitDownload)
            {
                await WaitForDownloadAsync(dataspec, openResult.DownloadCount, cancellationToken);
            }

            var readIndex = 0;
            for (readIndex = 1; readIndex <= maxReads; readIndex++)
            {
                cancellationToken.ThrowIfCancellationRequested();
                var readResult = await InvokeOnUiThreadAsync(() =>
                {
                    var readArgs = new object?[] { string.Empty, 110_000, string.Empty };
                    var returnCode = Convert.ToInt32(InvokeCom("JVRead", readArgs, 0, 1, 2));
                    return new JvReadResult(
                        returnCode,
                        readArgs[0]?.ToString() ?? string.Empty,
                        readArgs[2]?.ToString());
                }, cancellationToken);

                lastReadCode = readResult.ReturnCode;
                if (readResult.ReturnCode == -1)
                {
                    continue;
                }

                if (readResult.ReturnCode <= 0)
                {
                    readIndex--;
                    break;
                }

                var recordType = readResult.Text.Length >= 2 ? readResult.Text[..2] : "<short>";
                typeCounts[recordType] = typeCounts.TryGetValue(recordType, out var count) ? count + 1 : 1;
                if (!firstSeen.ContainsKey(recordType))
                {
                    firstSeen[recordType] = readIndex;
                    sourceFiles[recordType] = readResult.FileName;
                }

                if (stopRecordTypes.Contains(recordType))
                {
                    stoppedByRecordType = true;
                    break;
                }
            }

            return new JvReadTypeScanResult(
                dataspec,
                normalizedFromTime,
                option,
                openResult.ReturnCode,
                openResult.ReadCount,
                openResult.DownloadCount,
                openResult.LastTimestamp,
                Math.Min(readIndex, maxReads),
                lastReadCode,
                stoppedByRecordType,
                typeCounts,
                firstSeen,
                sourceFiles);
        }
        finally
        {
            await InvokeOnUiThreadAsync(() =>
            {
                try
                {
                    InvokeCom("JVClose");
                }
                catch
                {
                }
            }, cancellationToken);
        }
    }

    public async Task CloseAsync(CancellationToken cancellationToken)
    {
        if (_hostForm is null)
        {
            return;
        }

        try
        {
            await InvokeOnUiThreadAsync(() =>
            {
                try
                {
                    InvokeCom("JVClose");
                }
                catch
                {
                }

                _hostForm.Close();
            }, cancellationToken);
        }
        finally
        {
            if (_uiThreadExitSource is not null)
            {
                await _uiThreadExitSource.Task.WaitAsync(cancellationToken);
            }

            if (_comObject is not null && Marshal.IsComObject(_comObject))
            {
                Marshal.FinalReleaseComObject(_comObject);
            }

            _comObject = null;
            _hostForm = null;
            _hostReadySource = null;
            _uiThreadExitSource = null;
            _uiThread = null;
        }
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
            var status = await InvokeOnUiThreadAsync(() => Convert.ToInt32(InvokeCom("JVStatus")), cancellationToken);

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

    private Task InvokeOnUiThreadAsync(Action action, CancellationToken cancellationToken)
        => InvokeOnUiThreadAsync(
            () =>
            {
                action();
                return true;
            },
            cancellationToken);

    private Task<T> InvokeOnUiThreadAsync<T>(Func<T> func, CancellationToken cancellationToken)
    {
        var hostForm = _hostForm ?? throw new InvalidOperationException("JV-Link host form is not initialized.");
        var completion = new TaskCompletionSource<T>(TaskCreationOptions.RunContinuationsAsynchronously);

        void Run()
        {
            if (cancellationToken.IsCancellationRequested)
            {
                completion.TrySetCanceled(cancellationToken);
                return;
            }

            try
            {
                completion.TrySetResult(func());
            }
            catch (Exception ex)
            {
                completion.TrySetException(ex);
            }
        }

        if (hostForm.IsDisposed)
        {
            throw new InvalidOperationException("JV-Link host form has already been disposed.");
        }

        if (hostForm.InvokeRequired)
        {
            hostForm.BeginInvoke((Action)Run);
        }
        else
        {
            Run();
        }

        return completion.Task;
    }

    private object? InvokeCom(string methodName, params object?[] args)
        => InvokeCom(methodName, args, Array.Empty<int>());

    private object? InvokeCom(string methodName, object?[] args, params int[] byRefIndices)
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

    private void EnsureInitialized()
    {
        if (_hostForm is null || _comObject is null)
        {
            throw new InvalidOperationException("JV-Link is not initialized.");
        }
    }

    private static int ResolveOpenOption(SyncRequest request)
    {
        if (request.OpenOptionOverride.HasValue)
        {
            return request.OpenOptionOverride.Value;
        }

        return request.Mode.ToLowerInvariant() switch
        {
            "race-day" => 2,
            "setup" => 3,
            "history" => 1,
            _ => 1,
        };
    }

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

    private static string SanitizeFilePart(string value)
    {
        if (string.IsNullOrWhiteSpace(value))
        {
            return "empty";
        }

        var invalid = Path.GetInvalidFileNameChars();
        return new string(value.Select(ch => invalid.Contains(ch) ? '_' : ch).ToArray());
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
                "Confirm the exact dataspec string in the JV-Link validation tool.",
            -112 =>
                $"JVOpen failed with return code -112. fromtime '{fromTime}' is invalid. " +
                "JV-Link requires fromtime to be empty, `yyyyMMddHHmmss`, or `yyyyMMddHHmmss-yyyyMMddHHmmss`.",
            -202 =>
                $"JVOpen failed with return code -202. JV-Link rejected dataspec '{dataspec}' with option {option}. " +
                "This typically means the dataspec/fromtime/option combination is not allowed by the SDK.",
            _ =>
                $"JVOpen failed. Dataspec={dataspec} FromTime={fromTime} Option={option} RC={returnCode}"
        };

        return new InvalidOperationException(message);
    }

    private sealed record JvOpenResult(int ReturnCode, int ReadCount, int DownloadCount, string? LastTimestamp);

    private sealed record JvReadResult(int ReturnCode, string Text, string? FileName);

    public sealed record JvOpenProbeResult(
        string Dataspec,
        string FromTime,
        int Option,
        int ReturnCode,
        int ReadCount,
        int DownloadCount,
        string? LastTimestamp);

    public sealed record JvRtOpenProbeResult(
        string Dataspec,
        string Key,
        int ReturnCode);

    public sealed record JvReadSampleResult(
        string Dataspec,
        string FromTime,
        int Option,
        int OpenReturnCode,
        int OpenReadCount,
        int OpenDownloadCount,
        string? LastTimestamp,
        int ReadIndex,
        string RecordType,
        string? SourceFileName,
        int ReadReturnCode,
        string? DumpFilePath);

    public sealed record JvReadTypeScanResult(
        string Dataspec,
        string FromTime,
        int Option,
        int OpenReturnCode,
        int OpenReadCount,
        int OpenDownloadCount,
        string? LastTimestamp,
        int PositiveReads,
        int LastReadReturnCode,
        bool StoppedByRecordType,
        IReadOnlyDictionary<string, int> TypeCounts,
        IReadOnlyDictionary<string, int> FirstSeen,
        IReadOnlyDictionary<string, string?> SourceFiles);

    private sealed class HiddenJvLinkHostForm : Form
    {
        private readonly JvLinkAxHostControl _control;

        public HiddenJvLinkHostForm(string clsid)
        {
            ShowInTaskbar = false;
            FormBorderStyle = FormBorderStyle.FixedToolWindow;
            StartPosition = FormStartPosition.Manual;
            Location = new System.Drawing.Point(-32000, -32000);
            Size = new System.Drawing.Size(1, 1);
            Opacity = 0;

            _control = new JvLinkAxHostControl(clsid);
            ((ISupportInitialize)_control).BeginInit();
            _control.Dock = DockStyle.Fill;

            Controls.Add(_control);
            var _ = Handle;
            ((ISupportInitialize)_control).EndInit();
            _control.CreateControl();
            var __ = _control.Handle;
        }

        public object OcxObject => _control.OcxObject;

        protected override void SetVisibleCore(bool value)
        {
            base.SetVisibleCore(false);
        }
    }

    private sealed class JvLinkAxHostControl : AxHost
    {
        private const string SampleOcxStateBase64 =
            "AAEAAAD/////AQAAAAAAAAAMAgAAAFpTeXN0ZW0uV2luZG93cy5Gb3JtcywgVmVyc2lvbj0xLjAuMzMw" +
            "MC4wLCBDdWx0dXJlPW5ldXRyYWwsIFB1YmxpY0tleVRva2VuPWI3N2E1YzU2MTkzNGUwODkFAQAAACFT" +
            "eXN0ZW0uV2luZG93cy5Gb3Jtcy5BeEhvc3QrU3RhdGUBAAAABERhdGEHAgIAAAAJAwAAAA8DAAAAIQAA" +
            "AAIBAAAAAQAAAAAAAAAAAAAAAAwAAAAABwAAcQcAACIEAAAL";

        public JvLinkAxHostControl(string clsid)
            : base(clsid)
        {
            OcxState = CreateSampleOcxState();
        }

        public object OcxObject => GetOcx();

        private static State CreateSampleOcxState()
        {
            var bytes = Convert.FromBase64String(SampleOcxStateBase64);
            using var stream = new MemoryStream(bytes);
#pragma warning disable SYSLIB0011
            var formatter = new BinaryFormatter();
            return (State)formatter.Deserialize(stream);
#pragma warning restore SYSLIB0011
        }
    }
}
