"use client";

import { useState, useEffect } from "react";
import Link from "next/link";
import {
  ArrowLeft,
  Calendar,
  Clock,
  AlertTriangle,
  CheckCircle,
  Plus,
  Search,
  Filter,
  MoreVertical,
  Edit,
  Trash2,
  Bell,
  FileText,
  Scale,
  ChevronDown,
  X,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { useToast } from "@/lib/use-toast";
import { apiRequest } from "@/lib/api";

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
  case_id: string;
  days_remaining: number;
  reminders_sent: number;
  created_at: string;
}

const DEADLINE_TYPES = [
  "hearing",
  "filing",
  "compliance",
  "limitation",
  "appeal",
  "payment",
  "other",
];

const PRIORITIES = ["critical", "high", "medium", "low"];

export default function DeadlinesPage() {
  const [deadlines, setDeadlines] = useState<Deadline[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [searchQuery, setSearchQuery] = useState("");
  const [filterType, setFilterType] = useState<string | null>(null);
  const [filterStatus, setFilterStatus] = useState<string | null>(null);
  const [showNewDeadlineModal, setShowNewDeadlineModal] = useState(false);
  const { toast } = useToast();

  const fetchDeadlines = async () => {
    try {
      setIsLoading(true);
      const params = new URLSearchParams();
      if (filterType) params.append("deadline_type", filterType);
      if (filterStatus) params.append("status", filterStatus);
      if (searchQuery) params.append("search", searchQuery);
      
      const response = await apiRequest(`/api/v1/caseguardian/deadlines?${params}`);
      // Handle both array and object responses
      setDeadlines(Array.isArray(response) ? response : response.deadlines || []);
    } catch (error: any) {
      toast({
        title: "Error",
        description: error.message || "Failed to load deadlines",
        variant: "destructive",
      });
      setDeadlines([]); // Set empty array on error
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    fetchDeadlines();
  }, [filterType, filterStatus]);

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    fetchDeadlines();
  };

  const handleMarkComplete = async (id: string) => {
    try {
      await apiRequest(`/api/v1/caseguardian/deadlines/${id}/complete`, {
        method: "POST",
      });
      toast({
        title: "Deadline Completed",
        description: "Deadline has been marked as complete",
      });
      fetchDeadlines();
    } catch (error: any) {
      toast({
        title: "Error",
        description: error.message || "Failed to update deadline",
        variant: "destructive",
      });
    }
  };

  const handleDelete = async (id: string) => {
    if (!confirm("Are you sure you want to delete this deadline?")) return;
    
    try {
      await apiRequest(`/api/v1/caseguardian/deadlines/${id}`, {
        method: "DELETE",
      });
      toast({
        title: "Deadline Deleted",
        description: "Deadline has been removed",
      });
      fetchDeadlines();
    } catch (error: any) {
      toast({
        title: "Error",
        description: error.message || "Failed to delete deadline",
        variant: "destructive",
      });
    }
  };

  const getUrgencyColor = (days: number, status: string) => {
    if (status === "completed") return "border-green-200 bg-green-50";
    if (days < 0) return "border-red-300 bg-red-50";
    if (days === 0) return "border-red-300 bg-red-50";
    if (days <= 3) return "border-orange-200 bg-orange-50";
    if (days <= 7) return "border-yellow-200 bg-yellow-50";
    return "border-slate-200 bg-white";
  };

  const getPriorityBadge = (priority: string) => {
    const colors: Record<string, string> = {
      critical: "bg-red-100 text-red-700",
      high: "bg-orange-100 text-orange-700",
      medium: "bg-yellow-100 text-yellow-700",
      low: "bg-green-100 text-green-700",
    };
    return colors[priority] || "bg-slate-100 text-slate-700";
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-4">
          <Link href="/dashboard/caseguardian">
            <Button variant="ghost" size="sm">
              <ArrowLeft className="h-4 w-4" />
            </Button>
          </Link>
          <div>
            <h1 className="text-2xl font-bold text-slate-900 dark:text-white">
              All Deadlines
            </h1>
            <p className="text-slate-600 dark:text-slate-400">
              Manage and track all your case deadlines
            </p>
          </div>
        </div>
        <Button onClick={() => setShowNewDeadlineModal(true)}>
          <Plus className="h-4 w-4 mr-2" />
          Add Deadline
        </Button>
      </div>

      {/* Filters */}
      <div className="bg-white dark:bg-slate-800 rounded-xl border border-slate-200 dark:border-slate-700 p-4">
        <div className="flex flex-wrap gap-4">
          {/* Search */}
          <form onSubmit={handleSearch} className="flex-1 min-w-[200px]">
            <div className="relative">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-400" />
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search deadlines..."
                className="w-full pl-10 pr-4 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-transparent text-sm focus:outline-none focus:ring-2 focus:ring-primary"
              />
            </div>
          </form>

          {/* Type Filter */}
          <select
            value={filterType || ""}
            onChange={(e) => setFilterType(e.target.value || null)}
            className="px-4 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-transparent text-sm focus:outline-none focus:ring-2 focus:ring-primary"
          >
            <option value="">All Types</option>
            {DEADLINE_TYPES.map((type) => (
              <option key={type} value={type}>
                {type.charAt(0).toUpperCase() + type.slice(1)}
              </option>
            ))}
          </select>

          {/* Status Filter */}
          <select
            value={filterStatus || ""}
            onChange={(e) => setFilterStatus(e.target.value || null)}
            className="px-4 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-transparent text-sm focus:outline-none focus:ring-2 focus:ring-primary"
          >
            <option value="">All Status</option>
            <option value="pending">Pending</option>
            <option value="in_progress">In Progress</option>
            <option value="completed">Completed</option>
            <option value="overdue">Overdue</option>
          </select>

          {/* Clear Filters */}
          {(filterType || filterStatus || searchQuery) && (
            <Button
              variant="ghost"
              size="sm"
              onClick={() => {
                setFilterType(null);
                setFilterStatus(null);
                setSearchQuery("");
              }}
            >
              <X className="h-4 w-4 mr-1" />
              Clear
            </Button>
          )}
        </div>
      </div>

      {/* Deadlines List */}
      <div className="space-y-3">
        {isLoading ? (
          <div className="text-center py-12">
            <div className="animate-spin h-8 w-8 border-4 border-primary border-t-transparent rounded-full mx-auto" />
            <p className="text-slate-500 mt-4">Loading deadlines...</p>
          </div>
        ) : deadlines.length === 0 ? (
          <div className="bg-white dark:bg-slate-800 rounded-xl border border-slate-200 dark:border-slate-700 p-12 text-center">
            <Calendar className="h-12 w-12 text-slate-300 mx-auto mb-4" />
            <h3 className="text-lg font-medium text-slate-900 dark:text-white">
              No deadlines found
            </h3>
            <p className="text-slate-500 mt-2">
              {searchQuery || filterType || filterStatus
                ? "Try adjusting your filters"
                : "Add your first deadline to get started"}
            </p>
            <Button className="mt-4" onClick={() => setShowNewDeadlineModal(true)}>
              <Plus className="h-4 w-4 mr-2" />
              Add Deadline
            </Button>
          </div>
        ) : (
          deadlines.map((deadline) => (
            <div
              key={deadline.id}
              className={`rounded-xl border p-4 transition-shadow hover:shadow-md ${getUrgencyColor(
                deadline.days_remaining,
                deadline.status
              )} dark:bg-slate-800 dark:border-slate-700`}
            >
              <div className="flex items-start gap-4">
                {/* Status Icon */}
                <div className="mt-1">
                  {deadline.status === "completed" ? (
                    <CheckCircle className="h-5 w-5 text-green-500" />
                  ) : deadline.days_remaining < 0 ? (
                    <AlertTriangle className="h-5 w-5 text-red-500" />
                  ) : (
                    <Clock className="h-5 w-5 text-slate-400" />
                  )}
                </div>

                {/* Content */}
                <div className="flex-1 min-w-0">
                  <div className="flex items-start justify-between gap-4">
                    <div>
                      <h3 className="font-medium text-slate-900 dark:text-white">
                        {deadline.title}
                      </h3>
                      <Link
                        href={`/dashboard/cases/${deadline.case_id}`}
                        className="text-sm text-primary hover:underline"
                      >
                        {deadline.case_title} • {deadline.case_number}
                      </Link>
                    </div>
                    <div className="flex items-center gap-2">
                      <span className={`px-2 py-1 rounded-full text-xs font-medium ${getPriorityBadge(deadline.priority)}`}>
                        {deadline.priority}
                      </span>
                      <span className="px-2 py-1 rounded-full text-xs font-medium bg-slate-100 text-slate-700">
                        {deadline.deadline_type}
                      </span>
                    </div>
                  </div>

                  {deadline.description && (
                    <p className="text-sm text-slate-600 dark:text-slate-400 mt-2">
                      {deadline.description}
                    </p>
                  )}

                  <div className="flex items-center gap-6 mt-3 text-sm text-slate-500">
                    <span className="flex items-center gap-1">
                      <Calendar className="h-4 w-4" />
                      {new Date(deadline.deadline_date).toLocaleDateString("en-IN", {
                        weekday: "short",
                        day: "numeric",
                        month: "short",
                        year: "numeric",
                      })}
                    </span>
                    <span className="flex items-center gap-1">
                      {deadline.days_remaining < 0 ? (
                        <span className="text-red-500 font-medium">
                          {Math.abs(deadline.days_remaining)} days overdue
                        </span>
                      ) : deadline.days_remaining === 0 ? (
                        <span className="text-red-500 font-medium">Due today</span>
                      ) : (
                        <span>{deadline.days_remaining} days left</span>
                      )}
                    </span>
                    <span className="flex items-center gap-1">
                      <Bell className="h-4 w-4" />
                      {deadline.reminders_sent} reminders
                    </span>
                  </div>
                </div>

                {/* Actions */}
                <div className="flex items-center gap-2">
                  {deadline.status !== "completed" && (
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => handleMarkComplete(deadline.id)}
                    >
                      <CheckCircle className="h-4 w-4" />
                    </Button>
                  )}
                  <Link href={`/dashboard/caseguardian/deadlines/${deadline.id}`}>
                    <Button variant="ghost" size="sm">
                      <Edit className="h-4 w-4" />
                    </Button>
                  </Link>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => handleDelete(deadline.id)}
                    className="text-red-500 hover:text-red-600"
                  >
                    <Trash2 className="h-4 w-4" />
                  </Button>
                </div>
              </div>
            </div>
          ))
        )}
      </div>

      {/* New Deadline Modal */}
      {showNewDeadlineModal && (
        <NewDeadlineModal
          onClose={() => setShowNewDeadlineModal(false)}
          onCreated={() => {
            setShowNewDeadlineModal(false);
            fetchDeadlines();
          }}
        />
      )}
    </div>
  );
}

// New Deadline Modal Component
function NewDeadlineModal({
  onClose,
  onCreated,
}: {
  onClose: () => void;
  onCreated: () => void;
}) {
  const [cases, setCases] = useState<any[]>([]);
  const [formData, setFormData] = useState({
    case_id: "",
    title: "",
    description: "",
    deadline_date: "",
    deadline_type: "filing",
    priority: "medium",
  });
  const [isSubmitting, setIsSubmitting] = useState(false);
  const { toast } = useToast();

  useEffect(() => {
    // Fetch user's cases
    apiRequest("/api/v1/case-chats")
      .then(setCases)
      .catch(() => {});
  }, []);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    
    if (!formData.case_id || !formData.title || !formData.deadline_date) {
      toast({
        title: "Missing Fields",
        description: "Please fill in all required fields",
        variant: "destructive",
      });
      return;
    }

    setIsSubmitting(true);
    try {
      await apiRequest("/api/v1/caseguardian/deadlines", {
        method: "POST",
        body: JSON.stringify(formData),
      });
      toast({
        title: "Deadline Created",
        description: "Your deadline has been added",
      });
      onCreated();
    } catch (error: any) {
      toast({
        title: "Error",
        description: error.message || "Failed to create deadline",
        variant: "destructive",
      });
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50">
      <div className="bg-white dark:bg-slate-800 rounded-xl shadow-xl w-full max-w-lg mx-4 max-h-[90vh] overflow-y-auto">
        <div className="p-6 border-b border-slate-200 dark:border-slate-700">
          <div className="flex items-center justify-between">
            <h2 className="text-xl font-bold text-slate-900 dark:text-white">
              Add New Deadline
            </h2>
            <Button variant="ghost" size="sm" onClick={onClose}>
              <X className="h-4 w-4" />
            </Button>
          </div>
        </div>

        <form onSubmit={handleSubmit} className="p-6 space-y-4">
          {/* Case Selection */}
          <div>
            <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">
              Case *
            </label>
            <select
              value={formData.case_id}
              onChange={(e) => setFormData({ ...formData, case_id: e.target.value })}
              className="w-full px-4 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-transparent focus:outline-none focus:ring-2 focus:ring-primary"
              required
            >
              <option value="">Select a case</option>
              {cases.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.title} ({c.case_number})
                </option>
              ))}
            </select>
          </div>

          {/* Title */}
          <div>
            <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">
              Title *
            </label>
            <input
              type="text"
              value={formData.title}
              onChange={(e) => setFormData({ ...formData, title: e.target.value })}
              placeholder="e.g., File Written Statement"
              className="w-full px-4 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-transparent focus:outline-none focus:ring-2 focus:ring-primary"
              required
            />
          </div>

          {/* Description */}
          <div>
            <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">
              Description
            </label>
            <textarea
              value={formData.description}
              onChange={(e) => setFormData({ ...formData, description: e.target.value })}
              placeholder="Additional details..."
              rows={3}
              className="w-full px-4 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-transparent focus:outline-none focus:ring-2 focus:ring-primary resize-none"
            />
          </div>

          {/* Deadline Date */}
          <div>
            <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">
              Deadline Date *
            </label>
            <input
              type="date"
              value={formData.deadline_date}
              onChange={(e) => setFormData({ ...formData, deadline_date: e.target.value })}
              className="w-full px-4 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-transparent focus:outline-none focus:ring-2 focus:ring-primary"
              required
            />
          </div>

          {/* Type & Priority */}
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">
                Type
              </label>
              <select
                value={formData.deadline_type}
                onChange={(e) => setFormData({ ...formData, deadline_type: e.target.value })}
                className="w-full px-4 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-transparent focus:outline-none focus:ring-2 focus:ring-primary"
              >
                {DEADLINE_TYPES.map((type) => (
                  <option key={type} value={type}>
                    {type.charAt(0).toUpperCase() + type.slice(1)}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">
                Priority
              </label>
              <select
                value={formData.priority}
                onChange={(e) => setFormData({ ...formData, priority: e.target.value })}
                className="w-full px-4 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-transparent focus:outline-none focus:ring-2 focus:ring-primary"
              >
                {PRIORITIES.map((p) => (
                  <option key={p} value={p}>
                    {p.charAt(0).toUpperCase() + p.slice(1)}
                  </option>
                ))}
              </select>
            </div>
          </div>

          {/* Actions */}
          <div className="flex justify-end gap-3 pt-4">
            <Button type="button" variant="outline" onClick={onClose}>
              Cancel
            </Button>
            <Button type="submit" disabled={isSubmitting}>
              {isSubmitting ? "Creating..." : "Create Deadline"}
            </Button>
          </div>
        </form>
      </div>
    </div>
  );
}
