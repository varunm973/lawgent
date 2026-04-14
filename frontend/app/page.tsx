import Link from "next/link";
import { Button } from "@/components/ui/button";
import { 
  Scale, 
  Shield, 
  Brain, 
  FileText, 
  Users,
  ArrowRight,
  CheckCircle2,
  Lock,
  Server,
  BookOpen
} from "lucide-react";

export default function HomePage() {
  return (
    <div className="min-h-screen bg-gradient-to-b from-slate-50 to-white dark:from-slate-950 dark:to-slate-900">
      {/* Navigation */}
      <nav className="border-b bg-white/80 dark:bg-slate-950/80 backdrop-blur-sm sticky top-0 z-50">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex justify-between h-16 items-center">
            <div className="flex items-center space-x-2">
              <Scale className="h-8 w-8 text-primary" />
              <span className="text-xl font-bold">LawGent</span>
            </div>
            <div className="flex items-center space-x-4">
              <Link href="/login">
                <Button variant="ghost">Login</Button>
              </Link>
              <Link href="/register">
                <Button>Get Started</Button>
              </Link>
            </div>
          </div>
        </div>
      </nav>

      {/* Hero Section */}
      <section className="py-20 px-4 sm:px-6 lg:px-8">
        <div className="max-w-7xl mx-auto text-center">
          <div className="inline-flex items-center px-4 py-2 rounded-full bg-primary/10 text-primary text-sm font-medium mb-8">
            <Shield className="h-4 w-4 mr-2" />
            100% Self-Hosted • Zero Data Leaves Your Infrastructure
          </div>
          
          <h1 className="text-4xl sm:text-5xl lg:text-6xl font-bold tracking-tight text-slate-900 dark:text-white">
            The Operating System for
            <span className="text-primary block mt-2">Indian Law Firms</span>
          </h1>
          
          <p className="mt-6 text-xl text-slate-600 dark:text-slate-300 max-w-3xl mx-auto">
            Enterprise-grade AI legal research, document management, and practice automation.
            Built for India. Secured for your clients.
          </p>
          
          <div className="mt-10 flex flex-col sm:flex-row gap-4 justify-center">
            <Link href="/register">
              <Button size="lg" className="text-lg px-8">
                Start Free Trial
                <ArrowRight className="ml-2 h-5 w-5" />
              </Button>
            </Link>
            <Link href="/demo">
              <Button size="lg" variant="outline" className="text-lg px-8">
                Watch Demo
              </Button>
            </Link>
          </div>

          {/* Trust badges */}
          <div className="mt-12 flex flex-wrap justify-center gap-8 text-sm text-slate-500 dark:text-slate-400">
            <div className="flex items-center">
              <CheckCircle2 className="h-5 w-5 text-green-500 mr-2" />
              ISO 27001 Compliant
            </div>
            <div className="flex items-center">
              <CheckCircle2 className="h-5 w-5 text-green-500 mr-2" />
              SOC 2 Type II
            </div>
            <div className="flex items-center">
              <CheckCircle2 className="h-5 w-5 text-green-500 mr-2" />
              DPDP Act Ready
            </div>
          </div>
        </div>
      </section>

      {/* Features Grid */}
      <section className="py-20 px-4 sm:px-6 lg:px-8 bg-slate-50 dark:bg-slate-900/50">
        <div className="max-w-7xl mx-auto">
          <div className="text-center mb-16">
            <h2 className="text-3xl font-bold text-slate-900 dark:text-white">
              Everything Your Firm Needs
            </h2>
            <p className="mt-4 text-lg text-slate-600 dark:text-slate-300">
              Purpose-built for Indian legal practice
            </p>
          </div>

          <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-8">
            {/* AI Research */}
            <div className="bg-white dark:bg-slate-800 rounded-xl p-6 shadow-sm border border-slate-200 dark:border-slate-700">
              <div className="h-12 w-12 bg-primary/10 rounded-lg flex items-center justify-center mb-4">
                <Brain className="h-6 w-6 text-primary" />
              </div>
              <h3 className="text-lg font-semibold text-slate-900 dark:text-white mb-2">
                AI Legal Research
              </h3>
              <p className="text-slate-600 dark:text-slate-300">
                Query Supreme Court & High Court judgments with AI. Get cited answers
                with relevant sections from Indian laws.
              </p>
            </div>

            {/* Self-Hosted */}
            <div className="bg-white dark:bg-slate-800 rounded-xl p-6 shadow-sm border border-slate-200 dark:border-slate-700">
              <div className="h-12 w-12 bg-green-500/10 rounded-lg flex items-center justify-center mb-4">
                <Server className="h-6 w-6 text-green-600" />
              </div>
              <h3 className="text-lg font-semibold text-slate-900 dark:text-white mb-2">
                100% Self-Hosted AI
              </h3>
              <p className="text-slate-600 dark:text-slate-300">
                Llama 3.1 runs entirely on your infrastructure. No data sent to
                OpenAI, Claude, or any third party. Ever.
              </p>
            </div>

            {/* Indian Corpus */}
            <div className="bg-white dark:bg-slate-800 rounded-xl p-6 shadow-sm border border-slate-200 dark:border-slate-700">
              <div className="h-12 w-12 bg-amber-500/10 rounded-lg flex items-center justify-center mb-4">
                <BookOpen className="h-6 w-6 text-amber-600" />
              </div>
              <h3 className="text-lg font-semibold text-slate-900 dark:text-white mb-2">
                Indian Legal Corpus
              </h3>
              <p className="text-slate-600 dark:text-slate-300">
                All Bare Acts, Supreme Court judgments since 1950, and High Court
                decisions. Updated weekly.
              </p>
            </div>

            {/* Document Management */}
            <div className="bg-white dark:bg-slate-800 rounded-xl p-6 shadow-sm border border-slate-200 dark:border-slate-700">
              <div className="h-12 w-12 bg-blue-500/10 rounded-lg flex items-center justify-center mb-4">
                <FileText className="h-6 w-6 text-blue-600" />
              </div>
              <h3 className="text-lg font-semibold text-slate-900 dark:text-white mb-2">
                Smart Documents
              </h3>
              <p className="text-slate-600 dark:text-slate-300">
                Version control, OCR for scanned files, AI summarization, and
                automatic citation extraction.
              </p>
            </div>

            {/* Security */}
            <div className="bg-white dark:bg-slate-800 rounded-xl p-6 shadow-sm border border-slate-200 dark:border-slate-700">
              <div className="h-12 w-12 bg-red-500/10 rounded-lg flex items-center justify-center mb-4">
                <Lock className="h-6 w-6 text-red-600" />
              </div>
              <h3 className="text-lg font-semibold text-slate-900 dark:text-white mb-2">
                Military-Grade Security
              </h3>
              <p className="text-slate-600 dark:text-slate-300">
                AES-256 encryption, MFA, role-based access, and blockchain-style
                audit logs for every action.
              </p>
            </div>

            {/* Multi-tenant */}
            <div className="bg-white dark:bg-slate-800 rounded-xl p-6 shadow-sm border border-slate-200 dark:border-slate-700">
              <div className="h-12 w-12 bg-purple-500/10 rounded-lg flex items-center justify-center mb-4">
                <Users className="h-6 w-6 text-purple-600" />
              </div>
              <h3 className="text-lg font-semibold text-slate-900 dark:text-white mb-2">
                Multi-Firm Ready
              </h3>
              <p className="text-slate-600 dark:text-slate-300">
                Complete isolation between firms. Perfect for legal tech providers
                serving multiple clients.
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* Indian Contract Act Demo */}
      <section className="py-20 px-4 sm:px-6 lg:px-8">
        <div className="max-w-4xl mx-auto">
          <div className="text-center mb-12">
            <h2 className="text-3xl font-bold text-slate-900 dark:text-white">
              Try It Now
            </h2>
            <p className="mt-4 text-lg text-slate-600 dark:text-slate-300">
              Ask anything about the Indian Contract Act, 1872
            </p>
          </div>

          <div className="bg-white dark:bg-slate-800 rounded-2xl shadow-xl border border-slate-200 dark:border-slate-700 overflow-hidden">
            <div className="p-6 bg-slate-50 dark:bg-slate-900 border-b border-slate-200 dark:border-slate-700">
              <div className="flex items-center space-x-3">
                <div className="h-10 w-10 bg-primary/10 rounded-lg flex items-center justify-center">
                  <Scale className="h-5 w-5 text-primary" />
                </div>
                <div>
                  <h3 className="font-semibold text-slate-900 dark:text-white">
                    Legal Research Assistant
                  </h3>
                  <p className="text-sm text-slate-500 dark:text-slate-400">
                    Powered by self-hosted Llama 3.1
                  </p>
                </div>
              </div>
            </div>

            <div className="p-6 space-y-4">
              <div className="bg-slate-100 dark:bg-slate-700 rounded-lg p-4 text-sm">
                <p className="font-medium text-slate-900 dark:text-white mb-2">
                  Example queries:
                </p>
                <ul className="space-y-2 text-slate-600 dark:text-slate-300">
                  <li>• What constitutes a valid contract under Indian law?</li>
                  <li>• Explain Section 73 on damages for breach of contract</li>
                  <li>• What are the remedies available for misrepresentation?</li>
                  <li>• Compare Section 10 and Section 11 requirements</li>
                </ul>
              </div>
            </div>

            <div className="p-6 pt-0">
              <Link href="/register">
                <Button className="w-full" size="lg">
                  Try LawGent Free
                  <ArrowRight className="ml-2 h-5 w-5" />
                </Button>
              </Link>
            </div>
          </div>
        </div>
      </section>

      {/* CTA Section */}
      <section className="py-20 px-4 sm:px-6 lg:px-8 bg-primary">
        <div className="max-w-4xl mx-auto text-center">
          <h2 className="text-3xl font-bold text-white">
            Ready to Transform Your Practice?
          </h2>
          <p className="mt-4 text-xl text-primary-foreground/80">
            Join 500+ Indian law firms using LawGent to work smarter.
          </p>
          <div className="mt-10">
            <Link href="/register">
              <Button size="lg" variant="secondary" className="text-lg px-8">
                Start Your Free Trial
              </Button>
            </Link>
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="py-12 px-4 sm:px-6 lg:px-8 bg-slate-900 text-slate-400">
        <div className="max-w-7xl mx-auto">
          <div className="flex flex-col md:flex-row justify-between items-center">
            <div className="flex items-center space-x-2 mb-4 md:mb-0">
              <Scale className="h-6 w-6 text-white" />
              <span className="text-white font-semibold">LawGent</span>
            </div>
            <div className="text-sm">
              © {new Date().getFullYear()} LawGent. Made in India 🇮🇳 for Indian Law Firms.
            </div>
          </div>
        </div>
      </footer>
    </div>
  );
}
