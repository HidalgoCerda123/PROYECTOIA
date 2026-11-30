# Gate 2: decisión de personalización (RAG vs fine-tuning vs PEFT)

Caso: FLOTAPP responde preguntas sobre los documentos obligatorios de un vehículo (permiso de circulación, padrón, revisión técnica, SOAP) y sobre cómo la propia app los trata (estados, formatos de patente, procedimiento ante vencimientos). Modelo base: `gemini-3.5-flash-lite` vía API.

## Matriz de puntaje aplicada a FLOTAPP

Puntaje de 1 (malo para mi caso) a 5 (muy bueno). Los pesos suman 1,0.

| Criterio (por qué importa en FLOTAPP) | Peso | RAG | Fine-tuning completo | PEFT (LoRA) |
|---|---|---|---|---|
| Los datos cambian: normas, plazos y el procedimiento se corrigen; el corpus se actualiza sin reentrenar | 0,25 | 5 | 1 | 2 |
| Hay que citar la fuente de cada respuesta (dato legal que alguien va a verificar) | 0,25 | 5 | 1 | 1 |
| Tengo pocos datos (7 documentos, ~18 fragmentos) y poco presupuesto: no hay miles de ejemplos etiquetados | 0,20 | 5 | 1 | 2 |
| Riesgo de inventar un plazo o una obligación legal | 0,15 | 4 | 2 | 2 |
| Operar con una API gestionada, sin servir pesos propios | 0,15 | 4 | 2 | 1 |
| **Total ponderado (máx. 5,0)** | 1,00 | **4,70** | **1,30** | **1,60** |

Cálculo RAG: 0,25·5 + 0,25·5 + 0,20·5 + 0,15·4 + 0,15·4 = 4,70. Fine-tuning: 0,25 + 0,25 + 0,20 + 0,30 + 0,30 = 1,30. PEFT: 0,50 + 0,25 + 0,40 + 0,30 + 0,15 = 1,60.

## Decisión

Uso **RAG**. Los hechos que el servicio tiene que dar cambian (el procedimiento interno, el umbral de 30 días, las fechas) y deben poder verificarse: con RAG basta editar un archivo de `corpus/` y el índice se actualiza solo (indexación incremental por hash), y cada respuesta lleva `[archivo.md]` que lo respalda. Un modelo ajustado "aprende" esos hechos en sus pesos: no puede citarlos y quedaría desactualizado hasta reentrenar.

Qué dice la evidencia propia: con embeddings de Gemini el sistema recuperó la fuente correcta en el 100 % de las preguntas dentro del corpus (exhaustividad 1,0) y rechazó 3 de 3 preguntas fuera de corpus (`docs/gate2-evaluacion.md`). Cada consulta cuesta unos US$ 0,0003.

## Cuándo cambiaría de decisión

- **PEFT/fine-tuning sí tendría sentido** para la *lectura de PDF* (extraer patente, tipo y fecha) si `gemini-3.5-flash-lite` empieza a fallar con documentos de otras municipalidades o con peor calidad de imagen. Hoy acierta 8/8 con prompt + esquema JSON, así que no se justifica (ver `docs/desicion-arquitectura.md`). Ese caso busca *formato y habilidad*, que es donde el ajuste ayuda; el Q&A de normas busca *hechos actualizables*, donde no.
- Si el corpus creciera a miles de documentos, el siguiente paso sería mejorar la recuperación (reordenamiento, búsqueda híbrida) antes de pensar en ajustar el modelo.

## Limitaciones de esta decisión

Los puntajes son juicio mío, no una medición. El único dato medido es el de recuperación y costo. Además el corpus es mío y es pequeño: la comparación no prueba nada sobre un corpus grande.
