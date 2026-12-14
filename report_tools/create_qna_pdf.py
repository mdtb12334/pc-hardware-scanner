from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import (
    HRFlowable,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
)


ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "docs" / "CAU_HOI_CHUONG_TRINH.pdf"


def header_footer(canvas: Canvas, doc) -> None:
    canvas.saveState()
    width, height = A4
    canvas.setFillColor(colors.HexColor("#092f2b"))
    canvas.rect(0, height - 0.8 * cm, width, 0.8 * cm, fill=1, stroke=0)
    canvas.setFont("Arial", 8)
    canvas.setFillColor(colors.HexColor("#667875"))
    canvas.drawString(2 * cm, 1.2 * cm, "PC Hardware Scanner - cau hoi chuong trinh")
    canvas.drawRightString(width - 2 * cm, 1.2 * cm, f"Trang {doc.page}")
    canvas.restoreState()


def main() -> None:
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)

    pdfmetrics.registerFont(TTFont("Arial", r"C:\Windows\Fonts\arial.ttf"))
    pdfmetrics.registerFont(TTFont("Arial-Bold", r"C:\Windows\Fonts\arialbd.ttf"))

    styles = getSampleStyleSheet()
    styles["Title"].fontName = "Arial-Bold"
    styles["Title"].alignment = TA_CENTER
    styles["Title"].textColor = colors.HexColor("#092f2b")
    styles["Heading2"].fontName = "Arial-Bold"
    styles["Heading2"].textColor = colors.HexColor("#10483f")

    body = ParagraphStyle(
        "VietnameseBody",
        parent=styles["BodyText"],
        fontName="Arial",
        fontSize=10,
        leading=15,
        spaceAfter=7,
    )
    question = ParagraphStyle(
        "Question",
        parent=body,
        fontName="Arial-Bold",
        textColor=colors.HexColor("#10483f"),
        spaceBefore=8,
    )
    code = ParagraphStyle(
        "Code",
        parent=body,
        fontName="Arial",
        fontSize=8.5,
        leading=12,
        leftIndent=10,
        rightIndent=10,
        borderColor=colors.HexColor("#dce7df"),
        borderWidth=0.5,
        borderPadding=8,
        backColor=colors.HexColor("#f3f7f4"),
    )

    doc = SimpleDocTemplate(
        str(OUTPUT),
        pagesize=A4,
        rightMargin=2 * cm,
        leftMargin=2 * cm,
        topMargin=1.8 * cm,
        bottomMargin=1.8 * cm,
        title="Cau hoi chuong trinh PC Hardware Scanner",
        author="Copilot",
    )

    content = []
    content.append(Paragraph("CÂU HỎI VÀ TRẢ LỜI VỀ CHƯƠNG TRÌNH", styles["Title"]))
    content.append(Spacer(1, 0.25 * cm))
    content.append(Paragraph("PC Hardware Scanner", styles["Heading2"]))
    content.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#b9ed65")))
    content.append(Spacer(1, 0.25 * cm))
    content.append(Paragraph(
        "<b>Phạm vi:</b> Tài liệu này trả lời các câu hỏi xoay quanh cấu hình CORS "
        "tại dòng 89 của <b>server.py</b>. Đây là giả định thực tế của yêu cầu "
        "<b>“dòng 89”</b>; nếu bạn muốn câu hỏi theo dòng hoặc hàm khác, "
        "hãy thay file/dòng trước khi xuất lại.",
        body,
    ))

    qa = [
        (
            "1. Chương trình này làm gì?",
            "PC Hardware Scanner nhận ảnh tem linh kiện, tiền xử lý ảnh, đọc chữ bằng RapidOCR, "
            "chuẩn hóa và lọc mã bằng Regex/RapidFuzz, tra kho <b>kho.json</b>, rồi tìm web khi "
            "không có trong kho.",
        ),
        (
            "2. Nguồn vào và nguồn ra của hệ thống là gì?",
            "Nguồn vào là ảnh JPEG, PNG hoặc WEBP tải lên qua <b>POST /predict</b>. "
            "Nguồn ra là JSON gồm OCR thô, mã linh kiện, tên gọi, công dụng, thông số "
            "và link Google/nguồn web dự phòng.",
        ),
        (
            "3. app = FastAPI(...) ở server.py làm gì?",
            "Dòng khởi tạo tạo đối tượng ứng dụng FastAPI và đặt tiêu đề hiển thị "
            "trong tài liệu API/OpenAPI.",
        ),
        (
            "4. app.add_middleware(CORS...) nằm ở đâu?",
            "Tại <b>server.py dòng 89–94</b>, middleware CORS được gắn vào ứng dụng để "
            "kiểm soát request cross-origin.",
        ),
        (
            "5. CORSMiddleware dùng để làm gì?",
            "CORS quyết định frontend ở tên miền khác có được gọi API không. "
            "Middleware chấp nhận origin, method và header theo cấu hình.",
        ),
        (
            "6. _lay_allowed_origins() trả về gì?",
            "Hàm đọc biến môi trường <b>ALLOWED_ORIGINS</b>. Nếu trống hoặc bằng <b>*</b>, "
            "hàm trả <b>[\"*\"]</b>. Nếu có danh sách origin cách nhau bằng dấu phẩy, "
            "hàm tạo danh sách origin đã bỏ khoảng trắng.",
        ),
        (
            "7. allow_origins=[\"*\"] có nghĩa là gì?",
            "Đây là cấu hình mặc định cho phép mọi origin gọi API. Vì vậy hệ thống "
            "dễ tích hợp public nhưng không nên dùng wildcard nếu triển khai yêu cầu "
            "phân quyền chặt.",
        ),
        (
            "8. allow_methods=[\"GET\", \"POST\", \"OPTIONS\"] nghĩa là gì?",
            "Server chỉ khai báo rõ ba method này qua CORS. Giao diện chủ yếu dùng "
            "<b>GET /health</b>, <b>GET /</b> và <b>POST /predict</b>; OPTIONS dùng "
            "cho preflight của trình duyệt.",
        ),
        (
            "9. allow_headers=[\"*\"] nghĩa là gì?",
            "Cho phép header request trong danh sách CORS wildcard, ví dụ header "
            "form-data do trình duyệt quản lý. Đây không phải in ra secret.",
        ),
        (
            "10. ALLOWED_ORIGINS nên đặt như thế nào trên Render?",
            "Ví dụ: <b>https://ten-app.onrender.com</b>, hoặc danh sách origin cách nhau "
            "bằng dấu phẩy. Không ghi URL/token bí mật trong mã nguồn.",
        ),
        (
            "11. Tại sao dùng asyncio.Semaphore(1)?",
            "Chương trình giới hạn một tác vụ OCR cùng lúc để giảm áp lực RAM/CPU "
            "trên gói Render 512MB.",
        ),
        (
            "12. run_in_threadpool(doc_chu, image_bytes) làm gì?",
            "Chạy hàm OCR đồng bộ trong thread pool, tránh chặn event loop bất đồng bộ "
            "của FastAPI.",
        ),
        (
            "13. Endpoint /predict xử lý lỗi thế nào?",
            "Ảnh trống/sai định dạng trả 400; dung lượng/quá pixels trả 413; OCR engine "
            "không nạp được trả 503; dữ liệu không hợp lệ trả 400; lỗi hệ thống không "
            "xác định trả 500.",
        ),
        (
            "14. Khi nào tra web thay cho kho?",
            "Sau khi OCR và lấy mã, server tra <b>tra_cuu(ma)</b>. Nếu không có trong "
            "<b>kho.json</b>, server gọi <b>tim_thong_tin_web()</b> và tạo Google Search.",
        ),
        (
            "15. Điểm nào cần lưu ý khi bảo vệ trước bảo mật CORS?",
            "Wildcard là trạng thái mặc định của code hiện tại. Với ứng dụng công khai "
            "có thể giữ wildcard, nhưng nếu cần giới hạn origin, đặt "
            "<b>ALLOWED_ORIGINS</b> đúng tên miền frontend.",
        ),
    ]

    for title, answer in qa:
        content.append(Paragraph(title, question))
        content.append(Paragraph(answer, body))
        content.append(Spacer(1, 0.12 * cm))

    content.append(PageBreak())
    content.append(Paragraph("Trích dẫn nguồn code", styles["Heading2"]))
    source_blocks = [
        ("server.py dòng 50–54", "def _lay_allowed_origins(): raw = os.environ.get(\"ALLOWED_ORIGINS\", \"*\").strip()"),
        ("server.py dòng 88–94", "app.add_middleware(CORS..., allow_origins=_lay_allowed_origins(), allow_methods=[...])"),
        ("server.py dòng 38", "_OCR_SEMAPHORE = asyncio.Semaphore(1)"),
        ("server.py dòng 216", "await run_in_threadpool(doc_chu, image_bytes)"),
        ("server.py dòng 230–235", "Nếu kho không có, gọi tim_thong_tin_web và tạo link Google."),
        ("README.md dòng 35–38", "ALLOWED_ORIGINS mặc định *; MAX_IMAGE_SIZE_MB mặc định 8."),
    ]
    for location, snippet in source_blocks:
        content.append(Paragraph(location, question))
        content.append(Paragraph(snippet, code))

    content.append(Spacer(1, 0.3 * cm))
    content.append(Paragraph(
        "<b>Lưu ý về tài liệu:</b> Không ghi giá trị API key/token/mật khẩu. "
        "PDF dựa trên code hiện tại và README; không suy đoán kết quả OCR không có ảnh thực.",
        body,
    ))

    doc.build(content, onFirstPage=header_footer, onLaterPages=header_footer)
    print(OUTPUT)


if __name__ == "__main__":
    main()
