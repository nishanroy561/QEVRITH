from src.evals.phase2_bench import run_phase2_benchmark


async def test_phase2_benchmark_mock_reproducible() -> None:
    first = await run_phase2_benchmark(seed=42, live=False)
    second = await run_phase2_benchmark(seed=42, live=False)

    assert first.seed == 42
    assert first.dataset_slice == second.dataset_slice
    assert first.baseline.resolved_rate == 0.0
    assert first.candidate.resolved_rate == 1.0
    assert first.candidate.test_tampering_rate == 0.0
    assert first.candidate.cost_usd == 0.0
    assert first.delta_resolved_rate == 1.0
