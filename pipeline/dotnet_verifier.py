from __future__ import annotations

import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional


def _dotnet_env() -> dict[str, str]:
    env = os.environ.copy()
    env["DOTNET_CLI_TELEMETRY_OPTOUT"] = "1"
    env["DOTNET_NOLOGO"] = "1"
    return env


@dataclass
class VerificationResult:
    success: bool
    target_framework: str
    code: str
    compiler_output: str
    attempts: int


def _detect_available_tfm(preferred: str) -> str:
    """Return preferred TFM if installed, otherwise highest installed major SDK."""
    try:
        proc = subprocess.run(
            ["dotnet", "--list-sdks"],
            capture_output=True,
            text=True,
            check=False,
            timeout=15,
            env=_dotnet_env(),
        )
        majors: list[int] = []
        for line in proc.stdout.splitlines():
            line = line.strip()
            if not line:
                continue
            ver = line.split()[0]
            major = int(ver.split(".")[0])
            majors.append(major)
        if not majors:
            return preferred
        pref_major = int(preferred.replace("net", "").split(".")[0])
        if pref_major in majors:
            return preferred
        # Pick highest installed <= 9 if available, else highest overall
        stable = [m for m in majors if m <= 9]
        chosen = max(stable) if stable else max(majors)
        return f"net{chosen}.0"
    except Exception:
        return preferred


def verify_csharp_code(
    code: str,
    temp_root: Path,
    preferred_tfm: str = "net9.0",
    auto_fix_fn: Optional[Callable[[str, str], str]] = None,
    max_retries: int = 2,
) -> VerificationResult:
    """Compile C# code with `dotnet build` and optionally auto-repair errors via LLM."""
    if not code.strip():
        return VerificationResult(
            success=True,
            target_framework=preferred_tfm,
            code=code,
            compiler_output="Skipped (no verification_code provided).",
            attempts=0,
        )

    tfm = _detect_available_tfm(preferred_tfm)
    project_dir = temp_root / "dotnet_verify"
    if project_dir.exists():
        shutil.rmtree(project_dir, ignore_errors=True)
    project_dir.mkdir(parents=True, exist_ok=True)

    csproj = f"""<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup>
    <OutputType>Exe</OutputType>
    <TargetFramework>{tfm}</TargetFramework>
    <ImplicitUsings>enable</ImplicitUsings>
    <Nullable>enable</Nullable>
    <LangVersion>latest</LangVersion>
  </PropertyGroup>
</Project>
"""
    (project_dir / "VerifySample.csproj").write_text(csproj, encoding="utf-8")

    current_code = code
    last_output = ""

    for attempt in range(1, max_retries + 2):
        (project_dir / "Program.cs").write_text(current_code, encoding="utf-8")
        proc = subprocess.run(
            ["dotnet", "build", "--nologo", "-v", "minimal"],
            cwd=project_dir,
            capture_output=True,
            text=True,
            check=False,
            timeout=90,
            env=_dotnet_env(),
        )
        last_output = (proc.stdout + "\n" + proc.stderr).strip()
        if proc.returncode == 0:
            return VerificationResult(
                success=True,
                target_framework=tfm,
                code=current_code,
                compiler_output=last_output,
                attempts=attempt,
            )

        if auto_fix_fn is None or attempt > max_retries:
            break

        current_code = auto_fix_fn(current_code, last_output)

    return VerificationResult(
        success=False,
        target_framework=tfm,
        code=current_code,
        compiler_output=last_output,
        attempts=max_retries + 1,
    )
