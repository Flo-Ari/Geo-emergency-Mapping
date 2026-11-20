import json
import logging
import time
import uuid
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DBAPIError
from app.api.platform import router as platform_router
from app.api.routes import router
from app.api.fetch import router as fetch_router
from app.api.agent import router as agent_router
from app.api.workspace import router as workspace_router
from app.api.external import router as external_router
from app.api.disaster import router as disaster_router
from app.api.range_analysis import router as analysis_router
from app.schemas.spatial import ErrorResponse

logging.basicConfig(level=logging.INFO, format='%(message)s')
logger = logging.getLogger('geoinsight')
app = FastAPI(title='Geo-emergency Mapping API', version='0.1.0', description='第一阶段：真实 PostGIS 查询；输入均为 WGS84，经度在前。',
              responses={code: {'model': ErrorResponse} for code in (401, 413, 422, 500, 503, 504)})
from app.management_bridge import management_request
app.middleware("http")(management_request)

app.include_router(router)
app.include_router(platform_router)
app.include_router(fetch_router)
app.include_router(agent_router)
app.include_router(workspace_router)
app.include_router(external_router)
app.include_router(disaster_router)
app.include_router(analysis_router)


def error(request: Request, status: int, code: str, message: str, headers=None):
    return JSONResponse(status_code=status, content={'error': {'code': code, 'message': message,
                        'request_id': getattr(request.state, 'request_id', 'unknown')}}, headers=headers)


@app.middleware('http')
async def trace(request: Request, call_next):
    request.state.request_id = str(uuid.uuid4())
    started = time.perf_counter()
    response = await call_next(request)
    response.headers['X-Request-ID'] = request.state.request_id
    logger.info(json.dumps({'request_id': request.state.request_id, 'method': request.method,
                            'path': request.url.path, 'status': response.status_code,
                            'duration_ms': round((time.perf_counter() - started) * 1000, 2)}))
    return response


@app.exception_handler(HTTPException)
async def http_error(request, exc):
    return error(request, exc.status_code, 'request_error', str(exc.detail), exc.headers)


@app.exception_handler(RequestValidationError)
async def validation_error(request, exc):
    # Do not echo uploaded data, credentials, or arbitrary request bodies in error logs.
    details = '; '.join(f'{".".join(map(str, e["loc"]))}: {e["msg"]}' for e in exc.errors())
    return error(request, 422, 'validation_error', details)


@app.exception_handler(DBAPIError)
async def database_error(request, exc):
    sqlstate = getattr(exc.orig, 'sqlstate', None)
    logger.error(json.dumps({'request_id': request.state.request_id, 'event': 'database_error', 'sqlstate': sqlstate}))
    if sqlstate == '57014':
        return error(request, 504, 'query_timeout', '查询超时，请缩小查询范围')
    return error(request, 503, 'database_unavailable', '数据库暂不可用，请稍后重试')


@app.exception_handler(Exception)
async def unexpected_error(request, exc):
    logger.error(json.dumps({'request_id': getattr(request.state, 'request_id', 'unknown'),
                            'event': 'unexpected_error', 'exception_type': type(exc).__name__}))
    return error(request, 500, 'internal_error', '服务异常，请使用 request_id 排查日志')
