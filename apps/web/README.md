# SyntaxLand

SyntaxLand is a first-person Python adventure game prototype focused on the first playable milestone: The First Spell.

## Current functionality

- Character setup: custom player name, seven approved avatars, four Zyfo personalities.
- 3D-style Workspace District scene with a visible Zyfo companion and workstation.
- Integrated coding interface using Monaco.
- Safe Python execution through a development-only execution adapter.
- Mission evaluation for the first challenge: `print("Hello, World!")`.
- Gate-opening event, XP reward, personality-based reaction, and local progress persistence.

## Architecture overview

- Frontend: Next.js + React + TypeScript + Tailwind CSS.
- Code editor: Monaco Editor.
- Runtime: Next.js server route at `app/api/run-code/route.ts` executes Python in a temporary file with a timeout.
- State: Client-side game flow and persistence are stored in `localStorage` for the vertical slice.
- Asset mapping: `lib/assetMap.ts` centralizes the supplied Zyfo and avatar image metadata.

## Development setup

```bash
cd apps/web
npm install
npm run dev
```

Then open http://localhost:3000.

## Environment variables

No required environment variables are needed for the local prototype. For a production-grade runner, the app would need a dedicated sandbox service and secure credential configuration.

## Commands

```bash
npm run dev      # start the local app
npm run build    # production verification build
npm run lint     # lint the codebase
```

## Development-only Python runner

The app uses a local adapter to execute learner code in a temporary Python file with a timeout and restricted imports. This is intentionally not presented as production-grade isolation. A production environment should use a dedicated sandboxed execution service with CPU, memory, filesystem, and network restrictions.

## Known limitations

- This is a vertical slice for Season 1 only.
- The 3D environment is a stylized, browser-based scene rather than a full WebGL world.
- Progress persists only in the browser for this prototype.
- The execution environment is a development adapter rather than a hardened production sandbox.

## Remaining tasks

- Expand the world into districts and missions.
- Add persistent backend storage and user accounts.
- Replace the development runner with an isolated execution service.
- Add richer Zyfo animations and dialogue.
- Expand the gameplay engine, season system, and portfolio.
