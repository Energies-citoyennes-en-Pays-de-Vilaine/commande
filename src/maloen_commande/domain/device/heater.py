from datetime import time
from enum import Enum
from itertools import groupby
from operator import attrgetter
from typing import Any, Iterator, Self

from sqlalchemy import Enum as SqlEnum
from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, attribute_keyed_dict, mapped_column, relationship

from maloen_commande.domain.base import Base, DayOfWeek, WeekdayWeekend, enum_values
from maloen_commande.domain.device import Device


class HeaterMode(Enum):
    ECO = "eco"
    COMFORT = "comfort"


class Heater(Device):
    __tablename__ = "equipement_pilote_chauffage_non_asservi"
    __mapper_args__ = {
        "polymorphic_identity": 151,
    }
    id: Mapped[int] = mapped_column(
        ForeignKey("equipement_pilote_ou_mesure.id"), primary_key=True
    )
    device_id: Mapped[int] = mapped_column(name="equipement_pilote_ou_mesure_id")
    avg_eco_power: Mapped[int] = mapped_column(name="puissance_moyenne_eco", default=1)
    avg_comfort_power: Mapped[int] = mapped_column(
        name="puissance_moyenne_confort", default=1
    )
    forced_eco_pct: Mapped[int] = mapped_column(name="pourcentage_eco_force", default=1)
    mesures_id: Mapped[int] = mapped_column(name="mesures_puissance_elec_id", default=1)
    comfort_hours: Mapped[dict[tuple[WeekdayWeekend, int], HeaterComfortHours]] = (
        relationship(
            collection_class=attribute_keyed_dict("key"), cascade="all, delete-orphan"
        )
    )
    schedule: Mapped[list[HeaterModePeriod]] = relationship(
        cascade="all, delete-orphan"
    )

    def comfort_hours_or_default(
        self, weekday_weekend: WeekdayWeekend, index: int
    ) -> HeaterComfortHours:
        if (weekday_weekend, index) not in self.comfort_hours:
            self.comfort_hours[(weekday_weekend, index)] = HeaterComfortHours(
                weekday_weekend=weekday_weekend, index=index
            )
        return self.comfort_hours[(weekday_weekend, index)]

    def update_schedule(self, schedule: list[HeaterModePeriod]):
        self.schedule.clear()
        self.schedule.extend(schedule)

    def update_schedule_from_comfort_hours(self):
        self.update_schedule(
            [
                period.with_day(day)
                for weekday_weekend, periods in groupby(
                    sorted(
                        self.comfort_hours.values(), key=attrgetter("weekday_weekend")
                    ),
                    key=attrgetter("weekday_weekend"),
                )
                for period in Heater.fill_day_schedule(periods)
                for day in weekday_weekend.days()
            ]
        )

    @staticmethod
    def fill_day_schedule(
        periods: Iterator[HeaterComfortHours],
    ) -> list[HeaterModePeriod]:
        sorted_periods = sorted(
            filter(HeaterComfortHours.is_valid, periods),
            key=lambda period: (
                period.start_hour,
                period.start_minute,
                period.end_hour,
                period.end_minute,
            ),
        )

        result = []
        current_time = time(0, 0)
        for period in sorted_periods:
            if period.from_ > current_time:
                result.append(
                    HeaterModePeriod(
                        from_=current_time, to=period.from_, mode=HeaterMode.ECO
                    )
                )

            result.append(
                HeaterModePeriod(
                    from_=period.from_, to=period.to, mode=HeaterMode.COMFORT
                )
            )
            current_time = period.to

        if current_time < time(23, 59, 59):
            result.append(
                HeaterModePeriod(
                    from_=current_time, to=time(23, 59, 59), mode=HeaterMode.ECO
                )
            )

        return result


class HeaterModePeriod(Base):
    __tablename__ = "equipement_pilote_planning_chauffage"
    device_id: Mapped[int] = mapped_column(
        ForeignKey("equipement_pilote_ou_mesure.id"),
        name="equipement_pilote_ou_mesure_id",
        primary_key=True,
    )
    day: Mapped[DayOfWeek] = mapped_column(
        SqlEnum(DayOfWeek, values_callable=enum_values),
        name="jour",
        primary_key=True,
    )
    from_: Mapped[time] = mapped_column(name="debut", primary_key=True)
    to: Mapped[time] = mapped_column(name="fin")
    mode: Mapped[HeaterMode] = mapped_column(
        SqlEnum(HeaterMode, values_callable=enum_values)
    )

    def with_day(self, day: DayOfWeek) -> Self:
        return self.__class__(day=day, from_=self.from_, to=self.to, mode=self.mode)

    def __eq__(self, other: Any) -> bool:
        if not isinstance(other, HeaterModePeriod):
            return NotImplemented
        return (self.day, self.from_, self.to, self.mode) == (
            other.day,
            other.from_,
            other.to,
            other.mode,
        )

    def __str__(self) -> str:
        return f"{self.__class__.__name__}(day={self.day.value}, from={self.from_}, to={self.to}, mode={self.mode.value})"

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}(day={self.day}, from_={self.from_}, to={self.to}, mode={self.mode})"


class HeaterComfortHours(Base):
    __tablename__ = "equipement_pilote_chauffage_non_asservi_heures_confort"

    id: Mapped[str] = mapped_column(
        ForeignKey("equipement_pilote_chauffage_non_asservi.id"),
        primary_key=True,
        name="equipement_pilote_ou_mesure_id",
    )
    weekday_weekend: Mapped[WeekdayWeekend] = mapped_column(
        SqlEnum(WeekdayWeekend, values_callable=enum_values),
        name="semaine_weekend",
        primary_key=True,
    )
    index: Mapped[int] = mapped_column(name="periode", primary_key=True)
    start_hour: Mapped[int] = mapped_column(name="heure_debut", default=0)
    start_minute: Mapped[int] = mapped_column(name="minute_debut", default=0)
    end_hour: Mapped[int] = mapped_column(name="heure_fin", default=0)
    end_minute: Mapped[int] = mapped_column(name="minute_fin", default=0)

    @property
    def key(self):
        return (self.weekday_weekend, self.index)

    @property
    def from_(self):
        return time(self.start_hour, self.start_minute)

    @property
    def to(self):
        return time(self.end_hour, self.end_minute)

    def is_valid(self) -> bool:
        return (self.start_hour, self.start_minute) < (self.end_hour, self.end_minute)

    def to_period(self, day: DayOfWeek) -> HeaterModePeriod:
        return HeaterModePeriod(
            day=day,
            from_=time(self.start_hour, self.start_minute),
            to=time(self.end_hour, self.end_minute),
            mode=HeaterMode.COMFORT,
        )
