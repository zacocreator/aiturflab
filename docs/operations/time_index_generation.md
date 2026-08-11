# Time Index Generation

## 目的

`result_time_index_scores` と `time_index_baselines` を手動で生成・再生成するための運用手順です。

現時点では差分生成は行いません。毎回、対象期間をまとめて全再生成します。

## 前提

- DB: `E:\jravan\jravan_mvp_2016_2024_race_difn.db`
- feature version: `feature_v0.1.0`
- 生成元データ:
  - `races`
  - `results`
- 現在の Time Index 設定:
  - `seconds_to_point = 5`
  - `base_time_score clamp = 30..100`
  - `time_index_score clamp = 0..110`
  - baseline fallback
    - `exact_class`
    - `no_class`
    - `course_surface_distance`
  - confidence cap
    - `exact_class: 1.0`
    - `no_class: 0.8`
    - `course_surface_distance: 0.6`
    - `none: 0.0`

## 小範囲確認

まずは小さな期間で生成確認を行います。

```powershell
python E:\keiba-media-platform\scripts\generate_time_index_mvp.py --db-path E:\jravan\jravan_mvp_2016_2024_race_difn.db --start-date 2024-01-01 --end-date 2024-01-31
```

## 2024年通年の再生成

```powershell
python E:\keiba-media-platform\scripts\generate_time_index_mvp.py --db-path E:\jravan\jravan_mvp_2016_2024_race_difn.db --start-date 2024-01-01 --end-date 2024-12-31
```

## 2016年以降の全再生成

```powershell
python E:\keiba-media-platform\scripts\generate_time_index_mvp.py --db-path E:\jravan\jravan_mvp_2016_2024_race_difn.db --start-date 2016-01-01 --end-date 2024-12-31
```

将来 2025年以降を取り込んだ後は、終了日だけ更新します。

例:

```powershell
python E:\keiba-media-platform\scripts\generate_time_index_mvp.py --db-path E:\jravan\jravan_mvp_2016_2024_race_difn.db --start-date 2016-01-01 --end-date 2026-07-08
```

## 生成後の確認

### 件数確認

```powershell
@'
import sqlite3
conn = sqlite3.connect(r'E:\jravan\jravan_mvp_2016_2024_race_difn.db')
cur = conn.cursor()
print('time_index_baselines', cur.execute("select count(*) from time_index_baselines").fetchone()[0])
print('result_time_index_scores', cur.execute("select count(*) from result_time_index_scores").fetchone()[0])
conn.close()
'@ | python -
```

### 分布確認

```powershell
@'
import sqlite3
conn = sqlite3.connect(r'E:\jravan\jravan_mvp_2016_2024_race_difn.db')
cur = conn.cursor()
print(cur.execute("""
select
  min(time_index_score),
  max(time_index_score),
  round(avg(time_index_score), 3)
from result_time_index_scores
where feature_version = 'feature_v0.1.0'
""").fetchone())
conn.close()
'@ | python -
```

### baseline 未検出確認

```powershell
@'
import sqlite3
conn = sqlite3.connect(r'E:\jravan\jravan_mvp_2016_2024_race_difn.db')
cur = conn.cursor()
print(cur.execute("""
select count(*)
from result_time_index_scores
where feature_version = 'feature_v0.1.0'
  and baseline_id is null
""").fetchone()[0])
conn.close()
'@ | python -
```

## 生成失敗時の確認ポイント

- `races` / `results` に対象期間のデータが入っているか
- `finish_time='0000'` のような欠損が多すぎないか
- `baseline_id is null` が急増していないか
- `time_index_score >= 110` が出ていないか
- 特殊条件や海外コードに未検出が偏っていないか

## 現時点の運用方針

- 差分 Time Index 生成はまだ実装しない
- 週次更新後は `2016-01-01` から当日までを全再生成する
- 全再生成でも実行時間が短いため、まずは単純な運用を優先する

