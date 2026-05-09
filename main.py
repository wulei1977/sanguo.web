"""三国志策略游戏 - Web版入口"""
import os
from fastapi import FastAPI, Request, Depends
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse, RedirectResponse
from dotenv import load_dotenv

from app.api.routes import router as api_router
from app.core.auth import (
    init_default_users, DEFAULT_ADMIN_USERNAME, DEFAULT_ADMIN_PASSWORD, 
    DEFAULT_PLAYER_USERNAME, DEFAULT_PLAYER_PASSWORD, get_optional_user_from_cookie, User
)

# 加载环境变量
load_dotenv()

# 服务器配置
HOST = os.getenv("HOST", "0.0.0.0")
PORT = int(os.getenv("PORT", "8000"))
DEBUG = os.getenv("DEBUG", "true").lower() == "true"

app = FastAPI(title="三国志策略游戏", version="1.0.0", debug=DEBUG)

# 初始化默认用户
@app.on_event("startup")
async def startup_event():
    init_default_users()
    print("=" * 50)
    print("默认用户已初始化:")
    print(f"  用户名: {DEFAULT_ADMIN_USERNAME}  密码: {DEFAULT_ADMIN_PASSWORD}  (管理员)")
    print(f"  用户名: {DEFAULT_PLAYER_USERNAME} 密码: {DEFAULT_PLAYER_PASSWORD} (普通用户)")
    print("=" * 50)

# 静态文件
static_dir = os.path.join(os.path.dirname(__file__), "static")
app.mount("/static", StaticFiles(directory=static_dir), name="static")

# 资源文件
resources_dir = os.path.join(os.path.dirname(__file__), "resources")
app.mount("/resources", StaticFiles(directory=resources_dir), name="resources")

# 模板
templates_dir = os.path.join(os.path.dirname(__file__), "templates")
templates = Jinja2Templates(directory=templates_dir)

# API路由
app.include_router(api_router)


# ── 页面路由 ──
@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    """根路径重定向到登录页"""
    return templates.TemplateResponse("login.html", {"request": request})


@app.get("/login", response_class=HTMLResponse)
async def login_page(request: Request):
    """登录页面"""
    return templates.TemplateResponse("login.html", {"request": request})


@app.get("/game", response_class=HTMLResponse)
async def game_page(request: Request, current_user: User = Depends(get_optional_user_from_cookie)):
    """游戏页面 - 需要登录才能访问"""
    if not current_user:
        # 未登录，重定向到登录页
        return RedirectResponse(url="/login", status_code=302)
    return templates.TemplateResponse("game.html", {"request": request})


@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host=HOST, port=PORT, reload=DEBUG)
