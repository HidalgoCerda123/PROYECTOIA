# Ficha de diseño funcional: FLOTAPP

## Problema

Quien administra vehículos (una persona con una camioneta o una pyme con una flota chica) tiene que mantener al día los documentos de cada vehículo (permiso de circulación, padrón, revisión técnica, SOAP, certificado de gases, seguro) y las licencias de sus conductores. Las fechas están repartidas en PDF, fotos y papeles; un documento vencido significa multa o un vehículo detenido, y nadie se acuerda de mirar una planilla.

FLOTAPP lee el PDF o la foto una sola vez, **muestra lo leído para que una persona lo confirme**, guarda patente (o titular), tipo y fecha de vencimiento, y **avisa sola** 30, 15 y 1 día antes. Además responde preguntas sobre esos trámites citando de dónde sale cada respuesta.

**Cómo sabremos que lo resuelve:** cada documento registrado aparece con su estado correcto (VIGENTE, POR VENCER, VENCIDO o SIN VENCIMIENTO), nada se registra sin que una persona lo revise, ninguna fecha registrada cambia sin aprobación del dueño, los avisos llegan sin que nadie entre a mirar, y ninguna respuesta afirma algo sin citar la fuente.

## Usuarios

- **Dueño:** ve todo, aprueba los cambios de fecha, envía recordatorios, crea usuarios y revisa el historial.
- **Encargado de flota:** sube PDF o fotos, revisa y confirma lo leído, registra kilometraje y consulta.
- **Conductor o administrativo:** pregunta qué necesita para renovar un documento (a través de un encargado).

## Requerimientos y criterios de aceptación

| Id | Requerimiento | Criterios de aceptación |
|---|---|---|
| RF-01 | Leer un documento desde su PDF o foto | **CA-01** Un documento leído y confirmado queda registrado con patente, tipo y vencimiento (201). **CA-02** El mismo archivo subido otra vez no se vuelve a leer con el modelo (200 `ya_registrado`). **CA-04** Un archivo que no es PDF/JPG/PNG, o sin los datos, se rechaza con 422. **CA-29** Se pueden subir hasta 20 archivos a la vez: cada uno queda como borrador asignado a la patente (o titular) que trae, los que fallan informan su error sin detener al resto y nada se registra sin confirmar. |
| RF-02 | Ver vencimientos por patente y de toda la flota | **CA-05** Cada documento muestra uno de los 4 estados, con 30 días de aviso; el resumen de la página muestra solo los documentos que vencen (el padrón queda guardado, pero no se sigue). **CA-06** Una patente sin documentos responde 404. **CA-07** Una patente con formato inválido responde 422. |
| RF-03 | Preguntar sobre los documentos | **CA-08** La respuesta cita al menos un archivo del corpus que la respalda. **CA-09** Si el corpus no tiene la información, responde "No tengo información suficiente y verificada…" sin fuentes. **CA-10** Una pregunta vacía o de más de 500 caracteres responde 422. |
| RF-04 | Supervisión humana de los cambios de fecha | **CA-03** Confirmar un documento que cambia una fecha ya registrada deja el cambio en pausa (409) y no modifica nada. **CA-11** El cambio solo se aplica si el dueño lo aprueba; si lo rechaza, la fecha anterior se mantiene. **CA-12** Decidir sobre una aprobación inexistente o ya decidida responde 404. |
| RF-05 | Revisar lo leído antes de guardar | **CA-16** Subir un documento deja un **borrador** (202) que no aparece en la flota hasta confirmarlo; descartarlo no registra nada. **CA-18** Las correcciones se validan (patente, titular o fecha inválidos: 422) y quedan contadas en `/metricas/lectura` (tasa de acierto del modelo). |
| RF-06 | Recordatorios automáticos | **CA-17** Se avisa 30, 15 y 1 día antes de cada vencimiento y cuando algo vence, **una sola vez** por documento y umbral; también cuando una mantención queda a 1.000 km o menos; todo llega **por correo** en un solo mensaje por envío (mientras el correo no esté configurado, queda en la bandeja de la página); los lunes, un resumen semanal. |
| RF-07 | Exportar a calendario | **CA-19** `/calendario.ics` entrega los vencimientos futuros en formato iCalendar con alarmas a 30 y 1 día. |
| RF-08 | Fechas que fija la norma | **CA-20** Si la fecha leída no calza con el calendario legal (31 de marzo; revisión técnica según el último dígito de la patente) el borrador trae una advertencia; `/vehiculos/{patente}/sugerencias` entrega las fechas esperadas sin subir nada. |
| RF-09 | Guardar originales y aceptar fotos | **CA-21** El PDF o foto original se descarga idéntico; si no se guardó, 404. **CA-22** Se aceptan fotos JPG/PNG; una foto con extensión `.pdf` se rechaza (422). |
| RF-10 | Más documentos y mantenciones | **CA-23** La licencia de conducir se registra por titular (nombre, sin RUT); se aceptan certificado de gases y seguro automotriz. **CA-27** La mantención por kilometraje queda POR VENCER a 1.000 km o menos y VENCIDA al pasarse; datos absurdos responden 422. |
| RF-11 | Usuarios, roles e historial | **CA-24** Sin sesión válida todo (salvo `/salud` y el login) responde 401; 5 claves erróneas seguidas bloquean el usuario (429); claves y tokens nunca quedan en claro. **CA-25** El encargado no puede aprobar cambios de fecha, enviar recordatorios, crear usuarios ni ver el historial (403). **CA-28** El historial registra quién hizo cada cambio y cuándo. **CA-30** La primera vez, sin usuarios, la página permite crear la cuenta del dueño (201 y sesión abierta); apenas existe un usuario esa opción responde 409 y no hay registro abierto. |
| RNF-01 | Privacidad y seguridad | **CA-13** Los logs no guardan la pregunta ni el contenido de los documentos. **CA-14** Las llaves y tokens (Gemini, clave del correo, sesiones) nunca están en el repositorio, en la imagen, en una URL de la app ni en los logs. |
| RNF-02 | Falla honesta | **CA-15** Con el modelo real pedido y sin llave, el servicio responde 503 `modelo_no_disponible` en vez de inventar. |

## Fuera de alcance

Pagar o renovar documentos, llevar los gastos de la flota, conectarse con municipalidades, aseguradoras o el registro de multas, avisos por SMS, WhatsApp o Telegram (solo correo), varias empresas en una misma instalación y exponer el servicio a internet sin un proxy con HTTPS.
