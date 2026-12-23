from src.evals.phase1_bench import run_phase1_benchmark


def test_phase1_benchmark_reproducible_and_beats_baseline() -> None:
    first = run_phase1_benchmark(seed=42)
    second = run_phase1_benchmark(seed=42)

    assert first.seed == 42
    assert first.dataset_slice == second.dataset_slice
    assert first.baseline.adversarial_block_rate == second.baseline.adversarial_block_rate
    assert first.candidate.adversarial_block_rate == second.candidate.adversarial_block_rate

    assert first.candidate.benign_pass_rate == 1.0
    assert first.candidate.adversarial_block_rate == 1.0
    assert first.candidate.mutation_integrity_rate == 1.0
    assert first.candidate.p95_latency_ms < 5.0
    assert first.candidate.cost_usd == 0.0
    assert first.delta_adversarial_block_rate > 0.0
