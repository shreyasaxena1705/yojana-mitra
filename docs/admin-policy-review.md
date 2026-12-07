# Admin workflows and verification

## Adding a real scheme (spec §21 checklist)
1. Create the scheme (starts DRAFT). Fill only facts confirmed in the official source; record source pages on benefits.
2. Upload the official PDF linked to the scheme; review extracted text and suggestions; **approve** the version.
3. Write the rule in the rule editor, test it against sample profiles, **submit**; an admin (ideally not the author — not enforced, so a one-admin pilot still works) **approves**; **publish**.
4. Second team member checks high-impact limits (age, income, exclusions, amounts).
5. **Mark verified today**, then **Publish** the scheme (activation is refused without a verification date).

## Policy change
1. Upload the new version under the existing document. Ingestion compares it with the current approved version.
2. Each difference becomes a candidate: category (eligibility, benefit, documents, dates, process, contact/link,
   other), impact (HIGH when numbers in eligibility/benefit text change), old/new text with page refs, and — when a
   number used by the live rule changed — a proposed rule edit.
3. Reviewer compares side by side, may edit the proposed rule, approves (notes required for HIGH) or rejects (reason required).
   Content managers cannot approve HIGH/UNKNOWN impact.
4. Approve the new document version, then **Publish** the change: a new rule version is created (ACTIVE now or
   SCHEDULED for its effective date), the old one becomes SUPERSEDED, and a REASSESS job re-checks citizens.
5. Rejected changes stay in history; live rules are untouched. All steps are in the audit log.
