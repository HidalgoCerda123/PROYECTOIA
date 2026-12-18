# Ficha de diseño funcional: FLOTAPP

## Problema

Quien administra vehículos (una persona con una camioneta o una pyme con una flota chica) tiene que mantener al día cuatro documentos por vehículo: permiso de circulación, padrón, revisión técnica y SOAP. Las fechas están repartidas en PDF y papeles distintos, y un documento vencido significa multa o un vehículo detenido.

FLOTAPP lee los PDF una sola vez, guarda patente, tipo y fecha de vencimiento, y avisa con 30 días de anticipación. Además responde preguntas sobre esos documentos citando de dónde sale cada respuesta.

**Cómo sabremos que lo resuelve:** cada documento registrado aparece con su estado correcto (VIGENTE, POR VENCER, VENCIDO o SIN VENCIMIENTO), ninguna fecha registrada cambia sin que una persona lo apruebe, y ninguna respuesta afirma algo sin citar la fuente.

## Usuarios

- **Encargado de flota:** sube los PDF, revisa el resumen y aprueba los cambios de fecha.
- **Conductor o administrativo:** pregunta qué necesita para renovar un documento.

## Requerimientos y criterios de aceptación

| Id | Requerimiento | Criterios de aceptación |
|---|---|---|
| RF-01 | Registrar un documento desde su PDF | **CA-01** Un PDF válido queda registrado con patente, tipo y vencimiento (201). **CA-02** El mismo PDF subido otra vez no se vuelve a leer con el modelo (200 `ya_registrado`). **CA-04** Un archivo que no es PDF, o un PDF sin los datos, se rechaza con 422. |
| RF-02 | Ver vencimientos por patente y de toda la flota | **CA-05** Cada documento muestra uno de los 4 estados, con 30 días de aviso. **CA-06** Una patente sin documentos responde 404. **CA-07** Una patente con formato inválido responde 422. |
| RF-03 | Preguntar sobre los documentos | **CA-08** La respuesta cita al menos un archivo del corpus que la respalda. **CA-09** Si el corpus no tiene la información, responde "No tengo información suficiente y verificada…" sin fuentes. **CA-10** Una pregunta vacía o de más de 500 caracteres responde 422. |
| RF-04 | Supervisión humana de los cambios de fecha | **CA-03** Un PDF que cambia una fecha ya registrada queda en pausa (409) y no modifica nada. **CA-11** El cambio solo se aplica si una persona lo aprueba; si lo rechaza, la fecha anterior se mantiene. **CA-12** Decidir sobre una aprobación inexistente o ya decidida responde 404. |
| RNF-01 | Privacidad y seguridad | **CA-13** Los logs no guardan la pregunta ni el contenido de los documentos. **CA-14** La llave de la API nunca está en el repositorio, en la imagen ni en una URL. |
| RNF-02 | Falla honesta | **CA-15** Con el modelo real pedido y sin llave, el servicio responde 503 `modelo_no_disponible` en vez de inventar. |

## Fuera de alcance

Pagar o renovar documentos, conectarse con municipalidades o aseguradoras, enviar avisos por correo o SMS, y manejar usuarios o permisos (el servicio supone un solo encargado).
