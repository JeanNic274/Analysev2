@echo off

set DIRECTORY="C:\Users\jnich\Documents\GitHub\Analysev2"


cd /d %DIRECTORY%

:restart
"AnalyseV2\Scripts\python.exe" "main.py"
goto restart