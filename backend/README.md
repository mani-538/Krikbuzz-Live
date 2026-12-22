# Krikbuzz Live - Backend

Python 3.12 + FastAPI backend service for **Krikbuzz Live**.

## Prerequisites

- Python 3.12
- Virtual environment at `D:\Krikbuzz-Live\backend-venv`

## Installation

From the repository root (`D:\Krikbuzz-Live`):

```powershell
.\backend-venv\Scripts\pip.exe install -r backend\requirements.txt
```

## Running the Server

From the repository root (`D:\Krikbuzz-Live`):

```powershell
.\backend-venv\Scripts\uvicorn.exe backend.app.main:app --reload --host 0.0.0.0 --port 8000
```

The health endpoint is available at `http://localhost:8000/api/health` and returns:

```json
{"status":"ok"}
```

## Running Tests

From the repository root (`D:\Krikbuzz-Live`):

```powershell
.\backend-venv\Scripts\pytest.exe backend\tests
```
