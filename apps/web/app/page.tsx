"use client";

import Editor from "@monaco-editor/react";
import { useEffect, useMemo, useState } from "react";
import {
  avatarAssets,
  avatarOrder,
  personalityOptions,
  type AvatarName,
  type PersonalityName,
  zyfoAssets,
} from "@/lib/assetMap";

type ProgressState = {
  playerName: string;
  avatar: AvatarName;
  personality: PersonalityName;
  missionComplete: boolean;
  xp: number;
  lastDialogue: string;
};

const defaultCode = 'print("Hello, World!")';

function readStoredProgress(): Partial<ProgressState> {
  if (typeof window === "undefined") {
    return {};
  }

  try {
    const stored = window.localStorage.getItem("syntaxland-progress");
    if (!stored) {
      return {};
    }

    return JSON.parse(stored) as Partial<ProgressState>;
  } catch {
    window.localStorage.removeItem("syntaxland-progress");
    return {};
  }
}

export default function Home() {
  const storedProgress = useMemo(() => readStoredProgress(), []);
  const [playerName, setPlayerName] = useState(storedProgress.playerName ?? "Nova");
  const [selectedAvatar, setSelectedAvatar] = useState<AvatarName>(
    storedProgress.avatar && avatarOrder.includes(storedProgress.avatar) ? storedProgress.avatar : "Maya",
  );
  const [selectedPersonality, setSelectedPersonality] = useState<PersonalityName>(
    storedProgress.personality ?? "The Hype Friend",
  );
  const [screen, setScreen] = useState<"setup" | "workspace">("setup");
  const [workstationOpen, setWorkstationOpen] = useState(false);
  const [code, setCode] = useState(defaultCode);
  const [terminal, setTerminal] = useState("Interpreter ready. Awaiting your first spell.");
  const [status, setStatus] = useState<"idle" | "running" | "success" | "error">("idle");
  const [missionComplete, setMissionComplete] = useState(storedProgress.missionComplete ?? false);
  const [gateOpen, setGateOpen] = useState(storedProgress.missionComplete ?? false);
  const [xp, setXp] = useState(storedProgress.xp ?? 0);
  const [zyfoMood, setZyfoMood] = useState("happy");
  const [dialogue, setDialogue] = useState(storedProgress.lastDialogue ?? "Zyfo is ready to cheer you on.");

  const activePersonality = useMemo(
    () =>
      personalityOptions.find((personality) => personality.id === selectedPersonality) ??
      personalityOptions[0],
    [selectedPersonality],
  );

  useEffect(() => {
    const payload: ProgressState = {
      playerName,
      avatar: selectedAvatar,
      personality: selectedPersonality,
      missionComplete,
      xp,
      lastDialogue: dialogue,
    };

    window.localStorage.setItem("syntaxland-progress", JSON.stringify(payload));
  }, [playerName, selectedAvatar, selectedPersonality, missionComplete, xp, dialogue]);

  const handleRunCode = async () => {
    setStatus("running");
    setTerminal("Running Python in the isolated interpreter...");
    setDialogue("Zyfo is watching the runtime output.");
    setZyfoMood("thinking");

    try {
      const response = await fetch("/api/run-code", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ code }),
      });

      const payload = (await response.json()) as {
        stdout?: string;
        stderr?: string;
        error?: string;
        success?: boolean;
      };

      if (!response.ok) {
        throw new Error(payload.error || "Execution failed.");
      }

      const stdoutText = payload.stdout?.trim() || "";
      const expected = 'Hello, World!';
      const solved = stdoutText === expected;

      if (solved) {
        setTerminal(stdoutText);
        setStatus("success");
        setMissionComplete(true);
        setGateOpen(true);
        setXp(50);
        setDialogue(activePersonality.reaction);
        setZyfoMood("happy");
        return;
      }

      setStatus("error");
      setTerminal(payload.stderr || payload.stdout || "No output. Try the print spell again.");
      setDialogue("The interpreter still needs the exact output. Check the print spell.");
      setZyfoMood("surprised");
      setGateOpen(false);
      setMissionComplete(false);
    } catch (error) {
      const message = error instanceof Error ? error.message : "Unknown execution error.";
      setStatus("error");
      setTerminal(message);
      setDialogue("The interpreter rejected the request. Adjust your code and try again.");
      setZyfoMood("sad");
    }
  };

  const resetCode = () => {
    setCode(defaultCode);
    setStatus("idle");
    setTerminal("Interpreter ready. Awaiting your first spell.");
    setDialogue("The gate is waiting to be opened by your code.");
    setZyfoMood("thinking");
  };

  const zyfoImage =
    zyfoMood === "happy"
      ? zyfoAssets.happy
      : zyfoMood === "thinking"
        ? zyfoAssets.thinking
        : zyfoMood === "surprised"
          ? zyfoAssets.surprised
          : zyfoAssets.sad;

  return (
    <main className="min-h-screen bg-[#050b1c] text-white">
      {!screen || screen === "setup" ? (
        <section className="mx-auto flex min-h-screen max-w-7xl flex-col justify-center px-6 py-10">
          <div className="mb-8 flex items-center justify-between gap-4 rounded-full border border-sky-500/30 bg-sky-950/40 px-5 py-3 text-sm text-sky-100 shadow-[0_0_0_1px_rgba(59,130,246,0.2)] backdrop-blur">
            <span className="font-semibold tracking-[0.2em] text-cyan-300">SYNTAXLAND</span>
            <span className="rounded-full bg-emerald-500/20 px-3 py-1 text-emerald-200">
              Season 1 • The Realm of Readable Code
            </span>
          </div>

          <div className="grid gap-10 lg:grid-cols-[1.1fr_0.9fr]">
            <div className="rounded-[32px] border border-cyan-400/20 bg-slate-950/70 p-8 shadow-2xl shadow-cyan-950/40">
              <p className="mb-3 text-sm font-medium uppercase tracking-[0.3em] text-cyan-300">
                Character creation
              </p>
              <h1 className="text-4xl font-black tracking-tight text-white md:text-5xl">
                Build your hero and choose your companion.
              </h1>
              <p className="mt-4 max-w-xl text-base text-slate-300">
                Enter the Workspace District, select your avatar, and pick the Zyfo personality that will guide you into your first Python mission.
              </p>

              <div className="mt-8 space-y-6">
                <label className="block">
                  <span className="mb-2 block text-sm font-medium text-slate-200">Custom player name</span>
                  <input
                    value={playerName}
                    onChange={(event) => setPlayerName(event.target.value || "Nova")}
                    className="w-full rounded-2xl border border-slate-700 bg-slate-900/80 px-4 py-3 text-lg text-white outline-none transition focus:border-cyan-400"
                    placeholder="Nova"
                  />
                </label>

                <div>
                  <span className="mb-3 block text-sm font-medium text-slate-200">Player avatar</span>
                  <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 xl:grid-cols-4">
                    {avatarOrder.map((avatar) => {
                      const selected = avatar === selectedAvatar;
                      return (
                        <button
                          key={avatar}
                          type="button"
                          onClick={() => setSelectedAvatar(avatar)}
                          className={`rounded-2xl border p-2 text-left transition ${
                            selected
                              ? "border-cyan-400 bg-cyan-500/10 shadow-[0_0_0_1px_rgba(34,211,238,0.5)]"
                              : "border-slate-700 bg-slate-900/60 hover:border-slate-500"
                          }`}
                        >
                          <img
                            src={avatarAssets[avatar]}
                            alt={avatar}
                            className="h-20 w-full rounded-xl object-cover"
                          />
                          <span className="mt-2 block text-center text-sm font-medium text-slate-100">{avatar}</span>
                        </button>
                      );
                    })}
                  </div>
                </div>

                <div>
                  <span className="mb-3 block text-sm font-medium text-slate-200">Zyfo personality</span>
                  <div className="grid gap-3 md:grid-cols-2">
                    {personalityOptions.map((personality) => {
                      const selected = personality.id === selectedPersonality;
                      return (
                        <button
                          key={personality.id}
                          type="button"
                          onClick={() => setSelectedPersonality(personality.id)}
                          className={`rounded-2xl border p-3 text-left transition ${
                            selected
                              ? "border-fuchsia-400 bg-fuchsia-500/10 shadow-[0_0_0_1px_rgba(232,121,249,0.5)]"
                              : "border-slate-700 bg-slate-900/60 hover:border-slate-500"
                          }`}
                        >
                          <div className="flex items-center gap-3">
                            <img src={personality.expression} alt={personality.title} className="h-12 w-12 rounded-xl object-cover" />
                            <div>
                              <div className="font-semibold text-white">{personality.title}</div>
                              <small className="text-xs text-slate-300">{personality.reaction}</small>
                            </div>
                          </div>
                        </button>
                      );
                    })}
                  </div>
                </div>
              </div>
            </div>

            <aside className="rounded-[32px] border border-fuchsia-500/20 bg-gradient-to-b from-slate-900 to-slate-950 p-6 shadow-2xl shadow-fuchsia-950/20">
              <div className="flex items-center justify-between">
                <div>
                  <p className="text-xs uppercase tracking-[0.25em] text-fuchsia-300">Hero profile</p>
                  <h2 className="mt-2 text-3xl font-bold text-white">{playerName}</h2>
                </div>
                <div className="rounded-full bg-emerald-500/10 px-3 py-1 text-sm text-emerald-200">
                  HP 100 • XP {xp}
                </div>
              </div>

              <div className="mt-6 overflow-hidden rounded-[24px] border border-slate-700 bg-slate-900/80">
                <img src={avatarAssets[selectedAvatar]} alt={selectedAvatar} className="h-72 w-full object-cover" />
              </div>

              <div className="mt-6 rounded-2xl border border-cyan-500/20 bg-cyan-500/10 p-4">
                <div className="flex items-center gap-4">
                  <img src={zyfoAssets.front} alt="Zyfo" className="h-16 w-16 rounded-full object-cover" />
                  <div>
                    <p className="text-xs uppercase tracking-[0.2em] text-cyan-200">Zyfo</p>
                    <p className="pt-1 text-base font-semibold text-white">{selectedPersonality}</p>
                  </div>
                </div>
                <p className="mt-3 text-sm text-cyan-50">{activePersonality.reaction}</p>
              </div>

              <button
                type="button"
                onClick={() => setScreen("workspace")}
                className="mt-8 w-full rounded-2xl bg-gradient-to-r from-cyan-500 to-fuchsia-500 px-5 py-4 text-lg font-bold text-slate-950 shadow-lg shadow-cyan-900/30 transition hover:brightness-110"
              >
                Enter the 3D Workspace
              </button>
            </aside>
          </div>
        </section>
      ) : (
        <section className="relative mx-auto flex min-h-screen max-w-[1600px] flex-col px-4 py-6">
          <div className="mb-4 flex items-center justify-between rounded-full border border-slate-700 bg-slate-900/80 px-5 py-3 text-sm text-slate-200 backdrop-blur">
            <div>
              <span className="font-semibold text-cyan-300">Workspace District</span> • {playerName} with {selectedAvatar}
            </div>
            <div className="flex items-center gap-3">
              <span className="rounded-full bg-emerald-500/15 px-3 py-1 text-emerald-200">XP {xp}</span>
              <button
                type="button"
                onClick={() => setScreen("setup")}
                className="rounded-full border border-slate-600 bg-slate-800 px-3 py-1.5 text-slate-100 hover:border-slate-400"
              >
                Back to setup
              </button>
            </div>
          </div>

          <div className="relative flex-1 overflow-hidden rounded-[32px] border border-slate-700 bg-[radial-gradient(circle_at_top,#1b2b5a_0%,#0b1225_35%,#040914_100%)] shadow-2xl shadow-slate-950/40">
            <div className="absolute inset-0 bg-[linear-gradient(135deg,rgba(17,24,39,0.2),rgba(14,165,233,0.05))]" />

            <div className="scene-grid absolute inset-0" />

            <div className="absolute left-10 top-10 rounded-2xl border border-slate-700 bg-slate-900/80 px-4 py-3 text-sm text-slate-200 shadow-lg backdrop-blur-md">
              <p className="text-xs uppercase tracking-[0.2em] text-cyan-300">Mission</p>
              <p className="mt-2 font-semibold text-white">Gate of Greetings</p>
              <p className="mt-1 text-slate-300">Print the greeting to open the gate.</p>
            </div>

            <div className="absolute inset-x-0 bottom-0 h-48 bg-gradient-to-t from-slate-950 via-slate-900/90 to-transparent" />

            <div className="absolute inset-x-0 bottom-0 h-24 bg-[linear-gradient(180deg,#1d4ed8_0%,#0b1120_100%)] opacity-90" />

            <div className="absolute bottom-28 left-16 h-40 w-40 rounded-[28px] border border-slate-400/40 bg-slate-700/60 shadow-[0_0_40px_rgba(14,165,233,0.2)]" />
            <div className="absolute bottom-28 left-20 h-28 w-28 rounded-[22px] border border-slate-500 bg-slate-800/80" />
            <div className="absolute bottom-28 left-24 h-4 w-20 rounded-full bg-cyan-400/80" />
            <div className="absolute bottom-28 left-20 h-24 w-4 rounded-full bg-cyan-200/80" />

            <div className="absolute bottom-16 right-24 h-32 w-44 rounded-3xl border border-slate-600 bg-slate-900/80 shadow-[0_0_30px_rgba(34,211,238,0.12)]" />
            <div className="absolute bottom-16 right-32 h-24 w-24 rounded-2xl border border-cyan-500/60 bg-slate-800/80" />
            <div className="absolute bottom-16 right-28 h-20 w-20 rounded-xl border border-cyan-400/50 bg-slate-900/70" />

            <div className={`citadel-gate ${gateOpen ? "opened" : ""}`}>
              <div className="gate-arch" />
            </div>

            <div className="absolute bottom-40 left-[52%] -translate-x-1/2 rounded-full border border-cyan-500/20 bg-slate-900/80 px-4 py-2 text-sm text-cyan-100 shadow-lg shadow-cyan-900/30 backdrop-blur">
              Click the workstation to open the coding interface.
            </div>

            <div className="absolute bottom-10 left-1/2 flex -translate-x-1/2 items-end gap-5">
              <div className="hero-mini-card">
                <img src={avatarAssets[selectedAvatar]} alt={selectedAvatar} />
                <span>{playerName}</span>
              </div>

              <button
                type="button"
                onClick={() => setWorkstationOpen(true)}
                className="workstation-button"
              >
                <span className="text-xs uppercase tracking-[0.25em] text-cyan-200">Workstation</span>
                <span className="mt-1 text-xl font-bold text-white">Open Coding Interface</span>
              </button>

              <div className="zyfo-mini-card">
                <img src={zyfoImage} alt="Zyfo companion" />
                <span>Zyfo</span>
              </div>
            </div>
          </div>

          {workstationOpen && (
            <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/70 backdrop-blur-sm">
              <div className="max-h-[90vh] w-[92vw] max-w-7xl overflow-hidden rounded-[28px] border border-slate-700 bg-slate-950 shadow-[0_0_80px_rgba(14,165,233,0.25)]">
                <div className="flex items-center justify-between border-b border-slate-800 bg-slate-900 px-6 py-4">
                  <div>
                    <p className="text-xs uppercase tracking-[0.25em] text-cyan-300">Workstation</p>
                    <h3 className="mt-1 text-2xl font-bold text-white">The First Spell</h3>
                  </div>
                  <button
                    type="button"
                    onClick={() => setWorkstationOpen(false)}
                    className="rounded-full border border-slate-600 bg-slate-800 px-3 py-1.5 text-sm font-medium text-white hover:border-slate-400"
                  >
                    Close
                  </button>
                </div>

                <div className="grid gap-0 lg:grid-cols-[1.35fr_0.65fr]">
                  <div className="border-r border-slate-800 p-4">
                    <div className="mb-3 flex items-center justify-between">
                      <div>
                        <p className="text-xs uppercase tracking-[0.25em] text-emerald-300">Mission brief</p>
                        <p className="mt-2 text-lg font-semibold text-white">Write a Python print statement that prints Hello, World!</p>
                      </div>
                      <div className="rounded-full bg-emerald-500/10 px-3 py-1 text-sm text-emerald-200">
                        {missionComplete ? "Mission Complete" : "In Progress"}
                      </div>
                    </div>

                    <div className="h-[420px] overflow-hidden rounded-2xl border border-slate-700 bg-[#161d2f]">
                      <Editor
                        height="100%"
                        defaultLanguage="python"
                        value={code}
                        onChange={(value) => setCode(value ?? defaultCode)}
                        theme="vs-dark"
                        options={{
                          minimap: { enabled: false },
                          fontSize: 18,
                          lineNumbersMinChars: 3,
                          padding: { top: 16, bottom: 16 },
                          roundedSelection: false,
                          scrollBeyondLastLine: false,
                          wordWrap: "on",
                        }}
                      />
                    </div>

                    <div className="mt-4 flex flex-wrap gap-3">
                      <button
                        type="button"
                        onClick={handleRunCode}
                        disabled={status === "running"}
                        className="rounded-xl bg-gradient-to-r from-cyan-500 to-emerald-400 px-5 py-3 text-base font-bold text-slate-950 transition hover:brightness-110 disabled:cursor-not-allowed disabled:opacity-60"
                      >
                        {status === "running" ? "Running..." : "Run Code"}
                      </button>
                      <button
                        type="button"
                        onClick={resetCode}
                        className="rounded-xl border border-slate-600 bg-slate-800 px-5 py-3 text-base font-medium text-white hover:border-slate-400"
                      >
                        Reset
                      </button>
                      <button
                        type="button"
                        onClick={() => setCode(defaultCode)}
                        className="rounded-xl border border-slate-600 bg-slate-800 px-5 py-3 text-base font-medium text-white hover:border-slate-400"
                      >
                        Retry
                      </button>
                    </div>
                  </div>

                  <aside className="bg-slate-900 p-4">
                    <div className="rounded-2xl border border-slate-700 bg-slate-950/80 p-4">
                      <p className="text-xs uppercase tracking-[0.2em] text-amber-300">Hint</p>
                      <p className="mt-2 text-sm text-slate-200">Use Python&apos;s print function. Example: print(&quot;Hello, World!&quot;)</p>
                    </div>

                    <div className="mt-4 rounded-2xl border border-slate-700 bg-slate-950/80 p-4">
                      <div className="flex items-center gap-3">
                        <img src={zyfoImage} alt="Zyfo expression" className="h-16 w-16 rounded-full object-cover" />
                        <div>
                          <p className="text-xs uppercase tracking-[0.2em] text-fuchsia-300">Zyfo</p>
                          <p className="text-base font-semibold text-white">{selectedPersonality}</p>
                        </div>
                      </div>
                      <p className="mt-3 text-sm text-slate-200">{dialogue}</p>
                    </div>

                    <div className="mt-4 rounded-2xl border border-slate-700 bg-slate-950/80 p-4">
                      <p className="text-xs uppercase tracking-[0.2em] text-cyan-300">Terminal</p>
                      <pre className="mt-3 max-h-52 overflow-auto whitespace-pre-wrap break-words text-sm text-cyan-100">
                        {terminal}
                      </pre>
                    </div>
                  </aside>
                </div>
              </div>
            </div>
          )}
        </section>
      )}
    </main>
  );
}
