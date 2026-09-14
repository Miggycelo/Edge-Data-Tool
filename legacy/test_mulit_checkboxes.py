import tkinter as tk
from tkinter import ttk

root = tk.Tk()
root.title("Event Tag Selector")

# Example Event Tags
event_tags = {
    108: "Over Voltage",
    109: "Undervoltage",
    110: "Phase Loss"
}

# Dictionary to hold each checkbox variable
tags_var = {}

# Dynamically create checkboxes
for tag, name in event_tags.items():
    var = tk.BooleanVar(value=False)
    check = ttk.Checkbutton(root, text=f"Tag {tag} - {name}", variable=var)
    check.pack(anchor="w")
    tags_var[tag] = var

# Function to show which ones are selected
def show_selected():
    selected = [f"Tag {tag}" for tag ,var in tags_var.items() if var.get()]
    if selected:
        print("Selected", ", ".join(selected))
    else:
        print("No Tags Selected")

# Button to print selected checkboxes
btn = ttk.Button(root, text="Show Selected", command=show_selected)
btn.pack(pady=20)

root.mainloop()
