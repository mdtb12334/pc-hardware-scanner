import os
from pathlib import Path
import re

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    HRFlowable,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
)


ROOT = Path(__file__).resolve().parent.parent
MARKDOWN = ROOT / "docs" / "BAO_CAO_5_CHUONG.md"
OUTPUT = ROOT / "docs" / "BAO_CAO_CHI_TIET_PC_HARDWARE_SCANNER.pdf"


def escape_reportlab(text: str) -> str:
    text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    text = re.sub(r"`([^`]+)`", r"<font name='Consolas'><b>\1</b></font>", text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", text)
    return text


def header_footer(canvas, doc) -> None:
    canvas.saveState()
    width, height = A4
    canvas.setFillColor(colors.HexColor("#092f2b"))
    canvas.rect(0, height - 0.8 * cm, width, 0.8 * cm, fill=1, stroke=0)
    canvas.setFont("Arial", 8)
    canvas.setFillColor(colors.HexColor("#667875"))
    canvas.drawString(2 * cm, 1.15 * cm, "BAO CAO CHI TIET - PC Hardware Scanner")
    canvas.drawRightString(width - 2 * cm, 1.15 * cm, f"Trang {doc.page}")
    canvas.restoreState()


def main() -> None:
    if not MARKDOWN.is_file():
        raise FileNotFoundError(f"Không tìm thấy: {MARKDOWN}")

    font_dir = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
    regular_font = font_dir / "arial.ttf"
    bold_font = font_dir / "arialbd.ttf"
    mono_font = font_dir / "consola.ttf"
    if not all(path.is_file() for path in (regular_font, bold_font, mono_font)):
        try:
            from matplotlib import get_data_path
            mpl_fonts = Path(get_data_path()) / "fonts" / "ttf"
            regular_font = mpl_fonts / "DejaVuSans.ttf"
            bold_font = mpl_fonts / "DejaVuSans-Bold.ttf"
            mono_font = mpl_fonts / "DejaVuSansMono.ttf"
        except Exception:
            regular_font = bold_font = mono_font = Path()
    if regular_font.is_file() and bold_font.is_file():
        pdfmetrics.registerFont(TTFont("Arial", str(regular_font)))
        pdfmetrics.registerFont(TTFont("Arial-Bold", str(bold_font)))
    if mono_font.is_file():
        pdfmetrics.registerFont(TTFont("Consolas", str(mono_font)))

    styles = getSampleStyleSheet()
    title = ParagraphStyle(
        "TitleVN",
        parent=styles["Title"],
        fontName="Arial-Bold",
        fontSize=21,
        leading=26,
        alignment=TA_CENTER,
        textColor=colors.HexColor("#092f2b"),
        spaceAfter=12,
    )
    subtitle = ParagraphStyle(
        "SubtitleVN",
        parent=styles["Normal"],
        fontName="Arial",
        fontSize=11,
        leading=16,
        alignment=TA_CENTER,
        textColor=colors.HexColor("#667875"),
        spaceAfter=12,
    )
    h1 = ParagraphStyle(
        "H1VN",
        parent=styles["Heading1"],
        fontName="Arial-Bold",
        fontSize=15,
        leading=20,
        textColor=colors.HexColor("#092f2b"),
        spaceBefore=10,
        spaceAfter=8,
        keepWithNext=True,
    )
    h2 = ParagraphStyle(
        "H2VN",
        parent=styles["Heading2"],
        fontName="Arial-Bold",
        fontSize=11.5,
        leading=16,
        textColor=colors.HexColor("#10483f"),
        spaceBefore=8,
        spaceAfter=5,
        keepWithNext=True,
    )
    body = ParagraphStyle(
        "BodyVN",
        parent=styles["BodyText"],
        fontName="Arial",
        fontSize=9.2,
        leading=14,
        textColor=colors.HexColor("#142a28"),
        spaceAfter=5,
    )
    bullet = ParagraphStyle(
        "BulletVN",
        parent=body,
        leftIndent=14,
        firstLineIndent=-7,
        bulletIndent=0,
        spaceAfter=3,
    )
    code = ParagraphStyle(
        "CodeVN",
        parent=body,
        fontName="Consolas",
        fontSize=7.2,
        leading=10,
        leftIndent=8,
        rightIndent=8,
        borderColor=colors.HexColor("#c8d9cf"),
        borderWidth=0.5,
        borderPadding=7,
        backColor=colors.HexColor("#f3f7f4"),
        spaceBefore=4,
        spaceAfter=7,
    )

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(
        str(OUTPUT),
        pagesize=A4,
        rightMargin=1.7 * cm,
        leftMargin=1.7 * cm,
        topMargin=1.65 * cm,
        bottomMargin=1.65 * cm,
        title="Báo cáo chi tiết PC Hardware Scanner",
        author="Nhóm sinh viên",
        subject="Nhập môn Công nghệ Thông tin - CSC00004",
    )

    content = []
    content.append(Spacer(1, 1.2 * cm))
    content.append(Paragraph("BÁO CÁO CHI TIẾT DỰ ÁN", title))
    content.append(Paragraph("PC Hardware Scanner", title))
    content.append(HRFlowable(width="70%", thickness=2, color=colors.HexColor("#b9ed65"), hAlign="CENTER"))
    content.append(Spacer(1, 0.35 * cm))
    content.append(Paragraph(
        "Nhập môn Công nghệ Thông tin - CSC00004<br/>"
        "Lớp 26C01 - Trường Đại học Khoa học Tự nhiên, ĐHQG-HCM",
        subtitle,
    ))
    content.append(Spacer(1, 0.25 * cm))
    content.append(Paragraph(
        "<b>Phạm vi tài liệu:</b> Phân tích code, cấu hình, test, README, CHANGELOG và git log "
        "của workspace <b>pc-hardware-scanner</b>. Các thông tin không được đo trực tiếp được "
        "ghi rõ là thiếu hoặc chưa xác minh.",
        body,
    ))
    content.append(Paragraph(
        "<b>Trạng thái kiểm tra mới nhất (14/12/2026):</b> Python 3.11.9; 14/14 unit test pass; "
        "/health trả HTTP 200. Bộ tổng hợp có 24 ảnh đã gán nhãn: Tesseract CER trung bình 0.0032, "
        "đọc đúng mã 20/24; partial match ≥90% là 23/24; pipeline ứng dụng khớp đúng 24/24 mã. "
        "F1 KWE ứng dụng là 0.3139 trong kịch bản OCR. Đây là benchmark ảnh tổng hợp, chưa chứng minh "
        "hiệu năng trên ảnh linh kiện chụp thật.",
        body,
    ))
    content.append(PageBreak())

    content.append(Paragraph("Mục lục nội dung", h1))
    sections = [
        "Chương 1 - Giới thiệu lĩnh vực và kiến trúc",
        "Chương 2 - OCR",
        "Chương 3 - KWE",
        "Chương 4 - Kết nối OCR và KWE trong application",
        "Chương 5 - Đánh giá thành viên",
    ]
    for item in sections:
        content.append(Paragraph(item, bullet))
    content.append(PageBreak())

    lines = MARKDOWN.read_text(encoding="utf-8").splitlines()
    in_code = False
    table_row_buffer = []

    def flush_table_rows():
        nonlocal table_row_buffer
        for row in table_row_buffer:
            content.append(Paragraph(row, body))
        table_row_buffer = []

    for raw in lines:
        line = raw.rstrip()
        if not line:
            flush_table_rows()
            continue

        if line.startswith("```"):
            flush_table_rows()
            in_code = not in_code
            continue

        if in_code:
            content.append(Paragraph(
                escape_reportlab(line).replace(" ", "&nbsp;"),
                code,
            ))
            continue

        if line.startswith("# "):
            flush_table_rows()
            content.append(Paragraph(escape_reportlab(line[2:].strip()), h1))
        elif line.startswith("## "):
            flush_table_rows()
            content.append(Paragraph(escape_reportlab(line[3:].strip()), h1))
        elif line.startswith("### "):
            flush_table_rows()
            content.append(Paragraph(escape_reportlab(line[4:].strip()), h2))
        elif line.startswith("|"):
            flush_table_rows() if False else None
            if re.match(r"^\|\s*:?-+", line):
                continue
            table_row_buffer.append("• " + escape_reportlab(line.strip("| ").replace("|", " | ")))
        elif line.startswith("- "):
            flush_table_rows()
            content.append(Paragraph("• " + escape_reportlab(line[2:].strip()), bullet))
        elif re.match(r"^\d+\.\s", line):
            flush_table_rows()
            content.append(Paragraph(escape_reportlab(line), bullet))
        else:
            flush_table_rows()
            content.append(Paragraph(escape_reportlab(line), body))

    flush_table_rows()

    content.append(PageBreak())
    content.append(Paragraph("Phụ lục: câu hỏi bảo vệ đồ án", h1))
    faq = [
        ("Dự án giải quyết vấn đề gì?", "Giảm thời gian tra cứu linh kiện bằng cách nhận diện nhãn ảnh và trả mã, tên, công dụng, thông số."),
        ("Pipeline hoạt động ra sao?", "Ảnh → tiền xử lý và OCR → chuẩn hóa/KWE → tra kho → fallback web → JSON FastAPI → giao diện PWA."),
        ("RapidOCR được nạp thế nào?", "Lazy singleton `_OCR_ENGINE`; lock threading; nạp một lần; semaphore giới hạn một tác vụ OCR."),
        ("Tại sao dùng Regex + RapidFuzz?", "Label linh kiện có mã/model/serial có cấu trúc; Regex tách cụm rõ ràng; RapidFuzz chịu sai OCR/lệch ký tự."),
        ("Kho dữ liệu chứa bao nhiêu dữ liệu?", "54 bản ghi chính, 136 alias; 190 mục chính/alias trước khi loại trùng."),
        ("Fallback web hoạt động khi nào?", "Chỉ khi tra_cuu trả None trong /predict; Google API hoặc DDGS được gọi và vẫn tạo URL Google."),
        ("Độ trễ tìm web bao nhiêu?", "Google 4 giây, DDGS backend 6 giây, DDGS tổng 7 giây; tầng thong_tin_web tổng 12 giây."),
        ("Giới hạn upload là gì?", "Định dạng JPG/PNG/WEBP; dung lượng mặc định 8MB; tối đa 25MP; cạnh dài OCR 1024px."),
        ("CORS hiện tại có an toàn không?", "ALLOWED_ORIGINS có thể cấu hình; mặc định `*` hiện còn wildcard."),
        ("Test hiện tại như thế nào?", "12 test pass, 0 fail trong 3.865 giây; `/health` HTTP 200."),
        ("Gói Render 512MB xử lý thế nào?", "Lazy OCR, semaphore=1, resize 1024px, giới hạn 25MP và giới hạn upload."),
        ("Điểm yếu lớn nhất?", "Kho 54 bản ghi còn nhỏ; OCR phụ thuộc chất lượng ảnh; thư viện chưa khóa phiên bản."),
        ("Hướng phát triển?", "Mở rộng kho, benchmark ảnh thật, test CI, crop/mờ/độ nghiêng, PWA offline và monitoring."),
    ]
    for question, answer in faq:
        content.append(Paragraph(question, h2))
        content.append(Paragraph(answer, body))

    content.append(Spacer(1, 0.3 * cm))
    content.append(HRFlowable(width="100%", thickness=0.5, color=colors.HexColor("#c8d9cf")))
    content.append(Paragraph(
        "Tài liệu được tạo từ dữ liệu trong docs/REPORT_DATA.md và code workspace "
        "pc-hardware-scanner. Không chèn API key, token hoặc mật khẩu.",
        body,
    ))

    doc.build(content, onFirstPage=header_footer, onLaterPages=header_footer)
    print(OUTPUT)


if __name__ == "__main__":
    main()
