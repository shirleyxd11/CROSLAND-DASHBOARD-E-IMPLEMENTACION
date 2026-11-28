# CROSLAND Dashboard e Implementación

App Streamlit con los módulos AMFE, MRP y 5S/PDI.

**Entrada:** `app.py`. Dependencias en `requirements.txt`.

Los datos AS IS y TO BE corresponden al informe T3 (los TO BE son proyecciones); el modo Registro permite nuevas entradas.

Para la configuración visual crea `.streamlit/config.toml` con el texto de `CONFIG_TOML_PARA_GITHUB.txt`.

El archivo SQLite local se regenera al primer inicio a partir de `data/BASE_CROSLAND_2025.xlsx`. En Streamlit Community Cloud la persistencia de archivos locales no está garantizada.
