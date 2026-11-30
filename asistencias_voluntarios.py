from flask import current_app, g, jsonify, request
from cuentas import datos_json, entero
from seguridad import GESTORES


def crear(mysql):
    datos = datos_json()
    proyecto_id = entero(datos.get("proyectos_idproyecto"), 1)
    usuario_id = g.usuario_actual["idusuario"]
    cursor = mysql.connection.cursor()
    try:
        cursor.execute("SELECT idproyecto FROM proyectos WHERE idproyecto=%s", (proyecto_id,))
        if cursor.fetchone() is None:
            return jsonify(error="El proyecto no existe"), 404
        cursor.execute("SELECT idusuario FROM usuario WHERE idusuario=%s", (usuario_id,))
        if cursor.fetchone() is None:
            return jsonify(error="El usuario no existe"), 404

        from datetime import datetime
        from zoneinfo import ZoneInfo
        fecha = datetime.now(ZoneInfo("America/Argentina/Buenos_Aires"))
        cursor.execute(
            """INSERT INTO sesiones_asistencia_voluntarios
               (fecha, proyectos_idproyecto, usuario_idusuario)
               VALUES (%s,%s,%s)""",
            (fecha, proyecto_id, usuario_id),
        )
        mysql.connection.commit()
        return jsonify(resultado="Sesión de voluntarios creada correctamente",
                       idsesion_voluntarios=cursor.lastrowid), 201
    except Exception:
        mysql.connection.rollback()
        current_app.logger.exception("No se pudo crear la sesión de voluntarios")
        return jsonify(error="No se pudo crear la sesión de voluntarios. Reintentá."), 500
    finally:
        cursor.close()


def guardar(mysql):
    cursor = None
    try:
        datos = datos_json()
        sesion_id = entero(datos.get("sesiones_idsesion_voluntarios"), 1)
        lista = datos.get("asistencias")
        if not isinstance(lista, list) or not 1 <= len(lista) <= 10000:
            raise ValueError("Enviá entre 1 y 10000 asistencias.")

        marcas = {}
        for item in lista:
            if not isinstance(item, dict):
                raise ValueError("Cada asistencia debe ser un objeto.")
            usuario_id = entero(item.get("usuario_idusuario"), 1)
            presente = item.get("presente")
            if type(presente) not in (int, bool) or presente not in (0, 1):
                raise ValueError("El estado de asistencia debe ser 0 o 1.")
            if usuario_id in marcas:
                raise ValueError("Hay voluntarios repetidos.")
            marcas[usuario_id] = int(presente)

        cursor = mysql.connection.cursor()
        cursor.execute(
            """SELECT idsesion_voluntarios,proyectos_idproyecto,usuario_idusuario,fecha
               FROM sesiones_asistencia_voluntarios
               WHERE idsesion_voluntarios=%s FOR UPDATE""",
            (sesion_id,),
        )
        sesion = cursor.fetchone()
        if sesion is None:
            mysql.connection.rollback()
            return jsonify(error="La sesión no existe"), 404
        if g.rol_actual not in GESTORES and sesion[2] != g.usuario_actual["idusuario"]:
            mysql.connection.rollback()
            return jsonify(codigo="sin_permisos", error="No podés modificar la asistencia de otro usuario."), 403

        cursor.execute(
            """SELECT usuario_id,presente
               FROM asistencia_voluntario
               WHERE sesiones_idsesion_voluntarios=%s""",
            (sesion_id,),
        )
        anteriores = cursor.fetchall()
        if anteriores:
            mysql.connection.rollback()
            if dict(anteriores) == marcas and len(anteriores) == len(marcas):
                return jsonify(resultado="Asistencia ya guardada correctamente",
                               idsesion_voluntarios=sesion_id,
                               cantidad_registrada=len(marcas)), 200
            return jsonify(codigo="asistencia_guardada",
                           error="Esta asistencia ya fue guardada. Solicitá su corrección a un referente."), 409 if g.rol_actual in GESTORES else 403

        cursor.execute("SELECT idusuario,perfil,activo FROM usuario WHERE activo=1")
        permitidos = {fila[0]: fila[1] for fila in cursor.fetchall()
                      if str(fila[1]).strip().lower() == "voluntario"}
        if not set(marcas).issubset(permitidos):
            raise ValueError("Hay usuarios que no son voluntarios activos.")

        cursor.execute("""
            SELECT u.idusuario
            FROM usuario u
            INNER JOIN usuario_proyecto up ON up.usuario_idusuario=u.idusuario
            WHERE up.proyectos_idproyecto=%s
              AND u.activo=1
              AND LOWER(TRIM(u.perfil))='voluntario'
        """, (sesion[1],))
        permitidos = {fila[0] for fila in cursor.fetchall()}
        if not set(marcas).issubset(permitidos):
            raise ValueError("Hay voluntarios que no pertenecen al proyecto.")

        for usuario_id, presente in marcas.items():
            cursor.execute(
                """INSERT INTO asistencia_voluntario
                   (sesiones_idsesion_voluntarios,usuario_id,fecha,presente)
                   VALUES (%s,%s,%s,%s)""",
                (sesion_id, usuario_id, sesion[3], presente),
            )
        mysql.connection.commit()
        return jsonify(resultado="Asistencia guardada correctamente",
                       idsesion_voluntarios=sesion_id,
                       cantidad_registrada=len(marcas)), 201
    except ValueError as error:
        mysql.connection.rollback()
        return jsonify(error=str(error)), 400
    except Exception:
        mysql.connection.rollback()
        current_app.logger.exception("No se pudo guardar asistencia de voluntarios")
        return jsonify(error="No se pudo guardar la asistencia. Reintentá con los mismos datos."), 503
    finally:
        if cursor is not None:
            cursor.close()


def historial(mysql, proyecto_id):
    cursor = mysql.connection.cursor()
    try:
        cursor.execute(
            """SELECT av.usuario_id,av.presente,s.fecha,s.idsesion_voluntarios
               FROM asistencia_voluntario av
               INNER JOIN sesiones_asistencia_voluntarios s
                 ON s.idsesion_voluntarios=av.sesiones_idsesion_voluntarios
               WHERE s.proyectos_idproyecto=%s
               ORDER BY s.fecha DESC""",
            (proyecto_id,),
        )
        filas = cursor.fetchall()
        return jsonify([
            {
                "usuarioId": fila[0],
                "presente": fila[1],
                "fecha": fila[2].isoformat() if fila[2] else None,
                "sesionId": fila[3],
            }
            for fila in filas
        ]), 200
    except Exception:
        current_app.logger.exception("No se pudo consultar el historial de voluntarios")
        return jsonify(error="No se pudo consultar el historial de asistencia."), 500
    finally:
        cursor.close()


def sesiones(mysql, proyecto_id):
    cursor = mysql.connection.cursor()
    try:
        cursor.execute(
            """SELECT s.idsesion_voluntarios,s.fecha,s.proyectos_idproyecto,
                      s.usuario_idusuario,u.nombre
               FROM sesiones_asistencia_voluntarios s
               LEFT JOIN usuario u ON u.idusuario=s.usuario_idusuario
               WHERE s.proyectos_idproyecto=%s
               ORDER BY s.fecha DESC,s.idsesion_voluntarios DESC""",
            (proyecto_id,),
        )
        return jsonify([{
            "idsesion": fila[0],
            "fecha": fila[1].isoformat() if fila[1] else None,
            "proyectos_idproyecto": fila[2],
            "usuario_idusuario": fila[3],
            "usuario": fila[4],
        } for fila in cursor.fetchall()]), 200
    except Exception:
        current_app.logger.exception("No se pudieron consultar sesiones de voluntarios")
        return jsonify(error="No se pudieron consultar las sesiones."), 500
    finally:
        cursor.close()


def detalle(mysql, sesion_id):
    cursor = mysql.connection.cursor()
    try:
        cursor.execute(
            """SELECT av.id,av.sesiones_idsesion_voluntarios,
                      av.usuario_id,u.nombre,u.apellido,av.presente
               FROM asistencia_voluntario av
               INNER JOIN usuario u ON u.idusuario=av.usuario_id
               WHERE av.sesiones_idsesion_voluntarios=%s
               ORDER BY u.apellido,u.nombre""",
            (sesion_id,),
        )
        return jsonify([{
            "id": fila[0], "sesiones_idsesion": fila[1], "dni": fila[2],
            "nombre": " ".join(part for part in (fila[4], fila[3]) if part),
            "presente": fila[5],
        } for fila in cursor.fetchall()]), 200
    except Exception:
        current_app.logger.exception("No se pudo consultar asistencia de voluntarios")
        return jsonify(error="No se pudo consultar la asistencia."), 500
    finally:
        cursor.close()


def actualizar(mysql, asistencia_id):
    datos = datos_json()
    presente = datos.get("presente")
    if presente not in (0, 1, False, True):
        return jsonify(error="El estado debe ser Presente o Ausente."), 400
    if g.rol_actual not in GESTORES:
        return jsonify(codigo="sin_permisos", error="Solo un referente puede corregir asistencias guardadas."), 403
    cursor = mysql.connection.cursor()
    try:
        cursor.execute("UPDATE asistencia_voluntario SET presente=%s WHERE id=%s", (int(presente), asistencia_id))
        if cursor.rowcount == 0:
            cursor.execute("SELECT id FROM asistencia_voluntario WHERE id=%s", (asistencia_id,))
            if cursor.fetchone() is None:
                return jsonify(error="Asistencia no encontrada."), 404
        mysql.connection.commit()
        return jsonify(resultado="Asistencia actualizada correctamente."), 200
    except Exception:
        mysql.connection.rollback()
        current_app.logger.exception("No se pudo actualizar asistencia de voluntario")
        return jsonify(error="No se pudo actualizar la asistencia."), 500
    finally:
        cursor.close()


def eliminar_sesion(mysql, sesion_id):
    if g.rol_actual not in GESTORES:
        return jsonify(codigo="sin_permisos", error="Solo un referente puede eliminar sesiones guardadas."), 403
    cursor = mysql.connection.cursor()
    try:
        cursor.execute(
            "SELECT fecha FROM sesiones_asistencia_voluntarios WHERE idsesion_voluntarios=%s",
            (sesion_id,),
        )
        sesion = cursor.fetchone()
        if sesion is None:
            return jsonify(error="Sesión no encontrada."), 404
        cursor.execute("DELETE FROM asistencia_voluntario WHERE sesiones_idsesion_voluntarios=%s", (sesion_id,))
        cursor.execute("DELETE FROM sesiones_asistencia_voluntarios WHERE idsesion_voluntarios=%s", (sesion_id,))
        if cursor.rowcount == 0:
            mysql.connection.rollback()
            return jsonify(error="Sesión no encontrada."), 404
        mysql.connection.commit()
        return jsonify(resultado="Sesión eliminada correctamente."), 200
    except Exception:
        mysql.connection.rollback()
        current_app.logger.exception("No se pudo eliminar sesión de voluntarios")
        return jsonify(error="No se pudo eliminar la sesión."), 500
    finally:
        cursor.close()
