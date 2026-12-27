# Guía de contribución a ClimaPredict

Gracias por tu interés en contribuir a **ClimaPredict**. Este proyecto sigue una especificación técnica clara (`docs/01`–`docs/15`) y prioriza cambios pequeños, verificables y seguros.

## Flujo de trabajo

1. Haz un **fork** del repositorio en GitHub.
2. Clona tu fork y crea una rama a partir de `main`:
   ```bash
   git clone https://github.com/<tu-usuario>/ClimaPredict.git
   cd ClimaPredict
   git checkout -b feature/nombre-corto
   ```
   Prefijos sugeridos: `feature/`, `fix/`, `refactor/`, `docs/`, `test/`, `ci/`.
3. Realiza tus cambios respetando la arquitectura documentada en [`docs/10_ESTRUCTURA_PROYECTO.md`](docs/10_ESTRUCTURA_PROYECTO.md) y las reglas de dependencia entre módulos.
4. Ejecuta localmente las verificaciones antes de abrir el Pull Request:
   ```bash
   # Backend y ML (con .venv activo)
   python -m ruff check backend machine_learning scripts tests
   python -m pytest -v
   python scripts/probar_sin_hardware.py

   # Lógica pura de firmware (C++17)
   g++ -std=c++17 -Wall -Wextra -Werror -Ifirmware/climapredict tests/firmware/test_alertas.cpp firmware/climapredict/alertas.cpp -o test_alertas
   ./test_alertas

   # Frontend (requiere Node.js >= 22.23.4)
   cd frontend
   npm audit --audit-level=moderate
   npm run build
   ```
5. Crea commits usando **[Conventional Commits](https://www.conventionalcommits.org/)**:
   - `feat:` nueva funcionalidad
   - `fix:` corrección de error
   - `refactor:` reestructuración sin cambio funcional
   - `docs:` documentación
   - `test:` pruebas
   - `ci:` pipelines de GitHub Actions
   - `chore:` mantenimiento o configuración
   - `security:` mejoras de seguridad
6. Sube tu rama y abre un **Pull Request** hacia `main` completando la plantilla proporcionada.

## Reglas importantes

- **Nunca subas credenciales:** ni archivos `.env`, contraseñas reales, tokens ni artefactos `*.joblib`.
- **No inventes mediciones reales:** los datos sintéticos solo pueden usarse en pruebas aisladas y deben identificarse explícitamente.
- **No declares validaciones físicas sin hardware:** indica si una prueba se ejecutó con simulación o sobre Arduino UNO R3 / MySQL 8 reales.
- **Respetar la lista de hardware y el protocolo:** cualquier cambio en pines (`docs/03`), protocolo JSON (`docs/05`), esquema SQL (`docs/07`) o API (`docs/11`) debe documentarse en el mismo PR.
- **Toda la documentación y comentarios técnicos deben mantenerse en español.**
