import json
from datetime import time
from typing import Any, Generator

import pytest

from maloen_commande.domain import (
    Cofybox,
    Cohort,
    CommandState,
    DayOfWeek,
    DeviceMode,
    DeviceTypology,
    HaspScreen,
    Heater,
    HeaterMode,
    HeaterModePeriod,
    HomeAutomationDeviceUse,
    MonitorState,
    User,
    transactional,
)
from maloen_commande.mqtt import (
    hasp_state,
    heating_schedule,
)


@pytest.fixture
def schedule_payload() -> bytes:
    return b"""{"monday": [{"from":"01:00:00","to":"05:00:00"}],"tuesday": [{"from":"01:00:00","to":"05:00:00"}],"wednesday": [{"from":"01:00:00","to":"05:00:00"}],"thursday": [{"from":"01:00:00","to":"05:00:00"}],"friday": [{"from":"01:00:00","to":"05:00:00"}],"saturday": [{"from":"00:00:00","to":"23:59:59.999999"}],"sunday": [{"from":"00:00:00","to":"23:59:59.999999"}]}"""


@pytest.mark.int
class TestGivenUserWithCofybox:
    @pytest.fixture
    def user(self) -> Generator[User]:
        with transactional() as session:
            user = session.query(User).where(User.id == "Test").one_or_none()
            if user is not None:
                session.delete(user)

            cohort = session.query(Cohort).where(Cohort.id == "Test").one_or_none()
            if cohort is not None:
                session.delete(cohort)

        cohort = Cohort(id="Test", name="Test", description="Test", forecast_id="Test")

        heater = Heater(
            id=999,
            specific_id=999,
            device_id=999,
            name="Heater",
            description="Heater",
            typology=DeviceTypology.PRISE_COMMANDE.value,
            mode=DeviceMode.MANUAL.value,
            monitor_state=MonitorState.OFF.value,
            command_state=CommandState.MANAGED_STAND_BY.value,
            ems_recommends_activation=False,
            last_activated_at=1,
            last_programmed_at=1,
            avg_eco_power=800,
            avg_comfort_power=1000,
            forced_eco_pct=25,
        )

        user = User(id="Test", cohort_id=cohort.id)
        user.managed_devices[heater.id] = heater
        user.home_automation_devices["cb999"] = Cofybox(
            id="cb999",
            specific_id="cb999",
            managed_device=heater,
            use=HomeAutomationDeviceUse.MEASURE_COMMUTE.value,
            hardware_id="cb999",
            brand="",
            assigned_to_user=True,
            mqtt_bridge_topic="cofybox/cb999",
        )

        with transactional() as session:
            session.add_all([cohort, user])

        yield user

    @pytest.mark.db
    def test_update_heating_schedule(self, user: User, schedule_payload: bytes):
        topic = "cofybox/cb999/schedules/heater/999"

        heating_schedule(None, topic, schedule_payload, 0, {})

        with transactional() as session:
            user = session.query(User).where(User.id == "Test").one()
            assert user.managed_device(999, Heater).schedule[0].day == DayOfWeek.MONDAY


class TestGivenUserWithHaspScreen:
    @pytest.fixture
    def user(self) -> Generator[User]:
        with transactional() as session:
            user = session.query(User).where(User.id == "Test").one_or_none()
            if user is not None:
                session.delete(user)

            cohort = session.query(Cohort).where(Cohort.id == "Test").one_or_none()
            if cohort is not None:
                session.delete(cohort)

        cohort = Cohort(id="Test", name="Test", description="Test", forecast_id="Test")

        heater = Heater(
            id=999,
            specific_id=999,
            device_id=999,
            name="Heater",
            description="Heater",
            typology=DeviceTypology.PRISE_COMMANDE.value,
            mode=DeviceMode.MANUAL.value,
            monitor_state=MonitorState.OFF.value,
            command_state=CommandState.MANAGED_STAND_BY.value,
            ems_recommends_activation=False,
            last_activated_at=1,
            last_programmed_at=1,
            avg_eco_power=800,
            avg_comfort_power=1000,
            forced_eco_pct=25,
        )

        user = User(id="Test", cohort_id=cohort.id)
        user.managed_devices[heater.id] = heater
        user.home_automation_devices["g999"] = HaspScreen(
            id="g999",
            specific_id="g999",
            device_id="g999",
            managed_device=heater,
            use=HomeAutomationDeviceUse.MEASURE_COMMUTE.value,
            hardware_id="g999",
            brand="",
            assigned_to_user=True,
            mqtt_monitor_topic="",
            mqtt_command_topic="",
            mqtt_lwt_topic="",
        )

        with transactional() as session:
            session.add_all([cohort, user])

        yield user

    def hasp_state_change(self, state_topic: str, value: Any, text: str):
        hasp_state(
            None,
            f"hasp/g999/state/{state_topic}",
            json.dumps({"event": "changed", "val": value, "text": text}),
            0,
            {},
        )

    def hasp_state_up(self, state_topic: str):
        hasp_state(
            None,
            f"hasp/g999/state/{state_topic}",
            json.dumps({"event": "up", "val": 1}),
            0,
            {},
        )

    @pytest.mark.db
    def test_update_weekday_heating_schedule(self, user: User):
        self.hasp_state_change("p2b5", 1, "1h")
        self.hasp_state_change("p2b6", 0, "00")
        self.hasp_state_change("p2b8", 5, "5h")
        self.hasp_state_change("p2b9", 0, "00")

        self.hasp_state_up("p2b3")

        with transactional() as session:
            user = session.query(User).where(User.id == "Test").one()
            heater = user.managed_device(999, Heater)
            assert (
                HeaterModePeriod(
                    day=DayOfWeek.MONDAY,
                    from_=time(0, 0),
                    to=time(1, 0),
                    mode=HeaterMode.ECO,
                )
                in heater.schedule
            )

            assert (
                HeaterModePeriod(
                    day=DayOfWeek.MONDAY,
                    from_=time(1, 0),
                    to=time(5, 0),
                    mode=HeaterMode.COMFORT,
                )
                in heater.schedule
            )
