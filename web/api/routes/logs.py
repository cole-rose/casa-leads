"""Log endpoints: last-N lines and SSE tail."""
import asyncio
from pathlib import Path

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

import config
from ..auth import verify_token
from ..models import LogsResponse

router = APIRouter(dependencies=[Depends(verify_token)])

_TAIL_LINES = 150
_SSE_INITIAL_LINES = 50


@router.get("/logs", response_model=LogsResponse)
def get_logs():
    log_file = Path(config.LOG_FILE)
    if not log_file.exists():
        return LogsResponse(lines=[])
    with open(log_file) as f:
        all_lines = f.readlines()
    return LogsResponse(lines=[ln.rstrip("\n") for ln in all_lines[-_TAIL_LINES:]])


@router.get("/logs/stream")
async def stream_logs():
    """SSE endpoint: sends the last 50 lines then tails new output."""
    log_file = Path(config.LOG_FILE)

    async def event_generator():
        # Flush existing tail first
        if log_file.exists():
            with open(log_file) as f:
                seed_lines = f.readlines()[-_SSE_INITIAL_LINES:]
            for line in seed_lines:
                yield f"data: {line.rstrip()}\n\n"

        # Wait for the file to exist if it doesn't yet
        while not log_file.exists():
            await asyncio.sleep(2)

        # Tail: seek to end, emit new lines as they appear
        with open(log_file) as f:
            f.seek(0, 2)
            while True:
                line = f.readline()
                if line:
                    yield f"data: {line.rstrip()}\n\n"
                else:
                    await asyncio.sleep(1)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
