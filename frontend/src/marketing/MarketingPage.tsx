// 行銷企劃頁（README 第 16 節；子代理實作）。介面約定：props 不改名；view＝"advisor"／"supervisor"（主管）／"admin"。
export function MarketingPage({ params, view }: { params: Record<string, string>; view: "advisor" | "supervisor" | "admin" }) {
  return <div className="shell-page-pad">行銷企劃（{Object.keys(params).length}・{view}）</div>;
}
