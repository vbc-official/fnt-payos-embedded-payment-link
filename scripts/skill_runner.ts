import fs from "node:fs";
import path from "node:path";

export interface SkillInputSpec {
  field: string;
  detail: string;
}

export interface WorkflowStepSpec {
  stepTitle: string;
  actions: string[];
}

export interface SkillSpecification {
  id: string;
  slug: string;
  title: string;
  description: string;
  category: string;
  language: string;
  inputsRequired: SkillInputSpec[];
  workflowSteps: WorkflowStepSpec[];
  rules: string[];
  pitfalls: string[];
  checklist: string[];
}

export interface ValidationSummary {
  slug: string;
  ready: boolean;
  readinessPercent: number;
  presentFields: string[];
  missingFields: string[];
}

export const SKILL_SPEC: SkillSpecification = {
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
};

export function createInputTemplate(): Record<string, string> {
  const template: Record<string, string> = {};
  for (const item of SKILL_SPEC.inputsRequired) {
    template[item.field] = "";
  }
  return template;
}

export function validateSkillInput(payload: Record<string, unknown>): ValidationSummary {
  const presentFields: string[] = [];
  const missingFields: string[] = [];
  for (const item of SKILL_SPEC.inputsRequired) {
    const raw = payload[item.field];
    const hasValue = raw !== undefined && raw !== null && String(raw).trim().length > 0;
    if (hasValue) presentFields.push(item.field);
    else missingFields.push(item.field);
  }
  const total = SKILL_SPEC.inputsRequired.length;
  const readinessPercent = total > 0 ? Math.round((presentFields.length / total) * 1000) / 10 : 100;
  return { slug: SKILL_SPEC.slug, ready: missingFields.length === 0, readinessPercent, presentFields, missingFields };
}

function runCli(): void {
  const args = process.argv.slice(2);
  if (args.includes("--checklist")) {
    console.log(SKILL_SPEC.checklist.map((item, idx) => `${idx + 1}. [ ] ${item}`).join("\n"));
    return;
  }
  const tplIdx = args.indexOf("--template");
  if (tplIdx !== -1 && args[tplIdx + 1]) {
    const outPath = path.resolve(args[tplIdx + 1]);
    fs.writeFileSync(outPath, JSON.stringify(createInputTemplate(), null, 2) + "\n", "utf8");
    console.log("Wrote template:", outPath);
    return;
  }
  const valIdx = args.indexOf("--validate");
  if (valIdx !== -1 && args[valIdx + 1]) {
    const parsed = JSON.parse(fs.readFileSync(path.resolve(args[valIdx + 1]), "utf8")) as Record<string, unknown>;
    const result = validateSkillInput(parsed);
    console.log(JSON.stringify(result, null, 2));
    if (!result.ready) process.exitCode = 2;
    return;
  }
  console.log(JSON.stringify({
    id: SKILL_SPEC.id,
    slug: SKILL_SPEC.slug,
    title: SKILL_SPEC.title,
    category: SKILL_SPEC.category,
    inputs: SKILL_SPEC.inputsRequired.map((x) => x.field),
  }, null, 2));
}

if (process.argv[1] && process.argv[1].endsWith("skill_runner.ts")) {
  runCli();
}
