# Changelog

## v0.1.0 (pilot)
First complete version. See [docs/PILOT.md](docs/PILOT.md) for what it contains and what is unverified.

- **Guided web app:** guide screen and a five-step flow (Import, Fix, Tailor, Test, Build); stateless API with token auth, size/rate/concurrency limits.
- **Import:** existing CVs (PDF, DOCX, text, Markdown) to editable CVML with review markers, a text-placed check, a scan of the original file and a before/after score.
- **CVML 0.3:** validator, audience views and tags, tailoring with a verified guarantee, structured claims (deterministic writer), writing lints.
- **Output and testing:** seven formats and four styles; readability and job-match scores; presentation optimiser with content suggestions.
- **Lab:** reference ATS, differential experiments, representation experiments, frozen repro cases.
- **Deployment files:** Dockerfile and Render Blueprint (the image build and a Render deploy are unverified).
