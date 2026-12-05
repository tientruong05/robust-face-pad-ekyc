# Robust Face PAD for eKYC

Face Presentation Attack Detection (PAD) cho eKYC, tập trung vào **độ bền vững khi chất lượng ảnh đầu vào suy giảm** (JPEG, giảm độ phân giải, blur, noise, thay đổi độ sáng).

- **Model: EfficientNet-B0** (~4.0M params với 1 logit), train from scratch mặc định.
- Config-driven: bật/tắt ImageNet pretrained bằng `model.pretrained` trong YAML.
- Dataset: CelebA-Spoof (mirror HuggingFace).
- Đánh giá: clean test + 16 điều kiện suy giảm, 5 seed (123, 456, 789, 101, 202).

> Repo không chứa dataset, checkpoint, predictions từng ảnh.
> Tài liệu chính: `README.md`, `AGENTS.md`, và file onboarding
> `HUONG_DAN_ONBOARDING_EFFICIENTNET_B0.docx`.

---

## Trạng thái hiện tại

| Hạng mục | Trạng thái |
|---|---|
| Model | EfficientNet-B0 (`configs/*.yaml`) |
| Pretrained | `model.pretrained: false` (from scratch) |
| Code + tests | 14 module `src/`, experiments, scripts, 196 test pass |
| Smoke test 500 ảnh | **Đã chạy thành công** (5 epoch, ~17 giây trên GPU) |
| Full training | Chưa chạy lại (data/checkpoint không nằm trong repo) |

---

## Cấu trúc repo

```text
configs/        YAML cho training, degradation, robustness, smoke test
src/            module lõi: data, model, train, evaluate, metrics, degradation, ...
experiments/    entry point: train_baseline, train_robust, eval_*, ablation, run_all
scripts/        tải dataset, check_data, threshold, frozen eval, multiseed report, camera demo
tests/          unit/smoke test
results/        raw, tables, figures, thresholds, multiseed, logs
```

---

## Cài đặt

```bash
python -m pip install -r requirements.txt
python -m pytest tests/ -q
```

Nếu có GPU NVIDIA:

```bash
python -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cu126 --force-reinstall --no-deps
python -c "import torch; print(torch.__version__, torch.cuda.is_available())"
```

---

## Chuẩn bị dữ liệu

Repo không chứa dataset.

**Smoke test nhanh (500 ảnh):**

```bash
python -m scripts.download_dataset --max 500
```

**Full dataset (~200k ảnh):**

```bash
python -m scripts.download_celeba_full
python -m scripts.check_data
```

Kết quả full mong đợi:

```text
data/raw/celeba_spoof_full/SpoofingData/
data/raw/celeba_spoof_full/{train,valid,test}_list.txt
data/splits/celeba_spoof_full_seed123_subject_disjoint.json
```

---

## Smoke test 500 ảnh (đã chạy)

```bash
python -m experiments.train_baseline --config configs/smoke_efficientnet.yaml
```

Kết quả thực tế:

| Hạng mục | Giá trị |
|---|---|
| Số ảnh | 500 (live 145 / spoof 355) |
| Split | train 350 / val 50 / test 100 |
| Model | EfficientNet-B0, 4,008,829 params, 15.45 MB |
| Epochs | 5 |
| Runtime | 16.85 giây (RTX 3050 Laptop) |
| Checkpoint | `results/checkpoints/E01_smoke_efficientnet_seed123.pt` |

Metric test tại threshold 0.5:

| Metric | Giá trị |
|---|---:|
| F1 | 0.8757 |
| ROC-AUC | 0.6635 |
| PR-AUC | 0.8525 |
| APCER | 0.0390 |
| BPCER | 0.7826 |
| ACER | 0.4108 |
| Accuracy | 0.7900 |

> Đây chỉ là **smoke test**: dữ liệu nhỏ, 5 epoch, model thiên về dự đoán spoof (BPCER cao).
> Không dùng các số này để kết luận chất lượng model.

Chi tiết pipeline + codebase + walkthrough: xem `HUONG_DAN_ONBOARDING_EFFICIENTNET_B0.docx`.
Tạo lại file này bằng:

```bash
python -m scripts.make_onboarding_docx
```

---

## Train + evaluate full dataset

```bash
# 1) Train baseline (E01)
python -m experiments.train_baseline --config configs/full_clean.yaml --seed 123

# 2) Train robust (E07)
python -m experiments.train_robust --config configs/full_clean.yaml \
  --robustness configs/robustness.yaml --seed 123

# 3) Chọn threshold trên validation
python -m experiments.select_threshold \
  --checkpoint results/checkpoints/E01_baseline_seed123.pt \
  --out results/thresholds/E01_seed123.json
python -m experiments.select_threshold \
  --checkpoint results/checkpoints/E07_robust_seed123.pt \
  --out results/thresholds/E07_seed123.json

# 4) Eval clean + 16 degradation tại threshold đã freeze
python -m scripts.run_frozen_eval --seed 123 --tag baseline
python -m scripts.run_frozen_eval --seed 123 --tag robust

# 5) Tổng hợp 5 seed (sau khi train/eval đủ 5 seed)
python -m scripts.multi_seed_report --seeds 123 456 789 101 202
```

Checkpoint, predictions và log mới sinh ra trong `results/` khi chạy; chúng không được commit.

---

## Quy ước thí nghiệm

- Seed mặc định: `123`. Benchmark 5 seed: `123, 456, 789, 101, 202`.
- Nhãn: `0 = bona_fide`, `1 = spoof`; metric coi **positive = spoof**.
- Threshold mặc định `0.5`; khi đánh giá frozen, threshold được chọn trên **validation** (không chọn trên test).
- So sánh baseline vs robust chỉ đổi chiến lược huấn luyện; giữ nguyên dataset, split, model, lr, epochs, batch size, threshold.
- Split của mirror **không có subject ID thật**, nên đây là **image-level / held-out image** split. Không claim "subject-disjoint", "unseen identity" hay "unseen-person generalization".

---

## Học gì từ repo này

- **Data pipeline**: `src/data.py`, `scripts/check_data.py`, split fingerprint.
- **Training loop**: `src/train.py`, `experiments/_common.py`, checkpoint logic.
- **Evaluation**: `src/metrics.py`, `src/evaluate.py`, phân tích theo điều kiện suy giảm.
- **Reproducibility**: config, seed, threshold, artifact naming.
- **Inference**: `src/inference.py`, `src/video.py`, `scripts/camera_demo.py`.
- **Phân tích lỗi**: domain shift, FP/FN, ảnh hưởng chất lượng đầu vào.

---

## Ghi chú

- Không tự ý push code; chỉ commit/push khi được yêu cầu.
- Không commit `data/`, checkpoint, predictions, `.venv/`, cache.
- Muốn đổi pretrained: sửa `model.pretrained: true` trong config (cần mạng để tải ImageNet weights).
