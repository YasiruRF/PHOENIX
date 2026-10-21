# Authorisation records

No external system may be tested unless a record for it exists here. This directory ships **empty on purpose**:
no permission has been granted for any real ATS.

To add one you must hold, or have been given, written permission from the system's owner. Create
`<target>.json`:

```json
{
  "target": "vendor-sandbox",
  "granted_by": "Name / organisation that owns the system",
  "evidence": "Reference to the written permission (ticket id, signed agreement clause, email thread)",
  "scope": "What may be tested",
  "granted_on": "2026-01-01",
  "expires_on": "2026-03-01",
  "max_submissions": 50
}
```

Testing a live employer's hiring pipeline with synthetic applications is not covered by a vendor's
public documentation; it needs the vendor's (or employer's) explicit consent.
