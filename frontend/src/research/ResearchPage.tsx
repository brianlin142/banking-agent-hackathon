// 投研報告頁（README 第 17 節；子代理實作）。介面約定：props 不改名；view＝"advisor"／"supervisor"（主管）／"admin"。
export function ResearchPage({ params, view }: { params: Record<string, string>; view: "advisor" | "supervisor" | "admin" }) {
  return <div className="shell-page-pad">投研報告（{Object.keys(params).length}・{view}）</div>;
}
