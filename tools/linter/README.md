# Linter de OPH

Comprueba los manifests OPH antes de servirlos o de incorporarlos al repositorio: referencias de estado, enums, plantillas fuera de contexto y coherencia del paquete (bytes, SHA-256, icono). Requiere Python 3.9 o posterior y `jsonschema`.

Desde la raíz de este repositorio:

```bash
python3 -m pip install jsonschema
python3 tools/linter/lint.py                      # todos los manifests del repo (devices/ y examples/)
python3 tools/linter/lint.py ruta/al/manifest.json
python3 tools/linter/lint.py ruta/al/manifest.json --package
```

Se pueden pasar varios manifests. `--package` activa además las comprobaciones de paquete. El código de salida es 0 si pasan las comprobaciones y 1 si hay errores. Todo funciona sin conectarse a dispositivos.

## Qué comprueba

- Las referencias de plantillas y condiciones deben apuntar a claves conocidas. Una clave puede aparecer en `status.fields[].key` o en `settings[].status`, según la distinción que hace la especificación entre campos visibles y valores editables.
- Los enums usados deben existir y tener opciones. Cada opción de un `enumKey` requiere `k`. La cadena vacía es válida y se usa en hatBlat para el estado sin bloqueo.
- Los comandos deben tener nombre y las variables deben corresponder al contexto del ajuste o de la acción. Los manifests con campos de estado o ajustes deben describir cómo pedir y reconocer el estado.
- En modo paquete se comprueba el límite de 32 KiB de los bytes sin comprimir. Si junto a `manifest.json` existe `manifest.min.json`, este último cuenta como el archivo servido y debe contener el mismo documento. Si el manifest declara icono, se comprueba el `icon.png` contiguo, su cabecera, dimensiones, tamaño y SHA-256.

El validador base está en [`../validate_manifest.py`](../validate_manifest.py); la norma que aplican es [`SPEC.md`](../../SPEC.md) y el schema ejecutable es [`schema/manifest.schema.json`](../../schema/manifest.schema.json).

Pruebas del linter:

```bash
python3 -m unittest discover -s tests -v
```
