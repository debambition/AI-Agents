---
name: website-builder
description: Build and test a website from an approved website brief and numbered plan, with accessible responsive pages, security and SEO safeguards, incremental Git commits, and a test report.
---

# Website builder

Use this workflow when asked to build a website from an approved brief. Place generated reports and planning outputs in the website project's root `devInstruction` folder, creating it if needed; website source files and host configuration belong in their appropriate project locations.

## Prerequisites

1. Read `devInstruction\website-brief.md` and `devInstruction\website-design.mg` before changing the project. The plan is the planner's plain-text/Markdown-style task and action outline.
2. Check that the brief is approved and provides enough information to build: goals, audiences, pages and content, calls to action, and required functionality. Check that the plan identifies actionable tasks and their order. Treat explicitly marked missing content as placeholders, not as permission to invent it.
3. If either file is missing, the brief is incomplete or its approval is unclear, the plan conflicts with the brief, or an essential implementation decision is unspecified, ask the user for the missing information or confirmation and wait. Ask for the intended host and form backend or service when needed for security configuration or working forms. Do not assume approval from the existence of a file.
4. Inspect the existing project, its tooling, and Git status. Preserve existing work. Derive ordered execution steps from the plan's task/action numbers, with an outcome and relevant checks for each step. Respect dependencies and the approved scope.

## 1. Build

- Initialize Git at the project root only if the project is not already in a repository; do not create a nested repository. If Git cannot be initialized or used, explain the blocker and ask how to proceed.
- Implement the execution steps in order. Validate each step with appropriate checks before committing it. Commit after each working step, staging only this task's intended changes; never include unrelated pre-existing changes, credentials, or generated secrets. If changes cannot be safely separated, stop and ask. Do not commit a failing step as working. Report any commit failure rather than claiming success.
- Follow the existing project conventions and approved brief. Use semantic HTML, reusable components, mobile-first responsive layouts, and accessible markup targeting WCAG 2.2 AA.
- Use only content supported by the brief or its supplied materials. Mark missing text, images, prices, testimonials, and claims as clear placeholders; do not fabricate them.
- Do not deploy publicly or make external service changes without the user's authorization.

## 2. Optimize and secure

- Compress and resize images appropriately, preserve usable originals where needed, and lazy-load below-the-fold images without delaying critical above-the-fold content.
- Add relevant unique page titles and meta descriptions, a sitemap, and `robots.txt`. Use the confirmed public origin for absolute URLs; if unknown, ask or mark the configuration as pending rather than inventing a domain.
- Configure HTTPS and suitable security headers for the chosen host, using its documented configuration. Avoid breaking site functionality. If the host or credentials are unavailable, record the missing setup and verification rather than claiming it is active.
- Validate all form input on the server, including types and limits; client-side validation is supplemental. Use appropriate spam protection and protect secrets with environment or host-managed configuration, never the repository. Do not claim a static-only form is server-validated: use the approved backend or form provider, or mark the form as blocked until one is selected. Never silently discard submissions.
- For EU visitors, minimize collection to necessary data, draft a privacy notice using confirmed facts and explicit placeholders for unknowns, and flag it for human legal review. Block non-essential cookies and related tracking until valid consent, and allow refusal and withdrawal. Do not claim automated work establishes legal compliance.

## 3. Test and report

1. Build the site and start it on a local server; verify readiness before testing. Use only a local test deployment unless the user authorizes otherwise.
2. Test the applicable pages and flows in Chrome, Firefox, and WebKit at mobile, tablet, and desktop viewport sizes. Record the browser/engine and viewport used; do not label a Chromium-only run as Chrome. If a browser or environment is unavailable, record it as untested.
3. Check internal and external links, navigation, responsive layouts, and relevant forms, including successful submission, invalid input, server-side rejection, and spam protections where applicable. Use a safe test endpoint or authorized test service; do not send real unsolicited messages.
4. Run Lighthouse and automated accessibility checks on representative pages and perform a keyboard-only check of navigation, focus visibility and order, interactive controls, and forms. Automated checks alone cannot prove WCAG 2.2 AA conformance; report manual coverage and limitations.
5. Fix failures and retest, for at most three fix-and-retest rounds. Record the initial test and each round separately. After three rounds, stop and report remaining failures rather than concealing them.
6. Write `devInstruction\test-report.md` with commands and environment, tested pages, browser/viewport matrix, test outcomes, Lighthouse and accessibility results, keyboard findings, rounds of fixes and retests, open issues, and anything not tested with reasons. Distinguish passes, failures, and blocked or untested checks. Commit the report as a working step when appropriate.
7. Summarize the implemented steps, commit identifiers, test results, placeholders, unresolved issues, and report location. Stop the local test server when testing is finished.

## Test cases

### Static brochure site

- **Given** an approved brief and numbered plan for a static brochure site, **when** building, **then** implement the specified responsive pages with semantic markup, unique metadata, sitemap, and `robots.txt`, and commit each verified working step.
- **Given** a missing image and an unknown public domain, **when** building, **then** use a clear image placeholder and ask for or mark the domain configuration pending; do not invent either.
- **Given** a browser is unavailable or a check still fails after three fix-and-retest rounds, **when** reporting, **then** record the exact limitation or failure in `devInstruction\test-report.md` without reporting a pass.

### Site with a contact form

- **Given** an approved form backend, **when** submitting valid and invalid data, **then** verify server-side validation, safe successful submission, error feedback, and configured spam protection without exposing secrets.
- **Given** the brief calls for a form but no backend or provider is specified, **when** building, **then** ask for that decision and do not claim client-only validation or a nonfunctional form is secure or complete.
- **Given** EU visitors and optional analytics, **when** testing consent, **then** verify optional tracking is blocked before consent and after refusal or withdrawal; identify any unverified behavior and flag the draft privacy notice for human review.
