---
title: Python - Concurrencia con asyncio
tags:
  - python
  - asyncio
---

# Concurrencia con asyncio.gather

`asyncio.gather()` ejecuta varias corrutinas de forma concurrente y devuelve sus resultados en el orden de los argumentos, aunque las corrutinas terminen en otro orden.

```python
import asyncio


async def tarea(nombre: str, espera: float) -> str:
    await asyncio.sleep(espera)
    return nombre


async def main():
    resultados = await asyncio.gather(tarea("lenta", 0.2), tarea("rápida", 0.1))
    print(resultados)  # ['lenta', 'rápida']


asyncio.run(main())
```

Resulta útil para operaciones de entrada y salida independientes. Una función bloqueante o intensiva en CPU no se vuelve concurrente por incluirla en una corrutina.
