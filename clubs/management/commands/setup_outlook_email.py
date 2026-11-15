import json
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError


DEVICE_CODE_URL = (
    "https://login.microsoftonline.com/consumers/oauth2/v2.0/devicecode"
)
TOKEN_URL = "https://login.microsoftonline.com/consumers/oauth2/v2.0/token"
GRAPH_SCOPE = "Mail.Send offline_access"


def _post_form(url, data):
    request = Request(
        url,
        data=urlencode(data).encode("ascii"),
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    with urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


class Command(BaseCommand):
    help = "Authorize CampusLink to send club invitations through Outlook.com."

    def handle(self, *args, **options):
        client_id = settings.OUTLOOK_CLIENT_ID
        if not client_id:
            raise CommandError(
                "Set OUTLOOK_CLIENT_ID in the current environment before "
                "running this command."
            )

        try:
            device = _post_form(
                DEVICE_CODE_URL,
                {"client_id": client_id, "scope": GRAPH_SCOPE},
            )
        except HTTPError as error:
            try:
                details = json.loads(error.read().decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                details = {}
            error_code = details.get("error", "unknown error")
            description = details.get(
                "error_description",
                "Microsoft rejected the device authorization request.",
            )
            raise CommandError(
                f"Microsoft authorization failed ({error_code}): {description}"
            ) from error
        except URLError as error:
            raise CommandError(
                f"Could not reach Microsoft to start device authorization: "
                f"{error.reason}"
            ) from error

        self.stdout.write(device["message"])
        token_data = self._wait_for_authorization(
            client_id,
            device["device_code"],
            device["interval"],
            device["expires_in"],
        )

        email_address = input(
            "Outlook email address used to send invitations: "
        ).strip()
        if not email_address or "@" not in email_address:
            raise CommandError("Enter a valid Outlook email address.")

        self._save_local_settings(
            {
                "OUTLOOK_CLIENT_ID": client_id,
                "OUTLOOK_EMAIL_ADDRESS": email_address,
                "OUTLOOK_REFRESH_TOKEN": token_data["refresh_token"],
            }
        )
        self.stdout.write(
            self.style.SUCCESS(
                "Outlook authorization saved to .env.local. "
                "Restart Django before sending invitations."
            )
        )

    def _wait_for_authorization(self, client_id, device_code, interval, expires):
        deadline = time.monotonic() + expires
        while time.monotonic() < deadline:
            time.sleep(interval)
            try:
                token_data = _post_form(
                    TOKEN_URL,
                    {
                        "client_id": client_id,
                        "grant_type": (
                            "urn:ietf:params:oauth:grant-type:device_code"
                        ),
                        "device_code": device_code,
                    },
                )
            except HTTPError as error:
                try:
                    error_data = json.loads(error.read().decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError):
                    raise CommandError(
                        "Microsoft device authorization failed."
                    ) from error
                code = error_data.get("error")
                if code == "authorization_pending":
                    continue
                if code == "slow_down":
                    interval += 5
                    continue
                if code == "authorization_declined":
                    raise CommandError(
                        "Outlook authorization was declined."
                    ) from error
                if code == "expired_token":
                    break
                raise CommandError(
                    f"Microsoft device authorization failed ({code or 'unknown error'})."
                ) from error
            except URLError as error:
                raise CommandError(
                    "Could not reach the Microsoft OAuth service."
                ) from error

            if token_data.get("refresh_token"):
                return token_data
            raise CommandError(
                "Microsoft authorization completed without a refresh token. "
                "Ensure offline_access was granted."
            )

        raise CommandError(
            "The device code expired before Outlook authorization completed."
        )

    def _save_local_settings(self, values):
        env_file = settings.BASE_DIR / ".env.local"
        existing_lines = (
            env_file.read_text(encoding="utf-8").splitlines()
            if env_file.exists()
            else []
        )
        updated_keys = set()
        output = []
        for line in existing_lines:
            key, separator, _ = line.partition("=")
            normalized_key = key.strip()
            if separator and normalized_key in values:
                output.append(f"{normalized_key}={values[normalized_key]}")
                updated_keys.add(normalized_key)
            else:
                output.append(line)
        for key, value in values.items():
            if key not in updated_keys:
                output.append(f"{key}={value}")

        env_file.write_text("\n".join(output) + "\n", encoding="utf-8")
