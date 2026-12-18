"""Synthetic (fictional) medical documents rendered at test time. No real patient data."""
import io

from PIL import Image, ImageDraw, ImageFilter, ImageFont

PRESCRIPTION = [
    "CITY GENERAL HOSPITAL - OPD PRESCRIPTION",
    "Patient Name: Ravi Kumar   Age: 52   Sex: M",
    "Date: 12/03/2025",
    "K/c/o Hypertension, Diabetes",
    "Allergies: Penicillin",
    "BP 150/96 mmHg   Pulse 88",
    "Rx",
    "Tab. Metfornin 500 mg  1-0-1",
    "Tab. Amlodipine 5 mg  0-0-1",
    "Dr. A. Fictional, MBBS",
]


def _font(size: int):
    for name in ("arial.ttf", "C:/Windows/Fonts/arial.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def render(lines=PRESCRIPTION, width=1400, size=34) -> Image.Image:
    font = _font(size)
    height = 120 + len(lines) * (size + 26)
    image = Image.new("L", (width, height), 250)
    draw = ImageDraw.Draw(image)
    for i, line in enumerate(lines):
        draw.text((70, 60 + i * (size + 26)), line, fill=20, font=font)
    return image


def encode(image: Image.Image, fmt="PNG") -> bytes:
    buffer = io.BytesIO()
    image.convert("RGB" if fmt == "JPEG" else "L").save(buffer, fmt, quality=90)
    return buffer.getvalue()


def prescription_png() -> bytes:
    return encode(render())


def skewed_jpeg(angle=4.0) -> bytes:
    return encode(render().rotate(angle, expand=True, fillcolor=250), "JPEG")


def upside_down_png() -> bytes:
    return encode(render().rotate(180, expand=True, fillcolor=250))


def blurred_png(radius=9) -> bytes:
    return encode(render().filter(ImageFilter.GaussianBlur(radius)))


def text_pdf() -> bytes:
    import pymupdf as fitz
    document = fitz.open()
    page = document.new_page()
    y = 72
    for line in ["DISCHARGE SUMMARY (fictional)", "Patient Name: Sita Devi", "Date: 05/01/2025",
                 "Known case of Asthma", "Medications: Salbutamol inhaler, Montelukast 10 mg",
                 "SpO2 93% on admission", "Allergies: NKDA"]:
        page.insert_text((72, y), line, fontsize=12)
        y += 22
    data = document.tobytes()
    document.close()
    return data


def scanned_pdf() -> bytes:
    import pymupdf as fitz
    document = fitz.open()
    page = document.new_page(width=700, height=500)
    page.insert_image(page.rect, stream=prescription_png())
    data = document.tobytes()
    document.close()
    return data


def many_page_pdf(pages=6) -> bytes:
    import pymupdf as fitz
    document = fitz.open()
    for _ in range(pages):
        document.new_page().insert_text((72, 72), "Fictional page of a long report.")
    data = document.tobytes()
    document.close()
    return data
