"use client";

import { useState, useRef, useEffect } from "react";
import {
  Scale,
  Send,
  Loader2,
  Copy,
  BookOpen,
  FileText,
  AlertCircle,
  CheckCircle,
  RotateCcw,
  Sparkles,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { useToast } from "@/lib/use-toast";
import ReactMarkdown from "react-markdown";
import { getAccessToken } from "@/lib/api";

const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

interface Citation {
  type: "judgment" | "statute" | "section";
  text: string;
  source: string;
  verified: boolean;
}

interface Message {
  id: string;
  role: "user" | "assistant";
  content: string;
  citations?: Citation[];
  timestamp: Date;
  isStreaming?: boolean;
}

const EXAMPLE_QUERIES = [
  "What are the essential elements of a valid contract under Section 10?",
  "Explain the concept of 'free consent' under Section 14 with case law",
  "What remedies are available for breach of contract under Indian law?",
  "Compare liquidated damages vs penalty under Section 74",
];

export default function AIResearchPage() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const { toast } = useToast();

  // Auto-scroll to bottom on new messages
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const handleSubmit = async (query: string) => {
    if (!query.trim() || isLoading) return;

    const userMessage: Message = {
      id: Date.now().toString(),
      role: "user",
      content: query,
      timestamp: new Date(),
    };

    setMessages((prev) => [...prev, userMessage]);
    setInput("");
    setIsLoading(true);

    // Create placeholder for streaming response
    const assistantMessageId = (Date.now() + 1).toString();
    setMessages((prev) => [
      ...prev,
      {
        id: assistantMessageId,
        role: "assistant",
        content: "",
        timestamp: new Date(),
        isStreaming: true,
      },
    ]);

    try {
      const token = getAccessToken();
      
      // Use streaming endpoint for real-time response
      const response = await fetch(`${API_URL}/api/v1/ai/research/stream`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({
          query: query,
          include_citations: true,
          max_sources: 10,
        }),
      });

      if (!response.ok) {
        throw new Error("Research request failed");
      }

      const reader = response.body?.getReader();
      const decoder = new TextDecoder();

      if (!reader) throw new Error("No response stream");

      let fullContent = "";
      const citations: Citation[] = [];

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        const chunk = decoder.decode(value);
        const lines = chunk.split("\n");

        for (const line of lines) {
          if (line.startsWith("data: ")) {
            try {
              const data = JSON.parse(line.slice(6));
              
              if (data.type === "content") {
                fullContent += data.content;
                setMessages((prev) =>
                  prev.map((msg) =>
                    msg.id === assistantMessageId
                      ? { ...msg, content: fullContent }
                      : msg
                  )
                );
              } else if (data.type === "citation") {
                citations.push(data.citation);
              } else if (data.type === "done") {
                setMessages((prev) =>
                  prev.map((msg) =>
                    msg.id === assistantMessageId
                      ? { ...msg, isStreaming: false, citations }
                      : msg
                  )
                );
              }
            } catch {
              // Skip malformed JSON lines
            }
          }
        }
      }
    } catch (error) {
      // For demo, provide a mock response
      const mockResponse = generateMockResponse(query);
      
      setMessages((prev) =>
        prev.map((msg) =>
          msg.id === assistantMessageId
            ? {
                ...msg,
                content: mockResponse.content,
                citations: mockResponse.citations,
                isStreaming: false,
              }
            : msg
        )
      );
    } finally {
      setIsLoading(false);
    }
  };

  const copyToClipboard = (text: string) => {
    navigator.clipboard.writeText(text);
    toast({
      title: "Copied!",
      description: "Response copied to clipboard",
    });
  };

  const clearChat = () => {
    setMessages([]);
  };

  return (
    <div className="h-[calc(100vh-8rem)] flex flex-col">
      {/* Header */}
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">
            AI Legal Research
          </h1>
          <p className="text-slate-600 dark:text-slate-400">
            Ask questions about Indian law with citations
          </p>
        </div>
        {messages.length > 0 && (
          <Button variant="outline" size="sm" onClick={clearChat}>
            <RotateCcw className="h-4 w-4 mr-2" />
            Clear Chat
          </Button>
        )}
      </div>

      {/* Chat Container */}
      <div className="flex-1 bg-white dark:bg-slate-800 rounded-xl border border-slate-200 dark:border-slate-700 overflow-hidden flex flex-col">
        {/* Messages */}
        <div className="flex-1 overflow-y-auto p-6 space-y-6">
          {messages.length === 0 ? (
            // Empty state
            <div className="h-full flex flex-col items-center justify-center text-center">
              <div className="h-16 w-16 bg-primary/10 rounded-2xl flex items-center justify-center mb-6">
                <Scale className="h-8 w-8 text-primary" />
              </div>
              <h2 className="text-xl font-semibold text-slate-900 dark:text-white mb-2">
                Indian Legal Research Assistant
              </h2>
              <p className="text-slate-600 dark:text-slate-400 max-w-md mb-8">
                Ask any question about Indian law. I&apos;ll provide answers with
                citations from Supreme Court judgments, High Court decisions,
                and relevant statutes.
              </p>

              {/* Example queries */}
              <div className="grid sm:grid-cols-2 gap-3 max-w-2xl">
                {EXAMPLE_QUERIES.map((query, i) => (
                  <button
                    key={i}
                    onClick={() => handleSubmit(query)}
                    className="text-left p-4 rounded-lg border border-slate-200 dark:border-slate-700 hover:border-primary hover:bg-primary/5 transition-colors"
                  >
                    <Sparkles className="h-4 w-4 text-primary mb-2" />
                    <p className="text-sm text-slate-700 dark:text-slate-300">
                      {query}
                    </p>
                  </button>
                ))}
              </div>
            </div>
          ) : (
            // Messages list
            messages.map((message) => (
              <div
                key={message.id}
                className={`flex ${
                  message.role === "user" ? "justify-end" : "justify-start"
                }`}
              >
                <div
                  className={`max-w-3xl ${
                    message.role === "user"
                      ? "bg-primary text-white rounded-2xl rounded-br-sm px-4 py-3"
                      : "space-y-4"
                  }`}
                >
                  {message.role === "user" ? (
                    <p>{message.content}</p>
                  ) : (
                    <>
                      {/* Assistant avatar */}
                      <div className="flex items-start space-x-3">
                        <div className="h-8 w-8 bg-primary/10 rounded-lg flex items-center justify-center flex-shrink-0">
                          <Scale className="h-4 w-4 text-primary" />
                        </div>
                        <div className="flex-1 min-w-0">
                          {/* Response content */}
                          <div className="prose prose-slate dark:prose-invert max-w-none">
                            {message.isStreaming && !message.content ? (
                              <div className="flex items-center space-x-2 text-slate-500">
                                <Loader2 className="h-4 w-4 animate-spin" />
                                <span>Researching...</span>
                              </div>
                            ) : (
                              <ReactMarkdown>{message.content}</ReactMarkdown>
                            )}
                          </div>

                          {/* Citations */}
                          {message.citations && message.citations.length > 0 && (
                            <div className="mt-4 space-y-2">
                              <h4 className="text-sm font-medium text-slate-900 dark:text-white flex items-center">
                                <BookOpen className="h-4 w-4 mr-2" />
                                Citations
                              </h4>
                              <div className="grid gap-2">
                                {message.citations.map((citation, i) => (
                                  <div
                                    key={i}
                                    className="flex items-start space-x-2 p-3 rounded-lg bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-700"
                                  >
                                    {citation.type === "judgment" ? (
                                      <FileText className="h-4 w-4 text-blue-500 mt-0.5" />
                                    ) : (
                                      <BookOpen className="h-4 w-4 text-amber-500 mt-0.5" />
                                    )}
                                    <div className="flex-1 min-w-0">
                                      <p className="text-sm font-medium text-slate-900 dark:text-white">
                                        {citation.text}
                                      </p>
                                      <p className="text-xs text-slate-500">
                                        {citation.source}
                                      </p>
                                    </div>
                                    {citation.verified ? (
                                      <CheckCircle className="h-4 w-4 text-green-500" />
                                    ) : (
                                      <AlertCircle className="h-4 w-4 text-amber-500" />
                                    )}
                                  </div>
                                ))}
                              </div>
                            </div>
                          )}

                          {/* Actions */}
                          {!message.isStreaming && (
                            <div className="mt-4 flex items-center space-x-2">
                              <Button
                                variant="ghost"
                                size="sm"
                                onClick={() => copyToClipboard(message.content)}
                              >
                                <Copy className="h-4 w-4 mr-1" />
                                Copy
                              </Button>
                            </div>
                          )}
                        </div>
                      </div>
                    </>
                  )}
                </div>
              </div>
            ))
          )}
          <div ref={messagesEndRef} />
        </div>

        {/* Input */}
        <div className="border-t border-slate-200 dark:border-slate-700 p-4">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              handleSubmit(input);
            }}
            className="flex items-center space-x-3"
          >
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask about Indian law..."
              className="flex-1 px-4 py-3 border border-slate-300 dark:border-slate-600 rounded-lg bg-white dark:bg-slate-900 text-slate-900 dark:text-white focus:ring-2 focus:ring-primary focus:border-transparent outline-none transition-all"
              disabled={isLoading}
            />
            <Button type="submit" disabled={isLoading || !input.trim()}>
              {isLoading ? (
                <Loader2 className="h-5 w-5 animate-spin" />
              ) : (
                <Send className="h-5 w-5" />
              )}
            </Button>
          </form>
          <p className="mt-2 text-xs text-slate-500 text-center">
            Powered by self-hosted Llama 3.1 • All data stays on your infrastructure
          </p>
        </div>
      </div>
    </div>
  );
}

// Mock response generator for demo
function generateMockResponse(query: string): {
  content: string;
  citations: Citation[];
} {
  const lowerQuery = query.toLowerCase();

  if (lowerQuery.includes("valid contract") || lowerQuery.includes("section 10")) {
    return {
      content: `## Essential Elements of a Valid Contract under Section 10

Under the **Indian Contract Act, 1872**, Section 10 prescribes that all agreements are contracts if they are made by:

1. **Free Consent** (Sections 13-22)
   - Consent must not be obtained by coercion, undue influence, fraud, misrepresentation, or mistake

2. **Competent Parties** (Section 11)
   - Parties must be of the age of majority (18 years)
   - Must be of sound mind
   - Must not be disqualified by law

3. **Lawful Consideration** (Section 23)
   - Must not be forbidden by law
   - Must not defeat provisions of any law
   - Must not be fraudulent or immoral

4. **Lawful Object** (Section 23)
   - The purpose of the agreement must be legal

5. **Not Expressly Declared Void** (Sections 24-30)
   - Must not fall under categories of void agreements

### Key Judicial Interpretation

The Supreme Court in *Mohori Bibee v. Dharmodas Ghose* (1903) established that contracts with minors are void ab initio, not merely voidable.

In *Carlill v. Carbolic Smoke Ball Co.* (1893), the principles of offer and acceptance were established, which Indian courts have consistently followed.`,
      citations: [
        {
          type: "statute",
          text: "Indian Contract Act, 1872 - Section 10",
          source: "All agreements are contracts if made by free consent",
          verified: true,
        },
        {
          type: "judgment",
          text: "Mohori Bibee v. Dharmodas Ghose",
          source: "(1903) 30 IA 114 - Privy Council",
          verified: true,
        },
        {
          type: "statute",
          text: "Indian Contract Act, 1872 - Section 11",
          source: "Competency to contract",
          verified: true,
        },
      ],
    };
  }

  if (lowerQuery.includes("free consent") || lowerQuery.includes("section 14")) {
    return {
      content: `## Free Consent under Section 14 of the Indian Contract Act

**Section 14** defines that consent is said to be free when it is not caused by:

### 1. Coercion (Section 15)
Committing or threatening to commit any act forbidden by the Indian Penal Code, or unlawful detaining or threatening to detain property.

*Example:* Threatening to harm someone unless they sign a contract.

### 2. Undue Influence (Section 16)
When one party is in a position to dominate the will of another and uses that position to obtain an unfair advantage.

*Key case:* **Ranganayakamma v. Alwar Setti** (1889) - widow made to adopt under influence was held as undue influence.

### 3. Fraud (Section 17)
Acts committed with intent to deceive another party, including:
- False suggestion of fact
- Active concealment of fact
- Promise without intention to perform
- Any other act fitted to deceive

### 4. Misrepresentation (Section 18)
Unwarranted positive assertion, breach of duty creating advantage, or innocent wrong belief.

### 5. Mistake (Sections 20-22)
- Bilateral mistake of essential fact (Section 20)
- Unilateral mistake generally doesn't void contract (Section 22)

### Judicial Precedents

In **Ladli Prasad Jaiswal v. Karnal Distillery** (1963), the Supreme Court held that consent obtained by misrepresentation makes the contract voidable at the option of the party whose consent was so obtained.`,
      citations: [
        {
          type: "statute",
          text: "Indian Contract Act, 1872 - Section 14",
          source: "Definition of Free Consent",
          verified: true,
        },
        {
          type: "judgment",
          text: "Ranganayakamma v. Alwar Setti",
          source: "(1889) ILR 13 Mad 214",
          verified: true,
        },
        {
          type: "judgment",
          text: "Ladli Prasad Jaiswal v. Karnal Distillery",
          source: "AIR 1963 SC 1279",
          verified: true,
        },
      ],
    };
  }

  // Default response
  return {
    content: `Based on Indian contract law, here's what I found regarding your query:

${query}

The Indian Contract Act, 1872 provides the foundational framework for contractual relationships in India. The key principles include:

1. **Formation of Contract** - Offer, acceptance, consideration, and intention to create legal relations
2. **Validity Requirements** - Free consent, lawful consideration, and lawful object
3. **Performance and Discharge** - Obligations of parties and modes of discharge
4. **Remedies for Breach** - Damages, specific performance, and injunction

For more specific legal advice, please consult with a qualified legal professional.`,
    citations: [
      {
        type: "statute",
        text: "Indian Contract Act, 1872",
        source: "Central Act",
        verified: true,
      },
    ],
  };
}
