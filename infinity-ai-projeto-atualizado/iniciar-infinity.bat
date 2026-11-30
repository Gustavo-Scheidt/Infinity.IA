@echo off
setlocal EnableExtensions
set "ROOT=%~dp0"
title Infinity AI - Inicializador

echo ============================================
echo             INFINITY AI                    
echo ============================================
echo.

rem Verifica e prepara o ambiente Python do backend.
pushd "%ROOT%backend"
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -c "import sys" >nul 2>&1
  if not errorlevel 1 goto check_backend_packages
)
goto recreate_venv

:check_backend_packages
".venv\Scripts\python.exe" -c "import fastapi,uvicorn,pydantic_settings,multipart,sqlalchemy,openai" >nul 2>&1
if not errorlevel 1 goto backend_ready
echo [Infinity] Instalando dependencias do backend...
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto backend_setup_failed
goto backend_ready

:recreate_venv
echo [Infinity] O ambiente Python existente nao iniciou. Preparando um ambiente novo...
if exist ".venv" ren ".venv" ".venv-backup-%RANDOM%"
where py >nul 2>&1
if not errorlevel 1 (
  py -3 -m venv .venv
  if not errorlevel 1 goto install_backend_packages
)
where python >nul 2>&1
if not errorlevel 1 (
  python -m venv .venv
  if not errorlevel 1 goto install_backend_packages
)
echo [ERRO] Python 3 nao foi encontrado. Instale Python 3.11 ou superior e tente novamente.
goto backend_setup_failed

:install_backend_packages
echo [Infinity] Instalando dependencias do backend...
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto backend_setup_failed

:backend_ready
popd

rem Instala as dependencias do frontend quando ainda nao existem.
if not exist "%ROOT%frontend\node_modules" (
  echo [Infinity] Instalando dependencias do frontend...
  pushd "%ROOT%frontend"
  call npm install
  if errorlevel 1 goto frontend_setup_failed
  popd
)

if not exist "%ROOT%backend\.env" (
  echo [Infinity] IA nao configurada; a analise estatica continua disponivel.
  echo [Infinity] Para configurar um provedor de IA, rode configurar-ia.bat.
  echo.
)

rem Inicia backend e frontend em terminais separados.
start "Infinity - Backend" /d "%ROOT%backend" cmd /k ".venv\Scripts\python.exe -m uvicorn app.main:app --reload --reload-dir app"
start "Infinity - Frontend" /d "%ROOT%frontend" cmd /k "npm run dev"

echo [Infinity] Aguardando a API responder na porta 8000...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ok=$false; for($i=0; $i -lt 30; $i++){ try { Invoke-RestMethod 'http://127.0.0.1:8000/api/v1/health' -TimeoutSec 1 | Out-Null; $ok=$true; break } catch { Start-Sleep -Seconds 1 } }; if($ok){ exit 0 } else { exit 1 }"
if errorlevel 1 goto backend_start_failed

echo [Infinity] Backend e frontend iniciados. Abrindo o Infinity AI...
start "" http://localhost:5173
timeout /t 3 >nul
exit /b 0

:backend_start_failed
echo.
echo [ERRO] O frontend foi iniciado, mas a API nao respondeu na porta 8000.
echo Veja a janela "Infinity - Backend" para ler o erro de inicializacao.
echo Corrija o erro e rode este arquivo novamente.
echo.
pause
exit /b 1

:backend_setup_failed
popd
echo.
echo [ERRO] Nao foi possivel preparar o backend. Confira Python e as dependencias.
echo Se um ambiente antigo foi encontrado, ele foi preservado como .venv-backup-...
echo.
pause
exit /b 1

:frontend_setup_failed
popd
echo.
echo [ERRO] Nao foi possivel instalar as dependencias do frontend.
echo Confira se Node.js e npm estao instalados e tente novamente.
echo.
pause
exit /b 1
