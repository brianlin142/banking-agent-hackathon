// F-87 右上使用者按鈕與選單（子代理 ③ 實作；介面約定：沒有 props，外框 AppShell 直接放）
import { useAuth } from "./AuthContext";

export function UserMenu() {
  const { me } = useAuth();
  return <button type="button">{me?.name ?? ""} ▾</button>;
}
