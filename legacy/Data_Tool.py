import tkinter as tk
from tkinter import filedialog, ttk, messagebox
import os
import sys
import subprocess
import json
import matplotlib.pyplot as plt
import seaborn as sns 
import pandas as pd

# import helper scripts
import summary_tool
import json_to_excel


# Utility for PyInstaller-safe path resolution
def resource_path(relative_path):
    """Get absolute path to resource, works for dev and PyInstaller"""
    try:
        base_path = sys._MEIPASS  # PyInstaller temp folder
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)


def open_excel(file_path):
    """Open Excel file with default app."""
    if sys.platform.startswith("win"):
        os.startfile(file_path)
    elif sys.platform == "darwin":
        subprocess.call(["open", file_path])
    else:
        subprocess.call(["xdg-open", file_path])


def handle_files(file_paths, results_frame, canvas, inner_frame):
    # Clear old results
    for widget in inner_frame.winfo_children():
        widget.destroy()

    inner_frame.file_paths = file_paths

    for i, file_path in enumerate(file_paths):
        try:
            # Summary and data for plotting
            start_val = start_entry.get().strip()
            end_val = end_entry.get().strip()
            summary, delays = summary_tool.summarize_json(
                file_path,
                start_epoch=int(start_val) if start_val else None,
                end_epoch=int(end_val) if end_val else None,
                return_series=True
            )

            frame = ttk.Frame(inner_frame, relief="solid", borderwidth=1, padding=5)
            frame.grid(row=i // 2, column=i % 2, padx=5, pady=5, sticky="nsew")

            lbl = tk.Label(
                frame,
                text=(f"{os.path.basename(file_path)}\n"
                      f"1 Min Missing Data: {summary.get('missing_1min')}\n"
                      f"Total Missing Data: {summary.get('sum_missing')}\n"
                      f"Average Data Delay (s): {summary.get('avg_delay_s')}\n"
                      f"Average Data Delay (min): {summary.get('avg_delay_min')}\n"
                      f"Max Delay (s): {summary.get('max_delay_s')}\n"
                      f"Max Delay (min): {summary.get('max_delay_min')}"),
                justify="left",
                anchor="w",
            )
            lbl.pack(side="left", fill="x", expand=True)

            # --- Graph Button ---
            def plot_data(d=delays, source_file=file_path):
                global events_data
                if d is None or d.empty:
                    messagebox.showinfo("Graph", "No data available for plotting.")
                    if "events_data" not in globals():
                        events_data = []
                    return

                # Convert to DataFrame for seaborn
                df = d.reset_index()
                df.columns = ["record_time", "delay_min"]

                sns.set_theme(style="whitegrid")
                plt.figure(figsize=(9, 4))
                sns.set_context("paper")
                sns.lineplot(x="record_time", y="delay_min", data=df, color="teal", linewidth=1, ci=None)
                

                # -- Overlay Selected Event Markers --
                if event_vars and events_data:
                    for item in events_data:
                        tag = item.get("tag")
                        if tag in event_vars and event_vars[tag].get():
                            timestamp = item.get("record_time_epoch") or item.get("time_epoch")
                            if timestamp:
                                # ensure df.record_time is datetime
                                if not pd.api.types.is_datetime64_any_dtype(df["record_time"]):
                                    df["record_time"] = pd.to_datetime(df["record_time"], unit='s', errors='coerce')

                                # convert record_time to numeric epoch seconds (handles tz-aware and tz-naive)
                                df["__epoch_s"] = df["record_time"].apply(
                                    lambda ts: float(ts.timestamp()) if pd.notnull(ts) else float("nan")
                                )

                                # normalize event timestamp to seconds (adjust if your timestamps are ms)
                                try:
                                    ts_epoch = float(timestamp)
                                    # if your timestamps are milliseconds, uncomment next line:
                                    # ts_epoch = ts_epoch / 1000.0
                                except Exception:
                                    ts_epoch = pd.to_datetime(timestamp).timestamp()

                                # find closest index using numeric epoch values
                                closest_idx = (df["__epoch_s"] - ts_epoch).abs().idxmin()
                                x_val = df.loc[closest_idx, "record_time"]
                                y_val = df.loc[closest_idx, "delay_min"]

                                # draw marker and arrowed annotation
                                # removed plt.scatter to hide the "X" marker
                                plt.annotate(
                                    f"Tag {tag}",
                                    xy=(x_val, y_val),
                                    xytext=(20, 12),
                                    textcoords="offset points",
                                    ha="left",
                                    va="bottom",
                                    fontsize=8,
                                    color="red",
                                    bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="red", alpha=0.7),
                                    arrowprops=dict(arrowstyle="->", color="red", lw=1.2)
                                )

                                # optional: drop helper column
                                df.drop(columns="__epoch_s", inplace=True)
                # Add title from filename
                plt.title(f"{os.path.basename(source_file)}", fontsize=12, fontweight="bold")

                plt.xlabel("Record Time")
                plt.ylabel("Data (minutes delay)")
                plt.xticks(rotation=30)
                plt.tight_layout()
                plt.show()

            # Replace old button
            btn_data = ttk.Button(frame, text="Graph Data", command=plot_data)
            btn_data.pack(side="right", padx=2)

            # --- Convert to Excel button ---
            def convert_single(f=file_path):
                try:
                    with open(f, "r") as jf:
                        rows = json.load(jf)
                    output_path = json_to_excel.create_dynamic_excel_file(
                        rows,
                        ["STATUS", "EVENT", "RAW_DATA"],
                        output_directory=os.path.dirname(f),
                    )
                    messagebox.showinfo("Success", f"Excel file created:\n{output_path}")
                except Exception as e:
                    messagebox.showerror("Error", str(e))

            btn_convert = ttk.Button(frame, text="Convert to Excel", command=convert_single)
            btn_convert.pack(side="right")

        except Exception as e:
            messagebox.showerror("Error", str(e))

    canvas.update_idletasks()
    canvas.configure(scrollregion=canvas.bbox("all"))


def on_select_files(results_frame, canvas, inner_frame):
    files = filedialog.askopenfilenames(filetypes=[("JSON files", "*.json")])
    if files:
        handle_files(files, results_frame, canvas, inner_frame)


def convert_all(inner_frame):
    if not hasattr(inner_frame, "file_paths"):
        messagebox.showwarning("Warning", "No files loaded")
        return

    start_val = start_entry.get().strip()
    end_val = end_entry.get().strip()

    for f in inner_frame.file_paths:
        try:
            with open(f, "r") as jf:
                rows = json.load(jf)
            json_to_excel.create_dynamic_excel_file(
                rows,
                ["STATUS", "EVENT", "RAW_DATA"],
                output_directory=os.path.dirname(f),
            )
            summary_tool.summarize_json(
                f,
                start_epoch=int(start_val) if start_val else None,
                end_epoch=int(end_val) if end_val else None
            )
        except Exception as e:
            messagebox.showerror("Error", f"{os.path.basename(f)}: {e}")

    messagebox.showinfo("Success", "All Excel files created")

# --- EVENT FILE SELECTOR ---
event_vars = {}

#---EVENT TAG DESCRIPTION---
EVENT_DESCRIPTIONS= {
    37: "Error EMC",
    40: "Monitor Data Skip",
    34: "EMU Fault",
    106: "Max VTHD",
    133: "Device Tamper",
    107: "Delta Earth Fault",
    130: "Over Current",
    161: "Under Power Factor",
    144: "Loss of Phase",
    145: "Partial Voltage Loss",
    38: "MCU Reset",
    129: "No Current Reading",
    105: "Voltage Imbalance",
    132: "Reverse Power Event",
    102: "Voltage Swell",
    99: "Over Voltage",
    101: "Vsag",
    97: "Under Voltage",
    110: "Voltage Recovery",
    103: "Vflicker",
    108: "Upper RVC",
    134: "Power Good",
    195: "Over Frequency",
    139: "Neutral Over Current",
    138: "Max ITHD Warning",
    35: "Comms Lost Alert",
    137: "Current Imbalance Fault",
    109: "Lower RVC",
    193: "Under Frequency",
    167: "Power Outage Fault",
    104: "No Voltage Reading",
    166: "Power Outage Fault",
    168: "True Power Outage"
}

def select_event_file():
        global event_vars
        event_vars.clear()
        global events_data
        events_data=[]

        event_file = filedialog.askopenfilename(
            title="Select Event JSON File",
            filetypes=[("JSON files", "*.json")]
        )
        if not event_file:
            return

        # Read file
        with open(event_file, "r") as f:
            data = json.load(f)

        # Normalize tag types to int where possible so lookups are consistent
        for item in data:
            if "tag" in item and item["tag"] is not None:
                try:
                    item["tag"] = int(item["tag"])
                except Exception:
                    # leave as-is if not convertible
                    pass

        events_data = data

        # Extract unique tags
        event_tags = sorted({item.get("tag") for item in data if item.get("tag") is not None})

        # Clear any previous checkboxes
        for widget in event_frame.winfo_children():
            widget.destroy()

        # Dynamically create checkboxes in multiple columns
        cols = 3 # number of columns
        for i, tag in enumerate(event_tags):
            description = EVENT_DESCRIPTIONS.get(tag, f"Unknown Event {tag}")
            var = tk.BooleanVar(value=False)
            chk = ttk.Checkbutton(event_frame, text=f"Tag {tag} - {description}", variable=var)
            chk.grid(row = i // cols, column=i % cols, sticky="w", padx=5, pady=2)
            event_vars[tag] = var    

def main():
    global start_entry, end_entry, event_frame  # make these visible to other functions
    root = tk.Tk()
    root.title("JSON → Excel Converter")

    # ✅ set custom window icon (works in exe too)
    try:
        root.iconbitmap(resource_path("Logo.ico"))
    except Exception:
        pass  # fallback if icon missing

    # --- Main container frame ---
    frm = ttk.Frame(root, padding=10)
    frm.pack(fill="both", expand=True)

    # --- Epoch Input Section ---
    epoch_frame = ttk.Frame(frm, padding=5)
    epoch_frame.pack(fill="x")

    ttk.Label(epoch_frame, text="Start Epoch:").pack(side="left")
    start_entry = ttk.Entry(epoch_frame, width=20)
    start_entry.pack(side="left", padx=5)

    ttk.Label(epoch_frame, text="End Epoch:").pack(side="left")
    end_entry = ttk.Entry(epoch_frame, width=20)
    end_entry.pack(side="left", padx=5)
    # ----------------------------

    # --- Event File Selector Section ---
    event_btn = ttk.Button(frm, text="Select Event File", command=select_event_file)
    event_btn.pack(pady=5)

    ttk.Label(frm, text="Select Events to Display:", font=("Segoe UI", 10, "bold")).pack(anchor="w", padx=5, pady=(5, 0))
    # Scrollable frame for event checkboxes
    event_canvas = tk.Canvas(frm, height=120) # small fixed height
    event_scrollbar = ttk.Scrollbar(frm, orient="vertical", command=event_canvas.yview)

    event_frame= ttk.Frame(event_canvas)
    event_frame.bind(
        "<Configure>",
        lambda e: event_canvas.configure(scrollregion=event_canvas.bbox("all"))
    )

    event_canvas.create_window((0, 0), window=event_frame, anchor="nw")
    event_canvas.configure(yscrollcommand=event_scrollbar.set)

    # layout
    event_canvas.pack(side="left", fill="both", expand=True, pady=5)
    event_scrollbar.pack(side="right", fill="y", pady=5)
    # ----------------------------------

    # --- JSON File Selector + Results Display ---
    lbl = tk.Button(frm, text="Select JSON file", command=lambda: on_select_files(frm, canvas, scrollable_frame), width=10)
    lbl.pack(fill="x", pady=10)

    # Scrollable frame setup for results
    canvas = tk.Canvas(frm)
    scrollbar = ttk.Scrollbar(frm, orient="vertical", command=canvas.yview)
    scrollable_frame = ttk.Frame(canvas)

    scrollable_frame.bind(
        "<Configure>",
        lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
    )

    canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
    canvas.configure(yscrollcommand=scrollbar.set)

    canvas.pack(side="left", fill="both", expand=True)
    scrollbar.pack(side="right", fill="y")
    # ----------------------------------------------

    # --- Convert + Close Buttons ---
    convert_all_btn = ttk.Button(frm, text="Convert All to Excel",
                                 command=lambda: convert_all(scrollable_frame))
    convert_all_btn.pack(pady=5)

    close_btn = ttk.Button(frm, text="Close", command=root.destroy)
    close_btn.pack(pady=5)
    # -------------------------------

    root.mainloop()

if __name__ == "__main__":
    main()
