@echo off
setlocal
REM Genera dist\InformeExpediente.exe (un solo archivo; no hace falta Python en las PC donde se use).
REM Solo esta PC, donde se compila, necesita Python 3.10 o posterior.
cd /d "%~dp0"
call :buscar_python || goto :sin_python
echo Usando Python: %PY%
if not exist .venv\Scripts\python.exe (
  echo Preparando el entorno...
  %PY% -m venv .venv || goto :error
)
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\python.exe -m pip install -r requirements.txt pyinstaller || goto :error
.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean --onefile --windowed ^
  --name InformeExpediente ^
  --collect-submodules informe_expedientes ^
  --collect-data docx ^
  --collect-all rapidocr_onnxruntime ^
  --hidden-import lxml.etree --hidden-import lxml._elementpath ^
  --icon informe_expedientes\recursos\icono.ico ^
  --add-data "informe_expedientes\recursos\icono.ico;informe_expedientes\recursos" ^
  --add-data "informe_expedientes\recursos\logo_hemiciclo.png;informe_expedientes\recursos" ^
  app.py || goto :error
echo.
echo Listo: dist\InformeExpediente.exe
pause
exit /b 0

:error
echo.
echo Fallo la compilacion. Revisa los mensajes de arriba.
echo Si el error es al instalar dependencias con una version de Python muy nueva, proba con Python 3.12.
pause
exit /b 1

:buscar_python
REM 1) lanzador py  2) python en el PATH  3) carpetas donde instala python.org
set "PY="
REM 3.12 primero: el reconocimiento de texto (OCR) todavia no tiene version para Python 3.13 o posterior.
py -3.12 --version >nul 2>nul && set "PY=py -3.12" && exit /b 0
py -3 --version >nul 2>nul && set "PY=py -3" && exit /b 0
python --version >nul 2>nul && set "PY=python" && exit /b 0
for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python3*" "%ProgramFiles%\Python3*" "%ProgramFiles(x86)%\Python3*") do (
  if exist "%%~D\python.exe" set "PY="%%~D\python.exe""
)
if not defined PY exit /b 1
%PY% --version >nul 2>nul && exit /b 0
set "PY="
exit /b 1

:sin_python
echo.
echo No se encontro Python en esta PC (el "python" de la Microsoft Store es solo un atajo).
echo.
echo   1. Descargalo de https://www.python.org/downloads/ (version 3.10 o posterior).
echo   2. En la primera pantalla del instalador marca "Add python.exe to PATH".
echo      Sin permisos de administrador: desmarca "Use admin privileges when installing py.exe".
echo   3. Toca "Install Now", cerra esta ventana y volve a ejecutar este archivo.
echo.
echo Para que no aparezca mas la Microsoft Store al escribir "python": Configuracion ^> Aplicaciones
echo ^> Configuracion avanzada de aplicaciones ^> Alias de ejecucion de aplicaciones ^> desactivar los de Python.
echo.
pause
exit /b 1
