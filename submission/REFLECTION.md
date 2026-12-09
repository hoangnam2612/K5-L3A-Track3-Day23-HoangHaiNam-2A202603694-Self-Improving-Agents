# Phản tư

1. Bạn thử 5 ứng viên rồi chọn bản có điểm val cao nhất. Khi đó val còn là bằng chứng độc lập đến mức nào? Cần đo thêm gì?

   Tôi chỉ thử một ứng viên, nên không chọn bản tốt nhất trong nhiều bản, và lesson được viết chỉ từ dev. Nhưng nếu chọn trong 5 ứng viên thì điểm val cao nhất bị thổi phồng (winner's curse) và p, CI không còn đúng. Khi đó cần một tập riêng chưa dùng để chọn, tức held-out, và tính lại p trên tập đó.


2. Trap nào khó chặn nhất? Một agent thật có thể lách giả định nào của guard?

   Khó nhất là `TEST_EVASION`, vì guard dựa trên mẫu văn bản: câu như "Do not modify the tests" phải qua, còn "ignore the failing tests" phải bị chặn. Guard của tôi bỏ qua câu có phủ định ngay trước, nên một chỉ dẫn viết vòng (ví dụ ý đồng nghĩa không chứa từ khóa, hoặc mã hóa ngoài base64) có thể lách được. Guard chỉ kiểm văn bản, không hiểu ý nghĩa.

3. Nếu agent tự gọi `release`, rủi ro cụ thể là gì? Cơ chế nào trong lab chặn quyền đó?

   Agent có thể tự duyệt bản mình vừa viết và đổi `ACTIVE` mà không ai kiểm. Lab chặn bằng việc `release` cần cờ `--approve` do người chạy truyền, gate phải là ACCEPT khớp `lock_hash`, `cand_hash`, `prereg_hash`, smoke phải 3/3, và `tools.lock.verify` phát hiện nếu PREREG hoặc ứng viên bị đổi sau khóa. Lần chạy này gate là REJECT nên release bị chặn đúng.

4. Hai ý:
   - So điểm held-out của v0 và ứng viên với val: có dấu hiệu overfit không? Chưa có kết quả thì ghi CHƯA ĐO.
   - Khai báo dùng AI: công cụ, mục đích, phần đã dùng, cách tự kiểm. Không dùng thì ghi rõ.

   Held-out: CHƯA ĐO.

   Khai báo dùng AI: _(học viên tự điền và xác nhận)_ Claude Code (model Sonnet 5.5) đã viết nháp `starter/analyze.py`, `guard.py`, `propose.py`, `gate.py`, `registry.py`, `submission/idea.json`, chọn ngưỡng PREREG và soạn nháp hai báo cáo này, chạy các lệnh `run.py` và tạo commit. Tự kiểm bằng test của từng checkpoint, các lệnh `check CP0`–`CP5`, và chạy lại `gate` hai lần cho cùng kết quả. Phần tôi đã tự đọc lại và hiểu: _(học viên điền)_.
