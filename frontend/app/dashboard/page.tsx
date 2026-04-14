import { redirect } from "next/navigation";

export default function DashboardPage() {
  // Redirect to AI Research page by default
  redirect("/dashboard/ai");
}
