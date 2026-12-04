// 客服品質頁（README 第 18 節；子代理實作）。介面約定：props 不改名；view＝"advisor"／"supervisor"（主管）／"admin"。
export function ServiceQaPage({ params, view }: { params: Record<string, string>; view: "advisor" | "supervisor" | "admin" }) {
  return <div className="shell-page-pad">客服品質（{Object.keys(params).length}・{view}）</div>;
}
