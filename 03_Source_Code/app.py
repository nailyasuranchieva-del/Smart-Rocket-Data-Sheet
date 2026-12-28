import os 
import uuid
import sqlite3
import shutil
from io import BytesIO
from pathlib import Path

import requests
import streamlit as st
from dotenv import load_dotenv
from supabase import create_client
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont


# Load private Telegram settings from .env.
BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(Path(__file__).resolve().parent / ".env")

DB_PATH = BASE_DIR / "04_Database" / "LAUNCHCORE.db"
BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
CHAT_ID = os.getenv("CHAT_ID", "").strip()
SUPABASE_URL = os.getenv("SUPABASE_URL", "").strip()
SUPABASE_KEY = os.getenv("SUPABASE_KEY", "").strip()

supabase = create_client(SUPABASE_URL, SUPABASE_KEY)

def init_db():
    """Create the table and safely add newer fields without deleting records."""
    db_already_existed = DB_PATH.exists()
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS registrations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                participant TEXT NOT NULL,
                project TEXT NOT NULL,
                team TEXT,
                email TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

        existing = {
            row[1] for row in conn.execute("PRAGMA table_info(registrations)")
        }
        new_columns = {
            "rocket_name": "TEXT",
            "owner_name": "TEXT",
            "address": "TEXT",
            "city": "TEXT",
            "state": "TEXT",
            "zip_code": "TEXT",
        }
        missing = [column for column in new_columns if column not in existing]

        backup_path = DB_PATH.parent / "LAUNCHCORE_before_v07_backup.db"
        if db_already_existed and missing and not backup_path.exists():
            shutil.copy2(DB_PATH, backup_path)

        for column in missing:
            conn.execute(
                f"ALTER TABLE registrations ADD COLUMN {column} {new_columns[column]}"
            )


def get_fonts():
    regular_path = Path("C:/Windows/Fonts/arial.ttf")
    bold_path = Path("C:/Windows/Fonts/arialbd.ttf")
    regular, bold = "Helvetica", "Helvetica-Bold"

    if regular_path.exists():
        if "LAUNCHCORE" not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont("LAUNCHCORE", str(regular_path)))
        regular = "LAUNCHCORE"

    if bold_path.exists():
        if "LAUNCHCORE-Bold" not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont("LAUNCHCORE-Bold", str(bold_path)))
        bold = "LAUNCHCORE-Bold"

    return regular, bold


def header(pdf, page, font, bold):
    width, height = A4
    pdf.setFillColorRGB(0.08, 0.12, 0.18)
    pdf.setFont(bold, 15)
    pdf.drawString(35, height - 38, "LAUNCHCORE")
    pdf.setFillColorRGB(0.25, 0.29, 0.34)
    pdf.setFont(font, 8)
    pdf.drawRightString(width - 35, height - 38, f"LAUNCHCORE | PAGE {page} OF 2")
    pdf.setStrokeColorRGB(0.15, 0.18, 0.22)
    pdf.setLineWidth(0.8)
    pdf.line(35, height - 49, width - 35, height - 49)
    pdf.setFillColorRGB(0, 0, 0)


def section(pdf, x, y, width, title, bold, height=18):
    pdf.setFillColorRGB(0.15, 0.18, 0.22)
    pdf.roundRect(x, y - height, width, height, 2, fill=1, stroke=0)
    pdf.setFillColorRGB(1, 1, 1)
    pdf.setFont(bold, 8)
    pdf.drawString(x + 7, y - 12.2, title.upper())
    pdf.setFillColorRGB(0, 0, 0)
    return y - height - 9


def field(pdf, x, y, width, label, font, size=7.1, step=22):
    pdf.setFont(font, size)
    pdf.drawString(x, y, str(label)[:115])
    pdf.setStrokeColorRGB(0.35, 0.38, 0.42)
    pdf.setLineWidth(0.4)
    pdf.line(x, y - 9, x + width, y - 9)
    return y - step


def checklist(pdf, x, y, width, options, font, columns=1, size=6.6, row_height=14):
    columns = max(1, columns)
    col_width = width / columns
    rows = (len(options) + columns - 1) // columns

    for i, option in enumerate(options):
        col = i // rows if rows else 0
        row = i % rows if rows else 0
        xx = x + col * col_width
        yy = y - row * row_height
        pdf.setLineWidth(0.55)
        pdf.rect(xx, yy - 2, 7, 7, fill=0, stroke=1)
        pdf.setFont(font, size)
        pdf.drawString(xx + 12, yy - 0.2, option)

    return y - rows * row_height - 5


def heading(pdf, x, y, text, bold):
    pdf.setFont(bold, 7.2)
    pdf.drawString(x, y, text.upper())
    return y - 14


def fields(pdf, x, y, width, labels, font, size=6.8, step=19):
    for label in labels:
        y = field(pdf, x, y, width, label, font, size=size, step=step)
    return y


def create_pdf(record):
    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)

    width, height = A4
    font, bold = get_fonts()

    pdf.setFillColorRGB(0.56, 0.09, 0.09)
    pdf.setFont(bold, 20)
    pdf.drawString(45, height - 65, "UMUT ROCKETRY")

    pdf.setFillColorRGB(0.3, 0.2, 0.2)
    pdf.setFont(bold, 13)
    pdf.drawString(45, height - 100, "S1 MODEL REGISTRATION")

    pdf.setStrokeColorRGB(0.75, 0.65, 0.65)
    pdf.line(45, height - 115, width - 45, height - 115)

    y = height - 155

    fields = [
        ("Registration ID", record["id"]),
        ("Team Representative", record["participant_name"]),
        ("Team Name", record["team"]),
        ("Model Full Length", f'{record["model_full_length"]} cm'),
        ("Model Outer Diameter", f'{record["model_outer_diameter"]} cm'),
        ("Number of Fins", record["model_fins_number"]),
        ("Model Total Mass", f'{record["model_total_mass"]} g'),
        ("Registration Date", record["created_at"]),
    ]

    for label, value in fields:
        pdf.setFont(bold, 10)
        pdf.setFillColorRGB(0.4, 0.2, 0.2)
        pdf.drawString(50, y, str(label))

        pdf.setFont(font, 10)
        pdf.setFillColorRGB(0.15, 0.15, 0.15)
        pdf.drawString(230, y, str(value))

        y -= 35

    pdf.save()
    buffer.seek(0)
    return buffer

def send_pdf_to_telegram(record_id, participant, pdf_buffer):
    """Send one notification with the generated PDF attached to the private chat."""
    if not BOT_TOKEN or not CHAT_ID:
        return False, "Telegram settings are missing. Check the private .env file."

    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendDocument"
    caption = (
        f"New registration LAUNCHCORE-{record_id:04d}\n"
        f"Team Representative: {participant}"
    )
    try:
        pdf_buffer.seek(0)
        response = requests.post(
            url,
            data={"chat_id": CHAT_ID, "caption": caption},
            files={
                "document": (
                    f"LAUNCHCORE_{record_id:04d}.pdf",
                    pdf_buffer.getvalue(),
                    "application/pdf",
                )
            },
            timeout=30,
        )
        result = response.json()
        if result.get("ok"):
            return True, "PDF sent"
        return False, result.get("description", "Telegram rejected the request")
    except requests.RequestException:
        return False, "Could not connect to Telegram. The registration is still saved."

st.set_page_config(
    page_title="LAUNCHCORE",
    page_icon="📋",
    layout="centered",
)

st.markdown(
    """
    <style>
    header [data-testid="stToolbar"] {
        visibility: hidden;
    }
    </style>
    """,
    unsafe_allow_html=True
)

init_db()

if st.session_state.get("registration_success", False):
    st.markdown(
        """
        <div style="text-align:center; padding:100px 10px;">
            <div style="font-size:90px; color:#28a745;">✓</div>
            <h1 style="color:#28a745;">
                Регистрация успешно отправлена! / Registration submitted successfully!
            </h1>
            <p>Спасибо за участие в Rocketry Challenge / Thank you for participating in the Rocketry Challenge</p>
        </div>
        """,
        unsafe_allow_html=True
    )
    st.stop()



st.title("UMUT ROCKETRY / ЛАБОРАТОРИЯ РАКЕТОСТРОЕНИЯ")
st.subheader("Система регистрации команд / Team Registration System")
st.caption("Форма регистрации / Registration Form")
st.divider()

st.header("Регистрация команды / Team Registration")
st.write("Заполните форму и нажмите «Отправить регистрацию» / Complete the form and click “Submit Registration”.")

with st.form("registration_form", clear_on_submit=True):

    st.subheader("Представитель команды / Team Representative")

    participant = st.text_input(
        "Представитель команды / Team Representative *"
    )

    team = st.text_input(
        "Название команды / Team Name *"
    )

    st.subheader("Характеристики модели S1 / S1 Model Specifications")

    model_full_length = st.number_input(
        "Полная длина модели / Model Full Length (cm)",
        min_value=40.0,
        max_value=110.0,
        value=40.0,
        step=1.0
    )

    model_outer_diameter = st.selectbox(
        "Внешний диаметр модели / Model Outer Diameter (cm)",
        [3, 4, 5]
    )

    model_fins_number = st.selectbox(
        "Количество стабилизаторов / Number of Fins",
        [3, 4, 5, 6]
    )

    model_total_mass = st.number_input(
        "Общая масса модели / Model Total Mass (g)",
        min_value=0.1,
        max_value=150.0,
        value=1.0,
        step=0.1
    )

    submitted = st.form_submit_button(
        "Отправить регистрацию / Submit Registration",
        type="primary"
    )

if submitted:
    if participant.strip() and team.strip():
        try:
            registration_id = str(uuid.uuid4())

            response = supabase.table("registrations").insert({
                "participant": participant.strip(),
                "participant_name": participant.strip(),
                "registration_id": registration_id,
                "project": team.strip(),
                "team": team.strip(),
                "model_full_length": model_full_length,
                "model_outer_diameter": model_outer_diameter,
                "model_fins_number": model_fins_number,
                "model_total_mass": model_total_mass,
            }).select("*").execute()

            row = response.data[0]
            record_id = int(row["id"])

            pdf_buffer = create_pdf(row)

            sent, message = send_pdf_to_telegram(
                record_id,
                participant.strip(),
                pdf_buffer
            )

            if sent:
                st.session_state["registration_success"] = True
                st.rerun()
            else:
                st.warning(
                    f"Регистрация сохранена, но Telegram: {message}"
                )

        except Exception as e:
            st.error(f"Ошибка сохранения регистрации: {e}")

    else:
        st.warning(
            "Заполните обязательные поля: представитель команды и название команды / Please complete the required fields: team representative and team name."
        )

st.caption("После отправки вы увидите подтверждение / A confirmation will appear after submission. PDF-копия / PDF copy отправляется организаторам / is sent to the organizers.")