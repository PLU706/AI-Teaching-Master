# Changelog

The versions below identify improvement rounds. v1.0.0 is a retrospective version label for the 22 December maintenance baseline, not a claim that a Git tag or release existed then.

## v1.1.0 — 2026-12-26

- Added working text, image and PDF guidance controls. Images and whole PDFs (within documented limits) are passed to Gemini as native reference inputs on every generation route.
- Added login checks for generation endpoints, upload validation, safe Markdown sanitisation and actionable errors without provider credential disclosure.
- Fixed the lesson-to-questions workflow, preserving the selected lesson topic and guidance for follow-up questions and grading. Failed question generation can be retried without rebuilding the lesson.
- Removed the external JavaScript CDN dependency; added automated offline regression tests, documented limits, and displayed the app version.

## v1.0.0 — 2026-12-22

- Maintenance baseline: migrated to the current Google Gen AI SDK, added configurable model and dependency setup, and safeguarded local environment files.
- Bound the development server to loopback with debug mode disabled and documented local setup.
