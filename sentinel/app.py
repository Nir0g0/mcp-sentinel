from contextlib import asynccontextmanager

from fastapi import FastAPI

from sentinel import __version__


@asynccontextmanager
async def lifespan(_app: FastAPI):
    yield


app = FastAPI(
    title="MCP Sentinel",
    version=__version__,
    description="Security and observability proxy for MCP servers",
    lifespan=lifespan,
)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "version": __version__}
