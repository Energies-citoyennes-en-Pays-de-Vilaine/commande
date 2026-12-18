import logging
import re
from datetime import time

from fastapi_mqtt.config import MQTTConfig
from fastapi_mqtt.fastmqtt import FastMQTT
from pydantic import TypeAdapter, ValidationError

from maloen_commande.api.cohort_schedules import SchedulePeriod
from maloen_commande.domain import (
    DayOfWeek,
    ElectricityRate,
    ElectricityRatePeriod,
    HaspScreen,
    Heater,
    HeaterMode,
    UserRepository,
    transactional,
)
from maloen_commande.domain.device.heater import HeaterModePeriod
from maloen_commande.hasp import HaspEvent, HaspPageId
from maloen_commande.settings import settings

fast_mqtt = FastMQTT(
    config=MQTTConfig(
        host=settings.mqtt_host,
        port=settings.mqtt_port,
        username=settings.mqtt_username,
        password=settings.mqtt_password,
    )
)


logger = logging.getLogger(__name__)


@fast_mqtt.subscribe("cofybox/+/schedules/electricity-tariff")
def electricity_tariff(
    _client,
    topic: str,
    payload: bytes,
    _qos,
    _properties,
):
    logger.debug("%s: %s", topic, payload)
    cofybox_id = topic.split("/")[1]

    with transactional() as session:
        user_repository = UserRepository(session)

        user = user_repository.find_by_cofybox(cofybox_id)

        if not user:
            logger.warning("Unknown Cofybox %s", cofybox_id)
            return

        try:
            periods_by_day = TypeAdapter(
                dict[DayOfWeek, list[SchedulePeriod]]
            ).validate_json(payload)
        except ValidationError:
            logger.exception("Couldn't parse payload as a schedule.")
            return

        user.update_electricity_tariff_schedule(
            [
                period
                for day, periods in periods_by_day.items()
                for period in fill_electricity_day_schedule(day, periods)
            ]
        )


@fast_mqtt.subscribe("cofybox/+/schedules/heating/+")
def heating_schedule(
    _client,
    topic: str,
    payload: bytes,
    _qos,
    _properties,
):
    logger.debug("%s: %s", topic, payload)
    _, cofybox_id, _, _, heater_id_str = topic.split("/")
    heater_id = int(heater_id_str)

    with transactional() as session:
        user_repository = UserRepository(session)

        user = user_repository.find_by_cofybox(cofybox_id)

        if not user:
            logger.warning("Unknown Cofybox %s", cofybox_id)
            return

        try:
            periods_by_day = TypeAdapter(
                dict[DayOfWeek, list[SchedulePeriod]]
            ).validate_json(payload)
        except ValidationError:
            logger.exception("Couldn't parse payload as a schedule.")
            return

        user.managed_device(heater_id, Heater).update_schedule(
            [
                period
                for day, periods in periods_by_day.items()
                for period in fill_heater_day_schedule(day, periods)
            ],
        )


@fast_mqtt.subscribe("cofybox/+/hasp/+/state/+")
@fast_mqtt.subscribe("hasp/+/state/+")
def hasp_state(
    _client,
    topic: str,
    payload: bytes,
    _qos,
    _properties,
):
    (*_, device_id, _, state_topic) = topic.split("/")

    logger.info("screen state: '%s'", state_topic)

    if m := re.fullmatch(r"p(?P<page>\d)b(?P<button>\d)", state_topic):
        handle_hasp_page_button(
            device_id,
            HaspPageId(int(m.group("page"))),
            int(m.group("button")),
            HaspEvent.model_validate_json(payload),
        )


def handle_hasp_page_button(
    device_id: str, page_id: HaspPageId, button_id: int, event: HaspEvent
):
    with transactional() as session:
        user_repository = UserRepository(session)

        user = user_repository.find_by_home_automation_device(device_id)
        if user is None:
            logger.warning("Unknown home automation device: %s", device_id)
            return

        hasp_screen = user.home_automation_device(device_id, HaspScreen)

        index = 1 if button_id < 20 else 2
        match page_id:
            case HaspPageId.WEEKDAY_OFF_PEAK_ELEC | HaspPageId.WEEKEND_OFF_PEAK_ELEC:
                hours = hasp_screen.off_peak_hours_or_default(
                    page_id.weekday_weekend, index
                )
            case (
                HaspPageId.WEEKDAY_HEATING_SCHEDULE
                | HaspPageId.WEEKEND_HEATING_SCHEDULE
            ):
                hours = user.managed_devices_of_type(Heater)[
                    0
                ].comfort_hours_or_default(page_id.weekday_weekend, index)
            case _:
                # ignore other pages
                return

        match button_id % 10:
            case 5:
                hours.start_hour = event.val
            case 6:
                hours.start_minute = event.val * 15
            case 8:
                hours.end_hour = event.val
            case 9:
                hours.end_minute = event.val * 15
            case 3:
                if page_id in [
                    HaspPageId.WEEKDAY_OFF_PEAK_ELEC,
                    HaspPageId.WEEKEND_OFF_PEAK_ELEC,
                ]:
                    user.update_electricity_tariff_schedule(
                        hasp_screen.electricity_tariff_schedule()
                    )
                else:
                    user.managed_devices_of_type(Heater)[
                        0
                    ].update_schedule_from_comfort_hours()


def fill_electricity_day_schedule(
    day: DayOfWeek,
    off_peak_periods: list[SchedulePeriod],
) -> list[ElectricityRatePeriod]:
    off_peak_periods.sort()

    result = []
    current_time = time(0, 0)
    for off_peak_period in off_peak_periods:
        if off_peak_period.from_ > current_time:
            result.append(
                ElectricityRatePeriod(
                    from_=current_time,
                    to=off_peak_period.from_,
                    day=day,
                    rate=ElectricityRate.PEAK,
                )
            )

        result.append(
            ElectricityRatePeriod(
                from_=off_peak_period.from_,
                to=off_peak_period.to,
                day=day,
                rate=ElectricityRate.OFF_PEAK,
            )
        )
        current_time = off_peak_period.to

    if current_time < time(23, 59, 59):
        result.append(
            ElectricityRatePeriod(
                from_=current_time,
                to=time(23, 59, 59),
                day=day,
                rate=ElectricityRate.PEAK,
            )
        )

    return result


def fill_heater_day_schedule(
    day: DayOfWeek,
    comfort_periods: list[SchedulePeriod],
) -> list[HeaterModePeriod]:
    comfort_periods.sort()

    result = []
    current_time = time(0, 0)
    for period in comfort_periods:
        if period.from_ > current_time:
            result.append(
                HeaterModePeriod(
                    from_=current_time,
                    to=period.from_,
                    day=day,
                    mode=HeaterMode.ECO,
                )
            )

        result.append(
            HeaterModePeriod(
                from_=period.from_,
                to=period.to,
                day=day,
                mode=HeaterMode.COMFORT,
            )
        )
        current_time = period.to

    if current_time < time(23, 59, 59):
        result.append(
            HeaterModePeriod(
                from_=current_time,
                to=time(23, 59, 59),
                day=day,
                mode=HeaterMode.ECO,
            )
        )

    return result
