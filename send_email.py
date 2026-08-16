# -*- coding: utf-8 -*-
"""Optional email delivery for the generated report."""

import smtplib
from email.message import EmailMessage
from pathlib import Path

from config import SMTP_HOST, SMTP_PASS, SMTP_PORT, SMTP_USER, TO_EMAIL


def send_report(subject: str, html_path: Path) -> bool:
    """Send the report as HTML email.  Return False when not configured."""
    if not (SMTP_HOST and SMTP_USER and SMTP_PASS and TO_EMAIL):
        return False

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = SMTP_USER
    msg["To"] = TO_EMAIL
    msg.set_content("请使用支持 HTML 的邮件客户端查看本报告。")
    msg.add_alternative(html_path.read_text(encoding="utf-8"), subtype="html")

    if SMTP_PORT == 465:
        server = smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, timeout=30)
    else:
        server = smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=30)
        server.starttls()
    try:
        server.login(SMTP_USER, SMTP_PASS)
        server.send_message(msg)
        return True
    finally:
        server.quit()
