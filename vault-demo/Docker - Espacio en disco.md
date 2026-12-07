---
title: Docker - Espacio en disco
tags:
  - docker
  - mantenimiento
---

# Cómo limpiar espacio en Docker

Ejecuta `docker system df` para ver cuánto espacio ocupan las imágenes, los contenedores, los volúmenes y la caché de compilación. La columna `RECLAIMABLE` indica cuánto espacio podría liberarse, no cuánto se borrará automáticamente.

## Limpieza selectiva

- `docker container prune` elimina los contenedores detenidos.
- `docker image prune` elimina por defecto las imágenes colgantes.
- `docker builder prune` limpia caché de compilación.

Antes de borrar un volumen, revisa qué contenedores lo usan y si contiene datos que quieres conservar. Un volumen puede contener los datos de una base de datos aunque su contenedor esté detenido.
