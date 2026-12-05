#!/usr/bin/env python3
"""autoresearch-authoring 回归测试。

三个测试套件：
1. `TestQualityGates` — 质量门槛校验器的正反例（合成包）。
2. `TestArtifactRecovery` — 产物回收校验器的正反例（合成包）。
3. `TestRealPackageCalibration` — 对真实四题的校准回归（仅在真实包存在时运行）。

运行：
    python3 -m pytest skills/autoresearch-authoring/tests/ -q
    python3 skills/autoresearch-authoring/tests/test_authoring_checks.py
"""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = SKILL_ROOT / "scripts"
for _p in (str(SCRIPTS_DIR),):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import check_artifact_recovery as ar  # type: ignore  # noqa: E402
import check_quality_gates as qg  # type: ignore  # noqa: E402

REAL_SUBMISSIONS = Path("/home/baimo/projects/01-论文包/submissions")


# --------------------------------------------------------------------------- helpers
_UNSET = object()


def _make_task(
    root: Path,
    *,
    name: str = "autoresearch/demo",
    artifacts: list[str] | None | object = _UNSET,
    with_pyc: bool = False,
    with_crlf_sh: bool = False,
    add_storage_mb: bool = False,
) -> Path:
    ht = root / "workspace" / "harbor_task"
    (ht / "environment" / "starter").mkdir(parents=True, exist_ok=True)
    (ht / "environment" / "public_eval").mkdir(parents=True, exist_ok=True)
    (ht / "tests").mkdir(parents=True, exist_ok=True)
    (ht / "solution").mkdir(parents=True, exist_ok=True)

    # `_UNSET` -> write the standard submission surface (positive path).
    # `None`  -> omit the field entirely (negative test for missing artifacts).
    if artifacts is _UNSET:
        artifacts = ["/workspace/solution"]
    if artifacts is None:
        artifacts_line = ""
    else:
        artifacts_line = f'artifacts = {json.dumps(artifacts)}\n'
    storage = "storage_mb = 32768\n" if add_storage_mb else ""
    toml = (
        f"{artifacts_line}\n"
        '[task]\n'
        f'name = "{name}"\n'
        'title = "Demo"\n'
        'metric = "score"\n'
        'metric_direction = "maximize"\n'
        "\n[agent]\ntimeout_sec = 43200\n"
        "\n[environment]\n"
        'gpus = 1\n'
        'gpu_types = ["H20", "RTX 4080 SUPER"]\n'
        f"{storage}"
        "\n[verifier]\ntimeout_sec = 3600\nenvironment_mode = \"separate\"\n"
    )
    (ht / "task.toml").write_text(toml, encoding="utf-8")
    (ht / "instruction.md").write_text(
        "# Demo\n\n## Goal\nDo something.\n\n## Allowed Scope\n"
        "You may change model modules, loss function and sampling strategy.\n",
        encoding="utf-8",
    )
    (ht / "environment" / "Dockerfile").write_text("FROM python:3.11\n", encoding="utf-8")
    (ht / "tests" / "grader.py").write_text("CANDIDATE = '/workspace/solution'\n", encoding="utf-8")
    sh = "#!/bin/bash\npython3 grader.py\n"
    if with_crlf_sh:
        sh = "#!/bin/bash\r\npython3 grader.py\r\n"
    (ht / "tests" / "test.sh").write_text(sh, encoding="utf-8", newline="")
    if with_pyc:
        (ht / "tests" / "__pycache__").mkdir(exist_ok=True)
        (ht / "tests" / "__pycache__" / "grader.cpython-311.pyc").write_bytes(b"\x00")
    return root


def _make_evidence(
    root: Path,
    b_vals: list[float] | None = None,
    r_vals: list[float] | None = None,
    upper: float | None = 100.0,
    with_summary: bool = True,
    with_run_summary: bool = True,
) -> None:
    b_vals = b_vals if b_vals is not None else [60.0, 61.0, 62.0]
    r_vals = r_vals if r_vals is not None else [75.0, 76.0, 77.0]
    oe = root / "optimization_evidence"
    for label, vals in (("baseline_runs", b_vals), ("reference_runs", r_vals)):
        for i, v in enumerate(vals, 1):
            sd = oe / label / f"seed_{i}"
            sd.mkdir(parents=True, exist_ok=True)
            (sd / "result.json").write_text(
                json.dumps({"seed": i, "episode_reward_mean": v}), encoding="utf-8"
            )
            (sd / "train.log").write_text(f"final metric {v}\n", encoding="utf-8")
    if with_summary:
        b_mean = sum(b_vals) / len(b_vals)
        r_mean = sum(r_vals) / len(r_vals)
        (oe / "comparison_summary.json").write_text(
            json.dumps(
                {
                    "schema_version": 2,
                    "baseline": {"mean": b_mean},
                    "reference": {"mean": r_mean},
                    "upper": upper,
                }
            ),
            encoding="utf-8",
        )
    if with_run_summary:
        ee = root / "expert_evidence"
        ee.mkdir(parents=True, exist_ok=True)
        (ee / "run_summary.json").write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "task_binding": {"task_content_sha256": "a" * 64},
                }
            ),
            encoding="utf-8",
        )


# --------------------------------------------------------------------------- 1. quality gates
class TestQualityGates(unittest.TestCase):
    def test_g03_pass_on_well_formed_evidence(self):
        with tempfile.TemporaryDirectory() as td:
            root = _make_task(Path(td) / "pkg")
            _make_evidence(root)
            rep = qg.check(root)
            self.assertEqual(rep["gates"]["G03"]["status"], "PASS", rep["gates"]["G03"])
            # 均值 61 -> 76, U=100 => (76-61)/(100-61) = 0.3846
            self.assertAlmostEqual(rep["gates"]["G03"]["reference_normalized"], 0.384615, places=5)

    def test_g03_fails_when_delta_not_significant(self):
        with tempfile.TemporaryDirectory() as td:
            root = _make_task(Path(td) / "pkg")
            # Baseline 有很大波动，Reference 提升很小
            _make_evidence(root, b_vals=[10.0, 100.0, 50.0], r_vals=[55.0, 55.0, 55.0], upper=200.0)
            rep = qg.check(root)
            self.assertEqual(rep["gates"]["G03"]["status"], "FAIL", rep["gates"]["G03"])

    def test_g03_fails_when_normalized_out_of_band(self):
        with tempfile.TemporaryDirectory() as td:
            root = _make_task(Path(td) / "pkg")
            # Reference 归一化 0.95 > 0.8
            _make_evidence(root, b_vals=[10.0, 11.0, 12.0], r_vals=[100.0, 100.0, 100.0], upper=110.0)
            rep = qg.check(root)
            self.assertEqual(rep["gates"]["G03"]["status"], "FAIL", rep["gates"]["G03"])

    def test_g03_incomplete_when_evidence_missing(self):
        with tempfile.TemporaryDirectory() as td:
            root = _make_task(Path(td) / "pkg")
            # 不建 optimization_evidence
            rep = qg.check(root)
            self.assertEqual(rep["gates"]["G03"]["status"], "INCOMPLETE", rep["gates"]["G03"])

    def test_g03_detects_hand_filled_summary(self):
        with tempfile.TemporaryDirectory() as td:
            root = _make_task(Path(td) / "pkg")
            _make_evidence(root)
            # 篡改 summary 的 baseline.mean
            p = root / "optimization_evidence" / "comparison_summary.json"
            data = json.loads(p.read_text(encoding="utf-8"))
            data["baseline"]["mean"] = 999.0
            p.write_text(json.dumps(data), encoding="utf-8")
            rep = qg.check(root)
            self.assertEqual(rep["gates"]["G03"]["status"], "FAIL", rep["gates"]["G03"])
            self.assertTrue(any("不一致" in x for x in rep["gates"]["G03"]["issues"]))

    def test_g01_flags_hyperparam_only_instruction(self):
        with tempfile.TemporaryDirectory() as td:
            root = _make_task(Path(td) / "pkg")
            _make_evidence(root)
            inst = root / "workspace/harbor_task/instruction.md"
            inst.write_text("# Demo\n\n## Allowed Scope\n仅允许调整学习率与训练轮数。\n", encoding="utf-8")
            rep = qg.check(root)
            self.assertEqual(rep["gates"]["G01"]["status"], "INCOMPLETE", rep["gates"]["G01"])
            self.assertTrue(any("超参" in x for x in rep["gates"]["G01"]["issues"]))

    def test_g02_flags_missing_starter(self):
        with tempfile.TemporaryDirectory() as td:
            root = _make_task(Path(td) / "pkg")
            _make_evidence(root)
            import shutil
            shutil.rmtree(root / "workspace/harbor_task/environment/starter")
            rep = qg.check(root)
            self.assertEqual(rep["gates"]["G02"]["status"], "INCOMPLETE", rep["gates"]["G02"])

    def test_multi_dataset_metric_averaging(self):
        with tempfile.TemporaryDirectory() as td:
            root = _make_task(Path(td) / "pkg")
            oe = root / "optimization_evidence"
            for label, vals in (("baseline_runs", [60.0, 62.0, 64.0]), ("reference_runs", [70.0, 72.0, 74.0])):
                for i, v in enumerate(vals, 1):
                    sd = oe / label / f"seed_{i}"
                    sd.mkdir(parents=True, exist_ok=True)
                    # 两个数据集，均值刚好等于 v
                    (sd / "result.json").write_text(
                        json.dumps(
                            {
                                "seed": i,
                                "training": {
                                    "per_dataset": {
                                        "cora": {"hidden_test_acc": v - 1},
                                        "citeseer": {"hidden_test_acc": v + 1},
                                    }
                                },
                            }
                        ),
                        encoding="utf-8",
                    )
                    (sd / "train.log").write_text("ok\n", encoding="utf-8")
            (oe / "comparison_summary.json").write_text(
                json.dumps({"baseline": {"mean": 62.0}, "reference": {"mean": 72.0}, "upper": 100.0}),
                encoding="utf-8",
            )
            rep = qg.check(root)
            self.assertEqual(rep["gates"]["G03"]["status"], "PASS", rep["gates"]["G03"])
            self.assertAlmostEqual(rep["gates"]["G03"]["baseline_mean"], 62.0, places=4)


# --------------------------------------------------------------------------- 2. artifact recovery
class TestArtifactRecovery(unittest.TestCase):
    def test_pass_on_complete_package(self):
        with tempfile.TemporaryDirectory() as td:
            root = _make_task(Path(td) / "pkg")
            _make_evidence(root)
            rep = ar.check(root)
            self.assertEqual(rep["overall"], "PASS", rep)

    def test_fail_when_artifacts_missing(self):
        with tempfile.TemporaryDirectory() as td:
            root = _make_task(Path(td) / "pkg", artifacts=None)
            _make_evidence(root)
            rep = ar.check(root)
            self.assertEqual(rep["declaration"]["status"], "FAIL", rep["declaration"])
            self.assertTrue(any("artifacts" in x for x in rep["declaration"]["issues"]))

    def test_fail_when_task_name_lacks_org(self):
        with tempfile.TemporaryDirectory() as td:
            root = _make_task(Path(td) / "pkg", name="demo-without-org")
            _make_evidence(root)
            rep = ar.check(root)
            self.assertEqual(rep["declaration"]["status"], "FAIL", rep["declaration"])
            self.assertTrue(any("org" in x for x in rep["declaration"]["issues"]))

    def test_fail_when_pyc_present(self):
        with tempfile.TemporaryDirectory() as td:
            root = _make_task(Path(td) / "pkg", with_pyc=True)
            _make_evidence(root)
            rep = ar.check(root)
            self.assertEqual(rep["evidence"]["status"], "FAIL", rep["evidence"])
            self.assertTrue(any("pyc" in x.lower() for x in rep["evidence"]["issues"]))

    def test_fail_when_executable_sh_has_crlf(self):
        with tempfile.TemporaryDirectory() as td:
            root = _make_task(Path(td) / "pkg", with_crlf_sh=True)
            _make_evidence(root)
            rep = ar.check(root)
            self.assertEqual(rep["evidence"]["status"], "FAIL", rep["evidence"])
            self.assertTrue(any("CRLF" in x for x in rep["evidence"]["issues"]))

    def test_crlf_in_evidence_dir_is_not_failure(self):
        """expert_evidence/ 下的 .sh 不参与运行，不应判失败（真实 2768 情形）。"""
        with tempfile.TemporaryDirectory() as td:
            root = _make_task(Path(td) / "pkg")
            _make_evidence(root)
            bm = root / "expert_evidence" / "best_method"
            bm.mkdir(parents=True, exist_ok=True)
            (bm / "run.sh").write_text("#!/bin/bash\r\necho hi\r\n", encoding="utf-8", newline="")
            rep = ar.check(root)
            self.assertEqual(rep["evidence"]["status"], "PASS", rep["evidence"])

    def test_storage_mb_is_advisory_not_failure(self):
        """storage_mb 是 observation-only，不应单独判 FAIL（真实 0340-v42 情形）。"""
        with tempfile.TemporaryDirectory() as td:
            root = _make_task(Path(td) / "pkg", add_storage_mb=True)
            _make_evidence(root)
            rep = ar.check(root)
            self.assertEqual(rep["declaration"]["status"], "PASS", rep["declaration"])
            self.assertTrue(any("storage_mb" in x for x in rep["declaration"].get("advisories", [])))

    def test_incomplete_when_run_summary_missing(self):
        with tempfile.TemporaryDirectory() as td:
            root = _make_task(Path(td) / "pkg")
            _make_evidence(root, with_run_summary=False)
            rep = ar.check(root)
            self.assertEqual(rep["evidence"]["status"], "FAIL", rep["evidence"])
            self.assertTrue(any("run_summary" in x for x in rep["evidence"]["issues"]))


# --------------------------------------------------------------------------- 3. real package calibration
@unittest.skipUnless(REAL_SUBMISSIONS.is_dir(), "真实提交包目录不存在")
class TestRealPackageCalibration(unittest.TestCase):
    """对四份线上终版包的校准回归——这些包官方静态质检全部通过。

    预期的 G03 归一化值与包内记录逐位一致；若本套校验器改动后偏离，说明改坏了。
    """

    CASES = {
        "0340-完整提交包-v42.zip": {"normalized": 0.249961, "sigma_b": 0.063992},
        "0823-完整提交包-v57.zip": {"normalized": 0.684971, "sigma_b": 0.538033},
        "2001-完整提交包-v66.zip": {"normalized": 0.376886, "sigma_b": 0.042972},
        "2768-完整提交包-v34.zip": {"normalized": 0.619341, "sigma_b": 2.098412},
    }

    def test_four_final_packages_pass_both_checks(self):
        for fname, expect in self.CASES.items():
            zip_path = REAL_SUBMISSIONS / fname
            if not zip_path.is_file():
                self.skipTest(f"缺 {fname}")
            with self.subTest(package=fname):
                qrep = qg.check(zip_path)
                g03 = qrep["gates"]["G03"]
                self.assertEqual(g03["status"], "PASS", (fname, g03))
                self.assertAlmostEqual(
                    g03["reference_normalized"], expect["normalized"], places=5, msg=fname
                )
                self.assertAlmostEqual(g03["sigma_b"], expect["sigma_b"], places=5, msg=fname)

                arep = ar.check(zip_path)
                self.assertEqual(arep["overall"], "PASS", (fname, arep))


if __name__ == "__main__":
    unittest.main(verbosity=2)
