"""Audit helpers for successful, authenticated data mutations."""
from flask import current_app, g


def registrar(mysql, usuario_id, accion, modulo, descripcion):
    """Persist one audit event without allowing audit failures to break a mutation.

    When called inside the existing idempotent transaction, a savepoint keeps a
    failed audit insert from undoing the operation itself.
    """
    cursor = None
    transaccion_idempotente = bool(getattr(g, "operacion_idempotente", False))
    try:
        cursor = mysql.connection.cursor()
        if transaccion_idempotente:
            cursor.execute("SAVEPOINT auditoria_movimiento")
        cursor.execute(
            """INSERT INTO registro_movimientos
                (usuario_idusuario, accion, modulo, descripcion, fecha)
                VALUES (%s, %s, %s, %s, UTC_TIMESTAMP())""",
            (int(usuario_id), accion, modulo, descripcion),
        )
        if transaccion_idempotente:
            cursor.execute("RELEASE SAVEPOINT auditoria_movimiento")
        else:
            mysql.connection.commit()
    except Exception:
        if transaccion_idempotente:
            try:
                cursor.execute("ROLLBACK TO SAVEPOINT auditoria_movimiento")
                cursor.execute("RELEASE SAVEPOINT auditoria_movimiento")
            except Exception:
                pass
        else:
            try:
                mysql.connection.rollback()
            except Exception:
                pass
        current_app.logger.exception("No se pudo guardar un movimiento de auditoría")
    finally:
        if cursor is not None:
            cursor.close()


def consultar(mysql):
    """Return movement rows with their current actor display name."""
    cursor = mysql.connection.cursor()
    try:
        cursor.execute("""SELECT m.idmovimiento, m.usuario_idusuario,
                COALESCE(NULLIF(TRIM(CONCAT_WS(' ', u.nombre, u.apellido)), ''),
                         CONCAT('Usuario #', m.usuario_idusuario)),
                m.accion, m.modulo, m.descripcion, m.fecha
            FROM registro_movimientos AS m
            LEFT JOIN usuario AS u ON u.idusuario = m.usuario_idusuario
            ORDER BY m.fecha DESC, m.idmovimiento DESC""")
        movimientos = []
        for fila in cursor.fetchall():
            valor_fecha = fila[6]
            try:
                fecha = valor_fecha.isoformat(sep=" ")
            except (AttributeError, TypeError):
                fecha = valor_fecha.isoformat() if hasattr(valor_fecha, "isoformat") else str(valor_fecha)
            movimientos.append({
                "idmovimiento": fila[0],
                "usuario_idusuario": fila[1],
                "usuario": fila[2],
                "accion": fila[3],
                "modulo": fila[4],
                "descripcion": fila[5],
                "fecha": fecha,
            })
        return movimientos
    finally:
        cursor.close()
