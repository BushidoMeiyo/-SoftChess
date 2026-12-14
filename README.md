# SoftChess — Actividad 6
Prototipo web académico para gestión de una academia de ajedrez. Python 3.10+ y SQLite, sin dependencias externas para ejecutar.

## Ejecutar en Windows (VS Code)
1. Extraer la carpeta y abrirla en VS Code.
2. En una terminal, ejecutar `py app.py --demo` (o `python app.py --demo`).
3. Abrir `http://127.0.0.1:8000` en el navegador. Para detener: Ctrl+C.
4. Sin `--demo` se inicia una base vacía; registrar primero un entrenador. La base `softchess.db` se crea localmente. Para otra base: `py app.py --demo --db otro.db`.

## Recorrido
Panel → Deportistas (matricular con entrenador y plan) → Mensualidades y abonos (generar cargo del mes y registrar pago) → Asistencia (fecha y presencia) → Reportes (periodo). En Planes y precios se cambia el plan de próximos cargos; los anteriores se conservan. En Deportistas se puede desactivar o reactivar. La mora se determina cuando existe saldo y pasó la fecha de vencimiento; no se factura por asistencia. El sistema no integra pagos electrónicos.

## Pruebas
`py -m unittest -v` ejecuta nueve pruebas sobre una base temporal. Para repetir pruebas HTTP y capturas, instalar `pip install playwright`, luego `playwright install chromium`; en una terminal ejecutar `py app.py --demo --db prueba_web.db` (usar base nueva), en otra `py prueba_web.py`. El script envía solicitudes HTTP, renderiza las respuestas HTML con Chromium y guarda capturas. No automatiza clics en el navegador. En la ejecución incluida se usó un binario Chromium del entorno mediante `CHROMIUM_PATH`.

## Alcance y limitaciones
Demostración local con datos ficticios. No hay autenticación, autorización por rol, protección CSRF, despliegue en nube, pruebas de carga, evaluación con usuarios ni aprobación formal de stakeholders. No usar con datos reales o exponer a internet: `http.server` es solo para desarrollo. Se registra una asistencia por deportista y día; los cargos se emiten manualmente. El plan aplicado es el vigente al emitir el cargo; no se recalculan cargos ya emitidos. Se asume COP enteros y no se aceptan sobrepagos. El reporte por periodo cuenta asistencias de deportistas con mensualidad emitida. Las tarjetas del panel acumulan todos los cargos y abonos registrados.

## Repositorio
Crear repositorio vacío en GitHub, copiar esta carpeta, agregar el documento original de Actividad 2 (no incluido) y ejecutar:

```sh
git init
git add .
git commit -m "Actividad 6 - SoftChess"
git branch -M main
git remote add origin https://github.com/TU-USUARIO/TU-REPOSITORIO.git
git push -u origin main
```
Verificar los archivos en GitHub y compartir el enlace real con la docente. El repositorio no ha sido publicado desde esta conversación.
