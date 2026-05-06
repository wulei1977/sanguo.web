"""数据加载器 - 从JSON文件加载游戏数据"""
import json
import os
from typing import Optional
from app.models.city import City, CityType
from app.models.general import General
from app.models.geography import GeographyData

DATA_FOLDER = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "data")


def _load_json(filename: str) -> Optional[list | dict]:
    filepath = os.path.join(DATA_FOLDER, filename)
    if not os.path.exists(filepath):
        print(f"数据文件不存在: {filepath}")
        return None
    with open(filepath, "r", encoding="utf-8") as f:
        return json.load(f)


def load_cities() -> list[City]:
    raw = _load_json("Cities.json")
    if not raw:
        return []
    cities: list[City] = []
    for item in raw:
        city = City(
            id=item.get("Id", 0),
            name=item.get("Name", ""),
            faction_id=item.get("FactionId", 0),
            x=item.get("X", 0),
            y=item.get("Y", 0),
            population=item.get("Population", 0),
            defense=item.get("Defense", 0),
            wall_level=item.get("WallLevel", 1),
            food_storage=item.get("FoodStorage", 0),
            gold_storage=item.get("GoldStorage", 0),
            troop_count=item.get("TroopCount", 0),
            type=CityType(item.get("Type", 2)),
            food_production=item.get("FoodProduction", 0),
            gold_production=item.get("GoldProduction", 0),
            recruiting_speed=item.get("RecruitingSpeed", 0),
            is_capital=item.get("IsCapital", False),
        )
        cities.append(city)
    print(f"成功加载 {len(cities)} 座城池数据")
    return cities


def load_generals() -> list[General]:
    raw = _load_json("Generals.json")
    if not raw:
        return []
    generals: list[General] = []
    for item in raw:
        general = General(
            id=item.get("Id", 0),
            name=item.get("Name", ""),
            nickname=item.get("Nickname", ""),
            force=item.get("Force", 0),
            intelligence=item.get("Intelligence", 0),
            leadership=item.get("Leadership", 0),
            politics=item.get("Politics", 0),
            charm=item.get("Charm", 0),
            age=item.get("Age", 0),
            gender=item.get("Gender", "男"),
            faction_id=item.get("FactionId", 0),
            city_id=item.get("CityId", 0),
            level=item.get("Level", 1),
            avatar=item.get("Avatar", ""),
        )
        generals.append(general)
    print(f"成功加载 {len(generals)} 名武将数据")
    return generals


def load_geography() -> GeographyData:
    raw = _load_json("Geography.json")
    if not raw:
        return GeographyData()
    return GeographyData.model_validate(raw)
