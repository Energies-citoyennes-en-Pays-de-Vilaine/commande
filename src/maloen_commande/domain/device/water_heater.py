from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from maloen_commande.domain.device import Device


class ElectricWaterHeater(Device):
    __tablename__ = "equipement_pilote_ballon_ecs"
    __mapper_args__ = {
        "polymorphic_identity": 131,
    }
    id: Mapped[int] = mapped_column(
        ForeignKey("equipement_pilote_ou_mesure.id"),
        name="equipement_pilote_ou_mesure_id",
    )
    device_id: Mapped[int] = mapped_column(name="id", primary_key=True)
    tank_volume: Mapped[int] = mapped_column(name="volume_ballon")
    heating_power: Mapped[int] = mapped_column(name="puissance_chauffe")
    electric_power_measure_id: Mapped[int] = mapped_column(
        name="mesures_puissance_elec_id"
    )
