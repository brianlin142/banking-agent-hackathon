// 流程 C 法遵檢核頁（#/compliance?tab=review|reg&case=CP-001&reg=RF-02；子代理 ④ 實作）。
// 介面約定：props 不改名；view＝"advisor"（法遵專員＝審查人）／"supervisor"（法遵主管＝核決人）／"admin"。
export function CompliancePage({ params, view }: { params: Record<string, string>; view: "advisor" | "supervisor" | "admin" }) {
  return <div className="shell-page-pad">法遵檢核（{params.tab ?? "review"}・{view}）</div>;
}
