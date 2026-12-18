# Estados de alerta en FLOTAPP

## Los cuatro estados
El comando resumen clasifica cada documento en uno de cuatro estados. VIGENTE significa que vence en más de 30 días. POR VENCER significa que vence dentro de los próximos 30 días, contando el mismo día del vencimiento. VENCIDO significa que la fecha ya pasó. SIN VENCIMIENTO se usa para documentos que no vencen, como el padrón.

## Umbral de 30 días
El umbral de 30 días es una constante del programa (DIAS_ALERTA). Da tiempo suficiente para renovar la revisión técnica, el SOAP o el permiso de circulación antes de quedar fuera de norma.

## Orden del resumen
El resumen agrupa los documentos por patente y, dentro de cada patente, los ordena por fecha de vencimiento: primero los que vencen antes. Los documentos sin vencimiento, como el padrón, quedan guardados pero no aparecen en el resumen.
