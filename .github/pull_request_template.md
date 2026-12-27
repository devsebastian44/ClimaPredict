## Descripción

Describe brevemente qué cambia este Pull Request y qué problema resuelve.

## Tipo de cambio

- [ ] `feat`: nueva funcionalidad
- [ ] `fix`: corrección de error
- [ ] `refactor`: mejora interna sin cambiar comportamiento
- [ ] `docs`: actualización de documentación
- [ ] `test`: pruebas nuevas o actualizadas
- [ ] `ci` / `chore`: CI/CD, dependencias o mantenimiento

## Módulos afectados

- [ ] `firmware/`
- [ ] `backend/`
- [ ] `database/`
- [ ] `machine_learning/`
- [ ] `frontend/`
- [ ] `scripts/` / `tests/` / `docs/`

## Lista de verificación

- [ ] `python -m ruff check backend machine_learning scripts tests` pasa sin errores.
- [ ] `python -m pytest -v` pasa sin credenciales reales ni hardware.
- [ ] Si se modificó `firmware/climapredict/alertas.*`, `tests/firmware/test_alertas.cpp` compila y pasa con `-Wall -Wextra -Werror`.
- [ ] Si se modificó `frontend/`, `npm run build` (`astro check && astro build`) pasa sin errores.
- [ ] No se incluyeron archivos `.env`, contraseñas, tokens, artefactos `*.joblib` ni datos sintéticos presentados como reales.
- [ ] La documentación (`README.md` o `docs/`) fue actualizada si cambió el comportamiento o la arquitectura.

## Pruebas con hardware físico (si aplica)

Indica explícitamente si las pruebas fueron **simuladas** o ejecutadas sobre un **Arduino UNO R3 / MySQL 8 real**.
