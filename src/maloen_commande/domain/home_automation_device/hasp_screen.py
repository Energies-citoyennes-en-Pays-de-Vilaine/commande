from datetime import time
from enum import Enum
from itertools import groupby
from operator import attrgetter
from typing import Iterator

from sqlalchemy import Enum as SqlEnum
from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, attribute_keyed_dict, mapped_column, relationship

from maloen_commande.domain.base import Base, DayOfWeek, WeekdayWeekend, enum_values
from maloen_commande.domain.electricity import ElectricityRate, ElectricityRatePeriod
from maloen_commande.domain.home_automation_device import HomeAutomationDevice


class HaspScreen(HomeAutomationDevice):
    __tablename__ = "equipement_domotique_m5stackcore2_openhasp_v0"
    __mapper_args__ = {"polymorphic_identity": 711}

    id: Mapped[str] = mapped_column(
        ForeignKey("equipement_domotique.id"), primary_key=True
    )
    device_id: Mapped[int] = mapped_column(name="equipement_domotique_id")
    mqtt_monitor_topic: Mapped[str] = mapped_column(name="topic_mqtt_controle_json")
    mqtt_command_topic: Mapped[str] = mapped_column(name="topic_mqtt_commande_text")
    mqtt_lwt_topic: Mapped[str] = mapped_column(name="topic_mqtt_lwt")
    off_peak_hours: Mapped[dict[tuple[WeekdayWeekend, int], HaspOffPeakHours]] = (
        relationship(
            collection_class=attribute_keyed_dict("key"), cascade="all, delete-orphan"
        )
    )

    def off_peak_hours_or_default(
        self, weekday_weekend: WeekdayWeekend, index: int
    ) -> HaspOffPeakHours:
        if (weekday_weekend, index) not in self.off_peak_hours:
            self.off_peak_hours[(weekday_weekend, index)] = HaspOffPeakHours(
                weekday_weekend=weekday_weekend, index=index
            )
        return self.off_peak_hours[(weekday_weekend, index)]

    def electricity_tariff_schedule(self) -> list[ElectricityRatePeriod]:
        return [
            period.with_day(day)
            for weekday_weekend, periods in groupby(
                sorted(self.off_peak_hours.values(), key=attrgetter("weekday_weekend")),
                key=attrgetter("weekday_weekend"),
            )
            for period in HaspScreen.fill_day_schedule(periods)
            for day in weekday_weekend.days()
        ]

    @staticmethod
    def fill_day_schedule(
        periods: Iterator[HaspOffPeakHours],
    ) -> list[ElectricityRatePeriod]:
        sorted_periods = sorted(
            filter(HaspOffPeakHours.is_valid, periods),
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
                    ElectricityRatePeriod(
                        from_=current_time, to=period.from_, rate=ElectricityRate.PEAK
                    )
                )

            result.append(
                ElectricityRatePeriod(
                    from_=period.from_, to=period.to, rate=ElectricityRate.OFF_PEAK
                )
            )
            current_time = period.to

        if current_time < time(23, 59, 59):
            result.append(
                ElectricityRatePeriod(
                    from_=current_time, to=time(23, 59, 59), rate=ElectricityRate.PEAK
                )
            )

        return result


class HaspOffPeakHours(Base):
    __tablename__ = "equipement_domotique_m5stackcore2_openhasp_v0_heures_creuses"

    id: Mapped[str] = mapped_column(
        ForeignKey("equipement_domotique_m5stackcore2_openhasp_v0.id"),
        primary_key=True,
        name="equipement_domotique_id",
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

    def to_period(self, day: DayOfWeek) -> ElectricityRatePeriod:
        return ElectricityRatePeriod(
            day=day,
            from_=time(self.start_hour, self.start_minute),
            to=time(self.end_hour, self.end_minute),
            rate=ElectricityRate.OFF_PEAK,
        )
