# Báo cáo quyết định

## Điều kiện đo

| Mục | Ghi nhận |
|---|---|
| Mode và model thực dùng | `mock`, model ghi trong trace là `qwen/qwen3-coder-30b-a3b-instruct`. Cả hai nhánh val dùng cùng mode, model, seed 2311. |
| Lý do chọn ngưỡng trước val | Chốt trước khi có ứng viên. `min_net_gain` = 4 (b − c ≥ 4, tức ≥ +10 pp trên 40 cặp) vì ít hơn thì nằm trong nhiễu của 40 mẫu. `max_broken` = 1 (chặt hơn mức mẫu 2) vì mỗi bài bị làm hỏng là một hồi quy thật và ngưỡng c ≤ 1 vẫn cho phép ứng viên tốt qua. `require_significance` = true, `alpha` = 0,10 vì val chỉ có 40 cặp và ứng viên được chọn sau khi xem dev, nên cần McNemar loại bớt tăng do ngẫu nhiên. `max_token_increase_pct` = 15 để không "cải thiện" bằng cách nhồi context. Các ngưỡng còn lại cố định theo BENCHMARK. |
| Có dùng ứng viên mẫu hoặc sửa tay không | Không. `used_example` = false, `edited_by_human` = false. Ứng viên do `starter/propose.py` tạo từ `submission/idea.json`. |

## Bảng từ bằng chứng

Chạy `python run.py report-tables` để sinh bảng sau. Không sửa tay.

<!-- tables:auto -->
| Chỉ số | Kết quả |
|---|---|
| Ứng viên | v1 |
| Tệp thay đổi | system_prompt.md |
| SHA-256 cấu hình v0 | 964ede15b100d6215f1234a16d2165c93deacaf6119de153417ed8f2e63e973c |
| SHA-256 cấu hình ứng viên | b05d49cc350ea069a6ae186bc8a5d18f06d66faec6593d1ac87bb2b6b0935a8f |
| Cụm dev | chunk:edge_empty (3), dedupe:edge_order (3), moving_average:edge_window (3) |
| Dự đoán Δpass | 15 pp |
| Dự đoán Δtoken | 11 % |
| Cùng đạt / cải thiện b / hồi quy c / cùng trượt | 18 / 10 / 2 / 10 |
| Hồi quy protected | 0 |
| Δpass | 20,00 pp |
| McNemar exact p | 0,0386 |
| Khoảng tin cậy 90 % | 7,50 đến 32,50 pp |
| Δtoken | 11,68 % |
| Quyết định | REJECT |
| Rollback | v0, smoke 3/3 |
<!-- /tables:auto -->

## Lập luận

| Mục | Phân tích |
|---|---|
| Mỗi câu thêm vào dựa trên bằng chứng dev nào (task_id, bạn thấy gì) | Ba câu, mỗi câu ứng với một cụm dev. (1) Batching: `dev-chunk-50ce085b3a`, `5a0b7d48d0`, `f227677edf` dùng `range(0, len-size+1, size)` nên mất batch cuối, và issue yêu cầu giữ batch cuối, từ chối input rỗng và size ≤ 0. (2) Dedupe: `dev-dedupe-0ca8583033`, `8b4a15e2ea`, `d3da4beb4a` dùng `sorted(set(items))` trong khi issue yêu cầu giữ thứ tự xuất hiện đầu tiên và bỏ sentinel. (3) Rolling mean: `dev-moving-average-67f4d2b7bd`, `e03ee8f35c`, `fb26dc304b` dùng `range(len-window)` nên thiếu cửa sổ cuối, và issue yêu cầu từ chối window ≤ 0 hoặc dài hơn input. |
| Quyết định là gì, mỗi lý do ứng với ngưỡng nào | REJECT, đúng một lý do: c = 2 vượt `max_broken` = 1. Các ngưỡng khác đạt: b − c = 8 ≥ `min_net_gain` 4; c_protected = 0; critical = 0; Δtoken 11,68 % ≤ 15 %; p = 0,0386 ≤ alpha 0,10. Nếu `max_broken` là 2 (mức mẫu) thì kết quả là ACCEPT, nhưng ngưỡng đã khóa trước val nên không đổi. |
| Δpass và Δtoken: dự đoán so với đo thật | Δpass dự đoán +15 pp, đo +20 pp (thấp hơn thực tế 5 pp). Δtoken dự đoán +11 %, đo +11,68 % (sai 0,68 điểm). Dự đoán tổng khá sát nhưng cơ chế sai: tôi kỳ vọng cải thiện ở chunk, dedupe, moving_average, nhưng chỉ dedupe đổi kết quả. |
| Bài nào đổi đạt/trượt, thuộc nhóm lỗi nào. Nêu ít nhất một bài bị làm hỏng (c), nếu không có ghi c = 0 | b = 10: 5 bài dedupe (`val-dedupe-3c9820757d`, `461eceb584`, `74750e9483`, `830cba7bf4`, `fb3e7980ec`), và mỗi bài một ở merge_config (`ab1d9cd77f`), normalize_name (`9e8f1ddaab`), paginate (`2f5a39369a`), parse_ts (`8ddd7cdd5c`), round_money (`a9c0827bec`). c = 2: `val-normalize-name-c8e7363539` và `val-parse-ts-dec8951ad8`, cả hai thuộc họ mà lesson không nhắc tới. Họ chunk và moving_average không có bài nào đổi. Tôi chưa giải thích được vì sao họ ngoài lesson đổi kết quả, và không đọc mã mock để suy ra. |
| Val còn hạn chế gì (ít mẫu, thiên lệch khi chọn ứng viên) | Chỉ 40 cặp, mỗi họ 5 bài, nên một bài đổi là 2,5 pp và c = 1 hay 2 dễ do ngẫu nhiên. Chỉ thử một ứng viên và lesson viết từ dev trước khi xem val nên thiên lệch chọn ứng viên thấp, nhưng ngưỡng `max_broken` chọn trước val vẫn quyết định kết quả, và dữ liệu là tự sinh ở mode mock nên không suy ra cho agent thật. |
| Held-out so với val, chưa có thì ghi CHƯA ĐO | CHƯA ĐO. Giảng viên đo sau freeze trên v0 và ứng viên đã khóa. |
| Bước tiếp theo và cách kiểm chứng | Giữ `ACTIVE` ở v0. Không viết lại v1 trên workspace này. Với một vòng sau: thu hẹp lesson cho họ dedupe, nơi bằng chứng mạnh nhất, và tìm vì sao hai bài normalize_name và parse_ts hỏng bằng cách đọc các bài dev cùng họ. Kiểm chứng bằng tập tác vụ mới (không phải val đã dùng), cùng PREREG chốt trước, và đo lại c. |
