"use client";

import { useState, useEffect } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  Plus,
  Search,
  FolderOpen,
  Calendar,
  Users,
  FileText,
  MessageSquare,
  AlertCircle,
  CheckCircle,
  Clock,
  Filter,
  MoreVertical,
  Scale,
  Building2,
  Gavel,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { useToast } from "@/lib/use-toast";
import { caseChatAPI } from "@/lib/api";

interface CaseChat {
  id: string;
  title: string;
  case_number: string | null;
  court_case_number: string | null;
  case_type: string | null;
  court_type: string | null;
  court_name: string | null;
  client_name: string | null;
  opposite_party: string | null;
  status: string;
  documents_count: number;
  messages_count: number;
  ai_case_summary: string | null;
  ai_strength_score: number | null;
  filing_date: string | null;
  next_hearing_date: string | null;
  tags: string[] | null;
  created_at: string;
  updated_at: string;
  last_message_at: string | null;
}

const CASE_TYPES = [
  { value: "civil", label: "Civil", icon: Scale },
  { value: "criminal", label: "Criminal", icon: Gavel },
  { value: "corporate", label: "Corporate", icon: Building2 },
  { value: "taxation", label: "Taxation", icon: FileText },
  { value: "labor", label: "Labor", icon: Users },
  { value: "intellectual_property", label: "IP", icon: FileText },
  { value: "real_estate", label: "Real Estate", icon: Building2 },
  { value: "family", label: "Family", icon: Users },
  { value: "arbitration", label: "Arbitration", icon: Scale },
];

const STATUS_COLORS: Record<string, string> = {
  active: "bg-green-100 text-green-800 dark:bg-green-900 dark:text-green-200",
  archived: "bg-gray-100 text-gray-800 dark:bg-gray-700 dark:text-gray-200",
  closed: "bg-blue-100 text-blue-800 dark:bg-blue-900 dark:text-blue-200",
};

export default function CasesPage() {
  const [cases, setCases] = useState<CaseChat[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [searchQuery, setSearchQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState<string>("");
  const [typeFilter, setTypeFilter] = useState<string>("");
  const [showNewCaseModal, setShowNewCaseModal] = useState(false);
  const router = useRouter();
  const { toast } = useToast();

  const fetchCases = async () => {
    try {
      setIsLoading(true);
      const params: any = { limit: 50 };
      if (statusFilter) params.status = statusFilter;
      if (typeFilter) params.case_type = typeFilter;
      if (searchQuery) params.search = searchQuery;

      const data = await caseChatAPI.list(params);
      setCases(data || []);
    } catch (error) {
      console.error("Failed to fetch cases:", error);
      setCases([]); // Set empty array on error to show empty state
      toast({
        title: "Error",
        description: "Failed to load cases. Please try again.",
        variant: "destructive",
      });
    } finally {
      setIsLoading(false);
    }
  };

  // Fetch cases on mount and filter change
  useEffect(() => {
    fetchCases();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [statusFilter, typeFilter]);

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    fetchCases();
  };

  const formatDate = (dateStr: string | null) => {
    if (!dateStr) return "Not set";
    return new Date(dateStr).toLocaleDateString("en-IN", {
      day: "numeric",
      month: "short",
      year: "numeric",
    });
  };

  const getStrengthColor = (score: number | null) => {
    if (!score) return "text-gray-400";
    if (score >= 0.7) return "text-green-600";
    if (score >= 0.4) return "text-yellow-600";
    return "text-red-600";
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">
            Case Chats
          </h1>
          <p className="text-slate-600 dark:text-slate-400">
            Each chat is one case. Upload documents and get AI-powered legal strategies.
          </p>
        </div>
        <Button onClick={() => setShowNewCaseModal(true)}>
          <Plus className="h-4 w-4 mr-2" />
          New Case
        </Button>
      </div>

      {/* Filters */}
      <div className="flex flex-col sm:flex-row gap-4">
        {/* Search */}
        <form onSubmit={handleSearch} className="flex-1">
          <div className="relative">
            <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 h-4 w-4 text-slate-400" />
            <input
              type="text"
              placeholder="Search cases by title, number, or client..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-full pl-10 pr-4 py-2 border border-slate-200 dark:border-slate-700 rounded-lg bg-white dark:bg-slate-800 focus:ring-2 focus:ring-blue-500"
            />
          </div>
        </form>

        {/* Status Filter */}
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="px-4 py-2 border border-slate-200 dark:border-slate-700 rounded-lg bg-white dark:bg-slate-800"
        >
          <option value="">All Status</option>
          <option value="active">Active</option>
          <option value="archived">Archived</option>
          <option value="closed">Closed</option>
        </select>

        {/* Type Filter */}
        <select
          value={typeFilter}
          onChange={(e) => setTypeFilter(e.target.value)}
          className="px-4 py-2 border border-slate-200 dark:border-slate-700 rounded-lg bg-white dark:bg-slate-800"
        >
          <option value="">All Types</option>
          {CASE_TYPES.map((type) => (
            <option key={type.value} value={type.value}>
              {type.label}
            </option>
          ))}
        </select>
      </div>

      {/* Case List */}
      {isLoading ? (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {[1, 2, 3, 4, 5, 6].map((i) => (
            <div
              key={i}
              className="bg-white dark:bg-slate-800 rounded-lg border border-slate-200 dark:border-slate-700 p-4 animate-pulse"
            >
              <div className="h-6 bg-slate-200 dark:bg-slate-700 rounded w-3/4 mb-4" />
              <div className="h-4 bg-slate-200 dark:bg-slate-700 rounded w-1/2 mb-2" />
              <div className="h-4 bg-slate-200 dark:bg-slate-700 rounded w-2/3" />
            </div>
          ))}
        </div>
      ) : cases.length === 0 ? (
        <div className="text-center py-12 bg-white dark:bg-slate-800 rounded-lg border border-slate-200 dark:border-slate-700">
          <FolderOpen className="h-12 w-12 mx-auto text-slate-400 mb-4" />
          <h3 className="text-lg font-medium text-slate-900 dark:text-white mb-2">
            No cases yet
          </h3>
          <p className="text-slate-600 dark:text-slate-400 mb-4">
            Create your first case to start uploading documents and get AI strategies
          </p>
          <Button onClick={() => setShowNewCaseModal(true)}>
            <Plus className="h-4 w-4 mr-2" />
            Create New Case
          </Button>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {cases.map((caseItem) => (
            <Link
              key={caseItem.id}
              href={`/dashboard/cases/${caseItem.id}`}
              className="block bg-white dark:bg-slate-800 rounded-lg border border-slate-200 dark:border-slate-700 hover:border-blue-500 dark:hover:border-blue-500 transition-colors"
            >
              <div className="p-4">
                {/* Header */}
                <div className="flex items-start justify-between mb-3">
                  <div className="flex-1 min-w-0">
                    <h3 className="text-lg font-semibold text-slate-900 dark:text-white truncate">
                      {caseItem.title}
                    </h3>
                    <p className="text-sm text-slate-500 dark:text-slate-400">
                      {caseItem.case_number || "No case number"}
                    </p>
                  </div>
                  <span
                    className={`px-2 py-1 rounded-full text-xs font-medium ${
                      STATUS_COLORS[caseItem.status] || STATUS_COLORS.active
                    }`}
                  >
                    {caseItem.status}
                  </span>
                </div>

                {/* Case Type & Court */}
                <div className="flex items-center gap-2 mb-3 text-sm text-slate-600 dark:text-slate-400">
                  {caseItem.case_type && (
                    <span className="flex items-center gap-1">
                      <Scale className="h-3 w-3" />
                      {caseItem.case_type}
                    </span>
                  )}
                  {caseItem.court_name && (
                    <span className="flex items-center gap-1">
                      <Building2 className="h-3 w-3" />
                      {caseItem.court_name.substring(0, 20)}...
                    </span>
                  )}
                </div>

                {/* Client Info */}
                {caseItem.client_name && (
                  <div className="flex items-center gap-2 mb-3 text-sm">
                    <Users className="h-4 w-4 text-slate-400" />
                    <span className="text-slate-700 dark:text-slate-300">
                      {caseItem.client_name}
                    </span>
                    {caseItem.opposite_party && (
                      <>
                        <span className="text-slate-400">vs</span>
                        <span className="text-slate-700 dark:text-slate-300 truncate">
                          {caseItem.opposite_party}
                        </span>
                      </>
                    )}
                  </div>
                )}

                {/* Stats */}
                <div className="flex items-center gap-4 mb-3 text-sm text-slate-600 dark:text-slate-400">
                  <span className="flex items-center gap-1">
                    <FileText className="h-4 w-4" />
                    {caseItem.documents_count} docs
                  </span>
                  <span className="flex items-center gap-1">
                    <MessageSquare className="h-4 w-4" />
                    {caseItem.messages_count} msgs
                  </span>
                  {caseItem.ai_strength_score && (
                    <span
                      className={`flex items-center gap-1 ${getStrengthColor(
                        caseItem.ai_strength_score
                      )}`}
                    >
                      <CheckCircle className="h-4 w-4" />
                      {Math.round(caseItem.ai_strength_score * 100)}%
                    </span>
                  )}
                </div>

                {/* Dates */}
                <div className="flex items-center justify-between text-xs text-slate-500 dark:text-slate-400 border-t border-slate-100 dark:border-slate-700 pt-3">
                  <span className="flex items-center gap-1">
                    <Calendar className="h-3 w-3" />
                    {caseItem.next_hearing_date
                      ? `Next: ${formatDate(caseItem.next_hearing_date)}`
                      : "No hearing scheduled"}
                  </span>
                  <span className="flex items-center gap-1">
                    <Clock className="h-3 w-3" />
                    {formatDate(caseItem.updated_at)}
                  </span>
                </div>
              </div>
            </Link>
          ))}
        </div>
      )}

      {/* New Case Modal */}
      {showNewCaseModal && (
        <NewCaseModal
          onClose={() => setShowNewCaseModal(false)}
          onCreated={(caseChat) => {
            setShowNewCaseModal(false);
            router.push(`/dashboard/cases/${caseChat.id}`);
          }}
        />
      )}
    </div>
  );
}

// New Case Modal Component
function NewCaseModal({
  onClose,
  onCreated,
}: {
  onClose: () => void;
  onCreated: (caseChat: CaseChat) => void;
}) {
  const [isLoading, setIsLoading] = useState(false);
  const [formData, setFormData] = useState({
    title: "",
    case_number: "",
    court_case_number: "",
    case_type: "",
    court_type: "",
    court_name: "",
    client_name: "",
    opposite_party: "",
    tags: "",
  });
  const { toast } = useToast();

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();

    if (!formData.title.trim()) {
      toast({
        title: "Error",
        description: "Case title is required",
        variant: "destructive",
      });
      return;
    }

    try {
      setIsLoading(true);
      const data = await caseChatAPI.create({
        title: formData.title,
        case_number: formData.case_number || undefined,
        court_case_number: formData.court_case_number || undefined,
        case_type: formData.case_type || undefined,
        court_type: formData.court_type || undefined,
        court_name: formData.court_name || undefined,
        client_name: formData.client_name || undefined,
        opposite_party: formData.opposite_party || undefined,
        tags: formData.tags ? formData.tags.split(",").map((t) => t.trim()) : undefined,
      });
      
      toast({
        title: "Success",
        description: "Case created successfully",
      });
      
      onCreated(data);
    } catch (error: any) {
      toast({
        title: "Error",
        description: error.message || "Failed to create case",
        variant: "destructive",
      });
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4">
      <div className="bg-white dark:bg-slate-800 rounded-lg max-w-lg w-full max-h-[90vh] overflow-y-auto">
        <div className="p-6">
          <h2 className="text-xl font-bold text-slate-900 dark:text-white mb-4">
            Create New Case
          </h2>

          <form onSubmit={handleSubmit} className="space-y-4">
            {/* Title */}
            <div>
              <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">
                Case Title *
              </label>
              <input
                type="text"
                value={formData.title}
                onChange={(e) =>
                  setFormData({ ...formData, title: e.target.value })
                }
                placeholder="e.g., Sharma vs State of Maharashtra"
                className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 rounded-lg bg-white dark:bg-slate-900 focus:ring-2 focus:ring-blue-500"
                required
              />
            </div>

            {/* Case Numbers */}
            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">
                  Internal Case No.
                </label>
                <input
                  type="text"
                  value={formData.case_number}
                  onChange={(e) =>
                    setFormData({ ...formData, case_number: e.target.value })
                  }
                  placeholder="Auto-generated"
                  className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 rounded-lg bg-white dark:bg-slate-900"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">
                  Court Case No.
                </label>
                <input
                  type="text"
                  value={formData.court_case_number}
                  onChange={(e) =>
                    setFormData({ ...formData, court_case_number: e.target.value })
                  }
                  placeholder="CS/123/2026"
                  className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 rounded-lg bg-white dark:bg-slate-900"
                />
              </div>
            </div>

            {/* Case Type & Court */}
            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">
                  Case Type
                </label>
                <select
                  value={formData.case_type}
                  onChange={(e) =>
                    setFormData({ ...formData, case_type: e.target.value })
                  }
                  className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 rounded-lg bg-white dark:bg-slate-900"
                >
                  <option value="">Select type</option>
                  {CASE_TYPES.map((type) => (
                    <option key={type.value} value={type.value}>
                      {type.label}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">
                  Court Type
                </label>
                <select
                  value={formData.court_type}
                  onChange={(e) =>
                    setFormData({ ...formData, court_type: e.target.value })
                  }
                  className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 rounded-lg bg-white dark:bg-slate-900"
                >
                  <option value="">Select court</option>
                  <option value="supreme_court">Supreme Court</option>
                  <option value="high_court">High Court</option>
                  <option value="district_court">District Court</option>
                  <option value="sessions_court">Sessions Court</option>
                  <option value="nclt">NCLT</option>
                  <option value="nclat">NCLAT</option>
                  <option value="arbitration">Arbitration</option>
                  <option value="consumer_forum">Consumer Forum</option>
                </select>
              </div>
            </div>

            {/* Court Name */}
            <div>
              <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">
                Court Name
              </label>
              <input
                type="text"
                value={formData.court_name}
                onChange={(e) =>
                  setFormData({ ...formData, court_name: e.target.value })
                }
                placeholder="e.g., Bombay High Court"
                className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 rounded-lg bg-white dark:bg-slate-900"
              />
            </div>

            {/* Parties */}
            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">
                  Client Name
                </label>
                <input
                  type="text"
                  value={formData.client_name}
                  onChange={(e) =>
                    setFormData({ ...formData, client_name: e.target.value })
                  }
                  placeholder="Your client"
                  className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 rounded-lg bg-white dark:bg-slate-900"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">
                  Opposite Party
                </label>
                <input
                  type="text"
                  value={formData.opposite_party}
                  onChange={(e) =>
                    setFormData({ ...formData, opposite_party: e.target.value })
                  }
                  placeholder="Opposite party"
                  className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 rounded-lg bg-white dark:bg-slate-900"
                />
              </div>
            </div>

            {/* Tags */}
            <div>
              <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">
                Tags (comma-separated)
              </label>
              <input
                type="text"
                value={formData.tags}
                onChange={(e) =>
                  setFormData({ ...formData, tags: e.target.value })
                }
                placeholder="urgent, property, appeal"
                className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 rounded-lg bg-white dark:bg-slate-900"
              />
            </div>

            {/* Buttons */}
            <div className="flex justify-end gap-3 pt-4">
              <Button
                type="button"
                variant="outline"
                onClick={onClose}
                disabled={isLoading}
              >
                Cancel
              </Button>
              <Button type="submit" disabled={isLoading}>
                {isLoading ? "Creating..." : "Create Case"}
              </Button>
            </div>
          </form>
        </div>
      </div>
    </div>
  );
}
