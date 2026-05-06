"""武将模型 - 对应C#版本的General.cs"""
from __future__ import annotations
from enum import IntEnum
from typing import Optional
from pydantic import BaseModel, Field


class SkillType(IntEnum):
    Attack = 0
    Defense = 1
    Support = 2
    Special = 3


class RelationshipType(IntEnum):
    Friend = 0
    Rival = 1
    Family = 2
    Enemy = 3


class UnitType(IntEnum):
    Infantry = 0   # 步兵
    Cavalry = 1    # 骑兵
    Archer = 2     # 弓兵
    Siege = 3      # 攻城器械
    Navy = 4       # 水军


class ArmyState(IntEnum):
    Idle = 0
    Marching = 1
    Attacking = 2
    Defending = 3
    Sieging = 4
    Retreating = 5


class EquipmentType(IntEnum):
    Weapon = 0
    Armor = 1
    Horse = 2
    Accessory = 3


class GeneralDomesticState(IntEnum):
    Idle = 0
    Developing = 1
    Educating = 2
    Transporting = 3
    Transferring = 4


class Skill(BaseModel):
    id: int = 0
    name: str = ""
    description: str = ""
    type: SkillType = SkillType.Attack
    effect_value: int = 0
    cooldown: int = 0
    range: int = 0


class Relationship(BaseModel):
    target_general_id: int = 0
    intimacy_level: int = 0
    type: RelationshipType = RelationshipType.Friend


class EquipmentItem(BaseModel):
    id: int = 0
    name: str = ""
    type: EquipmentType = EquipmentType.Weapon
    grade_name: str = "普通"
    force_bonus: int = 0
    intelligence_bonus: int = 0
    leadership_bonus: int = 0
    defense_bonus: int = 0
    description: str = ""

    def __str__(self) -> str:
        parts = []
        if self.force_bonus > 0:
            parts.append(f"武+{self.force_bonus}")
        if self.intelligence_bonus > 0:
            parts.append(f"智+{self.intelligence_bonus}")
        if self.leadership_bonus > 0:
            parts.append(f"统+{self.leadership_bonus}")
        if self.defense_bonus > 0:
            parts.append(f"防+{self.defense_bonus}")
        bonus = " ".join(parts) if parts else "无加成"
        return f"{self.name}【{self.grade_name}】{bonus}"


class EquipmentSlots(BaseModel):
    weapon: Optional[EquipmentItem] = None
    armor: Optional[EquipmentItem] = None
    horse: Optional[EquipmentItem] = None
    accessory: Optional[EquipmentItem] = None

    def get_all_equipped(self) -> list[EquipmentItem]:
        items = []
        for slot in [self.weapon, self.armor, self.horse, self.accessory]:
            if slot is not None:
                items.append(slot)
        return items

    def get_total_bonus(self) -> tuple[int, int, int, int]:
        f = i = l = d = 0
        for item in self.get_all_equipped():
            f += item.force_bonus
            i += item.intelligence_bonus
            l += item.leadership_bonus
            d += item.defense_bonus
        return f, i, l, d


class ArmyCommand(BaseModel):
    id: int = 0
    faction_id: int = 0
    commander_id: Optional[int] = None
    lieutenant_ids: list[int] = Field(default_factory=list)
    units: dict[str, int] = Field(default_factory=dict)  # UnitType name -> count
    morale: int = 100
    current_position_x: int = 0
    current_position_y: int = 0
    state: ArmyState = ArmyState.Idle
    target_position: str = ""

    @property
    def troop_count(self) -> int:
        return sum(self.units.values())


class General(BaseModel):
    id: int = 0
    name: str = ""
    nickname: str = ""
    force: int = 0        # 武力
    intelligence: int = 0  # 智力
    leadership: int = 0    # 统率
    politics: int = 0      # 政治
    charm: int = 0         # 魅力
    loyalty: int = 80
    age: int = 0
    gender: str = "男"
    faction_id: int = 0
    city_id: int = 0
    level: int = 1
    experience: int = 0
    avatar: str = ""
    skills: list[Skill] = Field(default_factory=list)
    traits: list[str] = Field(default_factory=list)
    relationships: list[Relationship] = Field(default_factory=list)
    command: Optional[ArmyCommand] = None
    domestic_state: GeneralDomesticState = GeneralDomesticState.Idle
    domestic_cooldown: int = 0
    equipment: EquipmentSlots = Field(default_factory=EquipmentSlots)

    def get_overall_rating(self) -> int:
        return (self.force + self.intelligence + self.leadership + self.politics + self.charm) // 5
