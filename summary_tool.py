import json
import pandas as pd
import numpy as np
import sys

def summarize_json(json_file, start_epoch=None, end_epoch=None, return_series=False):
    with open(json_file, "r") as f:
        data = json.load(f)

    df = pd.DataFrame(data)

    # ensure numeric epochs
    if "received_epoch" in df.columns:
        df["received_epoch"] = pd.to_numeric(df["received_epoch"], errors="coerce")
    if "record_time_epoch" in df.columns:
        df["record_time_epoch"] = pd.to_numeric(df["record_time_epoch"], errors="coerce")

    # convert times to datetime
    for col in ["record_time", "received"]:
        if col in df.columns:
            df[col] = pd.to_datetime(df[col], errors="coerce")

    # filter rows by epochs
    if start_epoch is not None:
        df = df[df["received_epoch"] >= int(start_epoch)]
    if end_epoch is not None:
        df = df[df["received_epoch"] <= int(end_epoch)]

    results = {}
    delay_series = None

    # Delay calculations with gaps
    if "record_time" in df.columns and "received" in df.columns:
        delays = (df["received"] - df["record_time"]).dt.total_seconds() / 60  # minutes
        gaps = df["record_time"].diff().dt.total_seconds()

        # Insert NaN where gap > 60s → matplotlib will show a break
        delays[gaps > 60] = np.nan  

        delay_series = pd.Series(delays.values, index=df["record_time"])

        results["avg_delay_min"] = round(delays.mean(), 2) if not delays.empty else None
        results["max_delay_min"] = round(delays.max(), 2) if not delays.empty else None
        results["avg_delay_s"] = round(delays.mean() * 60, 2) if not delays.empty else None
        results["max_delay_s"] = round(delays.max() * 60, 2) if not delays.empty else None

    # Missing data counts (just for summary, not for plotting separately)
    if "record_time" in df.columns:
        gaps = df["record_time"].diff().dt.total_seconds() / 60
        results["missing_1min"] = int((gaps > 1).sum())
        results["sum_missing"] = int(gaps[gaps > 1].sum())

    if return_series:
        return results, delay_series
    return results


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python summary_tool.py <file.json>")
    else:
        res = summarize_json(sys.argv[1], return_series=True)
        print("Summary:", res[0])
