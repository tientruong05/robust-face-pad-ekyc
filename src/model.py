"""src/model.py — định nghĩa kiến trúc model PAD.

Tệp này dùng để:
- Cung cấp build_model(model_name, num_classes=1, pretrained=False) để tạo model
  phân loại nhị phân bona_fide/spoof với MỘT logit đầu ra.
- Hỗ trợ:
      - "efficientnet_b0" : EfficientNet-B0 (model chính của project)
      - "custom_cnn"      : CNN nhỏ tự viết (dùng để gỡ lỗi pipeline nhanh)
- Quy ước đầu ra: với nhị phân, model trả về 1 logit cho mỗi ảnh.
      logit = model(image)          # shape (B, 1)
      prob  = torch.sigmoid(logit)  # xác suất spoof
  Dùng torch.nn.BCEWithLogitsLoss trực tiếp với logit (KHÔNG sigmoid trước khi
  đưa vào loss, vì hàm loss đã bao gồm sigmoid).

Chú ý: module này KHÔNG chứa suy giảm chất lượng, KHÔNG chứa vòng lặp huấn luyện.
Chỉ định nghĩa kiến trúc và hàm tạo model.

Cách dùng:
    from src.model import build_model
    model = build_model("efficientnet_b0", num_classes=1, pretrained=False)
    logits = model(batch_images)
"""

from __future__ import annotations

import torch
from torch import nn
from torchvision import models as tv_models

VALID_MODEL_NAMES = ("efficientnet_b0", "custom_cnn")


class CustomCNN(nn.Module):
    """CNN nhỏ tự viết — dùng làm baseline gỡ lỗi.

    Cấu trúc: 3 khối Conv2d -> ReLU -> MaxPool, sau đó AdaptiveAvgPool về
    4x4 nên KHÔNG phụ thuộc kích thước ảnh đầu vào, cuối cùng là 2 lớp Linear.
    """

    def __init__(self, num_classes: int = 1):
        super().__init__()
        self.features = nn.Sequential(
            nn.Conv2d(3, 32, kernel_size=3, padding=1),
            nn.ReLU(inplace=True),
            nn.MaxPool2d(2),
            nn.Conv2d(32, 64, kernel_size=3, padding=1),
            nn.ReLU(inplace=True),
            nn.MaxPool2d(2),
            nn.Conv2d(64, 128, kernel_size=3, padding=1),
            nn.ReLU(inplace=True),
            nn.MaxPool2d(2),
            nn.AdaptiveAvgPool2d((4, 4)),
        )
        self.classifier = nn.Sequential(
            nn.Flatten(),
            nn.Linear(128 * 4 * 4, 64),
            nn.ReLU(inplace=True),
            nn.Linear(64, num_classes),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        """Truyền xuôi: trả về logits shape (B, num_classes)."""
        features = self.features(x)
        return self.classifier(features)


def build_model(
    model_name: str,
    num_classes: int = 1,
    pretrained: bool = False,
    dropout_rate: float = 0.2,
) -> nn.Module:
    """Tạo model PAD theo tên kiến trúc.

    Args:
        model_name: "efficientnet_b0" hoặc "custom_cnn".
        num_classes: Số logit đầu ra. Với phân loại nhị phân dùng 1 (mặc định).
        pretrained: Nếu True thì tải trọng số ImageNet (cần kết nối mạng).
        dropout_rate: Tỉ lệ dropout ở lớp phân loại (chỉ áp dụng cho EfficientNet).

    Returns:
        Model nn.Module với forward trả về logits shape (B, num_classes).

    Raises:
        ValueError: nếu model_name không được hỗ trợ hoặc num_classes < 1.
    """
    if model_name not in VALID_MODEL_NAMES:
        raise ValueError(
            f"Unknown model name: {model_name!r}. Expected one of {list(VALID_MODEL_NAMES)}"
        )
    if not isinstance(num_classes, int) or num_classes < 1:
        raise ValueError(f"num_classes must be an integer >= 1, got {num_classes!r}")

    if model_name == "efficientnet_b0":
        return _build_efficientnet_b0(num_classes, pretrained, dropout_rate)
    return CustomCNN(num_classes=num_classes)


def _build_efficientnet_b0(
    num_classes: int,
    pretrained: bool,
    dropout_rate: float,
) -> nn.Module:
    """EfficientNet-B0: thay classifier cuối bằng Dropout -> Linear -> num_classes logits."""
    weights = tv_models.EfficientNet_B0_Weights.DEFAULT if pretrained else None
    model = tv_models.efficientnet_b0(weights=weights)

    # Lớp classifier gốc: Sequential(Dropout, Linear(1280, 1000)).
    in_features = model.classifier[1].in_features
    model.classifier = nn.Sequential(
        nn.Dropout(p=dropout_rate),
        nn.Linear(in_features, num_classes),
    )
    return model
