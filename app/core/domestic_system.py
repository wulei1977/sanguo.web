"""内政系统 - 对应C#版本的DomesticSystem.cs"""
from __future__ import annotations
import random
from dataclasses import dataclass, field
from app.core.resource_system import ResourceType
from app.models.general import GeneralDomesticState


@dataclass
class DomesticResult:
    success: bool = False
    message: str = ""
    food_production_gain: int = 0
    gold_production_gain: int = 0
    population_gain: int = 0
    experience_gain: int = 0
    transported_amount: int = 0
    transport_loss: int = 0


def execute_develop(gm, faction_id: int, city_id: int, general_id: int) -> DomesticResult:
    """开发：提升城池经济"""
    result = DomesticResult()
    city = gm.cities.get(city_id)
    general = gm.generals.get(general_id)
    if not city:
        return DomesticResult(message="城池不存在")
    if not general:
        return DomesticResult(message="武将不存在")
    if city.faction_id != faction_id:
        return DomesticResult(message="该城池不属于你的势力")
    if general.faction_id != faction_id:
        return DomesticResult(message="该武将不属于你的势力")
    if general.city_id != city_id:
        return DomesticResult(message="该武将不在此城池中")
    if general.domestic_state != GeneralDomesticState.Idle:
        return DomesticResult(message="该武将正在执行其他任务")

    cost = 100
    if gm.resource_system.get_resource(faction_id, ResourceType.Gold) < cost:
        return DomesticResult(message=f"金钱不足（需要 {cost} 金）")
    gm.resource_system.modify_resource(faction_id, ResourceType.Gold, -cost)

    politics_bonus = general.politics // 10
    food_boost = 5 + politics_bonus + random.randint(0, 3)
    gold_boost = 3 + politics_bonus + random.randint(0, 2)
    city.food_production += food_boost
    city.gold_production += gold_boost

    exp_gain = 10 + general.politics // 20
    general.experience += exp_gain
    general.domestic_state = GeneralDomesticState.Developing
    general.domestic_cooldown = 1

    result.success = True
    result.message = f"{general.name} 在 {city.name} 开发内政：粮食产出 +{food_boost}，金钱产出 +{gold_boost}"
    result.food_production_gain = food_boost
    result.gold_production_gain = gold_boost
    result.experience_gain = exp_gain
    return result


def execute_educate(gm, faction_id: int, city_id: int, general_id: int) -> DomesticResult:
    """教育：提升人口增长"""
    city = gm.cities.get(city_id)
    general = gm.generals.get(general_id)
    if not city:
        return DomesticResult(message="城池不存在")
    if not general:
        return DomesticResult(message="武将不存在")
    if city.faction_id != faction_id:
        return DomesticResult(message="该城池不属于你的势力")
    if general.faction_id != faction_id:
        return DomesticResult(message="该武将不属于你的势力")
    if general.city_id != city_id:
        return DomesticResult(message="该武将不在此城池中")
    if general.domestic_state != GeneralDomesticState.Idle:
        return DomesticResult(message="该武将正在执行其他任务")

    cost = 80
    if gm.resource_system.get_resource(faction_id, ResourceType.Gold) < cost:
        return DomesticResult(message=f"金钱不足（需要 {cost} 金）")
    gm.resource_system.modify_resource(faction_id, ResourceType.Gold, -cost)

    int_bonus = general.intelligence // 10
    pop_boost = max(50, int(city.population * (0.02 + int_bonus * 0.005)))
    city.population += pop_boost

    exp_gain = 20 + general.intelligence // 10
    general.experience += exp_gain
    general.domestic_state = GeneralDomesticState.Educating
    general.domestic_cooldown = 1

    return DomesticResult(
        success=True,
        message=f"{general.name} 在 {city.name} 推行教育：人口 +{pop_boost}，经验 +{exp_gain}",
        population_gain=pop_boost,
        experience_gain=exp_gain,
    )


def execute_transport(gm, faction_id: int, source_city_id: int, target_city_id: int,
                      general_id: int, resource_type: str, amount: int) -> DomesticResult:
    """运输：在己方城池间转运资源"""
    source = gm.cities.get(source_city_id)
    target = gm.cities.get(target_city_id)
    general = gm.generals.get(general_id)
    if not source:
        return DomesticResult(message="出发城池不存在")
    if not target:
        return DomesticResult(message="目标城池不存在")
    if not general:
        return DomesticResult(message="武将不存在")
    if source.faction_id != faction_id:
        return DomesticResult(message="出发城池不属于你的势力")
    if target.faction_id != faction_id:
        return DomesticResult(message="目标城池不属于你的势力")
    if general.faction_id != faction_id:
        return DomesticResult(message="该武将不属于你的势力")
    if general.city_id != source_city_id:
        return DomesticResult(message="该武将不在出发城池中")
    if source_city_id == target_city_id:
        return DomesticResult(message="出发城池和目标城池不能相同")
    if general.domestic_state != GeneralDomesticState.Idle:
        return DomesticResult(message="该武将正在执行其他任务")
    if amount <= 0:
        return DomesticResult(message="运输数量必须大于 0")

    if resource_type == "food":
        available = source.food_storage
    elif resource_type == "gold":
        available = source.gold_storage
    else:
        return DomesticResult(message="只能运输粮草或金钱")

    if available < amount:
        return DomesticResult(message=f"资源不足（可用：{available}，需要：{amount}）")

    if resource_type == "food":
        source.food_storage -= amount
    else:
        source.gold_storage -= amount

    loss_rate = max(0.01, 0.10 - general.leadership * 0.001)
    loss = int(amount * loss_rate)
    actual = amount - loss

    if resource_type == "food":
        target.food_storage += actual
    else:
        target.gold_storage += actual

    exp_gain = 5 + general.leadership // 20
    general.experience += exp_gain
    general.domestic_state = GeneralDomesticState.Transporting
    general.domestic_cooldown = 1

    res_name = "粮草" if resource_type == "food" else "金钱"
    return DomesticResult(
        success=True,
        message=f"{general.name} 从 {source.name} 运输 {res_name} {amount} 至 {target.name}，损耗 {loss}，实际到达 {actual}",
        transported_amount=actual,
        transport_loss=loss,
    )


def execute_transfer(gm, faction_id: int, source_city_id: int, target_city_id: int,
                     general_id: int) -> DomesticResult:
    """调动：将武将从一座城池调往另一座"""
    source = gm.cities.get(source_city_id)
    target = gm.cities.get(target_city_id)
    general = gm.generals.get(general_id)
    if not source:
        return DomesticResult(message="出发城池不存在")
    if not target:
        return DomesticResult(message="目标城池不存在")
    if not general:
        return DomesticResult(message="武将不存在")
    if source.faction_id != faction_id:
        return DomesticResult(message="出发城池不属于你的势力")
    if target.faction_id != faction_id:
        return DomesticResult(message="目标城池不属于你的势力")
    if general.faction_id != faction_id:
        return DomesticResult(message="该武将不属于你的势力")
    if general.city_id != source_city_id:
        return DomesticResult(message="该武将不在出发城池中")
    if source_city_id == target_city_id:
        return DomesticResult(message="出发城池和目标城池不能相同")
    if general.domestic_state != GeneralDomesticState.Idle:
        return DomesticResult(message="该武将正在执行其他任务")

    general.city_id = target_city_id
    general.experience += 3
    general.domestic_state = GeneralDomesticState.Transferring
    general.domestic_cooldown = 1

    return DomesticResult(
        success=True,
        message=f"{general.name} 从 {source.name} 调动至 {target.name}",
    )
