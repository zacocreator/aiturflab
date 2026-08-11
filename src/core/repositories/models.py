from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Race:
    race_id: str
    date: str
    course_code: str
    course_name: str
    race_no: int
    race_name: str
    distance: int
    surface: str
    turn: str
    weather: str
    track_condition: str
    class_name: str
    post_time: str | None
    field_size: int


@dataclass(frozen=True)
class RaceRunner:
    race_id: str
    horse_id: str
    horse_name: str | None
    frame_no: int
    horse_no: int
    jockey_name: str
    jockey_code: str | None
    trainer_name: str | None
    trainer_code: str | None
    age: int | None
    sex_code: str | None
    carried_weight: float
    body_weight: int | None
    body_weight_diff: int | None
    apprentice_code: str | None
    blinkers: str | None
    running_style_code: str | None
    mining_prediction_time: str | None
    mining_prediction_rank: int | None
    mining_prediction_confidence_plus: float | None
    mining_prediction_confidence_minus: float | None
    status: str
    finish_position: int | None
    finish_time: str | None
    margin: float | None
    corner_order: str | None
    last3f: float | None
    popularity: int | None
    win_odds: float | None
    payout_status: str | None


@dataclass(frozen=True)
class RacecardSnapshot:
    snapshot_id: str
    race_id: str
    source_dataspec: str
    source_record_types: str | None
    captured_at: str
    jv_from_time: str | None
    jv_option: int | None
    status: str
    entry_count: int
    note: str | None


@dataclass(frozen=True)
class RacecardEntry:
    snapshot_id: str
    race_id: str
    horse_id: str
    frame_no: int | None
    horse_no: int
    horse_name: str | None
    jockey_name: str | None
    jockey_code: str | None
    trainer_name: str | None
    trainer_code: str | None
    age: int | None
    sex_code: str | None
    carried_weight: float | None
    apprentice_code: str | None
    blinkers: str | None
    running_style_code: str | None
    entry_status: str
    raw_status: str | None
    mining_prediction_time: str | None
    mining_prediction_rank: int | None
    mining_prediction_confidence_plus: float | None
    mining_prediction_confidence_minus: float | None
    source_fetched_at: str


@dataclass(frozen=True)
class Horse:
    horse_id: str
    horse_name: str
    sex: str
    birth_year: int | None
    trainer_name: str | None
    owner_name: str | None
    breeder_name: str | None
    sire_name: str | None
    dam_name: str | None
    damsire_name: str | None


@dataclass(frozen=True)
class PedigreeAncestor:
    horse_id: str
    ancestor_index: int
    ancestor_registration_number: str | None
    ancestor_name: str | None


@dataclass(frozen=True)
class Payout:
    bet_type: str
    race_id: str
    selection_key: str
    payout: int
