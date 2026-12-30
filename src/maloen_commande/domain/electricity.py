from datetime import time
from enum import Enum
from typing import Any, Self

from sqlalchemy import Enum as SqlEnum
from sqlalchemy import ForeignKey
from sqlalchemy.orm import (
    Mapped,
    mapped_column,
)

from maloen_commande.domain.base import Base, DayOfWeek, enum_values


class ElectricityRate(Enum):
    PEAK = "peak"
    OFF_PEAK = "off_peak"


class ElectricityRatePeriod(Base):
    __tablename__ = "utilisateur_plage_tarifaire_electricite"

    user_id: Mapped[str] = mapped_column(
        ForeignKey("utilisateur.id"), name="utilisateur_id", primary_key=True
    )
    day: Mapped[DayOfWeek] = mapped_column(
        SqlEnum(DayOfWeek, values_callable=enum_values),
        name="jour",
        primary_key=True,
    )
    from_: Mapped[time] = mapped_column(name="debut", primary_key=True)
    to: Mapped[time] = mapped_column(name="fin")
    rate: Mapped[ElectricityRate] = mapped_column(
        SqlEnum(ElectricityRate, values_callable=enum_values), name="prix"
    )

    def __eq__(self, other: Any) -> bool:
        if not isinstance(other, ElectricityRatePeriod):
            return NotImplemented
        return (self.day, self.from_, self.to, self.rate) == (
            other.day,
            other.from_,
            other.to,
            other.rate,
        )

    def __str__(self) -> str:
        return f"{self.__class__.__name__}(day={self.day.value}, from={self.from_}, to={self.to}, rate={self.rate.value})"

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}(day={self.day}, from_={self.from_}, to={self.to}, rate={self.rate})"

    def with_day(self, day: DayOfWeek) -> Self:
        return self.__class__(day=day, from_=self.from_, to=self.to, rate=self.rate)
