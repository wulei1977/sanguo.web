"""游戏管理器 - 对应C#版本的GameManager.cs"""
from __future__ import annotations
from app.models.general import General
from app.models.city import City, Faction, FactionType, AILevel
from app.models.geography import GeographyData
from app.core.data_loader import load_cities, load_generals, load_geography
from app.core.resource_system import ResourceSystem


# 势力颜色映射
FACTION_COLORS = {
    1: "#CC0000",  # 魏 - 红
    2: "#228B22",  # 蜀 - 绿
    3: "#1E90FF",  # 吴 - 蓝
    4: "#DAA520",  # 袁绍 - 金
    5: "#8B008B",  # 董卓 - 紫
    6: "#FF8C00",  # 公孙瓒 - 橙
    7: "#808080",  # 马腾 - 灰
    8: "#006400",  # 南蛮 - 深绿
}


class GameManager:
    """游戏管理器单例"""
    _instance: GameManager | None = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return
        self._initialized = True
        self.current_turn: int = 1
        self.year: int = 184
        self.season: int = 1  # 1春 2夏 3秋 4冬
        self.is_game_running: bool = False
        self.player_faction_id: int = 1
        self.generals: dict[int, General] = {}
        self.cities: dict[int, City] = {}
        self.factions: dict[int, Faction] = {}
        self.geography: GeographyData = GeographyData()
        self.resource_system: ResourceSystem = ResourceSystem()
        self.game_logs: list[str] = []

    @classmethod
    def reset(cls):
        cls._instance = None

    def start_new_game(self, player_faction_id: int = 1):
        self.current_turn = 1
        self.year = 184
        self.season = 1
        self.player_faction_id = player_faction_id
        self.generals.clear()
        self.cities.clear()
        self.factions.clear()
        self.game_logs.clear()

        self._create_factions()
        self._load_cities()
        self._load_generals()
        self.geography = load_geography()
        self._initialize_resources()

        # 设置玩家势力
        if player_faction_id in self.factions:
            self.factions[player_faction_id].type = FactionType.Player
            self.factions[player_faction_id].ai_level = AILevel.NoAI

        self.is_game_running = True
        self.game_logs.append(f"游戏开始！你选择了【{self.factions[player_faction_id].name}】势力")

    def _create_factions(self):
        faction_data = [
            (1, "魏", "曹操", FactionType.AI, AILevel.Normal),
            (2, "蜀", "刘备", FactionType.AI, AILevel.Normal),
            (3, "吴", "孙权", FactionType.AI, AILevel.Normal),
            (4, "袁绍", "袁绍", FactionType.AI, AILevel.Normal),
            (5, "董卓", "董卓", FactionType.AI, AILevel.Hard),
            (6, "公孙瓒", "公孙瓒", FactionType.AI, AILevel.Easy),
            (7, "马腾", "马腾", FactionType.AI, AILevel.Normal),
            (8, "南蛮", "孟获", FactionType.AI, AILevel.Easy),
        ]
        for fid, name, leader, ftype, ai in faction_data:
            self.factions[fid] = Faction(
                id=fid, name=name, leader=leader,
                type=ftype, ai_level=ai,
                color=FACTION_COLORS.get(fid, "#888888"),
            )

    def _load_cities(self):
        cities = load_cities()
        for city in cities:
            self.cities[city.id] = city
            if city.faction_id in self.factions:
                fac = self.factions[city.faction_id]
                if city.id not in fac.city_ids:
                    fac.city_ids.append(city.id)

    def _load_generals(self):
        generals = load_generals()
        for gen in generals:
            self.generals[gen.id] = gen
            if gen.faction_id in self.factions:
                fac = self.factions[gen.faction_id]
                if gen.id not in fac.general_ids:
                    fac.general_ids.append(gen.id)

    def _initialize_resources(self):
        self.resource_system = ResourceSystem()
        for faction in self.factions.values():
            food = 10000
            gold = 5000
            pop = 10000
            troops = 0
            for cid in faction.city_ids:
                if cid in self.cities:
                    c = self.cities[cid]
                    food += c.food_storage
                    gold += c.gold_storage
                    pop += c.population
                    troops += c.troop_count
            self.resource_system.initialize_faction_resources(faction.id, food, gold, pop, troops)

    def end_turn(self):
        """结束回合"""
        logs: list[str] = []
        # 更新资源
        for faction in self.factions.values():
            faction_cities = [self.cities[cid] for cid in faction.city_ids if cid in self.cities]
            self.resource_system.calculate_turn_income(faction.id, faction_cities)

        # 重置武将内政状态
        for gen in self.generals.values():
            if gen.domestic_cooldown > 0:
                gen.domestic_cooldown -= 1
                if gen.domestic_cooldown <= 0:
                    gen.domestic_state = 0  # Idle

        # 递增回合
        self.current_turn += 1
        self.season += 1
        if self.season > 4:
            self.season = 1
            self.year += 1

        season_names = {1: "春", 2: "夏", 3: "秋", 4: "冬"}
        logs.append(f"第 {self.current_turn} 回合 - {self.year}年{season_names[self.season]}季")
        self.game_logs.extend(logs)
        return logs

    # ── 查询方法 ──
    def get_player_faction(self) -> Faction | None:
        return self.factions.get(self.player_faction_id)

    def get_faction_cities(self, faction_id: int) -> list[City]:
        fac = self.factions.get(faction_id)
        if not fac:
            return []
        return [self.cities[cid] for cid in fac.city_ids if cid in self.cities]

    def get_city_generals(self, city_id: int) -> list[General]:
        return [g for g in self.generals.values() if g.city_id == city_id]

    def get_faction_generals(self, faction_id: int) -> list[General]:
        return [g for g in self.generals.values() if g.faction_id == faction_id]

    def is_leader(self, general: General) -> bool:
        if general.faction_id not in self.factions:
            return False
        return self.factions[general.faction_id].leader == general.name

    def get_season_name(self) -> str:
        return {1: "春", 2: "夏", 3: "秋", 4: "冬"}.get(self.season, "")
