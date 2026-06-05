# `/webhook/alert` 接口 API 文档

## 一、接口概述

接收告警消息并触发诊断流程的 Webhook 接口。支持 Agentic 多轮推理模式和简单单轮模式，告警采用异步处理机制。

## 二、请求规范

| 属性 | 值 |
|------|-----|
| **HTTP 方法** | `POST` |
| **URL 路径** | `/webhook/alert` |
| **Content-Type** | `application/json` |

## 三、认证方式（双重验证）

### 3.1 IP 白名单验证（前置）

| 配置来源 | 说明 |
|---------|------|
| `settings.yaml` | `webhook.allowed_ips` 数组 |
| 环境变量 | `ALLOWED_IPS`（逗号分隔） |

**支持格式：**
- 单个IP：`192.168.1.100`
- CIDR网段：`192.168.1.0/24`

> **注意**：未配置白名单时允许所有IP访问

### 3.2 API Token 认证

**方式一：请求头认证**
```http
Authorization: Bearer <your_api_token>
```

**方式二：URL 参数认证**
```
/webhook/alert?token=<your_api_token>
```

**Token 配置来源**：`settings.yaml` 的 `api_token` 或 `api.token` 字段

> **注意**：未配置 Token 时跳过认证

### 3.3 签名验证（可选）

当设置环境变量 `WEBHOOK_SIGNING_SECRET` 时启用：

```http
X-Signature: <signature>
```

## 四、请求体

```json
{
    "alert_name": "告警名称（可选）",
    "message": "告警消息内容",
    "host": "目标主机（可选）",
    "level": "告警级别（可选）",
    // ... 其他自定义字段
}
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| 任意 JSON | `object` | 是 | 告警数据对象，不能为空 |

## 五、成功响应

**HTTP 状态码**：`200 OK`

```json
{
    "status": "accepted",
    "task_id": "abc12345",
    "message": "Alert queued for diagnosis"
}
```

| 字段 | 类型 | 说明 |
|------|------|------|
| `status` | `string` | 固定值 `"accepted"` |
| `task_id` | `string` | 任务ID（8位UUID），用于后续查询日志 |
| `message` | `string` | 提示信息 |

## 六、错误响应

| HTTP 状态码 | 响应体 | 说明 |
|------------|--------|------|
| `403 Forbidden` | `{"error": "Forbidden", "message": "IP not in whitelist"}` | IP不在白名单 |
| `403 Forbidden` | `{"error": "Signature verification failed"}` | 签名验证失败 |
| `401 Unauthorized` | `{"error": "Unauthorized", "message": "Invalid or missing API token"}` | Token无效或缺失 |
| `400 Bad Request` | `{"error": "No data received"}` | 请求体为空 |

## 七、请求示例

### 示例1：基础认证（请求头方式）

```bash
curl -X POST http://localhost:5000/webhook/alert \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer my_secret_token" \
  -d '{
    "alert_name": "CPU 使用率过高",
    "message": "ECS实例 i-abc123 CPU使用率达到95%",
    "host": "i-abc123",
    "level": "critical"
  }'
```

### 示例2：URL 参数方式

```bash
curl -X POST "http://localhost:5000/webhook/alert?token=my_secret_token" \
  -H "Content-Type: application/json" \
  -d '{"message": "磁盘空间不足"}'
```

### 示例3：带签名验证

```bash
curl -X POST http://localhost:5000/webhook/alert \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer my_secret_token" \
  -H "X-Signature: sha256=abc123..." \
  -d '{"message": "内存使用率告警"}'
```

## 八、处理流程

```
请求进入 → IP白名单验证 → API Token验证 → 签名验证（可选）
          ↓
      JSON解析 → 生成task_id → 异步处理告警
          ↓
      立即返回200响应
```

## 九、注意事项

1. **异步处理**：接口立即返回，告警在后台异步处理，可通过 `/logs/{task_id}` 查询处理结果
2. **缓存机制**：相同类型的告警会被缓存（TTL=300秒），避免重复诊断
3. **模式切换**：根据配置自动选择 Agentic 多轮推理模式或简单单轮模式
