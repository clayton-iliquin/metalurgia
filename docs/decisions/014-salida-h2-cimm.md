# 014 — Salida de H2 y modelo CIMM de hidrociclón

- Estado: aceptada (decisiones del responsable, 2026-10-30)
- Fecha: 2026-10-30
- Decisión de ROADMAP: D14 (nueva, H2); reemplaza la salida de H2 del registro 013

## Contexto

Al cerrar H2 con el alcance del registro 013, el ciclón de Plitt quedó en N0: no se
encontró un ejemplo resuelto publicado del modelo y Moly-Cop `CycloSim_Single`, su
oráculo previsto, no implementa las correlaciones de Plitt sino las del modelo CIMM
(Sepúlveda y Gutiérrez, 1986, `SEPULVEDA1986`), una variante con otros exponentes.

El responsable pidió primero agregar un modelo de hidrociclón CIMM
(`classification.hydrocyclone.cimm`) como equipo aparte, validado contra
`CycloSim_Single` en toda su cadena (presión, d50c, reparto de flujo, nitidez y
productos), siempre que sus ecuaciones salieran de una fuente F1/F2 y nunca de las
fórmulas de celda ni del texto de la planilla (ROADMAP 4.2). Con esa condición propuso
como salida de H2: curva de Plitt en N2 y un modelo de ciclón (el CIMM) en N2. También
aprobó de antemano que, si no aparecía una fuente publicada del CIMM, H2 se cerrara sin
él y el CIMM pasara a H2b.

## Resultado de la búsqueda de fuentes (2026-10-30)

- Artículos revisados por el constructor: Zhao et al. (2023, `ZHAO2023`) y Pericleous y
  Rhodes (1986, `PERICLEOUS1986`). Ninguno enuncia el modelo CIMM ni cita a Sepúlveda y
  Gutiérrez. Tampoco lo hacen los libros verificados (WILLS2006, WILLS2016, KING2001,
  NAPIER2014; NAPIER1996 en su sección de modelos de ciclón, pp. 311–319).
- Búsqueda del coordinador: resultado **parcial**. Una memoria de título pública
  (Garrido, 2004, `GARRIDO2004`, Ecs. 3.35–3.40, pp. 36–38) da la forma funcional de un
  Plitt generalizado con constantes ajustables para d50c, nitidez, reparto de flujo y
  presión, en unidades inglesas, y cita como fuente del modelo el libro del CIMM
  (`SEPULVEDA1986`). No da los valores de las constantes ni la ecuación del *bypass*.
- Con solo la forma no se puede implementar un modelo validable, y tomar las constantes
  de la planilla está prohibido (ROADMAP 4.2). **El modelo CIMM no se implementa en H2.**
- Para el ciclón de Plitt, ZHAO2023 confirma la forma de las ecuaciones (Ecs. 1–4) y
  tabula el rango de su base de datos (Tabla 1), que pasa a ser el rango de validez del
  modelo; no trae un ejemplo reproducible. PERICLEOUS1986 (Tabla 2) imprime valores
  predichos por Plitt sin las dimensiones del ciclón que hacen falta para reproducirlos.
  El ciclón de Plitt sigue en N0.

## Decisión

Salida de H2 aprobada por el responsable el 2026-10-30, que reemplaza la del registro
013 y la propuesta intermedia de este registro (un ciclón en N2):

- `classification.partition.plitt` (curva de Plitt) en **N2**;
- `classification.partition.whiten` (curva de Whiten) en **N1**;
- `classification.hydrocyclone.plitt` (ciclón de Plitt) en **N0**, declarado como no
  validado. Por ser N0 queda fuera del conjunto de modelos que la capa agéntica expone por
  defecto (ROADMAP 5: H6 expone N1+ por defecto);
- el **modelo CIMM pasa a H2b**.

Para desbloquear el CIMM en H2b hace falta una de estas tres cosas; se decide en H2b:

1. el libro del CIMM (`SEPULVEDA1986`);
2. otra fuente F1 que dé la forma y las constantes;
3. una comprobación numérica de caja negra contra las entradas y salidas de
   `CycloSim_Single`, usando solo valores y nunca las fórmulas de celda.

## Consecuencias

- Con esta salida H2 queda lista para revisión; su estado sigue "En revisión" hasta que
  el responsable la dé por completada (ROADMAP 7.3).
- H2b recibe el modelo CIMM además del ciclón de Nageswararao y el oráculo JKSimMet.
- No hay código del CIMM en el repositorio.
- El registro 013 sigue vigente en todo lo demás (alcance de H2 y de H2b).
