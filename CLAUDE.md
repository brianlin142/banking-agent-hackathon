# CLAUDE.md：給 Claude Code 的工作規則

專案：banking-agent-hackathon（華南銀行黑客松「AI Banking Agents」賽道）。規格在 [README.md](README.md)，進度在 [PROGRESS.md](PROGRESS.md)，程式結構在 [ARCHITECTURE.md](ARCHITECTURE.md)。

1. 收到 README 變更文件（檔名 `README變更_YYYYMMDD_主題.md`）：整合進 README → 更新 PROGRESS → 寫計畫（`docs/plan-<主題>.md`）→ 接著實作。整合完要從頭檢查一次 ARCHITECTURE 是否還正確。只有做完不知道下一步，或遇到問題時，才停下來問。
2. 程式跟文件衝突時以程式為準，記進 PROGRESS「整合時的判斷」。
3. 改到程式時照 ARCHITECTURE 的更新規則（README 第 4 節末），在同一個 commit 更新 ARCHITECTURE.md 與開頭的日期、commit；commit 前跑 `python scripts/check_architecture.py`（或 `bash scripts/run_checks.sh` 一次跑完全部檢查）。
4. 已經在用的編號、ID、檔名、資料夾名、欄位名**不改名**；要改就新增，舊的標為停用。測試 ID 一律 `T-HN-` 開頭、三位數流水號；功能編號 `F-` 兩位數流水號。
5. 不在 repo 裡放金鑰或真實個資；`.env.example` 只放欄位名稱。
6. 本專案的架構鐵律（見 README 第 4 節）：LLM 閘道唯一出口、mock 可離線、動作要確認、伺服器部署不能動到 ballast 與 radar。
7. 時間很緊：比賽交件是 2026-12-04 17:30。遇到要取捨時，優先讓 demo 能穩定跑完。

## 常用指令

- 本機跑：`docker compose up --build` → http://localhost:3300
- 檢查：`bash scripts/run_checks.sh`
- 重新產生假資料：`python scripts/generate_data.py`（改了產生器就要重跑並 commit `data/seed/`，T-HN-004 會比對）
- 部署到伺服器：`bash scripts/deploy_remote.sh`（之後在伺服器跑 `bash scripts/check_server_isolation.sh` = T-HN-007）
- 新增工具：在 `backend/app/tools/` 加一個檔，定義 `TOOL = Tool(...)`；會動到錢的設 `requires_confirmation=True` 並提供 `describe_action`
