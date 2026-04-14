"use client";

import { useState, useEffect, useRef, useCallback } from "react";
import { useParams, useRouter } from "next/navigation";
import Link from "next/link";
import {
  ArrowLeft,
  Send,
  Upload,
  FileText,
  MessageSquare,
  Zap,
  AlertTriangle,
  Loader2,
  Copy,
  CheckCircle,
  XCircle,
  Clock,
  Calendar,
  Users,
  Building2,
  Scale,
  MoreVertical,
  Paperclip,
  Sparkles,
  Shield,
  Target,
  TrendingUp,
  RefreshCw,
  Download,
  Eye,
  Trash2,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { useToast } from "@/lib/use-toast";
import { caseChatAPI } from "@/lib/api";
import ReactMarkdown from "react-markdown";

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
}

interface ChatMessage {
  id: string;
  role: string;
  message_type: string;
  content: string;
  citations: { citations: any[] } | null;
  confidence: number | null;
  sources_used: string[] | null;
  tokens_used: number | null;
  processing_time_ms: number | null;
  model_used: string | null;
  user_id: string | null;
  created_at: string;
}

interface CaseDocument {
  id: string;
  file_name: string;
  file_size: number;
  mime_type: string;
  document_type: string | null;
  document_date: string | null;
  uploaded_via: string;
  processing_status: string;
  ai_summary: string | null;
  ai_document_type: string | null;
  ai_relevance_score: number | null;
  created_at: string;
}

const QUICK_ACTIONS = [
  {
    label: "Generate Strategy",
    icon: Target,
    action: "strategy",
    color: "bg-blue-500 hover:bg-blue-600",
  },
  {
    label: "Critical Situation",
    icon: AlertTriangle,
    action: "critical",
    color: "bg-red-500 hover:bg-red-600",
  },
  {
    label: "Analyze Strengths",
    icon: TrendingUp,
    action: "analyze",
    color: "bg-green-500 hover:bg-green-600",
  },
  {
    label: "Find Precedents",
    icon: Scale,
    action: "precedents",
    color: "bg-purple-500 hover:bg-purple-600",
  },
];

export default function CaseChatPage() {
  const params = useParams();
  const router = useRouter();
  const caseId = params.caseId as string;
  
  const [caseChat, setCaseChat] = useState<CaseChat | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [documents, setDocuments] = useState<CaseDocument[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [isSending, setIsSending] = useState(false);
  const [inputMessage, setInputMessage] = useState("");
  const [showDocuments, setShowDocuments] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [activeTab, setActiveTab] = useState<"chat" | "documents" | "summary">("chat");
  
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const { toast } = useToast();

  const fetchCaseData = async () => {
    try {
      setIsLoading(true);
      const [caseData, messagesData, documentsData] = await Promise.all([
        caseChatAPI.get(caseId),
        caseChatAPI.getMessages(caseId),
        caseChatAPI.getDocuments(caseId),
      ]);
      
      setCaseChat(caseData);
      setMessages(messagesData);
      setDocuments(documentsData);
    } catch (error: any) {
      toast({
        title: "Error",
        description: error.message || "Failed to load case",
        variant: "destructive",
      });
      router.push("/dashboard/cases");
    } finally {
      setIsLoading(false);
    }
  };

  // Fetch case data
  useEffect(() => {
    if (caseId) {
      fetchCaseData();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [caseId]);

  // Auto-scroll to bottom
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const handleSendMessage = async (e: React.FormEvent) => {
    e.preventDefault();
    
    if (!inputMessage.trim() || isSending) return;

    const messageContent = inputMessage.trim();
    setInputMessage("");
    setIsSending(true);

    // Optimistically add user message
    const tempUserMessage: ChatMessage = {
      id: `temp-${Date.now()}`,
      role: "user",
      message_type: "text",
      content: messageContent,
      citations: null,
      confidence: null,
      sources_used: null,
      tokens_used: null,
      processing_time_ms: null,
      model_used: null,
      user_id: "current",
      created_at: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, tempUserMessage]);

    try {
      const response = await caseChatAPI.sendMessage(caseId, messageContent);
      
      // Replace temp message and add AI response
      // Backend returns { user_message: {...}, ai_response: {...} }
      const aiMessage: ChatMessage = {
        id: response.ai_response?.id || `ai-${Date.now()}`,
        role: "assistant",
        message_type: "text",
        content: response.ai_response?.content || response.content || "No response from AI",
        citations: null,
        confidence: response.ai_response?.confidence || null,
        sources_used: null,
        tokens_used: null,
        processing_time_ms: null,
        model_used: response.ai_response?.model || null,
        user_id: null,
        created_at: new Date().toISOString(),
      };
      
      setMessages((prev) => [
        ...prev.filter((m) => m.id !== tempUserMessage.id),
        { ...tempUserMessage, id: response.user_message?.id || `user-${Date.now()}` },
        aiMessage,
      ]);
      
      // Refresh case data for updated counts
      const updatedCase = await caseChatAPI.get(caseId);
      setCaseChat(updatedCase);
    } catch (error: any) {
      toast({
        title: "Error",
        description: error.message || "Failed to send message",
        variant: "destructive",
      });
      // Remove optimistic message
      setMessages((prev) => prev.filter((m) => m.id !== tempUserMessage.id));
      setInputMessage(messageContent);
    } finally {
      setIsSending(false);
    }
  };

  const handleGenerateStrategy = async () => {
    setIsSending(true);
    try {
      const response = await caseChatAPI.generateStrategy(caseId);
      
      // Backend returns {strategy: string, strength_score: number}
      // Convert to message format for display
      const strategyMessage: ChatMessage = {
        id: `strategy-${Date.now()}`,
        role: "assistant",
        message_type: "strategy",
        content: response.strategy || response.content || "Strategy generation completed",
        citations: null,
        confidence: response.confidence || response.strength_score || 0.75,
        sources_used: null,
        tokens_used: null,
        processing_time_ms: null,
        model_used: "llama3.1:8b",
        user_id: null,
        created_at: new Date().toISOString(),
      };
      
      setMessages((prev) => [...prev, strategyMessage]);
      
      const updatedCase = await caseChatAPI.get(caseId);
      setCaseChat(updatedCase);
      
      toast({
        title: "Strategy Generated",
        description: "AI has analyzed your case and generated a winning strategy",
      });
    } catch (error: any) {
      toast({
        title: "Error",
        description: error.message || "Failed to generate strategy",
        variant: "destructive",
      });
    } finally {
      setIsSending(false);
    }
  };

  const handleCriticalSituation = async () => {
    const situation = prompt("Describe the critical situation (e.g., limitation expiring, urgent hearing):");
    if (!situation) return;

    setIsSending(true);
    try {
      const response = await caseChatAPI.handleCriticalSituation(caseId, situation);
      
      // Convert response to message format
      const criticalMessage: ChatMessage = {
        id: `critical-${Date.now()}`,
        role: "assistant",
        message_type: "critical",
        content: response.response || response.content || "Critical situation analyzed",
        citations: null,
        confidence: response.confidence || 0.9,
        sources_used: null,
        tokens_used: null,
        processing_time_ms: null,
        model_used: "llama3.1:8b",
        user_id: null,
        created_at: new Date().toISOString(),
      };
      
      setMessages((prev) => [...prev, criticalMessage]);
      
      toast({
        title: "Emergency Plan Generated",
        description: "AI has created an urgent action plan",
      });
    } catch (error: any) {
      toast({
        title: "Error",
        description: error.message || "Failed to handle critical situation",
        variant: "destructive",
      });
    } finally {
      setIsSending(false);
    }
  };

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = e.target.files;
    if (!files || files.length === 0) return;

    setIsUploading(true);
    
    try {
      for (const file of Array.from(files)) {
        await caseChatAPI.uploadDocument(caseId, file);
      }
      
      // Refresh documents
      const updatedDocs = await caseChatAPI.getDocuments(caseId);
      setDocuments(updatedDocs);
      
      const updatedCase = await caseChatAPI.get(caseId);
      setCaseChat(updatedCase);
      
      toast({
        title: "Documents Uploaded",
        description: `${files.length} document(s) uploaded and processing`,
      });
    } catch (error: any) {
      toast({
        title: "Upload Failed",
        description: error.message || "Failed to upload documents",
        variant: "destructive",
      });
    } finally {
      setIsUploading(false);
      if (fileInputRef.current) {
        fileInputRef.current.value = "";
      }
    }
  };

  const handleAnalyzeStrengths = async () => {
    setIsSending(true);
    try {
      const response = await caseChatAPI.sendMessage(
        caseId, 
        "Analyze the strengths and weaknesses of this case based on all available information and uploaded documents. Provide a detailed assessment."
      );
      
      const aiMessage: ChatMessage = {
        id: response.ai_response?.id || `analyze-${Date.now()}`,
        role: "assistant",
        message_type: "analysis",
        content: response.ai_response?.content || response.content || "Analysis completed",
        citations: null,
        confidence: response.ai_response?.confidence || 0.8,
        sources_used: null,
        tokens_used: null,
        processing_time_ms: null,
        model_used: response.ai_response?.model || "llama3.1:8b",
        user_id: null,
        created_at: new Date().toISOString(),
      };
      
      setMessages((prev) => [...prev, aiMessage]);
      
      toast({
        title: "Analysis Complete",
        description: "Case strengths and weaknesses analyzed",
      });
    } catch (error: any) {
      toast({
        title: "Error",
        description: error.message || "Failed to analyze case",
        variant: "destructive",
      });
    } finally {
      setIsSending(false);
    }
  };

  const handleFindPrecedents = async () => {
    setIsSending(true);
    try {
      const response = await caseChatAPI.sendMessage(
        caseId,
        "Find relevant legal precedents and case law that support our position in this case. Include case citations, court names, and key holdings."
      );
      
      const aiMessage: ChatMessage = {
        id: response.ai_response?.id || `precedents-${Date.now()}`,
        role: "assistant",
        message_type: "precedents",
        content: response.ai_response?.content || response.content || "Precedent search completed",
        citations: null,
        confidence: response.ai_response?.confidence || 0.8,
        sources_used: null,
        tokens_used: null,
        processing_time_ms: null,
        model_used: response.ai_response?.model || "llama3.1:8b",
        user_id: null,
        created_at: new Date().toISOString(),
      };
      
      setMessages((prev) => [...prev, aiMessage]);
      
      toast({
        title: "Precedents Found",
        description: "Relevant case law has been researched",
      });
    } catch (error: any) {
      toast({
        title: "Error",
        description: error.message || "Failed to find precedents",
        variant: "destructive",
      });
    } finally {
      setIsSending(false);
    }
  };

  const handleQuickAction = (action: string) => {
    switch (action) {
      case "strategy":
        handleGenerateStrategy();
        break;
      case "critical":
        handleCriticalSituation();
        break;
      case "analyze":
        handleAnalyzeStrengths();
        break;
      case "precedents":
        handleFindPrecedents();
        break;
    }
  };

  const copyToClipboard = (text: string) => {
    navigator.clipboard.writeText(text);
    toast({
      title: "Copied",
      description: "Content copied to clipboard",
    });
  };

  const formatFileSize = (bytes: number) => {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  };

  const getStatusIcon = (status: string) => {
    switch (status) {
      case "completed":
        return <CheckCircle className="h-4 w-4 text-green-500" />;
      case "processing":
        return <Loader2 className="h-4 w-4 text-blue-500 animate-spin" />;
      case "failed":
        return <XCircle className="h-4 w-4 text-red-500" />;
      default:
        return <Clock className="h-4 w-4 text-yellow-500" />;
    }
  };

  if (isLoading) {
    return (
      <div className="flex items-center justify-center h-[calc(100vh-8rem)]">
        <Loader2 className="h-8 w-8 animate-spin text-blue-500" />
      </div>
    );
  }

  if (!caseChat) {
    return (
      <div className="text-center py-12">
        <p className="text-slate-600 dark:text-slate-400">Case not found</p>
        <Link href="/dashboard/cases">
          <Button variant="outline" className="mt-4">
            <ArrowLeft className="h-4 w-4 mr-2" />
            Back to Cases
          </Button>
        </Link>
      </div>
    );
  }

  return (
    <div className="flex flex-col h-[calc(100vh-8rem)]">
      {/* Header */}
      <div className="flex-shrink-0 border-b border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 p-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-4">
            <Link href="/dashboard/cases">
              <Button variant="ghost" size="sm">
                <ArrowLeft className="h-4 w-4" />
              </Button>
            </Link>
            <div>
              <h1 className="text-xl font-bold text-slate-900 dark:text-white">
                {caseChat.title}
              </h1>
              <div className="flex items-center gap-4 text-sm text-slate-600 dark:text-slate-400">
                <span>{caseChat.case_number}</span>
                {caseChat.client_name && (
                  <>
                    <span>•</span>
                    <span className="flex items-center gap-1">
                      <Users className="h-3 w-3" />
                      {caseChat.client_name}
                    </span>
                  </>
                )}
                {caseChat.court_name && (
                  <>
                    <span>•</span>
                    <span className="flex items-center gap-1">
                      <Building2 className="h-3 w-3" />
                      {caseChat.court_name}
                    </span>
                  </>
                )}
              </div>
            </div>
          </div>
          
          <div className="flex items-center gap-2">
            {caseChat.ai_strength_score && (
              <div className="flex items-center gap-2 px-3 py-1 rounded-full bg-green-100 dark:bg-green-900 text-green-800 dark:text-green-200 text-sm">
                <TrendingUp className="h-4 w-4" />
                {Math.round(caseChat.ai_strength_score * 100)}% Strength
              </div>
            )}
            <span className="px-2 py-1 rounded-full text-xs font-medium bg-blue-100 dark:bg-blue-900 text-blue-800 dark:text-blue-200">
              {caseChat.status}
            </span>
          </div>
        </div>

        {/* Tabs */}
        <div className="flex gap-4 mt-4">
          <button
            onClick={() => setActiveTab("chat")}
            className={`flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium transition-colors ${
              activeTab === "chat"
                ? "bg-blue-100 dark:bg-blue-900 text-blue-700 dark:text-blue-300"
                : "text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-700"
            }`}
          >
            <MessageSquare className="h-4 w-4" />
            Chat ({caseChat.messages_count})
          </button>
          <button
            onClick={() => setActiveTab("documents")}
            className={`flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium transition-colors ${
              activeTab === "documents"
                ? "bg-blue-100 dark:bg-blue-900 text-blue-700 dark:text-blue-300"
                : "text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-700"
            }`}
          >
            <FileText className="h-4 w-4" />
            Documents ({caseChat.documents_count})
          </button>
          <button
            onClick={() => setActiveTab("summary")}
            className={`flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium transition-colors ${
              activeTab === "summary"
                ? "bg-blue-100 dark:bg-blue-900 text-blue-700 dark:text-blue-300"
                : "text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-700"
            }`}
          >
            <Sparkles className="h-4 w-4" />
            AI Summary
          </button>
        </div>
      </div>

      {/* Content Area */}
      <div className="flex-1 overflow-hidden">
        {/* Chat Tab */}
        {activeTab === "chat" && (
          <div className="flex flex-col h-full">
            {/* Quick Actions */}
            <div className="flex-shrink-0 p-4 border-b border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900">
              <div className="flex flex-wrap gap-2">
                {QUICK_ACTIONS.map((action) => (
                  <button
                    key={action.action}
                    onClick={() => handleQuickAction(action.action)}
                    disabled={isSending}
                    className={`flex items-center gap-2 px-3 py-2 rounded-lg text-white text-sm font-medium ${action.color} disabled:opacity-50`}
                  >
                    <action.icon className="h-4 w-4" />
                    {action.label}
                  </button>
                ))}
              </div>
            </div>

            {/* Messages */}
            <div className="flex-1 overflow-y-auto p-4 space-y-4">
              {messages.length === 0 ? (
                <div className="text-center py-12">
                  <MessageSquare className="h-12 w-12 mx-auto text-slate-400 mb-4" />
                  <h3 className="text-lg font-medium text-slate-900 dark:text-white mb-2">
                    Start your case analysis
                  </h3>
                  <p className="text-slate-600 dark:text-slate-400 mb-4">
                    Upload documents and ask questions about your case
                  </p>
                  <div className="flex justify-center gap-2">
                    <Button onClick={() => fileInputRef.current?.click()}>
                      <Upload className="h-4 w-4 mr-2" />
                      Upload Documents
                    </Button>
                    <Button variant="outline" onClick={handleGenerateStrategy}>
                      <Target className="h-4 w-4 mr-2" />
                      Generate Strategy
                    </Button>
                  </div>
                </div>
              ) : (
                messages.map((message) => (
                  <div
                    key={message.id}
                    className={`flex ${
                      message.role === "user" ? "justify-end" : "justify-start"
                    }`}
                  >
                    <div
                      className={`max-w-[80%] rounded-lg p-4 ${
                        message.role === "user"
                          ? "bg-blue-600 text-white"
                          : "bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700"
                      }`}
                    >
                      {/* Message Header for AI */}
                      {message.role === "assistant" && (
                        <div className="flex items-center justify-between mb-2">
                          <div className="flex items-center gap-2">
                            <Sparkles className="h-4 w-4 text-blue-500" />
                            <span className="text-sm font-medium text-slate-600 dark:text-slate-400">
                              LawGent AI
                            </span>
                            {message.confidence && (
                              <span className="text-xs px-2 py-0.5 rounded-full bg-green-100 dark:bg-green-900 text-green-700 dark:text-green-300">
                                {Math.round(message.confidence * 100)}% confidence
                              </span>
                            )}
                          </div>
                          <button
                            onClick={() => copyToClipboard(message.content)}
                            className="text-slate-400 hover:text-slate-600 dark:hover:text-slate-300"
                          >
                            <Copy className="h-4 w-4" />
                          </button>
                        </div>
                      )}

                      {/* Message Content */}
                      <div
                        className={`prose prose-sm max-w-none ${
                          message.role === "user"
                            ? "prose-invert"
                            : "dark:prose-invert"
                        }`}
                      >
                        <ReactMarkdown>{message.content}</ReactMarkdown>
                      </div>

                      {/* Citations */}
                      {message.citations?.citations &&
                        message.citations.citations.length > 0 && (
                          <div className="mt-3 pt-3 border-t border-slate-200 dark:border-slate-700">
                            <p className="text-xs font-medium text-slate-500 dark:text-slate-400 mb-2">
                              Citations:
                            </p>
                            <div className="flex flex-wrap gap-2">
                              {message.citations.citations.map((citation, i) => (
                                <span
                                  key={i}
                                  className={`text-xs px-2 py-1 rounded ${
                                    citation.verified
                                      ? "bg-green-100 dark:bg-green-900 text-green-700 dark:text-green-300"
                                      : "bg-yellow-100 dark:bg-yellow-900 text-yellow-700 dark:text-yellow-300"
                                  }`}
                                >
                                  {citation.text}
                                </span>
                              ))}
                            </div>
                          </div>
                        )}

                      {/* Processing Info */}
                      {message.role === "assistant" && message.processing_time_ms && (
                        <div className="mt-2 text-xs text-slate-400">
                          Processed in {message.processing_time_ms}ms
                          {message.model_used && ` • ${message.model_used}`}
                        </div>
                      )}
                    </div>
                  </div>
                ))
              )}
              
              {isSending && (
                <div className="flex justify-start">
                  <div className="bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-lg p-4">
                    <div className="flex items-center gap-2">
                      <Loader2 className="h-4 w-4 animate-spin text-blue-500" />
                      <span className="text-sm text-slate-600 dark:text-slate-400">
                        AI is analyzing...
                      </span>
                    </div>
                  </div>
                </div>
              )}
              
              <div ref={messagesEndRef} />
            </div>

            {/* Input */}
            <div className="flex-shrink-0 p-4 border-t border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800">
              <form onSubmit={handleSendMessage} className="flex gap-2">
                <input
                  type="file"
                  ref={fileInputRef}
                  onChange={handleFileUpload}
                  multiple
                  accept=".pdf,.doc,.docx,.txt,.jpg,.jpeg,.png,.tiff"
                  className="hidden"
                />
                <Button
                  type="button"
                  variant="outline"
                  size="icon"
                  onClick={() => fileInputRef.current?.click()}
                  disabled={isUploading}
                >
                  {isUploading ? (
                    <Loader2 className="h-4 w-4 animate-spin" />
                  ) : (
                    <Paperclip className="h-4 w-4" />
                  )}
                </Button>
                <input
                  type="text"
                  value={inputMessage}
                  onChange={(e) => setInputMessage(e.target.value)}
                  placeholder="Ask about your case, request analysis, or get legal advice..."
                  className="flex-1 px-4 py-2 border border-slate-200 dark:border-slate-700 rounded-lg bg-white dark:bg-slate-900 focus:ring-2 focus:ring-blue-500"
                  disabled={isSending}
                />
                <Button type="submit" disabled={isSending || !inputMessage.trim()}>
                  {isSending ? (
                    <Loader2 className="h-4 w-4 animate-spin" />
                  ) : (
                    <Send className="h-4 w-4" />
                  )}
                </Button>
              </form>
            </div>
          </div>
        )}

        {/* Documents Tab */}
        {activeTab === "documents" && (
          <div className="p-4 overflow-y-auto h-full">
            <div className="flex justify-between items-center mb-4">
              <h2 className="text-lg font-semibold text-slate-900 dark:text-white">
                Case Documents
              </h2>
              <Button onClick={() => fileInputRef.current?.click()} disabled={isUploading}>
                {isUploading ? (
                  <Loader2 className="h-4 w-4 mr-2 animate-spin" />
                ) : (
                  <Upload className="h-4 w-4 mr-2" />
                )}
                Upload
              </Button>
            </div>

            {documents.length === 0 ? (
              <div className="text-center py-12 bg-slate-50 dark:bg-slate-900 rounded-lg">
                <FileText className="h-12 w-12 mx-auto text-slate-400 mb-4" />
                <h3 className="text-lg font-medium text-slate-900 dark:text-white mb-2">
                  No documents yet
                </h3>
                <p className="text-slate-600 dark:text-slate-400 mb-4">
                  Upload judgments, petitions, contracts, and other case documents
                </p>
                <Button onClick={() => fileInputRef.current?.click()}>
                  <Upload className="h-4 w-4 mr-2" />
                  Upload Documents
                </Button>
              </div>
            ) : (
              <div className="space-y-3">
                {documents.map((doc) => (
                  <div
                    key={doc.id}
                    className="flex items-start gap-4 p-4 bg-white dark:bg-slate-800 rounded-lg border border-slate-200 dark:border-slate-700"
                  >
                    <div className="flex-shrink-0">
                      <FileText className="h-8 w-8 text-slate-400" />
                    </div>
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-2">
                        <h4 className="font-medium text-slate-900 dark:text-white truncate">
                          {doc.file_name}
                        </h4>
                        {getStatusIcon(doc.processing_status)}
                      </div>
                      <div className="flex items-center gap-4 text-sm text-slate-600 dark:text-slate-400 mt-1">
                        <span>{formatFileSize(doc.file_size)}</span>
                        {doc.ai_document_type && (
                          <span className="px-2 py-0.5 rounded-full bg-blue-100 dark:bg-blue-900 text-blue-700 dark:text-blue-300 text-xs">
                            {doc.ai_document_type}
                          </span>
                        )}
                        {doc.ai_relevance_score && (
                          <span className="text-xs">
                            {Math.round(doc.ai_relevance_score * 100)}% relevant
                          </span>
                        )}
                      </div>
                      {doc.ai_summary && (
                        <p className="text-sm text-slate-600 dark:text-slate-400 mt-2 line-clamp-2">
                          {doc.ai_summary}
                        </p>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {/* Summary Tab */}
        {activeTab === "summary" && (
          <div className="p-4 overflow-y-auto h-full">
            <div className="max-w-3xl mx-auto space-y-6">
              {/* Case Overview */}
              <div className="bg-white dark:bg-slate-800 rounded-lg border border-slate-200 dark:border-slate-700 p-6">
                <h2 className="text-lg font-semibold text-slate-900 dark:text-white mb-4 flex items-center gap-2">
                  <Scale className="h-5 w-5 text-blue-500" />
                  Case Overview
                </h2>
                <div className="grid grid-cols-2 gap-4 text-sm">
                  <div>
                    <span className="text-slate-500 dark:text-slate-400">Case Number:</span>
                    <p className="font-medium text-slate-900 dark:text-white">{caseChat.case_number || "N/A"}</p>
                  </div>
                  <div>
                    <span className="text-slate-500 dark:text-slate-400">Court Case No:</span>
                    <p className="font-medium text-slate-900 dark:text-white">{caseChat.court_case_number || "N/A"}</p>
                  </div>
                  <div>
                    <span className="text-slate-500 dark:text-slate-400">Case Type:</span>
                    <p className="font-medium text-slate-900 dark:text-white">{caseChat.case_type || "N/A"}</p>
                  </div>
                  <div>
                    <span className="text-slate-500 dark:text-slate-400">Court:</span>
                    <p className="font-medium text-slate-900 dark:text-white">{caseChat.court_name || "N/A"}</p>
                  </div>
                  <div>
                    <span className="text-slate-500 dark:text-slate-400">Client:</span>
                    <p className="font-medium text-slate-900 dark:text-white">{caseChat.client_name || "N/A"}</p>
                  </div>
                  <div>
                    <span className="text-slate-500 dark:text-slate-400">Opposite Party:</span>
                    <p className="font-medium text-slate-900 dark:text-white">{caseChat.opposite_party || "N/A"}</p>
                  </div>
                </div>
              </div>

              {/* AI Summary */}
              {caseChat.ai_case_summary ? (
                <div className="bg-white dark:bg-slate-800 rounded-lg border border-slate-200 dark:border-slate-700 p-6">
                  <h2 className="text-lg font-semibold text-slate-900 dark:text-white mb-4 flex items-center gap-2">
                    <Sparkles className="h-5 w-5 text-purple-500" />
                    AI Case Summary
                  </h2>
                  <div className="prose prose-sm dark:prose-invert max-w-none">
                    <ReactMarkdown>{caseChat.ai_case_summary}</ReactMarkdown>
                  </div>
                </div>
              ) : (
                <div className="bg-slate-50 dark:bg-slate-900 rounded-lg p-6 text-center">
                  <Sparkles className="h-8 w-8 mx-auto text-slate-400 mb-3" />
                  <h3 className="font-medium text-slate-900 dark:text-white mb-2">
                    No AI Summary Yet
                  </h3>
                  <p className="text-sm text-slate-600 dark:text-slate-400 mb-4">
                    Upload documents and generate a strategy to create AI summary
                  </p>
                  <Button onClick={handleGenerateStrategy} disabled={documents.length === 0}>
                    <Target className="h-4 w-4 mr-2" />
                    Generate Strategy
                  </Button>
                </div>
              )}

              {/* Strength Score */}
              {caseChat.ai_strength_score && (
                <div className="bg-white dark:bg-slate-800 rounded-lg border border-slate-200 dark:border-slate-700 p-6">
                  <h2 className="text-lg font-semibold text-slate-900 dark:text-white mb-4 flex items-center gap-2">
                    <TrendingUp className="h-5 w-5 text-green-500" />
                    Case Strength Analysis
                  </h2>
                  <div className="flex items-center gap-4">
                    <div className="text-4xl font-bold text-green-600">
                      {Math.round(caseChat.ai_strength_score * 100)}%
                    </div>
                    <div className="flex-1">
                      <div className="h-4 bg-slate-200 dark:bg-slate-700 rounded-full overflow-hidden">
                        <div
                          className="h-full bg-green-500 rounded-full transition-all duration-500"
                          style={{ width: `${caseChat.ai_strength_score * 100}%` }}
                        />
                      </div>
                      <p className="text-sm text-slate-600 dark:text-slate-400 mt-2">
                        Based on analysis of {caseChat.documents_count} documents
                      </p>
                    </div>
                  </div>
                </div>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
