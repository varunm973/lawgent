"use client";

import { useState, useEffect } from "react";
import Link from "next/link";
import {
  Bell,
  Calendar,
  Clock,
  AlertTriangle,
  CheckCircle,
  MessageSquare,
  Settings,
  RefreshCw,
  Plus,
  Search,
  Filter,
  TrendingUp,
  BarChart3,
  Send,
  Smartphone,
  Mail,
  ExternalLink,
  ChevronRight,
  Timer,
  FileText,
  Scale,
  Upload,
  Bot,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { useToast } from "@/lib/use-toast";
import { apiRequest, getAccessToken } from "@/lib/api";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

interface Deadline {
  id: string;
  title: string;
  description: string;
  deadline_date: string;
  deadline_type: string;
  status: string;
  priority: string;
  case_title: string;
  case_number: string;
  days_remaining: number;
  reminders_sent: number;
}

interface DashboardStats {
  total_deadlines: number;
  overdue: number;
  due_today: number;
  due_this_week: number;
  due_this_month: number;
  completed_this_month: number;
}

interface TelegramStatus {
  linked: boolean;
  chat_id: string | null;
  username: string | null;
}

interface GoogleStatus {
  connected: boolean;
  email: string | null;
  calendar_enabled: boolean;
}

export default function CaseGuardianPage() {
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [deadlines, setDeadlines] = useState<Deadline[]>([]);
  const [telegramStatus, setTelegramStatus] = useState<TelegramStatus | null>(null);
  const [googleStatus, setGoogleStatus] = useState<GoogleStatus | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [activeFilter, setActiveFilter] = useState<"all" | "overdue" | "today" | "week">("all");
  const { toast } = useToast();

  const fetchDashboardData = async () => {
    try {
      setIsLoading(true);
      
      // Fetch dashboard stats
      const statsResponse = await apiRequest("/api/v1/caseguardian/dashboard");
      setStats(statsResponse.stats || {
        total_deadlines: 0,
        overdue: 0,
        due_today: 0,
        due_this_week: 0,
        due_this_month: 0,
        completed_this_month: 0,
      });
      setDeadlines(statsResponse.upcoming_deadlines || []);
      
      // Fetch integration status
      try {
        const telegramRes = await apiRequest("/api/v1/caseguardian/telegram/status");
        setTelegramStatus(telegramRes);
      } catch {
        setTelegramStatus({ linked: false, chat_id: null, username: null });
      }
      
      try {
        const googleRes = await apiRequest("/api/v1/caseguardian/google/status");
        setGoogleStatus(googleRes);
      } catch {
        setGoogleStatus({ connected: false, email: null, calendar_enabled: false });
      }
    } catch (error: any) {
      console.error("Dashboard load error:", error);
      // Set default values so page renders
      setStats({
        total_deadlines: 0,
        overdue: 0,
        due_today: 0,
        due_this_week: 0,
        due_this_month: 0,
        completed_this_month: 0,
      });
      setDeadlines([]);
      setTelegramStatus({ linked: false, chat_id: null, username: null });
      setGoogleStatus({ connected: false, email: null, calendar_enabled: false });
      toast({
        title: "Error",
        description: error.message || "Failed to load dashboard",
        variant: "destructive",
      });
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    fetchDashboardData();
  }, []);

  const getUrgencyColor = (days: number) => {
    if (days < 0) return "bg-red-500";
    if (days === 0) return "bg-red-500";
    if (days <= 3) return "bg-orange-500";
    if (days <= 7) return "bg-yellow-500";
    return "bg-green-500";
  };

  const getUrgencyBadge = (days: number) => {
    if (days < 0) return { text: `${Math.abs(days)}d overdue`, color: "bg-red-100 text-red-700" };
    if (days === 0) return { text: "Due Today", color: "bg-red-100 text-red-700" };
    if (days === 1) return { text: "Tomorrow", color: "bg-orange-100 text-orange-700" };
    if (days <= 3) return { text: `${days}d left`, color: "bg-orange-100 text-orange-700" };
    if (days <= 7) return { text: `${days}d left`, color: "bg-yellow-100 text-yellow-700" };
    return { text: `${days}d left`, color: "bg-green-100 text-green-700" };
  };

  const filteredDeadlines = deadlines.filter((d) => {
    if (activeFilter === "overdue") return d.days_remaining < 0;
    if (activeFilter === "today") return d.days_remaining === 0;
    if (activeFilter === "week") return d.days_remaining >= 0 && d.days_remaining <= 7;
    return true;
  });

  const handleLinkTelegram = async () => {
    try {
      const response = await apiRequest("/api/v1/caseguardian/telegram/link", {
        method: "POST",
      });
      
      toast({
        title: "Telegram Link Code Generated",
        description: `Send /link ${response.link_code} to @LawGentBot on Telegram`,
      });
    } catch (error: any) {
      toast({
        title: "Error",
        description: error.message || "Failed to generate link code",
        variant: "destructive",
      });
    }
  };

  const handleConnectGoogle = async () => {
    try {
      const response = await apiRequest("/api/v1/caseguardian/google/auth-url");
      window.open(response.auth_url, "_blank");
    } catch (error: any) {
      toast({
        title: "Error",
        description: error.message || "Failed to get auth URL",
        variant: "destructive",
      });
    }
  };

  if (isLoading) {
    return (
      <div className="flex items-center justify-center h-96">
        <RefreshCw className="h-8 w-8 animate-spin text-primary" />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <Bell className="h-6 w-6 text-primary" />
            CaseGuardian
          </h1>
          <p className="text-slate-600 dark:text-slate-400">
            Never miss a deadline. Automated reminders & tracking.
          </p>
        </div>
        <div className="flex items-center gap-3">
          <Button variant="outline" size="sm" onClick={fetchDashboardData}>
            <RefreshCw className="h-4 w-4 mr-2" />
            Refresh
          </Button>
          <Link href="/dashboard/caseguardian/deadlines/new">
            <Button size="sm">
              <Plus className="h-4 w-4 mr-2" />
              Add Deadline
            </Button>
          </Link>
        </div>
      </div>

      {/* Quick Actions - NEW */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <Link href="/dashboard/caseguardian/upload">
          <div className="bg-gradient-to-br from-blue-500 to-blue-600 text-white rounded-xl p-5 hover:shadow-lg transition-shadow cursor-pointer">
            <div className="flex items-center justify-between">
              <div>
                <h3 className="font-semibold text-lg">Upload Court Order</h3>
                <p className="text-blue-100 text-sm mt-1">
                  AI extracts all dates automatically
                </p>
              </div>
              <FileText className="h-10 w-10 opacity-80" />
            </div>
            <div className="mt-3 flex items-center text-sm">
              <span>Upload PDF/Image</span>
              <ChevronRight className="h-4 w-4 ml-1" />
            </div>
          </div>
        </Link>

        <Link href="/dashboard/caseguardian/status-bot">
          <div className="bg-gradient-to-br from-purple-500 to-purple-600 text-white rounded-xl p-5 hover:shadow-lg transition-shadow cursor-pointer">
            <div className="flex items-center justify-between">
              <div>
                <h3 className="font-semibold text-lg">Case Status Bot</h3>
                <p className="text-purple-100 text-sm mt-1">
                  Instant case status with commands
                </p>
              </div>
              <MessageSquare className="h-10 w-10 opacity-80" />
            </div>
            <div className="mt-3 flex items-center text-sm">
              <span>Try /status command</span>
              <ChevronRight className="h-4 w-4 ml-1" />
            </div>
          </div>
        </Link>

        <Link href="/dashboard/caseguardian/settings">
          <div className="bg-gradient-to-br from-green-500 to-green-600 text-white rounded-xl p-5 hover:shadow-lg transition-shadow cursor-pointer">
            <div className="flex items-center justify-between">
              <div>
                <h3 className="font-semibold text-lg">Connect Telegram</h3>
                <p className="text-green-100 text-sm mt-1">
                  Get reminders on your phone
                </p>
              </div>
              <Smartphone className="h-10 w-10 opacity-80" />
            </div>
            <div className="mt-3 flex items-center text-sm">
              <span>Setup notifications</span>
              <ChevronRight className="h-4 w-4 ml-1" />
            </div>
          </div>
        </Link>
      </div>

      {/* Stats Cards */}
      <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-6 gap-4">
        <div className="bg-white dark:bg-slate-800 rounded-xl border border-slate-200 dark:border-slate-700 p-4">
          <div className="flex items-center justify-between">
            <span className="text-slate-500 text-sm">Total</span>
            <BarChart3 className="h-4 w-4 text-slate-400" />
          </div>
          <p className="text-2xl font-bold text-slate-900 dark:text-white mt-1">
            {stats?.total_deadlines || 0}
          </p>
        </div>
        
        <div className="bg-red-50 dark:bg-red-900/20 rounded-xl border border-red-200 dark:border-red-800 p-4">
          <div className="flex items-center justify-between">
            <span className="text-red-600 dark:text-red-400 text-sm">Overdue</span>
            <AlertTriangle className="h-4 w-4 text-red-500" />
          </div>
          <p className="text-2xl font-bold text-red-600 dark:text-red-400 mt-1">
            {stats?.overdue || 0}
          </p>
        </div>
        
        <div className="bg-orange-50 dark:bg-orange-900/20 rounded-xl border border-orange-200 dark:border-orange-800 p-4">
          <div className="flex items-center justify-between">
            <span className="text-orange-600 dark:text-orange-400 text-sm">Today</span>
            <Clock className="h-4 w-4 text-orange-500" />
          </div>
          <p className="text-2xl font-bold text-orange-600 dark:text-orange-400 mt-1">
            {stats?.due_today || 0}
          </p>
        </div>
        
        <div className="bg-yellow-50 dark:bg-yellow-900/20 rounded-xl border border-yellow-200 dark:border-yellow-800 p-4">
          <div className="flex items-center justify-between">
            <span className="text-yellow-600 dark:text-yellow-400 text-sm">This Week</span>
            <Calendar className="h-4 w-4 text-yellow-500" />
          </div>
          <p className="text-2xl font-bold text-yellow-600 dark:text-yellow-400 mt-1">
            {stats?.due_this_week || 0}
          </p>
        </div>
        
        <div className="bg-blue-50 dark:bg-blue-900/20 rounded-xl border border-blue-200 dark:border-blue-800 p-4">
          <div className="flex items-center justify-between">
            <span className="text-blue-600 dark:text-blue-400 text-sm">This Month</span>
            <TrendingUp className="h-4 w-4 text-blue-500" />
          </div>
          <p className="text-2xl font-bold text-blue-600 dark:text-blue-400 mt-1">
            {stats?.due_this_month || 0}
          </p>
        </div>
        
        <div className="bg-green-50 dark:bg-green-900/20 rounded-xl border border-green-200 dark:border-green-800 p-4">
          <div className="flex items-center justify-between">
            <span className="text-green-600 dark:text-green-400 text-sm">Completed</span>
            <CheckCircle className="h-4 w-4 text-green-500" />
          </div>
          <p className="text-2xl font-bold text-green-600 dark:text-green-400 mt-1">
            {stats?.completed_this_month || 0}
          </p>
        </div>
      </div>

      {/* Main Content Grid */}
      <div className="grid lg:grid-cols-3 gap-6">
        {/* Deadlines List */}
        <div className="lg:col-span-2 space-y-4">
          {/* Filter Tabs */}
          <div className="bg-white dark:bg-slate-800 rounded-xl border border-slate-200 dark:border-slate-700 p-2 flex gap-2">
            {[
              { key: "all", label: "All Deadlines" },
              { key: "overdue", label: "Overdue", count: stats?.overdue },
              { key: "today", label: "Today", count: stats?.due_today },
              { key: "week", label: "This Week", count: stats?.due_this_week },
            ].map((filter) => (
              <button
                key={filter.key}
                onClick={() => setActiveFilter(filter.key as any)}
                className={`px-4 py-2 rounded-lg text-sm font-medium transition-colors ${
                  activeFilter === filter.key
                    ? "bg-primary text-white"
                    : "text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-700"
                }`}
              >
                {filter.label}
                {filter.count !== undefined && filter.count > 0 && (
                  <span className="ml-2 px-2 py-0.5 bg-white/20 rounded-full text-xs">
                    {filter.count}
                  </span>
                )}
              </button>
            ))}
          </div>

          {/* Deadline Cards */}
          <div className="space-y-3">
            {filteredDeadlines.length === 0 ? (
              <div className="bg-white dark:bg-slate-800 rounded-xl border border-slate-200 dark:border-slate-700 p-8 text-center">
                <CheckCircle className="h-12 w-12 text-green-500 mx-auto mb-3" />
                <h3 className="text-lg font-medium text-slate-900 dark:text-white">
                  All caught up!
                </h3>
                <p className="text-slate-500 mt-1">
                  No deadlines in this category
                </p>
              </div>
            ) : (
              filteredDeadlines.map((deadline) => {
                const urgency = getUrgencyBadge(deadline.days_remaining);
                return (
                  <div
                    key={deadline.id}
                    className="bg-white dark:bg-slate-800 rounded-xl border border-slate-200 dark:border-slate-700 p-4 hover:shadow-md transition-shadow"
                  >
                    <div className="flex items-start gap-4">
                      {/* Urgency Indicator */}
                      <div
                        className={`w-1 h-full min-h-[60px] rounded-full ${getUrgencyColor(
                          deadline.days_remaining
                        )}`}
                      />
                      
                      <div className="flex-1 min-w-0">
                        <div className="flex items-start justify-between gap-4">
                          <div>
                            <h3 className="font-medium text-slate-900 dark:text-white">
                              {deadline.title}
                            </h3>
                            <p className="text-sm text-slate-500 mt-0.5">
                              {deadline.case_title} • {deadline.case_number}
                            </p>
                          </div>
                          <span
                            className={`px-2 py-1 rounded-full text-xs font-medium whitespace-nowrap ${urgency.color}`}
                          >
                            {urgency.text}
                          </span>
                        </div>
                        
                        <div className="flex items-center gap-4 mt-3 text-sm text-slate-500">
                          <span className="flex items-center gap-1">
                            <Calendar className="h-4 w-4" />
                            {new Date(deadline.deadline_date).toLocaleDateString("en-IN", {
                              day: "numeric",
                              month: "short",
                              year: "numeric",
                            })}
                          </span>
                          <span className="flex items-center gap-1">
                            <FileText className="h-4 w-4" />
                            {deadline.deadline_type}
                          </span>
                          <span className="flex items-center gap-1">
                            <Bell className="h-4 w-4" />
                            {deadline.reminders_sent} reminders sent
                          </span>
                        </div>
                      </div>
                      
                      <Link href={`/dashboard/caseguardian/deadlines/${deadline.id}`}>
                        <Button variant="ghost" size="sm">
                          <ChevronRight className="h-4 w-4" />
                        </Button>
                      </Link>
                    </div>
                  </div>
                );
              })
            )}
          </div>
        </div>

        {/* Right Sidebar */}
        <div className="space-y-6">
          {/* Telegram Integration */}
          <div className="bg-white dark:bg-slate-800 rounded-xl border border-slate-200 dark:border-slate-700 p-5">
            <div className="flex items-center gap-3 mb-4">
              <div className="h-10 w-10 bg-blue-500 rounded-lg flex items-center justify-center">
                <Send className="h-5 w-5 text-white" />
              </div>
              <div>
                <h3 className="font-medium text-slate-900 dark:text-white">
                  Telegram Bot
                </h3>
                <p className="text-sm text-slate-500">
                  Get instant case updates
                </p>
              </div>
            </div>
            
            {telegramStatus?.linked ? (
              <div className="space-y-3">
                <div className="flex items-center gap-2 text-green-600">
                  <CheckCircle className="h-4 w-4" />
                  <span className="text-sm">Connected as @{telegramStatus.username}</span>
                </div>
                <div className="bg-slate-50 dark:bg-slate-900 rounded-lg p-3">
                  <p className="text-xs text-slate-500 mb-2">Try these commands:</p>
                  <code className="text-xs block text-primary">/status CaseNumber</code>
                  <code className="text-xs block text-primary mt-1">/deadlines</code>
                  <code className="text-xs block text-primary mt-1">/today</code>
                </div>
              </div>
            ) : (
              <div className="space-y-3">
                <p className="text-sm text-slate-500">
                  Connect your Telegram to receive instant notifications
                </p>
                <Button onClick={handleLinkTelegram} className="w-full" variant="outline">
                  <Send className="h-4 w-4 mr-2" />
                  Link Telegram
                </Button>
              </div>
            )}
          </div>

          {/* Google Calendar Integration */}
          <div className="bg-white dark:bg-slate-800 rounded-xl border border-slate-200 dark:border-slate-700 p-5">
            <div className="flex items-center gap-3 mb-4">
              <div className="h-10 w-10 bg-red-500 rounded-lg flex items-center justify-center">
                <Calendar className="h-5 w-5 text-white" />
              </div>
              <div>
                <h3 className="font-medium text-slate-900 dark:text-white">
                  Google Calendar
                </h3>
                <p className="text-sm text-slate-500">
                  Sync deadlines to calendar
                </p>
              </div>
            </div>
            
            {googleStatus?.connected ? (
              <div className="space-y-3">
                <div className="flex items-center gap-2 text-green-600">
                  <CheckCircle className="h-4 w-4" />
                  <span className="text-sm">Connected: {googleStatus.email}</span>
                </div>
                <div className="flex items-center gap-2 text-sm text-slate-500">
                  <Calendar className="h-4 w-4" />
                  <span>Calendar sync {googleStatus.calendar_enabled ? "enabled" : "disabled"}</span>
                </div>
              </div>
            ) : (
              <div className="space-y-3">
                <p className="text-sm text-slate-500">
                  Sync deadlines to your Google Calendar
                </p>
                <Button onClick={handleConnectGoogle} className="w-full" variant="outline">
                  <Calendar className="h-4 w-4 mr-2" />
                  Connect Google
                </Button>
              </div>
            )}
          </div>

          {/* Quick Actions */}
          <div className="bg-white dark:bg-slate-800 rounded-xl border border-slate-200 dark:border-slate-700 p-5">
            <h3 className="font-medium text-slate-900 dark:text-white mb-4">
              Quick Actions
            </h3>
            <div className="space-y-2">
              <Link href="/dashboard/caseguardian/deadlines">
                <Button variant="ghost" className="w-full justify-start">
                  <Timer className="h-4 w-4 mr-2" />
                  View All Deadlines
                </Button>
              </Link>
              <Link href="/dashboard/caseguardian/settings">
                <Button variant="ghost" className="w-full justify-start">
                  <Settings className="h-4 w-4 mr-2" />
                  Notification Settings
                </Button>
              </Link>
              <Link href="/dashboard/cases">
                <Button variant="ghost" className="w-full justify-start">
                  <Scale className="h-4 w-4 mr-2" />
                  Manage Cases
                </Button>
              </Link>
            </div>
          </div>

          {/* Bot Commands Reference */}
          <div className="bg-gradient-to-br from-primary/10 to-primary/5 rounded-xl border border-primary/20 p-5">
            <h3 className="font-medium text-slate-900 dark:text-white mb-3 flex items-center gap-2">
              <MessageSquare className="h-4 w-4 text-primary" />
              Telegram Commands
            </h3>
            <div className="space-y-2 text-sm">
              <div className="flex justify-between">
                <code className="text-primary">/status</code>
                <span className="text-slate-500">All cases status</span>
              </div>
              <div className="flex justify-between">
                <code className="text-primary">/status CaseNo</code>
                <span className="text-slate-500">Specific case</span>
              </div>
              <div className="flex justify-between">
                <code className="text-primary">/deadlines</code>
                <span className="text-slate-500">Upcoming deadlines</span>
              </div>
              <div className="flex justify-between">
                <code className="text-primary">/today</code>
                <span className="text-slate-500">Today&apos;s tasks</span>
              </div>
              <div className="flex justify-between">
                <code className="text-primary">/week</code>
                <span className="text-slate-500">This week</span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
