import os
import json
import logging
from typing import AsyncGenerator
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
import httpx
import redis.asyncio as redis
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="JARVIS OS - Core Backend")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], # Tighten in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379")
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.1:8b")

redis_client = redis.from_url(REDIS_URL, decode_responses=True)

class ChatRequest(BaseModel):
    message: str
    session_id: str



# Fallback memory if Redis is unavailable
local_memory = {}

@app.on_event("startup")
async def startup_event():
    logger.info("Starting up JARVIS OS Core Backend...")
    try:
        await redis_client.get("test_connection")
        logger.info("Connected to Redis successfully.")
    except Exception as e:
        logger.warning(f"Could not connect to Redis: {e}. Falling back to in-memory storage.")

@app.on_event("shutdown")
async def shutdown_event():
    await redis_client.close()

from agent import run_agent_stream

async def stream_ollama(prompt: str, session_id: str) -> AsyncGenerator[str, None]:
    try:
        async for event in run_agent_stream(prompt, session_id):
            kind = event["event"]
            if kind == "on_chat_model_stream":
                # Only stream tokens from the assistant
                message_chunk = event["data"]["chunk"]
                if message_chunk.content:
                    yield f"data: {json.dumps({'content': message_chunk.content})}\n\n"
            elif kind == "on_tool_start":
                tool_name = event["name"]
                yield f"data: {json.dumps({'tool_status': f'Running {tool_name}...'})}\n\n"
            elif kind == "on_tool_end":
                tool_name = event["name"]
                yield f"data: {json.dumps({'tool_status': f'Finished {tool_name}.'})}\n\n"
    except Exception as e:
        logger.error(f"Error running agent: {e}")
        yield f"data: {json.dumps({'error': str(e)})}\n\n"

@app.post("/api/v1/chat/stream")
async def chat_stream(request: ChatRequest):
    return StreamingResponse(
        stream_ollama(request.message, request.session_id),
        media_type="text/event-stream"
    )

@app.get("/health")
async def health_check():
    return {"status": "ok", "service": "core-backend"}
