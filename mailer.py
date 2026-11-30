"""Outgoing booking receipts (real SMTP, with an automatic simulated fallback)."""

import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

import config


def smtp_ready() -> bool:
    return config.smtp_ready()


def status() -> dict:
    if config.smtp_ready():
        return {
            "ready": True,
            "mode": "smtp",
            "label": f"Real SMTP via {config.SMTP_HOST}",
            "from": config.SMTP_FROM,
        }
    return {
        "ready": False,
        "mode": "simulated",
        "label": "Simulated (SMTP not configured yet)",
        "from": None,
    }


def _plain_body(ctx: dict) -> str:
    return f"""
Namaste {ctx['name']},

Thank you for booking with Explore Duniya!

  Booking reference : {ctx['code']}
  Package           : {ctx['package']}
  Destination       : {ctx['location']}
  Date of travel    : {ctx['date']}
  Travellers        : {ctx['travellers']}
  Total amount      : Rs.{ctx['total']:,}

We hope you have a great journey!

Warm regards,
{config.SENDER_NAME}
""".strip()


def _html_body(ctx: dict) -> str:
    row = lambda k, v: (
        f'<tr><td style="padding:9px 14px;color:#7a7f95;font-size:14px">{k}</td>'
        f'<td style="padding:9px 14px;color:#1b1f36;font-size:14px;font-weight:700;text-align:right">{v}</td></tr>'
    )
    rows = "".join(
        row(k, v)
        for k, v in [
            ("Booking reference", ctx["code"]),
            ("Package", ctx["package"]),
            ("Destination", ctx["location"]),
            ("Date of travel", ctx["date"]),
            ("Travellers", ctx["travellers"]),
            ("Total amount", f"Rs.{ctx['total']:,}"),
        ]
    )
    return f"""
<html><body style="margin:0;background:#f2f5fb;padding:26px;font-family:Segoe UI,Arial,sans-serif">
  <div style="max-width:520px;margin:auto;background:#ffffff;border-radius:22px;overflow:hidden;
              box-shadow:0 18px 46px rgba(30,40,90,.12)">
    <div style="background:linear-gradient(120deg,#ff7a59,#7c5cff 55%,#00c2a8);padding:26px 28px">
      <div style="font-size:24px">🧳</div>
      <div style="color:#fff;font-size:22px;font-weight:800;margin-top:6px">Booking Confirmed</div>
      <div style="color:rgba(255,255,255,.86);font-size:13px;margin-top:4px">Explore Duniya 2.0</div>
    </div>
    <div style="padding:22px 24px">
      <p style="margin:0 0 14px;color:#4a4f66;font-size:14px">Namaste <b>{ctx['name']}</b>,
         your trip is locked in. Here are your details:</p>
      <table style="width:100%;border-collapse:collapse;background:#f7f9ff;border-radius:14px">{rows}</table>
      <p style="margin:18px 0 0;color:#7a7f95;font-size:12.5px">
        Keep this reference handy - you can manage or cancel this booking from the
        <b>My Bookings</b> page any time.</p>
    </div>
    <div style="background:#f7f9ff;padding:14px 24px;color:#9aa0b5;font-size:11.5px;text-align:center">
      © Explore Duniya - travel far, travel happy.
    </div>
  </div>
</body></html>
""".strip()


def send_booking_confirmation(to_email: str, ctx: dict) -> dict:
    """Send the receipt. Always returns a status dict, never raises."""
    if not config.smtp_ready():
        return {
            "sent": False,
            "mode": "simulated",
            "message": "SMTP not configured - simulated receipt shown instead.",
            "to": to_email,
        }

    message = MIMEMultipart("alternative")
    message["From"] = f"{config.SMTP_FROM_NAME} <{config.SMTP_FROM}>"
    message["To"] = to_email
    message["Subject"] = f"Booking Confirmed - {ctx['code']} - {ctx['package']}"
    message.attach(MIMEText(_plain_body(ctx), "plain"))
    message.attach(MIMEText(_html_body(ctx), "html"))

    try:
        with smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT, timeout=15) as server:
            server.ehlo()
            server.starttls()
            server.ehlo()
            if config.SMTP_USER:
                server.login(config.SMTP_USER, config.SMTP_PASSWORD)
            server.sendmail(config.SMTP_FROM, [to_email], message.as_string())
        return {"sent": True, "mode": "smtp", "message": "Receipt emailed.", "to": to_email}
    except Exception as exc:  # pragma: no cover - depends on live mail server
        return {
            "sent": False,
            "mode": "error",
            "message": f"SMTP failed ({type(exc).__name__}) - simulated receipt used instead.",
            "to": to_email,
        }
