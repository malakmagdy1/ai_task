Atlas Structured Answer Fix — Qwen3/Ollama

1. Stop FastAPI with Ctrl+C.
2. Copy backend/app/services/llm.py into C:\1.malak\aitask\backend\app\services\llm.py (overwrite).
3. Copy backend/tests/test_structured_ollama.py into C:\1.malak\aitask\backend\tests\.
4. Run from backend folder:
   .\.venv\Scripts\python.exe -m pytest tests/test_structured_ollama.py -q
   .\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
5. In the browser, create a NEW conversation and retry the policy question.

This fix constrains Ollama to JSON with a short answer, requests Qwen thinking off,
and blocks obvious reasoning output. If the model violates the requested format,
you get a controlled error rather than a leaked chain of thought. The previous
conversations saved in SQLite are left unchanged.
