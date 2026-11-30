@echo off
setlocal
set "ROOT=%~dp0"
echo ============================================
echo   Infinity AI - configurar a IA (uma vez so)
echo ============================================
echo.
echo Qual provedor voce usa?
echo   1 = Gemini (Google AI Studio)
echo   2 = OpenAI
echo.
set /p "OP=Digite 1 ou 2: "
set /p "KEY=Cole a chave (clique com o botao direito para colar): "

if "%OP%"=="1" (
  (
    echo OPENAI_API_KEY=%KEY%
    echo OPENAI_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
    echo OPENAI_MODEL=gemini-3.5-flash-lite
  ) > "%ROOT%backend\.env"
) else (
  (
    echo OPENAI_API_KEY=%KEY%
    echo OPENAI_MODEL=gpt-4o-mini
  ) > "%ROOT%backend\.env"
)
echo.
echo Pronto. Chave salva em backend\.env.
echo Se o Infinity estiver aberto, feche as janelas dele e abra de novo com iniciar-infinity.bat.
pause
