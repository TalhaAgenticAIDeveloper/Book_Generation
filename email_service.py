import smtplib
import os
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from dotenv import load_dotenv

load_dotenv()

EMAIL_SENDER = os.getenv("EMAIL_SENDER", "")
EMAIL_APP_PASSWORD = os.getenv("EMAIL_APP_PASSWORD", "")
EMAIL_RECEIVER = os.getenv("EMAIL_RECEIVER", "")


def send_outline_feedback_alert(book_title: str) -> bool:
    """Send email alert for outline feedback"""
    try:
        subject = f"Action Required: Outline Feedback Needed for '{book_title}'"
        
        body = f"""
Hello,

A new book outline has been generated and requires your feedback.

Book Title: {book_title}

Please go to the application and review the generated outline. You can provide feedback or approve it to proceed to chapter generation.

The application is waiting for your input.

Best regards,
Book Generation System
"""
        
        return _send_email(subject, body)
    except Exception as e:
        print(f"[ERROR] Failed to send outline feedback alert: {e}")
        return False


def send_book_review_alert(book_title: str) -> bool:
    """Send email alert for book content review"""
    try:
        subject = f"Action Required: Book Review Needed for '{book_title}'"
        
        body = f"""
Hello,

All chapters for your book have been generated and are ready for review.

Book Title: {book_title}

Please go to the application and review all chapters. You can provide feedback for improvements or approve the book for final compilation.

The application is waiting for your input.

Best regards,
Book Generation System
"""
        
        return _send_email(subject, body)
    except Exception as e:
        print(f"[ERROR] Failed to send book review alert: {e}")
        return False


def send_book_ready_alert(book_title: str, file_path: str) -> bool:
    """Send email alert when book is ready"""
    try:
        subject = f"✓ Your Book is Ready: '{book_title}'"
        
        body = f"""
Hello,

Your book has been successfully generated and compiled!

Book Title: {book_title}

File Location: {file_path}

Your book is now ready for download. You can find the Word document at the location mentioned above.

Thank you for using the Book Generation System!

Best regards,
Book Generation System
"""
        
        return _send_email(subject, body)
    except Exception as e:
        print(f"[ERROR] Failed to send book ready alert: {e}")
        return False


def _send_email(subject: str, body: str) -> bool:
    """Internal function to send email"""
    try:
        if not EMAIL_SENDER or not EMAIL_APP_PASSWORD or not EMAIL_RECEIVER:
            print("[WARNING] Email credentials not configured in .env file")
            return False
        
        msg = MIMEMultipart()
        msg["From"] = EMAIL_SENDER
        msg["To"] = EMAIL_RECEIVER
        msg["Subject"] = subject
        
        msg.attach(MIMEText(body, "plain"))
        
        server = smtplib.SMTP_SSL("smtp.gmail.com", 465)
        server.login(EMAIL_SENDER, EMAIL_APP_PASSWORD)
        server.send_message(msg)
        server.quit()
        
        print(f"[EMAIL SENT] {subject}")
        return True
    except smtplib.SMTPAuthenticationError:
        print("[ERROR] Email authentication failed. Check EMAIL_SENDER and EMAIL_APP_PASSWORD in .env")
        return False
    except smtplib.SMTPException as e:
        print(f"[ERROR] SMTP error: {e}")
        return False
    except Exception as e:
        print(f"[ERROR] Failed to send email: {e}")
        return False
