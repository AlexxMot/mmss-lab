# mmss-lab — «Лічильник відвідувачів читальної зали»

Комплексна робота з дисципліни «Архітектури мультимедійних та смартсистем» (ЛР 1–4).
Предметна область — **аналіз потоку відвідувачів у приміщенні** (варіант 6).
Підсумковий архітектурний опис — **[`docs/architecture.md`](docs/architecture.md)**.

## Структура

| Каталог | ЛР | Що містить |
|---|---|---|
| `docs/requirements.md`, `docs/quality-scenarios.md`, `docs/diagrams/`, `docs/adr/0001–0003` | 1 | Вимоги, сценарії якості, подання, рішення |
| `pipeline/`, `stream/`, `docs/pipeline.md`, `docs/qoe.md`, `docs/adr/0004` | 2 | Конвеєр, адаптивний потік HLS, QoE |
| `smart/`, `docs/telemetry.md`, `docs/deployment.md`, `docs/adr/0005–0006` | 3 | Сенсори, MQTT, edge–cloud у Docker, навантаження |
| `ai/`, `docs/inference.md`, `docs/adr/0007`, `docs/architecture.md` | 4 | Модель ONNX у конвеєрі, розміщення, підсумковий опис |
| `results/` | 2–4 | Усі виміряні числа (CSV, графік) |

## Встановлення (Windows — у Git Bash)

```bash
python -m venv .venv            # Python 3.12 або новіший
source .venv/Scripts/activate   # macOS/Linux: source .venv/bin/activate
pip install -r ai/requirements.txt paho-mqtt==2.1.0 matplotlib
# модель
ZOO=https://github.com/onnx/models/raw/main/validated/vision
DIR=object_detection_segmentation/ssd-mobilenetv1/model
curl -L -o ai/models/ssd_mobilenet_v1_12.onnx $ZOO/$DIR/ssd_mobilenet_v1_12.onnx
python ai/quantize.py
# бібліотеки плеєра
mkdir -p stream/vendor && cd stream/vendor
curl -LO https://cdn.jsdelivr.net/npm/hls.js@1.7.3/dist/hls.min.js
curl -LO https://cdn.jsdelivr.net/npm/dashjs@5.2.1/dist/modern/umd/dash.all.min.js
cd ../..
```

Потрібні також FFmpeg 6+ (з libx264 і libsvtav1) та Docker Desktop. Вихідне відео — `data/source.mp4` (у Git не додається).

## Запуск складників

| Складник | Команда |
|---|---|
| Конвеєр з моделлю | `python pipeline/pipeline.py` → `results/encoding.csv`, `results/people.csv` |
| Перевірка моделі | `python ai/detect.py` |
| Вимірювання розміщення | `python ai/bench.py edge float32` (або `server int8` …), `python ai/summary.py` |
| Потік HLS | `bash stream/package.sh hls`, потім `cd stream && python -m http.server 8000`, відкрити <http://localhost:8000/player.html> |
| Смартсистема edge–cloud | `export COMPOSE_FILE=smart/docker-compose.yml && docker compose up -d --build`, `docker compose exec -T collector python stats.py` |
| Навантаження | `bash smart/loadtest.sh`, `python smart/plot.py` |

## Діаграми

`docs/diagrams/*.svg` відкриваються в браузері; перегенерувати:

```bash
cd docs/diagrams
for f in context components deployment; do npx -y @mermaid-js/mermaid-cli -i $f.mmd -o $f.svg; done
```
