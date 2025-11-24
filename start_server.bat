@echo off
cd /d "C:\Users\David Guo\Documents\Sincerity"
python -m uvicorn api:app --host 0.0.0.0 --port 8000
