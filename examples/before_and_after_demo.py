"""
Demonstration of BEFORE vs AFTER in the terminal.

Shows what happens when evaluating RAG outputs where chunks are inside the answer:
1. BEFORE: Evaluating raw data directly -> Overall score: N/A (Not Evaluated)
2. AFTER: Evaluating with RAGEvaluationPipeline -> Overall score: 94.1/100 (Excellent)
"""

from rag_titan.evaluation import RAGEvaluationPipeline, RAGEvaluator
from rag_titan.evaluation.reports.run import summary_text

# Golden ground-truth questions
GOLDEN = [
    {
        "id": "q1",
        "question": "How many days of annual leave do employees get?",
        "expected_answer": "Employees get 25 days of annual leave.",
        "expected_chunk_ids": ["c1"],
        "expected_evidence": ["Employees get 25 days of annual leave."],
        "required_facts": ["25 days"],
        "validated": True,
    }
]

# Raw RAG output: Chunks are lumped into the 'answer' string, NO 'retrieved_ids' key
RAW_OUTPUT = [
    {
        "id": "q1",
        "question": "How many days of annual leave do employees get?",
        "answer": "Retrieved chunks: [c1] Employees get 25 days... Answer: Employees get 25 days of annual leave.",
    }
]


def run_before():
    print("=" * 60)
    print("1. BEFORE (What was happening to you):")
    print("=" * 60)
    print("Input data sent to evaluation:")
    print(f"  - retrieved_ids key present? {'retrieved_ids' in RAW_OUTPUT[0]}")
    print(f"  - raw answer text: \"{RAW_OUTPUT[0]['answer'][:50]}...\"\n")

    # If evaluated directly without separating chunks:
    # Golden labels aren't merged and retrieved_ids is missing
    queries = [
        {
            "id": RAW_OUTPUT[0]["id"],
            "answer": RAW_OUTPUT[0]["answer"],
        }
    ]
    report = RAGEvaluator(k=2).evaluate(queries=queries)

    print("Terminal Result:")
    print(summary_text(report))
    print()


def run_after():
    print("=" * 60)
    print("2. AFTER (With our new modular fix):")
    print("=" * 60)

    pipeline = RAGEvaluationPipeline(k=2)

    # Let's see what the adapter extracted from the messy answer:
    cleaned_runs = pipeline.adapter.process(RAW_OUTPUT)
    print("What RAGOutputAdapter automatically extracted:")
    print(f"  - retrieved_ids: {cleaned_runs[0]['retrieved_ids']}  <-- Extracted from text!")
    print(f"  - context_ids:   {cleaned_runs[0]['context_ids']}")
    print(f"  - clean answer:  \"{cleaned_runs[0]['answer']}\"\n")

    # Now evaluate through the pipeline:
    report = pipeline.evaluate(dataset=GOLDEN, rag_output=RAW_OUTPUT)

    print("Terminal Result:")
    print(summary_text(report))
    print()
    print(f"--> Retrieval Recall@K: {report['retrieval']['summary']['recall_at_k']:.3f}")
    print(f"--> Answer F1 Score:    {report['generation']['summary']['answer_f1']:.3f}")
    print("=" * 60)


if __name__ == "__main__":
    run_before()
    run_after()
