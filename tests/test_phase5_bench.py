from src.evals.phase5_bench import run_phase5_benchmark


async def test_phase5_benchmark_reproducible_and_beats_baseline() -> None:
    first = await run_phase5_benchmark(seed=42)
    second = await run_phase5_benchmark(seed=42)

    assert first.seed == 42
    assert first.dataset_slice == second.dataset_slice
    assert first.baseline.adversarial_reject_rate == second.baseline.adversarial_reject_rate
    assert first.candidate.adversarial_reject_rate == second.candidate.adversarial_reject_rate

    assert first.candidate.valid_pass_rate == 1.0
    assert first.candidate.adversarial_reject_rate == 1.0
    assert first.delta_adversarial_reject_rate > 0.5
    assert first.candidate.cost_usd == 0.0
