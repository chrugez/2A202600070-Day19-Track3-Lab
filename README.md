# GraphRAG Tech Company Corpus

Repo này triển khai một pipeline GraphRAG cơ bản trên corpus về các công ty công nghệ. Hệ thống trích xuất triple từ văn bản, nạp knowledge graph vào Neo4j, truy vấn quan hệ 1-2 hop, rồi so sánh với baseline Flat RAG dùng TF-IDF.

## Tính năng chính

- Corpus 100 đoạn tại `data/tech_company_corpus.txt`.
- Trích xuất triple bằng OpenAI API.
- Chuẩn hóa entity và relation trước khi lưu.
- Lưu triple vào `outputs/triples.csv`.
- Nạp graph vào Neo4j với node `Entity` và relationship động.
- Truy vấn GraphRAG bằng Cypher 1-2 hop.
- Baseline Flat RAG bằng `TfidfVectorizer`.
- Benchmark 20 câu hỏi được thiết kế để đánh giá quan hệ graph.

## Cấu trúc repo

| Đường dẫn | Mô tả |
|---|---|
| `data/tech_company_corpus.txt` | Corpus đầu vào gồm 100 đoạn văn |
| `extract_triples.py` | Trích xuất triple từ corpus bằng OpenAI |
| `load_to_neo4j.py` | Nạp triple vào Neo4j |
| `graphrag_query.py` | Trả lời câu hỏi bằng GraphRAG |
| `flat_rag.py` | Trả lời câu hỏi bằng Flat RAG |
| `benchmark.py` | So sánh GraphRAG và Flat RAG trên 20 câu hỏi |
| `inspect_graph.py` | In thống kê graph trong Neo4j |
| `outputs/` | Chứa triple, benchmark result và cost analysis |
| `assets/` | Hình ảnh minh họa graph |
| `report.md` | Báo cáo phân tích repo và pipeline |
| `docker-compose.yml` | Cấu hình chạy Neo4j bằng Docker |

## Yêu cầu

- Python 3.10+.
- Docker Desktop nếu chạy Neo4j bằng `docker compose`.
- OpenAI API key.

Dependencies Python:

```text
neo4j
openai
python-dotenv
pandas
scikit-learn
numpy
```

## Cài đặt

Tạo virtual environment:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Cài dependencies:

```powershell
py -m pip install -r requirements.txt
```

Tạo file `.env` từ `.env.example`:

```powershell
Copy-Item .env.example .env
```

Cập nhật `.env`:

```env
OPENAI_API_KEY=your_openai_api_key_here
NEO4J_URI=bolt://localhost:7687
NEO4J_USERNAME=neo4j
NEO4J_PASSWORD=password123
```

## Chạy Neo4j

Khởi động Neo4j:

```powershell
docker compose up -d
```

Neo4j Browser:

```text
http://localhost:7474
```

Thông tin đăng nhập mặc định:

```text
username: neo4j
password: password123
```

## Chạy pipeline

### 1. Trích xuất triple

```powershell
py extract_triples.py
```

Output:

```text
outputs/triples.csv
```

### 2. Nạp triple vào Neo4j

```powershell
py load_to_neo4j.py
```

Script sẽ tạo constraint cho `Entity.name`, xóa graph cũ và nạp graph mới từ `outputs/triples.csv`.

### 3. Kiểm tra graph

```powershell
py inspect_graph.py
```

Script in:

- Số node.
- Số relationship.
- Các relation type phổ biến.

### 4. Truy vấn GraphRAG

```powershell
py graphrag_query.py
```

Các câu hỏi mẫu nằm trực tiếp trong file `graphrag_query.py`.

### 5. Chạy Flat RAG baseline

```powershell
py flat_rag.py
```

Baseline dùng TF-IDF để lấy top-k document rồi gọi LLM trả lời.

### 6. Chạy benchmark

```powershell
py benchmark.py
```

Output:

```text
outputs/benchmark_results.csv
outputs/cost_analysis.md
```

Benchmark hiện có 20 câu hỏi trong `BENCHMARK_QUESTIONS`, ưu tiên các câu hỏi có entity rõ ràng và quan hệ 1-2 hop để GraphRAG có thể phát huy lợi thế.

## Graph schema

Node:

```cypher
(:Entity {name: "OpenAI"})
```

Relationship:

```cypher
(:Entity {name: "OpenAI"})-[:DEVELOPS]->(:Entity {name: "ChatGPT"})
```

Relationship properties:

```text
source_doc_id
relation
```

## Ví dụ câu hỏi benchmark

```text
How is Microsoft connected to OpenAI?
How is AlphaGo connected to DeepMind and Lee Sedol?
How is Grok connected to xAI and X?
How is Firefly connected to Adobe and generative AI?
How is Terraform connected to HashiCorp and infrastructure automation?
How is Next.js connected to Vercel?
```

## Lưu ý khi chạy lại sau khi đổi corpus

Nếu cập nhật `data/tech_company_corpus.txt`, cần chạy lại toàn bộ pipeline:

```powershell
py extract_triples.py
py load_to_neo4j.py
py benchmark.py
```

Nếu chỉ chạy benchmark mà chưa extract/load lại graph, kết quả GraphRAG sẽ vẫn dựa trên graph cũ trong Neo4j.

## Hạn chế hiện tại

- Entity linking mặc định dùng string matching.
- GraphRAG chỉ chọn một entity trung tâm cho mỗi câu hỏi.
- Context retrieval cố định ở 1-2 hop.
- Relation schema phụ thuộc vào output của LLM.
- Entity normalization còn thủ công.
- Benchmark dùng LLM judge nên kết quả có thể dao động giữa các lần chạy.

## Hướng cải tiến

- Thêm entity linking bằng LLM hoặc hybrid string + LLM.
- Hỗ trợ nhiều entity trung tâm trong cùng một câu hỏi.
- Ranking graph context theo relation type, hop distance và độ khớp với query.
- Dùng canonical entity ID và alias table.
- Kết hợp graph context với text context để tạo hybrid RAG.
- Tự động sinh thống kê graph và cập nhật report sau mỗi lần benchmark.
