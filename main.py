import os
import smtplib
from email.message import EmailMessage
import pandas as pd
import yfinance as yf
from google import genai

# 1. Leer correos activos desde Google Sheets (publicado como CSV)
SHEET_CSV_URL = os.environ["SHEET_CSV_URL"]
df_correos = pd.read_csv(SHEET_CSV_URL)
destinatarios = (
    df_correos[df_correos["activo"].str.upper() == "SI"]["email"]
    .dropna()
    .str.strip()
    .tolist()
)

if not destinatarios:
  print("No hay destinatarios activos.")
  exit()

# 2. Descargar datos básicos del día (añade o cambia los tickers que quieras)
tickers = ["AAPL", "MSFT", "NVDA", "TSLA", "IBE.MC", "SAN.MC"]
resumen_datos = []

for t in tickers:
  hist = yf.Ticker(t).history(period="5d")
  if not hist.empty:
    ultimo = hist["Close"].iloc[-1]
    anterior = hist["Close"].iloc[-2] if len(hist) > 1 else ultimo
    cambio_pct = ((ultimo - anterior) / anterior) * 100
    resumen_datos.append(f"- {t}: {ultimo:.2f} ({cambio_pct:+.2f}% ayer)")

datos_texto = "\n".join(resumen_datos)

# 3. Llamar a la API de Gemini con tu prompt financiero
client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])

prompt = f"""
Actúa como un analista financiero objetivo. Estos son los datos de cierre recientes de mi lista de seguimiento:
{datos_texto}

Redacta un correo breve, claro y directo para hoy con:
1. Resumen de qué activos destacan por subida o caída.
2. Posibles oportunidades o puntos de vigilancia (catalizadores, riesgos o niveles clave) para cada uno.
3. Un recordatorio breve al final de que esto es información automatizada y no asesoramiento financiero.

Usa formato texto limpio con guiones, sin exceso de adorno.
"""

response = client.models.generate_content(
    model="gemini-3.5-flash", contents=prompt
)
cuerpo_correo = response.text

# 4. Enviar el correo con CCO (BCC) usando Gmail
EMAIL_REMITENTE = os.environ["EMAIL_REMITENTE"]
EMAIL_PASSWORD = os.environ["EMAIL_PASSWORD"]  # Contraseña de aplicación

msg = EmailMessage()
msg["Subject"] = "📈 Resumen diario de bolsa y posibles compras"
msg["From"] = EMAIL_REMITENTE
msg["To"] = EMAIL_REMITENTE  # En "Para" solo apareces tú
msg["Bcc"] = ", ".join(destinatarios)  # El resto va oculto en CCO
msg.set_content(cuerpo_correo)

with smtplib.SMTP_SSL("smtp.gmail.com", 465) as smtp:
  smtp.login(EMAIL_REMITENTE, EMAIL_PASSWORD)
  smtp.send_message(msg)

print(f"Correo enviado correctamente a {len(destinatarios)} destinatarios.")