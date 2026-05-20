import smtplib
import ssl
from email.message import EmailMessage
from config import MAIL_DEFAULT_SENDER, MAIL_SERVER, MAIL_PORT, MAIL_USERNAME, MAIL_PASSWORD, MAIL_USE_TLS


def send_email(to_email, subject, body):
    """Robust SMTP sender: supports TLS (port 587) and SSL (port 465). Prints helpful errors on failure."""
    msg = EmailMessage()
    msg['Subject'] = subject
    msg['From'] = MAIL_DEFAULT_SENDER
    msg['To'] = to_email
    msg.set_content(body)

    try:
        # Use SSL for port 465, otherwise use STARTTLS for 587
        if MAIL_PORT == 465:
            context = ssl.create_default_context()
            with smtplib.SMTP_SSL(MAIL_SERVER, MAIL_PORT, context=context) as server:
                server.login(MAIL_USERNAME, MAIL_PASSWORD)
                server.send_message(msg)
        else:
            server = smtplib.SMTP(MAIL_SERVER, MAIL_PORT, timeout=10)
            server.ehlo()
            if MAIL_USE_TLS:
                server.starttls()
                server.ehlo()
            server.login(MAIL_USERNAME, MAIL_PASSWORD)
            server.send_message(msg)
            server.quit()
        return True
    except Exception as e:
        # Helpful debug output (don't leak secrets in logs in production)
        print('Email send failed:', e)
        return False
