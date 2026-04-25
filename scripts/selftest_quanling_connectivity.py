"""Minimal connectivity self-test for Quanling routing and platform creation flow."""

import asyncio
from dataclasses import dataclass
import sys
from pathlib import Path
import types

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

try:
    import playwright.async_api  # noqa: F401
except ModuleNotFoundError:
    playwright_module = types.ModuleType("playwright")
    async_api_module = types.ModuleType("playwright.async_api")

    async def _not_available(*args, **kwargs):
        raise RuntimeError("playwright is not available in this environment")

    async_api_module.async_playwright = _not_available
    async_api_module.Browser = object
    async_api_module.Page = object
    async_api_module.BrowserContext = object
    playwright_module.async_api = async_api_module
    sys.modules["playwright"] = playwright_module
    sys.modules["playwright.async_api"] = async_api_module

try:
    import fastapi  # noqa: F401
except ModuleNotFoundError:
    fastapi_module = types.ModuleType("fastapi")
    fastapi_responses_module = types.ModuleType("fastapi.responses")
    fastapi_middleware_module = types.ModuleType("fastapi.middleware")
    fastapi_cors_module = types.ModuleType("fastapi.middleware.cors")

    class HTTPException(Exception):
        def __init__(self, status_code: int = 500, detail: str = ""):
            super().__init__(detail)
            self.status_code = status_code
            self.detail = detail

    class Request:
        pass

    class FastAPI:
        def __init__(self, *args, **kwargs):
            pass

        def add_middleware(self, *args, **kwargs):
            return None

        def get(self, *args, **kwargs):
            def decorator(fn):
                return fn

            return decorator

        def post(self, *args, **kwargs):
            def decorator(fn):
                return fn

            return decorator

        def on_event(self, *args, **kwargs):
            def decorator(fn):
                return fn

            return decorator

    class StreamingResponse:
        def __init__(self, *args, **kwargs):
            pass

    class JSONResponse:
        def __init__(self, *args, **kwargs):
            pass

    class CORSMiddleware:
        pass

    fastapi_module.FastAPI = FastAPI
    fastapi_module.HTTPException = HTTPException
    fastapi_module.Request = Request
    fastapi_responses_module.StreamingResponse = StreamingResponse
    fastapi_responses_module.JSONResponse = JSONResponse
    fastapi_cors_module.CORSMiddleware = CORSMiddleware

    sys.modules["fastapi"] = fastapi_module
    sys.modules["fastapi.responses"] = fastapi_responses_module
    sys.modules["fastapi.middleware"] = fastapi_middleware_module
    sys.modules["fastapi.middleware.cors"] = fastapi_cors_module

try:
    import pydantic  # noqa: F401
except ModuleNotFoundError:
    pydantic_module = types.ModuleType("pydantic")

    class BaseModel:
        def __init__(self, **kwargs):
            for k, v in kwargs.items():
                setattr(self, k, v)

    def Field(default=None, **kwargs):
        return default

    def ConfigDict(**kwargs):
        return kwargs

    pydantic_module.BaseModel = BaseModel
    pydantic_module.Field = Field
    pydantic_module.ConfigDict = ConfigDict
    sys.modules["pydantic"] = pydantic_module

if "platforms" not in sys.modules:
    platforms_module = types.ModuleType("platforms")

    class BasePlatform:
        pass

    def get_platform(name: str):
        raise RuntimeError(f"unexpected real platform initialization: {name}")

    platforms_module.BasePlatform = BasePlatform
    platforms_module.get_platform = get_platform
    sys.modules["platforms"] = platforms_module

import api_server


@dataclass
class FakePlatform:
    name: str
    init_called: bool = False
    wait_called: bool = False
    callback_set: bool = False

    def set_browser_closed_callback(self, callback):
        self.callback_set = callback is not None

    async def init_browser(self, headless: bool = False):
        self.init_called = True

    async def wait_for_login(self):
        self.wait_called = True
        return True


async def _run_test() -> None:
    original_get_platform = api_server.get_platform
    original_selected = api_server.os.environ.get("SELECTED_PLATFORM")

    created = []

    def fake_get_platform(name: str):
        created.append(name)
        return FakePlatform(name=name)

    try:
        api_server.get_platform = fake_get_platform
        api_server.os.environ.pop("SELECTED_PLATFORM", None)

        api_server.platform_instances.clear()
        api_server.platform_locks.clear()
        api_server.init_locks.clear()

        routed = api_server.get_platform_name_from_model("quanling")
        assert routed == "quanling", f"expected 'quanling', got '{routed}'"

        p1 = await api_server.get_or_create_platform("quanling")
        p2 = await api_server.get_or_create_platform("quanling")

        assert p1 is p2, "platform instance should be reused"
        assert p1.name == "quanling", "platform name mismatch"
        assert p1.init_called, "init_browser was not called"
        assert p1.wait_called, "wait_for_login was not called"
        assert p1.callback_set, "browser closed callback was not set"
        assert created == ["quanling"], f"unexpected creation flow: {created}"

    finally:
        api_server.get_platform = original_get_platform
        if original_selected is None:
            api_server.os.environ.pop("SELECTED_PLATFORM", None)
        else:
            api_server.os.environ["SELECTED_PLATFORM"] = original_selected

        api_server.platform_instances.clear()
        api_server.platform_locks.clear()
        api_server.init_locks.clear()


def main() -> None:
    asyncio.run(_run_test())
    print("PASS: quanling routing and platform creation flow")


if __name__ == "__main__":
    main()
