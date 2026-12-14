from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.database import initialize_database
from app.services.document_service import recover_interrupted
from app.api.routes import router


@asynccontextmanager
async def lifespan(app: FastAPI):
    initialize_database()
    recover_interrupted()
    yield


app = FastAPI(title='Document RAG Chatbot', version='1.0.0', lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=['http://localhost:5173', 'http://127.0.0.1:5173'], allow_methods=['GET', 'POST', 'DELETE'], allow_headers=['*'])
app.include_router(router)
