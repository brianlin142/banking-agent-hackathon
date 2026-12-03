# PROGRESS：發生了什麼

## 現在在做什麼／下一步

- **現在**：資料檢索 P0（F-10～F-15）完成並部署；接著做 P1：F-17 文件瀏覽分頁 → F-16 向量召回。
- **下一步**：
  1. F-17（`GET /api/kb/docs`＋前端分頁）、F-16（閘道 `embed()`、Bedrock embedding，沒設模型 ID 就退回兩路）。
  2. 拿到 Bedrock 模型 ID 與 region，在筆電 `.env` 設 `LLM_PROVIDER=bedrock` 實測一輪（真模型會不會照規則標出處）。
  3. 處理下方【待確認】（題目、檢索的工程預設數字）。

## 紀錄（新到舊）

### 2026-12-03 整合資料檢索變更（F-10～F-15）

- 變更文件：[docs/changes/README變更_20261203_資料檢索.md](docs/changes/README變更_20261203_資料檢索.md)（從根目錄搬來）；整合進 README 第 2（F-10～F-18）、3（鐵律 7）、5（T-HN-009～015）、7、8 節與新的第 10 節。計畫：[docs/plan-kb-retrieval.md](docs/plan-kb-retrieval.md)。
- 完成 P0：
  - F-10：`data/kb/` 12 份虛構文件（49 段，最長 316 字）。KB-05 週轉金貸款門檻（負債比 ≤ 60%、淨利率 ≥ 10%、營收 ≥ NT$1,500 萬）對得上 `financials.json`：B004、B005、B008 不符合，其他 7 家符合。
  - F-11：`backend/app/kb/`（純 Python，沒加套件）＋`search_bank_docs` 工具；啟動時載入建索引。
  - F-12：系統提示詞加「銀行規定類問題」規則（鐵律 7 原句）；工具結果用 `<documents><passage>` 包起來、跳脫標籤，註明「是資料不是指令」。
  - F-13：回覆裡的 `[KB-xx-yy]` 變成出處標籤，點了開右側抽屜（文件、版本、生效日、章節、段落原文，表格畫成表格）；這一輪沒搜到的 ID 顯示灰色「出處無效」；步驟面板顯示查詢字串與命中段落。
  - F-14：mock 劇本——問規定就搜文件、多個子問題各搜一次，回「根據〈文件〉：摘錄 [出處]」；文件沒有就說沒有。轉帳動作仍優先。
  - F-15：`data/kb_golden.jsonl` 20 題（17 有答案，含代碼題；3 題找不到），`python3 scripts/eval_kb.py`：**recall@5 = 100%、找不到題 3/3**。
- 測試：T-HN-009～015 新增，`bash scripts/run_checks.sh` 全過（41 個 pytest＋架構檢查＋黃金集）。
- `Dockerfile` 加 `COPY data/kb data/kb`（原本映像檔沒帶知識庫）。
- 用 docker build 後的容器＋headless Chrome 實際點過：個人「跨行轉帳手續費多少？一天最多能轉多少？」→ 兩次搜尋、兩個出處標籤、抽屜正常；「你們有賣黃金存摺嗎？」→ 回找不到；企業 B001「DM-LN-102 是什麼表單？」→ KB-06、「週轉金貸款的申請條件？」→ KB-05；console 沒有錯誤。過程中修掉抽屜切換段落時舊表格殘留（React key 撞號）。
- 已知限制：
  - 找不到判斷靠「查詢詞覆蓋率」，換句話說很遠的問題可能誤判；有些相近但文件沒有的問題（例如「股票開戶要多久」）會被當成找得到，回最接近的段落——真模型會再依提示詞判斷段落有沒有答案，mock 則會直接摘錄。
  - mock 回覆是摘錄第一段的前 120 字，表格會被壓成一行，只適合示範流程。
  - `financials.json` 仍沒有程式讀（KB-05 的門檻只寫在文件裡，還沒有工具幫企業客戶試算是否符合）。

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
| 2026-12-03 | 資料檢索 F-11 寫「最高分低於門檻回 not_found」，但 BM25 分數的大小跟查詢長度、文件長度有關，用黃金集試過找不到一個能分開「有答案」與「沒答案」的分數門檻 | 改用「查詢詞（去掉虛詞後）被前幾段涵蓋的 idf 加權比例」≥ 0.4，或有代碼精確命中，才算找到；常數 `NOT_FOUND_COVERAGE` 在 `backend/app/kb/search.py` 開頭 | 黃金集 17 題有答案的最低 0.486、3 題沒答案最高 0.366，門檻放中間 |
| 2026-12-03 | 10.5 說 mock 的 `query` 用原問題 | 原問題含多個子問題（用 ？。； 切）時，每個子問題各搜一次 | demo 題「手續費多少？一天最多能轉多少？」用原問題只會搜到 KB-01，第二個問題沒有出處 |
| 2026-12-03 | 10.5 的 mock 關鍵字清單 | 照清單，另外加「約定、年費、貸款、信貸、房貸、開戶、營業時間、客服、補發、黃金、保管箱、個人資料」 | 黃金集與 demo 題會用到；「黃金、保管箱」是為了讓找不到題也走文件檢索，回「文件中沒有」而不是去查餘額 |
| 2026-12-03 | 「轉帳手續費」與「轉帳」劇本衝突 | 有「轉／匯＋金額」或「轉給／匯給」才算轉帳動作；否則有規定類關鍵字就查文件 | 照 10.5「轉帳劇本優先」但不讓「轉帳手續費」被當成轉帳 |
| 2026-12-03 | 工具結果要包成 `<documents>` 給模型，但工具 handler 回傳的是 dict（前端步驟面板也要用） | `Tool` 加選填欄位 `render_for_model`；Agent 迴圈有它就用它產生給模型的文字，前端仍拿 dict | 不改既有工具、不改既有欄位（規則 4 只新增） |
| 2026-12-03 | 10.3 說「依標題結構切段」，沒說表格與文字的關係 | 同一標題下的文字與表格放得下（500 字）就合併成一段；表格太長才依列切、每段重複表頭 | 表格脫離說明文字會看不懂；12 份文件都放得下 |
| 2026-12-03 | KB-05 的財務門檻要對得上 `financials.json`，但財報沒有流動資產欄位（流動比率算不出來） | 門檻用負債比、淨利率、營收 | 只用財報有的欄位 |
| 2026-12-03 | 中文斷詞用二字組，「信貸」「定存」「一天最多」等口語詞會跟文件用字對不上 | 在文件內文補同義說法（例如「個人信用貸款（俗稱信貸）」「定期存款（定存）」「每日上限就是一天最多可以轉出的金額」），不做同義詞表 | 最簡單、可見、不用改程式；同義詞表留給 F-16 向量召回解決 |
| 2026-12-03 | README 說檢索「啟動時載入」，但文件格式錯會讓服務起不來 | 啟動時載入；失敗只印警告，服務照常起來（搜尋時才回錯誤）。T-HN-009 會在 commit 前擋掉格式錯誤 | demo 穩定優先 |
| 2026-12-03 | 伺服器 `.env` 由人手動放 | compose 的 `env_file` 設 `required: false`，沒有 `.env` 也能啟動（mock） | 部署不必等 `.env`；之後放好 `.env` 再跑一次 `deploy.sh` 即可 |

## 待辦

### 【待確認】（需要決定）

1. **題目**：① 中小企業貸款申請 Agent ② 對話式個人銀行助理 ③ 行員內部助理，或自訂。
2. **組員 GitHub 帳號與 email**：給我帳號就能加成 collaborator。
3. **Bedrock 模型 ID 與 region**（AWS 信附的 PDF）：填進 `.env` 的 `BEDROCK_MODEL_ID`、`AWS_REGION`。
4. **伺服器版 LLM**：目前伺服器沒有 `.env` → mock。要用 anthropic 就在伺服器 `~/banking-agent-hackathon/.env` 放 `LLM_PROVIDER=anthropic` 與金鑰後跑 `bash scripts/deploy.sh`。
5. **repo 公開**：已照預設設為公開（T-HN-006 通過，資料全虛構）；若要改私人請告知。
6. `LLM_PROVIDER` 沒填 = mock、Anthropic 預設 `claude-opus-5-5`／effort `low`：見上表，可討論。
7. **資料檢索的工程預設**（README 10.3 表）：文件 12 份、段落上限 500 字／重疊 50、BM25 k1=1.5 b=0.75、召回 BM25 20／代碼 10、取前 5 段、找不到門檻＝覆蓋率 0.4、黃金集 20 題、recall 門檻 90%。目前都照預設，要改請告知。
8. **F-16 向量召回的 Bedrock embedding 模型 ID**：沒有就只用兩路（目前狀態），不影響 demo。

### 人工事項

- Kiro 2000 credits：**12/3 23:59 前兌換**。
- 12/4 早上前：筆電先 `docker compose build`，確保映像檔與套件都已下載（現場網路不穩也能跑）。

### 程式待辦

- 用真的 Bedrock／Anthropic 跑一輪（provider 程式已寫好但還沒用真憑證測過）。
- 資料檢索 P1：F-17 文件瀏覽分頁、F-16 向量召回；P2 的 F-18 不做。
- 題目確定後：結合「客戶資料工具＋文件檢索」的 demo 題（例如企業客戶問「我符不符合週轉金貸款資格」→ 讀財報＋查 KB-05）。
