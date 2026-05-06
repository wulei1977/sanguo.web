"""城池与势力模型 - 对应C#版本的City.cs"""
from __future__ import annotations
from enum import IntEnum
from typing import Optional
from pydantic import BaseModel, Field


class CityType(IntEnum):
    Capital = 0
    Major = 1
    Medium = 2
    Small = 3
    Fort = 4
    Port = 5


class BuildingType(IntEnum):
    Farmland = 0
    Market = 1
    Barracks = 2
    Academy = 3
    Blacksmith = 4
    Stable = 5
    ArcherRange = 6
    Treasury = 7
    Watchtower = 8


class FactionType(IntEnum):
    Player = 0
    AI = 1
    Neutral = 2


class AILevel(IntEnum):
    NoAI = 0
    Easy = 1
    Normal = 2
    Hard = 3


class DiplomacyAction(IntEnum):
    Alliance = 0
    War = 1
    Peace = 2
    Tribute = 3
    Marriage = 4
    Trade = 5


class AllianceStatus(IntEnum):
    Active = 0
    Requested = 1
    Broken = 2


class WarStatus(IntEnum):
    Active = 0
    Ceasefire = 1
    Ended = 2


class Building(BaseModel):
    id: int = 0
    name: str = ""
    type: BuildingType = BuildingType.Farmland
    level: int = 1
    effects: dict[str, int] = Field(default_factory=dict)
    upgrade_cost: dict[str, int] = Field(default_factory=dict)


class City(BaseModel):
    id: int = 0
    name: str = ""
    faction_id: int = 0
    x: int = 0
    y: int = 0
    population: int = 0
    defense: int = 0
    wall_level: int = 1
    food_storage: int = 0
    gold_storage: int = 0
    troop_count: int = 0
    buildings: list[Building] = Field(default_factory=list)
    type: CityType = CityType.Medium
    food_production: int = 0
    gold_production: int = 0
    recruiting_speed: int = 0
    is_sieged: bool = False
    is_capital: bool = False

    def calculate_defense_power(self) -> int:
        return self.defense * 100 + self.troop_count * 5


class Alliance(BaseModel):
    id: int = 0
    faction1_id: int = 0
    faction2_id: int = 0
    duration: int = 0
    trust_level: int = 0
    status: AllianceStatus = AllianceStatus.Active


class War(BaseModel):
    id: int = 0
    attacker_id: int = 0
    defender_id: int = 0
    duration: int = 0
    war_score: int = 0
    status: WarStatus = WarStatus.Active


class Faction(BaseModel):
    id: int = 0
    name: str = ""
    leader: str = ""
    city_ids: list[int] = Field(default_factory=list)
    general_ids: list[int] = Field(default_factory=list)
    total_food: int = 0
    total_gold: int = 0
    total_population: int = 0
    total_troops: int = 0
    alliances: dict[int, Alliance] = Field(default_factory=dict)
    wars: dict[int, War] = Field(default_factory=dict)
    type: FactionType = FactionType.AI
    ai_level: AILevel = AILevel.NoAI
    color: str = "#888888"  # 势力颜色，用于前端显示

    def calculate_power(self) -> int:
        return len(self.city_ids) * 1000 + len(self.general_ids) * 500
