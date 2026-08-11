# Sync Preflight Checklist

`sync` を実行する前に、以下を確認する。

## 1. SDK / ビルド

- JRA-VAN SDK がローカルにインストールされている
- `JVData_Struct.cs` の配置場所を把握している
- `JVLINK_SDK_STRUCT_PATH` が設定されている
- `dotnet build E:\keiba-media-platform\jvlink-batch\JvDataBatch.sln` が通る

## 2. 設定ファイル

- `jvlink-batch/src/JvDataBatch/appsettings.example.json` は共通の既定値として存在する
- ローカル上書きが必要な場合は `jvlink-batch/src/JvDataBatch/appsettings.local.json` を使う
- `appsettings.local.json` に実秘密情報をコミットしない
- `appsettings.local.json` の `Dataspecs` は初回MVPでは `RACE,DIFN` のみにする

## 3. パス設定

- `JvLink.SavePath` が `E:\jravan\cache` になっている
- 本番相当DBは `E:\jravan\jravan.db`
- 検証用DBは `E:\jravan\jravan_mvp_test.db`
- `Storage.ParquetDirectory` は `E:\jravan\parquet`

## 4. DB保護

- 既存の `E:\jravan\jravan.db` を今回の確認で使わない
- 今回の確認は `E:\jravan\jravan_mvp_test.db` に限定する
- 本番相当DBに対する操作前にバックアップ方針を確認する

## 5. 実行モード

- 初回MVPは `RACE,DIFN` で開始する
- `WH / SLOP / WOOD` はまだ追加しない
- `sync --mode incremental` はまだ実行しない

## 6. setup 要否

- `E:\jravan\cache` を JV-Link がまだ初期化していない場合のみ `sync --mode setup` が必要
- すでに同じ cache path で運用済みなら通常は `sync --mode incremental` を使う
- cache path を変更した場合は setup 要否を再判定する

## 7. 事前確認コマンド

- ビルド確認

```powershell
dotnet build E:\keiba-media-platform\jvlink-batch\JvDataBatch.sln
```

- 検証用DB初期化

```powershell
E:\keiba-media-platform\jvlink-batch\src\JvDataBatch\bin\Debug\net8.0-windows\JvDataBatch.exe init-db
```

- 検証用DB行数確認

```powershell
E:\keiba-media-platform\jvlink-batch\src\JvDataBatch\bin\Debug\net8.0-windows\JvDataBatch.exe db-summary
```

## 8. 次に使う想定コマンド

cache path が未初期化なら:

```powershell
E:\keiba-media-platform\jvlink-batch\src\JvDataBatch\bin\Debug\net8.0-windows\JvDataBatch.exe sync --mode setup
```

cache path が初期化済みなら:

```powershell
E:\keiba-media-platform\jvlink-batch\src\JvDataBatch\bin\Debug\net8.0-windows\JvDataBatch.exe sync --mode incremental
```

必要に応じて `--config` で別設定ファイルを明示してもよい。
