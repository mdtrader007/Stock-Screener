@echo off
title Nifty Momentum Scanner

cd /d C:\Users\DELL\Desktop\Market_scanner2

echo Starting Collector...
start cmd /k python modules\collector.py

timeout /t 5 >nul

echo Starting Dashboard...
start cmd /k python -m streamlit run app.py

echo Scanner Started Successfully
exit