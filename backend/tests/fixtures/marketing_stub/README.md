# 流程 D 後端引擎替身（D2 測試用，不是正式程式）

`marketing/` 是 D1（`backend/app/marketing/`）還沒合併時的替身：`backend/tests/test_marketing_flow.py`
在 `import app.marketing` 失敗時才把它掛成 `app.marketing`；D1 合併後測試直接用 D1 的正式程式，這裡不會被載入。

替身只實作 D2 會呼叫的介面（`backend/app/tools/marketing_workbench.py` 的「D1 轉接層」）：

- `store.get_store()` → `MarketingStore`：`as_of`、`policy`、`customers()`、`customer(id)`、`campaigns()`、
  `campaign(id)`、`create_campaign(data)`、`advisors()`、`set_opt_out(id, value)`、`reset()`
- `segment.build_segment(store, conditions)` → `{"conditions", "count", "customer_ids", "profile"}`；不合法丟 `ValueError`
- `screening.screen_audience(store, customer_ids, product_id, manual_adds=None)` →
  `{"start", "funnel", "final", "final_count", "excluded", "kyc_update", "by_advisor", "queued"}`
- `estimate.estimate_campaign(store, screen, channels, product_id, budget=None)` → 預估（數字＋算法）
- `opportunities.suggest_opportunities(store)` → 商機卡清單

資料是程式裡用固定種子產生的 200 位虛構客戶（W001～W010 沿用 `data/wealth/` 的 ID），不是 `data/marketing/`。
