-- Ejecutar una sola vez sobre la base de datos de la aplicación.

CREATE TABLE IF NOT EXISTS sesiones_asistencia_voluntarios (
    idsesion_voluntarios INT NOT NULL AUTO_INCREMENT,
    fecha DATETIME NOT NULL,
    proyectos_idproyecto INT NOT NULL,
    usuario_idusuario INT NOT NULL,
    PRIMARY KEY (idsesion_voluntarios),
    INDEX idx_sesion_voluntarios_proyecto (proyectos_idproyecto, fecha),
    INDEX idx_sesion_voluntarios_usuario (usuario_idusuario)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS asistencia_voluntario (
    id INT NOT NULL AUTO_INCREMENT,
    sesiones_idsesion_voluntarios INT NULL,
    usuario_id INT NOT NULL,
    fecha DATETIME NOT NULL,
    presente TINYINT NOT NULL,
    PRIMARY KEY (id),
    UNIQUE KEY uq_asistencia_voluntario_sesion_usuario (sesiones_idsesion_voluntarios, usuario_id),
    INDEX idx_asistencia_voluntario_fecha (fecha),
    INDEX idx_asistencia_voluntario_usuario_fecha (usuario_id, fecha),
    CONSTRAINT ck_asistencia_voluntario_presente CHECK (presente IN (0,1)),
    CONSTRAINT fk_asistencia_voluntario_usuario
        FOREIGN KEY (usuario_id) REFERENCES usuario(idusuario)
        ON DELETE CASCADE,
    CONSTRAINT fk_asistencia_voluntario_sesion
        FOREIGN KEY (sesiones_idsesion_voluntarios)
        REFERENCES sesiones_asistencia_voluntarios(idsesion_voluntarios)
        ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS usuario_proyecto (
    id INT NOT NULL AUTO_INCREMENT,
    usuario_idusuario INT NOT NULL,
    proyectos_idproyecto INT NOT NULL,
    PRIMARY KEY (id),
    UNIQUE KEY uq_usuario_proyecto (usuario_idusuario, proyectos_idproyecto),
    INDEX idx_usuario_proyecto_usuario (usuario_idusuario),
    INDEX idx_usuario_proyecto_proyecto (proyectos_idproyecto),
    CONSTRAINT fk_usuario_proyecto_usuario
        FOREIGN KEY (usuario_idusuario) REFERENCES usuario(idusuario)
        ON DELETE CASCADE,
    CONSTRAINT fk_usuario_proyecto_proyecto
        FOREIGN KEY (proyectos_idproyecto) REFERENCES proyectos(idproyecto)
        ON DELETE CASCADE
) ENGINE=InnoDB;
