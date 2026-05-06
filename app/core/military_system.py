"""军备系统 - 对应C#版本的MilitarySystem.cs"""
from __future__ import annotations
import random
from dataclasses import dataclass, field
from app.core.resource_system import ResourceType
from app.models.general import (
    General, GeneralDomesticState, ArmyCommand, UnitType,
    ArmyState, EquipmentItem, EquipmentType,
)


@dataclass
class MilitaryResult:
    success: bool = False
    message: str = ""
    discovered_general: General | None = None
    recruited_general: General | None = None
    forged_weapon: dict | None = None
    conscripted_troops: int = 0
    defense_gain: int = 0
    wall_level_gain: int = 0
    experience_gain: int = 0


class MilitarySystem:
    def __init__(self):
        self.discovered_generals: dict[int, list[General]] = {}
        self._unaffiliated_pool: list[General] = []
        self._next_weapon_id = 1

    def initialize(self, gm):
        self.discovered_generals.clear()
        self._unaffiliated_pool.clear()
        self._generate_pool(gm)

    def _generate_pool(self, gm):
        max_id = max(gm.generals.keys()) if gm.generals else 0
        start_id = max(max_id + 1, 1000)
        surnames = ["张","王","李","赵","刘","陈","杨","黄","周","吴",
                    "徐","孙","马","朱","胡","郭","何","高","林","罗"]
        given = ["勇","威","刚","毅","文","武","忠","义","信","仁",
                 "德","才","智","礼","廉","平","安","康","宁","远"]
        nicks = ["子龙","文远","公明","子义","伯约","仲达","元直","孝先",
                 "德润","季常","子敬","公瑾","伯言","子明","文和","奉孝"]
        for i in range(80):
            name = random.choice(surnames) + random.choice(given)
            gen = General(
                id=start_id + i, name=name,
                nickname=random.choice(nicks),
                force=random.randint(30, 94),
                intelligence=random.randint(30, 94),
                leadership=random.randint(30, 94),
                politics=random.randint(30, 89),
                charm=random.randint(30, 89),
                age=random.randint(18, 49),
                gender="男" if random.random() < 0.9 else "女",
                faction_id=0, city_id=0, loyalty=0,
            )
            self._unaffiliated_pool.append(gen)

    def execute_scout(self, gm, faction_id: int, city_id: int, general_id: int) -> MilitaryResult:
        """探索武将"""
        city = gm.cities.get(city_id)
        general = gm.generals.get(general_id)
        if not city:
            return MilitaryResult(message="城池不存在")
        if not general:
            return MilitaryResult(message="武将不存在")
        if city.faction_id != faction_id:
            return MilitaryResult(message="该城池不属于你的势力")
        if general.faction_id != faction_id:
            return MilitaryResult(message="该武将不属于你的势力")
        if general.city_id != city_id:
            return MilitaryResult(message="该武将不在此城池中")
        if general.domestic_state != GeneralDomesticState.Idle:
            return MilitaryResult(message="该武将正在执行其他任务")

        cost = 50
        if gm.resource_system.get_resource(faction_id, ResourceType.Gold) < cost:
            return MilitaryResult(message=f"金钱不足（需要 {cost} 金）")
        gm.resource_system.modify_resource(faction_id, ResourceType.Gold, -cost)

        success_rate = min(0.90, 0.40 + general.charm / 200.0 + general.intelligence / 200.0)
        general.domestic_state = GeneralDomesticState.Developing
        general.domestic_cooldown = 1
        general.experience += 5

        if random.random() < success_rate and self._unaffiliated_pool:
            idx = random.randint(0, len(self._unaffiliated_pool) - 1)
            discovered = self._unaffiliated_pool.pop(idx)
            discovered.city_id = city_id
            if city_id not in self.discovered_generals:
                self.discovered_generals[city_id] = []
            self.discovered_generals[city_id].append(discovered)
            return MilitaryResult(
                success=True, discovered_general=discovered,
                message=f"{general.name} 在 {city.name} 附近发现了在野武将【{discovered.name}】"
                        f"（武{discovered.force} 智{discovered.intelligence} 统{discovered.leadership}）",
            )
        return MilitaryResult(success=True, message=f"{general.name} 在 {city.name} 附近搜寻，未发现可用人才")

    def execute_recruit(self, gm, faction_id: int, city_id: int,
                        recruiter_id: int, target_id: int) -> MilitaryResult:
        """招揽武将"""
        city = gm.cities.get(city_id)
        recruiter = gm.generals.get(recruiter_id)
        if not city or not recruiter:
            return MilitaryResult(message="城池或武将不存在")
        if city.faction_id != faction_id or recruiter.faction_id != faction_id:
            return MilitaryResult(message="不属于你的势力")
        if recruiter.city_id != city_id:
            return MilitaryResult(message="该武将不在此城池中")
        if recruiter.domestic_state != GeneralDomesticState.Idle:
            return MilitaryResult(message="该武将正在执行其他任务")
        discovered_list = self.discovered_generals.get(city_id, [])
        target = next((g for g in discovered_list if g.id == target_id), None)
        if not target:
            return MilitaryResult(message="目标武将不在已发现列表中")

        cost = 200
        if gm.resource_system.get_resource(faction_id, ResourceType.Gold) < cost:
            return MilitaryResult(message=f"金钱不足（需要 {cost} 金）")
        gm.resource_system.modify_resource(faction_id, ResourceType.Gold, -cost)
        recruiter.domestic_state = GeneralDomesticState.Developing
        recruiter.domestic_cooldown = 1
        recruiter.experience += 8

        success_rate = min(0.95, 0.50 + recruiter.charm / 150.0)
        if random.random() < success_rate:
            discovered_list.remove(target)
            target.faction_id = faction_id
            target.city_id = city_id
            target.loyalty = 60 + random.randint(0, 19)
            gm.generals[target.id] = target
            fac = gm.factions.get(faction_id)
            if fac and target.id not in fac.general_ids:
                fac.general_ids.append(target.id)
            return MilitaryResult(success=True, recruited_general=target,
                                  message=f"招揽成功！【{target.name}】加入了你的势力")
        if random.random() < 0.3:
            discovered_list.remove(target)
            return MilitaryResult(success=True, message=f"招揽失败，【{target.name}】已离开此地")
        return MilitaryResult(success=True, message=f"招揽失败，【{target.name}】暂时拒绝了邀请")

    def execute_conscript(self, gm, faction_id: int, city_id: int,
                          general_id: int, amount: int, target_general_id: int = 0) -> MilitaryResult:
        """征兵"""
        city = gm.cities.get(city_id)
        general = gm.generals.get(general_id)
        if not city or not general:
            return MilitaryResult(message="城池或武将不存在")
        if city.faction_id != faction_id or general.faction_id != faction_id:
            return MilitaryResult(message="不属于你的势力")
        if general.city_id != city_id:
            return MilitaryResult(message="该武将不在此城池中")
        if general.domestic_state != GeneralDomesticState.Idle:
            return MilitaryResult(message="该武将正在执行其他任务")
        if amount <= 0:
            return MilitaryResult(message="征兵数量必须大于 0")

        available_pop = max(0, city.population - 500)
        if available_pop <= 0:
            return MilitaryResult(message="城池人口不足")

        gold_per = 5
        available_gold = gm.resource_system.get_resource(faction_id, ResourceType.Gold)
        actual = min(amount, available_gold // gold_per, available_pop)
        if actual <= 0:
            return MilitaryResult(message="资源不足")

        bonus = int(actual * general.leadership * 0.002)
        remaining = min(available_pop - actual, (available_gold - actual * gold_per) // gold_per)
        bonus = max(0, min(bonus, remaining))
        actual += bonus

        total_cost = actual * gold_per
        gm.resource_system.modify_resource(faction_id, ResourceType.Gold, -total_cost)
        city.population -= actual

        target_gen = gm.generals.get(target_general_id) if target_general_id > 0 else None
        if target_gen and target_gen.faction_id == faction_id and target_gen.city_id == city_id:
            if target_gen.command is None:
                target_gen.command = ArmyCommand(
                    id=target_gen.id * 100, faction_id=faction_id,
                    commander_id=target_gen.id, morale=80,
                    current_position_x=city.x, current_position_y=city.y,
                )
            inf_key = str(UnitType.Infantry.value)
            target_gen.command.units[inf_key] = target_gen.command.units.get(inf_key, 0) + actual
            desc = f"分配给 {target_gen.name}"
        else:
            city.troop_count += actual
            desc = f"补充城池驻军（当前：{city.troop_count}）"

        gm.resource_system.modify_resource(faction_id, ResourceType.Troops, actual)
        general.domestic_state = GeneralDomesticState.Developing
        general.domestic_cooldown = 1
        general.experience += 8

        return MilitaryResult(
            success=True, conscripted_troops=actual,
            message=f"{general.name} 在 {city.name} 征兵 {actual} 人，消耗金钱 {total_cost}，{desc}",
        )

    def execute_fortify(self, gm, faction_id: int, city_id: int, general_id: int) -> MilitaryResult:
        """修城"""
        city = gm.cities.get(city_id)
        general = gm.generals.get(general_id)
        if not city or not general:
            return MilitaryResult(message="城池或武将不存在")
        if city.faction_id != faction_id or general.faction_id != faction_id:
            return MilitaryResult(message="不属于你的势力")
        if general.city_id != city_id:
            return MilitaryResult(message="该武将不在此城池中")
        if general.domestic_state != GeneralDomesticState.Idle:
            return MilitaryResult(message="该武将正在执行其他任务")

        gold_cost, food_cost = 150, 500
        if gm.resource_system.get_resource(faction_id, ResourceType.Gold) < gold_cost:
            return MilitaryResult(message=f"金钱不足（需要 {gold_cost} 金）")
        if city.food_storage < food_cost:
            return MilitaryResult(message=f"粮草不足（需要 {food_cost}）")

        gm.resource_system.modify_resource(faction_id, ResourceType.Gold, -gold_cost)
        city.food_storage -= food_cost

        defense_gain = 10 + general.politics // 10 + random.randint(1, 5)
        city.defense += defense_gain
        wall_gain = 0
        if city.defense >= city.wall_level * 50 and city.wall_level < 10:
            city.wall_level += 1
            wall_gain = 1

        general.domestic_state = GeneralDomesticState.Developing
        general.domestic_cooldown = 1
        general.experience += 8

        msg = f"{general.name} 在 {city.name} 修缮城防：防御 +{defense_gain}"
        if wall_gain:
            msg += f"，城墙升级至 Lv.{city.wall_level}"
        return MilitaryResult(success=True, defense_gain=defense_gain, wall_level_gain=wall_gain, message=msg)

    def execute_train(self, gm, faction_id: int, city_id: int, general_id: int) -> MilitaryResult:
        """训练"""
        city = gm.cities.get(city_id)
        general = gm.generals.get(general_id)
        if not city or not general:
            return MilitaryResult(message="城池或武将不存在")
        if city.faction_id != faction_id or general.faction_id != faction_id:
            return MilitaryResult(message="不属于你的势力")
        if general.city_id != city_id:
            return MilitaryResult(message="该武将不在此城池中")
        if general.domestic_state != GeneralDomesticState.Idle:
            return MilitaryResult(message="该武将正在执行其他任务")
        if city.troop_count <= 0:
            return MilitaryResult(message="城池没有驻军")

        gold_cost, food_cost = 100, 300
        if gm.resource_system.get_resource(faction_id, ResourceType.Gold) < gold_cost:
            return MilitaryResult(message=f"金钱不足（需要 {gold_cost} 金）")
        if city.food_storage < food_cost:
            return MilitaryResult(message=f"粮草不足（需要 {food_cost}）")

        gm.resource_system.modify_resource(faction_id, ResourceType.Gold, -gold_cost)
        city.food_storage -= food_cost

        defense_gain = 3 + general.force // 15 + random.randint(0, 2)
        city.defense += defense_gain
        exp_gain = 15 + general.leadership // 10
        general.experience += exp_gain
        general.domestic_state = GeneralDomesticState.Developing
        general.domestic_cooldown = 1

        return MilitaryResult(
            success=True, defense_gain=defense_gain, experience_gain=exp_gain,
            message=f"{general.name} 在 {city.name} 训练驻军：城防 +{defense_gain}，经验 +{exp_gain}",
        )

    def process_turn_end(self):
        if len(self._unaffiliated_pool) < 20:
            # Would need gm reference; simplified
            pass
