# Existing localStorage Migration Strategy

The current frontend stores one browser key:

- `syntaxland-progress`

The inspected payload fields are:

- `playerName`
- `avatar`
- `personality`
- `missionComplete`
- `xp`
- `lastDialogue`

`localStorage` is only a prototype cache and is not trusted progression evidence.

## Migration sequence

1. Read the existing payload only after the frontend is under a server-created guest or authenticated learner context.
2. Validate avatar and personality values against server allowlists.
3. Validate and normalize `playerName`.
4. Preserve UI preference fields in the learner profile.
5. Import mission completion only as an unverified migration candidate.
6. Do not award XP solely because the browser reports a completed mission.
7. When the learner completes First Spell under backend evaluation, create a unique mission-completion record.
8. Award XP only from that verified backend source.
9. If account linking occurs, merge profile preferences and verified server records transactionally.
10. Remove the browser key only after a server acknowledgement and successful profile persistence.

## Safety rules

- Browser data is never used to establish verified mastery.
- Browser XP is never added to server XP.
- Browser mission completion cannot unlock future missions or districts.
- Conflicting values must be resolved in favor of server state.
- The migration must be idempotent for repeated page loads.
- The user must receive an explicit notice before personal profile migration.
