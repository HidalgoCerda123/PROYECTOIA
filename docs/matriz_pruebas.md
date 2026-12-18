# Matriz de pruebas

Generado por `python ejecutar_matriz.py`; no se edita a mano. Escenarios en `matriz_pruebas.py`, requerimientos en `docs/ficha.md`.

- Fecha: 2026-12-18T15:53 · Commit: 7794bb4 · Huella de la matriz: `31f65b8eed46`
- Servicio probado: HTTP real en http://127.0.0.1:8102 (modelo real)
- Resultado: 17 de 17 escenarios cumplen lo esperado
- Reglas de la matriz: todas cumplidas

| Id | Tipo | Escenario | Cubre | Esperado | Recibido | Resultado | Hallazgo y decisión |
|---|---|---|---|---|---|---|---|
| MP-01 | valido | Pregunta en MAYUSCULAS y con espacios sobrantes: se responde igual, citando la fuente | RF-03, CA-08 | 200 · `soap.md` | 200 | PASA | — |
| MP-02 | valido | PDF nuevo de otra patente, leido y confirmado sin cambios, queda registrado con su vencimiento | RF-01, CA-01, RF-05, CA-16 | 201 · `"estado_registro": "registrado"` | 201 | PASA | — |
| MP-03 | valido | Tras confirmar un PDF que cambia la fecha del SOAP, la fecha registrada sigue siendo la anterior | RF-04, CA-03 | 200 · `2099-03-31` | 200 | PASA | — |
| MP-04 | invalido | Campo con nombre equivocado ('texto' en vez de 'pregunta') | RF-03, CA-10 | 422 · `pregunta` | 422 | PASA | — |
| MP-05 | borde (limite exacto) | Pregunta de exactamente 500 caracteres: es el maximo permitido, se acepta | RF-03, CA-10 | 200 · `respuesta` | 200 | PASA | — |
| MP-06 | borde (limite y uno mas) | Pregunta de 501 caracteres: se rechaza y el mensaje dice el maximo | RF-03, CA-10 | 422 · `500` | 422 | PASA | — |
| MP-07 | borde (representacion) | Patente registrada escrita en minusculas (abcd12): es la misma patente | RF-02, CA-05 | 200 · `ABCD12` | 200 | PASA | — |
| MP-08 | borde (existe en forma pero no en datos) | Patente de formato antiguo valido (AB1234) sin documentos registrados | RF-02, CA-06 | 404 · `no_encontrado` | 404 | PASA | — |
| MP-09 | borde (limite exacto) | Documento que vence HOY: la ficha dice que el aviso cuenta el mismo dia, debe salir POR VENCER | RF-02, CA-05 | 200 · `POR VENCER` | 200 | PASA | — |
| MP-10 | borde (fuera de alcance) | Pregunta en ingles: el corpus esta en espanol; lo esperado es el rechazo honesto, sin inventar | RF-03, CA-09 | 200 · `No tengo información suficiente` | 200 | PASA | — |
| MP-11 | valido | La persona corrige la fecha leida antes de guardar: se registra la fecha corregida | RF-05, CA-18 | 201 · `2099-03-30` | 201 | PASA | — |
| MP-12 | borde (regla de dominio) | Revision tecnica de ABCD12 (termina en 2) que dice julio: la norma dice mayo, debe advertir | RF-08, CA-20 | 202 · `ultimo dia de mayo` | 202 | PASA | — |
| MP-13 | borde (limite exacto) | Documento que vence en exactamente 30 dias: es el primer umbral, debe haber aviso | RF-06, CA-17 | 200 · `SOAP de TREI30 vence en 30 dias` | 200 | PASA | — |
| MP-14 | invalido | Un encargado intenta crearse una cuenta de dueno | RF-11, CA-25 | 403 · `sin_permiso` | 403 | PASA | — |
| MP-15 | valido | Calendario de una sola patente (en minusculas) incluye su SOAP vigente | RF-07, CA-19 | 200 · `SUMMARY:Vence SOAP` | 200 | PASA | — |
| MP-16 | borde (representacion) | El mismo dato en otra forma: una foto PNG del certificado en vez de un PDF | RF-09, CA-22 | 202 · `EFGH34` | 202 | PASA | — |
| MP-17 | borde (limite exacto) | Mantencion a la que le faltan exactamente 1.000 km: el umbral cuenta, debe salir POR VENCER | RF-10, CA-27 | 200 · `POR VENCER` | 200 | PASA | — |
