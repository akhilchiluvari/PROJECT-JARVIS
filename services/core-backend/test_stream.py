import httpx
import asyncio
import json

async def test():
    async with httpx.AsyncClient() as client:
        try:
            async with client.stream("POST", "http://localhost:8001/api/v1/chat/stream", json={"message": "hello", "session_id": "1234"}) as response:
                print(f"Status: {response.status_code}")
                async for chunk in response.aiter_lines():
                    print(chunk)
        except Exception as e:
            print(f"Exception: {e}")

asyncio.run(test())
