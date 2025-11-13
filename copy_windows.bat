@echo off
setlocal

:: Check if the batch is running as administrator
net session >nul 2>&1
if %errorlevel% neq 0 (
    echo Administrator privileges required. Restarting with UAC...
    powershell -Command "Start-Process '%~f0' -Verb RunAs"
    exit /b
)

:: Get the username from the Microsoft account, assumes it's the last part after '\'
for /f "tokens=2 delims=\" %%i in ('whoami') do set current_user=%%i

:: Set the path to the 'src' folder located in the same directory as the script
set "script_dir=%~dp0"
set "src_folder=%script_dir%src"

:: Derive the link name from the folder that contains this script
pushd "%script_dir%" >nul 2>&1
for %%I in (.) do set "link_name=%%~nI"
popd >nul 2>&1

:: Base directory for Blender versions
set "blender_base=C:\Users\%current_user%\AppData\Roaming\Blender Foundation\Blender"

:: Iterate over all found versions
for /d %%V in ("%blender_base%\*") do (
    set "destination=%%V\scripts\addons"
    call :MakeLink
)

pause
goto :eof

:MakeLink
if exist "%destination%" (
    if exist "%destination%\%link_name%" (
        rmdir /s /q "%destination%\%link_name%"
    )
    xcopy "%src_folder%" "%destination%\%link_name%\" /s /e /i /y
    echo Folder "%link_name%" copied to %destination%.
) else (
    echo Destination folder does not exist: %destination%
)
exit /b
