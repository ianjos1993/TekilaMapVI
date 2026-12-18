@echo off
setlocal
rem Tekila Map: compila o plugin (Release) e instala no VODKA, com as imagens do mapa.
cd /d "%~dp0"
set "SILENT=0"
if /i "%~1"=="silent" set "SILENT=1"
set "LOG=%~dp0build-log.txt"
if not defined SHVI_SDK set "SHVI_SDK=%~dp0..\scripthook-vi-sdk"
set "CMAKE=C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\Common7\IDE\CommonExtensions\Microsoft\CMake\CMake\bin\cmake.exe"
set "PLUGINS=F:\GTA VI\VODKA\mods\shvi\plugins"
set "ASSETS=%~dp0assets\TekilaMap-assets.zip"

echo === Tekila Map build %date% %time% === > "%LOG%"
if not exist "%CMAKE%" (
  echo ERRO: cmake nao encontrado em "%CMAKE%" >> "%LOG%"
  goto :fail
)

if not exist "build\CMakeCache.txt" (
  echo Configurando o build pela primeira vez... >> "%LOG%"
  "%CMAKE%" -S . -B build -A x64 -DSHVI_SDK_ROOT="%SHVI_SDK%" >> "%LOG%" 2>&1
  if errorlevel 1 goto :fail
)
echo [1/3] Compilando...
"%CMAKE%" --build build --config Release >> "%LOG%" 2>&1
if errorlevel 1 (
  echo ERRO: a compilacao falhou. >> "%LOG%"
  goto :fail
)
if not exist "build\shvi\plugins\tekila_map.asi" (
  echo ERRO: build\shvi\plugins\tekila_map.asi nao foi gerado. >> "%LOG%"
  goto :fail
)
if not exist "%PLUGINS%" (
  echo ERRO: pasta de plugins nao existe: "%PLUGINS%" >> "%LOG%"
  goto :fail
)

echo [backup] Copiando o que esta instalado...
for /f %%t in ('powershell -NoProfile -Command "Get-Date -Format yyyyMMdd-HHmmss"') do set "STAMP=%%t"
set "BK=%PLUGINS%\..\TekilaMap\backups\%STAMP%"
mkdir "%BK%" >nul 2>&1
if exist "%PLUGINS%\tekila_map.asi" copy /y "%PLUGINS%\tekila_map.asi" "%BK%\" >> "%LOG%" 2>&1
if exist "%PLUGINS%\..\TekilaMap\progress.txt" copy /y "%PLUGINS%\..\TekilaMap\progress.txt" "%BK%\" >> "%LOG%" 2>&1
if exist "%PLUGINS%\..\TekilaMap\learned.txt" copy /y "%PLUGINS%\..\TekilaMap\learned.txt" "%BK%\" >> "%LOG%" 2>&1
if exist "%PLUGINS%\TekilaMap\CREDITS.txt" copy /y "%PLUGINS%\TekilaMap\CREDITS.txt" "%BK%\" >> "%LOG%" 2>&1
echo backup em "%BK%" >> "%LOG%"

echo [2/3] Instalando imagens do mapa...
if exist "%ASSETS%" (
  powershell -NoProfile -ExecutionPolicy Bypass -Command "Expand-Archive -LiteralPath '%ASSETS%' -DestinationPath '%PLUGINS%\TekilaMap' -Force" >> "%LOG%" 2>&1
  if errorlevel 1 (
    echo ERRO: nao foi possivel extrair as imagens do mapa. >> "%LOG%"
    goto :fail
  )
  echo imagens instaladas em "%PLUGINS%\TekilaMap" >> "%LOG%"
) else (
  echo AVISO: "%ASSETS%" nao encontrado; o mapa F6 fica sem imagens. >> "%LOG%"
)

rem Optional local pack with a picture per spot (not part of the public installer), in parts.
for %%Z in ("%~dp0assets\TekilaMap-fotos-*.zip") do call :fotos "%%~fZ" "%%~nZ" "%%~zZ %%~tZ"

echo [3/3] Instalando o plugin...
if exist "%PLUGINS%\tekila_map.asi" copy /y "%PLUGINS%\tekila_map.asi" "%PLUGINS%\tekila_map.asi.bak" >> "%LOG%" 2>&1
copy /y "build\shvi\plugins\tekila_map.asi" "%PLUGINS%\tekila_map.asi" >> "%LOG%" 2>&1
if errorlevel 1 (
  echo ERRO: nao foi possivel copiar o .asi. O jogo/VODKA esta aberto? Feche e rode de novo. >> "%LOG%"
  goto :fail
)
echo OK: compilado e instalado em "%PLUGINS%\tekila_map.asi" >> "%LOG%"
echo.
if "%SILENT%"=="1" exit /b 0
echo PRONTO. Abra o jogo e aperte a tecla do mapa (Home, ou a de config.txt).
echo Log: "%LOG%"
timeout /t 5 >nul
exit /b 0

:fail
if "%SILENT%"=="1" exit /b 1
echo.
echo FALHOU. Veja o log: "%LOG%"
type "%LOG%" | more
pause
exit /b 1

:fotos
set "FOTOS=%~1"
set "MARK=%PLUGINS%\TekilaMap\shots\.%~2"
set "FOTOSTAMP=%~3"
set "OLDSTAMP="
if exist "%MARK%" set /p OLDSTAMP=<"%MARK%"
if "%OLDSTAMP%"=="%FOTOSTAMP%" exit /b 0
echo instalando %~2... >> "%LOG%"
mkdir "%PLUGINS%\TekilaMap" >nul 2>&1
"%SystemRoot%\System32\tar.exe" -xf "%FOTOS%" -C "%PLUGINS%\TekilaMap" >> "%LOG%" 2>&1
if errorlevel 1 (
  echo AVISO: nao foi possivel extrair %~2. >> "%LOG%"
  exit /b 0
)
> "%MARK%" echo %FOTOSTAMP%
rem The HD pack (extracted last) must be laid again over any pack that just overwrote its pictures.
if /i not "%~2"=="TekilaMap-fotos-hd" del "%PLUGINS%\TekilaMap\shots\.TekilaMap-fotos-hd" >nul 2>&1
echo %~2 instalado >> "%LOG%"
exit /b 0
