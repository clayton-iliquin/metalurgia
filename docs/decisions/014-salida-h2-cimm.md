# 014 — Nueva salida de H2 y modelo CIMM de hidrociclón

- Estado: aceptada (decisión del responsable, 2026-10-30)
- Fecha: 2026-10-30
- Decisión de ROADMAP: D14 (nueva, H2); reemplaza la salida de H2 del registro 013

## Contexto

Al cerrar H2 con el alcance del registro 013, el ciclón de Plitt quedó en N0: no se
encontró un ejemplo resuelto publicado del modelo y Moly-Cop `CycloSim_Single`, su
oráculo previsto, no implementa las correlaciones de Plitt sino las del modelo CIMM
(Gutiérrez y Sepúlveda, 1986), una variante con otros exponentes. El responsable decidió
entonces:

1. Agregar un modelo de hidrociclón CIMM (`classification.hydrocyclone.cimm`) como
   equipo aparte, validado contra `CycloSim_Single` en toda su cadena (presión, d50c,
   reparto de flujo, nitidez y productos), siempre que sus ecuaciones salgan de una
   fuente F1/F2 (la publicación original u otra que las enuncie con cita), nunca de las
   fórmulas de celda ni del texto de la planilla (ROADMAP 4.2).
2. Revisar tres artículos nuevos en busca de esa fuente y de ejemplos publicados para
   el ciclón de Plitt.
3. Cambiar la salida de H2.

## Decisión

- **Nueva salida de H2:** curva de Plitt en N2 y al menos un modelo de ciclón en N2 (el
  CIMM, con `CycloSim_Single` y una referencia publicada); el ciclón de Plitt en el nivel
  que le corresponda, declarado con honestidad.
- El modelo CIMM solo se implementa con una fuente F1/F2 de sus ecuaciones. Si no hay,
  no se implementa desde la planilla.

## Resultado de la revisión de fuentes (2026-10-30)

- Los artículos revisados son Zhao et al. (2023, `ZHAO2023`) y Pericleous y Rhodes
  (1986, `PERICLEOUS1986`); dos de los tres archivos entregados son el mismo artículo.
  Ninguno enuncia el modelo CIMM ni cita a Gutiérrez y Sepúlveda. Tampoco lo hacen los
  libros verificados (WILLS2006, WILLS2016, KING2001, NAPIER2014; NAPIER1996 en su
  sección de modelos de ciclón, pp. 311–319).
- Por lo tanto **el modelo CIMM no se implementa** en H2 y queda pendiente de que el
  responsable consiga `GUTIERREZ1986` u otra fuente F1/F2 que lo enuncie.
- Para el ciclón de Plitt, ZHAO2023 confirma la forma de las ecuaciones (Ecs. 1–4) y
  tabula el rango de su base de datos (Tabla 1), que pasa a ser el rango de validez del
  modelo; no trae un ejemplo reproducible. PERICLEOUS1986 (Tabla 2) imprime valores
  predichos por Plitt sin las dimensiones del ciclón que hacen falta para reproducirlos.
  El ciclón de Plitt sigue en N0.

## Consecuencias

- **La salida de H2 no se cumple** con las fuentes disponibles: la curva de Plitt está en
  N2, pero ningún modelo de ciclón llega a N2. H2 sigue "En revisión".
- Caminos para cumplirla, a decisión del responsable: conseguir `GUTIERREZ1986` (u otra
  publicación que enuncie el CIMM) e implementar el modelo con `CycloSim_Single` como
  oráculo; conseguir un ejemplo resuelto de Plitt (PLITT1976, FLINTOFF1987) y un oráculo
  con sus correlaciones (ModSim implementa el modelo de Plitt); o adelantar
  Nageswararao (H2b), que tiene ecuaciones en NAPIER1996 y ZHAO2023 y su oráculo en
  JKSimMet.
- El registro 013 sigue vigente en todo lo demás (alcance de H2 y de H2b).
