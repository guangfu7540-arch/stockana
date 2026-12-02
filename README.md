# stockana

一个空仓库的起始说明，用来让仓库有默认分支，方便定时任务检出并执行。

## 状态

- 仓库已初始化
- 后续代码可以继续往这里提交

## 科技日报

每天北京时间 8:30，GitHub Actions 从公开来源里选出过去 36 小时热度最高的 3 条科技、硬件和人工智能信息，写成中文分析，生成 PDF，发到钉钉。任务跑在 GitHub 的托管 runner 上，不依赖本机。合并到 `main` 之后才会按天触发；Actions 页面也可以手动 Run workflow。

来源是 Hacker News、Hugging Face 每日论文、OpenAI、Anthropic、DeepMind、NVIDIA、Simon Willison 和量子位。X、机器之心和 Reddit 没有稳定的匿名接口，相关消息要等它们出现在 Hacker News 或原厂页面上才会进来。热度按 Hacker News 分数、论文票数，以及原厂发布的固定权重排序。当天不足 3 条时，用 72 小时内的条目补位。

钉钉自定义机器人的 Webhook 不能发文件。PDF 走企业内部应用机器人：

1. 在钉钉开放平台创建一个企业内部应用，打开机器人能力，申请企业内机器人发消息的权限，并发布。
2. 记下 AppKey、AppSecret 和机器人的 robotCode。
3. 在管理后台的通讯录里找到接收人的 userId。要发到群，把机器人加进群，再把群的 openConversationId 填上。
4. 在仓库的 Settings → Secrets and variables → Actions 里添加：

| Secret | 作用 |
|---|---|
| `LLM_API_KEY` | 写分析用的密钥。默认请求 DeepSeek |
| `LLM_BASE_URL` | 可选。默认 `https://api.deepseek.com/v1`。用 Groq 时改为 `https://api.groq.com/openai/v1` |
| `LLM_MODEL` | 可选。默认 `deepseek-flash`。用 Groq 时改为 `openai/gpt-oss-120b` |
| `DINGTALK_APP_KEY` | 应用 AppKey |
| `DINGTALK_APP_SECRET` | 应用 AppSecret |
| `DINGTALK_ROBOT_CODE` | 机器人 robotCode |
| `DINGTALK_USER_IDS` | 接收人 userId，多个人用逗号隔开 |
| `DINGTALK_OPEN_CONVERSATION_ID` | 可选。填写后发到该群 |

`LLM_API_KEY` 和钉钉这几项缺一不可，否则这次运行会失败，不会发一份只有摘录的 PDF。生成的文件同时留在该次 Actions 的 artifact 里，保留 14 天。
