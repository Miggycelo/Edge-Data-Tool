import tkinter as tk
from tkinter import ttk

root = tk.Tk()
root.title("Checkbox Demo")

#Boolean variable to store checkbox state
is_checked = tk.BooleanVar(value=False)

# Function to print checkbox state
def show_state():
    print("Checked:", is_checked.get())

# Create Checkbox
check = tk.Checkbutton(root, text="Tag 108 - Overvoltage", variable=is_checked)
check.pack(pady=20, padx=20)

# Button to print state in console
btn = tk.Button(root, text="Print State", command=show_state)
btn.pack(pady=20)

root.mainloop()
