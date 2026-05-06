"""地理模型 - 对应C#版本的Geography.cs"""
from pydantic import BaseModel, Field, AliasChoices


class GeoPoint(BaseModel):
    x: int = Field(default=0, validation_alias=AliasChoices('x', 'X'))
    y: int = Field(default=0, validation_alias=AliasChoices('y', 'Y'))


class Mountain(BaseModel):
    name: str = Field(default="", validation_alias=AliasChoices('name', 'Name'))
    points: list[GeoPoint] = Field(default_factory=list)


class River(BaseModel):
    name: str = Field(default="", validation_alias=AliasChoices('name', 'Name'))
    points: list[GeoPoint] = Field(default_factory=list)
    width: int = 1


class Lake(BaseModel):
    name: str = Field(default="", validation_alias=AliasChoices('name', 'Name'))
    points: list[GeoPoint] = Field(default_factory=list)


class Sea(BaseModel):
    name: str = Field(default="", validation_alias=AliasChoices('name', 'Name'))
    points: list[GeoPoint] = Field(default_factory=list)


class Road(BaseModel):
    name: str = Field(default="", validation_alias=AliasChoices('name', 'Name'))
    points: list[GeoPoint] = Field(default_factory=list)


class GeographyData(BaseModel):
    mountains: list[Mountain] = Field(
        default_factory=list,
        validation_alias=AliasChoices('mountains', 'Mountains')
    )
    rivers: list[River] = Field(
        default_factory=list,
        validation_alias=AliasChoices('rivers', 'Rivers')
    )
    lakes: list[Lake] = Field(
        default_factory=list,
        validation_alias=AliasChoices('lakes', 'Lakes')
    )
    seas: list[Sea] = Field(
        default_factory=list,
        validation_alias=AliasChoices('seas', 'Seas')
    )
    roads: list[Road] = Field(
        default_factory=list,
        validation_alias=AliasChoices('roads', 'Roads')
    )
