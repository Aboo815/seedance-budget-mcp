# Seedance 预算 MCP

[English](README.md)

让 Claude、Cursor 或其他 MCP 客户端帮你算 Seedance 视频要花多少钱，再按预算生成。

| 工具 | 作用 | 是否收费 |
| --- | --- | --- |
| `estimate_cost` | 算 Seedance 2.0、2.5、2.6 的价格 | 否，不需要密钥 |
| `plan_shots` | 算先用 480p 试镜到底省不省钱 | 否，不需要密钥 |
| `start_video` | 生成一条视频，不会超过你同意的金额 | 是 |
| `check_video` | 查看生成进度 | 否 |
| `download_video` | 保存生成好的视频 | 否 |
| `spending_report` | 查看花了多少、还剩多少 | 否 |

可以这样问：“我要 8 个 5 秒的镜头，每个大概抽 5 次，用 Seedance 2.5 要多少钱？要不要先用 480p 试？”

## 安装

需要 Python 3.9 或更高版本，不用装其他依赖。

**Claude 桌面版：** 到 [Releases](https://github.com/Aboo815/seedance-budget-mcp/releases) 下载 `seedance-budget-mcp.mcpb`，双击打开。

**其他客户端：** 下载本仓库，然后加入这段配置：

```json
{
  "mcpServers": {
    "seedance-budget": {
      "command": "python3",
      "args": ["/你的路径/seedance-budget-mcp/server/main.py"],
      "env": { "PXROUTER_API_KEY": "你的密钥", "SEEDANCE_BUDGET_USD": "3" }
    }
  }
}
```

只想算价格的话，可以不填密钥。

## 预算怎么控制

- 单条价格超过你同意的金额，或总花费会超出预算，就不会提交。总预算在客户端设置里改，AI 自己改不了。
- 提交失败不会自动重试，因为任务可能已经创建并计费。
- 金额按 `server/seedance.py` 里的价格表估算，核对于 2026 年 12 月 22 日，实际以账户的使用日志为准。

## 使用前请了解

- 视频通过 [PxRouter](https://pricing.pxrouter.com/zh/?utm_source=github&utm_medium=readme&utm_campaign=seedance_mcp) 低价线路生成，属于第三方渠道，不是官方直连。建议先小额测试，最低充值 $3。
- 这些模型目前只能通过 API 使用，PxRouter 的网页视频控制台还不支持。
- 0.1.0 版通过了模拟接口测试，还没有用本工具做过付费生成。
- 本项目由与 PxRouter 合作的人制作。

更多免费工具：[pricing.pxrouter.com/zh/tools](https://pricing.pxrouter.com/zh/tools/)

MIT 许可证。
