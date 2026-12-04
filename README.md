# Potencia acústica según la norma ISO 3744

Cálculo del nivel de potencia acústica L_W por tercio de octava y L_WA de herramientas eléctricas según la norma ISO 3744, con superficie de medición hemisférica más cilíndrica de 1 m y 9 micrófonos según la norma EN 60745-1. Incluye calibración por micrófono, corrección K1 por ruido de fondo, promedio ponderado por área de cada segmento, incertidumbre, análisis de tonalidad según la norma ECMA-418-1 y gráficos de directividad. Se desarrolló para un trabajo práctico de Instrumentos y Mediciones Acústicas (UNTREF).

## Instalación

    git clone --recursive <url-del-repo>
    pip install -r requirements.txt

Los scripts están en `src/` y se ejecutan desde la raíz del repositorio. `src/filterbank` es un submódulo (banco de filtros IEC 61260-1) y `src/leer_sonometro_svan_py` lee los archivos del sonómetro SVAN.

## Datos

`data/media/` contiene solo una muestra: el Skil 6555 (3 tomas × 9 micrófonos), la calibración y el ruido de fondo inicial y final. Convención de nombres de los .wav

- `<prefijo>_toma_<t>_mic_<i>.wav` (por ejemplo `skil_6555_toma_1_mic_3.wav`)
- `cal_mic_<i>.wav` (calibrador de 94 dB a 1 kHz)
- `ruido_inicial_toma_<t>_mic_<i>.wav` y `ruido_final_toma_<t>_mic_<i>.wav`
- `ruido_<inicial|final>_mic_<i>.wav` (60 s, los separa `split_bg_noise.py` en tres tomas de 20 s)

`data/svan/` contiene los archivos .SVN del sonómetro. Para usar datos propios, definir la variable de entorno `ISO3744_MEDIA` con la carpeta de los .wav. Los scripts procesan solo las herramientas definidas en `src/config.py` (`ALL_TOOLS`) cuyos archivos existen en esa carpeta.

## Orden de ejecución

    python src/init_workbook.py     # hojas base (geometría, ponderación A, sigma_R0)
    python src/calibration.py       # factor K de cada micrófono
    python src/split_bg_noise.py    # solo si el ruido de fondo está en archivos de 60 s
    python src/bg_noise.py          # ruido de fondo inicial y final
    python src/tool_sheet.py        # cálculo ISO 3744 por herramienta
    python src/slm.py               # comparación con el sonómetro (opcional)
    python src/results.py           # hoja resumen
    python src/plot_spectrum.py     # figuras
    python src/plot_boxplot.py
    python src/plot_directivity.py
    python src/tonality.py
    python src/segmentacion.py
    python src/esquema_microfonos.py
    python src/report_tables.py     # tablas LaTeX (requiere las 4 herramientas)

## Salida (`output/`, no versionada)

- `measures.xlsx` con las hojas de calibración, ruido de fondo, cada herramienta, resultados y sonómetro (con fórmulas de Excel)
- `figures/` con espectros, diagramas de caja, directividad, tonalidad y esquemas
- `tables/` con las tablas LaTeX de `report_tables.py`

Con la muestra, el L_WA del Skil 6555 es de 94,1 dB(A).

## Limitaciones

`report_tables.py` tiene encabezados de tablas y una verificación pensados para las 4 herramientas del trabajo original, por lo que no corre con la muestra de una sola herramienta.
