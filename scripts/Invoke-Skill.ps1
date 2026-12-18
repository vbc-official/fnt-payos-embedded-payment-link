<#
.SYNOPSIS
PowerShell runner for standalone skill repository fnt-payos-embedded-payment-link.
#>
[CmdletBinding()]
param(
    [ValidateSet('Info', 'Checklist', 'Template', 'Validate', 'InstallLocal', 'Playbook')]
    [string]$Mode = 'Info',
    [string]$Path = '',
    [string]$TargetDir = '.agents/skills/fnt-payos-embedded-payment-link'
)

$ErrorActionPreference = 'Stop'
$SkillId = '405'
$SkillSlug = 'fnt-payos-embedded-payment-link'
$RepoUrl = 'https://github.com/vbc-official/fnt-payos-embedded-payment-link.git'

$RequiredInputs = @(
    @{ Field = 'Bộ khóa API PayOS'; Detail = 'Client ID, API Key và Checksum Key lấy từ kênh thanh toán trên dashboard PayOS.' },
    @{ Field = 'Mã đơn hàng số nguyên (orderCode)'; Detail = 'Số nguyên dương duy nhất (tối đa 9007199254740991 theo chuẩn JavaScript safe integer) cho mỗi yêu cầu thanh toán.' },
    @{ Field = 'Thông tin thanh toán'; Detail = 'amount (số nguyên VND), description (tối đa 25 ký tự không dấu), returnUrl, cancelUrl và expiredAt (Unix timestamp).' },
    @{ Field = 'Webhook URL công khai'; Detail = 'Endpoint HTTPS đã đăng ký và xác thực thành công trên giao diện quản trị PayOS.' }
)
$Checklist = @(
    'Service tích hợp PayOS hỗ trợ createPaymentLink, getPaymentLinkInformation, cancelPaymentLink và verifyWebhook.',
    'Bảng ánh xạ orderCode (bigint) với order_id nội bộ có unique index.',
    'Giao diện Embedded Checkout hoặc Redirect hoạt động ổn định kèm đếm ngược hết hạn QR.',
    'Xác nhận đăng ký Webhook thành công trên PayOS Dashboard và test giao dịch thật 2.000 VND - 5.000 VND.'
)

$WorkflowSteps = @(
    @{ Step = 'Khởi tạo PayOS Client và chuẩn bị dữ liệu đơn hàng'; Actions = @('Cấu hình biến môi trường PAYOS_CLIENT_ID, PAYOS_API_KEY, PAYOS_CHECKSUM_KEY an toàn ở phía backend.', 'Ánh xạ mã đơn hàng nội bộ (có thể là UUID hoặc chuỗi) sang orderCode dạng số nguyên dương duy nhất và lưu ánh xạ 1-1 trong DB.') },
    @{ Step = 'Tạo link thanh toán hoặc QR nhúng (Embedded Checkout)'; Actions = @('Gọi createPaymentLink với orderCode, amount, description (<= 25 ký tự), items, cancelUrl, returnUrl và expiredAt.', 'Sử dụng checkoutUrl trả về để redirect hoặc dùng qrCode / bin / accountNumber / accountName để render giao diện thanh toán nhúng ngay trên trang của mình.') },
    @{ Step = 'Đăng ký và kiểm tra Endpoint xác thực Webhook'; Actions = @('Xây dựng route POST /webhooks/payos có khả năng phản hồi HTTP 200 OK cho request ping kiểm tra ban đầu từ PayOS.', 'Sử dụng hàm verifyPaymentWebhookData(webhookBody) của SDK hoặc tự sắp xếp alphabet các trường trong webhookBody.data để kiểm tra chữ ký HMAC-SHA256 với Checksum Key.') },
    @{ Step = 'Đối soát số tiền, trạng thái và gạch nợ an toàn'; Actions = @('Kiểm tra webhookBody.code === ''00'' và webhookBody.success === true, sau đó đối chiếu data.orderCode và data.amount với đơn hàng trong DB.', 'Áp dụng khóa transaction (hoặc điều kiện WHERE status = ''PENDING'') để đảm bảo đơn hàng chỉ được kích hoạt một lần duy nhất.') },
    @{ Step = 'Xử lý hủy link thanh toán và đồng bộ trạng thái chủ động'; Actions = @('Khi khách hàng đổi phương thức thanh toán hoặc hủy đơn, gọi API cancelPaymentLink(orderCode) để vô hiệu hóa mã QR cũ.', 'Tại trang returnUrl hoặc khi người dùng bấm ''Tôi đã chuyển khoản'', gọi getPaymentLinkInformation(orderCode) để kiểm tra lại trạng thái mới nhất.') }
)
$Rules = @(
    'orderCode của PayOS bắt buộc là số nguyên dương (integer) và không được trùng lặp giữa các lần tạo link thanh toán.',
    'Chuỗi ký tạo payment-request: ''amount='' + amount + ''&cancelUrl='' + cancelUrl + ''&description='' + description + ''&orderCode='' + orderCode + ''&returnUrl='' + returnUrl.',
    'description gửi sang PayOS giới hạn tối đa 25 ký tự (hoặc 9 ký tự với một số ngân hàng đặc thù) để đảm bảo hiển thị trọn vẹn nội dung chuyển khoản.'
)

switch ($Mode) {
    'Info' {
        [PSCustomObject]@{
            Id = $SkillId
            Slug = $SkillSlug
            Title = 'Tích hợp PayOS tạo link thanh toán QR và đối soát webhook tức thì'
            Category = 'Tích hợp Web/App & Fintech Việt Nam'
            RequiredInputs = $RequiredInputs.Count
            ChecklistItems = $Checklist.Count
            CloneCommand = "git clone $RepoUrl $TargetDir"
        } | Format-List
    }
    'Checklist' {
        for ($i = 0; $i -lt $Checklist.Count; $i++) {
            Write-Output ("{0}. [ ] {1}" -f ($i + 1), $Checklist[$i])
        }
    }
    'Playbook' {
        Write-Output "Playbook for $SkillSlug ($SkillId)"
        for ($i = 0; $i -lt $WorkflowSteps.Count; $i++) {
            Write-Output ("{0}. {1}" -f ($i + 1), $WorkflowSteps[$i].Step)
            foreach ($act in $WorkflowSteps[$i].Actions) { Write-Output "   - $act" }
        }
        Write-Output "Rules:"
        foreach ($r in $Rules) { Write-Output "  * $r" }
    }
    'Template' {
        $outPath = if ($Path) { $Path } else { "$SkillSlug-input.json" }
        $tpl = [ordered]@{}
        foreach ($item in $RequiredInputs) { $tpl[$item.Field] = '' }
        $tpl | ConvertTo-Json -Depth 4 | Set-Content -Path $outPath -Encoding UTF8
        Write-Output "Created template at $outPath"
    }
    'Validate' {
        if (-not $Path -or -not (Test-Path $Path)) { throw "Provide an existing JSON file via -Path." }
        $payload = Get-Content -Path $Path -Raw -Encoding UTF8 | ConvertFrom-Json
        $missing = @()
        $present = @()
        foreach ($item in $RequiredInputs) {
            $f = $item.Field
            $val = $payload.$f
            if ($null -eq $val -or [string]::IsNullOrWhiteSpace([string]$val)) { $missing += $f } else { $present += $f }
        }
        [PSCustomObject]@{ Skill = $SkillSlug; Ready = ($missing.Count -eq 0); Present = $present; Missing = $missing } | ConvertTo-Json -Depth 4
        if ($missing.Count -gt 0) { exit 2 }
    }
    'InstallLocal' {
        git clone $RepoUrl $TargetDir
    }
}
