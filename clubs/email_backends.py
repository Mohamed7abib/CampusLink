import json
from email.utils import getaddresses
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.core.mail.backends.base import BaseEmailBackend


TOKEN_URL = "https://login.microsoftonline.com/consumers/oauth2/v2.0/token"
SEND_MAIL_URL = "https://graph.microsoft.com/v1.0/me/sendMail"
GRAPH_SCOPE = "Mail.Send offline_access"
RESEND_SEND_URL = "https://api.resend.com/emails"


def _post_json(url, payload, headers=None):
    request = Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            **(headers or {}),
        },
    )
    with urlopen(request, timeout=20) as response:
        return response.status


class ResendEmailBackend(BaseEmailBackend):
    def send_messages(self, email_messages):
        if not email_messages:
            return 0
        if not settings.RESEND_API_KEY or not settings.RESEND_FROM_EMAIL:
            raise ImproperlyConfigured(
                "Set RESEND_API_KEY and RESEND_FROM_EMAIL to enable Resend."
            )

        sent_count = 0
        for message in email_messages:
            try:
                self._send_message(message)
                sent_count += 1
            except (HTTPError, URLError, RuntimeError, ImproperlyConfigured):
                if self.fail_silently:
                    return sent_count
                raise
        return sent_count

    def _send_message(self, message):
        payload = {
            "from": message.from_email or settings.RESEND_FROM_EMAIL,
            "to": message.to,
            "subject": message.subject or "",
            "text": message.body,
        }
        for alternative, mimetype in getattr(message, "alternatives", []):
            if mimetype == "text/html":
                payload["html"] = alternative
                break

        if message.cc:
            payload["cc"] = message.cc
        if message.bcc:
            payload["bcc"] = message.bcc
        if message.reply_to:
            payload["reply_to"] = message.reply_to

        try:
            _post_json(
                RESEND_SEND_URL,
                payload,
                {"Authorization": f"Bearer {settings.RESEND_API_KEY}"},
            )
        except HTTPError as error:
            try:
                error_data = json.loads(error.read().decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                error_data = {}
            details = error_data.get("message") or error_data.get("name")
            if details:
                details = str(details).replace(
                    settings.RESEND_API_KEY,
                    "[redacted]",
                )
            raise RuntimeError(
                f"Resend rejected the email with HTTP {error.code}"
                f"{f': {details}' if details else '.'}"
            ) from error
        except URLError as error:
            raise RuntimeError("Could not reach Resend to send email.") from error


def _get_access_token():
    if not settings.OUTLOOK_CLIENT_ID or not settings.OUTLOOK_REFRESH_TOKEN:
        raise ImproperlyConfigured(
            "Set OUTLOOK_CLIENT_ID and OUTLOOK_REFRESH_TOKEN to enable Outlook email."
        )

    body = urlencode(
        {
            "client_id": settings.OUTLOOK_CLIENT_ID,
            "grant_type": "refresh_token",
            "refresh_token": settings.OUTLOOK_REFRESH_TOKEN,
            "scope": GRAPH_SCOPE,
        }
    ).encode("ascii")
    request = Request(
        TOKEN_URL,
        data=body,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    try:
        with urlopen(request, timeout=20) as response:
            token_response = json.loads(response.read().decode("utf-8"))
    except HTTPError as error:
        raise RuntimeError(
            f"Microsoft OAuth token request failed with HTTP {error.code}."
        ) from error
    except URLError as error:
        raise RuntimeError("Could not reach the Microsoft OAuth service.") from error

    access_token = token_response.get("access_token")
    if not access_token:
        raise RuntimeError("Microsoft OAuth did not return an access token.")
    return access_token


class OutlookOAuth2EmailBackend(BaseEmailBackend):
    def send_messages(self, email_messages):
        if not email_messages:
            return 0
        if not settings.OUTLOOK_EMAIL_ADDRESS:
            raise ImproperlyConfigured(
                "Set OUTLOOK_EMAIL_ADDRESS to the Outlook mailbox used for sending."
            )

        try:
            access_token = _get_access_token()
            sent_count = 0
            for message in email_messages:
                self._send_message(message, access_token)
                sent_count += 1
            return sent_count
        except (HTTPError, URLError, RuntimeError, ImproperlyConfigured):
            if self.fail_silently:
                return 0
            raise

    def _send_message(self, message, access_token):
        to_recipients = self._format_recipients(message.to)
        if not to_recipients:
            raise ValueError("An Outlook email must have at least one recipient.")

        body_content = message.body
        content_type = "Text"
        for alternative, mimetype in getattr(message, "alternatives", []):
            if mimetype == "text/html":
                body_content = alternative
                content_type = "HTML"
                break

        payload = {
            "message": {
                "subject": message.subject or "",
                "body": {
                    "contentType": content_type,
                    "content": body_content,
                },
                "toRecipients": to_recipients,
            },
            "saveToSentItems": True,
        }
        cc_recipients = self._format_recipients(message.cc)
        bcc_recipients = self._format_recipients(message.bcc)
        if cc_recipients:
            payload["message"]["ccRecipients"] = cc_recipients
        if bcc_recipients:
            payload["message"]["bccRecipients"] = bcc_recipients

        try:
            _post_json(
                SEND_MAIL_URL,
                payload,
                {"Authorization": f"Bearer {access_token}"},
            )
        except HTTPError as error:
            raise RuntimeError(
                f"Microsoft Graph rejected the email with HTTP {error.code}."
            ) from error
        except URLError as error:
            raise RuntimeError("Could not reach Microsoft Graph to send email.") from error

    @staticmethod
    def _format_recipients(recipients):
        return [
            {"emailAddress": {"address": address}}
            for _, address in getaddresses(recipients or [])
            if address
        ]
