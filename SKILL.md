---
name: fnt-payos-embedded-payment-link
description: >-
  Kích hoạt khi: Cần giải pháp thanh toán VietQR nhanh gọn cho SaaS, thương mại điện tử hoặc sự kiện mà doanh nghiệp/cá nhân muốn tiền về thẳng tài khoản ngân hàng. Triển khai cổng thanh toán PayOS (payOS.vn) hỗ trợ tạo link thanh toán VietQR động, nhúng giao diện Embedded Checkout trực tiếp trên web, xác thực chữ ký HMAC-SHA256 và đối soát webhook thời gian thực. Đầu ra: Service tích hợp PayOS hỗ trợ createPaymentLink, getPaymentLinkInformation, cancelPaymentLink và verifyWebhook.
---

# Tích hợp PayOS tạo link thanh toán QR và đối soát webhook tức thì

> **Nhóm chuyên môn:** Tích hợp Web/App & Fintech Việt Nam | **Repository:** `vbc-official/fnt-payos-embedded-payment-link`

## 1. Khi nào kích hoạt
- Cần giải pháp thanh toán VietQR nhanh gọn cho SaaS, thương mại điện tử hoặc sự kiện mà doanh nghiệp/cá nhân muốn tiền về thẳng tài khoản ngân hàng.
- Muốn nhúng giao diện quét mã QR trực tiếp vào trang checkout (Embedded Checkout) hoặc chuyển hướng sang trang thanh toán PayOS.
- Cần thư viện SDK chính thức (@payos/node hoặc Python/PHP) kèm đối soát webhook tức thì.

## 2. Căn cứ pháp lý & Chuẩn nghiệp vụ
- Đặc tả API PayOS v2 (api-merchant.payos.vn): tạo link thanh toán /v2/payment-requests, truy vấn và hủy link.
- Quy tắc tạo chữ ký signature PayOS: sắp xếp các trường theo alphabet, nối dạng key=value phân tách bởi '&' và ký HMAC-SHA256 bằng Checksum Key.
- Chuẩn xác thực Webhook PayOS: kiểm tra chữ ký trên object data của payload webhook trước khi cập nhật đơn hàng.

## 3. Dữ liệu đầu vào cần thu thập
| Thông tin cần có | Mô tả & Yêu cầu cụ thể |
| :--- | :--- |
| **Bộ khóa API PayOS** | Client ID, API Key và Checksum Key lấy từ kênh thanh toán trên dashboard PayOS. |
| **Mã đơn hàng số nguyên (orderCode)** | Số nguyên dương duy nhất (tối đa 9007199254740991 theo chuẩn JavaScript safe integer) cho mỗi yêu cầu thanh toán. |
| **Thông tin thanh toán** | amount (số nguyên VND), description (tối đa 25 ký tự không dấu), returnUrl, cancelUrl và expiredAt (Unix timestamp). |
| **Webhook URL công khai** | Endpoint HTTPS đã đăng ký và xác thực thành công trên giao diện quản trị PayOS. |

## 4. Quy trình thực hiện từng bước
### Bước 1: Khởi tạo PayOS Client và chuẩn bị dữ liệu đơn hàng
  - Cấu hình biến môi trường PAYOS_CLIENT_ID, PAYOS_API_KEY, PAYOS_CHECKSUM_KEY an toàn ở phía backend.
  - Ánh xạ mã đơn hàng nội bộ (có thể là UUID hoặc chuỗi) sang orderCode dạng số nguyên dương duy nhất và lưu ánh xạ 1-1 trong DB.

### Bước 2: Tạo link thanh toán hoặc QR nhúng (Embedded Checkout)
  - Gọi createPaymentLink với orderCode, amount, description (<= 25 ký tự), items, cancelUrl, returnUrl và expiredAt.
  - Sử dụng checkoutUrl trả về để redirect hoặc dùng qrCode / bin / accountNumber / accountName để render giao diện thanh toán nhúng ngay trên trang của mình.

### Bước 3: Đăng ký và kiểm tra Endpoint xác thực Webhook
  - Xây dựng route POST /webhooks/payos có khả năng phản hồi HTTP 200 OK cho request ping kiểm tra ban đầu từ PayOS.
  - Sử dụng hàm verifyPaymentWebhookData(webhookBody) của SDK hoặc tự sắp xếp alphabet các trường trong webhookBody.data để kiểm tra chữ ký HMAC-SHA256 với Checksum Key.

### Bước 4: Đối soát số tiền, trạng thái và gạch nợ an toàn
  - Kiểm tra webhookBody.code === '00' và webhookBody.success === true, sau đó đối chiếu data.orderCode và data.amount với đơn hàng trong DB.
  - Áp dụng khóa transaction (hoặc điều kiện WHERE status = 'PENDING') để đảm bảo đơn hàng chỉ được kích hoạt một lần duy nhất.

### Bước 5: Xử lý hủy link thanh toán và đồng bộ trạng thái chủ động
  - Khi khách hàng đổi phương thức thanh toán hoặc hủy đơn, gọi API cancelPaymentLink(orderCode) để vô hiệu hóa mã QR cũ.
  - Tại trang returnUrl hoặc khi người dùng bấm 'Tôi đã chuyển khoản', gọi getPaymentLinkInformation(orderCode) để kiểm tra lại trạng thái mới nhất.

## 5. Công thức & Quy tắc kiểm soát
- orderCode của PayOS bắt buộc là số nguyên dương (integer) và không được trùng lặp giữa các lần tạo link thanh toán.
- Chuỗi ký tạo payment-request: 'amount=' + amount + '&cancelUrl=' + cancelUrl + '&description=' + description + '&orderCode=' + orderCode + '&returnUrl=' + returnUrl.
- description gửi sang PayOS giới hạn tối đa 25 ký tự (hoặc 9 ký tự với một số ngân hàng đặc thù) để đảm bảo hiển thị trọn vẹn nội dung chuyển khoản.

## 6. Lỗi thường gặp & Checklist nghiệm thu
### Lỗi thực tế cần tránh
- [!] Dùng cùng một orderCode khi khách bấm thanh toán lại sau khi hủy hoặc hết hạn dẫn đến lỗi trùng mã từ PayOS.
- [!] Không kiểm tra chữ ký webhook bằng Checksum Key mà tin tưởng thẳng payload JSON gửi lên endpoint.
- [!] Truyền description quá dài hoặc có dấu tiếng Việt khiến API PayOS từ chối hoặc bị ngân hàng cắt mất thông tin.

### Checklist đầu ra bắt buộc
- [ ] Service tích hợp PayOS hỗ trợ createPaymentLink, getPaymentLinkInformation, cancelPaymentLink và verifyWebhook.
- [ ] Bảng ánh xạ orderCode (bigint) với order_id nội bộ có unique index.
- [ ] Giao diện Embedded Checkout hoặc Redirect hoạt động ổn định kèm đếm ngược hết hạn QR.
- [ ] Xác nhận đăng ký Webhook thành công trên PayOS Dashboard và test giao dịch thật 2.000 VND - 5.000 VND.
