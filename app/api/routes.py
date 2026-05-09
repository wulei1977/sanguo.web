"""FastAPI 路由 - 游戏API"""
from __future__ import annotations
from fastapi import APIRouter, HTTPException, Depends, status, Response
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel
from typing import Optional

from app.core.game_manager import GameManager
from app.core.domestic_system import (
    execute_develop, execute_educate, execute_transport, execute_transfer,
)
from app.core.military_system import MilitarySystem
from app.core.auth import (
    User, Token, create_access_token, generate_api_key,
    get_current_user, get_current_active_user, get_admin_user, get_optional_user,
    init_default_users, create_user, get_user_by_username, timedelta,
)
import json
import shutil
from datetime import datetime
from pathlib import Path

router = APIRouter(prefix="/api")

# 全局军备系统实例
_military_system: MilitarySystem | None = None


def get_gm() -> GameManager:
    return GameManager()


def get_ms() -> MilitarySystem:
    global _military_system
    if _military_system is None:
        _military_system = MilitarySystem()
    return _military_system


# ── 认证相关请求/响应模型 ──
class UserCreate(BaseModel):
    username: str
    password: str
    is_admin: bool = False


class UserInfo(BaseModel):
    username: str
    is_admin: bool


class APIKeyResponse(BaseModel):
    api_key: str
    username: str


# ── 请求模型 ──
class NewGameRequest(BaseModel):
    faction_id: int = 1

class DomesticRequest(BaseModel):
    city_id: int
    general_id: int

class TransportRequest(BaseModel):
    source_city_id: int
    target_city_id: int
    general_id: int
    resource_type: str  # "food" or "gold"
    amount: int

class TransferRequest(BaseModel):
    source_city_id: int
    target_city_id: int
    general_id: int

class ConscriptRequest(BaseModel):
    city_id: int
    general_id: int
    amount: int
    target_general_id: int = 0

class ScoutRequest(BaseModel):
    city_id: int
    general_id: int

class RecruitRequest(BaseModel):
    city_id: int
    recruiter_id: int
    target_id: int

class FortifyRequest(BaseModel):
    city_id: int
    general_id: int

class TrainRequest(BaseModel):
    city_id: int
    general_id: int


# ── 认证接口 ──
@router.post("/auth/login")
async def login(response: Response, form_data: OAuth2PasswordRequestForm = Depends()):
    """用户登录，设置HttpOnly Cookie"""
    init_default_users()
    user = get_user_by_username(form_data.username)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户名或密码错误",
        )
    # 简单密码验证 (生产环境应使用passlib)
    from app.core.auth import _verify_password
    if not _verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户名或密码错误",
        )
    
    access_token = create_access_token(
        data={"sub": user.username},
        expires_delta=timedelta(hours=24)
    )
    
    # 设置HttpOnly Cookie
    response.set_cookie(
        key="auth_token",
        value=access_token,
        httponly=True,
        max_age=24 * 60 * 60,
        expires=24 * 60 * 60,
        samesite="lax",
        secure=False  # 开发环境设为False，生产环境应设为True
    )
    
    return {"success": True, "username": user.username}


@router.post("/auth/api-key", response_model=APIKeyResponse)
async def create_api_key(current_user: User = Depends(get_current_active_user)):
    """为当前用户生成新的API Key"""
    api_key = generate_api_key(current_user.username)
    return APIKeyResponse(api_key=api_key, username=current_user.username)


@router.get("/auth/me", response_model=UserInfo)
async def get_me(current_user: User = Depends(get_current_active_user)):
    """获取当前用户信息"""
    return UserInfo(username=current_user.username, is_admin=current_user.is_admin)


@router.post("/auth/logout")
async def logout(response: Response):
    """退出登录，清除Cookie"""
    response.delete_cookie(key="auth_token")
    return {"success": True}


@router.post("/auth/register", response_model=UserInfo)
async def register(user_data: UserCreate, admin_user: User = Depends(get_admin_user)):
    """注册新用户 (需要管理员权限)"""
    try:
        user = create_user(user_data.username, user_data.password, user_data.is_admin)
        return UserInfo(username=user.username, is_admin=user.is_admin)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


# ── 游戏控制 ──
@router.post("/game/new")
def new_game(req: NewGameRequest, current_user: User = Depends(get_current_active_user)):
    global _military_system
    GameManager.reset()
    gm = get_gm()
    gm.start_new_game(req.faction_id)
    _military_system = MilitarySystem()
    _military_system.initialize(gm)
    return {"success": True, "message": f"游戏开始！选择了势力：{gm.factions[req.faction_id].name}"}


@router.post("/game/end_turn")
def end_turn(current_user: User = Depends(get_current_active_user)):
    gm = get_gm()
    if not gm.is_game_running:
        raise HTTPException(400, "游戏未开始")
    logs = gm.end_turn()
    return {"success": True, "logs": logs, "turn": gm.current_turn,
            "year": gm.year, "season": gm.get_season_name()}


@router.get("/game/state")
def game_state(current_user: User = Depends(get_optional_user)):
    """获取游戏状态 (可选认证，已登录用户可获取完整状态)"""
    gm = get_gm()
    if not gm.is_game_running:
        return {"running": False}
    fac = gm.get_player_faction()
    resources = gm.resource_system.get_all_resources(gm.player_faction_id)
    return {
        "running": True,
        "turn": gm.current_turn,
        "year": gm.year,
        "season": gm.get_season_name(),
        "player_faction": _faction_dict(fac) if fac else None,
        "resources": resources,
        "logs": gm.game_logs[-20:],
        "authenticated": current_user is not None,
    }


# ── 势力 ──
@router.get("/factions")
def list_factions(current_user: User = Depends(get_optional_user)):
    """获取势力列表 (可选认证)"""
    gm = get_gm()
    return [_faction_dict(f) for f in gm.factions.values()]


@router.get("/factions/{faction_id}")
def get_faction(faction_id: int, current_user: User = Depends(get_optional_user)):
    """获取单个势力信息 (可选认证)"""
    gm = get_gm()
    f = gm.factions.get(faction_id)
    if not f:
        raise HTTPException(404, "势力不存在")
    return _faction_dict(f)


# ── 城池 ──
@router.get("/cities")
def list_cities(current_user: User = Depends(get_optional_user)):
    """获取城池列表 (可选认证)"""
    gm = get_gm()
    return [_city_dict(c, gm) for c in gm.cities.values()]


@router.get("/cities/{city_id}")
def get_city(city_id: int, current_user: User = Depends(get_optional_user)):
    """获取单个城池信息 (可选认证)"""
    gm = get_gm()
    c = gm.cities.get(city_id)
    if not c:
        raise HTTPException(404, "城池不存在")
    return _city_dict(c, gm)


# ── 武将 ──
@router.get("/generals")
def list_generals(faction_id: Optional[int] = None, city_id: Optional[int] = None,
                  current_user: User = Depends(get_optional_user)):
    """获取武将列表 (可选认证)"""
    gm = get_gm()
    gens = list(gm.generals.values())
    if faction_id is not None:
        gens = [g for g in gens if g.faction_id == faction_id]
    if city_id is not None:
        gens = [g for g in gens if g.city_id == city_id]
    return [_general_dict(g, gm) for g in gens]


@router.get("/generals/{general_id}")
def get_general(general_id: int, current_user: User = Depends(get_optional_user)):
    """获取单个武将信息 (可选认证)"""
    gm = get_gm()
    g = gm.generals.get(general_id)
    if not g:
        raise HTTPException(404, "武将不存在")
    return _general_dict(g, gm)


# ── 内政指令 (需要认证) ──
@router.post("/domestic/develop")
def domestic_develop(req: DomesticRequest, current_user: User = Depends(get_current_active_user)):
    gm = get_gm()
    r = execute_develop(gm, gm.player_faction_id, req.city_id, req.general_id)
    if r.success:
        gm.game_logs.append(r.message)
    return {"success": r.success, "message": r.message}


@router.post("/domestic/educate")
def domestic_educate(req: DomesticRequest, current_user: User = Depends(get_current_active_user)):
    gm = get_gm()
    r = execute_educate(gm, gm.player_faction_id, req.city_id, req.general_id)
    if r.success:
        gm.game_logs.append(r.message)
    return {"success": r.success, "message": r.message}


@router.post("/domestic/transport")
def domestic_transport(req: TransportRequest, current_user: User = Depends(get_current_active_user)):
    gm = get_gm()
    r = execute_transport(gm, gm.player_faction_id, req.source_city_id,
                          req.target_city_id, req.general_id, req.resource_type, req.amount)
    if r.success:
        gm.game_logs.append(r.message)
    return {"success": r.success, "message": r.message}


@router.post("/domestic/transfer")
def domestic_transfer(req: TransferRequest, current_user: User = Depends(get_current_active_user)):
    gm = get_gm()
    r = execute_transfer(gm, gm.player_faction_id, req.source_city_id,
                         req.target_city_id, req.general_id)
    if r.success:
        gm.game_logs.append(r.message)
    return {"success": r.success, "message": r.message}


# ── 军备指令 (需要认证) ──
@router.post("/military/scout")
def military_scout(req: ScoutRequest, current_user: User = Depends(get_current_active_user)):
    gm = get_gm()
    ms = get_ms()
    r = ms.execute_scout(gm, gm.player_faction_id, req.city_id, req.general_id)
    if r.success:
        gm.game_logs.append(r.message)
    data = {"success": r.success, "message": r.message}
    if r.discovered_general:
        data["discovered"] = _general_dict(r.discovered_general, gm)
    return data


@router.post("/military/recruit")
def military_recruit(req: RecruitRequest, current_user: User = Depends(get_current_active_user)):
    gm = get_gm()
    ms = get_ms()
    r = ms.execute_recruit(gm, gm.player_faction_id, req.city_id, req.recruiter_id, req.target_id)
    if r.success:
        gm.game_logs.append(r.message)
    return {"success": r.success, "message": r.message}


@router.post("/military/conscript")
def military_conscript(req: ConscriptRequest, current_user: User = Depends(get_current_active_user)):
    gm = get_gm()
    ms = get_ms()
    r = ms.execute_conscript(gm, gm.player_faction_id, req.city_id,
                             req.general_id, req.amount, req.target_general_id)
    if r.success:
        gm.game_logs.append(r.message)
    return {"success": r.success, "message": r.message, "troops": r.conscripted_troops}


@router.post("/military/fortify")
def military_fortify(req: FortifyRequest, current_user: User = Depends(get_current_active_user)):
    gm = get_gm()
    ms = get_ms()
    r = ms.execute_fortify(gm, gm.player_faction_id, req.city_id, req.general_id)
    if r.success:
        gm.game_logs.append(r.message)
    return {"success": r.success, "message": r.message}


@router.post("/military/train")
def military_train(req: TrainRequest, current_user: User = Depends(get_current_active_user)):
    gm = get_gm()
    ms = get_ms()
    r = ms.execute_train(gm, gm.player_faction_id, req.city_id, req.general_id)
    if r.success:
        gm.game_logs.append(r.message)
    return {"success": r.success, "message": r.message}


@router.get("/military/discovered/{city_id}")
def get_discovered(city_id: int, current_user: User = Depends(get_optional_user)):
    """获取发现的武将 (可选认证)"""
    gm = get_gm()
    ms = get_ms()
    gens = ms.discovered_generals.get(city_id, [])
    return [_general_dict(g, gm) for g in gens]


# ── 地图数据 (可选认证) ──
@router.get("/map/data")
def map_data(current_user: User = Depends(get_optional_user)):
    gm = get_gm()
    cities = []
    for c in gm.cities.values():
        fac = gm.factions.get(c.faction_id)
        cities.append({
            "id": c.id, "name": c.name, "x": c.x, "y": c.y,
            "faction_id": c.faction_id,
            "faction_name": fac.name if fac else "无",
            "color": fac.color if fac else "#888",
            "population": c.population, "troop_count": c.troop_count,
            "is_capital": c.is_capital,
            "defense": c.defense,
            "wall_level": c.wall_level,
            "food_storage": c.food_storage,
            "gold_storage": c.gold_storage,
            "food_production": c.food_production,
            "gold_production": c.gold_production,
            "type": c.type,
            "recruiting_speed": c.recruiting_speed,
        })
    geo = gm.geography.model_dump() if gm.geography else {}
    return {"cities": cities, "geography": geo}


# ── 保存地图编辑 ──
class CityEditData(BaseModel):
    Id: int
    Name: str
    FactionId: int
    X: int
    Y: int
    Population: int
    Defense: int
    WallLevel: int
    FoodStorage: int
    GoldStorage: int
    TroopCount: int
    Type: int = 3
    FoodProduction: int
    GoldProduction: int
    RecruitingSpeed: int = 200
    IsCapital: bool = False

class SaveMapRequest(BaseModel):
    cities: list[CityEditData]

@router.post("/map/save")
def save_map_data(req: SaveMapRequest, current_user: User = Depends(get_admin_user)):
    """保存地图编辑，自动备份原文件 (需要管理员权限)"""
    try:
        # 获取Cities.json路径
        cities_path = Path(__file__).parent.parent.parent / "data" / "Cities.json"
        
        # 创建备份
        if cities_path.exists():
            timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
            backup_path = cities_path.parent / f"Cities_{timestamp}.json"
            shutil.copy2(cities_path, backup_path)
            backup_name = backup_path.name
        else:
            backup_name = None
        
        # 写入新数据
        cities_data = [city.model_dump() for city in req.cities]
        with open(cities_path, 'w', encoding='utf-8') as f:
            json.dump(cities_data, f, ensure_ascii=False, indent=2)
        
        return {
            "success": True,
            "message": "保存成功",
            "backup": backup_name or "无备份"
        }
    except Exception as e:
        return {
            "success": False,
            "message": str(e),
            "backup": None
        }


# ── 序列化辅助 ──
def _faction_dict(f) -> dict:
    gm = get_gm()
    return {
        "id": f.id, "name": f.name, "leader": f.leader,
        "city_count": len(f.city_ids), "general_count": len(f.general_ids),
        "color": f.color,
        "type": "player" if f.type == 0 else "ai",
        "power": f.calculate_power(),
    }


def _city_dict(c, gm) -> dict:
    fac = gm.factions.get(c.faction_id)
    generals = gm.get_city_generals(c.id)
    return {
        "id": c.id, "name": c.name,
        "faction_id": c.faction_id,
        "faction_name": fac.name if fac else "无",
        "faction_color": fac.color if fac else "#888",
        "x": c.x, "y": c.y,
        "population": c.population, "defense": c.defense,
        "wall_level": c.wall_level,
        "food_storage": c.food_storage, "gold_storage": c.gold_storage,
        "troop_count": c.troop_count,
        "food_production": c.food_production, "gold_production": c.gold_production,
        "is_capital": c.is_capital, "is_sieged": c.is_sieged,
        "general_count": len(generals),
        "generals": [{"id": g.id, "name": g.name, "avatar": g.avatar} for g in generals],
    }


def _general_dict(g, gm) -> dict:
    fac = gm.factions.get(g.faction_id)
    city = gm.cities.get(g.city_id)
    return {
        "id": g.id, "name": g.name, "nickname": g.nickname,
        "force": g.force, "intelligence": g.intelligence,
        "leadership": g.leadership, "politics": g.politics, "charm": g.charm,
        "loyalty": g.loyalty, "age": g.age, "gender": g.gender,
        "faction_id": g.faction_id,
        "faction_name": fac.name if fac else "无",
        "city_id": g.city_id,
        "city_name": city.name if city else "无",
        "level": g.level, "experience": g.experience,
        "avatar": g.avatar,
        "overall_rating": g.get_overall_rating(),
        "is_idle": g.domestic_state == 0,
        "is_leader": gm.is_leader(g),
    }
