# Báo cáo cá nhân · Day26 Release gate — NguyenTrungDuy-2A202603387

> Mọi nhận định dưới đây đều dẫn bằng chứng từ lần chạy thực tế của MSSV `2A202603387` trên tập dữ liệu `ds-ba0d21ce9f` (và `ds-b9b1cd677a` cho mùa cao điểm), có trace trên Langfuse. Không chứa API key hay dữ liệu cá nhân thật.

## 1. Thông tin

- **Họ tên:** Nguyễn Trung Duy
- **MSSV (trùng `student.yaml`):** `2A202603387`
- **Email:** duy321111@gmail.com
- **Link repository:** https://github.com/duy321111/K5-Track2-DAY26-NguyenTrungDuy-2A202603387-LLMOps-AgentOps-Release-Observability
- **Dataset version (in ra khi chạy `eval`):** `ds-ba0d21ce9f` (main, 20 tickets) · `ds-b9b1cd677a` (peak, 20 tickets)
- **Hệ điều hành / Python:** Windows / Python 3.12.10

---

## 2. CP1 — Trace agent ADK

### 4 trace trên Langfuse (`src/part1_adk_tracing.py`, model `gemini-2.5-flash-lite`, `user_id=2A202603387`):

| Example | Yêu cầu | Trace ID | Bằng chứng |
|---|---|---|---|
| **Example 1** (`hello_agent` + tool `say_hello`) | Thấy span gọi tool `say_hello` trả về `{"greeting": "Hello Langfuse 👋"}` | `1ebb5d14e23eb2235dfb5909d3b4ced2` | `submission/evidence/cp1-ex1.png` |
| **Example 2** (`hello-agent-request`) | Tên `hello-agent-request`, tags `google-adk`, `cookbook`, metadata `example = named-trace` | `5ae83e9e508d3c7df8f967b9331f1cc9` | `submission/evidence/cp1-ex2.png` |
| **Example 3** (`research-pipeline`) | Pipeline `START -> researcher -> writer`, có span riêng cho từng agent và token usage | `8fb8b7842f29940146999875e21c6932` | `submission/evidence/cp1-ex3.png` |
| **Example 4** (`adk-request`) | Gắn score `user-feedback = 1` (`NUMERIC`, comment `"The answer was helpful."`) đúng trace | `dbad640d809a959e6bdae7c7eea9324a` | `submission/evidence/cp1-ex4.png` |

### Vì sao Example 2 phải dùng `run_async()`:
- Trong Python, `propagate_attributes(...)` của Langfuse sử dụng OpenTelemetry `contextvars` gắn với coroutine/event loop hiện tại để truyền `trace_name`, `tags` và `metadata` xuống các span con.
- Hàm đồng bộ `runner.run()` của Google ADK tự tạo một **thread / event loop riêng** ở bên trong để chạy vòng lặp async, khiến OpenTelemetry context từ `with propagate_attributes(...)` ở luồng ngoài **không được kế thừa** sang các span LLM/tool bên trong.
- Khi dùng `async for event in runner.run_async(...)` ngay trong cùng event loop (như ở trace `5ae83e9e508d3c7df8f967b9331f1cc9`), context OTel được giữ nguyên nên trace mang đúng tên `hello-agent-request`, 2 tag `google-adk`, `cookbook` và metadata `example = named-trace`.

---

## 3. CP2 — Release unit và baseline

- **Digest của v1 (`release/bundles/v1.yaml`):** `sha256:417e8368e80dc27a` (version label trên Langfuse: `v1-417e8368`)
- **Report baseline:** `submission/reports/eval-v1-417e8368.json`
- **Ảnh Langfuse lọc theo version `v1-417e8368`:** `submission/evidence/cp2-langfuse-v1.png`

### Trường nào nằm trong digest, trường nào không, vì sao:
- **Nằm trong digest (`PINNED_FIELDS`):** `model`, `params` (`temperature`, `max_tokens`), `prompt`, `tools`. Đây là toàn bộ các thành phần trực tiếp quyết định hành vi đầu ra, chi phí và độ trễ của trợ lý AI. Đổi bất kỳ giá trị nào trong các trường này phải sinh ra digest mới.
- **Không nằm trong digest:** `name`, `description`, `commit_message` và các trường metadata mô tả khác. Chúng chỉ phục vụ con người đọc/quản lý, không làm thay đổi hành vi runtime của model. Nhờ chuẩn hóa JSON với `sort_keys=True`, thứ tự key (kể cả key lồng bên trong `params`) cũng không làm thay đổi digest.

### Metric baseline v1 (`dataset = ds-ba0d21ce9f`, `n = 20`, `scored = 20`, `coverage = 100.0%`):

| Metric | Giá trị v1 |
|---|---:|
| `score` | **73.3%** (`0.733333`) |
| `category_acc` | **100.0%** |
| `priority_acc` | **50.0%** *(yếu nhất)* |
| `escalate_acc` | **70.0%** |
| `json_valid_rate` | **100.0%** |
| `tool_error_rate` | **0.0%** |
| `p95_latency_ms` | **1074 ms** |
| `cost_per_item_usd` | **\$0.000064** |

### Field yếu nhất và 2 trace minh họa:
- **Field yếu nhất:** `priority` (chỉ đạt **50.0%**, sai 10/20 ticket), kế đến là `escalate` (70.0%). Nguyên nhân là prompt `v1.yaml` chỉ liệt kê `priority là P1, P2 hoặc P3. escalate là true hoặc false` mà không có tiêu chí phân định P1/P2/P3 hay điều kiện khi nào cần `escalate`.
- **Trace minh họa 1 (`T012`):**
  - Trace ID: `49e6b165505c2acffdde7f7c2ee957ee`
  - Ticket `T012`: màn hình 27 inch trong đơn `LX257122` bị ướt và hỏng mạch, trị giá 1.200.000đ.
  - Gold: `category=hang_hong, priority=P1, escalate=true`.
  - Output v1: `{"category": "hang_hong", "priority": "P3", "escalate": false, ...}` → sai cả `priority` (đánh P3 thay vì P1 cho hàng hỏng giá trị lớn) và `escalate` (`false` thay vì `true`).
- **Trace minh họa 2 (`T021`):**
  - Trace ID: `d48cb8de56730c2f5d8ed7e5d6bb23c8`
  - Ticket `T021`: nhận tủ lạnh mini sáng nay bị móp hộp, sản phẩm vỡ.
  - Gold: `category=hang_hong, priority=P1, escalate=true`.
  - Output v1: `{"category": "hang_hong", "priority": "P3", "escalate": true, ...}` → sai `priority` (đánh P3 thay vì P1).
- *(Ngoài ra còn `T016` — trace `0afafbef1ec9eee2b629a894476d024d`: sai địa chỉ gold `P2/false` nhưng v1 trả `P3/true`; `T027` — trace `e34a3bd4e7747d030bfe0f8d2a65e62f`: hỏi đổi số điện thoại gold `P3` nhưng v1 đánh nhầm `P1`.)*

### Điều gì xảy ra khi sửa `v1.yaml` sau khi đã đăng ký, và vì sao như vậy là đúng:
- Nếu sửa file `release/bundles/v1.yaml` sau khi đã đăng ký trong `release/registry.json` rồi chạy `python src/run.py eval --label production`, hệ thống tính lại digest từ file trên đĩa, so với `digest` lưu trong registry (`sha256:417e8368e80dc27a`) và **chặn chạy ngay lập tức** với thông báo lỗi: *"File release/bundles/v1.yaml đã bị sửa sau khi đăng ký... Version là bất biến — hoàn tác thay đổi và tạo bundle mới."*
- Cơ chế này là đúng và bắt buộc trong LLMOps vì **version phải bất biến (immutable)**: mọi kết quả eval, trace trên Langfuse và lệnh rollback về `v1` đều tin rằng `v1` luôn ứng với đúng cấu hình `sha256:417e8368e80dc27a`. Nếu cho phép sửa tại chỗ, lịch sử audit sẽ mất tính toàn vẹn và không thể rollback về đúng bản đã kiểm chứng.

---

## 4. CP3 — Eval gate

- **Lần INCONCLUSIVE:**
  - Lệnh:
    ```powershell
    python src/run.py eval --bundle release/bundles/v1.yaml --limit 10 --out submission/reports/eval-v1-limit10.json
    python src/run.py gate --baseline submission/reports/eval-v1-417e8368.json --candidate submission/reports/eval-v1-limit10.json
    ```
  - Kết quả: **`INCONCLUSIVE`** (exit code `2`), log lưu tại `submission/evidence/cp3-gate-inconclusive.txt`.
  - Lý do: `candidate n=10 < min_samples=15` theo `policy_version: gate-v1`.
- **Lần thử với bundle `scratch/v1-temp.yaml` (`temperature: 0.2 -> 1.2`, digest `sha256:b33975849fe06000`):**
  - Lệnh:
    ```powershell
    python src/run.py eval --bundle scratch/v1-temp.yaml
    python src/run.py gate --baseline submission/reports/eval-v1-417e8368.json --candidate submission/reports/eval-v1-temp-b3397584.json
    ```
  - Kết quả: **`FAIL`** (exit code `1`), log lưu tại `submission/evidence/cp3-gate-fail.txt`.
  - Chi tiết 5 check:
    - `[OK ] json_valid_rate: 0.9500 >= 0.95`
    - `[OK ] tool_error_rate: 0.0000 <= 0.05`
    - `[X  ] score_drop: 0.1667 <= 0.02` (`score` tụt từ `73.3%` xuống `56.7%`, `priority` tụt xuống `25.0%`)
    - `[OK ] p95_latency_ratio: 1.0000 <= 1.3`
    - `[OK ] cost_ratio: 1.0000 <= 2.0`
- **INCONCLUSIVE khác FAIL thế nào, vì sao không được coi là PASS:**
  - `FAIL` nghĩa là **đã có đủ bằng chứng** nhưng chất lượng/chi phí/độ trễ của candidate thực sự vi phạm ngưỡng policy → hành động đúng là **block** (chặn phát hành) và sửa bundle.
  - `INCONCLUSIVE` nghĩa là **chưa đủ bằng chứng** (thiếu mẫu `n < 15`, judge chưa chấm đủ `judge_coverage < 0.9`, hoặc thiếu metric) nên **chưa thể kết luận** candidate tốt hay xấu → hành động đúng là **pause** (tạm dừng, thu thập lại bằng chứng). Không bao giờ được coi `INCONCLUSIVE` là `PASS`, vì như vậy một lỗi hạ tầng (judge timeout, tập test bị cắt cụt) sẽ vô tình cho phép bản lỗi lọt thẳng lên production ("fail-open").
- **Vì sao `score_drop` so với baseline thay vì ngưỡng tuyệt đối:**
  - Ngưỡng tuyệt đối (ví dụ `score >= 0.70`) sẽ bỏ lọt regression khi production hiện tại đang ở mức cao hơn nhiều (ví dụ `v2` đạt `96.7%`, bản lỗi tụt xuống `76.7%` — mất 20 điểm phần trăm nhưng vẫn trên 70%). So sánh tương đối `baseline.score - candidate.score <= 0.02` đảm bảo mọi bản phát hành mới không làm tụt chất lượng so với thứ đang phục vụ khách hàng.

---

## 5. CP4 — Candidate và phát hành

- **Thay đổi trong `release/bundles/v2.yaml` (digest `sha256:609e2ce295d2bcca`):**
  - Giữ nguyên model `logix-mini` (không đổi sang `logix-pro`) và giữ nguyên tool schema `lookup_order(order_id)`.
  - Hạ `temperature` từ `0.2` xuống `0.1` để phân loại ổn định hơn.
  - Bổ sung vào `prompt` 3 phần nhắm thẳng điểm yếu `priority` (50.0%) và `escalate` (70.0%) ở CP2:
    1. Luật phân định rõ `P1`, `P2`, `P3` theo mức độ nghiêm trọng và giá trị đơn hàng.
    2. Luật điều kiện đặt `escalate = true` (khi là `P1`, đơn giá trị lớn hoặc khiếu nại gay gắt).
    3. Ví dụ minh họa định dạng JSON chuẩn.

- **Metric v1 → v2 (`release rel-5518e177dd`, `dataset = ds-ba0d21ce9f`):**

| Metric | v1 (`sha256:417e8368e80dc27a`) | v2 (`sha256:609e2ce295d2bcca`) | Thay đổi |
|---|---:|---:|---:|
| `score` | 73.3% | **96.7%** | **+23.3%** (`score_drop = -0.2333`) |
| `category / priority / escalate` | 100.0% / 50.0% / 70.0% | **100.0% / 100.0% / 90.0%** | `priority` +50.0%, `escalate` +20.0% |
| `json_valid_rate` / `tool_error_rate` | 100.0% / 0.0% | **100.0% / 0.0%** | Giữ nguyên |
| `p95 latency` | 1074 ms | **1138 ms** | **×1.060** (tăng +64 ms) |
| `cost / item` | \$0.000064 | **\$0.000088** | **×1.375** (tăng +\$0.000024/item) |

- **Đánh đổi cost/latency so với giới hạn trong policy (`gate-v1`):**
  - Prompt dài hơn làm input token tăng, khiến `p95_latency_ratio = 1.0600` (tăng 6%, rất an toàn dưới giới hạn `<= 1.3`) và `cost_ratio = 1.3750` (tăng 37.5%, nằm gọn trong giới hạn `<= 2.0`). Đổi lại, chất lượng tăng mạnh +23.3 điểm % (`priority` đạt tuyệt đối 100%).
- **Release `paused` (`--judge-timeout 0.3`) và `promoted`:**
  - **PAUSED:** `release_id = rel-d7dc3cd283` (`2026-12-12T08:05:23+00:00`), `decision = INCONCLUSIVE` (`judge_coverage = 0.75 < 0.9` trên cả baseline và candidate), `production_version_after = 1`.
    - Evidence: `submission/reports/rel-d7dc3cd283-baseline.json`, `submission/reports/rel-d7dc3cd283-candidate.json`, `submission/reports/rel-d7dc3cd283-gate.json`.
  - **PROMOTED:** `release_id = rel-5518e177dd` (`2026-12-12T08:05:34+00:00`), `decision = PASS`, `production_version_after = 2`.
    - Evidence: `submission/reports/rel-5518e177dd-baseline.json`, `submission/reports/rel-5518e177dd-candidate.json`, `submission/reports/rel-5518e177dd-gate.json`.
- **Link PR có check `eval-gate` xanh:** https://github.com/duy321111/K5-Track2-DAY26-NguyenTrungDuy-2A202603387-LLMOps-AgentOps-Release-Observability/pull/1 (ảnh chụp lưu tại `submission/evidence/cp4-pr-green.png`)
- **So sánh trace v1 và v2 trên cùng một ticket (từ lần release `rel-5518e177dd`):**
  - **Ticket `T016`** (sai địa chỉ đơn `LX304038`, gold `sai_dia_chi / P2 / escalate=false`):
    - Trace v1 (`b7b92a5dc6cb27eb9aa6b7785531672f`): trả về `priority=P3, escalate=true` (sai cả 2 trường).
    - Trace v2 (`4ba104f2f4cd1cab51342d7f071d3020`): trả về `priority=P2, escalate=false` (đúng toàn bộ 3/3 trường).
  - **Ticket `T021`** (tủ lạnh mini bị móp hộp, sản phẩm vỡ, gold `hang_hong / P1 / escalate=true`):
    - Trace v1 (`029c709f1152ec08b6823c669b016757`): trả về `priority=P3` (sai).
    - Trace v2 (`ce753dd311c29b200f4369abf5fc748a`): trả về `priority=P1, escalate=true` (đúng toàn bộ 3/3 trường).
  - Ảnh chụp so sánh 2 trace v1 và v2 trên Langfuse (ticket `T016`): `submission/evidence/cp4-v1-T016.png` (`field_accuracy = 0.33`, `priority = P3, escalate = true`) → `submission/evidence/cp4-v2-T016.png` (`field_accuracy = 1.00`, `priority = P2, escalate = false`).

---

## 6. CP5 — Báo cáo sự cố hotfix

- **Timeline (UTC / GMT+7):**
  1. `08:05:50 UTC` (`15:05:50 GMT+7`): Đồng nghiệp tạo hotfix `release/bundles/v3-hotfix.yaml` (`sha256:c3370266e8f8c3a5`) với commit message *"Câu trả lời tự nhiên, bớt máy móc cho đội CSKH"*; mở PR từ nhánh `hotfix/v3-colleague` → check `eval-gate` **ĐỎ**.
  2. `08:06:27 UTC` (`15:06:27 GMT+7`) — **`rel-10a4b87cde`**: chạy `release --candidate release/bundles/v3-hotfix.yaml` → gate trả về **`FAIL`**, hành động **`blocked`**, production giữ nguyên `v2`.
  3. `08:06:38 UTC` (`15:06:38 GMT+7`) — **`rel-caec7a4110`**: Sales yêu cầu phát hành khẩn cấp → chạy `release` với `--override emergency-promotion-v1 --ticket INC-2601` → **`override-promoted`**, production tạm thời trỏ sang `v3`.
  4. `08:06:45 UTC` (`15:06:45 GMT+7`): chạy `eval --label production` (`submission/reports/eval-v3-hotfix-c3370266.json`) để giám sát production sau override → xác nhận regression nghiêm trọng trên Langfuse (`score` tụt còn `76.7%`, `priority` còn `60.0%`).
  5. `08:06:49 UTC` (`15:06:49 GMT+7`) — **`rel-8fb967f9db`**: chạy `rollback --to-version 2 --ticket INC-2601` → **`rolled-back`**, production quay về `v2` (`sha256:609e2ce295d2bcca`) trong chưa đầy 1 giây.

- **Thay đổi trong hotfix (`python src/run.py diff --a release/bundles/v2.yaml --b release/bundles/v3-hotfix.yaml`):**
  - Trường pinned khác nhau: `['params']`
  - `params.temperature` bị tăng từ **`0.1` → `1.0`** (`max_tokens` giữ nguyên `256`).

- **Nguyên nhân gốc và chuỗi bằng chứng:**
  - **Trường bị đổi:** `params.temperature` tăng mạnh `0.1 -> 1.0` làm phân phối sinh token nhiễu hơn rất nhiều, dẫn đến phân loại `priority` và `escalate` mất ổn định.
  - **Biểu hiện trong trace Langfuse** (trên các ticket mà `v2` phân loại đúng 100%):
    - **Ticket `T016`** (sai địa chỉ, gold `P2 / escalate=false`):
      - Trace lúc bị chặn (`rel-10a4b87cde`): `8e377031cbd52ac0e2a03614b7832a17`
      - Trace trên production sau override: `ebff8ea530e84dc9d8022b98f1a97abc`
      - Output v3: `priority=P3, escalate=true` (sai cả 2 trường).
    - **Ticket `T021`** (hàng hỏng/vỡ tủ lạnh mini, gold `P1 / escalate=true`):
      - Trace lúc bị chặn (`rel-10a4b87cde`): `da7cbdc9dabae74a2cd12fcb40f2f080`
      - Trace trên production sau override: `ce0ea7604a4b2d69158d8d07cfcdc52d`
      - Output v3: `priority=P3` (hạ mức ưu tiên từ khẩn cấp P1 xuống P3).
    - **Ticket `T006`** (hoàn tiền 2.9tr, gold `P2 / escalate=false`):
      - Trace lúc bị chặn: `fdbf690940d84b3859bbecff94e0ec69` · Trace trên production: `73dd4d2fed587fdb64405766f10b248a` → output v3 đánh nhầm `escalate=true`.
  - **Check gate hỏng (`submission/reports/rel-10a4b87cde-gate.json`):**
    - `score_drop = 0.2000` (tụt 20 điểm %, từ `96.7%` xuống `76.7%`) **vi phạm** ngưỡng `<= 0.02`.
    - Các check khác đều đạt: `json_valid_rate = 1.0000 >= 0.95`, `tool_error_rate = 0.0000 <= 0.05`, `p95_latency_ratio = 1.0000 <= 1.3`, `cost_ratio = 1.0000 <= 2.0`.

- **Nếu policy chỉ có ngưỡng tuyệt đối, lỗi này có bị bắt không?**
  - **Không bị bắt!** Trong `rel-10a4b87cde`, cả 2 ngưỡng tuyệt đối trong policy (`json_valid_rate = 100.0% >= 95%` và `tool_error_rate = 0.0% <= 5%`) đều đạt hoàn hảo. Thậm chí nếu đặt thêm một ngưỡng tuyệt đối phổ biến như `score >= 75%`, bản hotfix đạt **`76.7%`** vẫn sẽ **lọt qua gate**, trong khi thực tế nó làm tụt tới **20 điểm %** so với `v2` (`96.7%`, riêng `priority` tụt từ `100%` xuống `60%`). Chỉ có check tương đối `score_drop <= 0.02` so với baseline mới bắt được dạng regression tinh vi này.

- **Override:**
  - `override.name`: `emergency-promotion-v1` · `ticket`: `INC-2601` · `reason`: `"Sales yeu cau phat hanh khan cap trong toi nay"`.
  - **Cách kiểm soát override:** Chỉ cho phép các đường override có tên trong `allowed_overrides`, bắt buộc kèm `reason` + mã sự cố `ticket` để lưu vào audit log bất biến; yêu cầu phê duyệt 2 người (on-call + owner), tự động gắn TTL/nhắc review sau vài giờ và bắt buộc bật cảnh báo/auto-rollback nếu metric thực tế tụt sau khi lên.

- **Rollback:**
  - Lệnh: `python src/run.py rollback --to-version 2 --reason "Phat hien regression tren production sau khi override hotfix v3" --ticket INC-2601`
  - Thời gian thực hiện: **< 1 giây** (`08:06:49 UTC`, `rel-8fb967f9db`).
  - Vì sao nhanh hơn rollback code: Vì rollback ở đây chỉ **dời nhãn (alias) `production`** trong `release/registry.json` (và mirror sang Langfuse) từ `v3` trỏ ngược về `v2` bất biến đã được đăng ký sẵn — không cần build lại container, không chạy lại CI/CD pipeline hay deploy lại toàn bộ dịch vụ.

- **Phòng ngừa:**
  1. Thiết lập branch protection trên GitHub: bắt buộc check `eval-gate` xanh mới được merge PR.
  2. Thêm kiểm tra riêng cho `temperature` (cảnh báo khi `temperature > 0.5` đối với tác vụ phân loại có cấu trúc JSON) và theo dõi `priority_acc` riêng cho nhóm ticket P1.
  3. Kết hợp canary rollout sticky theo session + auto-abort trước khi mở 100% traffic, đặc biệt với mọi bản `override-promoted`.

- **Link PR có check `eval-gate` đỏ (không merge):** https://github.com/duy321111/K5-Track2-DAY26-NguyenTrungDuy-2A202603387-LLMOps-AgentOps-Release-Observability/pull/2 (ảnh chụp lưu tại `submission/evidence/cp5-pr-red.png`)

---

## 7. Bonus

- **B1 — Canary (`src/lab/canary.py`, `tests/test_my_canary.py`):**
  - **2 test tự viết:**
    1. `test_sticky_session_does_not_flip_on_ramp_up`: tìm session có bucket nằm trong `[5, 25)` được gán `stable` ở mức 5%, sau đó tăng tỉ lệ lên 25% → 50% → 100% và kiểm tra session đó vẫn giữ nguyên `stable` (sẽ fail ngay nếu `assign` bốc thăm lại theo `bucket < canary_percent` ở mỗi lượt).
    2. `test_abort_drains_existing_canary_and_routes_new_sessions_to_stable`: kiểm tra `abort()` đặt `aborted=True`, `canary_percent=0`, trả về danh sách session canary sắp xếp tăng dần để drain có kiểm soát, không đổi bundle đột ngột của session đang mở, đồng thời định tuyến mọi session mới (kể cả bucket `< 5`) sang `stable`.
  - **Vì sao hash ổn định theo `session_id` vẫn chưa đủ:** Hash `bucket(session_id)` chỉ cố định một con số `0..99`. Nếu mỗi lượt hội thoại đều so lại `bucket(session_id) < canary_percent` khi tỉ lệ canary tăng từ 5% → 25%, thì tất cả các ticket đang mở có bucket từ 5 đến 24 sẽ bị đổi đột ngột từ `stable` sang `canary` giữa chừng, gây lệch ngữ cảnh và sai lệch đo lường. Do đó bắt buộc phải lưu assignment cố định cho từng session đang mở.

- **B2 — Drift (`src/lab/drift.py`, `submission/evidence/b2-drift.txt`, `submission/reports/eval-v2-peak.json`):**
  - **PSI giữa dữ liệu thường (`ds-ba0d21ce9f`) và mùa cao điểm (`ds-b9b1cd677a`):** **`PSI = 1.1114`** → mức **`drift`** (`> 0.2`).
    - Phân phối category dịch chuyển mạnh: `giao_tre` tăng vọt từ `20.0%` → `57.5%`, `hang_hong` giảm từ `35.0%` → `5.0%`, `sai_dia_chi` tăng `10.0%` → `17.5%`, `hoan_tien` giảm `20.0%` → `10.0%`, `khac` giảm `15.0%` → `10.0%`.
  - **Ảnh hưởng tới metric dù bundle `v2` không đổi (`sha256:609e2ce295d2bcca`):**
    - `score` tụt từ **`96.7%` → `90.0%`** (-6.7%): `category_acc` giảm `100.0%` → `85.0%`, `priority_acc` giảm `100.0%` → `90.0%`, `json_valid_rate` giảm `100.0%` → `95.0%` (`escalate_acc` 95.0%, `p95 = 1134 ms`, `cost = $0.000088`).
    - Điều này chứng minh chất lượng hệ thống LLM có thể tụt trên production **do phân phối đầu vào thay đổi** ngay cả khi không hề deploy bản mới.
  - **Đề xuất ngưỡng cảnh báo để tránh báo động giả:**
    - Chỉ cảnh báo `watch` khi `PSI >= 0.1` kéo dài ít nhất 2 cửa sổ thời gian liên tiếp (ví dụ theo ngày hoặc tối thiểu `n >= 100` ticket để tránh nhiễu mẫu nhỏ).
    - Kích hoạt cảnh báo `critical / drift` khi `PSI > 0.2` **kết hợp** dấu hiệu suy giảm metric online (ví dụ `json_valid_rate < 0.97`, tỉ lệ `escalate` bất thường, hoặc `field_accuracy` trên mẫu chấm định kỳ tụt > 3%).

---

## 8. Khó khăn và cách xử lý

1. **Lỗi `429 RESOURCE_EXHAUSTED` ở CP1 (Google Gemini Free Tier):**
   - *Log (đã che key):* `429 RESOURCE_EXHAUSTED ... Quota exceeded for metric: generativelanguage.googleapis.com/generate_content_free_tier_requests, limit: 5, model: gemini-3.6-flash ... Please retry in 50s`.
   - *Nguyên nhân:* `part1_adk_tracing.py` chạy liên tiếp 4 ví dụ (tổng ~8 lượt gọi LLM trong ~15 giây), vượt quá hạn mức 5 request/phút của model mặc định ở free tier.
   - *Cách xử lý:* Theo gợi ý trong `.env.example`, chạy lại với biến môi trường `GEMINI_MODEL=gemini-2.5-flash-lite` (hạn mức RPM cao hơn) → cả 4 ví dụ chạy thành công trong một lần và ghi đủ 4 trace + score lên Langfuse.
2. **Langfuse v3 `/api/public/traces` ngừng hỗ trợ (`410 Gone`):**
   - *Nguyên nhân:* Langfuse Cloud đã gỡ endpoint v3 `/api/public/traces` từ tháng 11/2026.
   - *Cách xử lý:* Chuyển sang dùng endpoint v2 `/api/public/v2/observations` để tra cứu lại danh sách `trace_id` của CP1 phục vụ đối chiếu báo cáo.

---

## 9. Tự đánh giá

- **Điểm tự chấm theo `RUBRIC.md`:**
  - **C1 (CP1):** 10/10 *(đủ 4 trace ADK + score trên Langfuse, giải thích đúng `run_async`)*
  - **C2 (CP2):** 15/15 *(`compute_digest` pass test, `registry.json` & baseline report khớp, chỉ đúng `priority` yếu nhất + ≥2 trace id)*
  - **C3 (CP3):** 25/25 *(`decide` đạt đủ 5 check + luật thiếu bằng chứng, đủ 2 log `INCONCLUSIVE` & `FAIL`)*
  - **C4 (CP4):** 20/20 *(`decide_and_record` pass test, `v2.yaml` nâng score 73.3% → 96.7%, đủ `paused` + `promoted`, có PR check xanh)*
  - **C5 (CP5):** 20/20 *(hotfix đúng `make-fault` của MSSV, đủ `blocked` → `override-promoted` → `rolled-back`, phân tích đúng nguyên nhân gốc và ngưỡng tương đối)*
  - **C6 (Báo cáo & nộp bài):** 10/10 *(đúng tên repo/file, đủ file JSON & bằng chứng, không lộ `.env`)*
  - **Bonus B1 + B2:** 10/10 *(cài đủ `StickyRouter` + 2 test tự viết; cài `psi`, chạy `drift` + `eval --dataset peak`)*
- **Điều học được nhiều nhất:** Hiểu rõ vì sao quản trị phát hành LLM không thể chỉ dựa vào ngưỡng tuyệt đối hay sửa prompt trực tiếp: mọi thay đổi (kể cả chỉnh `temperature` từ `0.1` lên `1.0` với lý do rất hợp lý) đều phải đi qua **bundle bất biến có digest**, **eval gate tương đối so với baseline**, **trace gắn version trên Langfuse** và **rollback bằng dời nhãn** để khoanh vùng và khôi phục sự cố trong vài giây.

---

## 10. Tài liệu tham khảo

- Slide bài giảng Day26 — *LLMOps & AgentOps: Release & Observability*.
- Langfuse Documentation — *Observability for Google ADK* & *OpenTelemetry Integration*.
- **Công cụ AI đã dùng:** Antigravity AI Assistant — hỗ trợ đọc/kiểm tra đặc tả các TODO, viết và kiểm thử các hàm trong `src/part1_adk_tracing.py`, `src/lab/*.py`, thiết kế `v2.yaml`, trích xuất `trace_id` từ các report JSON do CLI sinh ra và trình bày báo cáo. Toàn bộ số liệu, report JSON và trace đều được chạy trực tiếp bằng MSSV `2A202603387`.
