from enum import Enum
from typing import Annotated

from pydantic import BaseModel, Field

from maloen_commande.domain import WeekdayWeekend


class HaspPageId(Enum):
    WEEKDAY_HEATING_SCHEDULE = 2
    WEEKEND_HEATING_SCHEDULE = 3
    WEEKDAY_OFF_PEAK_ELEC = 4
    WEEKEND_OFF_PEAK_ELEC = 5
    ELECTRIC_VEHICLE = 6

    @property
    def weekday_weekend(self) -> WeekdayWeekend:
        match self:
            case HaspPageId.WEEKDAY_HEATING_SCHEDULE | HaspPageId.WEEKDAY_OFF_PEAK_ELEC:
                return WeekdayWeekend.WEEKDAY
            case HaspPageId.WEEKEND_HEATING_SCHEDULE | HaspPageId.WEEKEND_OFF_PEAK_ELEC:
                return WeekdayWeekend.WEEKEND
            case _:
                raise ValueError(f"Page {self} doesn't concern a weekend/weekday")


class HaspEventType(Enum):
    CHANGED = "changed"
    UP = "up"
    DOWN = "down"


class HaspEvent(BaseModel):
    type: Annotated[HaspEventType, Field(alias="event")]
    val: int
    text: str | None = None
