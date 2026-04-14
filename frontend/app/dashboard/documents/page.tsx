"use client";

import { useState, useEffect } from "react";
import Link from "next/link";
import {
  FileText,
  Upload,
  Search,
  Filter,
  MoreVertical,
  Eye,
  Download,
  Trash2,
  CheckCircle,
  Clock,
  AlertCircle,
  FolderOpen,
  File,
  FileImage,
  FileSpreadsheet,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { useToast } from "@/lib/use-toast";
import { documentsAPI, caseChatAPI } from "@/lib/api";

interface Document {
  id: string;
  case_id: string;
  file_name: string;
  file_path: string;
  file_size: number;
  extracted_text: string | null;
  processing_status: string;
  ai_summary: string | null;
  created_at: string;
}

interface CaseChat {
  id: string;
  title: string;
}

const STATUS_COLORS: Record<string, { bg: string; text: string; icon: any }> = {
  completed: { bg: "bg-green-100 dark:bg-green-900/30", text: "text-green-700 dark:text-green-400", icon: CheckCircle },
  processing: { bg: "bg-yellow-100 dark:bg-yellow-900/30", text: "text-yellow-700 dark:text-yellow-400", icon: Clock },
  pending: { bg: "bg-blue-100 dark:bg-blue-900/30", text: "text-blue-700 dark:text-blue-400", icon: Clock },
  failed: { bg: "bg-red-100 dark:bg-red-900/30", text: "text-red-700 dark:text-red-400", icon: AlertCircle },
};

const FILE_ICONS: Record<string, any> = {
  pdf: FileText,
  doc: FileText,
  docx: FileText,
  xls: FileSpreadsheet,
  xlsx: FileSpreadsheet,
  jpg: FileImage,
  jpeg: FileImage,
  png: FileImage,
  default: File,
};

function getFileIcon(fileName: string) {
  const ext = fileName.split(".").pop()?.toLowerCase() || "";
  return FILE_ICONS[ext] || FILE_ICONS.default;
}

function formatFileSize(bytes: number): string {
  if (bytes === 0) return "0 B";
  const k = 1024;
  const sizes = ["B", "KB", "MB", "GB"];
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + " " + sizes[i];
}

function formatDate(dateString: string): string {
  return new Date(dateString).toLocaleDateString("en-IN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
  });
}

export default function DocumentsPage() {
  const [documents, setDocuments] = useState<Document[]>([]);
  const [cases, setCases] = useState<CaseChat[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [searchQuery, setSearchQuery] = useState("");
  const [caseFilter, setCaseFilter] = useState<string>("");
  const [selectedDoc, setSelectedDoc] = useState<Document | null>(null);
  const { toast } = useToast();

  const fetchDocuments = async () => {
    try {
      setIsLoading(true);
      const params: any = {};
      if (caseFilter) params.case_id = caseFilter;
      const data = await documentsAPI.list(params);
      setDocuments(Array.isArray(data) ? data : []);
    } catch (error) {
      toast({
        title: "Error",
        description: "Failed to load documents",
        variant: "destructive",
      });
      setDocuments([]);
    } finally {
      setIsLoading(false);
    }
  };

  const fetchCases = async () => {
    try {
      const data = await caseChatAPI.list();
      setCases(Array.isArray(data) ? data : data.items || []);
    } catch (error) {
      console.error("Failed to load cases:", error);
    }
  };

  useEffect(() => {
    fetchDocuments();
    fetchCases();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [caseFilter]);

  const filteredDocs = documents.filter((doc) =>
    doc.file_name.toLowerCase().includes(searchQuery.toLowerCase())
  );

  const getCaseTitle = (caseId: string) => {
    const caseItem = cases.find((c) => c.id === caseId);
    return caseItem?.title || "Unknown Case";
  };

  return (
    <div className="p-6 max-w-7xl mx-auto">
      {/* Header */}
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">
            Documents
          </h1>
          <p className="text-slate-600 dark:text-slate-400">
            Manage all case documents in one place
          </p>
        </div>
        <Link href="/dashboard/cases">
          <Button>
            <Upload className="h-4 w-4 mr-2" />
            Upload via Case
          </Button>
        </Link>
      </div>

      {/* Filters */}
      <div className="flex flex-col sm:flex-row gap-4 mb-6">
        {/* Search */}
        <div className="relative flex-1">
          <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 h-4 w-4 text-slate-400" />
          <input
            type="text"
            placeholder="Search documents..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="w-full pl-10 pr-4 py-2 border border-slate-200 dark:border-slate-700 rounded-lg bg-white dark:bg-slate-800 focus:ring-2 focus:ring-blue-500"
          />
        </div>

        {/* Case Filter */}
        <select
          value={caseFilter}
          onChange={(e) => setCaseFilter(e.target.value)}
          className="px-4 py-2 border border-slate-200 dark:border-slate-700 rounded-lg bg-white dark:bg-slate-800"
        >
          <option value="">All Cases</option>
          {cases.map((c) => (
            <option key={c.id} value={c.id}>
              {c.title}
            </option>
          ))}
        </select>
      </div>

      {/* Document List */}
      {isLoading ? (
        <div className="space-y-4">
          {[1, 2, 3, 4, 5].map((i) => (
            <div
              key={i}
              className="bg-white dark:bg-slate-800 rounded-lg border border-slate-200 dark:border-slate-700 p-4 animate-pulse"
            >
              <div className="flex items-center gap-4">
                <div className="h-10 w-10 bg-slate-200 dark:bg-slate-700 rounded" />
                <div className="flex-1">
                  <div className="h-5 bg-slate-200 dark:bg-slate-700 rounded w-1/3 mb-2" />
                  <div className="h-4 bg-slate-200 dark:bg-slate-700 rounded w-1/4" />
                </div>
              </div>
            </div>
          ))}
        </div>
      ) : filteredDocs.length === 0 ? (
        <div className="text-center py-12 bg-white dark:bg-slate-800 rounded-lg border border-slate-200 dark:border-slate-700">
          <FolderOpen className="h-12 w-12 mx-auto text-slate-400 mb-4" />
          <h3 className="text-lg font-medium text-slate-900 dark:text-white mb-2">
            No documents yet
          </h3>
          <p className="text-slate-600 dark:text-slate-400 mb-4">
            Upload documents through your cases to get started
          </p>
          <Link href="/dashboard/cases">
            <Button>
              <Upload className="h-4 w-4 mr-2" />
              Go to Cases
            </Button>
          </Link>
        </div>
      ) : (
        <div className="space-y-3">
          {filteredDocs.map((doc) => {
            const FileIcon = getFileIcon(doc.file_name);
            const status = STATUS_COLORS[doc.processing_status] || STATUS_COLORS.pending;
            const StatusIcon = status.icon;

            return (
              <div
                key={doc.id}
                className="bg-white dark:bg-slate-800 rounded-lg border border-slate-200 dark:border-slate-700 p-4 hover:border-blue-500 transition-colors"
              >
                <div className="flex items-start gap-4">
                  {/* File Icon */}
                  <div className="p-2 bg-slate-100 dark:bg-slate-700 rounded-lg">
                    <FileIcon className="h-6 w-6 text-slate-600 dark:text-slate-400" />
                  </div>

                  {/* File Info */}
                  <div className="flex-1 min-w-0">
                    <div className="flex items-start justify-between">
                      <div>
                        <h3 className="font-medium text-slate-900 dark:text-white truncate">
                          {doc.file_name}
                        </h3>
                        <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">
                          Case: {getCaseTitle(doc.case_id)}
                        </p>
                      </div>
                      
                      {/* Status Badge */}
                      <span
                        className={`flex items-center gap-1 px-2 py-1 rounded-full text-xs font-medium ${status.bg} ${status.text}`}
                      >
                        <StatusIcon className="h-3 w-3" />
                        {doc.processing_status}
                      </span>
                    </div>

                    {/* AI Summary */}
                    {doc.ai_summary && (
                      <p className="text-sm text-slate-600 dark:text-slate-400 mt-2 line-clamp-2">
                        {doc.ai_summary}
                      </p>
                    )}

                    {/* Meta Info */}
                    <div className="flex items-center gap-4 mt-3 text-xs text-slate-500 dark:text-slate-400">
                      <span>{formatFileSize(doc.file_size)}</span>
                      <span>•</span>
                      <span>{formatDate(doc.created_at)}</span>
                    </div>
                  </div>

                  {/* Actions */}
                  <div className="flex items-center gap-2">
                    <button
                      onClick={() => setSelectedDoc(doc)}
                      className="p-2 hover:bg-slate-100 dark:hover:bg-slate-700 rounded-lg"
                      title="View Details"
                    >
                      <Eye className="h-4 w-4 text-slate-600 dark:text-slate-400" />
                    </button>
                    <button
                      className="p-2 hover:bg-slate-100 dark:hover:bg-slate-700 rounded-lg"
                      title="Download"
                    >
                      <Download className="h-4 w-4 text-slate-600 dark:text-slate-400" />
                    </button>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Document Preview Modal */}
      {selectedDoc && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4">
          <div className="bg-white dark:bg-slate-800 rounded-lg max-w-2xl w-full max-h-[80vh] overflow-y-auto">
            <div className="p-6">
              <div className="flex items-start justify-between mb-4">
                <h2 className="text-xl font-bold text-slate-900 dark:text-white">
                  {selectedDoc.file_name}
                </h2>
                <button
                  onClick={() => setSelectedDoc(null)}
                  className="text-slate-500 hover:text-slate-700"
                >
                  ✕
                </button>
              </div>

              <div className="space-y-4">
                <div>
                  <h3 className="text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">
                    Case
                  </h3>
                  <p className="text-slate-600 dark:text-slate-400">
                    {getCaseTitle(selectedDoc.case_id)}
                  </p>
                </div>

                <div>
                  <h3 className="text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">
                    Processing Status
                  </h3>
                  <p className="text-slate-600 dark:text-slate-400 capitalize">
                    {selectedDoc.processing_status}
                  </p>
                </div>

                {selectedDoc.ai_summary && (
                  <div>
                    <h3 className="text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">
                      AI Summary
                    </h3>
                    <p className="text-slate-600 dark:text-slate-400">
                      {selectedDoc.ai_summary}
                    </p>
                  </div>
                )}

                {selectedDoc.extracted_text && (
                  <div>
                    <h3 className="text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">
                      Extracted Text Preview
                    </h3>
                    <pre className="text-sm text-slate-600 dark:text-slate-400 bg-slate-100 dark:bg-slate-900 p-3 rounded-lg whitespace-pre-wrap">
                      {selectedDoc.extracted_text}
                    </pre>
                  </div>
                )}

                <div className="flex items-center gap-2 pt-4 border-t border-slate-200 dark:border-slate-700">
                  <span className="text-sm text-slate-500">
                    Size: {formatFileSize(selectedDoc.file_size)}
                  </span>
                  <span className="text-slate-300">•</span>
                  <span className="text-sm text-slate-500">
                    Uploaded: {formatDate(selectedDoc.created_at)}
                  </span>
                </div>
              </div>

              <div className="flex justify-end gap-3 mt-6">
                <Button variant="outline" onClick={() => setSelectedDoc(null)}>
                  Close
                </Button>
                <Link href={`/dashboard/cases/${selectedDoc.case_id}`}>
                  <Button>View Case</Button>
                </Link>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
