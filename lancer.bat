@echo off
rem Lance le tableau de bord sous Windows : double-clic, ou lancer.bat [options]
setlocal
chcp 65001 >nul
cd /d "%~dp0"

py -3 -c "import sys; sys.exit(sys.version_info < (3, 11))" >nul 2>&1
if not errorlevel 1 (
  py -3 lancer.py %*
  goto fin
)

python -c "import sys; sys.exit(sys.version_info < (3, 11))" >nul 2>&1
if not errorlevel 1 (
  python lancer.py %*
  goto fin
)

echo Python 3.11 ou plus recent est introuvable.
echo Installez-le avec : winget install Python.Python.3.13
echo puis relancez ce fichier.
set CODE=1
goto sortie

:fin
set CODE=%ERRORLEVEL%
:sortie
rem La fenetre reste ouverte en cas d'erreur, pour pouvoir lire le message.
if not "%CODE%"=="0" if "%CI%"=="" pause
exit /b %CODE%
