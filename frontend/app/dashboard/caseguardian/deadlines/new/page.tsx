"use client";

import { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import {
  ArrowLeft,
  Calendar,
  Clock,
  Plus,
  Bell,
  Phone,
  Mail,
  AlertTriangle,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { useToast } from "@/lib/use-toast";
import { apiRequest } from "@/lib/api";

const DEADLINE_TYPES = [
  { value: "hearing_date", label: "Hearing Date" },
  { value: "filing_deadline", label: "Filing Deadline" },
  { value: "limitation_date", label: "Limitation Date" },
  { value: "compliance_date", label: "Compliance Date" },
  { value: "reply_deadline", label: "Reply Deadline" },
  { value: "evidence_deadline", label: "Evidence Deadline" },
  { value: "appeal_deadline", label: "Appeal Deadline" },
  { value: "custom", label: "Custom" },
];

const PRIORITIES = [
  { value: "critical", label: "Critical", color: "text-red-600" },
  { value: "high", label: "High", color: "text-orange-600" },
  { value: "medium", label: "Medium", color: "text-yellow-600" },
  { value: "low", label: "Low", color: "text-green-600" },
];

interface Case {
  id: string;
  title: string;
  case_number: string;
}

interface ReminderPreset {
  days_before: number;
  channel: string;
  time: string;
  enabled: boolean;
}

export default function NewDeadlinePage() {
  const router = useRouter();
  const { toast } = useToast();

  const [cases, setCases] = useState<Case[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const [formData, setFormData] = useState({
    case_id: "",
    title: "",
    description: "",
    deadline_date: "",
    deadline_time: "17:00",
    deadline_type: "filing_deadline",
    priority: "medium",
    notify_client: false,
    client_phone: "",
    client_email: "",
  });

  // Default reminder presets
  const [reminders, setReminders] = useState<ReminderPreset[]>([
    { days_before: 7, channel: "email", time: "09:00", enabled: true },
    { days_before: 3, channel: "sms", time: "09:00", enabled: true },
    { days_before: 1, channel: "telegram", time: "09:00", enabled: true },
    { days_before: 0, channel: "sms", time: "08:00", enabled: true },
  ]);

  useEffect(() => {
    fetchCases();
  }, []);

  const fetchCases = async () => {
    try {
      const response = await apiRequest("/api/v1/case-chats");
      setCases(response || []);
    } catch (error) {
      console.error("Failed to fetch cases:", error);
    } finally {
      setIsLoading(false);
    }
  };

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
      const deadlineDateTime = new Date(
        `${formData.deadline_date}T${formData.deadline_time}`
      );

      // Create deadline
      const deadline = await apiRequest("/api/v1/caseguardian/deadlines", {
        method: "POST",
        body: JSON.stringify({
          case_id: formData.case_id,
          title: formData.title,
          description: formData.description,
          deadline_date: deadlineDateTime.toISOString(),
          deadline_type: formData.deadline_type,
          notify_client: formData.notify_client,
          client_phone: formData.client_phone,
          client_email: formData.client_email,
        }),
      });

      // Create enabled reminders
      const enabledReminders = reminders.filter((r) => r.enabled);
      for (const reminder of enabledReminders) {
        const reminderDate = new Date(deadlineDateTime);
        reminderDate.setDate(reminderDate.getDate() - reminder.days_before);
        const [hours, minutes] = reminder.time.split(":").map(Number);
        reminderDate.setHours(hours, minutes, 0, 0);

        // Only create future reminders
        if (reminderDate > new Date()) {
          try {
            await apiRequest(
              `/api/v1/caseguardian/deadlines/${deadline.id}/reminders`,
              {
                method: "POST",
                body: JSON.stringify({
                  scheduled_for: reminderDate.toISOString(),
                  channel: reminder.channel,
                  days_before: reminder.days_before,
                }),
              }
            );
          } catch (err) {
            console.error("Failed to create reminder:", err);
          }
        }
      }

      toast({
        title: "Deadline Created",
        description: `${formData.title} has been added with ${enabledReminders.length} reminders`,
      });

      router.push(`/dashboard/caseguardian/deadlines/${deadline.id}`);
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

  const toggleReminder = (index: number) => {
    const updated = [...reminders];
    updated[index].enabled = !updated[index].enabled;
    setReminders(updated);
  };

  const updateReminder = (
    index: number,
    field: keyof ReminderPreset,
    value: any
  ) => {
    const updated = [...reminders];
    (updated[index] as any)[field] = value;
    setReminders(updated);
  };

  const addReminder = () => {
    setReminders([
      ...reminders,
      { days_before: 1, channel: "sms", time: "09:00", enabled: true },
    ]);
  };

  const removeReminder = (index: number) => {
    setReminders(reminders.filter((_, i) => i !== index));
  };

  if (isLoading) {
    return (
      <div className="flex items-center justify-center h-96">
        <div className="animate-spin h-8 w-8 border-4 border-primary border-t-transparent rounded-full" />
      </div>
    );
  }

  return (
    <div className="max-w-3xl mx-auto space-y-6">
      {/* Header */}
      <div className="flex items-center gap-4">
        <Link href="/dashboard/caseguardian/deadlines">
          <Button variant="ghost" size="sm">
            <ArrowLeft className="h-4 w-4" />
          </Button>
        </Link>
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">
            Add New Deadline
          </h1>
          <p className="text-slate-600 dark:text-slate-400">
            Create a deadline with automatic reminders
          </p>
        </div>
      </div>

      <form onSubmit={handleSubmit} className="space-y-6">
        {/* Basic Info */}
        <div className="bg-white dark:bg-slate-800 rounded-xl border border-slate-200 dark:border-slate-700 p-6">
          <h2 className="text-lg font-semibold text-slate-900 dark:text-white mb-4">
            Deadline Information
          </h2>

          <div className="space-y-4">
            {/* Case Selection */}
            <div>
              <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">
                Case <span className="text-red-500">*</span>
              </label>
              <select
                value={formData.case_id}
                onChange={(e) =>
                  setFormData({ ...formData, case_id: e.target.value })
                }
                className="w-full px-4 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-transparent focus:outline-none focus:ring-2 focus:ring-primary"
                required
              >
                <option value="">Select a case</option>
                {cases.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.title} ({c.case_number || "No case number"})
                  </option>
                ))}
              </select>
              {cases.length === 0 && (
                <p className="text-sm text-orange-500 mt-1 flex items-center gap-1">
                  <AlertTriangle className="h-4 w-4" />
                  No cases found.{" "}
                  <Link href="/dashboard/cases" className="underline">
                    Create a case first
                  </Link>
                </p>
              )}
            </div>

            {/* Title */}
            <div>
              <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">
                Title <span className="text-red-500">*</span>
              </label>
              <input
                type="text"
                value={formData.title}
                onChange={(e) =>
                  setFormData({ ...formData, title: e.target.value })
                }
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
                onChange={(e) =>
                  setFormData({ ...formData, description: e.target.value })
                }
                placeholder="Additional details about this deadline..."
                rows={3}
                className="w-full px-4 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-transparent focus:outline-none focus:ring-2 focus:ring-primary resize-none"
              />
            </div>

            {/* Date & Time */}
            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">
                  Deadline Date <span className="text-red-500">*</span>
                </label>
                <input
                  type="date"
                  value={formData.deadline_date}
                  onChange={(e) =>
                    setFormData({ ...formData, deadline_date: e.target.value })
                  }
                  min={new Date().toISOString().split("T")[0]}
                  className="w-full px-4 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-transparent focus:outline-none focus:ring-2 focus:ring-primary"
                  required
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">
                  Time
                </label>
                <input
                  type="time"
                  value={formData.deadline_time}
                  onChange={(e) =>
                    setFormData({ ...formData, deadline_time: e.target.value })
                  }
                  className="w-full px-4 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-transparent focus:outline-none focus:ring-2 focus:ring-primary"
                />
              </div>
            </div>

            {/* Type & Priority */}
            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">
                  Type
                </label>
                <select
                  value={formData.deadline_type}
                  onChange={(e) =>
                    setFormData({ ...formData, deadline_type: e.target.value })
                  }
                  className="w-full px-4 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-transparent focus:outline-none focus:ring-2 focus:ring-primary"
                >
                  {DEADLINE_TYPES.map((type) => (
                    <option key={type.value} value={type.value}>
                      {type.label}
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
                  onChange={(e) =>
                    setFormData({ ...formData, priority: e.target.value })
                  }
                  className="w-full px-4 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-transparent focus:outline-none focus:ring-2 focus:ring-primary"
                >
                  {PRIORITIES.map((p) => (
                    <option key={p.value} value={p.value}>
                      {p.label}
                    </option>
                  ))}
                </select>
              </div>
            </div>
          </div>
        </div>

        {/* SMS/Notification Reminders */}
        <div className="bg-white dark:bg-slate-800 rounded-xl border border-slate-200 dark:border-slate-700 p-6">
          <div className="flex items-center justify-between mb-4">
            <div className="flex items-center gap-2">
              <Bell className="h-5 w-5 text-primary" />
              <h2 className="text-lg font-semibold text-slate-900 dark:text-white">
                Reminder Schedule
              </h2>
            </div>
            <Button type="button" variant="outline" size="sm" onClick={addReminder}>
              <Plus className="h-4 w-4 mr-2" />
              Add Reminder
            </Button>
          </div>

          <p className="text-sm text-slate-500 mb-4">
            Configure when you want to receive reminders for this deadline
          </p>

          <div className="space-y-3">
            {reminders.map((reminder, index) => (
              <div
                key={index}
                className={`p-4 rounded-lg border ${
                  reminder.enabled
                    ? "border-primary/30 bg-primary/5"
                    : "border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 opacity-60"
                }`}
              >
                <div className="flex items-center gap-4">
                  <label className="relative inline-flex items-center cursor-pointer">
                    <input
                      type="checkbox"
                      checked={reminder.enabled}
                      onChange={() => toggleReminder(index)}
                      className="sr-only peer"
                    />
                    <div className="w-9 h-5 bg-slate-200 peer-focus:outline-none peer-focus:ring-2 peer-focus:ring-primary/20 rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:rounded-full after:h-4 after:w-4 after:transition-all peer-checked:bg-primary"></div>
                  </label>

                  <select
                    value={reminder.days_before}
                    onChange={(e) =>
                      updateReminder(index, "days_before", Number(e.target.value))
                    }
                    className="px-3 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 bg-transparent text-sm focus:outline-none focus:ring-2 focus:ring-primary"
                    disabled={!reminder.enabled}
                  >
                    <option value={14}>14 days before</option>
                    <option value={7}>7 days before</option>
                    <option value={3}>3 days before</option>
                    <option value={2}>2 days before</option>
                    <option value={1}>1 day before</option>
                    <option value={0}>On due day</option>
                  </select>

                  <select
                    value={reminder.channel}
                    onChange={(e) =>
                      updateReminder(index, "channel", e.target.value)
                    }
                    className="px-3 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 bg-transparent text-sm focus:outline-none focus:ring-2 focus:ring-primary"
                    disabled={!reminder.enabled}
                  >
                    <option value="sms">📱 SMS</option>
                    <option value="email">📧 Email</option>
                    <option value="telegram">✈️ Telegram</option>
                    <option value="whatsapp">💬 WhatsApp</option>
                    <option value="push">🔔 Push</option>
                  </select>

                  <input
                    type="time"
                    value={reminder.time}
                    onChange={(e) => updateReminder(index, "time", e.target.value)}
                    className="px-3 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 bg-transparent text-sm focus:outline-none focus:ring-2 focus:ring-primary"
                    disabled={!reminder.enabled}
                  />

                  {reminders.length > 1 && (
                    <button
                      type="button"
                      onClick={() => removeReminder(index)}
                      className="text-red-500 hover:text-red-600"
                    >
                      ×
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Client Notification */}
        <div className="bg-white dark:bg-slate-800 rounded-xl border border-slate-200 dark:border-slate-700 p-6">
          <div className="flex items-center gap-3 mb-4">
            <label className="relative inline-flex items-center cursor-pointer">
              <input
                type="checkbox"
                checked={formData.notify_client}
                onChange={(e) =>
                  setFormData({ ...formData, notify_client: e.target.checked })
                }
                className="sr-only peer"
              />
              <div className="w-11 h-6 bg-slate-200 peer-focus:outline-none peer-focus:ring-4 peer-focus:ring-primary/20 rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-primary"></div>
            </label>
            <div>
              <h2 className="text-lg font-semibold text-slate-900 dark:text-white">
                Notify Client
              </h2>
              <p className="text-sm text-slate-500">
                Send reminders to your client as well
              </p>
            </div>
          </div>

          {formData.notify_client && (
            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">
                  <Phone className="h-4 w-4 inline mr-1" />
                  Client Phone
                </label>
                <input
                  type="tel"
                  value={formData.client_phone}
                  onChange={(e) =>
                    setFormData({ ...formData, client_phone: e.target.value })
                  }
                  placeholder="+91 98765 43210"
                  className="w-full px-4 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-transparent focus:outline-none focus:ring-2 focus:ring-primary"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">
                  <Mail className="h-4 w-4 inline mr-1" />
                  Client Email
                </label>
                <input
                  type="email"
                  value={formData.client_email}
                  onChange={(e) =>
                    setFormData({ ...formData, client_email: e.target.value })
                  }
                  placeholder="client@example.com"
                  className="w-full px-4 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-transparent focus:outline-none focus:ring-2 focus:ring-primary"
                />
              </div>
            </div>
          )}
        </div>

        {/* Submit */}
        <div className="flex justify-end gap-3">
          <Link href="/dashboard/caseguardian/deadlines">
            <Button type="button" variant="outline">
              Cancel
            </Button>
          </Link>
          <Button type="submit" disabled={isSubmitting}>
            {isSubmitting ? (
              <>
                <div className="animate-spin h-4 w-4 border-2 border-white border-t-transparent rounded-full mr-2" />
                Creating...
              </>
            ) : (
              <>
                <Plus className="h-4 w-4 mr-2" />
                Create Deadline
              </>
            )}
          </Button>
        </div>
      </form>
    </div>
  );
}
