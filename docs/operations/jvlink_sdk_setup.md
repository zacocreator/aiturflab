# JV-Link SDK Setup

## 目的

`jvlink-batch` をビルドするために必要な `JVData_Struct.cs` の参照方法を定義する。

このプロジェクトでは、SDK ファイルをリポジトリへ同梱しない。
各ローカル環境でインストール済み JRA-VAN SDK のファイルを参照する。

## 必要なもの

- Windows 環境
- JRA-VAN Data Lab. SDK のローカルインストール
- `JVData_Struct.cs` の配置場所を特定できること

## 設定方法

`JVLINK_SDK_STRUCT_PATH` 環境変数へ `JVData_Struct.cs` のフルパスを設定する。

PowerShell 例:

```powershell
$env:JVLINK_SDK_STRUCT_PATH = 'C:\path\to\JVData_Struct.cs'
```

永続化する場合:

```powershell
setx JVLINK_SDK_STRUCT_PATH "C:\path\to\JVData_Struct.cs"
```

またはビルド時に MSBuild プロパティで直接渡してもよい。

```powershell
dotnet build E:\keiba-media-platform\jvlink-batch\JvDataBatch.sln /p:JvDataStructPath="C:\path\to\JVData_Struct.cs"
```

## プロジェクト側の仕組み

- `jvlink-batch/Directory.Build.props`
  - `JVLINK_SDK_STRUCT_PATH` を `JvDataStructPath` へ受け渡す
- `jvlink-batch/src/JvDataBatch/JvDataBatch.csproj`
  - `JvDataStructPath` を使って SDK ファイルをコンパイルへ含める

SDK パスが設定されていない場合、ビルド時に明示的なエラーを出す。

## 確認方法

以下でビルドが通れば設定完了。

```powershell
dotnet build E:\keiba-media-platform\jvlink-batch\JvDataBatch.sln
```

## 注意

- `csproj` にローカル PC 固有の絶対パスは直書きしない
- SDK のインストール先は環境によって異なる前提で扱う
- SDK の再配布条件が変わる可能性があるため、同梱方式には切り替えない
