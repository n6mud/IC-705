@echo off
setlocal
cd /d "%~dp0"
if errorlevel 1 (
  echo Could not enter project folder.
  exit /b 1
)
python w12_lab.py %*
if errorlevel 1 (
  echo.
  echo W1.2 build failed. See the error above.
  exit /b 1
)
echo.
echo W1.2 offline candidate built successfully.
echo Output: build\w12-tx-verified\W1.2.test-container
exit /b 0
