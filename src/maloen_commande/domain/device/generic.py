from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from maloen_commande.domain.device import Device


class GenericManagedDevice(Device):
    __tablename__ = "equipement_pilote_machine_generique"
    __mapper_args__ = {
        "polymorphic_identity": 1,
    }
    id: Mapped[int] = mapped_column(
        ForeignKey("equipement_pilote_ou_mesure.id"),
        name="equipement_pilote_ou_mesure_id",
    )
    device_id: Mapped[int] = mapped_column(name="id", primary_key=True)
