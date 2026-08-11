using JvDataBatch.App;
using JvDataBatch.JvLink.Models;

namespace JvDataBatch.JvLink;

public interface IJvLinkClient
{
    Task InitializeAsync(CancellationToken cancellationToken);
    IAsyncEnumerable<NormalizedRecordBatch> ReadAsync(SyncRequest request, CancellationToken cancellationToken);
    IAsyncEnumerable<NormalizedRecordBatch> ReadRealtimeAsync(string dataspec, string key, CancellationToken cancellationToken);
    Task CloseAsync(CancellationToken cancellationToken);
}
