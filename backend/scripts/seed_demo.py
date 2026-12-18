"""Carga datos de demostración en una base vacía, usando los mismos services que la API
(así se aplican las reglas de negocio: redondeo a 0.02, saldos, firmas).

Todos los nombres, documentos, materiales y lotes son ficticios. Uso, desde backend/:

    python -m scripts.seed_demo

Usuarios creados (contraseña para todos: la variable DEMO_PASSWORD, o "demo1234"):
    1001  Laura Méndez   LIDER
    2001  Carlos Ruiz    OPERARIO
    2002  Jorge Pérez    OPERARIO
    3001  Diana Torres   CALIDAD
"""

import os
from datetime import date, timedelta
from decimal import Decimal

from app.database import SessionLocal
from app.models.enums import EstadoOrden, TurnoTipo
from app.models.usuario import RolUsuario, Usuario
from app.schemas.material_maestro import MaterialMaestroCreate
from app.schemas.orden_produccion import OrdenProduccionCreate, OrdenProduccionUpdate
from app.schemas.recepcion import RecepcionCreate
from app.schemas.registro_consumo import ConsumoCreate
from app.schemas.usuario import UsuarioCreate
from app.services.formato_ingredientes_service import crear_formato, firmar_calidad, firmar_lider
from app.services.material_maestro_service import crear_material
from app.services.orden_produccion_service import actualizar_orden, crear_orden
from app.services.recepcion_service import crear_recepcion
from app.services.registro_consumo_service import crear_consumo
from app.services.usuario_service import crear_usuario

PASSWORD = os.getenv("DEMO_PASSWORD", "demo1234")

MATERIALES = [
    ("DEMO-1001", "Hidrolizado de proteína avícola"),
    ("DEMO-1002", "Grasa de pollo estabilizada"),
    ("DEMO-1003", "Levadura de cerveza inactiva"),
    ("DEMO-1004", "Antioxidante natural"),
    ("DEMO-1005", "Sal refinada"),
]


def _usuario(db, nombre, documento, rol, lider_id=None) -> Usuario:
    return crear_usuario(
        db, UsuarioCreate(nombre=nombre, documento=documento, rol=rol, password=PASSWORD, lider_id=lider_id)
    )


def _recepcion(db, lider, codigo_sap, lote, dias_vencimiento, cantidad, codigo_barras):
    return crear_recepcion(
        db,
        RecepcionCreate(
            codigo_sap=codigo_sap,
            lote_sap=f"L-{lote}",
            lote_proveedor=f"PRV-{lote}",
            fecha_vencimiento=date.today() + timedelta(days=dias_vencimiento),
            cantidad_recibida=Decimal(cantidad),
            codigo_barras=codigo_barras,
        ),
        lider.id,
    )


def _consumo(db, orden, codigo_barras, peso, turno, usuario):
    return crear_consumo(
        db,
        ConsumoCreate(
            orden_produccion_id=orden.id, codigo_barras=codigo_barras, peso_capturado=Decimal(peso), turno=turno
        ),
        usuario.id,
    )


def main() -> None:
    db = SessionLocal()
    try:
        if db.query(Usuario).filter(Usuario.documento == "1001").first():
            print("Los datos de demostración ya existen; no se cargó nada.")
            return

        lider = _usuario(db, "Laura Méndez", "1001", RolUsuario.LIDER)
        carlos = _usuario(db, "Carlos Ruiz", "2001", RolUsuario.OPERARIO, lider.id)
        jorge = _usuario(db, "Jorge Pérez", "2002", RolUsuario.OPERARIO, lider.id)
        calidad = _usuario(db, "Diana Torres", "3001", RolUsuario.CALIDAD)

        for codigo, descripcion in MATERIALES:
            crear_material(db, MaterialMaestroCreate(codigo_sap=codigo, descripcion=descripcion))

        _recepcion(db, lider, "DEMO-1001", "2401", 120, "25.00", "CB-DEMO-0001")
        _recepcion(db, lider, "DEMO-1002", "2402", 12, "20.00", "CB-DEMO-0002")
        _recepcion(db, lider, "DEMO-1003", "2403", 200, "15.00", "CB-DEMO-0003")
        _recepcion(db, lider, "DEMO-1004", "2404", -3, "5.00", "CB-DEMO-0004")
        _recepcion(db, lider, "DEMO-1005", "2405", 365, "30.00", "CB-DEMO-0005")
        _recepcion(db, lider, "DEMO-1001", "2406", 150, "25.00", "CB-DEMO-0006")

        # Orden 1: cerrada, formato firmado por líder y calidad
        op1 = crear_orden(db, OrdenProduccionCreate(codigo_orden="OP-DEMO-001", turno_apertura=TurnoTipo.UNO), lider.id)
        _consumo(db, op1, "CB-DEMO-0001", "8.43", TurnoTipo.UNO, carlos)
        _consumo(db, op1, "CB-DEMO-0003", "4.07", TurnoTipo.UNO, carlos)
        _consumo(db, op1, "CB-DEMO-0005", "1.21", TurnoTipo.UNO, carlos)
        actualizar_orden(db, op1.id, OrdenProduccionUpdate(estado=EstadoOrden.CERRADA))
        f1 = crear_formato(db, op1.id, lider.id)
        firmar_lider(db, f1.id, lider.id)
        firmar_calidad(db, f1.id, calidad.id)

        # Orden 2: cerrada, formato esperando la firma de calidad
        op2 = crear_orden(db, OrdenProduccionCreate(codigo_orden="OP-DEMO-002", turno_apertura=TurnoTipo.DOS), lider.id)
        _consumo(db, op2, "CB-DEMO-0001", "12.58", TurnoTipo.DOS, jorge)
        _consumo(db, op2, "CB-DEMO-0002", "6.36", TurnoTipo.DOS, jorge)
        actualizar_orden(db, op2.id, OrdenProduccionUpdate(estado=EstadoOrden.CERRADA))
        f2 = crear_formato(db, op2.id, lider.id)
        firmar_lider(db, f2.id, lider.id)

        # Orden 3: abierta, en curso
        op3 = crear_orden(
            db,
            OrdenProduccionCreate(
                codigo_orden="OP-DEMO-003", codigo_producto_terminado="PT-DEMO-50", turno_apertura=TurnoTipo.TRES
            ),
            lider.id,
        )
        _consumo(db, op3, "CB-DEMO-0002", "9.92", TurnoTipo.TRES, carlos)
        _consumo(db, op3, "CB-DEMO-0006", "3.15", TurnoTipo.TRES, jorge)

        print("Datos de demostración cargados. Contraseña de todos los usuarios demo:", PASSWORD)
    finally:
        db.close()


if __name__ == "__main__":
    main()
