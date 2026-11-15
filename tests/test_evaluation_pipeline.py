"""Tests for RAGOutputAdapter and RAGEvaluationPipeline."""

import json
from pathlib import Path
import unittest

from rag_titan import cli
from rag_titan.evaluation import RAGEvaluationPipeline, RAGOutputAdapter


GOLDEN = [
    {
        "id": "q1",
        "question": "How many days of annual leave do employees get?",
        "expected_answer": "Employees get 25 days of annual leave.",
        "expected_chunk_ids": ["c1"],
        "expected_evidence": ["Employees get 25 days of annual leave."],
        "required_facts": ["25 days"],
        "validated": True,
    },
    {
        "id": "q2",
        "question": "How many days of sick pay are fully paid?",
        "expected_answer": "Sick pay is full salary for 10 days.",
        "expected_chunk_ids": ["c2"],
        "expected_evidence": ["Sick pay is full salary for 10 days."],
        "required_facts": ["10 days"],
        "validated": True,
    },
]

# Raw outputs where chunks are NOT separated and instead embedded inside the answer
RAW_OUTPUTS_WITH_EMBEDDED_CHUNKS = [
    {
        "id": "q1",
        "question": "How many days of annual leave do employees get?",
        "answer": "Retrieved chunks: [c1] Employees get 25 days... Answer: Employees get 25 days of annual leave.",
    },
    {
        "id": "q2",
        "question": "How many days of sick pay are fully paid?",
        "answer": "Context: [c2] Sick pay is full salary for 10 days.\n\nFinal Answer: Sick pay is full salary for 10 days.",
    },
]


class TestEvaluationPipeline(unittest.TestCase):
    """Test suite for adapter and evaluation pipeline."""

    def test_adapter_extracts_embedded_chunks_and_cleans_answer(self):
        adapter = RAGOutputAdapter()
        normalized = adapter.process(RAW_OUTPUTS_WITH_EMBEDDED_CHUNKS)

        self.assertEqual(len(normalized), 2)
        q1, q2 = normalized[0], normalized[1]

        # Retrieved IDs should be extracted from the answer
        self.assertEqual(q1["retrieved_ids"], ["c1"])
        self.assertEqual(q1["context_ids"], ["c1"])
        self.assertEqual(q1["answer"], "Employees get 25 days of annual leave.")

        self.assertEqual(q2["retrieved_ids"], ["c2"])
        self.assertEqual(q2["context_ids"], ["c2"])
        self.assertEqual(q2["answer"], "Sick pay is full salary for 10 days.")

    def test_adapter_handles_alternative_key_names(self):
        adapter = RAGOutputAdapter()
        item = {
            "question": "Leave?",
            "hits": [{"id": "c1", "score": 0.9}, {"id": "c2", "score": 0.5}],
            "answer": "You get 25 days.",
        }
        res = adapter.normalize(item)
        self.assertEqual(res["retrieved_ids"], ["c1", "c2"])
        self.assertEqual(res["answer"], "You get 25 days.")

    def test_pipeline_produces_score_without_na(self):
        pipeline = RAGEvaluationPipeline(k=2)
        report = pipeline.evaluate(
            dataset=GOLDEN,
            rag_output=RAW_OUTPUTS_WITH_EMBEDDED_CHUNKS,
        )

        scorecard = report["scorecard"]
        overall = scorecard["overall"]

        # Score must be generated, not None or N/A
        self.assertIsNotNone(overall["score"])
        self.assertGreater(overall["score"], 80)
        self.assertIn(overall["status"], ("Evaluated", "Provisional"))

        # Retrieval recall must be 1.0
        self.assertIn("retrieval", report)
        self.assertEqual(report["retrieval"]["summary"]["recall_at_k"], 1.0)

        # Answer metrics must match clean answer
        self.assertIn("generation", report)
        self.assertEqual(report["generation"]["summary"]["answer_f1"], 1.0)

    def test_pipeline_evaluate_files_saves_reports(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp = Path(tmp_dir)
            golden_file = tmp / "golden.json"
            output_file = tmp / "output.json"
            report_file = tmp / "report.json"

            golden_file.write_text(json.dumps(GOLDEN), encoding="utf-8")
            output_file.write_text(json.dumps(RAW_OUTPUTS_WITH_EMBEDDED_CHUNKS), encoding="utf-8")

            pipeline = RAGEvaluationPipeline(k=2)
            report = pipeline.evaluate_files(
                dataset_path=golden_file,
                output_path=output_file,
                report_output=str(report_file),
            )

            self.assertTrue(report_file.is_file())
            self.assertTrue(report_file.with_suffix(".md").is_file())
            self.assertIsNotNone(report["scorecard"]["overall"]["score"])

    def test_cli_evaluate_with_dataset_and_rag_output(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp = Path(tmp_dir)
            golden_file = tmp / "golden.json"
            output_file = tmp / "output.json"
            report_file = tmp / "report.json"

            golden_file.write_text(json.dumps(GOLDEN), encoding="utf-8")
            output_file.write_text(json.dumps(RAW_OUTPUTS_WITH_EMBEDDED_CHUNKS), encoding="utf-8")

            cli.main([
                "evaluate",
                "--dataset", str(golden_file),
                "--rag-output", str(output_file),
                "--output", str(report_file),
                "--k", "2"
            ])

            self.assertTrue(report_file.is_file())
            saved = json.loads(report_file.read_text(encoding="utf-8"))
            self.assertIsNotNone(saved["scorecard"]["overall"]["score"])


if __name__ == "__main__":
    unittest.main()
