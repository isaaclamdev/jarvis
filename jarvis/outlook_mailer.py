"""
jarvis.outlook_mailer
======================
OutlookMailer: sends email through the desktop Outlook application via COM
automation -- the same interface VBA macros and Office add-ins use. No API
keys, no OAuth, no new account: it uses whichever account you already have
signed into the Outlook desktop app.
"""

try:
    import win32com.client
except ImportError as e:
    raise ImportError(
        f"Missing dependency for outlook_mailer module ({e}). "
        "Run: pip install -r requirements.txt"
    )

from .config import get_logger

log = get_logger("outlook_mailer")


class OutlookMailer:
    """Sends email via the desktop Outlook app."""

    def send_email(self, to: str, body: str, subject: str = None) -> str:
        """`to` can be an email address or a contact name resolvable in
        Outlook's address book. Returns a spoken-friendly result message
        (never raises -- failures are reported back as text)."""
        try:
            outlook = win32com.client.Dispatch("Outlook.Application")
            mail = outlook.CreateItem(0)  # 0 = olMailItem

            if "@" in to:
                mail.To = to
            else:
                # Try to resolve a spoken name against Outlook's address book.
                ns = outlook.GetNamespace("MAPI")
                recipient = ns.CreateRecipient(to)
                recipient.Resolve()
                if recipient.Resolved:
                    mail.Recipients.Add(to)
                else:
                    log.warning("Could not resolve Outlook contact '%s'.", to)
                    return (f"I couldn't find {to} in your Outlook contacts. "
                            f"Try again using their email address instead.")

            mail.Subject = subject or (body[:60] + ("..." if len(body) > 60 else ""))
            mail.Body = body
            mail.Send()
            log.info("Email sent to %s.", to)
            return f"Email sent to {to}."
        except Exception:
            log.exception("Failed to send email via Outlook.")
            return ("I couldn't send that email. Make sure Outlook is "
                    "installed and you're signed in.")
