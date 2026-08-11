namespace JvDataBatch.App;

public sealed record SyncRequest(
    string Mode,
    string? From,
    string? To,
    string? DataspecOverride = null,
    int? OpenOptionOverride = null);
