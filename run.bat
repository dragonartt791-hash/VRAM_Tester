@echo off
chcp 65001 >nul 2>&1
setlocal EnableExtensions
cd /d "%~dp0"

title VRAM Test Suite v2.0
echo.
echo ================================================================
echo   VRAM Test Suite v2.0
echo ================================================================
echo.
echo   1  OpenCL tester (vram_test.py) - patterns, ADL, suites
echo   2  memtest_vulkan (Vulkan)     - deep hardware stress test
echo   3  Exit
echo.
set /p CHOICE="Select (1-3, default=1): "
if "%CHOICE%"=="" set CHOICE=1
if "%CHOICE%"=="3" exit /b 0
if "%CHOICE%"=="2" goto RUN_VULKAN
if not "%CHOICE%"=="1" set CHOICE=1

:RUN_OPENCL
echo.
echo --- OpenCL VRAM Tester ---
echo.

where python >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python not found. Install Python 3.10-3.12 from python.org
    echo         Enable "Add python.exe to PATH"
    pause
    exit /b 1
)

if not exist "venv\Scripts\python.exe" (
    echo Creating virtual environment...
    python -m venv venv
    if errorlevel 1 (
        echo [ERROR] Failed to create venv
        pause
        exit /b 1
    )
)

echo Checking packages...
"venv\Scripts\python.exe" -c "import numpy, pyopencl" >nul 2>&1
if errorlevel 1 (
    echo Installing numpy + pyopencl...
    "venv\Scripts\python.exe" -m pip install --upgrade pip -q
    "venv\Scripts\python.exe" -m pip install -r requirements.txt
    if errorlevel 1 (
        echo [ERROR] pip install failed
        pause
        exit /b 1
    )
)

echo.
"venv\Scripts\python.exe" vram_test.py
echo.
pause
exit /b 0

:RUN_VULKAN
echo.
echo --- memtest_vulkan (GpuZelenograd) ---
echo.
echo  Vulkan compute VRAM stress test.
echo  - Standard check: wait ~5-6 minutes
echo  - Stop extended test: Ctrl+C
echo  - Log: memtest_vulkan.log in memtest_vulkan folder
echo  - Needs GPU Vulkan drivers (AMD/NVIDIA/Intel)
echo.
echo  Source: https://github.com/GpuZelenograd/memtest_vulkan
echo  License: Zlib
echo.
if not exist "memtest_vulkan\memtest_vulkan.exe" (
    echo [ERROR] memtest_vulkan.exe not found in memtest_vulkan\
    pause
    exit /b 1
)
pushd memtest_vulkan
memtest_vulkan.exe
popd
echo.
pause
exit /b 0
