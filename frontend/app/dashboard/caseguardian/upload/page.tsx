"use client";

import { useState, useCallback, useEffect } from "react";
import Link from "next/link";
import {
  Upload,
  FileText,
  Calendar,
  Clock,
  AlertTriangle,
  CheckCircle,
  X,
  ArrowRight,
  Loader2,
  RefreshCw,
  Send,
  Bell,
  Mail,
  MessageSquare,
  ChevronRight,
  File,
  Image,
  Scale,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { useToast } from "@/lib/use-toast";
import { apiRequest, getAccessToken, caseChatAPI } from "@/lib/api";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

interface ExtractedData {
  case_title: string | null;
  case_number: string | null;
  court_name: string | null;
  petitioner: string | null;
  respondent: string | null;
  phone_numbers?: string[];
  order_date: string | null;
  next_hearing_date: string | null;
  orders_directions: string | null;
  extracted_text_preview: string | null;
}

interface DeadlineToCreate {
  date: string;
  type: string;
  description: string;
  priority: string;
}

interface MatchedCase {
  id: string;
  title: string;
  case_number: string;
  court_name: string;
}

interface ProcessingResult {
  success: boolean;
  document_type: string;
  case_matched: boolean;
  matched_cases: MatchedCase[];
  extracted_data: ExtractedData;
  deadlines_to_create: DeadlineToCreate[];
  requires_confirmation: boolean;
  requires_client_phone?: boolean;
  phone_numbers_found?: number;
  confidence_score: number;
  warnings: string[];
  next_step: string;
}

interface UploadedFile {
  file: File;
  preview: string;
  status: "pending" | "processing" | "success" | "confirmed" | "error";
  result?: ProcessingResult;
  error?: string;
  showConfirmation?: boolean;
}

export default function DocumentUploadPage() {
  const [files, setFiles] = useState<UploadedFile[]>([]);
  const [caseId, setCaseId] = useState<string>("");
  const [autoCreateDeadlines, setAutoCreateDeadlines] = useState(false); // Changed to false
  const [notifyTelegram, setNotifyTelegram] = useState(true);
  const [notifyEmail, setNotifyEmail] = useState(true);
  const [clientPhone, setClientPhone] = useState<string>("");
  const [isDragging, setIsDragging] = useState(false);
  const [allCases, setAllCases] = useState<MatchedCase[]>([]);
  const { toast } = useToast();

  useEffect(() => {
    fetchAllCases();
  }, []);

  const fetchAllCases = async () => {
    try {
      const data = await caseChatAPI.list();
      const casesList = Array.isArray(data) ? data : data.items || [];
      setAllCases(casesList.map((c: any) => ({
        id: c.id,
        title: c.title,
        case_number: c.case_number || "",
        court_name: c.court_name || ""
      })));
    } catch (error) {
      console.error("Failed to load cases:", error);
    }
  };

  const handleDragOver = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(true);
  }, []);

  const handleDragLeave = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(false);
  }, []);

  const handleDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(false);
    
    const droppedFiles = Array.from(e.dataTransfer.files).filter(
      (file) =>
        file.type === "application/pdf" ||
        file.type.startsWith("image/")
    );

    addFiles(droppedFiles);
  }, []);

  const handleFileSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files) {
      const selectedFiles = Array.from(e.target.files);
      addFiles(selectedFiles);
    }
  };

  const addFiles = (newFiles: File[]) => {
    const uploadedFiles: UploadedFile[] = newFiles.map((file) => ({
      file,
      preview: file.type.startsWith("image/")
        ? URL.createObjectURL(file)
        : "/pdf-icon.png",
      status: "pending",
    }));

    setFiles((prev) => [...prev, ...uploadedFiles]);
  };

  const removeFile = (index: number) => {
    setFiles((prev) => prev.filter((_, i) => i !== index));
  };

  const processFile = async (fileIndex: number) => {
    const uploadedFile = files[fileIndex];
    
    // Update status to processing
    setFiles((prev) =>
      prev.map((f, i) =>
        i === fileIndex ? { ...f, status: "processing" as const } : f
      )
    );

    try {
      const formData = new FormData();
      formData.append("file", uploadedFile.file);
      if (caseId) formData.append("case_id", caseId);
      formData.append("auto_create_deadlines", String(autoCreateDeadlines));
      formData.append("notify_telegram", String(notifyTelegram));
      formData.append("notify_email", String(notifyEmail));

      const token = getAccessToken();
      const response = await fetch(
        `${API_URL}/api/v1/caseguardian/upload-document`,
        {
          method: "POST",
          headers: {
            Authorization: `Bearer ${token}`,
          },
          body: formData,
        }
      );

      if (!response.ok) {
        const errorData = await response.json().catch(() => ({}));
        throw new Error(errorData.detail || "Failed to process document");
      }

      const result: ProcessingResult = await response.json();

      setFiles((prev) =>
        prev.map((f, i) =>
          i === fileIndex
            ? { ...f, status: "success" as const, result, showConfirmation: result.requires_confirmation }
            : f
        )
      );

      if (result.requires_confirmation) {
        toast({
          title: "Review Extracted Data",
          description: "Please review and confirm the extracted information before creating case/deadlines",
        });
      } else {
        toast({
          title: "Document Processed",
          description: `Extracted ${result.deadlines_to_create?.length || 0} deadlines`,
        });
      }
    } catch (error) {
      const message = error instanceof Error ? error.message : "Processing failed";
      
      setFiles((prev) =>
        prev.map((f, i) =>
          i === fileIndex
            ? { ...f, status: "error" as const, error: message }
            : f
        )
      );

      toast({
        title: "Processing Failed",
        description: message,
        variant: "destructive",
      });
    }
  };

  const confirmAndCreate = async (fileIndex: number) => {
    const uploadedFile = files[fileIndex];
    if (!uploadedFile.result) return;

    // Validate client phone if required
    const phoneNumbers = uploadedFile.result.extracted_data.phone_numbers || [];
    if (uploadedFile.result.requires_client_phone && !clientPhone && phoneNumbers.length === 0) {
      toast({
        title: "Client Phone Required",
        description: "Please enter client's phone number for SMS deadline notifications",
        variant: "destructive",
      });
      return;
    }

    try {
      const token = getAccessToken();
      
      // Determine if we need to create new case or link to existing
      const selectedCaseId = uploadedFile.result.matched_cases?.[0]?.id || null;
      const createNewCase = !selectedCaseId;

      const payload = {
        case_data: uploadedFile.result.extracted_data,
        deadlines: uploadedFile.result.deadlines_to_create,
        case_id: selectedCaseId,
        create_new_case: createNewCase,
        client_phone: clientPhone || phoneNumbers[0] || null,
        notify_telegram: notifyTelegram,
        notify_email: notifyEmail,
      };

      const response = await fetch(
        `${API_URL}/api/v1/caseguardian/confirm-and-create`,
        {
          method: "POST",
          headers: {
            Authorization: `Bearer ${token}`,
            "Content-Type": "application/json",
          },
          body: JSON.stringify(payload),
        }
      );

      if (!response.ok) {
        const errorData = await response.json().catch(() => ({}));
        throw new Error(errorData.detail || "Failed to create case/deadlines");
      }

      const result = await response.json();

      // Hide confirmation dialog
      setFiles((prev) =>
        prev.map((f, i) =>
          i === fileIndex ? { ...f, showConfirmation: false } : f
        )
      );

      toast({
        title: "Success!",
        description: `Created ${createNewCase ? 'new case and' : ''} ${result.deadlines_created || 0} deadlines with notifications`,
      });

      // Refresh cases list if available
      await fetchAllCases();
      
    } catch (error) {
      const message = error instanceof Error ? error.message : "Failed to create";
      toast({
        title: "Creation Failed",
        description: message,
        variant: "destructive",
      });
    }
  };

  const processAllFiles = async () => {
    const pendingFiles = files.filter((f) => f.status === "pending");
    for (let i = 0; i < files.length; i++) {
      if (files[i].status === "pending") {
        await processFile(i);
      }
    }
  };

  const formatDate = (dateStr: string) => {
    try {
      return new Date(dateStr).toLocaleDateString("en-IN", {
        day: "2-digit",
        month: "short",
        year: "numeric",
      });
    } catch {
      return dateStr;
    }
  };

  const getUrgencyColor = (urgency: number) => {
    if (urgency >= 4) return "text-red-600 bg-red-50 border-red-200";
    if (urgency >= 3) return "text-orange-600 bg-orange-50 border-orange-200";
    if (urgency >= 2) return "text-yellow-600 bg-yellow-50 border-yellow-200";
    return "text-green-600 bg-green-50 border-green-200";
  };

  const getTypeIcon = (type: string) => {
    if (type.includes("hearing")) return <Scale className="h-4 w-4" />;
    if (type.includes("filing") || type.includes("reply"))
      return <FileText className="h-4 w-4" />;
    return <Calendar className="h-4 w-4" />;
  };

  return (
    <div className="p-6 max-w-6xl mx-auto">
      {/* Header */}
      <div className="flex items-center justify-between mb-8">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">
            Upload Court Orders
          </h1>
          <p className="text-slate-600 dark:text-slate-400 mt-1">
            AI extracts all dates: hearings, deadlines, limitation periods
          </p>
        </div>
        <Link href="/dashboard/caseguardian">
          <Button variant="outline" size="sm">
            <ArrowRight className="h-4 w-4 mr-2" />
            Back to Dashboard
          </Button>
        </Link>
      </div>

      {/* Upload Zone */}
      <div
        className={`border-2 border-dashed rounded-xl p-8 mb-8 transition-all ${
          isDragging
            ? "border-primary bg-primary/5"
            : "border-slate-200 dark:border-slate-700"
        }`}
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
        onDrop={handleDrop}
      >
        <div className="text-center">
          <Upload className="h-12 w-12 mx-auto text-slate-400 mb-4" />
          <h3 className="text-lg font-semibold mb-2">
            Drop court orders or legal notices here
          </h3>
          <p className="text-slate-500 mb-4">
            Supports PDF and images (JPG, PNG)
          </p>
          <label>
            <input
              type="file"
              className="hidden"
              multiple
              accept="application/pdf,image/*"
              onChange={handleFileSelect}
            />
            <Button variant="outline" asChild>
              <span className="cursor-pointer">
                <File className="h-4 w-4 mr-2" />
                Browse Files
              </span>
            </Button>
          </label>
        </div>
      </div>

      {/* Options */}
      <div className="bg-white dark:bg-slate-800 rounded-xl border p-4 mb-8">
        <h3 className="font-semibold mb-4">Processing Options</h3>
        <div className="grid md:grid-cols-2 lg:grid-cols-4 gap-4">
          <div>
            <label className="block text-sm text-slate-600 dark:text-slate-400 mb-1">
              Link to Case (optional)
            </label>
            <input
              type="text"
              placeholder="Case ID or leave empty for auto-match"
              className="w-full px-3 py-2 border rounded-lg text-sm"
              value={caseId}
              onChange={(e) => setCaseId(e.target.value)}
            />
          </div>
          
          <div className="flex items-center space-x-2">
            <input
              type="checkbox"
              id="autoCreate"
              checked={autoCreateDeadlines}
              onChange={(e) => setAutoCreateDeadlines(e.target.checked)}
              className="rounded"
            />
            <label htmlFor="autoCreate" className="text-sm">
              Auto-create deadlines
            </label>
          </div>
          
          <div className="flex items-center space-x-2">
            <input
              type="checkbox"
              id="notifyTelegram"
              checked={notifyTelegram}
              onChange={(e) => setNotifyTelegram(e.target.checked)}
              className="rounded"
            />
            <label htmlFor="notifyTelegram" className="text-sm flex items-center">
              <MessageSquare className="h-4 w-4 mr-1 text-blue-500" />
              Notify Telegram
            </label>
          </div>
          
          <div className="flex items-center space-x-2">
            <input
              type="checkbox"
              id="notifyEmail"
              checked={notifyEmail}
              onChange={(e) => setNotifyEmail(e.target.checked)}
              className="rounded"
            />
            <label htmlFor="notifyEmail" className="text-sm flex items-center">
              <Mail className="h-4 w-4 mr-1 text-red-500" />
              Notify Email
            </label>
          </div>
        </div>
      </div>

      {/* Process All Button */}
      {files.some((f) => f.status === "pending") && (
        <div className="mb-6">
          <Button onClick={processAllFiles} className="w-full">
            <Send className="h-4 w-4 mr-2" />
            Process All Documents ({files.filter((f) => f.status === "pending").length})
          </Button>
        </div>
      )}

      {/* File List */}
      {files.length > 0 && (
        <div className="space-y-4">
          <h3 className="font-semibold text-lg">Uploaded Documents</h3>
          
          {files.map((uploadedFile, index) => (
            <div
              key={index}
              className="bg-white dark:bg-slate-800 rounded-xl border overflow-hidden"
            >
              {/* File Header */}
              <div className="flex items-center justify-between p-4 border-b">
                <div className="flex items-center space-x-3">
                  {uploadedFile.file.type.startsWith("image/") ? (
                    <Image className="h-8 w-8 text-slate-400" />
                  ) : (
                    <FileText className="h-8 w-8 text-red-500" />
                  )}
                  <div>
                    <p className="font-medium">{uploadedFile.file.name}</p>
                    <p className="text-sm text-slate-500">
                      {(uploadedFile.file.size / 1024 / 1024).toFixed(2)} MB
                    </p>
                  </div>
                </div>
                
                <div className="flex items-center space-x-2">
                  {uploadedFile.status === "pending" && (
                    <Button
                      size="sm"
                      onClick={() => processFile(index)}
                    >
                      Process
                    </Button>
                  )}
                  
                  {uploadedFile.status === "processing" && (
                    <span className="flex items-center text-blue-600">
                      <Loader2 className="h-4 w-4 mr-2 animate-spin" />
                      Processing...
                    </span>
                  )}
                  
                  {uploadedFile.status === "success" && (
                    <span className="flex items-center text-green-600">
                      <CheckCircle className="h-4 w-4 mr-2" />
                      Processed
                    </span>
                  )}
                  
                  {uploadedFile.status === "error" && (
                    <span className="flex items-center text-red-600">
                      <AlertTriangle className="h-4 w-4 mr-2" />
                      Failed
                    </span>
                  )}
                  
                  <button
                    onClick={() => removeFile(index)}
                    className="p-1 hover:bg-slate-100 rounded"
                  >
                    <X className="h-4 w-4" />
                  </button>
                </div>
              </div>

              {/* Confirmation Dialog - New Enhanced Workflow */}
              {uploadedFile.status === "success" && uploadedFile.showConfirmation && uploadedFile.result && (
                <div className="p-4 border-t bg-blue-50 dark:bg-blue-900/10">
                  <div className="flex items-center justify-between mb-4">
                    <h3 className="text-lg font-semibold flex items-center text-blue-900 dark:text-blue-100">
                      <AlertTriangle className="h-5 w-5 mr-2 text-blue-600" />
                      Review Extracted Information
                    </h3>
                    <span className="text-xs px-3 py-1 bg-blue-600 text-white rounded-full">
                      {uploadedFile.result.next_step || 'Confirm Required'}
                    </span>
                  </div>

                  {/* Extracted Case Details */}
                  {uploadedFile.result.extracted_data && (
                    <div className="bg-white dark:bg-slate-800 rounded-lg p-4 mb-4 border-2 border-blue-200">
                      <h4 className="font-semibold mb-3 flex items-center">
                        <Scale className="h-4 w-4 mr-2 text-purple-600" />
                        Case Information
                      </h4>
                      <div className="grid md:grid-cols-2 gap-3">
                        <div>
                          <label className="text-xs text-slate-500">Case Title</label>
                          <input
                            type="text"
                            value={uploadedFile.result.extracted_data.case_title || ''}
                            className="w-full p-2 border rounded mt-1 text-sm"
                            readOnly
                          />
                        </div>
                        <div>
                          <label className="text-xs text-slate-500">Case Number</label>
                          <input
                            type="text"
                            value={uploadedFile.result.extracted_data.case_number || 'Not found'}
                            className="w-full p-2 border rounded mt-1 text-sm"
                            readOnly
                          />
                        </div>
                        <div>
                          <label className="text-xs text-slate-500">Court Name</label>
                          <input
                            type="text"
                            value={uploadedFile.result.extracted_data.court_name || ''}
                            className="w-full p-2 border rounded mt-1 text-sm"
                            readOnly
                          />
                        </div>
                        <div>
                          <label className="text-xs text-slate-500">Petitioner</label>
                          <input
                            type="text"
                            value={uploadedFile.result.extracted_data.petitioner || ''}
                            className="w-full p-2 border rounded mt-1 text-sm"
                            readOnly
                          />
                        </div>
                        <div>
                          <label className="text-xs text-slate-500">Respondent</label>
                          <input
                            type="text"
                            value={uploadedFile.result.extracted_data.respondent || ''}
                            className="w-full p-2 border rounded mt-1 text-sm"
                            readOnly
                          />
                        </div>
                        <div>
                          <label className="text-xs text-slate-500">Order Date</label>
                          <input
                            type="text"
                            value={uploadedFile.result.extracted_data.order_date || 'Not found'}
                            className="w-full p-2 border rounded mt-1 text-sm"
                            readOnly
                          />
                        </div>
                      </div>

                      {/* Phone Numbers Display */}
                      {uploadedFile.result.extracted_data.phone_numbers && uploadedFile.result.extracted_data.phone_numbers.length > 0 && (
                        <div className="mt-3 p-3 bg-green-50 dark:bg-green-900/20 border border-green-200 rounded">
                          <label className="text-xs text-green-700 dark:text-green-300 font-semibold flex items-center">
                            <MessageSquare className="h-3 w-3 mr-1" />
                            Phone Numbers Found ({uploadedFile.result.extracted_data.phone_numbers.length})
                          </label>
                          <div className="flex flex-wrap gap-2 mt-2">
                            {uploadedFile.result.extracted_data.phone_numbers.map((phone, idx) => (
                              <span key={idx} className="px-3 py-1 bg-green-600 text-white text-sm rounded-full">
                                📱 +91 {phone}
                              </span>
                            ))}
                          </div>
                          <p className="text-xs text-green-700 dark:text-green-300 mt-2">
                            ✓ SMS deadline notifications will be sent to this number
                          </p>
                        </div>
                      )}

                      {/* Client Phone Input (Mandatory when not found) */}
                      {uploadedFile.result.requires_client_phone && (
                        <div className="mt-3 p-4 bg-orange-50 dark:bg-orange-900/20 border-2 border-orange-300 rounded-lg">
                          <label className="text-sm font-semibold text-orange-800 dark:text-orange-300 flex items-center mb-2">
                            <AlertTriangle className="h-4 w-4 mr-2" />
                            Client Phone Number (*Required for SMS Alerts)
                          </label>
                          <input
                            type="tel"
                            placeholder="Enter 10-digit mobile number (e.g., 9036165603)"
                            value={clientPhone}
                            onChange={(e) => setClientPhone(e.target.value.replace(/\D/g, '').slice(0, 10))}
                            className="w-full p-3 border-2 border-orange-300 rounded-lg text-sm focus:ring-2 focus:ring-orange-500"
                            maxLength={10}
                            pattern="[6-9][0-9]{9}"
                          />
                          <p className="text-xs text-orange-700 dark:text-orange-300 mt-2">
                            ⚠️ No phone number found in document. Client's mobile number is required to send SMS deadline reminders.
                          </p>
                        </div>
                      )}

                      {uploadedFile.result.extracted_data.orders_directions && (
                        <div className="mt-3">
                          <label className="text-xs text-slate-500">Orders & Directions</label>
                          <textarea
                            value={uploadedFile.result.extracted_data.orders_directions}
                            className="w-full p-2 border rounded mt-1 text-sm"
                            rows={3}
                            readOnly
                          />
                        </div>
                      )}
                    </div>
                  )}

                  {/* Matched Existing Cases */}
                  {uploadedFile.result.matched_cases && uploadedFile.result.matched_cases.length > 0 && (
                    <div className="bg-green-50 dark:bg-green-900/20 rounded-lg p-4 mb-4 border border-green-200">
                      <h4 className="font-semibold mb-3 flex items-center text-green-800 dark:text-green-300">
                        <CheckCircle className="h-4 w-4 mr-2" />
                        Matched Existing Cases ({uploadedFile.result.matched_cases.length})
                      </h4>
                      <div className="space-y-2">
                        {uploadedFile.result.matched_cases.map((matchedCase) => (
                          <div key={matchedCase.id} className="bg-white dark:bg-slate-800 p-3 rounded border">
                            <p className="font-medium">{matchedCase.case_title}</p>
                            <p className="text-sm text-slate-600">
                              Case Number: {matchedCase.case_number || 'N/A'}
                            </p>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  {/* SMS Notification Schedule */}
                  {uploadedFile.result.deadlines_to_create && uploadedFile.result.deadlines_to_create.length > 0 && 
                   (uploadedFile.result.extracted_data.phone_numbers?.length || clientPhone) && (
                    <div className="bg-gradient-to-r from-blue-50 to-purple-50 dark:from-blue-900/20 dark:to-purple-900/20 rounded-lg p-4 mb-4 border-2 border-blue-300">
                      <h4 className="font-semibold mb-3 flex items-center text-blue-900 dark:text-blue-100">
                        <MessageSquare className="h-5 w-5 mr-2 text-blue-600" />
                        SMS Deadline Notifications Schedule
                      </h4>
                      <div className="bg-white dark:bg-slate-800 rounded p-3 mb-3">
                        <p className="text-sm font-medium mb-2">📱 Recipient: +91 {clientPhone || uploadedFile.result.extracted_data.phone_numbers?.[0]}</p>
                        <div className="space-y-2">
                          {uploadedFile.result.deadlines_to_create.map((deadline, idx) => {
                            const deadlineDate = new Date(deadline.date);
                            const reminderDates = [
                              new Date(deadlineDate.getTime() - 7 * 24 * 60 * 60 * 1000), // 7 days before
                              new Date(deadlineDate.getTime() - 3 * 24 * 60 * 60 * 1000), // 3 days before
                              new Date(deadlineDate.getTime() - 1 * 24 * 60 * 60 * 1000), // 1 day before
                            ];
                            return (
                              <div key={idx} className="text-sm p-2 bg-blue-50 dark:bg-blue-900/30 rounded">
                                <p className="font-medium text-blue-900 dark:text-blue-100">{deadline.description}</p>
                                <p className="text-xs text-slate-600 dark:text-slate-400 mt-1">
                                  SMS reminders will be sent on:
                                  <span className="ml-2 font-mono">
                                    {reminderDates.map(d => d.toLocaleDateString('en-IN', { day: '2-digit', month: 'short' })).join(', ')}
                                  </span>
                                </p>
                              </div>
                            );
                          })}
                        </div>
                      </div>
                      <p className="text-xs text-blue-700 dark:text-blue-300 flex items-center">
                        <Clock className="h-3 w-3 mr-1" />
                        SMS will be sent at 10:00 AM IST on each reminder date
                      </p>
                    </div>
                  )}

                  {/* Extracted Deadlines */}
                  {uploadedFile.result.deadlines_to_create && uploadedFile.result.deadlines_to_create.length > 0 && (
                    <div className="bg-white dark:bg-slate-800 rounded-lg p-4 mb-4 border-2 border-orange-200">
                      <h4 className="font-semibold mb-3 flex items-center">
                        <Calendar className="h-4 w-4 mr-2 text-orange-600" />
                        Deadlines to Create ({uploadedFile.result.deadlines_to_create.length})
                      </h4>
                      <div className="space-y-2">
                        {uploadedFile.result.deadlines_to_create.map((deadline, idx) => (
                          <div
                            key={idx}
                            className={`p-3 rounded-lg border-l-4 ${
                              deadline.priority === 'critical'
                                ? 'border-red-500 bg-red-50 dark:bg-red-900/20'
                                : deadline.priority === 'high'
                                ? 'border-orange-500 bg-orange-50 dark:bg-orange-900/20'
                                : 'border-blue-500 bg-blue-50 dark:bg-blue-900/20'
                            }`}
                          >
                            <div className="flex items-start justify-between">
                              <div className="flex-1">
                                <div className="flex items-center gap-2">
                                  <span className="font-medium">{deadline.type.replace(/_/g, ' ').toUpperCase()}</span>
                                  <span className={`text-xs px-2 py-0.5 rounded ${
                                    deadline.priority === 'critical'
                                      ? 'bg-red-600 text-white'
                                      : deadline.priority === 'high'
                                      ? 'bg-orange-600 text-white'
                                      : 'bg-blue-600 text-white'
                                  }`}>
                                    {deadline.priority}
                                  </span>
                                </div>
                                <p className="text-sm mt-1">{deadline.description}</p>
                                <p className="text-xs text-slate-500 mt-1">
                                  📅 Date: {formatDate(deadline.date)}
                                </p>
                              </div>
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  {/* Action Buttons */}
                  <div className="flex items-center justify-between pt-4 border-t">
                    <div className="text-sm text-slate-600">
                      <p>✓ AI extracted all information</p>
                      <p className="text-xs mt-1">Review details and confirm to create case & deadlines</p>
                    </div>
                    <div className="flex gap-2">
                      <Button
                        variant="outline"
                        size="sm"
                        onClick={() => {
                          const newFiles = [...files];
                          newFiles[index].showConfirmation = false;
                          setFiles(newFiles);
                        }}
                      >
                        Cancel
                      </Button>
                      <Button
                        size="sm"
                        className="bg-green-600 hover:bg-green-700"
                        onClick={() => confirmAndCreate(index)}
                      >
                        <CheckCircle className="h-4 w-4 mr-2" />
                        Confirm & Create
                      </Button>
                    </div>
                  </div>
                </div>
              )}

              {/* Old Success Display (for non-confirmation results) */}
              {uploadedFile.status === "success" && !uploadedFile.showConfirmation && uploadedFile.result && (
                <div className="p-4 bg-green-50 dark:bg-green-900/20">
                  <p className="text-green-800 dark:text-green-300 flex items-center">
                    <CheckCircle className="h-4 w-4 mr-2" />
                    Processing completed successfully
                  </p>
                </div>
              )}

              {/* Error */}
              {uploadedFile.status === "error" && (
                <div className="p-4 bg-red-50 dark:bg-red-900/20">
                  <p className="text-red-600 dark:text-red-400">
                    {uploadedFile.error || "Failed to process document"}
                  </p>
                  <Button
                    size="sm"
                    variant="outline"
                    className="mt-2"
                    onClick={() => processFile(index)}
                  >
                    <RefreshCw className="h-4 w-4 mr-2" />
                    Retry
                  </Button>
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      {/* Empty State */}
      {files.length === 0 && (
        <div className="text-center py-12 text-slate-500">
          <FileText className="h-16 w-16 mx-auto mb-4 opacity-20" />
          <p>No documents uploaded yet</p>
          <p className="text-sm">
            Upload court orders or legal notices to extract dates and deadlines
          </p>
        </div>
      )}

      {/* How it Works */}
      <div className="mt-12 bg-slate-50 dark:bg-slate-800/50 rounded-xl p-6">
        <h3 className="font-semibold mb-4">How CaseGuardian Works</h3>
        <div className="grid md:grid-cols-4 gap-4">
          <div className="text-center">
            <div className="w-12 h-12 bg-blue-100 dark:bg-blue-900/50 rounded-full flex items-center justify-center mx-auto mb-3">
              <Upload className="h-6 w-6 text-blue-600" />
            </div>
            <h4 className="font-medium">1. Upload</h4>
            <p className="text-sm text-slate-500">
              Court order or legal notice (PDF/image)
            </p>
          </div>
          <div className="text-center">
            <div className="w-12 h-12 bg-purple-100 dark:bg-purple-900/50 rounded-full flex items-center justify-center mx-auto mb-3">
              <Scale className="h-6 w-6 text-purple-600" />
            </div>
            <h4 className="font-medium">2. AI Extracts</h4>
            <p className="text-sm text-slate-500">
              All dates: hearings, deadlines, limitation periods
            </p>
          </div>
          <div className="text-center">
            <div className="w-12 h-12 bg-green-100 dark:bg-green-900/50 rounded-full flex items-center justify-center mx-auto mb-3">
              <Calendar className="h-6 w-6 text-green-600" />
            </div>
            <h4 className="font-medium">3. Auto-Create</h4>
            <p className="text-sm text-slate-500">
              Calendar entries + reminders (Telegram, Email)
            </p>
          </div>
          <div className="text-center">
            <div className="w-12 h-12 bg-orange-100 dark:bg-orange-900/50 rounded-full flex items-center justify-center mx-auto mb-3">
              <Bell className="h-6 w-6 text-orange-600" />
            </div>
            <h4 className="font-medium">4. Never Miss</h4>
            <p className="text-sm text-slate-500">
              Get reminders before every deadline
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
