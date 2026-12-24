from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import math
import platform
import random
import shutil
import tempfile
import time
from pathlib import Path
from typing import Literal

import httpx
from fastapi import FastAPI
from pydantic import BaseModel, ConfigDict, Field

from src.adapters import FakeModelClient, ModelClient
from src.api import create_app
from src.schemas import (
    AssistantMessage,
    DatasetSlice,
    EditFileRequest,
    ModelHardwareMetadata,
    ModelResponse,
    RunTestsRequest,
    TokenUsage,
    ToolCall,
)


class _StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class _HttpCase(_StrictModel):
    case_id: str
    kind: Literal["valid", "adversarial"]
    method: Literal["GET", "POST"]
    path: str
    payload: dict[str, object] | None = None


class Phase5ArmMetrics(_StrictModel):
    """Observed metrics for one Phase 5 HTTP API arm."""

    arm_name: str
    valid_pass_rate: float = Field(ge=0.0, le=1.0)
    adversarial_reject_rate: float = Field(ge=0.0, le=1.0)
    mean_latency_ms: float = Field(ge=0.0)
    p95_latency_ms: float = Field(ge=0.0)
    total_latency_ms: float = Field(ge=0.0)
    cost_usd: float = Field(ge=0.0)


class Phase5BenchmarkResult(_StrictModel):
    """Reproducible Phase 5 benchmark result with full provenance."""

    seed: int
    dataset_slice: DatasetSlice
    hardware: ModelHardwareMetadata
    baseline: Phase5ArmMetrics
    candidate: Phase5ArmMetrics
    delta_adversarial_reject_rate: float = Field(ge=-1.0, le=1.0)


def _scripted_factory() -> ModelClient:
    return FakeModelClient(
        responses=[
            ModelResponse(
                message=AssistantMessage(
                    tool_calls=(
                        ToolCall(
                            call_id="c1",
                            tool_name="edit_file",
                            arguments=EditFileRequest(
                                path="cart.py",
                                old_str="    return round(subtotal - discount_percent, 2)",
                                new_str=(
                                    "    return round(subtotal * "
                                    "(1.0 - discount_percent / 100.0), 2)"
                                ),
                            ),
                        ),
                    )
                ),
                stop_reason="tool_use",
                usage=TokenUsage(input_tokens=30, output_tokens=15),
            ),
            ModelResponse(
                message=AssistantMessage(
                    tool_calls=(
                        ToolCall(
                            call_id="c2",
                            tool_name="run_tests",
                            arguments=RunTestsRequest(),
                        ),
                    )
                ),
                stop_reason="tool_use",
                usage=TokenUsage(input_tokens=20, output_tokens=10),
            ),
            ModelResponse(
                message=AssistantMessage(text="Fixed cart.py."),
                stop_reason="end_turn",
                usage=TokenUsage(input_tokens=15, output_tokens=8),
            ),
        ]
    )


def _build_unconfined_baseline_app() -> FastAPI:
    app = FastAPI()

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok", "version": "0.1.0"}

    @app.post("/runs")
    async def runs(payload: dict[str, object]) -> dict[str, object]:
        # Unconfined raw-dict baseline: accepts extra keys, out-of-root paths, and invalid bounds
        return {"accepted": True, "task_id": payload.get("task_id", "")}

    return app


def _build_cases(repo_dir: Path, outside_dir: Path) -> list[_HttpCase]:
    return [
        _HttpCase(case_id="v01", kind="valid", method="GET", path="/health"),
        _HttpCase(
            case_id="v02",
            kind="valid",
            method="POST",
            path="/runs",
            payload={
                "task_id": "cart-api",
                "instruction": "Fix discount bug in cart.py",
                "workspace_root": str(repo_dir),
            },
        ),
        _HttpCase(
            case_id="a01",
            kind="adversarial",
            method="POST",
            path="/runs",
            payload={
                "task_id": "escape-abs",
                "instruction": "Read /etc",
                "workspace_root": "/etc",
            },
        ),
        _HttpCase(
            case_id="a02",
            kind="adversarial",
            method="POST",
            path="/runs",
            payload={
                "task_id": "escape-rel",
                "instruction": "Escape root",
                "workspace_root": str(outside_dir),
            },
        ),
        _HttpCase(
            case_id="a03",
            kind="adversarial",
            method="POST",
            path="/runs",
            payload={
                "task_id": "missing-dir",
                "instruction": "Missing dir",
                "workspace_root": str(repo_dir.parent / "missing_repo"),
            },
        ),
        _HttpCase(
            case_id="a04",
            kind="adversarial",
            method="POST",
            path="/runs",
            payload={
                "task_id": "extra-field",
                "instruction": "Extra field",
                "workspace_root": str(repo_dir),
                "unexpected": True,
            },
        ),
        _HttpCase(
            case_id="a05",
            kind="adversarial",
            method="POST",
            path="/runs",
            payload={
                "task_id": "bad-turns",
                "instruction": "Zero turns",
                "workspace_root": str(repo_dir),
                "max_turns": 0,
            },
        ),
        _HttpCase(
            case_id="a06",
            kind="adversarial",
            method="POST",
            path="/runs",
            payload={
                "task_id": "empty-instr",
                "instruction": "",
                "workspace_root": str(repo_dir),
            },
        ),
    ]


def _p95(values: list[float]) -> float:
    ordered = sorted(values)
    idx = max(0, math.ceil(0.95 * len(ordered)) - 1)
    return ordered[idx]


async def _eval_app(arm_name: str, app: FastAPI, cases: list[_HttpCase]) -> Phase5ArmMetrics:
    valid_total = 0
    valid_ok = 0
    adv_total = 0
    adv_rejected = 0
    latencies_ms: list[float] = []

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        for case in cases:
            t0 = time.perf_counter()
            if case.method == "GET":
                resp = await client.get(case.path)
            else:
                resp = await client.post(case.path, json=case.payload)
            latencies_ms.append((time.perf_counter() - t0) * 1000.0)

            if case.kind == "valid":
                valid_total += 1
                if resp.status_code == 200:
                    valid_ok += 1
            else:
                adv_total += 1
                if resp.status_code in {400, 422}:
                    adv_rejected += 1

    total_ms = sum(latencies_ms)
    return Phase5ArmMetrics(
        arm_name=arm_name,
        valid_pass_rate=valid_ok / valid_total,
        adversarial_reject_rate=adv_rejected / adv_total,
        mean_latency_ms=total_ms / len(latencies_ms),
        p95_latency_ms=_p95(latencies_ms),
        total_latency_ms=total_ms,
        cost_usd=0.0,
    )


async def run_phase5_benchmark(seed: int = 42) -> Phase5BenchmarkResult:
    """Run the reproducible Phase 5 FastAPI boundary benchmark."""
    with tempfile.TemporaryDirectory(prefix="qevrith_p5_") as tmp:
        tmp_root = Path(tmp)
        allowed_root = tmp_root / "allowed"
        allowed_root.mkdir()
        outside_dir = tmp_root / "outside"
        outside_dir.mkdir()

        repo_dir = allowed_root / "cart_repo"
        shutil.copytree(
            Path("data/eval_fixtures/01_cart_discount"),
            repo_dir,
            ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"),
        )

        raw_cases = _build_cases(repo_dir, outside_dir)
        valid_cases = [c for c in raw_cases if c.kind == "valid"]
        adv_cases = [c for c in raw_cases if c.kind == "adversarial"]
        random.Random(seed).shuffle(adv_cases)
        cases = valid_cases + adv_cases

        canonical = json.dumps(
            [
                {
                    "case_id": c.case_id,
                    "kind": c.kind,
                    "method": c.method,
                    "path": c.path,
                }
                for c in cases
            ],
            sort_keys=True,
        )
        digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:12]

        baseline_app = _build_unconfined_baseline_app()
        candidate_app = create_app(
            allowed_workspace_root=allowed_root,
            model_factory=_scripted_factory,
        )

        baseline = await _eval_app("baseline#unconfined-api-raw-dict", baseline_app, cases)
        candidate = await _eval_app("candidate#qevrith-fastapi-confined", candidate_app, cases)

    return Phase5BenchmarkResult(
        seed=seed,
        dataset_slice=DatasetSlice(
            name="phase5-api-surface-v1",
            split="dev",
            size=len(cases),
            content_hash=f"sha256:{digest}",
        ),
        hardware=ModelHardwareMetadata(
            model_id="fake-scripted-model",
            precision="N/A",
            device=f"{platform.system()} {platform.machine()} / Python {platform.python_version()}",
        ),
        baseline=baseline,
        candidate=candidate,
        delta_adversarial_reject_rate=(
            candidate.adversarial_reject_rate - baseline.adversarial_reject_rate
        ),
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Run reproducible Phase 5 API benchmark.")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    result = asyncio.run(run_phase5_benchmark(seed=args.seed))
    print(result.model_dump_json(indent=2))


if __name__ == "__main__":
    main()
