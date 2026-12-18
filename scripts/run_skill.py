#!/usr/bin/env python3
"""Python runner and input validator for fnt-payos-embedded-payment-link."""

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

SKILL_SPEC: Dict[str, Any] = json.loads(r"""{
  "id": "405",
  "slug": "fnt-payos-embedded-payment-link",
  "title": "Tích hợp PayOS tạo link thanh toán QR và đối soát webhook tức thì",
  "description": "Triển khai cổng thanh toán PayOS (payOS.vn) hỗ trợ tạo link thanh toán VietQR động, nhúng giao diện Embedded Checkout trực tiếp trên web, xác thực chữ ký HMAC-SHA256 và đối soát webhook thời gian thực.",
  "category": "Tích hợp Web/App & Fintech Việt Nam",
  "language": "vi",
  "nd30Compliant": false,
  "inputsRequired": [
    {
      "field": "Bộ khóa API PayOS",
      "detail": "Client ID, API Key và Checksum Key lấy từ kênh thanh toán trên dashboard PayOS."
    },
    {
      "field": "Mã đơn hàng số nguyên (orderCode)",
      "detail": "Số nguyên dương duy nhất (tối đa 9007199254740991 theo chuẩn JavaScript safe integer) cho mỗi yêu cầu thanh toán."
    },
    {
      "field": "Thông tin thanh toán",
      "detail": "amount (số nguyên VND), description (tối đa 25 ký tự không dấu), returnUrl, cancelUrl và expiredAt (Unix timestamp)."
    },
    {
      "field": "Webhook URL công khai",
      "detail": "Endpoint HTTPS đã đăng ký và xác thực thành công trên giao diện quản trị PayOS."
    }
  ],
  "workflowSteps": [
    {
      "stepTitle": "Khởi tạo PayOS Client và chuẩn bị dữ liệu đơn hàng",
      "actions": [
        "Cấu hình biến môi trường PAYOS_CLIENT_ID, PAYOS_API_KEY, PAYOS_CHECKSUM_KEY an toàn ở phía backend.",
        "Ánh xạ mã đơn hàng nội bộ (có thể là UUID hoặc chuỗi) sang orderCode dạng số nguyên dương duy nhất và lưu ánh xạ 1-1 trong DB."
      ]
    },
    {
      "stepTitle": "Tạo link thanh toán hoặc QR nhúng (Embedded Checkout)",
      "actions": [
        "Gọi createPaymentLink với orderCode, amount, description (<= 25 ký tự), items, cancelUrl, returnUrl và expiredAt.",
        "Sử dụng checkoutUrl trả về để redirect hoặc dùng qrCode / bin / accountNumber / accountName để render giao diện thanh toán nhúng ngay trên trang của mình."
      ]
    },
    {
      "stepTitle": "Đăng ký và kiểm tra Endpoint xác thực Webhook",
      "actions": [
        "Xây dựng route POST /webhooks/payos có khả năng phản hồi HTTP 200 OK cho request ping kiểm tra ban đầu từ PayOS.",
        "Sử dụng hàm verifyPaymentWebhookData(webhookBody) của SDK hoặc tự sắp xếp alphabet các trường trong webhookBody.data để kiểm tra chữ ký HMAC-SHA256 với Checksum Key."
      ]
    },
    {
      "stepTitle": "Đối soát số tiền, trạng thái và gạch nợ an toàn",
      "actions": [
        "Kiểm tra webhookBody.code === '00' và webhookBody.success === true, sau đó đối chiếu data.orderCode và data.amount với đơn hàng trong DB.",
        "Áp dụng khóa transaction (hoặc điều kiện WHERE status = 'PENDING') để đảm bảo đơn hàng chỉ được kích hoạt một lần duy nhất."
      ]
    },
    {
      "stepTitle": "Xử lý hủy link thanh toán và đồng bộ trạng thái chủ động",
      "actions": [
        "Khi khách hàng đổi phương thức thanh toán hoặc hủy đơn, gọi API cancelPaymentLink(orderCode) để vô hiệu hóa mã QR cũ.",
        "Tại trang returnUrl hoặc khi người dùng bấm 'Tôi đã chuyển khoản', gọi getPaymentLinkInformation(orderCode) để kiểm tra lại trạng thái mới nhất."
      ]
    }
  ],
  "rules": [
    "orderCode của PayOS bắt buộc là số nguyên dương (integer) và không được trùng lặp giữa các lần tạo link thanh toán.",
    "Chuỗi ký tạo payment-request: 'amount=' + amount + '&cancelUrl=' + cancelUrl + '&description=' + description + '&orderCode=' + orderCode + '&returnUrl=' + returnUrl.",
    "description gửi sang PayOS giới hạn tối đa 25 ký tự (hoặc 9 ký tự với một số ngân hàng đặc thù) để đảm bảo hiển thị trọn vẹn nội dung chuyển khoản."
  ],
  "pitfalls": [
    "Dùng cùng một orderCode khi khách bấm thanh toán lại sau khi hủy hoặc hết hạn dẫn đến lỗi trùng mã từ PayOS.",
    "Không kiểm tra chữ ký webhook bằng Checksum Key mà tin tưởng thẳng payload JSON gửi lên endpoint.",
    "Truyền description quá dài hoặc có dấu tiếng Việt khiến API PayOS từ chối hoặc bị ngân hàng cắt mất thông tin."
  ],
  "checklist": [
    "Service tích hợp PayOS hỗ trợ createPaymentLink, getPaymentLinkInformation, cancelPaymentLink và verifyWebhook.",
    "Bảng ánh xạ orderCode (bigint) với order_id nội bộ có unique index.",
    "Giao diện Embedded Checkout hoặc Redirect hoạt động ổn định kèm đếm ngược hết hạn QR.",
    "Xác nhận đăng ký Webhook thành công trên PayOS Dashboard và test giao dịch thật 2.000 VND - 5.000 VND."
  ]
}""")


def build_template() -> Dict[str, str]:
    """Create starter JSON keyed by every required field."""
    return {item["field"]: "" for item in SKILL_SPEC["inputsRequired"]}


def validate_payload(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Validate input JSON against required fields."""
    missing: List[str] = []
    present: List[str] = []
    for item in SKILL_SPEC["inputsRequired"]:
        field = item["field"]
        val = payload.get(field)
        if val is None or (isinstance(val, str) and not val.strip()):
            missing.append(field)
        else:
            present.append(field)
    total = len(SKILL_SPEC["inputsRequired"])
    score = round((len(present) / total) * 100, 1) if total else 100.0
    return {
        "skill": SKILL_SPEC["slug"],
        "ready": len(missing) == 0,
        "readinessPercent": score,
        "presentFields": present,
        "missingFields": missing,
    }


def render_runbook(payload: Dict[str, Any]) -> str:
    """Render structured Markdown runbook from supplied inputs."""
    lines = [
        f"# Runbook: [{SKILL_SPEC['id']}] {SKILL_SPEC['title']}",
        f"- Category: {SKILL_SPEC['category']}",
        "",
        "## Provided Inputs",
    ]
    for item in SKILL_SPEC["inputsRequired"]:
        field = item["field"]
        lines.append(f"- **{field}**: {payload.get(field, '<missing>')}")
    lines.append("")
    lines.append("## Workflow Steps")
    for idx, step in enumerate(SKILL_SPEC["workflowSteps"], start=1):
        lines.append(f"{idx}. **{step['stepTitle']}**")
        for act in step["actions"]:
            lines.append(f"   - {act}")
    lines.append("")
    lines.append("## Checklist")
    for chk in SKILL_SPEC["checklist"]:
        lines.append(f"- [ ] {chk}")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=f"Runner for {SKILL_SPEC['slug']}")
    parser.add_argument("--info", action="store_true")
    parser.add_argument("--checklist", action="store_true")
    parser.add_argument("--template", metavar="FILE")
    parser.add_argument("--validate", metavar="FILE")
    parser.add_argument("--runbook", metavar="FILE")
    args = parser.parse_args()

    if args.template:
        out_path = Path(args.template)
        out_path.write_text(json.dumps(build_template(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"Wrote starter input template to {out_path}")
        return 0
    if args.validate:
        data = json.loads(Path(args.validate).read_text(encoding="utf-8"))
        report = validate_payload(data)
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 0 if report["ready"] else 2
    if args.runbook:
        data = json.loads(Path(args.runbook).read_text(encoding="utf-8"))
        print(render_runbook(data))
        return 0
    if args.checklist:
        for idx, chk in enumerate(SKILL_SPEC["checklist"], start=1):
            print(f"{idx}. [ ] {chk}")
        return 0

    print(json.dumps({
        "id": SKILL_SPEC["id"],
        "slug": SKILL_SPEC["slug"],
        "title": SKILL_SPEC["title"],
        "category": SKILL_SPEC["category"],
        "requiredInputCount": len(SKILL_SPEC["inputsRequired"]),
        "workflowStepCount": len(SKILL_SPEC["workflowSteps"]),
    }, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
