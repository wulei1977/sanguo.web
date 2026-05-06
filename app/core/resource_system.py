"""资源系统 - 对应C#版本的ResourceSystem.cs"""
from __future__ import annotations
from enum import IntEnum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.models.city import City


class ResourceType(IntEnum):
    Food = 0
    Gold = 1
    Population = 2
    Troops = 3


class ResourceSystem:
    def __init__(self):
        self._faction_resources: dict[int, dict[ResourceType, int]] = {}

    def initialize_faction_resources(self, faction_id: int, food: int, gold: int, population: int, troops: int):
        self._faction_resources[faction_id] = {
            ResourceType.Food: food,
            ResourceType.Gold: gold,
            ResourceType.Population: population,
            ResourceType.Troops: troops,
        }

    def get_resource(self, faction_id: int, res_type: ResourceType) -> int:
        if faction_id in self._faction_resources:
            return self._faction_resources[faction_id].get(res_type, 0)
        return 0

    def set_resource(self, faction_id: int, res_type: ResourceType, value: int):
        if faction_id not in self._faction_resources:
            self._faction_resources[faction_id] = {}
        self._faction_resources[faction_id][res_type] = max(0, value)

    def modify_resource(self, faction_id: int, res_type: ResourceType, amount: int):
        if faction_id not in self._faction_resources:
            self._faction_resources[faction_id] = {}
        current = self._faction_resources[faction_id].get(res_type, 0)
        self._faction_resources[faction_id][res_type] = max(0, current + amount)

    def has_enough(self, faction_id: int, required: dict[ResourceType, int]) -> bool:
        for res_type, amount in required.items():
            if self.get_resource(faction_id, res_type) < amount:
                return False
        return True

    def consume(self, faction_id: int, cost: dict[ResourceType, int]) -> bool:
        if self.has_enough(faction_id, cost):
            for res_type, amount in cost.items():
                self.modify_resource(faction_id, res_type, -amount)
            return True
        return False

    def calculate_turn_income(self, faction_id: int, faction_cities: list[City]):
        food_income = 0
        gold_income = 0
        pop_growth = 0
        for city in faction_cities:
            food_income += city.food_production
            gold_income += city.gold_production
            pop_growth += int(city.population * 0.01)

        self.modify_resource(faction_id, ResourceType.Food, food_income)
        self.modify_resource(faction_id, ResourceType.Gold, gold_income)
        self.modify_resource(faction_id, ResourceType.Population, pop_growth)

        troop_count = self.get_resource(faction_id, ResourceType.Troops)
        maintenance = troop_count // 100
        self.modify_resource(faction_id, ResourceType.Food, -maintenance)
        self.modify_resource(faction_id, ResourceType.Gold, -(maintenance // 2))

        if self.get_resource(faction_id, ResourceType.Food) <= 0:
            desertion = troop_count // 20
            self.modify_resource(faction_id, ResourceType.Troops, -desertion)

    def get_all_resources(self, faction_id: int) -> dict[str, int]:
        return {
            "food": self.get_resource(faction_id, ResourceType.Food),
            "gold": self.get_resource(faction_id, ResourceType.Gold),
            "population": self.get_resource(faction_id, ResourceType.Population),
            "troops": self.get_resource(faction_id, ResourceType.Troops),
        }
