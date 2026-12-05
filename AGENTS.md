# AGENTS.md — Engineering guide

Repo kỹ thuật nhỏ để luyện AI Engineer: data pipeline → training → evaluation →
inference → vận hành. Tài liệu chính: `README.md` và file onboarding `.docx`.

## 1. Đọc gì trước

1. `README.md` — tổng quan, cài đặt, command.
2. Code theo thứ tự: `src/config.py` → `src/data.py` → `src/dataset.py` →
   `src/model.py` → `src/train.py` → `src/evaluate.py` → `src/metrics.py` →
   `experiments/_common.py`.
3. File onboarding: `HUONG_DAN_ONBOARDING_EFFICIENTNET_B0.docx`.
4. Smoke test nhanh: `python -m experiments.train_baseline --config configs/smoke_efficientnet.yaml`.
5. Sinh lại docx onboarding: `python -m scripts.make_onboarding_docx`.

## 2. Quy ước bắt buộc

- **Không tự ý push.** Chỉ commit/push khi người dùng yêu cầu rõ.
- Model hiện tại: **EfficientNet-B0**; `model.pretrained: false` mặc định.
- Seed mặc định `123`; benchmark 5 seed: `123, 456, 789, 101, 202`.
- Nhãn: `0 = bona_fide`, `1 = spoof`; metric **positive = spoof**.
- Chạy bằng module: `python -m experiments.X` / `python -m scripts.X`.
- Sau khi sửa code: `python -m pytest tests/ -q` phải pass.
- Mọi file code mới phải có docstring tiếng Việt ở đầu file.
- Không bịa số liệu; số chưa đo ghi "chưa đo".
- Không đổi seed/split/model/lr/epochs/batch size/threshold nếu chưa được yêu cầu.
- So sánh baseline vs robust chỉ đổi chiến lược huấn luyện.
- Không commit `data/`, checkpoint, predictions, `.venv/`, cache.
- Script chạy lâu (> ~2 phút): đưa lệnh cho người dùng chạy, không tự chạy.

## 3. Quy trình sửa code

1. Đọc file liên quan + README.
2. Nêu kế hoạch ngắn: sửa gì, input/output nào đổi, test nào chạy.
3. Sửa nhỏ, tối thiểu, dễ rollback.
4. Chạy test.
5. Cập nhật README nếu command/cấu trúc thay đổi.

## 4. Definition of Done

- [ ] Chạy được bằng `python -m ...`.
- [ ] Test pass (ghi rõ skip nếu có).
- [ ] Không đổi hành vi ngoài phạm vi.
- [ ] Docstring/comment đủ đọc lại.
- [ ] README cập nhật nếu cần.
- [ ] Không commit file nặng/rác.

## 5. Khi hướng dẫn người dùng

- Giải thích **why** trước **how**, chỉ rõ file/dòng code liên quan.
- Nêu tradeoff: độ phức tạp, tốc độ, VRAM, reproducibility.
- Tách rõ: quan sát → giả thuyết → cách kiểm chứng.
- Ưu tiên code đơn giản, dễ debug hơn tối ưu sớm.

## 6. Lưu ý split

Code dùng tên strategy `subject_disjoint` do lịch sử, nhưng mirror CelebA-Spoof
không có subject ID thật → đây là **image-level / held-out image** split.
Không claim "subject-disjoint", "unseen identity", "unseen-person generalization".
