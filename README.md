# banking-agent-hackathon：AI 銀行代理（華南銀行黑客松）

## 0. 這是什麼

參加華南銀行黑客松商業競賽「AI Banking Agents｜AI 智慧銀行代理」賽道的作品：一個會**幫使用者把銀行事務辦完**的 AI Agent——自己決定下一步、呼叫工具查資料、算數字、填表單（動到錢的動作先請使用者確認），不是只會聊天的客服。具體題目【待確認】（見第 8 節）。

### 現況快照（2026-12-03）

- **骨架完成（M1）**：F-01～F-07 完成，F-08 也已順手做完；F-09 有空白範本。
- 筆電：`cp .env.example .env && docker compose up` → `http://localhost:3300`，預設 `mock` 模式完全離線可跑。
- 伺服器：ballast-server `127.0.0.1:3300`，對外網址 `https://banking-agent.brianbrooks.dev`（Cloudflare Tunnel＋Access policy `banking-agent-team`）。
- 目前的示範工具：查餘額、查近期交易、計算支出統計、查約定收款人、轉帳（需確認）。題目相關功能等第二份變更文件。
- 進度細節看 [PROGRESS.md](PROGRESS.md)；程式結構看 [ARCHITECTURE.md](ARCHITECTURE.md)。

### Quickstart（給組員）

需要：Docker Desktop。

```bash
git clone https://github.com/brianlin142/banking-agent-hackathon.git
cd banking-agent-hackathon
cp .env.example .env          # 不填任何值 = mock 模式，離線可跑
docker compose up --build     # 第一次 build 約 1～3 分鐘
# 開 http://localhost:3300
```

要接真的模型：在 `.env` 填 `LLM_PROVIDER=bedrock` 與 AWS 憑證、`BEDROCK_MODEL_ID`、`AWS_REGION`（或 `LLM_PROVIDER=anthropic` 與 `ANTHROPIC_API_KEY`），然後 `docker compose up -d`。欄位說明在 [ARCHITECTURE.md 第 5 節](ARCHITECTURE.md#5-設定與外部服務)。

不用 Docker 的開發方式（改程式時比較快）：

```bash
# 後端（Python 3.12）
cd backend && uv venv --python 3.12 .venv && uv pip install --python .venv/bin/python -r requirements-dev.txt
.venv/bin/uvicorn app.main:app --port 3300 --reload
# 前端（另一個終端機，開 http://localhost:5173，/api 會轉到 3300）
cd frontend && npm install && npm run dev
# 檢查（commit 前）
bash scripts/run_checks.sh
```

## 1. 背景

### 使用者與使用情境

- **個人客戶**：想用一句話辦完銀行事務——「我還有多少錢」「幫我看最近三個月花在哪」「轉 5000 給媽媽」——Agent 自己查資料、計算、準備好轉帳，由使用者按確認。
- **中小企業客戶**：老闆或會計想快速掌握現金流、查交易、付款給供應商；之後可延伸到貸款申請等流程（看題目）。
- 實際題目決定後，這一節會由第二份變更文件補上。

### 比賽資訊

| 項目 | 內容 |
|---|---|
| 賽道 | 1. AI Banking Agents｜AI 智慧銀行代理：探索 AI Agents 如何協助個人與企業使用銀行服務。範例方向：智慧金融助理、銀行業務流程自動化、個人化金融建議、智慧客戶服務 |
| 題目 | 【待確認】三選一或自訂（見第 8 節） |
| 資料 | 華南**不提供** API 或內部資料，只能用公開資料集或自己生成的假資料（本專案用固定種子產生的假資料） |
| 團隊 | 3 人（林峻丞＋2 位組員，GitHub 帳號與 email【待確認】） |
| AWS | 主辦提供暫時的 AWS Workshop Studio 帳號，12/1（二）21:00 到 **12/4（五）21:00**，到期全部清空。主要用途是 Bedrock。不一定要用 AWS，評分不加減分；AWS 裡的服務不能開放給外部公開存取。臨時憑證可能幾小時就過期 |
| Kiro | AWS 的 AI 寫程式工具，2000 credits，**12/3（四）23:59 前要兌換**（人工處理） |
| 交件 | **12/4（五）17:30 前**：① 3 分鐘以內 Demo 影片（Loom 或 YouTube，「知道連結者可檢視」）② GitHub repo 網址 ③ 一頁橫式簡報 PDF（現場 1 分鐘 pitch） |
| 現場 | 12/4 13:30–17:00 現場開發；17:30–19:30 Live Demo 與評審，三人都要在場 |
| 評分重點 | 產品構想、技術實作、創新價值（官方沒公布配分） |
| Demo 形式 | **現場用筆電跑**（最穩）；伺服器線上版 `https://banking-agent.brianbrooks.dev` 當備援，也讓組員隨時看進度 |

### 時程（倒數）

- 12/3 晚：骨架能在筆電跑、部署到伺服器
- 12/3：決定題目 → 第二份變更文件 → 做核心功能
- 12/4 早上前：核心功能完成；Docker 映像檔、套件先下載好
- 12/4 16:30：開始錄影片、做 PDF；17:30 前交件

## 2. 功能清單

> 骨架階段的功能與題目無關。題目相關功能由第二份變更文件補上（編號接續 F-10 起）。

| # | 功能 | 優先 | 做好的定義 |
|---|---|---|---|
| F-01 | 一個指令跑起來 | P0 | 在乾淨的筆電上 `cp .env.example .env && docker compose up` 就能開 `http://localhost:3300` 看到畫面；README 有給組員的 Quickstart |
| F-02 | LLM 閘道 | P0 | 所有模型呼叫都經過同一個模組；用環境變數 `LLM_PROVIDER` 切換 `bedrock`／`anthropic`／`mock`；`mock` 不需要網路和金鑰，會回固定劇本（包含工具呼叫），讓整個流程能離線 demo |
| F-03 | Agent 迴圈與工具 | P0 | Agent 能依對話決定呼叫哪個工具、拿到結果再回覆；先做 3 個示範工具：查帳戶餘額、查近期交易、計算（例如月平均支出）。工具用註冊表管理，之後加新工具只要新增一個檔案 |
| F-04 | 假資料 | P0 | 用固定亂數種子產生的假銀行資料：個人客戶與中小企業客戶、帳戶、交易、貸款、簡易財報（數量**工程預設**：個人 20 位、企業 10 家、每戶 6 個月交易）。重跑結果一樣；資料檔放在 repo 內，看得懂、能手改 |
| F-05 | 對話介面＋Agent 步驟面板 | P0 | 左邊對話、右邊即時顯示 Agent 每一步（想做什麼、呼叫哪個工具、參數、結果摘要）。這是 demo 影片的重點畫面，要讓評審一眼看出「它在辦事」 |
| F-06 | 動作確認卡 | P0 | 會動到錢或送出申請的工具（例如轉帳、送件），一律先在畫面跳出確認卡，使用者按「確認」才執行；按「取消」Agent 要能接著處理 |
| F-07 | 伺服器部署 | P0 | 部署到團隊伺服器 ballast-server，伺服器本機 `curl http://127.0.0.1:3300` 有回應；有一支部署腳本可以重複執行（拉最新程式、重建、重啟）。規則見第 4 節 |
| F-08 | Demo 輔助 | P1 | 一鍵重置假資料與對話；畫面上能選「示範客戶」快速切換身分 |
| F-09 | 交件準備資料夾 | P1 | `docs/submission/` 放 demo 腳本草稿、pitch 一頁大綱、影片分鏡的空白範本 |

P0 一定要有、P1 有時間再做、P2 先不做。

## 3. 技術選擇與理由

全部是**工程預設**，之後可以討論。

| 項目 | 預設 | 理由 |
|---|---|---|
| 後端 | Python 3.12＋FastAPI | Agent 與財務計算用 Python 最快；Bedrock（boto3 Converse API）和 Anthropic SDK 都支援工具呼叫 |
| 前端 | Vite＋React＋TypeScript | 做步驟面板和確認卡這種互動畫面比較順 |
| 對外 port | 前端與 API 由同一個入口提供，只開 **3300** 一個 port | 筆電和伺服器用同一套設定；伺服器上 3000/3100/3200 已經被佔用 |
| 資料 | **JSON 檔**（`data/seed/`），啟動時載入記憶體；執行中的變動只在記憶體 | 假資料量小、看得懂能手改；重啟或按「重置 Demo」就回到初始狀態 |
| 部署 | docker compose，compose 專案名 `banking-agent-hackathon` | 筆電與伺服器一致 |
| LLM | 比賽 demo 用 `bedrock`，備用 `anthropic`，離線 `mock`；**`LLM_PROVIDER` 沒填時是 `mock`** | Bedrock 是比賽給的免費額度；備用金鑰避免 Bedrock 出狀況時 demo 掛掉；`.env.example` 只放欄位名稱，所以沒填值時要能離線跑 |
| Agent 迴圈 | 自己寫的手動迴圈（不用 SDK 的 tool runner） | 確認卡要跨 HTTP 請求暫停；三種 provider 共用同一個迴圈 |
| 串流 | `POST` 回 NDJSON（一行一個事件） | 步驟面板要即時更新；比 WebSocket 簡單 |

Bedrock 的模型 ID 與 region 是環境變數 `BEDROCK_MODEL_ID`、`AWS_REGION`，實際值【待確認】（要看 AWS 信裡附的說明 PDF）。Anthropic 備用模型預設 `claude-opus-5-5`（`ANTHROPIC_MODEL` 可改）。

## 4. 架構鐵律

不能違反的規則。每條由哪個程式或測試強制，見 [ARCHITECTURE.md 第 6 節](ARCHITECTURE.md#6-規則在哪裡強制)。

1. **所有模型呼叫都經過 LLM 閘道**（`backend/app/llm/`），其他地方不能直接呼叫模型 SDK。
2. **`LLM_PROVIDER=mock` 時，整個 demo 流程要能完全離線跑完**（demo 保險）。
3. **動到錢或送出申請的動作一律要使用者在畫面上確認**，Agent 不能自己執行。
4. **不放金鑰與真實個資**：`.env` 不 commit，`.env.example` 只放欄位名稱；假資料裡的姓名、帳號、身分證字號都要明顯是假的。repo 預計公開給評審看（【待確認】），所以這條特別重要。
5. **伺服器部署不能動到其他服務**：
   - 伺服器上已經在跑 ballast（127.0.0.1:3000、3100）和 radar（127.0.0.1:3200），**不能停、不能改、不能共用它們的 compose 專案或資料夾**
   - 專案放在伺服器的 `~/banking-agent-hackathon`，compose 專案名 `banking-agent-hackathon`
   - port 只綁 `127.0.0.1:3300`，**不能綁 0.0.0.0**。部署前先確認 3300 沒被佔用；被佔用就換一個沒用的 port（`.env` 的 `HOST_PORT`），並通知林峻丞改 Cloudflare 路由
   - 對外網址由 Cloudflare Tunnel 提供：`banking-agent.brianbrooks.dev → http://127.0.0.1:3300`，Access 登入保護 policy `banking-agent-team`，由林峻丞在 Cloudflare 設定。**不要用 `tailscale serve`，也不要自己開防火牆或對外 port**
6. **不在 AWS Workshop 帳號裡建立任何對外公開的資源**；AWS 只拿來呼叫 Bedrock。

**ARCHITECTURE.md 更新規則**：以下情況要在**同一個 commit** 更新 ARCHITECTURE.md，並更新開頭的日期和 commit：

- 新增、刪除、改名或搬移任何資料夾或檔案
- 檔案的用途、主要函式、對外介面或狀態改變
- 資料表、欄位、索引、trigger、migration、資料檔格式改變（目前只有 `data/seed/*.json`）
- 設定檔、環境變數、外部服務、部署設定改變
- 任何流程經過的檔案或函式改變
- 強制架構鐵律的程式或測試換了位置

只改函式內部的實作、而且以上都沒變，才不用更新。每次整合完 README 變更文件，都要從頭檢查一次 ARCHITECTURE 是否還正確。commit 前跑 `python scripts/check_architecture.py`（只能確認「有沒有寫到」，寫得對不對要靠審查）。

## 5. 驗收標準

| 測試 ID | 測試名稱 | 通過條件 |
|---|---|---|
| T-HN-001 | mock 離線端到端 | `LLM_PROVIDER=mock`、斷網下，送出一句示範問題，Agent 至少呼叫 1 個工具並回覆 |
| T-HN-002 | 閘道唯一出口 | 除了閘道模組，程式碼裡找不到直接 import 模型 SDK 的地方（自動化檢查） |
| T-HN-003 | 確認卡攔截 | 呼叫需要確認的工具時，在使用者確認前不會改到任何資料 |
| T-HN-004 | 假資料可重現 | 用同一個種子產生兩次，內容完全相同 |
| T-HN-005 | 工具註冊 | 每個工具都有名稱、說明、參數 schema、是否需要確認；缺一個就測試失敗 |
| T-HN-006 | 沒有洩漏金鑰 | repo 裡沒有 `.env`、沒有看起來像金鑰的字串（自動化檢查） |
| T-HN-007 | 伺服器隔離 | 部署後 ballast 的 3000、3100 與 radar 的 3200 仍正常回應；`banking-agent-hackathon` 只監聽 127.0.0.1 |
| T-HN-008 | ARCHITECTURE 涵蓋 | `scripts/check_architecture.py` 通過 |

怎麼跑：`bash scripts/run_checks.sh`（T-HN-001～006、008）；T-HN-007 在伺服器上跑 `bash scripts/check_server_isolation.sh`。

## 6. 里程碑

- M1（12/3 晚）：F-01～F-07 完成，筆電與伺服器都跑得起來 ✅
- M2（12/3）：題目確定，第二份變更文件整合完
- M3（12/4 中午前）：題目核心功能完成，demo 腳本跑得通
- M4（12/4 17:30 前）：影片、GitHub、PDF 交件

## 7. 明確不做

- 串接真實銀行 API 或真實資料
- 自己做帳號登入系統（伺服器版由 Cloudflare Access 擋；筆電版不需要）
- 部署到 AWS
- 手機 App

## 8. 待決定

- **題目**（三選一或自訂）：① 中小企業貸款申請 Agent ② 對話式個人銀行助理 ③ 行員內部助理
- 組員的 GitHub 帳號與 email（決定後加成 repo collaborator）
- GitHub repo 要公開或私人：目前照預設**公開**（已確認 repo 內沒有金鑰和真實個資，T-HN-006）
- Bedrock 模型 ID 與 region（`BEDROCK_MODEL_ID`、`AWS_REGION`）
- 伺服器版要用哪個 LLM：Bedrock 臨時憑證會過期，目前伺服器沒有 `.env` → `mock`

## 9. 文件分工

| 文件 | 回答的問題 | 什麼時候改 |
|---|---|---|
| `README.md` | 產品**應該**長怎樣：規格、功能清單、決策、規則、現況快照 | 整合 README 變更時 |
| `PROGRESS.md` | **發生了**什麼：依日期的進度、整合時的判斷、待辦 | 每次工作 |
| `ARCHITECTURE.md` | 程式**現在**長怎樣：每個資料夾和檔案在做什麼、資料與儲存、元件怎麼接、每個流程經過哪些檔案 | 每次改到程式 |
| `CLAUDE.md` | 給 Claude Code 的工作規則 | 規則改變時 |
| `docs/plan-<主題>.md` | 接下來**怎麼做** | 寫計畫時 |

一個人只讀 README、PROGRESS、ARCHITECTURE，就要能知道程式的最新狀況。三份都要完整，不限長度。同一件事只寫在一個地方，其他地方放連結。
