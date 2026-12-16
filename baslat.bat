@echo off
title FORMA — Bilimsel Antrenman Planlayici
cd /d "%~dp0"
echo FORMA sunucusu baslatiliyor (http://localhost:8501)...
echo Bu pencereyi acik tuttugunuz surece site calismaya devam eder.
echo.
.\pythoncore-3.14-64\python.exe -m streamlit run app.py --server.fileWatcherType none --server.port 8501
pause
