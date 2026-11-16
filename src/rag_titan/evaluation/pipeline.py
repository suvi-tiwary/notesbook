"""
RAGEvaluationPipeline and RAGOutputAdapter:
Modular, OOP adapter and pipeline to evaluate RAG outputs against a dataset file.

    from rag_titan.evaluation import RAGEvaluationPipeline

    pipeline = RAGEvaluationPipeline(k=5)
    report = pipeline.evaluate_files("golden.json", "rag_output.json")
"""

import json
from pathlib import Path
import re

from rag_titan.evaluation.golden import GOLD_KEYS, load_golden
from rag_titan.evaluation.rag_evaluator import RAGEvaluator
from rag_titan.evaluation.reports.manager import ReportManager

# matches chunk citations like [c1], [chunk_0], or [policy_p1]
CHUNK_ID_PATTERN = re.compile(r"\[([a-zA-Z0-9_\-]+)\]")
PREFIX_PATTERN = re.compile(
    r"^(?:retrieved\s+chunks?|context|sources?|evidence):\s*.*?(?:answer|final\s+answer):\s*",
    re.IGNORECASE | re.DOTALL,
)


class RAGOutputAdapter:
    """Extracts clean answers and separates retrieved chunk IDs from raw outputs."""

    def normalize(self, raw_item):
        """Convert one raw RAG output item into a clean run dict for evaluation."""
        if not isinstance(raw_item, dict):
            raise ValueError(f"Every RAG output must be a dict, got {type(raw_item).__name__}")

        raw_answer = str(raw_item.get("answer") or "")
        retrieved_ids = self._extract_chunk_ids(raw_item, raw_answer)
        clean_answer = self._clean_answer(raw_answer)

        run = {
            "retrieved_ids": retrieved_ids,
            "context_ids": list(raw_item.get("context_ids") or retrieved_ids),
            "answer": clean_answer,
            "raw_answer": raw_answer,
        }
        for key in ("id", "question", "citations", "latency_ms", "retrieval_latency_ms",
                    "generation_latency_ms", "cost_usd", "total_tokens"):
            if key in raw_item and raw_item[key] is not None:
                run[key] = raw_item[key]
        return run

    def _extract_chunk_ids(self, item, answer_text):
        """Find chunk IDs from explicit keys, chunk dicts, or bracketed markers in text."""
        for key in ("retrieved_ids", "retrieved_chunk_ids", "retrieved_chunks",
                    "chunks", "sources", "hits", "context_ids"):
            if key in item and item[key]:
                return self._to_id_list(item[key])
        return list(dict.fromkeys(CHUNK_ID_PATTERN.findall(answer_text)))

    def _to_id_list(self, values):
        """Extract string IDs from a list of strings or chunk dicts."""
        ids = []
        for val in values:
            if isinstance(val, dict):
                chunk_id = val.get("id") or val.get("chunk_id")
                if chunk_id is not None:
                    ids.append(str(chunk_id))
            elif isinstance(val, (str, int)):
                ids.append(str(val))
        return list(dict.fromkeys(ids))

    def _clean_answer(self, text):
        """Strip chunk dumps or prompt prefixes so only the final answer remains."""
        if not text:
            return ""
        stripped = PREFIX_PATTERN.sub("", text).strip()
        if stripped and stripped != text.strip():
            return stripped
        for marker in ("Answer:", "ANSWER:", "Final Answer:", "Response:"):
            if marker in text:
                return text.split(marker, 1)[-1].strip()
        return text.strip()

    def process(self, raw_outputs):
        """Normalize a list of raw output records or a path to a JSON file."""
        if isinstance(raw_outputs, (str, Path)):
            raw_outputs = json.loads(Path(raw_outputs).read_text(encoding="utf-8"))
        if isinstance(raw_outputs, dict) and "runs" in raw_outputs:
            raw_outputs = raw_outputs["runs"]
        if not isinstance(raw_outputs, list):
            raise ValueError("RAG outputs must be a list of records or contain a 'runs' list")
        return [self.normalize(item) for item in raw_outputs]


class RAGEvaluationPipeline:
    """Coordinates dataset loading, RAG output normalization, and stage evaluation."""

    def __init__(self, k=5, thresholds=None, scorer=None):
        self.k = k
        self.evaluator = RAGEvaluator(k=self.k, thresholds=thresholds, scorer=scorer)
        self.adapter = RAGOutputAdapter()
        self.manager = ReportManager()

    def evaluate(self, dataset, rag_output, chunks=None, documents=None,
                 require_validated=False):
        """Align the golden dataset with RAG outputs and evaluate all stages."""
        golden = self._load_data(dataset)
        runs = self.adapter.process(rag_output)

        if documents or chunks:
            from rag_titan.evaluation.dataset import build_dataset
            data = build_dataset(chunks=chunks or [], runs=runs, golden=golden,
                                 documents=documents or {}, require_validated=require_validated)
            return self.evaluator.evaluate(**data)

        queries = self._align_queries(golden, runs, require_validated)
        return self.evaluator.evaluate(queries=queries)

    def evaluate_files(self, dataset_path, output_path, report_output="rag_report.json",
                       chunks_path=None, documents=None, require_validated=False):
        """Evaluate dataset and output files, save JSON/Markdown reports, and return report."""
        chunks = self._load_data(chunks_path) if chunks_path else None
        report = self.evaluate(dataset=dataset_path, rag_output=output_path, chunks=chunks,
                               documents=documents, require_validated=require_validated)
        self.manager.save_json(report, report_output)
        self.manager.save_markdown(report, Path(report_output).with_suffix(".md"))
        return report

    def _load_data(self, source):
        """Load JSON from a file path or return the data if already parsed."""
        if source is None:
            return None
        if isinstance(source, (str, Path)):
            return json.loads(Path(source).read_text(encoding="utf-8"))
        return source

    def _align_queries(self, golden, runs, require_validated):
        """Join golden labels with RAG run outputs by id or question text."""
        records = load_golden(golden)
        if require_validated:
            unvalidated = [r["id"] for r in records if r.get("validated") is not True]
            if unvalidated:
                raise ValueError(f"Golden questions not reviewed yet: {', '.join(unvalidated)}")

        by_id = {r["id"]: r for r in records}
        by_question = {str(r.get("question", "")).strip(): r for r in records}

        queries = []
        for run in runs:
            rec = by_id.get(run.get("id")) or by_question.get(str(run.get("question", "")).strip())
            if not rec:
                continue

            expected_ids = rec.get("expected_chunk_ids") or rec.get("expected_evidence_ids", [])
            query = {
                "id": rec["id"],
                "text": rec.get("question", ""),
                "expected_answer": rec.get("expected_answer"),
                "expected_chunk_ids": expected_ids,
                "expected_evidence": rec.get("expected_evidence", []),
                "required_facts": rec.get("required_facts", []),
                "answerable": rec.get("answerable", True),
            }
            for k in GOLD_KEYS:
                if k in rec and k not in query:
                    query[k] = rec[k]
            query.update({k: v for k, v in run.items() if k not in ("id", "question")})
            queries.append(query)

        if not queries:
            raise ValueError("No matching questions found between golden dataset and RAG outputs")
        return queries
