"""
Evaluate custom RAG outputs against a golden questions dataset.

This script demonstrates how to evaluate your RAG even if the retrieved chunk IDs
were embedded inside the answer text (e.g. "[c1] ... Answer: ...") rather than
outputted as a separate key.

Run:
    python examples/evaluate_custom_rag.py
"""

import json
from pathlib import Path

from rag_titan.evaluation import RAGEvaluationPipeline

HERE = Path(__file__).parent

# Sample golden questions with validated reference answers and expected chunks
SAMPLE_DATASET = [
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

# Sample RAG outputs where chunks are tangled inside the answer text
SAMPLE_RAG_OUTPUTS = [
    {
        "id": "q1",
        "question": "How many days of annual leave do employees get?",
        "answer": "Retrieved chunks: [c1] Employees get 25 days of annual leave... Answer: Employees get 25 days of annual leave.",
    },
    {
        "id": "q2",
        "question": "How many days of sick pay are fully paid?",
        "answer": "Context: [c2] Sick pay is full salary for 10 days.\n\nFinal Answer: Sick pay is full salary for 10 days.",
    },
]


def main():
    """Run the modular evaluation pipeline and print the results."""
    dataset_file = HERE / "sample_dataset.json"
    output_file = HERE / "sample_rag_output.json"

    # Save the sample files so they can also be used with the CLI
    dataset_file.write_text(json.dumps(SAMPLE_DATASET, indent=2), encoding="utf-8")
    output_file.write_text(json.dumps(SAMPLE_RAG_OUTPUTS, indent=2), encoding="utf-8")

    print(f"Dataset file: {dataset_file}")
    print(f"Output file:  {output_file}\n")

    pipeline = RAGEvaluationPipeline(k=3)
    report = pipeline.evaluate_files(
        dataset_path=dataset_file,
        output_path=output_file,
        report_output="custom_rag_report.json",
        require_validated=False,
    )

    overall = report["scorecard"]["overall"]
    print(f"\nOverall Score: {overall['score']:.1f}/100 ({overall['rating']})")
    print(f"Status:        {overall['status']}")

    if "retrieval" in report:
        print(f"Recall@K:      {report['retrieval']['summary']['recall_at_k']:.3f}")
    if "generation" in report:
        print(f"Answer F1:     {report['generation']['summary']['answer_f1']:.3f}")

    print("\nReports saved: custom_rag_report.json and custom_rag_report.md")


if __name__ == "__main__":
    main()

