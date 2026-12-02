# PROGRESS：發生了什麼

## 現在在做什麼／下一步

- **現在**：骨架（M1）完成，等題目決定。
- **下一步**：
  1. 決定題目 → 第二份「README 變更文件」→ 整合、計畫、實作題目核心功能（F-10 起）。
  2. 拿到 Bedrock 模型 ID 與 region，在筆電 `.env` 設 `LLM_PROVIDER=bedrock` 實測一輪。
  3. 處理下方【待確認】。

## 紀錄（新到舊）

### 2026-12-03 Cloudflare Tunnel 上線確認

- ballast 那邊通知：`https://banking-agent.brianbrooks.dev` → 伺服器 `127.0.0.1:3300` 已上線，前面有 Cloudflare Access（白名單 email＋一次性驗證碼）；未登入會導到 Access 登入頁，已列進 ballast 的 `check_public_exposure.sh` 定期檢查。
- 檢查本專案：沒有任何 Host／Origin 檢查（沒有 TrustedHostMiddleware、CORS 設定；前端用相對路徑 `/api` 同源呼叫），**不需要加允許來源，也不用重建**。
- 在伺服器模擬 cloudflared 的 header（`Host: banking-agent.brianbrooks.dev`、`X-Forwarded-Proto: https`、`X-Forwarded-For`、`Cf-Connecting-Ip`、`Origin`）實測：`GET /` 200、`/api/health` 正常、建 session＋一輪對話完成。仍只綁 `127.0.0.1:3300`。

### 2026-12-03 依 repo-docs-workflow skill 檢查文件

- 拿 skill 的 README／PROGRESS／ARCHITECTURE／CLAUDE.md 規格逐項比對，補上缺口（只改文件與檢查程式的註解，沒改程式行為）：
  - README 第 4 節末的 ARCHITECTURE 更新規則：改成條列，補上「資料表／欄位／索引／migration／資料檔格式」與「每次整合完變更文件要從頭檢查 ARCHITECTURE」。
  - CLAUDE.md 規則 1：補變更文件檔名格式、整合後要檢查 ARCHITECTURE。
  - ARCHITECTURE：基準 commit 更新為 `ca2aad0`；加樹狀總覽；「資料與儲存」明寫沒有資料庫／索引／快取／備份，並加「誰讀、誰寫」表（發現 `financials.json` 目前沒有任何程式讀取、`loans.json` 只有 API 回傳但前端沒顯示）；部署寫明沒有 compose profile；測試一節寫明沒有 CI、沒有評測資料。
  - `scripts/check_architecture.py`：同步成 skill 版（只差三行註解，行為相同）。

### 2026-12-03 初始化：四份文件、骨架、伺服器部署

- 依 [docs/初始化指令_20261203_華南黑客松_huanan-agent.md](docs/初始化指令_20261203_華南黑客松_huanan-agent.md) 建立專案；專案名改為 `banking-agent-hackathon`（指令檔原文保留，未改內文）。
- 計畫：[docs/plan-skeleton.md](docs/plan-skeleton.md)。
- 文件：README、PROGRESS、ARCHITECTURE、CLAUDE.md、`scripts/check_architecture.py`（照指令原文）。
- 完成 F-01～F-07（P0），並完成 F-08（重置、示範客戶切換）、F-09（`docs/submission/` 三份空白範本）。
  - 後端：FastAPI、LLM 閘道（bedrock／anthropic／mock）、手動 Agent 迴圈、工具註冊表＋5 個工具（查餘額、查交易、支出統計、查約定收款人、轉帳〔需確認〕）、記憶體 BankStore。
  - 假資料：種子 20261203，個人 20、企業 10、帳戶 42、交易 5238 筆（2026-06-01～11-30）、貸款 9、財報 20。
  - 前端：左對話、右步驟面板、確認卡、示範客戶下拉、重置。
  - 用 headless Chrome（Playwright）實際點過：分析支出 → 轉帳確認卡 → 確認 → 餘額更新，畫面正常。過程中修掉一個白畫面 bug（useEffect 回傳了 `scrollIntoView()` 的回傳值）。
- 測試：`bash scripts/run_checks.sh` 全部通過（T-HN-001～006、008）。
- 筆電：`docker compose up --build` 可開 `http://localhost:3300`，mock 模式。
- GitHub：`https://github.com/brianlin142/banking-agent-hackathon`（公開）。
- 伺服器部署（commit `0d1cd76`）：`bash scripts/deploy_remote.sh` → clone 到 `~/banking-agent-hackathon`、build、啟動，健康檢查通過。部署前確認 3300 沒被佔用，**沿用 3300，不用改 Cloudflare 路由**。伺服器沒有 `.env` → mock 模式。
- T-HN-007（伺服器上 `bash scripts/check_server_isolation.sh`）**通過**：3000 → 307、3100 → 307、3200 → 200（與部署前相同）；ballast 6 個容器、radar 1 個容器照常執行；本專案只綁 `127.0.0.1:3300`。伺服器上打一輪 mock 對話正常。
- 對外網址 `https://banking-agent.brianbrooks.dev` 回 302 導向 Cloudflare Access 登入頁（路由與 Access 生效；登入後的畫面需人工確認）。
- 部署腳本小修：健康檢查等待時不再印出「連線被重設」的雜訊；修完再部署一次，確認腳本可重複執行。

## 整合時的判斷

| 日期 | 衝突或模糊之處 | 決定 | 原因 |
|---|---|---|---|
| 2026-12-03 | 指令裡的專案名 `huanan-agent`、網址 `huanan.brianbrooks.dev` | 全部改為 `banking-agent-hackathon`（repo、compose 專案、伺服器 `~/banking-agent-hackathon`）、`banking-agent.brianbrooks.dev`（Access policy `banking-agent-team`）；指令檔與檔名保留原文 | 使用者補充指示 |
| 2026-12-03 | 技術表寫「LLM 預設 bedrock」，但 `.env.example` 只能放欄位名稱、F-01 要乾淨筆電能直接跑 | `LLM_PROVIDER` 沒填時當作 `mock`；正式 demo 在 `.env` 填 `bedrock` | 沒有憑證時 bedrock 一定失敗；demo 穩定優先 |
| 2026-12-03 | F-03 只要求 3 個示範工具，但 F-06 確認卡需要一個「會動到錢」的工具才能 demo | 多做 `list_payees`、`transfer_funds`（需確認）共 5 個工具 | 讓確認卡與 T-HN-003 有實際對象 |
| 2026-12-03 | ARCHITECTURE 開頭要寫「對應的 commit」，但同一個 commit 無法寫進自己的 hash | 開頭寫「基準 commit」＝本次修改之前的 HEAD；第一個 commit 寫「無」。要查實際對應的 commit：`git log -1 -- ARCHITECTURE.md` | 技術上不可能自我引用 |
| 2026-12-03 | Anthropic 備用模型未指定 | 預設 `claude-opus-5-5`、effort `low`（回得快）、啟用 server-side fallback（拒答時自動換備援模型） | 目前最新的 Opus；demo 重視速度 |
| 2026-12-03 | 指令說 Bedrock 用 boto3 Converse；Anthropic SDK 另有 Bedrock 用的 client | 照指令用 boto3 `bedrock-runtime` Converse | Workshop 帳號一定有 bedrock-runtime；不綁定 Claude 以外的模型 |
| 2026-12-03 | 伺服器 `.env` 由人手動放 | compose 的 `env_file` 設 `required: false`，沒有 `.env` 也能啟動（mock） | 部署不必等 `.env`；之後放好 `.env` 再跑一次 `deploy.sh` 即可 |

## 待辦

### 【待確認】（需要決定）

1. **題目**：① 中小企業貸款申請 Agent ② 對話式個人銀行助理 ③ 行員內部助理，或自訂。
2. **組員 GitHub 帳號與 email**：給我帳號就能加成 collaborator。
3. **Bedrock 模型 ID 與 region**（AWS 信附的 PDF）：填進 `.env` 的 `BEDROCK_MODEL_ID`、`AWS_REGION`。
4. **伺服器版 LLM**：目前伺服器沒有 `.env` → mock。要用 anthropic 就在伺服器 `~/banking-agent-hackathon/.env` 放 `LLM_PROVIDER=anthropic` 與金鑰後跑 `bash scripts/deploy.sh`。
5. **repo 公開**：已照預設設為公開（T-HN-006 通過，資料全虛構）；若要改私人請告知。
6. `LLM_PROVIDER` 沒填 = mock、Anthropic 預設 `claude-opus-5-5`／effort `low`：見上表，可討論。

### 人工事項

- Kiro 2000 credits：**12/3 23:59 前兌換**。
- 12/4 早上前：筆電先 `docker compose build`，確保映像檔與套件都已下載（現場網路不穩也能跑）。

### 程式待辦

- 用真的 Bedrock／Anthropic 跑一輪（provider 程式已寫好但還沒用真憑證測過）。
- 題目相關功能（第二份變更文件）。
