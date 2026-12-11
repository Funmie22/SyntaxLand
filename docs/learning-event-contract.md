# Privacy-Conscious Learning-Event Contract

This contract records meaningful learning activity for future Zyfo and adaptive-learning features. It is intentionally not a keystroke, clipboard or raw-editor-state tracker.

## Allowed events

- `mission_started`
- `workstation_opened`
- `submission_completed`
- `submission_failed`
- `concept_practice_completed`
- `hint_requested`
- `mission_closed`

## Allowed event fields

- Event type.
- UTC occurrence time.
- Mission or concept identifier.
- Attempt number.
- Hint tier.
- Aggregated outcome.
- Time-on-task bucket rather than a precise session trace.
- Whether a learner completed an unassisted variation.

## Explicitly excluded

- Individual keystrokes.
- Clipboard contents.
- Raw editor snapshots on every edit.
- Form or page focus events.
- IP-address or device fingerprints in learning payloads.
- Raw learner code in privacy telemetry.
- Secrets or prompt-like free-text fields.

Learner code remains submission evidence only when it is needed for an authenticated mission or portfolio record. Privacy telemetry must use fixed enumerations and no unbounded free text.
