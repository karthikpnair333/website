@echo off
cd /d "%~dp0"
if not exist venv ( python -m venv venv || goto :error )
call venv\Scripts\activate.bat
python -m pip install -r requirements.txt || goto :error
set DJANGO_DEBUG=1
python manage.py makemigrations website || goto :error
python manage.py migrate || goto :error
python manage.py seed || goto :error
python manage.py ensure_admin || goto :error
start http://127.0.0.1:8000/
python manage.py runserver
goto :eof
:error
echo.
echo Something went wrong. Please send a screenshot of this window.
pause
