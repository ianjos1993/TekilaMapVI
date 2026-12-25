@echo off
setlocal
rem Tekila Map: gera o pacote para compartilhar (instalador .exe, zip manual e SHA-256) na pasta dist.
cd /d "%~dp0"
set "SILENT=0"
if /i "%~1"=="silent" set "SILENT=1"
set "LOG=%~dp0release-log.txt"
if not defined SHVI_SDK set "SHVI_SDK=C:\Users\Andyz0x\Documents\Codex\2026-12-07\https-github-com-worldsmithh-worldsmithtrainervi-https\work\scripthook-vi-sdk"
set "CMAKE=C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\Common7\IDE\CommonExtensions\Microsoft\CMake\CMake\bin\cmake.exe"
set "TAR=%SystemRoot%\System32\tar.exe"
set "VERSION=0.5.13"
set "STAGE=%~dp0dist\stage"

echo === Tekila Map release %VERSION% - %date% %time% === > "%LOG%"

if not exist "build\CMakeCache.txt" (
  echo Configurando o build pela primeira vez... >> "%LOG%"
  "%CMAKE%" -S . -B build -A x64 -DSHVI_SDK_ROOT="%SHVI_SDK%" >> "%LOG%" 2>&1
  if errorlevel 1 goto :fail
)
echo [1/5] Compilando o plugin... >> "%LOG%"
"%CMAKE%" --build build --config Release >> "%LOG%" 2>&1
if errorlevel 1 goto :fail

echo [2/5] Montando os arquivos... >> "%LOG%"
if exist "%~dp0dist" rmdir /s /q "%~dp0dist"
mkdir "%STAGE%\TekilaMap" >> "%LOG%" 2>&1
copy /y "build\shvi\plugins\tekila_map.asi" "%STAGE%\tekila_map.asi" >> "%LOG%" 2>&1
if errorlevel 1 goto :fail
"%TAR%" -xf "assets\TekilaMap-assets.zip" -C "%STAGE%\TekilaMap" >> "%LOG%" 2>&1
if errorlevel 1 goto :fail
rem Location photos: the 320x180 packs first, then the HD pack over them (tools/build_shots_hd.py).
if not exist "assets\TekilaMap-fotos-hd.zip" (
  echo Falta assets\TekilaMap-fotos-hd.zip: rode python tools/build_shots_hd.py >> "%LOG%"
  goto :fail
)
for %%F in (1 2 3 4 hd) do (
  "%TAR%" -xf "assets\TekilaMap-fotos-%%F.zip" -C "%STAGE%\TekilaMap" >> "%LOG%" 2>&1
  if errorlevel 1 goto :fail
)
pushd "%STAGE%"
"%TAR%" -a -c -f "%~dp0installer\payload.zip" tekila_map.asi TekilaMap >> "%LOG%" 2>&1
set "ERR=%errorlevel%"
popd
if not "%ERR%"=="0" goto :fail

echo [3/5] Compilando o instalador... >> "%LOG%"
"%CMAKE%" -S installer -B build-installer -A x64 >> "%LOG%" 2>&1
if errorlevel 1 goto :fail
"%CMAKE%" --build build-installer --config Release >> "%LOG%" 2>&1
if errorlevel 1 goto :fail

echo [4/5] Gerando os pacotes... >> "%LOG%"
copy /y "build-installer\Release\TekilaMap-Setup.exe" "dist\TekilaMap-Setup-%VERSION%.exe" >> "%LOG%" 2>&1
if errorlevel 1 goto :fail
copy /y "installer\payload.zip" "dist\TekilaMap-%VERSION%-manual.zip" >> "%LOG%" 2>&1
copy /y "%STAGE%\TekilaMap\LEIA-ME.txt" "dist\LEIA-ME.txt" >> "%LOG%" 2>&1
rmdir /s /q "%STAGE%"

echo [5/5] Calculando SHA-256... >> "%LOG%"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$files = Get-ChildItem -LiteralPath 'dist' -File | Where-Object { $_.Name -ne 'SHA256SUMS.txt' }; $lines = foreach ($f in $files) { (Get-FileHash -LiteralPath $f.FullName -Algorithm SHA256).Hash.ToLower() + '  ' + $f.Name }; Set-Content -LiteralPath 'dist\SHA256SUMS.txt' -Value $lines -Encoding ascii" >> "%LOG%" 2>&1
type "dist\SHA256SUMS.txt" >> "%LOG%"
echo OK: pacotes em "%~dp0dist" >> "%LOG%"
if "%SILENT%"=="1" exit /b 0
echo PRONTO. Pacotes em "%~dp0dist"
timeout /t 5 >nul
exit /b 0

:fail
echo ERRO: veja as linhas acima. >> "%LOG%"
if "%SILENT%"=="1" exit /b 1
type "%LOG%" | more
pause
exit /b 1
