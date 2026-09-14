$ErrorActionPreference = "Stop"

python -m pip install -r requirements-build.txt
$pythonRoot = python -c "import sys; print(sys.base_prefix)"
$env:TCL_LIBRARY = Join-Path $pythonRoot "tcl\tcl8.6"
$env:TK_LIBRARY = Join-Path $pythonRoot "tcl\tk8.6"
$tkinterPackage = Join-Path $pythonRoot "Lib\tkinter"
$tkinterBinary = Join-Path $pythonRoot "DLLs\_tkinter.pyd"
$tclBinary = Join-Path $pythonRoot "DLLs\tcl86t.dll"
$tkBinary = Join-Path $pythonRoot "DLLs\tk86t.dll"

python -m PyInstaller `
    --noconfirm `
    --onefile `
    --windowed `
    --name "EdgeDataTool" `
    --workpath "build-package" `
    --distpath "dist" `
    --icon "Logo.ico" `
    --add-data "Logo.ico;." `
    --add-data "$env:TCL_LIBRARY;_tcl_data" `
    --add-data "$env:TK_LIBRARY;_tk_data" `
    --add-data "$tkinterPackage;tkinter" `
    --add-binary "$tkinterBinary;." `
    --add-binary "$tclBinary;." `
    --add-binary "$tkBinary;." `
    --hidden-import "tkinter" `
    --hidden-import "tkinter.filedialog" `
    --hidden-import "tkinter.messagebox" `
    --hidden-import "tkinter.ttk" `
    edge_data_tool.py

Write-Host ""
Write-Host "Build complete: dist\EdgeDataTool.exe"
