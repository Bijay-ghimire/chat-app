mkdir chat-app
cd chat-app
git init -b main
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install fastapi "uvicorn[standard]"
pip freeze > requirements.txt
mkdir app