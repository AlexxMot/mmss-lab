# Модель підрахунку людей

Файли `.onnx` у Git не додаються (`.gitignore: ai/models/*.onnx`). Завантаження:

```bash
ZOO=https://github.com/onnx/models/raw/main/validated/vision
DIR=object_detection_segmentation/ssd-mobilenetv1/model
curl -L -o ai/models/ssd_mobilenet_v1_12.onnx $ZOO/$DIR/ssd_mobilenet_v1_12.onnx
python ai/quantize.py      # створює ai/models/ssd_mobilenet_v1_12_int8.onnx
```

| Параметр | Значення |
|---|---|
| Модель | SSD-MobileNet v1 (виявлення об’єктів), набір даних COCO |
| Джерело | `onnx/models`, `validated/vision/object_detection_segmentation/ssd-mobilenetv1/model/ssd_mobilenet_v1_12.onnx` |
| Ліцензія | MIT (згідно з README моделі в onnx/models) |
| SHA-256 (float32) | `b8fba5e404077d4048d27fcd1667e85e27e192eb9bf51e696c46a3acd7d21058` — перевірено (`sha256sum`, збігається) |
| Розмір | ≈ 29,5 МБ (float32); int8 — 10,0 МБ після `quantize.py` |
| Набір операторів (opset) | 12 |
| Вхід | `inputs`: uint8, 1 × H × W × 3, RGB (у `detect.py` — 1 × 300 × 300 × 3) |
| Виходи | `detection_boxes` (1 × N × 4: y0, x0, y1, x1, частки кадру), `detection_classes` (1 × N), `detection_scores` (1 × N), `num_detections` (1) |
| Використовуваний клас | 1 — `person` (люди на вході); поріг упевненості 0,3 |
| Варіант int8 | статичне квантування QDQ, лише оператори `Conv`, калібрування на 100 кадрах власного відео (`shift=0.5`) |
