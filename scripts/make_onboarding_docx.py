"""scripts/make_onboarding_docx.py — sinh tài liệu onboarding (.docx) cho dự án.

Tệp này dùng để:
- Đọc kết quả smoke test EfficientNet-B0 trong results/raw/.
- Sinh file HUONG_DAN_ONBOARDING_EFFICIENTNET_B0.docx gồm:
  bài toán, kiến trúc repo, luồng train end-to-end, data contract,
  walkthrough train 500 ảnh, cách scale lên full dataset, debug checklist.

Cách dùng:
    python -m scripts.make_onboarding_docx
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Pt, RGBColor

OUTPUT = Path("HUONG_DAN_ONBOARDING_EFFICIENTNET_B0.docx")
RESULT_JSON = Path("results/raw/E01_smoke_efficientnet_seed123.json")
TRAIN_LIST = Path("data/raw/celeba_spoof/train_list.txt")
SPLIT_JSON = Path("data/splits/celeba_spoof_seed123_subject_disjoint.json")

ACCENT = RGBColor(0x1F, 0x4E, 0x79)
MUTED = RGBColor(0x59, 0x59, 0x59)


def _load_json(path: Path) -> dict:
    """Đọc JSON nếu tồn tại, ngược lại trả về dict rỗng."""
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _count_labels(path: Path) -> tuple[int, int]:
    """Đếm số ảnh live/spoof từ train_list.txt."""
    if not path.is_file():
        return 0, 0
    live = spoof = 0
    for line in path.read_text(encoding="utf-8").splitlines():
        parts = line.split()
        if len(parts) < 2:
            continue
        if parts[1] == "0":
            live += 1
        else:
            spoof += 1
    return live, spoof


def _fmt(value: float, digits: int = 4) -> str:
    """Format số thực, trả về 'n/a' nếu không có."""
    if value is None:
        return "n/a"
    return f"{value:.{digits}f}"


def _pct(value: float) -> str:
    """Format phần trăm."""
    if value is None:
        return "n/a"
    return f"{value * 100:.1f}%"


def _set_cell_shading(cell, fill: str) -> None:
    """Tô nền một ô bảng."""
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = parse_xml(rf'<w:shd {nsdecls("w")} w:fill="{fill}"/>')
    tc_pr.append(shd)


def _set_cell_text(cell, text: str, bold: bool = False, size: int = 9) -> None:
    """Ghi text vào ô bảng với font thống nhất."""
    cell.text = ""
    paragraph = cell.paragraphs[0]
    run = paragraph.add_run(text)
    run.bold = bold
    run.font.size = Pt(size)


def _add_table(doc: Document, headers: list[str], rows: list[list[str]],
               widths: list[float] | None = None) -> None:
    """Thêm bảng có header tô màu, font nhỏ, viền rõ ràng."""
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    header_cells = table.rows[0].cells
    for i, header in enumerate(headers):
        _set_cell_text(header_cells[i], header, bold=True, size=9)
        _set_cell_shading(header_cells[i], "D9E2F3")
    for row in rows:
        cells = table.add_row().cells
        for i, value in enumerate(row):
            _set_cell_text(cells[i], str(value), size=9)
    if widths:
        for row in table.rows:
            for i, width in enumerate(widths):
                row.cells[i].width = Cm(width)
    doc.add_paragraph()


def _add_code(doc: Document, text: str) -> None:
    """Thêm khối code monospace, nền xám nhạt."""
    paragraph = doc.add_paragraph()
    paragraph.paragraph_format.left_indent = Cm(0.4)
    paragraph.paragraph_format.space_before = Pt(2)
    paragraph.paragraph_format.space_after = Pt(2)
    p_pr = paragraph._p.get_or_add_pPr()
    p_pr.append(parse_xml(rf'<w:shd {nsdecls("w")} w:fill="F2F2F2"/>'))
    run = paragraph.add_run(text)
    run.font.name = "Consolas"
    run.font.size = Pt(8.5)
    run._element.rPr.rFonts.set(qn("w:eastAsia"), "Consolas")


def _add_bullets(doc: Document, items: list[str]) -> None:
    """Thêm danh sách bullet."""
    for item in items:
        doc.add_paragraph(item, style="List Bullet")


def _add_numbers(doc: Document, items: list[str]) -> None:
    """Thêm danh sách đánh số."""
    for item in items:
        doc.add_paragraph(item, style="List Number")


def _add_note(doc: Document, text: str) -> None:
    """Thêm đoạn ghi chú in nghiêng, màu xám."""
    paragraph = doc.add_paragraph()
    run = paragraph.add_run(text)
    run.italic = True
    run.font.size = Pt(9.5)
    run.font.color.rgb = MUTED


def _header_footer(section, title: str) -> None:
    """Thêm header/footer đơn giản."""
    header = section.header
    header_paragraph = header.paragraphs[0]
    header_paragraph.text = title
    header_paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    for run in header_paragraph.runs:
        run.font.size = Pt(8)
        run.font.color.rgb = MUTED

    footer = section.footer
    footer_paragraph = footer.paragraphs[0]
    footer_paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = footer_paragraph.add_run("Onboarding — Robust Face PAD for eKYC")
    run.font.size = Pt(8)
    run.font.color.rgb = MUTED


def _page_break(doc: Document) -> None:
    """Ngắt trang."""
    doc.add_page_break()


def build() -> Path:
    """Sinh file docx onboarding và trả về đường dẫn."""
    result = _load_json(RESULT_JSON)
    split = _load_json(SPLIT_JSON)
    live, spoof = _count_labels(TRAIN_LIST)

    counts = split.get("meta", {}).get("counts", {})
    train_count = counts.get("train", 0)
    val_count = counts.get("val", 0)
    test_count = counts.get("test", 0)

    doc = Document()

    # --- Cấu hình trang + font ---
    section = doc.sections[0]
    section.top_margin = Cm(2.0)
    section.bottom_margin = Cm(2.0)
    section.left_margin = Cm(2.2)
    section.right_margin = Cm(2.0)
    _header_footer(section, "Robust Face PAD for eKYC — Onboarding")

    normal = doc.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(10.5)
    normal.paragraph_format.space_after = Pt(4)

    for style_name in ("Heading 1", "Heading 2", "Heading 3"):
        style = doc.styles[style_name]
        style.font.name = "Calibri"
        style.font.color.rgb = ACCENT

    # --- Trang bìa ---
    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = title.add_run("ONBOARDING DỰ ÁN")
    run.bold = True
    run.font.size = Pt(20)
    run.font.color.rgb = ACCENT

    subtitle = doc.add_paragraph()
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = subtitle.add_run("Robust Face PAD for eKYC")
    run.bold = True
    run.font.size = Pt(28)
    run.font.color.rgb = ACCENT

    tagline = doc.add_paragraph()
    tagline.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = tagline.add_run("EfficientNet-B0 · Pipeline · Codebase · Small-data training")
    run.font.size = Pt(13)
    run.font.color.rgb = MUTED

    doc.add_paragraph()
    meta = doc.add_paragraph()
    meta.alignment = WD_ALIGN_PARAGRAPH.CENTER
    meta.add_run(
        "Tài liệu kỹ thuật nội bộ\n"
        "Phiên bản 1.0 — 2026-12-05\n"
        f"Smoke test: 500 ảnh · 5 epoch · {_fmt(result.get('runtime_seconds', 0), 2)} giây"
    )

    _add_note(
        doc,
        "Tài liệu này giải thích dự án đang chạy như thế nào và ghi lại một lần "
        "train thử thành công trên lượng nhỏ dữ liệu. Số liệu smoke test chỉ dùng "
        "để kiểm tra pipeline, KHÔNG dùng để kết luận chất lượng model.",
    )

    _page_break(doc)

    # --- Mục lục ---
    doc.add_heading("Mục lục", level=1)
    _add_numbers(
        doc,
        [
            "Mục tiêu tài liệu",
            "Bài toán và quy ước",
            "Sơ đồ pipeline",
            "Cấu trúc codebase",
            "Luồng train chi tiết",
            "Data contract và config",
            "Walkthrough train 500 ảnh",
            "Cách đọc code",
            "Scale lên full dataset",
            "Debug checklist",
            "Học gì tiếp theo",
            "Glossary",
        ],
    )

    _page_break(doc)

    # --- 1. Mục tiêu ---
    doc.add_heading("1. Mục tiêu tài liệu", level=1)
    doc.add_paragraph(
        "Sau khi đọc xong tài liệu này, bạn cần nắm được:"
    )
    _add_bullets(
        doc,
        [
            "Bài toán PAD cho eKYC là gì, input/output và metric nào quan trọng.",
            "Dữ liệu đi qua những bước nào từ ảnh thô đến checkpoint.",
            "Mỗi module trong src/ và experiments/ chịu trách nhiệm gì.",
            "Cách chạy một thí nghiệm nhỏ để kiểm tra pipeline trước khi train lớn.",
            "Cách đọc kết quả, checkpoint, split và log.",
            "Cách scale từ 500 ảnh lên full dataset.",
        ],
    )
    doc.add_paragraph(
        "Nguyên tắc học: hiểu luồng trước, chỉnh code sau. Khi một con số chưa rõ, "
        "truy ngược về file JSON/CSV tương ứng trong results/, không đoán."
    )

    # --- 2. Bài toán ---
    doc.add_heading("2. Bài toán và quy ước", level=1)
    doc.add_paragraph(
        "Hệ thống nhận một ảnh khuôn mặt và trả về xác suất ảnh đó là spoof "
        "(giả mạo) hay bona_fide (người thật). Đây là bài toán phân loại nhị phân "
        "với một logit đầu ra; xác suất = sigmoid(logit)."
    )
    _add_table(
        doc,
        ["Hạng mục", "Quy ước"],
        [
            ["Nhãn", "0 = bona_fide (live), 1 = spoof"],
            ["Metric positive", "spoof"],
            ["Model", "EfficientNet-B0, 1 logit, ~4.0M tham số"],
            ["Loss", "BCEWithLogitsLoss"],
            ["Input", "224×224, normalize ImageNet"],
            ["Threshold mặc định", "0.5"],
            ["Dataset", "CelebA-Spoof mirror HuggingFace"],
            ["Split", "image-level (mirror không có subject ID thật)"],
            ["Seed mặc định", "123"],
        ],
        widths=[4.5, 11.5],
    )
    doc.add_paragraph("Các metric chính:")
    _add_bullets(
        doc,
        [
            "F1: cân bằng precision/recall tại threshold đang xét.",
            "ROC-AUC: khả năng xếp hạng, không phụ thuộc threshold.",
            "APCER: tỉ lệ spoof bị gọi là live (bỏ lọt).",
            "BPCER: tỉ lệ live bị gọi là spoof (làm phiền người thật).",
            "ACER: trung bình APCER và BPCER.",
        ],
    )
    _add_note(
        doc,
        "Vì split là image-level, không được claim 'subject-disjoint', "
        "'unseen identity' hay 'unseen-person generalization'.",
    )

    _page_break(doc)

    # --- 3. Pipeline ---
    doc.add_heading("3. Sơ đồ pipeline", level=1)
    doc.add_paragraph(
        "Luồng dữ liệu tổng quát từ dataset đến kết quả:"
    )
    _add_code(
        doc,
        "\n".join(
            [
                "CelebA-Spoof (HuggingFace mirror)",
                "        │  scripts/download_dataset.py  /  scripts/download_celeba_full.py",
                "        ▼",
                "data/raw/<dataset>/SpoofingData/ + train_list.txt",
                "        │  src/data.py: discover_dataset → load_metadata → build_samples",
                "        ▼",
                "Sample(path, label, subject_id)",
                "        │  src/data.py: create_splits / load_splits",
                "        ▼",
                "data/splits/<dataset>_seed123_subject_disjoint.json",
                "        │  src/dataset.py + src/transforms.py",
                "        ▼",
                "Tensor (B, 3, 224, 224)",
                "        │  src/model.py: EfficientNet-B0",
                "        ▼",
                "logit → sigmoid → P(spoof)",
                "        │  src/train.py + experiments/_common.py",
                "        ▼",
                "checkpoint + results/raw/<experiment_id>.json/.csv",
                "        │  src/evaluate.py + src/metrics.py",
                "        ▼",
                "F1 / ROC-AUC / PR-AUC / APCER / BPCER / ACER",
            ]
        ),
    )

    doc.add_paragraph("Bảng trách nhiệm từng khối:")
    _add_table(
        doc,
        ["Bước", "File chính", "Việc xảy ra"],
        [
            ["Cấu hình", "src/config.py", "Đọc YAML, validate section/bắt buộc"],
            ["Dữ liệu", "src/data.py", "Tìm annotation, đọc metadata, tạo/load split"],
            ["Dataset", "src/dataset.py", "PyTorch Dataset trả {image, label, path}"],
            ["Tiền xử lý", "src/transforms.py", "Resize, flip (train), tensor, normalize"],
            ["Model", "src/model.py", "EfficientNet-B0, thay classifier → 1 logit"],
            ["Train", "src/train.py", "Vòng lặp epoch, optimizer, checkpoint"],
            ["Điều phối", "experiments/_common.py", "Nối toàn bộ pipeline train + eval"],
            ["Entry point", "experiments/train_baseline.py", "CLI cho E01 baseline"],
            ["Đánh giá", "src/evaluate.py, src/metrics.py", "Predict, threshold, metric"],
            ["Báo cáo", "results/raw/*.json/.csv", "Artifact để tra cứu/tái lập"],
        ],
        widths=[2.8, 5.0, 8.2],
    )

    _page_break(doc)

    # --- 4. Codebase ---
    doc.add_heading("4. Cấu trúc codebase", level=1)
    _add_table(
        doc,
        ["Thư mục", "Nội dung", "Khi nào mở"],
        [
            ["configs/", "YAML cho training, degradation, robustness, smoke test", "Khi đổi hyperparameter/dataset"],
            ["src/", "14 module lõi: data, model, train, evaluate, metrics, ...", "Khi cần hiểu logic"],
            ["experiments/", "Entry point chạy thí nghiệm", "Khi chạy train/eval"],
            ["scripts/", "Tải data, check_data, threshold, report, camera demo", "Khi chuẩn bị data/vận hành"],
            ["tests/", "Unit/smoke test", "Trước/sau khi sửa code"],
            ["results/", "raw, tables, figures, thresholds, multiseed, logs", "Khi đọc kết quả"],
        ],
        widths=[3.0, 8.5, 4.5],
    )
    doc.add_paragraph("Các file quan trọng nhất:")
    _add_bullets(
        doc,
        [
            "src/config.py — schema config và validate.",
            "src/data.py — contract dataset, split, fingerprint.",
            "src/dataset.py — PyTorch Dataset.",
            "src/transforms.py — preprocessing train/eval.",
            "src/model.py — EfficientNet-B0.",
            "src/train.py — train loop.",
            "src/evaluate.py + src/metrics.py — evaluation.",
            "experiments/_common.py — orchestration.",
            "experiments/train_baseline.py — entry point E01.",
        ],
    )

    # --- 5. Luồng train ---
    doc.add_heading("5. Luồng train chi tiết", level=1)
    doc.add_heading("5.1. Nạp cấu hình", level=2)
    doc.add_paragraph(
        "experiments/train_baseline.py gọi src.config.load_config(). Config phải có "
        "các section: seed, dataset, split, model, training, loss, evaluation, device. "
        "Nếu thiếu hoặc sai kiểu, ConfigError được raise trước khi load data."
    )
    doc.add_heading("5.2. Nạp dữ liệu", level=2)
    doc.add_paragraph(
        "src/data.py tìm file annotation trong data/raw/<dataset>/, đọc từng dòng "
        "theo format '<path> <label>', chuẩn hóa thành Sample(path, label, subject_id). "
        "Label 0 giữ nguyên; label >= 1 được đổi thành 1 (spoof)."
    )
    doc.add_heading("5.3. Tạo/nạp split", level=2)
    doc.add_paragraph(
        "experiments/_common.py gọi _resolve_splits(). Nếu split.require_existing=false "
        "và file split chưa có, hệ thống tạo split mới và lưu JSON. Nếu file đã có, "
        "hệ thống load lại để mọi seed dùng cùng test set."
    )
    _add_note(
        doc,
        "Với thí nghiệm thật, luôn dùng split đã khóa và chạy scripts/check_data.py "
        "để so fingerprint. Smoke test được phép tạo split mới.",
    )
    doc.add_heading("5.4. Dataset + transform", level=2)
    doc.add_paragraph(
        "PADDataset nhận Sample + transform. Train transform có RandomHorizontalFlip; "
        "eval transform không có augmentation ngẫu nhiên. Cả hai resize 224, ToTensor, "
        "normalize ImageNet."
    )
    doc.add_heading("5.5. Model + loss + optimizer", level=2)
    doc.add_paragraph(
        "build_model('efficientnet_b0', num_classes=1, pretrained=False) tạo "
        "EfficientNet-B0 và thay classifier bằng Dropout + Linear(1). "
        "Optimizer Adam(lr=1e-4, weight_decay=1e-5); loss BCEWithLogitsLoss."
    )
    doc.add_heading("5.6. Train loop + checkpoint", level=2)
    doc.add_paragraph(
        "src/train.py chạy từng epoch: train → val_loss → nếu val_loss tốt hơn best "
        "thì lưu checkpoint. Cuối cùng load lại checkpoint tốt nhất để eval test."
    )
    doc.add_heading("5.7. Evaluate + artifact", level=2)
    doc.add_paragraph(
        "src/evaluate.py chạy model trên test loader, lấy sigmoid(logit), áp threshold, "
        "tính metric. Kết quả ghi JSON/CSV vào results/raw/, checkpoint vào "
        "results/checkpoints/, log vào results/raw/<experiment_id>.log."
    )

    _page_break(doc)

    # --- 6. Data contract ---
    doc.add_heading("6. Data contract và config", level=1)
    doc.add_heading("6.1. Annotation format", level=2)
    _add_code(doc, "000000.jpg 0\n000001.jpg 1\n000002.jpg 1\n...")
    doc.add_paragraph(
        "Dòng đầu là đường dẫn tương đối tới ảnh, dòng thứ hai là nhãn. "
        "File mặc định là train_list.txt trong root dataset."
    )
    doc.add_heading("6.2. Config smoke test", level=2)
    _add_code(
        doc,
        "\n".join(
            [
                "experiment_id: E01_smoke_efficientnet_seed123",
                "seed: 123",
                "dataset: {name: celeba_spoof, root: data/raw/celeba_spoof}",
                "split: {strategy: subject_disjoint, seed: 123, require_existing: false}",
                "model: {name: efficientnet_b0, image_size: 224, pretrained: false, dropout_rate: 0.2}",
                "training: {epochs: 5, batch_size: 16, learning_rate: 0.001, num_workers: 0}",
                "loss: {name: bce_with_logits, use_pos_weight: false}",
                "evaluation: {threshold: 0.5}",
                "device: {name: auto}",
            ]
        ),
    )
    doc.add_heading("6.3. Kết quả JSON", level=2)
    doc.add_paragraph(
        "Mỗi lần chạy ghi một JSON gồm: experiment_id, seed, dataset, model, "
        "training_mode, threshold, metric (accuracy, precision, recall, F1, "
        "ROC-AUC, PR-AUC, APCER, BPCER, ACER), runtime, parameter_count, "
        "model_size_mb, environment và train_history."
    )
    doc.add_heading("6.4. Split JSON", level=2)
    doc.add_paragraph(
        "Split JSON chứa meta (seed, strategy, counts, fingerprint) và danh sách "
        "sample cho train/val/test. Fingerprint dùng để phát hiện split bị lệch "
        "giữa các máy."
    )

    _page_break(doc)

    # --- 7. Smoke run ---
    doc.add_heading("7. Walkthrough train 500 ảnh", level=1)
    doc.add_paragraph(
        "Mục tiêu của smoke test: chứng minh pipeline chạy end-to-end, không phải "
        "đánh giá chất lượng model. Dữ liệu nhỏ + 5 epoch nên metric rất nhiễu."
    )
    doc.add_heading("7.1. Chuẩn bị dữ liệu", level=2)
    _add_code(doc, "python -m scripts.download_dataset --max 500")
    doc.add_paragraph(
        f"Kết quả: {live + spoof} ảnh (live={live}, spoof={spoof}) trong "
        "data/raw/celeba_spoof/, kèm train_list.txt."
    )
    doc.add_heading("7.2. Chạy train", level=2)
    _add_code(doc, "python -m experiments.train_baseline --config configs/smoke_efficientnet.yaml")
    doc.add_paragraph(
        f"Split tạo ra: train={train_count}, val={val_count}, test={test_count}. "
        f"Model: EfficientNet-B0, {result.get('parameter_count', 0):,} tham số, "
        f"{_fmt(result.get('model_size_mb', 0), 2)} MB."
    )

    history = result.get("train_history", [])
    if history:
        doc.add_heading("7.3. Training history", level=2)
        rows = [
            [
                str(item.get("epoch", "")),
                _fmt(item.get("train_loss")),
                _fmt(item.get("val_loss")),
            ]
            for item in history
        ]
        _add_table(doc, ["Epoch", "Train loss", "Val loss"], rows, widths=[3, 5, 5])
        doc.add_paragraph(
            "Checkpoint được chọn theo val_loss tốt nhất, không phải epoch cuối. "
            "Đây là lý do cần tách train/val/test rõ ràng."
        )

    doc.add_heading("7.4. Kết quả test", level=2)
    rows = [
        ["F1", _fmt(result.get("f1"))],
        ["ROC-AUC", _fmt(result.get("roc_auc"))],
        ["PR-AUC", _fmt(result.get("pr_auc"))],
        ["APCER", _fmt(result.get("apcer"))],
        ["BPCER", _fmt(result.get("bpcer"))],
        ["ACER", _fmt(result.get("acer"))],
        ["Accuracy", _fmt(result.get("accuracy"))],
        ["Runtime", f"{_fmt(result.get('runtime_seconds', 0), 2)} giây"],
    ]
    _add_table(doc, ["Metric", "Giá trị"], rows, widths=[5, 6])
    doc.add_paragraph(
        "Đọc kết quả này rất cẩn thận: F1 cao nhưng ROC-AUC chỉ 0.66 và BPCER rất cao "
        "nghĩa là model đang thiên về dự đoán spoof. Với 350 ảnh train và 5 epoch, "
        "đây là hành vi bình thường; không được dùng để kết luận model tốt/xấu."
    )
    _add_note(
        doc,
        "Smoke test chỉ trả lời câu hỏi: code có chạy đúng pipeline không? "
        "Muốn đánh giá model, cần full dataset, nhiều epoch và 5 seed.",
    )

    doc.add_heading("7.5. Artifact sinh ra", level=2)
    _add_bullets(
        doc,
        [
            "results/checkpoints/E01_smoke_efficientnet_seed123.pt — checkpoint tốt nhất.",
            "results/raw/E01_smoke_efficientnet_seed123.json — metric + history + environment.",
            "results/raw/E01_smoke_efficientnet_seed123.csv — bản CSV để mở Excel.",
            "results/raw/E01_smoke_efficientnet_seed123.log — log train.",
            "data/splits/celeba_spoof_seed123_subject_disjoint.json — split dùng lại.",
        ],
    )

    _page_break(doc)

    # --- 8. Đọc code ---
    doc.add_heading("8. Cách đọc code", level=1)
    doc.add_paragraph(
        "Đọc theo đúng thứ tự dưới đây để không bị rối:"
    )
    _add_numbers(
        doc,
        [
            "src/config.py — config schema và validate.",
            "src/data.py — dataset contract, metadata, split, fingerprint.",
            "src/dataset.py — PyTorch Dataset.",
            "src/transforms.py — preprocessing.",
            "src/model.py — EfficientNet-B0.",
            "src/train.py — train loop.",
            "src/evaluate.py + src/metrics.py — evaluation.",
            "experiments/_common.py — orchestration.",
            "experiments/train_baseline.py — entry point.",
            "scripts/download_dataset.py — data ingestion.",
        ],
    )
    doc.add_paragraph(
        "Khi đọc một hàm, trả lời 3 câu: input là gì, output là gì, ai gọi nó? "
        "Nếu chưa trả lời được, mở file gọi nó trước."
    )

    # --- 9. Scale ---
    doc.add_heading("9. Scale lên full dataset", level=1)
    _add_bullets(
        doc,
        [
            "Tải full: python -m scripts.download_celeba_full",
            "Kiểm tra: python -m scripts.check_data",
            "Train baseline: python -m experiments.train_baseline --config configs/full_clean.yaml --seed 123",
            "Train robust: python -m experiments.train_robust --config configs/full_clean.yaml --robustness configs/robustness.yaml --seed 123",
            "Chọn threshold trên validation: python -m experiments.select_threshold ...",
            "Eval frozen: python -m scripts.run_frozen_eval --seed 123 --tag baseline",
            "Tổng hợp 5 seed: python -m scripts.multi_seed_report --seeds 123 456 789 101 202",
        ],
    )
    doc.add_paragraph(
        "Full dataset cần ~20GB+ dung lượng và train lâu hơn nhiều. "
        "Smoke test chỉ dùng để kiểm tra code trước khi tốn thời gian."
    )

    # --- 10. Debug ---
    doc.add_heading("10. Debug checklist", level=1)
    _add_table(
        doc,
        ["Lỗi", "Nguyên nhân thường gặp", "Cách xử lý"],
        [
            ["ModuleNotFoundError", "Chạy trực tiếp file .py", "Dùng python -m experiments.X"],
            ["UnicodeEncodeError", "Console Windows cp1252", "Đã fix bằng reconfigure UTF-8 trong src/utils.py"],
            ["CUDA out of memory", "Batch/model quá lớn", "Giảm training.batch_size"],
            ["check_data mismatch", "Split fingerprint lệch", "Không train; kiểm tra data/splits"],
            ["Checkpoint mismatch", "Config model khác checkpoint", "Dùng đúng model.name khi load"],
            ["Metric lạ", "Threshold/data split", "Đọc JSON, kiểm tra threshold và test set"],
            ["Model đoán 1 lớp", "Data lệch, lr/epochs", "Kiểm tra class balance, tăng epoch, giảm lr"],
        ],
        widths=[4.0, 6.0, 6.0],
    )

    # --- 11. Học gì ---
    doc.add_heading("11. Học gì tiếp theo", level=1)
    _add_bullets(
        doc,
        [
            "Data engineering: đọc và validate dataset, split, fingerprint.",
            "Training: thử batch size, learning rate, epochs trên smoke test.",
            "Evaluation: tính lại F1/ACER từ predictions, vẽ confusion matrix.",
            "Reproducibility: chạy lại cùng seed, so sánh JSON.",
            "Inference: đo latency CPU/GPU, thử camera demo.",
            "MLOps: thêm log, report, CI test.",
        ],
    )
    doc.add_paragraph("Bài tập gợi ý:")
    _add_numbers(
        doc,
        [
            "Mở 20 ảnh trong data/raw/celeba_spoof/SpoofingData và đối chiếu nhãn.",
            "Chạy smoke test 1 epoch và 5 epoch; so sánh loss/metric.",
            "Đổi batch_size 8/16/32; đo runtime và VRAM.",
            "Tự tính lại F1 từ file predictions (sau khi train xong).",
            "Chạy eval_degradation_grid trên smoke checkpoint để xem pipeline eval.",
            "Đo latency của EfficientNet-B0 trên CPU và GPU.",
        ],
    )

    # --- 12. Glossary ---
    doc.add_heading("12. Glossary", level=1)
    _add_table(
        doc,
        ["Thuật ngữ", "Nghĩa"],
        [
            ["bona_fide / live", "Người thật, không phải ảnh giả mạo"],
            ["spoof", "Ảnh/video giả mạo (in ảnh, màn hình, mặt nạ, ...)"],
            ["PAD", "Presentation Attack Detection"],
            ["APCER", "Tỉ lệ spoof bị gọi là live"],
            ["BPCER", "Tỉ lệ live bị gọi là spoof"],
            ["ACER", "Trung bình APCER và BPCER"],
            ["ROC-AUC", "Khả năng xếp hạng trên mọi threshold"],
            ["PR-AUC", "Diện tích precision-recall"],
            ["checkpoint", "File trọng số model (.pt)"],
            ["split", "Chia train/val/test"],
            ["fingerprint", "Hash kiểm tra split không đổi"],
            ["logit", "Đầu ra thô trước sigmoid"],
            ["threshold", "Ngưỡng quyết định spoof/live"],
        ],
        widths=[4.5, 11.0],
    )

    doc.add_paragraph()
    _add_note(
        doc,
        "Hết tài liệu. Nếu có điểm nào chưa rõ, ưu tiên mở code và file kết quả "
        "tương ứng thay vì suy đoán.",
    )

    doc.save(OUTPUT)
    return OUTPUT


if __name__ == "__main__":
    path = build()
    print(f"Đã tạo: {path.resolve()}")
