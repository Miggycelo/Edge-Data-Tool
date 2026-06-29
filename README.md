# Edge Data Tool

A Windows desktop app for:

- converting Edge JSON exports to Excel and reviewing delay summaries;
- analyzing delay and missing-data instances in generated Excel files;
- plotting delays with selected event markers.

## Run from source

Install Python 3.11 or newer, then run:

```powershell
python -m pip install -r requirements.txt
python edge_data_tool.py
```

## Build a shareable Windows app

From PowerShell in this directory:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\build.ps1
```

The distributable app is `dist\EdgeDataTool.exe`. Recipients do not need Python
installed. Send them that file; Windows may show a SmartScreen warning because
the executable is not code-signed.

Converted Excel files are saved beside the selected JSON source file.

## Expected Excel format

The delay analyzer expects an `.xlsx` or `.xls` workbook containing a `Monitor`
sheet with `record_time` and `received` columns. An optional `Event` sheet can
contain `record_time`, `type`, and `tag` columns.
