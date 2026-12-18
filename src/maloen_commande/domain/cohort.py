from typing import Generator

from sqlalchemy.orm import (
    Mapped,
    Session,
    attribute_keyed_dict,
    mapped_column,
    relationship,
)

from maloen_commande.domain.base import Base, transactional
from maloen_commande.domain.device import Device
from maloen_commande.domain.device.heater import Heater, HeaterModePeriod
from maloen_commande.domain.electricity import ElectricityRatePeriod
from maloen_commande.domain.home_automation_device import HomeAutomationDevice


class Cohort(Base):
    __tablename__ = "cohorte_utilisateurs"

    id: Mapped[str] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(name="nom")
    description: Mapped[str]
    forecast_id: Mapped[str] = mapped_column(name="prevision_id")


class CohortRepository:
    def __init__(self, session: Session):
        self.session = session

    def find_by_id(self, id: str) -> Cohort | None:
        return self.session.query(Cohort).where(Cohort.id == id).one_or_none()

    def insert(self, cohort: Cohort):
        self.session.add(cohort)


def cohort_repository() -> Generator[CohortRepository]:
    with transactional() as session:
        yield CohortRepository(session)


class User(Base):
    __tablename__ = "utilisateur"

    id: Mapped[str] = mapped_column(primary_key=True)
    cohort_id: Mapped[str] = mapped_column(name="cohorte")
    electricity_tariff_schedule: Mapped[list[ElectricityRatePeriod]] = relationship(
        cascade="all, delete-orphan"
    )
    managed_devices: Mapped[dict[int, Device]] = relationship(
        collection_class=attribute_keyed_dict("id"), cascade="all, delete-orphan"
    )
    home_automation_devices: Mapped[dict[str, HomeAutomationDevice]] = relationship(
        collection_class=attribute_keyed_dict("id"), cascade="all, delete-orphan"
    )

    def update_electricity_tariff_schedule(self, schedule: list[ElectricityRatePeriod]):
        self.electricity_tariff_schedule.clear()
        self.electricity_tariff_schedule.extend(schedule)

    def managed_device[T: Device](self, device_id: int, t: type[T]) -> T:
        device = self.managed_devices[device_id]
        if isinstance(device, t):
            return device
        else:
            raise TypeError(
                f"Device {device_id} is of type {type(device)} but was expected to be of type {t}"
            )

    def managed_devices_of_type[T: Device](self, t: type[T]) -> list[T]:
        return [
            device for device in self.managed_devices.values() if isinstance(device, t)
        ]

    def home_automation_device[T: HomeAutomationDevice](
        self, device_id: str, t: type[T]
    ) -> T:
        device = self.home_automation_devices[device_id]
        if isinstance(device, t):
            return device
        else:
            raise TypeError(
                f"Device {device_id} is of type {type(device)} but was expected to be of type {t}"
            )

    def home_automation_devices_of_type[T: HomeAutomationDevice](self, t: type[T]) -> T:
        return [
            device
            for device in self.home_automation_devices.values()
            if isinstance(device, t)
        ]


class UserRepository:
    def __init__(self, session: Session):
        self.session = session

    def find_by_id(self, id: str) -> User | None:
        return self.session.query(User).where(User.id == id).one_or_none()

    def find_all_by_cohort(self, cohort_id: str) -> list[User]:
        return self.session.query(User).where(User.cohort_id == cohort_id).all()

    def find_by_cofybox(self, cofybox_id: str) -> User | None:
        return (
            self.session.query(User)
            .where(
                User.home_automation_devices.any(HomeAutomationDevice.id == cofybox_id)
            )
            .one_or_none()
        )

    def find_by_home_automation_device(self, device_id: str) -> User | None:
        return (
            self.session.query(User)
            .where(
                User.home_automation_devices.any(HomeAutomationDevice.id == device_id)
            )
            .one_or_none()
        )

    def insert(self, user: User):
        self.session.add(user)


def user_repository() -> Generator[UserRepository]:
    with transactional() as session:
        yield UserRepository(session)
