# Privacy and retention (proposed — confirm with the guide)

- Collected: only profile fields used by pilot rules; every sensitive field has "prefer not to say".
- Never collected: Aadhaar, bank details, OTPs, document images. The chat warns if a user types these.
- Consent: required before matching; timestamp stored; withdrawing saves a profile version without consent.
- Access: users see only their own profiles, assessments and chats (404 for others). Admin screens do not show profiles.
- Deletion request: account deactivated immediately, sessions revoked. **To do:** a scheduled purge job that deletes
  the user's rows after the agreed retention period (suggested 30 days) — not implemented yet.
- Logs: request IDs only; no passwords, tokens or profile values.
