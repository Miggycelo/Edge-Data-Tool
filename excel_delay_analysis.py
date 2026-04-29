from __future__ import annotations

from dataclasses import dataclass

import pandas as pd


@dataclass
class DelayInstance:
    start_record_time: pd.Timestamp
    end_record_time: pd.Timestamp
    start_received_time: pd.Timestamp
    end_received_time: pd.Timestamp
    duration_seconds: float
    peak_delay_seconds: float
    record_count: int


@dataclass
class MissingWindow:
    previous_record_time: pd.Timestamp
    missing_start_time: pd.Timestamp
    missing_end_time: pd.Timestamp
    next_record_time: pd.Timestamp
    missing_intervals: int
    duration_seconds: float
    nearby_events: list[dict]


def _format_duration(total_seconds: float) -> str:
    total_seconds = max(float(total_seconds), 0.0)
    total_minutes, seconds = divmod(int(round(total_seconds)), 60)
    hours, minutes = divmod(total_minutes, 60)
    if hours:
        return f"{hours}h {minutes}m {seconds}s"
    if minutes:
        return f"{minutes}m {seconds}s"
    return f"{seconds}s"


def _read_event_sheet(file_path: str, event_sheet_name: str) -> pd.DataFrame:
    try:
        event_df = pd.read_excel(file_path, sheet_name=event_sheet_name)
    except ValueError:
        return pd.DataFrame()

    if event_df.empty or "record_time" not in event_df.columns:
        return pd.DataFrame()

    event_df = event_df.copy()
    event_df["record_time"] = pd.to_datetime(event_df["record_time"], errors="coerce", utc=True)
    if "received" in event_df.columns:
        event_df["received"] = pd.to_datetime(event_df["received"], errors="coerce", utc=True)
    event_df = event_df.dropna(subset=["record_time"]).sort_values("record_time").reset_index(drop=True)
    return event_df


def analyze_excel_delay(
    file_path: str,
    sheet_name: str = "Monitor",
    event_sheet_name: str = "Event",
    delay_threshold_seconds: int = 60,
    expected_interval_seconds: int | None = None,
    event_context_seconds: int = 900,
    start_epoch: int | None = None,
    end_epoch: int | None = None,
) -> tuple[dict, pd.DataFrame]:
    df = pd.read_excel(file_path, sheet_name=sheet_name)
    if df.empty:
        raise ValueError(f"The '{sheet_name}' sheet is empty.")

    required_columns = {"record_time", "received"}
    missing_columns = required_columns - set(df.columns)
    if missing_columns:
        missing = ", ".join(sorted(missing_columns))
        raise ValueError(f"Missing required columns in '{sheet_name}': {missing}")

    working = df.copy()
    working["record_time"] = pd.to_datetime(working["record_time"], errors="coerce", utc=True)
    working["received"] = pd.to_datetime(working["received"], errors="coerce", utc=True)
    if "record_time_epoch" in working.columns:
        working["record_time_epoch"] = pd.to_numeric(working["record_time_epoch"], errors="coerce")
    else:
        working["record_time_epoch"] = working["record_time"].astype("int64") // 10**9

    if start_epoch is not None:
        working = working[working["record_time_epoch"] >= int(start_epoch)]
    if end_epoch is not None:
        working = working[working["record_time_epoch"] <= int(end_epoch)]

    working = working.dropna(subset=["record_time", "received"])
    if working.empty:
        raise ValueError("No valid record_time/received rows were found.")

    grouped = (
        working.groupby("record_time", as_index=False)
        .agg(
            received=("received", "max"),
            row_count=("received", "size"),
        )
        .sort_values("record_time")
        .reset_index(drop=True)
    )

    grouped["delay_seconds"] = (grouped["received"] - grouped["record_time"]).dt.total_seconds()
    grouped["delay_minutes"] = grouped["delay_seconds"] / 60.0
    grouped["record_gap_seconds"] = grouped["record_time"].diff().dt.total_seconds()

    positive_gaps = grouped["record_gap_seconds"].dropna()
    if expected_interval_seconds is None:
        if positive_gaps.empty:
            expected_interval_seconds = 60
        else:
            expected_interval_seconds = int(round(positive_gaps.median()))
            if expected_interval_seconds <= 0:
                expected_interval_seconds = 60

    grouped["missing_intervals"] = 0
    grouped["missing_seconds"] = 0.0
    large_gap_mask = grouped["record_gap_seconds"] > expected_interval_seconds
    grouped.loc[large_gap_mask, "missing_intervals"] = (
        (grouped.loc[large_gap_mask, "record_gap_seconds"] / expected_interval_seconds).round().astype(int) - 1
    ).clip(lower=0)
    grouped.loc[large_gap_mask, "missing_seconds"] = (
        grouped.loc[large_gap_mask, "missing_intervals"] * expected_interval_seconds
    )

    grouped["is_delayed"] = grouped["delay_seconds"] > delay_threshold_seconds
    grouped["delay_break"] = (
        grouped["is_delayed"]
        & (
            ~grouped["is_delayed"].shift(fill_value=False)
            | (grouped["record_gap_seconds"] > expected_interval_seconds)
        )
    )
    grouped["delay_group"] = grouped["delay_break"].cumsum().where(grouped["is_delayed"])

    event_df = _read_event_sheet(file_path, event_sheet_name)
    if not event_df.empty:
        if "record_time_epoch" in event_df.columns:
            event_df["record_time_epoch"] = pd.to_numeric(event_df["record_time_epoch"], errors="coerce")
        else:
            event_df["record_time_epoch"] = event_df["record_time"].astype("int64") // 10**9
        if start_epoch is not None:
            event_df = event_df[event_df["record_time_epoch"] >= int(start_epoch)]
        if end_epoch is not None:
            event_df = event_df[event_df["record_time_epoch"] <= int(end_epoch)]

    instances: list[DelayInstance] = []
    delayed_rows = grouped[grouped["is_delayed"]].copy()
    for _, chunk in delayed_rows.groupby("delay_group"):
        if chunk.empty:
            continue
        instances.append(
            DelayInstance(
                start_record_time=chunk["record_time"].iloc[0],
                end_record_time=chunk["record_time"].iloc[-1],
                start_received_time=chunk["received"].iloc[0],
                end_received_time=chunk["received"].iloc[-1],
                duration_seconds=(chunk["record_time"].iloc[-1] - chunk["record_time"].iloc[0]).total_seconds()
                + expected_interval_seconds,
                peak_delay_seconds=float(chunk["delay_seconds"].max()),
                record_count=int(len(chunk)),
            )
        )

    missing_windows: list[MissingWindow] = []
    missing_rows = grouped[grouped["missing_intervals"] > 0].copy()
    for _, row in missing_rows.iterrows():
        previous_record_time = row["record_time"] - pd.Timedelta(seconds=row["record_gap_seconds"])
        missing_start_time = previous_record_time + pd.Timedelta(seconds=expected_interval_seconds)
        missing_end_time = row["record_time"] - pd.Timedelta(seconds=expected_interval_seconds)
        context_start = missing_start_time - pd.Timedelta(seconds=event_context_seconds)
        context_end = row["record_time"] + pd.Timedelta(seconds=event_context_seconds)

        nearby_events: list[dict] = []
        if not event_df.empty:
            matched_events = event_df[
                (event_df["record_time"] >= context_start) & (event_df["record_time"] <= context_end)
            ].copy()
            for _, event_row in matched_events.iterrows():
                nearby_events.append(
                    {
                        "record_time": event_row["record_time"],
                        "received": event_row["received"] if "received" in event_row else pd.NaT,
                        "tag": event_row["tag"] if "tag" in event_row else None,
                        "type": event_row["type"] if "type" in event_row else None,
                        "data": event_row["data"] if "data" in event_row else None,
                    }
                )

        missing_windows.append(
            MissingWindow(
                previous_record_time=previous_record_time,
                missing_start_time=missing_start_time,
                missing_end_time=missing_end_time,
                next_record_time=row["record_time"],
                missing_intervals=int(row["missing_intervals"]),
                duration_seconds=float(row["missing_seconds"]),
                nearby_events=nearby_events,
            )
        )

    total_missing_seconds = float(grouped["missing_seconds"].sum())
    total_missing_records = int(grouped["missing_intervals"].sum())
    total_delayed_record_time = float(len(delayed_rows) * expected_interval_seconds)
    total_delayed_span_seconds = float(sum(item.duration_seconds for item in instances))

    summary = {
        "source_file": file_path,
        "sheet_name": sheet_name,
        "start_epoch": int(start_epoch) if start_epoch is not None else None,
        "end_epoch": int(end_epoch) if end_epoch is not None else None,
        "expected_interval_seconds": expected_interval_seconds,
        "delay_threshold_seconds": int(delay_threshold_seconds),
        "total_records": int(len(grouped)),
        "delayed_record_count": int(len(delayed_rows)),
        "delay_instance_count": int(len(instances)),
        "total_delayed_record_seconds": total_delayed_record_time,
        "total_delayed_record_display": _format_duration(total_delayed_record_time),
        "total_delayed_span_seconds": total_delayed_span_seconds,
        "total_delayed_span_display": _format_duration(total_delayed_span_seconds),
        "max_delay_seconds": float(grouped["delay_seconds"].max()),
        "max_delay_display": _format_duration(float(grouped["delay_seconds"].max())),
        "avg_delay_seconds": float(grouped["delay_seconds"].mean()),
        "avg_delay_display": _format_duration(float(grouped["delay_seconds"].mean())),
        "total_missing_records": total_missing_records,
        "total_missing_seconds": total_missing_seconds,
        "total_missing_display": _format_duration(total_missing_seconds),
        "event_sheet_name": event_sheet_name,
        "event_context_seconds": int(event_context_seconds),
        "instances": instances,
        "missing_windows": missing_windows,
        "missing_window_count": int(len(missing_windows)),
        "missing_data_instance_count": int(len(missing_windows)),
        "event_count_loaded": int(len(event_df)),
        "events_df": event_df,
    }

    return summary, grouped
