"""E2 測試替身：E1 的 backend/app/research/ 還沒合併時，test_research_flow.py 把這個資料夾掛成 app.research。

只提供 E2（Agent、工具、API、劇本）呼叫到的函式，介面寫在 app/tools/research_workbench.py 開頭的「E1 介面」：
    store.get_research_store() -> 物件：as_of、policy、news()、macro()、house_view_prev()、reports()
    snapshot.market_snapshot(as_of=None) -> {"as_of", "indices": [列]}
    moves.detect_moves(as_of=None, policy=None) -> {"as_of", "moves": [...], "signals": [...]}
    charts.make_chart(kind, *, snapshot=None, moves=None, macro=None, as_of=None) -> 圖表規格
    rules.check_research(view, policy, version="advisor") -> 同 B 的 check_compliance 格式
正式版由 E1 提供；計算與規則只求劇本走得通，不是正本。
"""
