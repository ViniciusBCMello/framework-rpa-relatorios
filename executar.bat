@echo off
REM Uso no Agendador de Tarefas: executar.bat robos\relatorio_atendimento.json
REM As variaveis de ambiente (.env.example) devem estar definidas para o usuario da tarefa.
cd /d "%~dp0"
".venv\Scripts\python.exe" executar.py %1
exit /b %ERRORLEVEL%
