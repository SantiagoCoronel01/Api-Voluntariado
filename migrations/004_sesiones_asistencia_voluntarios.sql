-- Ejecutar una sola vez en Railway para una base que ya tiene asistencia_voluntario.

CREATE TABLE IF NOT EXISTS sesiones_asistencia_voluntarios (
    idsesion_voluntarios INT NOT NULL AUTO_INCREMENT,
    fecha DATETIME NOT NULL,
    proyectos_idproyecto INT NOT NULL,
    usuario_idusuario INT NOT NULL,
    PRIMARY KEY (idsesion_voluntarios),
    INDEX idx_sesion_voluntarios_proyecto (proyectos_idproyecto, fecha),
    INDEX idx_sesion_voluntarios_usuario (usuario_idusuario)
) ENGINE=InnoDB;

ALTER TABLE asistencia_voluntario
    ADD COLUMN sesiones_idsesion_voluntarios INT NULL AFTER id,
    ADD UNIQUE KEY uq_asistencia_voluntario_sesion_usuario
        (sesiones_idsesion_voluntarios, usuario_id),
    ADD INDEX idx_asistencia_voluntario_sesion (sesiones_idsesion_voluntarios),
    ADD CONSTRAINT fk_asistencia_voluntario_sesion
        FOREIGN KEY (sesiones_idsesion_voluntarios)
        REFERENCES sesiones_asistencia_voluntarios(idsesion_voluntarios)
        ON DELETE CASCADE;
