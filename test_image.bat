@echo off
REM Test the detector on a single image
REM Usage: test_image.bat <path_to_image>

if "%1"=="" (
    echo Usage: test_image.bat ^<image_path^>
    echo Example: test_image.bat test.jpg
    pause
    exit /b 1
)

echo Testing detection on: %1
python analyze_frames.py %1

pause