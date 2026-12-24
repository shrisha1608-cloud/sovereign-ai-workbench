# Security & Data Sovereignty Architecture

## 1. Network
- The backend refuses a model or Qdrant address outside the local network unless `ALLOW_EXTERNAL_APIS=true`.
- It ignores proxy settings for those connections and never downloads models.
- The application cannot see or block other traffic of the server. Use a firewall for that.

## 2. Authentication
- Local accounts only. Passwords are stored as PBKDF2-SHA256 hashes, minimum 12 characters.
- New accounts are inactive until an administrator approves them and assigns a role.
- JWT signed with HS256. The server refuses to start without a private `JWT_SECRET`.
- Role, department and status are read from the database on every request, so changes apply immediately.
- Five failed logins within 15 minutes block that account until the window has passed.

## 3. Document access
Enforced in `app/core/access.py` for listing, reading, downloading, search and chat.

- `ADMIN` reads every document. Owners always read their own.
- `PUBLIC` documents are readable by every signed-in user.
- Anything else needs the same department **and** enough clearance:

| Role | Highest classification |
|---|---|
| VIEWER (cannot upload) | INTERNAL |
| OPERATOR, INSPECTOR | RESTRICTED |
| ENGINEER, MANAGER | CONFIDENTIAL |

Only the owner or an administrator can delete a document. Conversations are private to their owner.

## 4. Uploads
Files get a random stored name, must match their type by content, are limited to
`MAX_UPLOAD_MB`, and are downloadable only through an authenticated route.

## 5. Records about machines
Machines, sensor data, inspections, proposals and work orders are visible to every signed-in user. Investigations quote
documents, so only their author and administrators can open them.

## 6. Work
Only a manager or administrator can approve a proposal, and only approval creates a work order. Managers may approve
their own proposals; both steps are in the audit log.

## 7. Audit log
Logins, uploads, questions (not their text), approvals and account changes are recorded. Each entry is signed with an
HMAC that includes the entry before it, so the Audit trail page can show whether something was changed or removed.
Someone with write access to the database could cut off the newest entries: note the latest number and fingerprint
elsewhere from time to time.

## Known limits
- The site serves plain HTTP. Use a TLS reverse proxy.
- The session token is kept in the browser's local storage for up to 8 hours.
- A model can still misread a source it cites. Citations show where to check, not that the answer is right.
