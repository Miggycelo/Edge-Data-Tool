import os
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd

from excel_delay_analysis import analyze_excel_delay

Y_AXIS_MAX_MINUTES = 30.0


def format_timestamp(value: pd.Timestamp) -> str:
    if pd.isna(value):
        return "-"
    return value.tz_convert("UTC").strftime("%Y-%m-%d %H:%M:%S UTC")


def summarize_events(events: list[dict], limit: int = 3) -> str:
    if not events:
        return "-"
    parts = []
    for event in events[:limit]:
        tag = event.get("tag")
        event_type = event.get("type") or "Event"
        event_time = format_timestamp(event.get("record_time"))
        parts.append(f"{event_time} | {event_type} {tag}")
    if len(events) > limit:
        parts.append(f"... +{len(events) - limit} more")
    return "; ".join(parts)


def build_event_label(event_row: pd.Series) -> str:
    tag = event_row.get("tag")
    event_type = event_row.get("type") or "Event"
    return f"{event_type} {tag}"


def build_summary_text(summary: dict) -> str:
    lines = [
        f"File: {os.path.basename(summary['source_file'])}",
        f"Delayed instances: {summary['delay_instance_count']}",
        f"Delayed records: {summary['delayed_record_count']}",
        f"Missing Data Instances: {summary['missing_data_instance_count']}",
        f"Total Delay Span: {summary['total_delayed_span_display']}",
        f"Total delayed record time: {summary['total_delayed_record_display']}",
        f"Missing data: {summary['total_missing_records']} records ({summary['total_missing_display']})",
        f"Average Delay: {summary['avg_delay_display']}",
        f"Maximum Delay: {summary['max_delay_display']}",
    ]
    return "\n".join(lines)


def populate_instances(tree: ttk.Treeview, summary: dict) -> None:
    tree.delete(*tree.get_children())
    for index, instance in enumerate(summary["instances"], start=1):
        tree.insert(
            "",
            "end",
            values=(
                index,
                format_timestamp(instance.start_record_time),
                format_timestamp(instance.end_record_time),
                format_timestamp(instance.start_received_time),
                format_timestamp(instance.end_received_time),
                f"{instance.duration_seconds / 60:.1f} min",
                f"{instance.peak_delay_seconds / 60:.1f} min",
                instance.record_count,
            ),
        )


def populate_missing_windows(tree: ttk.Treeview, summary: dict) -> None:
    tree.delete(*tree.get_children())
    for index, window in enumerate(summary["missing_windows"], start=1):
        tree.insert(
            "",
            "end",
            values=(
                index,
                format_timestamp(window.previous_record_time),
                format_timestamp(window.missing_start_time),
                format_timestamp(window.missing_end_time),
                format_timestamp(window.next_record_time),
                window.missing_intervals,
                f"{window.duration_seconds / 60:.1f} min",
                summarize_events(window.nearby_events),
            ),
        )


def plot_delay(summary: dict, data: pd.DataFrame, selected_event_keys: set[tuple]) -> None:
    fig, ax = plt.subplots(figsize=(13, 6))
    ax.plot(data["record_time"], data["delay_minutes"], color="teal", linewidth=1.6, label="Delay")
    y_max = Y_AXIS_MAX_MINUTES

    for index, instance in enumerate(summary["instances"], start=1):
        ax.axvspan(instance.start_record_time, instance.end_record_time, color="tomato", alpha=0.18)

        mid_x = instance.start_record_time + (instance.end_record_time - instance.start_record_time) / 2
        start_row = data.loc[data["record_time"] == instance.start_record_time]
        start_delay_minutes = float(start_row["delay_minutes"].iloc[0]) if not start_row.empty else (instance.peak_delay_seconds / 60.0)
        label_offset = -50 if index % 2 else -80
        ax.annotate(
            (
                f"Delay #{index}\n"
                f"Start: {instance.start_record_time.strftime('%m-%d %H:%M')}\n"
                f"End: {instance.end_record_time.strftime('%m-%d %H:%M')}"
            ),
            xy=(instance.start_record_time, start_delay_minutes),
            xytext=(0, label_offset),
            textcoords="offset points",
            ha="center",
            va="top",
            fontsize=8,
            bbox={"boxstyle": "round,pad=0.25", "fc": "white", "ec": "tomato", "alpha": 0.9},
            arrowprops={"arrowstyle": "->", "color": "tomato", "lw": 1.2},
            annotation_clip=True,
        )

    for index, window in enumerate(summary["missing_windows"], start=1):
        ax.axvspan(window.missing_start_time, window.next_record_time, color="gold", alpha=0.18)
        anchor_time = window.next_record_time
        anchor_row = data.loc[data["record_time"] == anchor_time]
        anchor_y = float(anchor_row["delay_minutes"].iloc[0]) if not anchor_row.empty else 0.0
        ax.annotate(
            (
                f"Missing #{index}\n"
                f"Start: {window.missing_start_time.strftime('%Y-%m-%d %H:%M')}\n"
                f"End: {window.missing_end_time.strftime('%Y-%m-%d %H:%M')}\n"
                f"Duration: {window.duration_seconds / 60:.1f} min"
            ),
            xy=(anchor_time, anchor_y),
            xytext=(18, -42),
            textcoords="offset points",
            ha="left",
            va="top",
            fontsize=8,
            color="red",
            bbox={"boxstyle": "round,pad=0.25", "fc": "white", "ec": "red", "alpha": 0.95},
            arrowprops={"arrowstyle": "->", "color": "red", "lw": 1.5},
            annotation_clip=True,
        )

    event_df = summary.get("events_df", pd.DataFrame())
    if selected_event_keys and not event_df.empty:
        plotted_label = False
        filtered_events = event_df[
            event_df.apply(lambda row: (row.get("type"), row.get("tag")) in selected_event_keys, axis=1)
        ].copy()

        for _, event_row in filtered_events.iterrows():
            event_time = event_row.get("record_time")
            if pd.isna(event_time):
                continue

            nearest_idx = (data["record_time"] - event_time).abs().idxmin()
            x_val = data.loc[nearest_idx, "record_time"]
            y_val = data.loc[nearest_idx, "delay_minutes"]
            event_label = build_event_label(event_row)

            ax.scatter(
                [x_val],
                [y_val],
                color="purple",
                s=26,
                zorder=4,
                label="Selected events" if not plotted_label else None,
            )
            plotted_label = True
            ax.annotate(
                f"{event_label}\n{event_time.strftime('%m-%d %H:%M')}",
                xy=(x_val, y_val),
                xytext=(10, -24),
                textcoords="offset points",
                ha="left",
                va="top",
                fontsize=7,
                bbox={"boxstyle": "round,pad=0.2", "fc": "lavender", "ec": "purple", "alpha": 0.9},
                arrowprops={"arrowstyle": "->", "color": "purple", "lw": 1.0},
                annotation_clip=True,
            )

    ax.set_title(f"Delay Analysis - {os.path.basename(summary['source_file'])}")
    ax.set_xlabel("Record Time")
    ax.set_ylabel("Delay (minutes)")
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m-%d\n%H:%M", tz=mdates.UTC))
    ax.grid(True, linestyle="--", alpha=0.35)
    ax.legend(loc="upper right")
    ax.set_ylim(bottom=0, top=y_max)
    fig.autofmt_xdate()
    fig.subplots_adjust(top=0.86)
    plt.tight_layout(rect=(0, 0, 1, 0.93))
    plt.show()


def main() -> None:
    current = {"summary": None, "data": None, "event_vars": {}}

    root = tk.Tk()
    root.title("Excel Delay Analyzer")
    bundle_dir = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    logo_path = os.path.join(bundle_dir, "Logo.ico")
    if os.path.exists(logo_path):
        root.iconbitmap(logo_path)
    root.geometry("1180x760")

    root.grid_rowconfigure(0, weight=1)
    root.grid_rowconfigure(1, weight=0)
    root.grid_columnconfigure(0, weight=1)

    canvas_holder = ttk.Frame(root)
    canvas_holder.grid(row=0, column=0, sticky="nsew")
    canvas_holder.grid_rowconfigure(0, weight=1)
    canvas_holder.grid_columnconfigure(0, weight=1)

    content_canvas = tk.Canvas(canvas_holder, highlightthickness=0)
    content_canvas.grid(row=0, column=0, sticky="nsew")
    content_scrollbar = ttk.Scrollbar(canvas_holder, orient="vertical", command=content_canvas.yview)
    content_scrollbar.grid(row=0, column=1, sticky="ns")
    content_canvas.configure(yscrollcommand=content_scrollbar.set)

    container = ttk.Frame(content_canvas, padding=12)
    content_window = content_canvas.create_window((0, 0), window=container, anchor="nw")

    def update_scroll_region(_event=None) -> None:
        content_canvas.configure(scrollregion=content_canvas.bbox("all"))

    def resize_inner_frame(event) -> None:
        content_canvas.itemconfigure(content_window, width=event.width)

    container.bind("<Configure>", update_scroll_region)
    content_canvas.bind("<Configure>", resize_inner_frame)

    controls = ttk.Frame(container)
    controls.pack(fill="x")

    ttk.Label(controls, text="Delay threshold (seconds):").pack(side="left")
    threshold_var = tk.StringVar(value="60")
    ttk.Entry(controls, textvariable=threshold_var, width=10).pack(side="left", padx=(6, 16))

    ttk.Label(controls, text="Start epoch:").pack(side="left")
    start_epoch_var = tk.StringVar()
    ttk.Entry(controls, textvariable=start_epoch_var, width=14).pack(side="left", padx=(6, 16))

    ttk.Label(controls, text="End epoch:").pack(side="left")
    end_epoch_var = tk.StringVar()
    ttk.Entry(controls, textvariable=end_epoch_var, width=14).pack(side="left", padx=(6, 0))

    summary_text = tk.Text(container, height=12, wrap="word")
    summary_text.pack(fill="x", pady=(12, 12))
    summary_text.tag_configure("highlight", font=("Segoe UI", 10, "bold"), foreground="darkred")

    event_frame = ttk.LabelFrame(container, text="Select Events To Display On Graph", padding=8)
    event_frame.pack(fill="x", pady=(0, 12))

    event_canvas = tk.Canvas(event_frame, height=110, highlightthickness=0)
    event_canvas.pack(side="left", fill="both", expand=True)
    event_scrollbar = ttk.Scrollbar(event_frame, orient="vertical", command=event_canvas.yview)
    event_scrollbar.pack(side="right", fill="y")
    event_canvas.configure(yscrollcommand=event_scrollbar.set)

    event_inner = ttk.Frame(event_canvas)
    event_canvas_window = event_canvas.create_window((0, 0), window=event_inner, anchor="nw")

    event_inner.bind("<Configure>", lambda _e: event_canvas.configure(scrollregion=event_canvas.bbox("all")))
    event_canvas.bind(
        "<Configure>",
        lambda e: event_canvas.itemconfigure(event_canvas_window, width=e.width),
    )

    ttk.Label(container, text="Delay Instances").pack(anchor="w")
    columns = (
        "instance",
        "start_record",
        "end_record",
        "start_received",
        "end_received",
        "duration",
        "peak_delay",
        "records",
    )
    tree = ttk.Treeview(container, columns=columns, show="headings", height=18)
    headings = {
        "instance": "Instance",
        "start_record": "Start Delay Record Time",
        "end_record": "End Delay Record Time",
        "start_received": "Start Received Time",
        "end_received": "End Received Time",
        "duration": "Duration",
        "peak_delay": "Peak Delay",
        "records": "Records",
    }
    widths = {
        "instance": 70,
        "start_record": 180,
        "end_record": 180,
        "start_received": 180,
        "end_received": 180,
        "duration": 90,
        "peak_delay": 90,
        "records": 70,
    }
    for name in columns:
        tree.heading(name, text=headings[name])
        tree.column(name, width=widths[name], anchor="center")

    tree.pack(fill="both", expand=True, pady=(0, 12))

    ttk.Label(container, text="Missing Data Instances").pack(anchor="w")
    missing_columns = (
        "instance",
        "prev_record",
        "missing_start",
        "missing_end",
        "next_record",
        "missed_records",
        "duration",
        "nearby_events",
    )
    missing_tree = ttk.Treeview(container, columns=missing_columns, show="headings", height=8)
    missing_headings = {
        "instance": "Instance",
        "prev_record": "Previous Record Time",
        "missing_start": "Missing Start Time",
        "missing_end": "Missing End Time",
        "next_record": "Next Record Time",
        "missed_records": "Missing Records",
        "duration": "Duration",
        "nearby_events": "Nearby Events",
    }
    missing_widths = {
        "instance": 60,
        "prev_record": 170,
        "missing_start": 170,
        "missing_end": 170,
        "next_record": 170,
        "missed_records": 100,
        "duration": 90,
        "nearby_events": 420,
    }
    for name in missing_columns:
        missing_tree.heading(name, text=missing_headings[name])
        missing_tree.column(name, width=missing_widths[name], anchor="center")

    missing_tree.pack(fill="both", expand=True)

    button_row = ttk.Frame(container)
    button_row.pack(fill="x", pady=(12, 0))

    footer = ttk.Frame(root, padding=(12, 8))
    footer.grid(row=1, column=0, sticky="ew")
    footer.grid_columnconfigure(0, weight=1)

    def populate_event_checkboxes(summary: dict) -> None:
        current["event_vars"] = {}
        for widget in event_inner.winfo_children():
            widget.destroy()

        event_df = summary.get("events_df", pd.DataFrame())
        if event_df.empty:
            ttk.Label(event_inner, text="No events found in the Event sheet.").grid(row=0, column=0, sticky="w")
            return

        unique_events = (
            event_df[["type", "tag"]]
            .drop_duplicates()
            .sort_values(["type", "tag"], na_position="last")
            .reset_index(drop=True)
        )

        for index, row in unique_events.iterrows():
            key = (row.get("type"), row.get("tag"))
            var = tk.BooleanVar(value=False)
            current["event_vars"][key] = var
            ttk.Checkbutton(
                event_inner,
                text=build_event_label(row),
                variable=var,
            ).grid(row=index // 3, column=index % 3, sticky="w", padx=6, pady=2)

    def load_file() -> None:
        file_path = filedialog.askopenfilename(filetypes=[("Excel files", "*.xlsx;*.xls")])
        if not file_path:
            return

        try:
            threshold = int(threshold_var.get().strip() or "60")
            start_epoch = int(start_epoch_var.get().strip()) if start_epoch_var.get().strip() else None
            end_epoch = int(end_epoch_var.get().strip()) if end_epoch_var.get().strip() else None
            summary, data = analyze_excel_delay(
                file_path,
                delay_threshold_seconds=threshold,
                start_epoch=start_epoch,
                end_epoch=end_epoch,
            )
        except Exception as exc:
            messagebox.showerror("Analysis Error", str(exc))
            return

        current["summary"] = summary
        current["data"] = data
        summary_text.delete("1.0", "end")
        summary_text.insert("1.0", build_summary_text(summary))
        highlight_prefixes = [
            "Average Delay:",
            "Maximum Delay:",
            "Total Delay Span:",
            "Missing data:",
        ]
        for prefix in highlight_prefixes:
            start = summary_text.search(prefix, "1.0", "end")
            if start:
                end = f"{start} lineend"
                summary_text.tag_add("highlight", start, end)
        populate_instances(tree, summary)
        populate_missing_windows(missing_tree, summary)
        populate_event_checkboxes(summary)

    def show_plot() -> None:
        if current["summary"] is None or current["data"] is None:
            messagebox.showinfo("No Data", "Load an Excel file first.")
            return
        selected_event_keys = {
            key for key, var in current["event_vars"].items() if var.get()
        }
        plot_delay(current["summary"], current["data"], selected_event_keys)

    ttk.Button(footer, text="Open Excel File", command=load_file).pack(side="left")
    ttk.Button(footer, text="Plot Delay Graph", command=show_plot).pack(side="left", padx=8)
    ttk.Button(footer, text="Close", command=root.destroy).pack(side="right")

    root.mainloop()


if __name__ == "__main__":
    main()
