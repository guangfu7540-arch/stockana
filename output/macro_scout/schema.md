# 景气侦查（Macro Equity Scout）规范与快照 Schema

> 本规范为迁移自 Cursor「景气侦查」任务后的自包含版本，存放于 `/Users/lzd2538/Projects/stockana/output/macro_scout/`。

## 1. 四层漏斗分析框架（美股 / 港股 / A 股全覆盖）
1. **宏观与流动性制度（Regime）**：利率/汇率/通胀/政策周期、风险偏好与风格切换（成长 vs 价值、红利 vs 景气）。
2. **景气行业筛选**：聚焦盈利预期上修、资本开支/订单加速或供给出清的 3–5 个超配板块，给出可证伪指标。
3. **核心标的追踪**：每个超配板块精选 1–2 只代表个股（美股、港股、A 股均覆盖），核对最新现价、估值位置与催化兑现进度。
4. **动作与复查节点**：明确上期标的的 **维持 / 升级 / 降级 / 移出** 结论，不得无故默默替换，并给出下一次复查点（默认下周五）与主要证伪条件。

## 2. 快照 JSON Schema（`output/macro_scout/snapshots/YYYY-MM-DD.json`）
```json
{
  "issue": 1,
  "date": "YYYY-MM-DD",
  "regime": "一句话概括当前宏观与市场制度",
  "review_from_previous": [
    {
      "id": "stable-id-e.g.-us-nvda",
      "name": "标的中文/英文名",
      "market": "US|HK|A",
      "code": "NVDA",
      "prev_price": 0,
      "curr_price": 0,
      "action": "维持|升级|降级|移出|新增",
      "reason": "事件兑现与逻辑核验说明"
    }
  ],
  "overweight_sectors": [
    {
      "sector": "板块名",
      "markets": ["US", "HK", "A"],
      "thesis": "景气核心逻辑",
      "falsification": "逻辑证伪条件"
    }
  ],
  "core_picks": [
    {
      "id": "stable-id-e.g.-us-nvda",
      "code": "NVDA",
      "name": "英伟达",
      "market": "US|HK|A",
      "sector": "所属板块",
      "price": 0,
      "currency": "USD|HKD|CNY",
      "price_source": "行情来源与日期",
      "thesis": "核心逻辑",
      "next_catalyst": "下一个验证催化与时间点"
    }
  ],
  "next_review_date": "YYYY-MM-DD"
}
```

## 3. 索引文件（`output/macro_scout/snapshots/index.json`）
记录每期 `issue`、`date`、`snapshot_path`、`pdf_path`，供下周五例行复查自动读取上一期快照。
