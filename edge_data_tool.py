import os
import sys

if getattr(sys, "frozen", False):
    os.environ.setdefault("TCL_LIBRARY", os.path.join(sys._MEIPASS, "_tcl_data"))
    os.environ.setdefault("TK_LIBRARY", os.path.join(sys._MEIPASS, "_tk_data"))

import tkinter as tk
from tkinter import ttk

import Data_Tool
import excel_delay_tool


def main() -> None:
    root = tk.Tk()
    root.title("Edge Data Tool")
    root.geometry("520x300")
    root.resizable(False, False)

    try:
        root.iconbitmap(Data_Tool.resource_path("Logo.ico"))
    except Exception:
        pass

    frame = ttk.Frame(root, padding=28)
    frame.pack(fill="both", expand=True)

    ttk.Label(frame, text="Edge Data Tool", font=("Segoe UI", 20, "bold")).pack(pady=(8, 6))
    ttk.Label(frame, text="Choose the workflow you want to open.").pack(pady=(0, 24))

    def open_tool(tool_main) -> None:
        root.withdraw()
        try:
            tool_main()
        finally:
            if root.winfo_exists():
                root.deiconify()

    ttk.Button(
        frame,
        text="Convert JSON and view summaries",
        command=lambda: open_tool(Data_Tool.main),
        width=38,
    ).pack(ipady=8, pady=5)
    ttk.Button(
        frame,
        text="Analyze an Excel delay report",
        command=lambda: open_tool(excel_delay_tool.main),
        width=38,
    ).pack(ipady=8, pady=5)
    ttk.Button(frame, text="Close", command=root.destroy, width=16).pack(pady=(18, 0))

    root.mainloop()


if __name__ == "__main__":
    main()
