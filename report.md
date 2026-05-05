# Báo cáo Lab Day 19: Building GraphRAG with Tech Company Corpus

## 1. Mục tiêu

Repo này xây dựng một hệ thống GraphRAG cho tập dữ liệu về các công ty công nghệ. Hệ thống chuyển văn bản tự nhiên thành knowledge graph trong Neo4j, truy xuất ngữ cảnh bằng graph traversal, sau đó so sánh với baseline Flat RAG dùng TF-IDF.

Mục tiêu chính:

- Mở rộng corpus từ 20 lên 100 đoạn dữ liệu.
- Trích xuất entity và relation từ corpus bằng LLM.
- Chuẩn hóa triple và nạp vào Neo4j.
- Truy vấn quan hệ 1-2 hop để trả lời câu hỏi.
- Benchmark GraphRAG với Flat RAG bằng 20 câu hỏi phù hợp hơn với graph retrieval.

## 2. Tổng quan repo

| File/Thư mục | Vai trò |
|---|---|
| `data/tech_company_corpus.txt` | Corpus hiện tại gồm 100 đoạn về các công ty công nghệ |
| `extract_triples.py` | Trích xuất triple bằng OpenAI API |
| `load_to_neo4j.py` | Nạp triple từ CSV vào Neo4j |
| `graphrag_query.py` | Truy vấn GraphRAG bằng entity linking và 2-hop graph traversal |
| `flat_rag.py` | Baseline Flat RAG dùng TF-IDF |
| `benchmark.py` | Chạy benchmark 20 câu hỏi |
| `inspect_graph.py` | Kiểm tra thống kê graph trong Neo4j |
| `outputs/triples.csv` | Triple đã sinh từ lần chạy extraction gần nhất |
| `outputs/benchmark_results.csv` | Kết quả benchmark từ lần chạy gần nhất |
| `docker-compose.yml` | Cấu hình Neo4j Community |

Lưu ý: sau khi corpus được mở rộng lên 100 đoạn, cần chạy lại `extract_triples.py`, `load_to_neo4j.py` và `benchmark.py` để các file trong `outputs/` phản ánh dữ liệu mới.

## 3. Dữ liệu hiện tại

File `data/tech_company_corpus.txt` hiện có đúng 100 corpus, mỗi corpus là một đoạn văn ngắn và được phân tách bằng một dòng trống. Format này tương thích với hàm đọc dữ liệu hiện tại trong `extract_triples.py` và `flat_rag.py`.

Corpus đã được mở rộng từ nhóm công ty AI ban đầu sang nhiều nhóm công nghệ hơn:

- AI và LLM: OpenAI, Anthropic, Meta, xAI, Baidu, Hugging Face, Scale AI.
- Cloud và infrastructure: AWS, Google, Microsoft, Alibaba Cloud, DigitalOcean, Linode, OVHcloud.
- Chip và hardware: NVIDIA, Intel, AMD, Qualcomm, Broadcom, ARM, TSMC, ASML, Micron, SK Hynix.
- Developer tools: GitHub, GitLab, JetBrains, Docker, Kubernetes, HashiCorp, Vercel, Netlify, Heroku.
- Data stack: Snowflake, Databricks, MongoDB, Redis, Elastic, Confluent.
- Enterprise software: Salesforce, SAP, ServiceNow, Workday, Oracle, Adobe.
- Consumer, social, gaming và thiết bị: Apple, Samsung, Sony, Nintendo, Netflix, Spotify, Roblox, Epic Games, Unity.

Việc mở rộng này giúp graph có nhiều loại quan hệ hơn như `FOUNDED_BY`, `DEVELOPS`, `OWNS`, `PROVIDES`, `CREATED`, `INTEGRATED_WITH`, `COMPETES_WITH`, `USED_FOR`.

## 4. Pipeline GraphRAG

### 4.1 Triple extraction

`extract_triples.py` đọc corpus, tách document theo dòng trống, rồi gọi model `gpt-4o-mini` để trích xuất triple theo format:

```json
[
  {"subject": "...", "relation": "...", "object": "..."}
]
```

Prompt yêu cầu model:

- Trả về JSON hợp lệ.
- Dùng entity ngắn gọn.
- Viết relation theo `UPPERCASE_SNAKE_CASE`.
- Không bịa facts ngoài văn bản.
- Trích xuất quan hệ về founder, product, ownership, investment, technology, year.

Sau khi nhận output, script làm sạch markdown fence, parse JSON, validate triple, normalize entity/relation, drop duplicate và lưu vào `outputs/triples.csv`.

### 4.2 Entity và relation normalization

Repo có hai hàm quan trọng:

- `normalize_entity()` gom một số alias thủ công, ví dụ `Open AI` về `OpenAI`, `Microsoft Corporation` về `Microsoft`, `Amazon Web Services` về `AWS`.
- `normalize_relation()` chuẩn hóa relation về uppercase, thay ký tự không hợp lệ bằng `_`, gộp nhiều `_`, và thêm tiền tố nếu relation bắt đầu bằng số.

Điểm mạnh là đơn giản và dễ kiểm soát. Điểm yếu là với corpus 100 đoạn, alias sẽ nhiều hơn nên cách mapping thủ công có thể chưa đủ. Ví dụ cùng một người hoặc công ty có thể xuất hiện khác nhau về chữ hoa, dấu chấm, hoặc viết tắt.

### 4.3 Nạp vào Neo4j

`load_to_neo4j.py` đọc `outputs/triples.csv`, tạo constraint unique cho entity name, xóa graph cũ và nạp triple mới.

Schema hiện tại:

```cypher
(:Entity {name: "OpenAI"})
(:Entity {name: "Microsoft"})
(:Entity {name: "OpenAI"})-[:DEVELOPS]->(:Entity {name: "ChatGPT"})
```

Mỗi relationship có thêm metadata:

- `source_doc_id`: document gốc trong corpus.
- `relation`: tên relation gốc trước/sau chuẩn hóa.

### 4.4 Truy vấn GraphRAG

`graphrag_query.py` xử lý câu hỏi theo pipeline:

1. Lấy toàn bộ entity trong graph.
2. Match entity trong câu hỏi bằng string matching.
3. Truy xuất context 1-2 hop quanh entity bằng Cypher.
4. Biểu diễn graph context dưới dạng dòng quan hệ.
5. Gọi LLM để trả lời chỉ dựa trên graph context.

Cypher retrieval chính:

```cypher
MATCH path = (center:Entity {name: $entity})-[*1..2]-(neighbor)
UNWIND relationships(path) AS rel
WITH DISTINCT startNode(rel).name AS source,
              type(rel) AS relation,
              endNode(rel).name AS target
RETURN source, relation, target
ORDER BY source, relation, target
```

Thiết kế này có lợi khi câu hỏi chứa entity rõ ràng và câu trả lời nằm trong quan hệ 1-2 hop.

## 5. Flat RAG baseline

`flat_rag.py` là baseline đơn giản:

1. Đọc 100 document từ corpus.
2. Vector hóa bằng `TfidfVectorizer`.
3. Tính cosine similarity giữa query và document.
4. Lấy top-k document, mặc định `top_k=2`.
5. Gọi LLM trả lời dựa trên retrieved text.

Flat RAG phù hợp với câu hỏi có đáp án nằm trực tiếp trong một đoạn văn. Tuy nhiên, khi câu hỏi yêu cầu nối nhiều quan hệ, hoặc cần chính xác về cạnh giữa entity, GraphRAG thường có lợi thế hơn.

## 6. Benchmark mới

`BENCHMARK_QUESTIONS` đã được cập nhật còn 20 câu, ưu tiên các câu hỏi mà GraphRAG có khả năng trả lời tốt hơn:

- Câu hỏi chứa entity rõ ràng để string matching hoạt động.
- Câu hỏi tập trung vào quan hệ 1-2 hop.
- Câu hỏi hỏi về đường nối giữa subject, relation và object.
- Hạn chế câu hỏi quá rộng kiểu liệt kê toàn corpus vì GraphRAG hiện chỉ lấy context quanh một entity.

Danh sách benchmark hiện tại:

```text
1. How is Microsoft connected to OpenAI?
2. How is DeepMind connected to Google?
3. How is AlphaGo connected to DeepMind and Lee Sedol?
4. How is Elon Musk connected to both OpenAI and Tesla?
5. How is Grok connected to xAI and X?
6. How is GPT-4 connected to OpenAI?
7. How is ChatGPT connected to OpenAI?
8. How is Claude connected to Anthropic?
9. How is Llama connected to Meta?
10. How is AWS connected to Amazon and cloud infrastructure?
11. How are GPUs connected to NVIDIA and artificial intelligence training?
12. How is TikTok connected to ByteDance?
13. How is Firefly connected to Adobe and generative AI?
14. How is Watson connected to IBM?
15. How is Einstein AI connected to Salesforce?
16. How is Siri connected to Apple?
17. How is Tesla connected to autonomous driving technologies and electric vehicles?
18. How is Samsung connected to Apple in the smartphone market?
19. How is Terraform connected to HashiCorp and infrastructure automation?
20. How is Next.js connected to Vercel?
```

Các câu này phù hợp với GraphRAG hơn benchmark cũ vì chúng hỏi trực tiếp các quan hệ dạng:

```text
Microsoft --INVESTED_IN--> OpenAI
DeepMind --CREATED--> AlphaGo
AlphaGo --DEFEATED--> Lee Sedol
xAI --DEVELOPS--> Grok
Grok --INTEGRATED_WITH--> X
Anthropic --DEVELOPS--> Claude
Adobe --DEVELOPS--> Firefly
HashiCorp --DEVELOPS--> Terraform
Vercel --CREATED--> Next.js
```

## 7. Trạng thái kết quả hiện tại

Các file trong `outputs/` có thể vẫn là kết quả từ lần chạy trước khi corpus được mở rộng. Vì vậy, không nên dùng trực tiếp số triple hoặc benchmark cũ để kết luận về corpus 100 đoạn.

Để cập nhật kết quả thực nghiệm, cần chạy lại theo thứ tự:

```powershell
python extract_triples.py
python load_to_neo4j.py
python benchmark.py
```

Nếu dùng Windows launcher:

```powershell
py extract_triples.py
py load_to_neo4j.py
py benchmark.py
```

Sau khi chạy lại, các file quan trọng cần kiểm tra:

- `outputs/triples.csv`: số triple mới từ 100 corpus.
- Neo4j graph: số node, relationship và relation type.
- `outputs/benchmark_results.csv`: kết quả so sánh GraphRAG và Flat RAG trên 20 câu mới.
- `outputs/cost_analysis.md`: thời gian trung bình và phân tích chi phí mới.

## 8. Kỳ vọng sau khi cập nhật dữ liệu

Với corpus 100 đoạn, GraphRAG sẽ tạo graph lớn hơn và nhiều quan hệ hơn. Benchmark mới được thiết kế để tránh nhược điểm hiện tại của GraphRAG là chỉ match một entity trung tâm rồi lấy 2-hop context.

Kỳ vọng:

- GraphRAG trả lời tốt hơn với câu hỏi dạng "A connected to B how?".
- GraphRAG giảm hallucination vì context là triple rõ ràng.
- Flat RAG vẫn có thể mạnh ở câu hỏi mô tả dài nếu top-k lấy đúng đoạn.
- Chất lượng GraphRAG phụ thuộc mạnh vào extraction và normalization.

Ví dụ câu hỏi "How is AlphaGo connected to DeepMind and Lee Sedol?" có thể được GraphRAG trả lời tốt nếu extraction tạo được các cạnh:

```text
DeepMind --CREATED--> AlphaGo
AlphaGo --DEFEATED--> Lee Sedol
```

Trong khi đó, câu hỏi quá rộng như "Which companies develop cloud services?" có thể không phù hợp với implementation hiện tại, vì GraphRAG không duyệt toàn graph theo relation mà chỉ lấy context quanh một entity được match từ câu hỏi.

## 9. Hạn chế kỹ thuật

Các hạn chế cần lưu ý:

- Entity linking mặc định là string matching, nên câu hỏi cần chứa entity đúng như trong graph.
- GraphRAG hiện chỉ chọn một entity trung tâm, chưa xử lý tốt câu hỏi cần nhiều entry points.
- Context chỉ lấy 1-2 hop, chưa ranking theo mức liên quan.
- Relation schema phụ thuộc output LLM nên có thể không nhất quán giữa các lần chạy.
- Entity normalization còn thủ công, chưa đủ mạnh cho 100 corpus.
- Benchmark dùng LLM judge nên có thể dao động nếu chạy lại.
- Corpus đã mở rộng nhưng chưa có đảm bảo outputs hiện tại đã được sinh lại.

## 10. Đề xuất cải tiến

Các cải tiến nên làm tiếp:

1. Thêm entity linker bằng LLM mặc định hoặc hybrid string + LLM.
2. Cho phép match nhiều entity trong cùng một câu hỏi.
3. Thêm query mode theo relation type, ví dụ tìm tất cả node có `DEVELOPS`, `OWNS`, `PROVIDES`.
4. Chuẩn hóa entity bằng canonical name và alias table.
5. Định nghĩa whitelist relation type để giảm schema drift.
6. Lưu source text cùng triple để kiểm chứng câu trả lời.
7. Tăng `top_k` hoặc dùng hybrid retrieval cho Flat RAG để so sánh công bằng hơn.
8. Tự động sinh thống kê graph sau khi load Neo4j.

## 11. Kết luận

Repo hiện đã được nâng cấp về dữ liệu và benchmark: corpus tăng lên 100 đoạn, còn benchmark được thu gọn về 20 câu hỏi phù hợp hơn với GraphRAG hiện tại. Các câu hỏi mới tập trung vào quan hệ rõ ràng giữa entity, sản phẩm, công ty, founder và công nghệ.

Bước quan trọng tiếp theo là chạy lại toàn bộ pipeline để tạo `outputs/triples.csv`, load Neo4j và sinh `outputs/benchmark_results.csv` mới. Khi đó mới có thể kết luận chính xác GraphRAG cải thiện bao nhiêu so với Flat RAG trên corpus 100 đoạn.
