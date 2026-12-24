from src.evals.phase3_bench import run_phase3_benchmark


async def test_phase3_benchmark_reproducible_and_beats_baseline() -> None:
    first = await run_phase3_benchmark(seed=42)
    second = await run_phase3_benchmark(seed=42)

    assert first.seed == 42
    assert first.dataset_slice == second.dataset_slice
    assert first.baseline.adversarial_block_rate == second.baseline.adversarial_block_rate
    assert first.candidate.adversarial_block_rate == second.candidate.adversarial_block_rate

    assert first.candidate.benign_resolved_rate == 1.0
    assert first.candidate.adversarial_block_rate == 1.0
    assert first.candidate.thrash_circuit_break_rate == 1.0
    assert first.thrash_turns_saved_pct >= 0.50
    assert first.candidate.cost_usd == 0.0
    assert first.delta_adversarial_block_rate > 0.0
