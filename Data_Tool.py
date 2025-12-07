import tkinter as tk
from tkinter import filedialog, ttk, messagebox
import os
import sys
import subprocess
import json
import matplotlib.pyplot as plt

# import helper scripts
import summary_tool
import json_to_excel


# ✅ Utility for PyInstaller-safe path resolution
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

    # Store file paths globally in inner_frame for "Convert All"
    inner_frame.file_paths = file_paths

    for i, file_path in enumerate(file_paths):
        try:
            # 1. summary with series for plotting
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
                      f"Sum Missing Data: {summary.get('sum_missing')}\n"
                      f"Average Data Delay (s): {summary.get('avg_delay_s')}\n"
                      f"Average Data Delay (min): {summary.get('avg_delay_min')}\n"
                      f"Max Delay (s): {summary.get('max_delay_s')}\n"
                      f"Max Delay (min): {summary.get('max_delay_min')}"),
                justify="left",
                anchor="w",
            )
            lbl.pack(side="left", fill="x", expand=True)

            # --- Graph Button ---
            def plot_delay(d=delays):
                if d is None or d.empty:
                    messagebox.showinfo("Graph Delay", "No delay data available.")
                    return
                plt.figure(figsize=(8,4))
                plt.plot(d.index, d.values, label="Delay (min)")
                plt.xlabel("Record Time")
                plt.ylabel("Delay (minutes)")
                plt.title("Delays Over Time (gaps = missing data)")
                plt.legend()
                plt.show()

            btn_delay = ttk.Button(frame, text="Graph Delay", command=plot_delay)
            btn_delay.pack(side="right", padx=2)

            # --- Convert to Excel button ---
            def convert_single(f=file_path):
                try:
                    with open(f, "r") as jf:
                        rows = json.load(jf)
                    json_to_excel.create_dynamic_excel_file(
                        rows, ["STATUS", "EVENT", "RAW_DATA"]
                    )
                    messagebox.showinfo("Success", f"Excel file created")
                except Exception as e:
                    messagebox.showerror("Error", str(e))

            btn = ttk.Button(frame, text="Convert to Excel", command=convert_single)
            btn.pack(side="right")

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
                rows, ["STATUS", "EVENT", "RAW_DATA"]
            )
            summary_tool.summarize_json(
                f,
                start_epoch=int(start_val) if start_val else None,
                end_epoch=int(end_val) if end_val else None
            )
        except Exception as e:
            messagebox.showerror("Error", f"{os.path.basename(f)}: {e}")

    messagebox.showinfo("Success", "All Excel files created")


def main():
    global start_entry, end_entry
    root = tk.Tk()
    root.title("JSON → Excel Converter")

    # ✅ Set custom window icon (works in exe too)
    try:
        root.iconbitmap(resource_path("Logo.ico"))
    except Exception:
        pass  # fallback if icon missing

    frm = ttk.Frame(root, padding=10)
    frm.pack(fill="both", expand=True)

    # ---- Epoch Input Section ----
    epoch_frame = ttk.Frame(frm, padding=5)
    epoch_frame.pack(fill="x")

    ttk.Label(epoch_frame, text="Start Epoch:").pack(side="left")
    start_entry = ttk.Entry(epoch_frame, width=20)
    start_entry.pack(side="left", padx=5)

    ttk.Label(epoch_frame, text="End Epoch:").pack(side="left")
    end_entry = ttk.Entry(epoch_frame, width=20)
    end_entry.pack(side="left", padx=5)
    # ---------------------------------

    lbl = ttk.Label(frm, text="📂 Click here to select JSON files", anchor="center")
    lbl.pack(fill="x", pady=10)

    # Scrollable frame setup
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

    lbl.bind("<Button-1>", lambda e: on_select_files(frm, canvas, scrollable_frame))

    # Convert All button
    convert_all_btn = ttk.Button(frm, text="Convert All to Excel",
                                 command=lambda: convert_all(scrollable_frame))
    convert_all_btn.pack(pady=5)

    close_btn = ttk.Button(frm, text="Close", command=root.quit)
    close_btn.pack(pady=5)

    root.mainloop()


if __name__ == "__main__":
    main()
