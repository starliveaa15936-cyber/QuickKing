@echo off
setlocal
REM ============================================================
REM  QuickKing (formerly QuickPaste) build script
REM  Put this file, quickking.py and quickking.ico in the same
REM  folder, then double-click this file.
REM  Output: dist\QuickKing\QuickKing.exe
REM
REM  build.bat         normal build (fast: reuses packages and cache)
REM  build.bat clean   rebuild everything from scratch
REM  build.bat update  reinstall / update packages, then rebuild
REM ============================================================
cd /d "%~dp0"
set START=%TIME%
set ENV=.buildenv
set PY=%ENV%\Scripts\python.exe
set MARKER=%ENV%\packages-v3.ok
set CLEAN=

if /i "%~1"=="clean"  set CLEAN=--clean
if /i "%~1"=="update" (
    if exist "%MARKER%" del "%MARKER%"
    set CLEAN=--clean
)

REM ---- 1. Dedicated build environment (created only once) ----
REM      Only the packages QuickKing needs are installed here, so packages from
REM      your other projects (torch, scipy, numba...) can never end up in the build.
if not exist "%PY%" (
    echo [1/6] Creating build environment ^(first time only^)...
    python -m venv "%ENV%"
    if errorlevel 1 goto :fail
)
if not exist "%MARKER%" (
    echo [1/6] Installing packages ^(first time only, takes a few minutes^)...
    "%PY%" -m pip install --upgrade pip -q
    "%PY%" -m pip install -q pyinstaller PyQt6 soundcard numpy imageio-ffmpeg rapidocr onnxruntime ^
      winrt-runtime winrt-Windows.Media.Ocr winrt-Windows.Globalization winrt-Windows.Graphics.Imaging ^
      winrt-Windows.Storage.Streams winrt-Windows.Foundation winrt-Windows.Foundation.Collections
    if errorlevel 1 goto :fail
    echo ok> "%MARKER%"
) else (
    echo [1/6] Packages already installed ^(run "build.bat update" to update them^)
)
echo       Using: %PY%
"%PY%" -c "import rapidocr, onnxruntime" 2>nul
if errorlevel 1 (
    echo  rapidocr / onnxruntime missing in the build environment. Run:  build.bat update
    goto :fail
)

REM ---- Keep the settings of an existing build ----
REM      PyInstaller deletes the whole dist\QuickKing folder. If QuickKing is already
REM      being used from there, its snippets.json is the real, up-to-date one: save it
REM      now and put it back in step 5 (instead of the older project-folder copy).
tasklist /fi "imagename eq QuickKing.exe" 2>nul | find /i "QuickKing.exe" >nul
if not errorlevel 1 (
    echo  QuickKing is running. Quit it first: right-click the blue Q tray icon - Exit.
    goto :fail
)
set KEEP=build\keep-settings
if exist "%KEEP%" rmdir /s /q "%KEEP%"
mkdir "%KEEP%" 2>nul
for %%F in (snippets.json snippets.json.bak quickking.log) do (
    if exist "dist\QuickKing\%%F" copy /y "dist\QuickKing\%%F" "%KEEP%\%%F" >nul
)

REM ---- 2. Build ----
REM      rapidocr: only its data (models) and the onnxruntime engine are needed.
REM      Its other engines (torch / paddle / openvino / mnn) and unrelated heavy
REM      packages are excluded explicitly.
echo [2/6] Building...
"%PY%" -m PyInstaller --noconfirm %CLEAN% --windowed --log-level WARN ^
  --name QuickKing ^
  --icon quickking.ico ^
  --collect-data soundcard ^
  --collect-all winrt ^
  --collect-data rapidocr ^
  --collect-submodules rapidocr ^
  --collect-binaries onnxruntime ^
  --hidden-import PyQt6.QtMultimedia ^
  --hidden-import PyQt6.QtMultimediaWidgets ^
  --exclude-module imageio_ffmpeg ^
  --exclude-module torch ^
  --exclude-module torchvision ^
  --exclude-module paddle ^
  --exclude-module openvino ^
  --exclude-module MNN ^
  --exclude-module tensorrt ^
  --exclude-module tensorflow ^
  --exclude-module numba ^
  --exclude-module llvmlite ^
  --exclude-module scipy ^
  --exclude-module av ^
  --exclude-module sklearn ^
  --exclude-module pandas ^
  --exclude-module matplotlib ^
  --exclude-module IPython ^
  --exclude-module tkinter ^
  --exclude-module PyQt5 ^
  --exclude-module PySide6 ^
  --exclude-module PySide2 ^
  --exclude-module PyQt6.QtQuick ^
  --exclude-module PyQt6.QtQml ^
  --exclude-module PyQt6.QtQuickWidgets ^
  --exclude-module PyQt6.QtPdf ^
  --exclude-module PyQt6.QtPdfWidgets ^
  --exclude-module PyQt6.QtDesigner ^
  --exclude-module PyQt6.QtWebEngineCore ^
  --exclude-module PyQt6.QtWebEngineWidgets ^
  --exclude-module PyQt6.Qt3DCore ^
  --exclude-module PyQt6.QtCharts ^
  --exclude-module PyQt6.QtBluetooth ^
  --exclude-module PyQt6.QtSql ^
  --exclude-module PyQt6.QtTest ^
  quickking.py
if errorlevel 1 goto :fail

REM ---- 3. Remove files QuickKing never uses ----
echo [3/6] Removing unused files...
set INT=dist\QuickKing\_internal
REM  OpenCV's own video FFmpeg (OCR only needs image functions)
del /q "%INT%\cv2\opencv_videoio_ffmpeg*.dll" 2>nul
REM  Qt software OpenGL fallback (only for machines without a graphics driver)
del /q "%INT%\PyQt6\Qt6\bin\opengl32sw.dll" 2>nul
REM  Qt translation files (the interface text is our own)
if exist "%INT%\PyQt6\Qt6\translations" rmdir /s /q "%INT%\PyQt6\Qt6\translations"

REM ---- 4. ffmpeg.exe ----
echo [4/6] Copying ffmpeg.exe...
REM  Let Python copy it directly (avoids cmd quote handling problems in "for /f")
"%PY%" -c "import imageio_ffmpeg, shutil; shutil.copyfile(imageio_ffmpeg.get_ffmpeg_exe(), r'dist\QuickKing\ffmpeg.exe')"
if not exist "dist\QuickKing\ffmpeg.exe" (
    echo  ffmpeg.exe was not copied - recording will not work.
    goto :fail
)

REM ---- 5. Licenses ----
REM      QuickKing is GPL-3.0. Ship our LICENSE, the third-party notices and the license
REM      text of every bundled component (incl. FFmpeg source info) in dist\QuickKing\licenses.
echo [5/6] Collecting licenses...
"%PY%" collect_licenses.py build\QuickKing dist\QuickKing dist\QuickKing\ffmpeg.exe
if errorlevel 1 goto :fail

REM ---- 6. Settings ----
echo [6/6] Copying existing settings (if any)...
if exist "%KEEP%\snippets.json" (
    copy /y "%KEEP%\*" "dist\QuickKing\" >nul
    echo       Kept the settings that were already in dist\QuickKing
) else (
    if exist snippets.json copy /y snippets.json "dist\QuickKing\snippets.json" >nul
)

echo.
echo ============================================================
echo  Done!  dist\QuickKing\QuickKing.exe
echo  Started  %START%
echo  Finished %TIME%
echo ------------------------------------------------------------
powershell -NoProfile -Command "$d='dist\QuickKing'; ' Total size: {0:N0} MB' -f ((Get-ChildItem $d -Recurse -File | Measure-Object Length -Sum).Sum/1MB); ' Largest files:'; Get-ChildItem $d -Recurse -File | Sort-Object Length -Descending | Select-Object -First 10 | ForEach-Object { '   {0,7:N1} MB  {1}' -f ($_.Length/1MB), $_.FullName.Substring((Resolve-Path $d).Path.Length) }"
echo ------------------------------------------------------------
echo  Copy the whole "dist\QuickKing" folder to where you want it.
echo  To share: zip ONLY the "dist\QuickKing" folder.
echo ============================================================
pause
exit /b 0

:fail
echo.
echo  Build FAILED. Please send the messages above.
echo  (If it keeps failing, try:  build.bat clean)
pause
exit /b 1
