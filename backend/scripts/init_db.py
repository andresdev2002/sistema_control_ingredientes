"""Crea todas las tablas en una base de datos vacía a partir de los modelos.

La primera migración de Alembic (f53c76eb6bd4) asume que las tablas ya existían,
así que una base nueva se inicializa con este script y luego se marca con
`alembic stamp head`. Uso, desde backend/:

    python -m scripts.init_db
    alembic stamp head
"""

from app.database import Base, engine
from app.models import (  # noqa: F401  (registran las tablas en Base.metadata)
    formato_ingredientes,
    material_maestro,
    orden_produccion,
    recepcion,
    registro_consumo,
    saldo,
    usuario,
)


def main() -> None:
    Base.metadata.create_all(bind=engine)
    print("Tablas creadas.")


if __name__ == "__main__":
    main()
