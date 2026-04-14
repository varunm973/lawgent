"use client";

import { useState, useRef, useEffect } from "react";
import Link from "next/link";
import {
  MessageSquare,
  Send,
  Bot,
  User,
  Calendar,
  Clock,
  AlertTriangle,
  CheckCircle,
  Search,
  Scale,
  FileText,
  ArrowRight,
  Loader2,
  Copy,
  ExternalLink,
  Smartphone,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { useToast } from "@/lib/use-toast";
import { apiRequest } from "@/lib/api";

interface CaseStatus {
  case_title: string;
  case_number: string;
  court_name: string;
  status: string;
  last_order: {
    date: string;
    summary: string;
  };
  next_hearing: {
    date: string;
    days_remaining: number | null;
    formatted: string;
  };
  pending_items: {
    title: string;
    type: string;
    due_date: string;
    days_left: number;
    urgency: string;
  }[];
  pending_count: number;
  last_filed: {
    document: string;
    date: string;
    type: string | null;
  };
  case_age: string;
  next_step: string;
  client_info: {
    name: string;
    last_updated: string;
  };
  opposite_party: string;
}

interface ChatMessage {
  id: string;
  type: "user" | "bot";
  content: string;
  timestamp: Date;
  caseStatus?: CaseStatus;
  isLoading?: boolean;
}

export default function CaseStatusBotPage() {
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      id: "welcome",
      type: "bot",
      content:
        "👋 Welcome to CaseGuardian Status Bot!\n\nI can help you get instant case status. Try these commands:\n\n/status <case_id> - Get case status\n/deadlines - View upcoming deadlines\n/today - Today's schedule\n/help - Show all commands\n\nExample: /status Sharma_12345",
      timestamp: new Date(),
    },
  ]);
  const [inputValue, setInputValue] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const { toast } = useToast();

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  const generateId = () => Math.random().toString(36).substr(2, 9);

  const addUserMessage = (content: string) => {
    const message: ChatMessage = {
      id: generateId(),
      type: "user",
      content,
      timestamp: new Date(),
    };
    setMessages((prev) => [...prev, message]);
    return message;
  };

  const addBotMessage = (content: string, caseStatus?: CaseStatus) => {
    const message: ChatMessage = {
      id: generateId(),
      type: "bot",
      content,
      timestamp: new Date(),
      caseStatus,
    };
    setMessages((prev) => [...prev, message]);
    return message;
  };

  const handleCommand = async (command: string) => {
    const parts = command.trim().split(/\s+/);
    const cmd = parts[0].toLowerCase();
    const args = parts.slice(1);

    if (cmd === "/status" || cmd === "status") {
      if (args.length === 0) {
        addBotMessage(
          "❌ Please provide a case ID.\n\nUsage: /status <case_id>\nExample: /status Sharma_12345"
        );
        return;
      }

      const caseId = args.join("_");
      
      // Add loading message
      const loadingId = generateId();
      setMessages((prev) => [
        ...prev,
        {
          id: loadingId,
          type: "bot",
          content: "🔍 Looking up case...",
          timestamp: new Date(),
          isLoading: true,
        },
      ]);

      try {
        const status = await apiRequest<CaseStatus>(
          `/api/v1/caseguardian/case-status/${encodeURIComponent(caseId)}`
        );

        // Remove loading message and add result
        setMessages((prev) =>
          prev.filter((m) => m.id !== loadingId)
        );
        addBotMessage("", status);
      } catch (error) {
        setMessages((prev) =>
          prev.filter((m) => m.id !== loadingId)
        );
        addBotMessage(
          `❌ Case "${caseId}" not found.\n\nTip: You can search by:\n• Case number (e.g., CS/123/2024)\n• Case title (e.g., Sharma_vs_Singh)\n• Partial match works too!`
        );
      }
    } else if (cmd === "/deadlines" || cmd === "deadlines") {
      try {
        const data = await apiRequest("/api/v1/caseguardian/dashboard");
        
        if (data.upcoming_deadlines?.length > 0) {
          let response = "📋 *Upcoming Deadlines*\n\n";
          data.upcoming_deadlines.slice(0, 10).forEach((dl: any) => {
            const urgency =
              dl.days_remaining <= 1
                ? "🔴"
                : dl.days_remaining <= 3
                ? "🟡"
                : "🟢";
            response += `${urgency} ${dl.title}\n   ${dl.deadline_date.split("T")[0]} | ${dl.case_title}\n\n`;
          });
          addBotMessage(response);
        } else {
          addBotMessage("✅ No upcoming deadlines!");
        }
      } catch {
        addBotMessage("❌ Failed to fetch deadlines. Please try again.");
      }
    } else if (cmd === "/today" || cmd === "today") {
      try {
        const data = await apiRequest("/api/v1/caseguardian/dashboard/today");
        
        if (data.count > 0) {
          let response = `📅 *Today's Deadlines* (${data.count})\n\n`;
          data.deadlines.forEach((dl: any) => {
            response += `🔴 ${dl.title}\n   Type: ${dl.deadline_type}\n\n`;
          });
          addBotMessage(response);
        } else {
          addBotMessage("✅ No deadlines today! 🎉");
        }
      } catch {
        addBotMessage("❌ Failed to fetch today's schedule.");
      }
    } else if (cmd === "/help" || cmd === "help") {
      addBotMessage(
        "🏛️ *CaseGuardian Bot Commands*\n\n" +
          "📋 *Case Management*\n" +
          "/status <case_id> - Get full case status\n" +
          "/cases - List your active cases\n\n" +
          "⏰ *Deadline Tracking*\n" +
          "/deadlines - View upcoming deadlines\n" +
          "/today - Today's deadlines\n" +
          "/overdue - View overdue items\n\n" +
          "💡 *Tips*\n" +
          "• You can search by case number or title\n" +
          "• Partial matches work (e.g., 'Sharma' finds 'Sharma vs Singh')\n" +
          "• Connect Telegram for mobile notifications!"
      );
    } else if (cmd === "/cases" || cmd === "cases") {
      try {
        // This would call a cases list endpoint
        addBotMessage(
          "📋 To view all cases, please visit the Cases page.\n\n" +
            "Quick tip: Use /status <case_id> with any case number or name to get instant status."
        );
      } catch {
        addBotMessage("❌ Failed to fetch cases.");
      }
    } else if (cmd === "/overdue" || cmd === "overdue") {
      try {
        const data = await apiRequest("/api/v1/caseguardian/dashboard/overdue");
        
        if (data.count > 0) {
          let response = `🚨 *Overdue Deadlines* (${data.count})\n\n`;
          data.deadlines.forEach((dl: any) => {
            response += `🔴 ${dl.title}\n   Due: ${dl.deadline_date.split("T")[0]} (${dl.days_overdue} days overdue)\n   Case: ${dl.case?.title}\n\n`;
          });
          addBotMessage(response);
        } else {
          addBotMessage("✅ No overdue deadlines! Great job staying on track! 🎉");
        }
      } catch {
        addBotMessage("❌ Failed to fetch overdue items.");
      }
    } else {
      // Try as case search
      if (command.trim().length > 2) {
        addBotMessage(
          `🤔 Command not recognized.\n\nDid you mean:\n/status ${command.trim()}\n\nType /help for all commands.`
        );
      } else {
        addBotMessage("❓ Unknown command. Type /help to see available commands.");
      }
    }
  };

  const handleSend = async () => {
    const value = inputValue.trim();
    if (!value || isLoading) return;

    addUserMessage(value);
    setInputValue("");
    setIsLoading(true);

    try {
      await handleCommand(value);
    } finally {
      setIsLoading(false);
      inputRef.current?.focus();
    }
  };

  const handleKeyPress = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  const quickCommands = [
    { label: "/status", icon: Search },
    { label: "/deadlines", icon: Calendar },
    { label: "/today", icon: Clock },
    { label: "/help", icon: MessageSquare },
  ];

  const copyToClipboard = (text: string) => {
    navigator.clipboard.writeText(text);
    toast({ title: "Copied to clipboard" });
  };

  const formatCaseStatusMessage = (status: CaseStatus) => {
    return (
      <div className="bg-slate-50 dark:bg-slate-700/50 rounded-lg p-4 space-y-3">
        {/* Header */}
        <div className="border-b pb-3">
          <h3 className="font-bold text-lg flex items-center">
            <Scale className="h-5 w-5 mr-2 text-blue-600" />
            {status.case_title}
          </h3>
          <p className="text-sm text-slate-600 dark:text-slate-400">
            Case No: {status.case_number} • {status.court_name}
          </p>
        </div>

        {/* Last Order */}
        <div>
          <p className="text-sm font-semibold text-slate-500">Last Order</p>
          <p className="font-medium">{status.last_order.date}</p>
          <p className="text-sm text-slate-600 dark:text-slate-400">
            {status.last_order.summary}
          </p>
        </div>

        {/* Next Hearing */}
        <div className="bg-blue-50 dark:bg-blue-900/30 rounded p-3">
          <p className="text-sm font-semibold text-blue-700 dark:text-blue-400">
            Next Hearing
          </p>
          <p className="font-bold text-lg">{status.next_hearing.date}</p>
          <p className="text-sm text-blue-600 dark:text-blue-400">
            {status.next_hearing.formatted}
          </p>
        </div>

        {/* Pending Items */}
        {status.pending_items.length > 0 && (
          <div>
            <p className="text-sm font-semibold text-slate-500 mb-2">
              Pending Items ({status.pending_count})
            </p>
            <div className="space-y-1">
              {status.pending_items.map((item, i) => (
                <div
                  key={i}
                  className={`flex items-center justify-between text-sm p-2 rounded ${
                    item.urgency === "critical"
                      ? "bg-red-50 text-red-700 dark:bg-red-900/30"
                      : item.urgency === "high"
                      ? "bg-orange-50 text-orange-700 dark:bg-orange-900/30"
                      : "bg-slate-100 dark:bg-slate-600"
                  }`}
                >
                  <span>{item.title}</span>
                  <span className="text-xs">
                    {item.days_left} days
                  </span>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Last Filed */}
        <div className="flex justify-between text-sm">
          <span className="text-slate-500">Last Filed:</span>
          <span>{status.last_filed.document} ({status.last_filed.date})</span>
        </div>

        {/* Case Age */}
        <div className="flex justify-between text-sm">
          <span className="text-slate-500">Case Age:</span>
          <span>{status.case_age}</span>
        </div>

        {/* Next Step */}
        <div className="bg-green-50 dark:bg-green-900/30 rounded p-3">
          <p className="text-sm font-semibold text-green-700 dark:text-green-400">
            Next Step
          </p>
          <p className="text-sm text-green-600 dark:text-green-400">
            {status.next_step}
          </p>
        </div>

        {/* Client Info */}
        <div className="flex justify-between text-sm border-t pt-2">
          <span className="text-slate-500">
            Client: {status.client_info.name}
          </span>
          <span className="text-slate-500">
            Last Updated: {status.client_info.last_updated}
          </span>
        </div>
      </div>
    );
  };

  return (
    <div className="flex flex-col h-[calc(100vh-64px)]">
      {/* Header */}
      <div className="bg-white dark:bg-slate-800 border-b px-6 py-4">
        <div className="flex items-center justify-between max-w-4xl mx-auto">
          <div className="flex items-center space-x-3">
            <div className="w-10 h-10 bg-gradient-to-br from-blue-500 to-purple-600 rounded-full flex items-center justify-center">
              <Bot className="h-6 w-6 text-white" />
            </div>
            <div>
              <h1 className="font-bold">Case Status Bot</h1>
              <p className="text-sm text-slate-500">
                Get instant case updates with simple commands
              </p>
            </div>
          </div>
          
          <div className="flex items-center space-x-2">
            <Link href="/dashboard/caseguardian">
              <Button variant="outline" size="sm">
                <ArrowRight className="h-4 w-4 mr-2" />
                Dashboard
              </Button>
            </Link>
            <Link href="/dashboard/caseguardian/settings">
              <Button variant="outline" size="sm">
                <Smartphone className="h-4 w-4 mr-2" />
                Connect Telegram
              </Button>
            </Link>
          </div>
        </div>
      </div>

      {/* Messages */}
      <div className="flex-1 overflow-y-auto p-6">
        <div className="max-w-4xl mx-auto space-y-4">
          {messages.map((message) => (
            <div
              key={message.id}
              className={`flex ${
                message.type === "user" ? "justify-end" : "justify-start"
              }`}
            >
              <div
                className={`max-w-[80%] rounded-2xl px-4 py-3 ${
                  message.type === "user"
                    ? "bg-primary text-white"
                    : "bg-white dark:bg-slate-800 border"
                }`}
              >
                {message.isLoading ? (
                  <div className="flex items-center space-x-2">
                    <Loader2 className="h-4 w-4 animate-spin" />
                    <span>{message.content}</span>
                  </div>
                ) : message.caseStatus ? (
                  formatCaseStatusMessage(message.caseStatus)
                ) : (
                  <div className="whitespace-pre-wrap">{message.content}</div>
                )}
                
                <div
                  className={`text-xs mt-2 ${
                    message.type === "user"
                      ? "text-white/70"
                      : "text-slate-400"
                  }`}
                >
                  {message.timestamp.toLocaleTimeString([], {
                    hour: "2-digit",
                    minute: "2-digit",
                  })}
                </div>
              </div>
            </div>
          ))}
          <div ref={messagesEndRef} />
        </div>
      </div>

      {/* Quick Commands */}
      <div className="px-6 py-2 border-t bg-slate-50 dark:bg-slate-800/50">
        <div className="max-w-4xl mx-auto flex items-center space-x-2 overflow-x-auto">
          <span className="text-sm text-slate-500 whitespace-nowrap">Quick:</span>
          {quickCommands.map((cmd) => (
            <button
              key={cmd.label}
              onClick={() => setInputValue(cmd.label + " ")}
              className="flex items-center space-x-1 px-3 py-1 bg-white dark:bg-slate-700 rounded-full border text-sm hover:bg-slate-100 dark:hover:bg-slate-600 whitespace-nowrap"
            >
              <cmd.icon className="h-3 w-3" />
              <span>{cmd.label}</span>
            </button>
          ))}
          <button
            onClick={() => setInputValue("/status Sharma_")}
            className="px-3 py-1 bg-primary/10 text-primary rounded-full text-sm hover:bg-primary/20 whitespace-nowrap"
          >
            Try: /status Sharma_
          </button>
        </div>
      </div>

      {/* Input */}
      <div className="p-4 bg-white dark:bg-slate-800 border-t">
        <div className="max-w-4xl mx-auto flex items-center space-x-3">
          <div className="flex-1 relative">
            <input
              ref={inputRef}
              type="text"
              value={inputValue}
              onChange={(e) => setInputValue(e.target.value)}
              onKeyPress={handleKeyPress}
              placeholder="Type a command... (e.g., /status Sharma_12345)"
              className="w-full px-4 py-3 pr-12 rounded-full border focus:outline-none focus:ring-2 focus:ring-primary/50 dark:bg-slate-700"
              disabled={isLoading}
            />
            <button
              onClick={handleSend}
              disabled={!inputValue.trim() || isLoading}
              className="absolute right-2 top-1/2 -translate-y-1/2 p-2 bg-primary text-white rounded-full disabled:opacity-50 disabled:cursor-not-allowed hover:bg-primary/90"
            >
              {isLoading ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <Send className="h-4 w-4" />
              )}
            </button>
          </div>
        </div>
      </div>

      {/* Telegram Banner */}
      <div className="bg-gradient-to-r from-blue-500 to-blue-600 text-white px-6 py-3">
        <div className="max-w-4xl mx-auto flex items-center justify-between">
          <div className="flex items-center space-x-3">
            <MessageSquare className="h-5 w-5" />
            <span className="text-sm">
              💡 Get these commands on your phone! Connect Telegram for instant mobile access.
            </span>
          </div>
          <Link href="/dashboard/caseguardian/settings">
            <Button
              variant="secondary"
              size="sm"
              className="bg-white text-blue-600 hover:bg-blue-50"
            >
              Connect Now
            </Button>
          </Link>
        </div>
      </div>
    </div>
  );
}
