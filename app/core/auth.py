"""身份验证模块 - API-Key及JWT认证"""
from __future__ import annotations
from datetime import datetime, timedelta
from typing import Optional
import secrets
import hashlib
import os

from fastapi import Depends, HTTPException, status, Request
from fastapi.security import APIKeyHeader, OAuth2PasswordBearer
from pydantic import BaseModel
from jose import JWTError, jwt
from dotenv import load_dotenv

# 加载环境变量
load_dotenv()

# ── 配置 (从环境变量读取) ──
SECRET_KEY = os.getenv("SECRET_KEY", secrets.token_urlsafe(32))
ALGORITHM = os.getenv("ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_HOURS = int(os.getenv("ACCESS_TOKEN_EXPIRE_HOURS", "24"))

# 默认用户配置
DEFAULT_ADMIN_USERNAME = os.getenv("DEFAULT_ADMIN_USERNAME", "admin")
DEFAULT_ADMIN_PASSWORD = os.getenv("DEFAULT_ADMIN_PASSWORD", "admin123")
DEFAULT_PLAYER_USERNAME = os.getenv("DEFAULT_PLAYER_USERNAME", "player")
DEFAULT_PLAYER_PASSWORD = os.getenv("DEFAULT_PLAYER_PASSWORD", "player123")

# API Key 配置
API_KEY_NAME = "X-API-Key"
api_key_header = APIKeyHeader(name=API_KEY_NAME, auto_error=False)

# OAuth2 配置
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login", auto_error=False)


# ── 模型 ──
class User(BaseModel):
    username: str
    hashed_password: str
    is_admin: bool = False


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class UserInDB(User):
    pass


# ── 模拟用户存储 (生产环境应使用数据库) ──
# 密码使用SHA256哈希存储
_fake_users_db: dict[str, UserInDB] = {}

# API Key存储 (key -> username)
_api_keys: dict[str, str] = {}


def _hash_password(password: str) -> str:
    """密码哈希"""
    return hashlib.sha256(password.encode()).hexdigest()


def _verify_password(plain_password: str, hashed_password: str) -> bool:
    """验证密码"""
    return _hash_password(plain_password) == hashed_password


def init_default_users():
    """初始化默认用户"""
    if DEFAULT_ADMIN_USERNAME not in _fake_users_db:
        _fake_users_db[DEFAULT_ADMIN_USERNAME] = UserInDB(
            username=DEFAULT_ADMIN_USERNAME,
            hashed_password=_hash_password(DEFAULT_ADMIN_PASSWORD),
            is_admin=True
        )
    if DEFAULT_PLAYER_USERNAME not in _fake_users_db:
        _fake_users_db[DEFAULT_PLAYER_USERNAME] = UserInDB(
            username=DEFAULT_PLAYER_USERNAME,
            hashed_password=_hash_password(DEFAULT_PLAYER_PASSWORD),
            is_admin=False
        )


def create_user(username: str, password: str, is_admin: bool = False) -> User:
    """创建用户"""
    if username in _fake_users_db:
        raise ValueError(f"用户 {username} 已存在")
    user = UserInDB(
        username=username,
        hashed_password=_hash_password(password),
        is_admin=is_admin
    )
    _fake_users_db[username] = user
    return user


def generate_api_key(username: str) -> str:
    """为用户生成API Key"""
    api_key = f"sk-{secrets.token_urlsafe(24)}"
    _api_keys[api_key] = username
    return api_key


def get_user_by_username(username: str) -> Optional[UserInDB]:
    """通过用户名获取用户"""
    return _fake_users_db.get(username)


def get_user_by_api_key(api_key: str) -> Optional[UserInDB]:
    """通过API Key获取用户"""
    username = _api_keys.get(api_key)
    if username:
        return _fake_users_db.get(username)
    return None


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """创建JWT访问令牌"""
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(hours=ACCESS_TOKEN_EXPIRE_HOURS)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt


def decode_token(token: str) -> Optional[str]:
    """解码JWT令牌，返回用户名"""
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            return None
        return username
    except JWTError:
        return None


# ── 依赖项 ──
async def get_current_user(
    request: Request,
    api_key: Optional[str] = Depends(api_key_header),
    token: Optional[str] = Depends(oauth2_scheme)
) -> User:
    """
    获取当前用户 (支持Cookie、API Key或JWT Token)
    优先检查Cookie，其次API Key，最后JWT Token
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="无效的身份验证凭据",
        headers={"WWW-Authenticate": "Bearer"},
    )
    
    # 尝试从Cookie获取token
    cookie_token = request.cookies.get("auth_token")
    if cookie_token:
        username = decode_token(cookie_token)
        if username:
            user = get_user_by_username(username)
            if user:
                return user
    
    # 尝试API Key认证
    if api_key:
        user = get_user_by_api_key(api_key)
        if user:
            return user
    
    # 尝试JWT Token认证
    if token:
        username = decode_token(token)
        if username:
            user = get_user_by_username(username)
            if user:
                return user
    
    raise credentials_exception


async def get_current_active_user(
    current_user: User = Depends(get_current_user)
) -> User:
    """获取当前活跃用户"""
    return current_user


async def get_admin_user(
    current_user: User = Depends(get_current_user)
) -> User:
    """获取管理员用户 (需要管理员权限)"""
    if not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="权限不足，需要管理员权限"
        )
    return current_user


# 可选认证 (不强制要求登录) - 从Cookie或Header获取token
async def get_optional_user(
    request: Request,
    api_key: Optional[str] = Depends(api_key_header),
    token: Optional[str] = Depends(oauth2_scheme)
) -> Optional[User]:
    """
    获取可选用户 (不强制要求认证)
    优先从Cookie获取，其次从Header获取
    """
    # 尝试从Cookie获取token
    cookie_token = request.cookies.get("auth_token")
    if cookie_token:
        username = decode_token(cookie_token)
        if username:
            user = get_user_by_username(username)
            if user:
                return user
    
    # 尝试API Key认证
    if api_key:
        user = get_user_by_api_key(api_key)
        if user:
            return user
    
    # 尝试JWT Token认证
    if token:
        username = decode_token(token)
        if username:
            user = get_user_by_username(username)
            if user:
                return user
    
    return None


# 页面路由专用 - 从Cookie获取token
async def get_optional_user_from_cookie(
    request: Request,
) -> Optional[User]:
    """
    从Cookie获取用户信息 (用于页面路由)
    """
    token = request.cookies.get("auth_token")
    if token:
        username = decode_token(token)
        if username:
            user = get_user_by_username(username)
            if user:
                return user
    
    return None
