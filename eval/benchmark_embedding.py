"""Benchmark thực nghiệm mô hình qwen3-embedding:0.6b trên dữ liệu DealMind."""

import json
import math
import re
import statistics
import time
from datetime import date
from pathlib import Path

from backend.services.rag import (
    embed_texts,
    ingest_directory,
    init_db,
    parse_markdown,
    search,
)


def normalize_text(text: str) -> str:
    """Chuẩn hóa văn bản để so sánh nội dung trích dẫn."""
    text = re.sub(r"[*_`#|]", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip().lower()


def run_benchmark():
    print("=" * 70)
    print("BẮT ĐẦU BENCHMARK THỰC NGHIỆM: qwen3-embedding:0.6b")
    print("=" * 70)

    # 1. Khởi tạo DB và Ingest
    print("\n[1/4] Chuẩn bị dữ liệu và Ingest vào Vector DB (pgvector)...")
    init_db()
    docs_dir = Path("mock-documents")
    tenant_id = "BENCHMARK_DEMO"
    num_docs, num_chunks = ingest_directory(docs_dir, tenant_id)
    print(f"-> Đã ingest thành công: {num_docs} tài liệu, {num_chunks} chunks.")

    # 2. Phân tích Chunking Metrics
    print("\n[2/4] Phân tích đặc tính Chunking...")
    files = sorted(docs_dir.glob("*.md"))
    all_chunks = []
    for f in files:
        doc = parse_markdown(f)
        all_chunks.extend(doc.chunks)

    chunk_lengths = [len(c.content) for c in all_chunks]
    avg_len = statistics.mean(chunk_lengths)
    p50_len = statistics.median(chunk_lengths)
    sorted_lens = sorted(chunk_lengths)
    p95_idx = int(0.95 * len(sorted_lens))
    p95_len = sorted_lens[min(p95_idx, len(sorted_lens) - 1)]
    min_len = min(chunk_lengths)
    max_len = max(chunk_lengths)

    # Đếm context completeness: chunk có chứa tiêu đề phân cấp hoặc header bảng
    complete_context_count = sum(
        1 for c in all_chunks if "\n" in c.content and (c.content.startswith("#") or "|" in c.content)
    )
    context_completeness_pct = (complete_context_count / len(all_chunks)) * 100

    print(f"-> Tổng chunks: {len(all_chunks)}")
    print(f"-> Độ dài (chars): Min={min_len}, P50={p50_len:.0f}, Avg={avg_len:.1f}, P95={p95_len:.0f}, Max={max_len}")
    print(f"-> Context completeness: {context_completeness_pct:.1f}%")

    # 3. Đọc ca kiểm thử
    print("\n[3/4] Chạy đánh giá Retrieval & Embedding trên fact_check_cases.json...")
    cases_file = docs_dir / "fact_check_cases.json"
    cases = json.loads(cases_file.read_text(encoding="utf-8"))
    
    # Lọc ra các ca có expected_document_id (các ca kiểm tra bằng chứng)
    eval_cases = [c for c in cases if c.get("expected_document_id")]
    print(f"-> Tổng số ca kiểm thử: {len(cases)} (Trong đó có {len(eval_cases)} ca kiểm chứng có bằng chứng)")

    # Warm-up embedding model
    for _ in range(3):
        embed_texts(["Warmup test query for embedding model"])

    latencies = []
    ranks = []
    hits_k = {1: 0, 3: 0, 5: 0, 12: 0}
    similarities_pos = []
    similarities_neg = []
    detailed_results = []

    for idx, case in enumerate(eval_cases, start=1):
        query = case["claim"]
        expected_doc = case["expected_document_id"]
        evidence_quote = case.get("evidence_quote", "")
        norm_quote = normalize_text(evidence_quote)
        session_date = date.fromisoformat(case["session_date"])
        project_id = case["project_id"]

        # Đo latency embedding query riêng biệt
        t0 = time.perf_counter()
        query_text = f"Instruct: Retrieve evidence to verify a Vietnamese sales claim.\nQuery: {query}"
        embed_texts([query_text])
        t_query = (time.perf_counter() - t0) * 1000
        latencies.append(t_query)

        # Thực hiện tìm kiếm retrieval
        results = search(tenant_id, project_id, session_date, query, limit=12)

        # Xác định rank của True Positive chunk
        match_rank = None
        pos_sim = None
        neg_sim = None

        for r_idx, hit in enumerate(results, start=1):
            hit_doc = hit["document_id"]
            hit_content = hit["content"]
            sim = float(hit["similarity"])
            norm_content = normalize_text(hit_content)

            # Kiểm tra xem có phải positive chunk không:
            # 1. Đúng document_id
            # 2. Hoặc chứa trích dẫn bằng chứng
            is_match = False
            if hit_doc == expected_doc:
                # Kiểm tra độ khớp nội dung trích dẫn
                if norm_quote and (norm_quote in norm_content or any(p in norm_content for p in norm_quote.split(". ") if len(p) > 20)):
                    is_match = True
                elif not norm_quote:
                    is_match = True

            if is_match and match_rank is None:
                match_rank = r_idx
                pos_sim = sim
            elif not is_match and neg_sim is None:
                neg_sim = sim

        if match_rank is not None:
            ranks.append(match_rank)
            for k in hits_k:
                if match_rank <= k:
                    hits_k[k] += 1
            if pos_sim is not None:
                similarities_pos.append(pos_sim)
        else:
            ranks.append(999)  # Không tìm thấy trong Top 12

        if neg_sim is not None:
            similarities_neg.append(neg_sim)

        gap = (pos_sim - neg_sim) if (pos_sim is not None and neg_sim is not None) else None
        print(f"Case {idx:02d}: Rank={match_rank if match_rank != 999 else 'MISS (>12)'} | "
              f"Latency={t_query:.1f}ms | PosSim={pos_sim:.3f if pos_sim else 'N/A'} | "
              f"NegSim={neg_sim:.3f if neg_sim else 'N/A'} | Gap={f'{gap:+.3f}' if gap is not None else 'N/A'}")

        detailed_results.append({
            "case_id": idx,
            "claim": query,
            "expected_doc": expected_doc,
            "rank": match_rank,
            "latency_ms": t_query,
            "pos_similarity": pos_sim,
            "neg_similarity": neg_sim,
        })

    # 4. Tính toán Metrics tổng kết
    total_eval = len(eval_cases)
    hit_rate_1 = (hits_k[1] / total_eval) * 100
    hit_rate_3 = (hits_k[3] / total_eval) * 100
    hit_rate_5 = (hits_k[5] / total_eval) * 100
    hit_rate_12 = (hits_k[12] / total_eval) * 100

    # Recall@K (Với mỗi ca kiểm thử trong bộ test này có đúng 1 ground-truth evidence chunk chính)
    recall_1 = hit_rate_1
    recall_3 = hit_rate_3
    recall_5 = hit_rate_5
    recall_12 = hit_rate_12

    # Precision@K: Số chunk đúng trong Top K chia cho K
    prec_1 = (hits_k[1] / (total_eval * 1)) * 100
    prec_3 = (hits_k[3] / (total_eval * 3)) * 100
    prec_5 = (hits_k[5] / (total_eval * 5)) * 100

    # MRR (Mean Reciprocal Rank)
    mrr_12 = statistics.mean([1.0 / r if r <= 12 else 0.0 for r in ranks])

    # nDCG@5: IDCG = 1.0 (vì có 1 relevant chunk)
    ndcg_5 = statistics.mean([1.0 / math.log2(r + 1) if r <= 5 else 0.0 for r in ranks])

    # Latency stats
    avg_lat = statistics.mean(latencies)
    p50_lat = statistics.median(latencies)
    sorted_lat = sorted(latencies)
    p95_lat = sorted_lat[int(0.95 * len(sorted_lat))]
    min_lat = min(latencies)
    max_lat = max(latencies)

    # Similarity stats
    avg_pos_sim = statistics.mean(similarities_pos) if similarities_pos else 0.0
    avg_neg_sim = statistics.mean(similarities_neg) if similarities_neg else 0.0
    avg_gap = avg_pos_sim - avg_neg_sim

    print("\n" + "=" * 70)
    print("KẾT QUẢ ĐO LƯỜNG THỰC TẾ (GROUND TRUTH BENCHMARK)")
    print("=" * 70)
    print(f"Tổng số ca kiểm thử bằng chứng: {total_eval}")
    print(f"Hit Rate @ 1 : {hit_rate_1:.1f}%")
    print(f"Hit Rate @ 3 : {hit_rate_3:.1f}%")
    print(f"Hit Rate @ 5 : {hit_rate_5:.1f}%")
    print(f"Hit Rate @ 12: {hit_rate_12:.1f}%")
    print("-" * 50)
    print(f"Recall @ 3   : {recall_3:.1f}%")
    print(f"Recall @ 5   : {recall_5:.1f}%")
    print(f"Recall @ 12  : {recall_12:.1f}%")
    print(f"Precision @ 1: {prec_1:.1f}%")
    print(f"Precision @ 3: {prec_3:.1f}%")
    print(f"Precision @ 5: {prec_5:.1f}%")
    print(f"MRR @ 12     : {mrr_12:.3f}")
    print(f"nDCG @ 5     : {ndcg_5:.3f}")
    print("-" * 50)
    print(f"Độ trễ Embedding (ms): Min={min_lat:.1f} | Avg={avg_lat:.1f} | P50={p50_lat:.1f} | P95={p95_lat:.1f} | Max={max_lat:.1f}")
    print(f"Cosine Similarity    : Pos Avg={avg_pos_sim:.3f} | Neg Avg={avg_neg_sim:.3f} | Delta Gap={avg_gap:.3f}")
    print("=" * 70)

    # Lưu kết quả JSON
    output_path = Path("eval/results/embedding_benchmark_results.json")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    summary = {
        "model": "qwen3-embedding:0.6b",
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "chunking": {
            "total_chunks": len(all_chunks),
            "min_chars": min_len,
            "p50_chars": p50_len,
            "avg_chars": round(avg_len, 1),
            "p95_chars": p95_len,
            "max_chars": max_len,
            "context_completeness_pct": round(context_completeness_pct, 1),
        },
        "retrieval": {
            "total_cases": total_eval,
            "hit_rate_1": round(hit_rate_1, 1),
            "hit_rate_3": round(hit_rate_3, 1),
            "hit_rate_5": round(hit_rate_5, 1),
            "hit_rate_12": round(hit_rate_12, 1),
            "recall_3": round(recall_3, 1),
            "recall_5": round(recall_5, 1),
            "recall_12": round(recall_12, 1),
            "precision_1": round(prec_1, 1),
            "precision_3": round(prec_3, 1),
            "precision_5": round(prec_5, 1),
            "mrr_12": round(mrr_12, 3),
            "ndcg_5": round(ndcg_5, 3),
        },
        "performance": {
            "min_ms": round(min_lat, 1),
            "avg_ms": round(avg_lat, 1),
            "p50_ms": round(p50_lat, 1),
            "p95_ms": round(p95_lat, 1),
            "max_ms": round(max_lat, 1),
        },
        "similarity": {
            "avg_pos_sim": round(avg_pos_sim, 3),
            "avg_neg_sim": round(avg_neg_sim, 3),
            "avg_delta_gap": round(avg_gap, 3),
        },
        "details": detailed_results,
    }
    output_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n-> Đã lưu kết quả chi tiết vào: {output_path}")


if __name__ == "__main__":
    run_benchmark()
