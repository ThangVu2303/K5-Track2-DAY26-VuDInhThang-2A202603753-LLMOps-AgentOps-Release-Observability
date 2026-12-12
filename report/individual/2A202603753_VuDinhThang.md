# Báo cáo cá nhân · Day26 Release gate — VuDinhThang-2A202603753

## 1. Thông tin

- Họ tên: Vũ Đình Thắng
- MSSV (trùng `student.yaml`): 2A202603753
- Email: 26ai.thangvd2@vinuni.edu.vn
- Link repository: https://github.com/ThangVu2303/K5-Track2-DAY26-VuDInhThang-2A202603753-LLMOps-AgentOps-Release-Observability
- Dataset version: `ds-9c591afd97` (dữ liệu thường), `ds-15ae2cf4ac` (cao điểm)
- Hệ điều hành / Python: Windows 11 / Python 3.11.9

## 2. CP1 — Trace agent ADK

| Example | Trace id | Nội dung chứng minh | Ảnh |
|---|---|---|---|
| 1 | `3efc6bdd6f155eb841aba7e00906deb8` | Span tool `say_hello`, output "Hello Langfuse 👋" | [ảnh](../../submission/evidence/cp1-trace-example1.png) |
| 2 | `0dd10e2602ca8096877cf69c99abda5b` | Tên `hello-agent-request`, tag `google-adk`, `cookbook`, metadata `example = named-trace` | [ảnh](../../submission/evidence/cp1-trace-named.png) |
| 3 | `23e67888c57c51cf4bd84f43c9697d40` | Span riêng: `researcher` 330 token, `writer` 807 token | [cây span](../../submission/evidence/cp1-trace-pipeline.png), [researcher](../../submission/evidence/cp1-trace-pipeline-tokens-researcher.png), [writer](../../submission/evidence/cp1-trace-pipeline-tokens-writer.png) |
| 4 | `3a29c1092d223cf1a7c01ce2e81b00ae` | `adk-request` có score `user-feedback` = 1 | [score](../../submission/evidence/cp1-trace-score.png), [tên trace](../../submission/evidence/cp1-trace-score-name.png) |

**Vì sao Example 2 phải dùng `run_async()`:** `propagate_attributes` đặt tên, tag và metadata vào OTel context, và context này nằm trong `contextvars` của luồng đang chạy. `run_async()` chạy ngay trong coroutine hiện tại nên mọi span con đều nhận được. `Runner.run()` lại chạy agent trong một thread khác với event loop riêng, mà thread mới mặc định bắt đầu với context rỗng, nên attributes có thể bị mất và span bị tách sang trace khác. Ở trace `0dd10e26…`, `langfuse.trace.name` và `langfuse.trace.tags` nằm ngay trên span `invocation [hello_app]` do ADK tạo ra, tức là context đã đi vào bên trong agent.

**Phát hiện thêm:** với google-adk 2.16.1 tôi đang dùng, `run()` đã tự chép context sang thread mới (`contextvars.copy_context().run` trong `runners.py`). Tôi thử cả hai cách dưới cùng một `propagate_attributes`, dùng LLM giả: cả hai đều cho span đúng tên và cùng trace id. Vậy ở bản này `run()` không còn làm mất attributes. `run_async()` vẫn là lựa chọn nên dùng vì không phụ thuộc vào chi tiết đó, không chặn event loop, và chính ADK ghi rằng `run()` chỉ dành cho thử nghiệm cục bộ.

## 3. CP2 — Release unit và baseline

- **Digest của v1:** `sha256:417e8368e80dc27a`
- **Trường trong digest:** `model`, `params`, `prompt`, `tools`, vì đổi bất kỳ trường nào cũng có thể đổi hành vi. `name`, `description`, `commit_message` nằm ngoài vì chỉ mô tả: sửa một câu ghi chú không được tạo ra "bản khác". Ví dụ chỉ đổi temperature 0.2 → 0.9 đã ra digest khác, `sha256:a20cae0b039ee835`.
- **Metric baseline v1** ([report](../../submission/reports/eval-v1-417e8368.json)): score 75,0% (category 90%, priority 70%, escalate 65%), json_valid 100%, tool_error 0%, p95 1084 ms, cost $0,000064/ticket.
- **Trace lọc theo version** `v1-417e8368`: [ảnh](../../submission/evidence/cp2-langfuse-filter-v1.png)
- **Field yếu nhất: `escalate` (65%, sai 7/20 ticket).** Trong đó 6 ticket bị escalate thừa, 1 ticket (T030) bị bỏ sót. Prompt v1 chỉ nói "escalate là true hoặc false" mà không nói khi nào.

| Ticket | Trace id | Output của v1 | Đúng phải là |
|---|---|---|---|
| T001 (trễ 2 ngày) | `cff7649443431f8f2f261b2d62577317` | P2, `escalate: true` | `escalate: false` |
| T006 (chờ hoàn tiền) | `47ad210892ab36fab8be1a2aa2454033` | P2, `escalate: true` | `escalate: false` |
| T030 (hàng vỡ, 11,5 triệu) | `63958169a524062464f879410029c494` | P1, `escalate: false` | `escalate: true` |

- **Sửa `v1.yaml` sau khi đã đăng ký:** tôi đổi temperature 0.2 → 0.3 rồi chạy `eval --label production`. CLI dừng vì digest file là `sha256:f749318531a3be89`, khác `sha256:417e8368e80dc27a` trong registry ([log](../../submission/evidence/cp2-v1-immutable.txt)). Như vậy là đúng: nếu nội dung của v1 đổi được thì audit "production là v1" không còn nghĩa, và rollback về v1 sẽ không khôi phục đúng thứ đã chạy. Tôi đã hoàn tác file.

## 4. CP3 — Eval gate

- **Lần INCONCLUSIVE** ([log](../../submission/evidence/cp3-gate-inconclusive.txt)): so baseline đầy đủ với `eval --bundle release/bundles/v1.yaml --limit 10`. Kết quả INCONCLUSIVE vì n = 10 < `min_samples` = 15.
- **Lần thử `scratch/v1-temp.yaml`** ([log](../../submission/evidence/cp3-gate-scratch.txt)): v1 với temperature 0.9. Kết quả FAIL vì `score_drop` = 0,1167 > 0,02 (score 75,0% → 63,3%). Bốn check còn lại đều đạt.
- **INCONCLUSIVE khác FAIL:** FAIL là có đủ bằng chứng rằng bản này không đạt, phải sửa bundle. INCONCLUSIVE là chưa biết, phải thu thêm bằng chứng. Ở lần limit 10, bundle giống hệt baseline nhưng score đo được chỉ 66,7% so với 75,0% trên đủ 20 ticket: lệch 8,3 điểm % hoàn toàn do mẫu nhỏ. Vì vậy không được coi nó là PASS, và cũng không được kết luận là FAIL.
- **Vì sao `score_drop` so với baseline:** câu hỏi của release là "có tệ hơn bản đang chạy không". Nếu dùng ngưỡng tuyệt đối, ví dụ score ≥ 60%, bản temperature 0.9 với 63,3% vẫn lọt dù đã tụt 11,7 điểm %.

## 5. CP4 — Candidate và phát hành

- **v2 sửa gì:** digest `sha256:61536452456235b4`, chỉ đổi `prompt`, giữ nguyên model, params, tools.
  - Thêm luật `escalate`: true khi P1, không escalate chỉ vì khách chờ lâu hoặc là VIP. Nhắm vào lỗi escalate thừa ở CP2.
  - Thêm luật P1/P2/P3. Nhắm vào `priority` (70%).
  - Thêm một ví dụ: ticket trễ 3 ngày là P2, không escalate.

| Metric | v1 | v2 |
|---|---|---|
| score | 75,0% | 91,7% |
| category / priority / escalate | 90% / 70% / 65% | 95% / 95% / 85% |
| p95 latency | 1084 ms | 1160 ms |
| cost / item | $0,000064 | $0,000091 |

- **Đánh đổi:** prompt dài hơn làm p95 tăng ×1,07 (giới hạn ×1,3) và cost tăng ×1,42 (giới hạn ×2,0). Đổi lại score tăng 16,7 điểm %.
- **Vẫn còn lỗi:** `escalate` mới đạt 85%. T008, T010 và T023 vẫn sai.
- **Release** ([log](../../submission/evidence/cp4-release.txt)):
  - `paused`: `rel-ceaf63981b`, judge_coverage 70% < 90%. [Gate report](../../submission/reports/rel-ceaf63981b-gate.json)
  - `promoted`: `rel-1bcf7da2ba`, cả 5 check đạt. [Gate report](../../submission/reports/rel-1bcf7da2ba-gate.json)
- **PR có check xanh:** [PR #1](https://github.com/ThangVu2303/K5-Track2-DAY26-VuDInhThang-2A202603753-LLMOps-AgentOps-Release-Observability/pull/1), [ảnh](../../submission/evidence/cp4-pr-green.png), [log CI](../../submission/evidence/cp4-ci-green.txt)
- **So sánh trace v1 và v2 trên cùng ticket** (release `rel-1bcf7da2ba`, [ảnh](../../submission/evidence/cp4-trace-v1-vs-v2.png)):

| Ticket | Trace v1 | Trace v2 | Thay đổi |
|---|---|---|---|
| T001 | `8bd08fcdf2d32632bb6121e716238ca1` | `3676f17e7b8dfeff9aa7ebc6c91bd8b5` | escalate sai → đúng |
| T002 | `bc77762c211c21a64cd40b219ae9a929` | `853856892ad952a63b827d67966d43d6` | priority sai → đúng |

## 6. CP5 — Báo cáo sự cố hotfix

**Timeline** (12/12/2026, GMT+7; [log sự cố](../../submission/evidence/cp5-incident.txt), [log rollback](../../submission/evidence/cp5-rollback.txt)):

| Giờ | Sự kiện | Release id |
|---|---|---|
| 23:24:07 | Mở PR #2 thêm `v3-hotfix.yaml`, check `eval-gate` đỏ, không merge | — |
| 23:24:50 | Gate FAIL, `blocked`, production vẫn là v2 | `rel-a11b8bb3be` |
| 23:24:55 | Sales ép phát hành, `override-promoted`, production là v3 | `rel-df326ce808` |
| sau đó | `eval --label production` xác nhận p95 2015 ms, cost $0,001509 | [report](../../submission/reports/eval-v3-hotfix-eb62e2df.json) |
| 23:25:01 | `rolled-back`, production về v2 | `rel-58776ac83c` |

**Thay đổi trong hotfix** ([diff](../../submission/evidence/cp5-diff.txt)): chỉ một trường, `model: logix-mini → logix-pro`. Commit message: "Nâng model để tăng chất lượng phân loại".

**Nguyên nhân gốc:** hotfix đổi sang model lớn hơn mà không xét chi phí và độ trễ. Message của đồng nghiệp đúng về chất lượng (91,7% → 98,3%) nhưng không nhắc tới cái giá phải trả.

1. Trường bị đổi: `model`. Prompt, params và tools giữ nguyên, nên khác biệt chỉ đến từ model.
2. Biểu hiện trong trace, cùng ticket, release `rel-a11b8bb3be`:

| Ticket | Trace v2 | Trace v3 | Latency | Cost |
|---|---|---|---|---|
| T001 | `9160834364e472024a3d658773085f7a` | `0c1dff5b305470de7d8eb03a97082f6e` | 1079,8 → 1935,4 ms | $0,000091 → $0,001517 |
| T005 | `44dfd1c2739b878644028704e88e4070` | `5ed774449688f90ec1c62b07d9efa6c2` | 1159,7 → 2015,3 ms | $0,000091 → $0,001517 |

   Cả hai ticket này v2 đã trả lời đúng hết, nên phần trả thêm không mua được gì. Độ trễ mô phỏng nằm ở metadata `latency_ms_simulated`. Ảnh: [T001](../../submission/evidence/cp5-trace-hotfix-1.png), [T005](../../submission/evidence/cp5-trace-hotfix-2.png).

3. Check gate hỏng: `p95_latency_ratio` = 1,7378 (giới hạn 1,3) và `cost_ratio` = 16,5824 (giới hạn 2,0). Ba check còn lại đạt.

**Tác động:** nếu giữ v3, mỗi 1 triệu ticket tốn khoảng $1.509 thay vì $91, và p95 tăng 855 ms.

**Nếu policy chỉ có ngưỡng tuyệt đối:** lỗi này **không bị bắt**. Hai ngưỡng tuyệt đối là json_valid (100% ≥ 95%) và tool_error (0% ≤ 5%) đều đạt. Thêm ngưỡng tuyệt đối cho score cũng không giúp gì vì score còn tăng. Chỉ so với baseline mới thấy cost gấp 16,6 lần.

**Override:** `emergency-promotion-v1`, ticket INC-2601, lý do "Sales yêu cầu phát hành ngay trong tối; chấp nhận rủi ro p95 và cost vượt ngưỡng, theo dõi production và sẵn sàng rollback về v2". Trong thực tế override nên cần người duyệt khác người yêu cầu, có thời hạn tự hết hiệu lực, kèm sẵn version để rollback, và được xem lại sau sự cố. Gate vẫn phải chạy và ghi FAIL, như audit của `rel-df326ce808`: override là chấp nhận rủi ro, không phải sửa kết quả gate.

**Rollback:** `rollback --to-version 2 --reason "…" --ticket INC-2601`, chạy hết **1,9 giây**. Cần ba thứ: v2 còn trong registry, file bundle còn đúng digest, và quyền dời nhãn. Nhanh hơn rollback code vì chỉ dời nhãn `production` về một version đã qua gate: không revert, không build, không deploy, không chạy lại eval.

**Phòng ngừa:**
- Bắt buộc check `eval-gate` bằng branch protection, để PR đỏ không thể merge.
- Đổi `model` phải ghi cost và p95 dự kiến trong PR.
- Thêm trần tuyệt đối cho cost/ticket và p95, để nhiều lần tăng nhỏ liên tiếp không lách được ngưỡng tương đối. Đổi policy thì tăng `policy_version`.
- Nếu cần chất lượng của `logix-pro`, chỉ định tuyến ticket khó sang model này và chạy canary trước.

**PR có check đỏ:** [PR #2](https://github.com/ThangVu2303/K5-Track2-DAY26-VuDInhThang-2A202603753-LLMOps-AgentOps-Release-Observability/pull/2), [ảnh](../../submission/evidence/cp5-pr-red.png), [log CI](../../submission/evidence/cp5-ci-red.txt). File `v3-hotfix.yaml` có trên `main` vì đề yêu cầu nộp, được thêm bằng commit riêng, không merge PR.

## 7. Bonus

**B1 — Canary** ([test](../../tests/test_my_canary.py)): 4 test kiểm tra (1) session đang mở giữ nguyên cohort khi tỉ lệ đổi 5 → 25 → 50 → 0, (2) session mới theo tỉ lệ hiện tại, (3) abort trả đúng danh sách cần drain và session mới đi stable, (4) session đã đóng được gán lại. Tôi thử sửa `assign` để bốc thăm lại ở mỗi lượt thì test hỏng như mong đợi.

Hash ổn định theo session_id chưa đủ vì chỉ cố định *bucket*, không cố định *kết quả*. Một ticket có bucket 10 là stable ở mức 5%, nhưng nếu đánh giá lại khi tăng lên 25% thì thành canary giữa cuộc hội thoại. Phải lưu kết quả ở lần gán đầu tiên.

**B2 — Drift** ([log drift](../../submission/evidence/b2-drift.txt), [log eval](../../submission/evidence/b2-eval-peak.txt)): PSI = 0,1438, mức `watch`. Lệch nhiều nhất là `giao_tre` 45,0% → 57,5% và `hang_hong` 15,0% → 5,0%.

| v2, cùng bundle | Dữ liệu thường | Cao điểm |
|---|---|---|
| score | 91,7% | 86,7% |
| category / priority / escalate | 95% / 95% / 85% | 80% / 95% / 85% |
| json_valid | 100% | 95% |

Bundle không đổi nhưng score giảm 5 điểm %, chủ yếu ở `category`. Mỗi bộ chỉ có 20 ticket, một ticket bằng 5 điểm % của một field, nên đây là dấu hiệu cần theo dõi chứ chưa chứng minh drift là nguyên nhân.

Ngưỡng đề xuất: PSI 0,1–0,2 chỉ ghi nhận. Báo động khi PSI > 0,2 trong hai cửa sổ liên tiếp với đủ mẫu (ví dụ ≥ 200 ticket mỗi cửa sổ), hoặc khi PSI > 0,1 **và** score giảm quá 2 điểm %. So với cùng mùa năm trước để mùa cao điểm bình thường không gây báo động giả.

## 8. Khó khăn và cách xử lý

- **Report dễ bị ghi đè:** `eval` đặt tên file theo bundle và digest, nên `--limit 10` hoặc `--dataset peak` sẽ đè lên report trước đó của cùng bundle. Xử lý: dùng `--out` đặt tên riêng (`eval-v1-limit10.json`, `eval-v2-peak.json`).
- **API Langfuse cũ đã bị gỡ:** đọc trace qua `/api/public/traces` trả về `HTTP 410 Gone`. Xử lý: chuyển sang `/api/public/v2/observations` và `/api/public/v3/scores`.
- **Không thấy `adk-request` trên Langfuse:** trang Sessions hiện gốc là `invocation [hello_app]`. Xử lý: mở trace theo trace id ở trang Tracing thì thấy span `adk-request` và score.

- **Lời giải thích về `run_async()` không khớp bản ADK mới:** kiểm tra mã nguồn và đo trực tiếp thì thấy `run()` ở 2.16.1 đã chép context. Xử lý: ghi cả cơ chế gốc lẫn kết quả đo ở mục 2.

## 9. Tự đánh giá

**Điểm tự chấm theo `RUBRIC.md`** (chưa biết kết quả test ẩn):

| Tiêu chí | Tự chấm | Lý do |
|---|---:|---|
| C1 — Trace agent ADK | 10/10 | Đủ 4 trace đúng yêu cầu, đã kiểm chứng `run_async()` bằng thử nghiệm |
| C2 — Release unit và baseline | 15/15 | Test digest đạt, report có trace, chỉ ra `escalate` yếu nhất kèm 3 trace |
| C3 — Eval gate | 24/25 | Test công khai đạt, đủ log INCONCLUSIVE và FAIL. Trừ 1 vì chưa tự viết test biên cho gate |
| C4 — Candidate và phát hành | 18/20 | v2 PASS, score tăng 16,7 điểm %. Trừ 2 vì `escalate` mới đạt 85%, còn sai 3 ticket |
| C5 — Sự cố hotfix | 19/20 | Đủ blocked, override, rollback và nguyên nhân gốc. Trừ 1 vì sự cố là diễn tập, từ lúc bị chặn đến rollback chỉ 11 giây |
| C6 — Báo cáo và nộp bài | 9/10 | Đủ file và ảnh. Trừ 1 vì phần soạn thảo có AI hỗ trợ nhiều |
| **Tổng** | **95/100** | |
| Bonus B1 | 5/5 | 4 test riêng, bắt được lỗi bốc thăm lại ở mỗi lượt |
| Bonus B2 | 4/5 | Có PSI và ngưỡng đề xuất. Trừ 1 vì mẫu 20 ticket quá nhỏ để kết luận về drift |

**Điều học được nhiều nhất:** điểm chất lượng tăng không có nghĩa là bản đó nên được phát hành. Hotfix của tôi nâng score từ 91,7% lên 98,3%, nhìn riêng chất lượng thì tốt hơn v2, nhưng cost gấp 16,6 lần và p95 gấp 1,74 lần. Chỉ khi so với baseline trên nhiều chiều cùng lúc mới thấy vấn đề, còn hai ngưỡng tuyệt đối trong policy đều cho qua. Nhờ mỗi bản có version và digest rõ ràng, việc đưa production về v2 chỉ là dời một nhãn, mất 1,9 giây.

## 10. Tài liệu tham khảo

- Tài liệu đề bài trong repo; Langfuse Cookbook "Observability for Google ADK"; tài liệu Langfuse API.
- **Công cụ AI:** Claude Code. Đã dùng để viết code các TODO (CP1–CP4, bonus) và test canary, soạn `v2.yaml` (luật priority/escalate rút ra từ nhãn trong `data/`, có tham khảo `mock_llm.py`), chạy các lệnh CLI, tạo PR và soạn nháp báo cáo này. Ảnh Langfuse do tôi tự chụp.
