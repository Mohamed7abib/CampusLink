# Resend email setup

CampusLink can send club approval and account setup emails through Resend.
Configure a Resend API key and a sender address in the ignored `.env.local`
file in the project root:

```text
RESEND_API_KEY=your-new-resend-api-key
RESEND_FROM_EMAIL=CampusLink <noreply@your-verified-domain.example>
```

In PowerShell, restart Django after saving the file. The settings automatically
select the Resend backend when both values are present. Do not commit or share
`.env.local`.

Resend requires a verified sending domain for normal delivery. The
`onboarding@resend.dev` sender is for testing and is not the sender to use for
club applications. Add a domain you control in the Resend dashboard, complete
its DNS verification, and use an address at that domain for
`RESEND_FROM_EMAIL`. See
<https://resend.com/docs/dashboard/domains/introduction>.

If Resend rejects an invitation, the admin action reports the provider's error
instead of showing a Django traceback. A 403 commonly indicates a sender/domain
restriction; verify the sending domain and review the exact message shown in
the admin notice.

The API key previously pasted into chat should be revoked in the Resend
dashboard and replaced with a new one. Do not reuse or share the exposed key.

After configuration, use the Django admin action **Send club account setup
invitations** on the approved club to resend its setup link. New approved
applications will use Resend automatically. If Resend is not configured,
CampusLink falls back to Outlook OAuth2 when its settings are present, or the
console backend, which only prints emails in the server terminal.
