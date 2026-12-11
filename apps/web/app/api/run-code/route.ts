import { NextResponse } from "next/server";
import { spawn } from "node:child_process";
import { unlinkSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const FORBIDDEN_PATTERNS = [
  /\bimport\s+(os|socket|subprocess|shlex|requests)\b/i,
  /\bfrom\s+(os|socket|subprocess|shlex|requests)\b/i,
  /__import__\s*\(/i,
  /open\s*\(/i,
  /pathlib\./i,
];

function isUnsafe(code: string) {
  return FORBIDDEN_PATTERNS.some((pattern) => pattern.test(code));
}

function runPython(filePath: string): Promise<{ stdout: string; stderr: string; exitCode: number }> {
  return new Promise((resolve, reject) => {
    const pythonExecutable = process.env.PYTHON || "python";
    const child = spawn(
      /* turbopackIgnore: true */ pythonExecutable,
      ["-I", filePath],
      {
        env: {
          ...process.env,
          PYTHONPATH: "",
          PYTHONHOME: "",
        },
        stdio: ["pipe", "pipe", "pipe"],
      },
    );

    let stdout = "";
    let stderr = "";
    let finished = false;

    const timeout = setTimeout(() => {
      if (!finished) {
        finished = true;
        child.kill("SIGKILL");
        reject(new Error("Python execution timed out after 2000ms."));
      }
    }, 2000);

    child.stdout.on("data", (chunk) => {
      stdout += chunk.toString();
    });

    child.stderr.on("data", (chunk) => {
      stderr += chunk.toString();
    });

    child.on("error", (error) => {
      if (!finished) {
        finished = true;
        clearTimeout(timeout);
        reject(error);
      }
    });

    child.on("close", (code) => {
      if (!finished) {
        finished = true;
        clearTimeout(timeout);
        resolve({ stdout, stderr, exitCode: code ?? 1 });
      }
    });
  });
}

export async function POST(request: Request) {
  try {
    const body = (await request.json()) as { code?: string };
    const code = typeof body.code === "string" ? body.code : "";

    if (!code.trim()) {
      return NextResponse.json({ error: "No Python code was provided." }, { status: 400 });
    }

    if (isUnsafe(code)) {
      return NextResponse.json(
        {
          error:
            "This development runner blocks file, process, and network access. Write a simple Python print statement for the mission.",
          stderr: "Sandbox restriction triggered.",
        },
        { status: 400 },
      );
    }

    const tempFile = join(tmpdir(), `syntaxland-${Date.now()}-${Math.random().toString(16).slice(2)}.py`);

    writeFileSync(tempFile, code, "utf8");

    try {
      const result = await runPython(tempFile);
      return NextResponse.json({
        stdout: result.stdout.trimEnd(),
        stderr: result.stderr.trimEnd(),
        exitCode: result.exitCode,
        success: result.exitCode === 0,
      });
    } finally {
      unlinkSync(tempFile);
    }
  } catch (error) {
    const message = error instanceof Error ? error.message : "Python execution failed.";
    return NextResponse.json({ error: message }, { status: 500 });
  }
}
