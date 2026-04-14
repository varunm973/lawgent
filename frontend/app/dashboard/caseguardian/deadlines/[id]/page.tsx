"use client";

import { useState, useEffect } from "react";
import { useParams, useRouter } from "next/navigation";
import Link from "next/link";
import {
  ArrowLeft,
  Calendar,
  Clock,
  AlertTriangle,
  CheckCircle,
  Plus,
  Edit2,
  Trash2,
  Bell,
  MessageSquare,
  Save,
  X,
  Send,
  Phone,
  Mail,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { useToast } from "@/lib/use-toast";
import { apiRequest } from "@/lib/api";

interface Deadline {
  id: string;
  title: string;
  description: string;
  deadline_type: string;
  deadline_date: string;
  status: string;
  urgency_level: number;
  is_auto_extracted: boolean;
  extraction_confidence: number | null;
  source_context: string | null;
  legal_basis: string | null;
  completed_at: string | null;
  original_date: string | null;
  extension_count: number;
}

interface CaseInfo {
  id: string;
  title: string;
  case_number: string;
}

interface Reminder {
  id?: string;
  scheduled_for: string;
  days_before: number;
  channel: string;
  status: string;
  message?: string;
}

interface Activity {
  type: string;
  description: string;
  created_at: string;
}

export default function DeadlineDetailPage() {
  const params = useParams();
  const router = useRouter();
  const { toast } = useToast();
  const deadlineId = params.id as string;

  const [deadline, setDeadline] = useState<Deadline | null>(null);
  const [caseInfo, setCaseInfo] = useState<CaseInfo | null>(null);
  const [reminders, setReminders] = useState<Reminder[]>([]);
  const [activities, setActivities] = useState<Activity[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [isEditing, setIsEditing] = useState(false);
  const [showAddReminder, setShowAddReminder] = useState(false);

  // Edit form state
  const [editForm, setEditForm] = useState({
    title: "",
    description: "",
    deadline_date: "",
    deadline_time: "",
  });

  // New reminder form
  const [newReminder, setNewReminder] = useState({
    scheduled_date: "",
    scheduled_time: "09:00",
    channel: "sms",
    message: "",
  });

  const fetchDeadlineData = async () => {
    try {
      setIsLoading(true);
      const response = await apiRequest(`/api/v1/caseguardian/deadlines/${deadlineId}`);
      
      setDeadline(response.deadline);
      setCaseInfo(response.case);
      setReminders(response.reminders || []);
      setActivities(response.activities || []);
      
      // Initialize edit form
      const deadlineDate = new Date(response.deadline.deadline_date);
      setEditForm({
        title: response.deadline.title,
        description: response.deadline.description || "",
        deadline_date: deadlineDate.toISOString().split("T")[0],
        deadline_time: deadlineDate.toTimeString().slice(0, 5),
      });
    } catch (error: any) {
      toast({
        title: "Error",
        description: error.message || "Failed to load deadline details",
        variant: "destructive",
      });
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    if (deadlineId) {
      fetchDeadlineData();
    }
  }, [deadlineId]);

  const handleUpdateDeadline = async () => {
    try {
      const deadlineDateTime = new Date(`${editForm.deadline_date}T${editForm.deadline_time}`);
      
      await apiRequest(`/api/v1/caseguardian/deadlines/${deadlineId}`, {
        method: "PATCH",
        body: JSON.stringify({
          title: editForm.title,
          description: editForm.description,
          deadline_date: deadlineDateTime.toISOString(),
        }),
      });
      
      toast({
        title: "Deadline Updated",
        description: "Changes have been saved successfully",
      });
      setIsEditing(false);
      fetchDeadlineData();
    } catch (error: any) {
      toast({
        title: "Error",
        description: error.message || "Failed to update deadline",
        variant: "destructive",
      });
    }
  };

  const handleAddReminder = async () => {
    try {
      const scheduledFor = new Date(`${newReminder.scheduled_date}T${newReminder.scheduled_time}`);
      
      await apiRequest(`/api/v1/caseguardian/deadlines/${deadlineId}/reminders`, {
        method: "POST",
        body: JSON.stringify({
          scheduled_for: scheduledFor.toISOString(),
          channel: newReminder.channel,
          message: newReminder.message,
        }),
      });
      
      toast({
        title: "Reminder Added",
        description: `${newReminder.channel.toUpperCase()} reminder scheduled for ${scheduledFor.toLocaleDateString()}`,
      });
      setShowAddReminder(false);
      setNewReminder({ scheduled_date: "", scheduled_time: "09:00", channel: "sms", message: "" });
      fetchDeadlineData();
    } catch (error: any) {
      toast({
        title: "Error",
        description: error.message || "Failed to add reminder",
        variant: "destructive",
      });
    }
  };

  const handleUpdateReminder = async (reminderId: string, updates: Partial<Reminder>) => {
    try {
      await apiRequest(`/api/v1/caseguardian/deadlines/${deadlineId}/reminders/${reminderId}`, {
        method: "PATCH",
        body: JSON.stringify(updates),
      });
      
      toast({
        title: "Reminder Updated",
        description: "Reminder has been updated",
      });
      fetchDeadlineData();
    } catch (error: any) {
      toast({
        title: "Error",
        description: error.message || "Failed to update reminder",
        variant: "destructive",
      });
    }
  };

  const handleDeleteReminder = async (reminderId: string) => {
    if (!confirm("Are you sure you want to delete this reminder?")) return;
    
    try {
      await apiRequest(`/api/v1/caseguardian/deadlines/${deadlineId}/reminders/${reminderId}`, {
        method: "DELETE",
      });
      
      toast({
        title: "Reminder Deleted",
        description: "Reminder has been removed",
      });
      fetchDeadlineData();
    } catch (error: any) {
      toast({
        title: "Error",
        description: error.message || "Failed to delete reminder",
        variant: "destructive",
      });
    }
  };

  const handleMarkComplete = async () => {
    try {
      await apiRequest(`/api/v1/caseguardian/deadlines/${deadlineId}/complete`, {
        method: "POST",
      });
      
      toast({
        title: "Deadline Completed",
        description: "Deadline has been marked as complete",
      });
      fetchDeadlineData();
    } catch (error: any) {
      toast({
        title: "Error",
        description: error.message || "Failed to complete deadline",
        variant: "destructive",
      });
    }
  };

  const handleDelete = async () => {
    if (!confirm("Are you sure you want to delete this deadline?")) return;
    
    try {
      await apiRequest(`/api/v1/caseguardian/deadlines/${deadlineId}`, {
        method: "DELETE",
      });
      
      toast({
        title: "Deadline Deleted",
        description: "Deadline has been removed",
      });
      router.push("/dashboard/caseguardian/deadlines");
    } catch (error: any) {
      toast({
        title: "Error",
        description: error.message || "Failed to delete deadline",
        variant: "destructive",
      });
    }
  };

  const getStatusColor = (status: string) => {
    switch (status) {
      case "completed": return "bg-green-100 text-green-700";
      case "pending": return "bg-yellow-100 text-yellow-700";
      case "scheduled": return "bg-blue-100 text-blue-700";
      case "sent": return "bg-green-100 text-green-700";
      case "failed": return "bg-red-100 text-red-700";
      default: return "bg-slate-100 text-slate-700";
    }
  };

  const getChannelIcon = (channel: string) => {
    switch (channel) {
      case "sms": return <Phone className="h-4 w-4" />;
      case "email": return <Mail className="h-4 w-4" />;
      case "telegram": return <Send className="h-4 w-4" />;
      default: return <Bell className="h-4 w-4" />;
    }
  };

  if (isLoading) {
    return (
      <div className="flex items-center justify-center h-96">
        <div className="animate-spin h-8 w-8 border-4 border-primary border-t-transparent rounded-full" />
      </div>
    );
  }

  if (!deadline) {
    return (
      <div className="text-center py-12">
        <AlertTriangle className="h-12 w-12 text-yellow-500 mx-auto mb-4" />
        <h2 className="text-xl font-bold text-slate-900 dark:text-white">Deadline Not Found</h2>
        <p className="text-slate-500 mt-2">The deadline you're looking for doesn't exist.</p>
        <Link href="/dashboard/caseguardian/deadlines">
          <Button className="mt-4">
            <ArrowLeft className="h-4 w-4 mr-2" />
            Back to Deadlines
          </Button>
        </Link>
      </div>
    );
  }

  const daysRemaining = Math.ceil(
    (new Date(deadline.deadline_date).getTime() - Date.now()) / (1000 * 60 * 60 * 24)
  );

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-4">
          <Link href="/dashboard/caseguardian/deadlines">
            <Button variant="ghost" size="sm">
              <ArrowLeft className="h-4 w-4" />
            </Button>
          </Link>
          <div>
            <h1 className="text-2xl font-bold text-slate-900 dark:text-white">
              Deadline Details
            </h1>
            {caseInfo && (
              <Link 
                href={`/dashboard/cases/${caseInfo.id}`}
                className="text-sm text-primary hover:underline"
              >
                {caseInfo.title} • {caseInfo.case_number}
              </Link>
            )}
          </div>
        </div>
        <div className="flex items-center gap-2">
          {deadline.status !== "completed" && (
            <Button variant="outline" size="sm" onClick={handleMarkComplete}>
              <CheckCircle className="h-4 w-4 mr-2" />
              Mark Complete
            </Button>
          )}
          <Button
            variant="ghost"
            size="sm"
            onClick={handleDelete}
            className="text-red-500 hover:text-red-600"
          >
            <Trash2 className="h-4 w-4" />
          </Button>
        </div>
      </div>

      {/* Deadline Info Card */}
      <div className="bg-white dark:bg-slate-800 rounded-xl border border-slate-200 dark:border-slate-700 p-6">
        {isEditing ? (
          // Edit Mode
          <div className="space-y-4">
            <div>
              <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">
                Title
              </label>
              <input
                type="text"
                value={editForm.title}
                onChange={(e) => setEditForm({ ...editForm, title: e.target.value })}
                className="w-full px-4 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-transparent focus:outline-none focus:ring-2 focus:ring-primary"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">
                Description
              </label>
              <textarea
                value={editForm.description}
                onChange={(e) => setEditForm({ ...editForm, description: e.target.value })}
                rows={3}
                className="w-full px-4 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-transparent focus:outline-none focus:ring-2 focus:ring-primary resize-none"
              />
            </div>
            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">
                  Date
                </label>
                <input
                  type="date"
                  value={editForm.deadline_date}
                  onChange={(e) => setEditForm({ ...editForm, deadline_date: e.target.value })}
                  className="w-full px-4 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-transparent focus:outline-none focus:ring-2 focus:ring-primary"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">
                  Time
                </label>
                <input
                  type="time"
                  value={editForm.deadline_time}
                  onChange={(e) => setEditForm({ ...editForm, deadline_time: e.target.value })}
                  className="w-full px-4 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-transparent focus:outline-none focus:ring-2 focus:ring-primary"
                />
              </div>
            </div>
            <div className="flex justify-end gap-3">
              <Button variant="outline" onClick={() => setIsEditing(false)}>
                Cancel
              </Button>
              <Button onClick={handleUpdateDeadline}>
                <Save className="h-4 w-4 mr-2" />
                Save Changes
              </Button>
            </div>
          </div>
        ) : (
          // View Mode
          <div className="space-y-4">
            <div className="flex items-start justify-between">
              <div>
                <h2 className="text-xl font-bold text-slate-900 dark:text-white">
                  {deadline.title}
                </h2>
                <div className="flex items-center gap-2 mt-2">
                  <span className={`px-2 py-1 rounded-full text-xs font-medium ${getStatusColor(deadline.status)}`}>
                    {deadline.status}
                  </span>
                  <span className="px-2 py-1 rounded-full text-xs font-medium bg-slate-100 text-slate-700 dark:bg-slate-700 dark:text-slate-300">
                    {deadline.deadline_type}
                  </span>
                  {deadline.is_auto_extracted && (
                    <span className="px-2 py-1 rounded-full text-xs font-medium bg-blue-100 text-blue-700">
                      AI Extracted
                    </span>
                  )}
                </div>
              </div>
              <Button variant="ghost" size="sm" onClick={() => setIsEditing(true)}>
                <Edit2 className="h-4 w-4" />
              </Button>
            </div>

            {deadline.description && (
              <p className="text-slate-600 dark:text-slate-400">
                {deadline.description}
              </p>
            )}

            <div className="grid grid-cols-2 gap-4 pt-4 border-t border-slate-200 dark:border-slate-700">
              <div>
                <p className="text-sm text-slate-500">Deadline Date & Time</p>
                <p className="text-lg font-medium text-slate-900 dark:text-white flex items-center gap-2">
                  <Calendar className="h-4 w-4" />
                  {new Date(deadline.deadline_date).toLocaleDateString("en-IN", {
                    weekday: "long",
                    day: "numeric",
                    month: "long",
                    year: "numeric",
                  })}
                  <span className="text-slate-500">
                    at {new Date(deadline.deadline_date).toLocaleTimeString("en-IN", {
                      hour: "2-digit",
                      minute: "2-digit",
                    })}
                  </span>
                </p>
              </div>
              <div>
                <p className="text-sm text-slate-500">Time Remaining</p>
                <p className={`text-lg font-medium ${
                  daysRemaining < 0 ? "text-red-500" : 
                  daysRemaining <= 3 ? "text-orange-500" : "text-green-500"
                }`}>
                  {daysRemaining < 0
                    ? `${Math.abs(daysRemaining)} days overdue`
                    : daysRemaining === 0
                    ? "Due today"
                    : `${daysRemaining} days left`}
                </p>
              </div>
            </div>

            {deadline.legal_basis && (
              <div className="pt-4 border-t border-slate-200 dark:border-slate-700">
                <p className="text-sm text-slate-500 mb-1">Legal Basis</p>
                <p className="text-slate-700 dark:text-slate-300">{deadline.legal_basis}</p>
              </div>
            )}

            {deadline.extension_count > 0 && (
              <div className="pt-4 border-t border-slate-200 dark:border-slate-700">
                <p className="text-sm text-slate-500 mb-1">Extensions</p>
                <p className="text-slate-700 dark:text-slate-300">
                  Extended {deadline.extension_count} time(s)
                  {deadline.original_date && (
                    <span className="text-slate-500">
                      {" "}(Original: {new Date(deadline.original_date).toLocaleDateString()})
                    </span>
                  )}
                </p>
              </div>
            )}
          </div>
        )}
      </div>

      {/* SMS/Notification Schedules */}
      <div className="bg-white dark:bg-slate-800 rounded-xl border border-slate-200 dark:border-slate-700 p-6">
        <div className="flex items-center justify-between mb-4">
          <div className="flex items-center gap-2">
            <Bell className="h-5 w-5 text-primary" />
            <h3 className="text-lg font-semibold text-slate-900 dark:text-white">
              SMS & Notification Schedules
            </h3>
          </div>
          <Button size="sm" onClick={() => setShowAddReminder(true)}>
            <Plus className="h-4 w-4 mr-2" />
            Add Reminder
          </Button>
        </div>

        {/* Add Reminder Form */}
        {showAddReminder && (
          <div className="mb-4 p-4 bg-slate-50 dark:bg-slate-900 rounded-lg border border-slate-200 dark:border-slate-700">
            <h4 className="font-medium text-slate-900 dark:text-white mb-4">Add New Reminder</h4>
            <div className="grid grid-cols-2 gap-4 mb-4">
              <div>
                <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">
                  Date
                </label>
                <input
                  type="date"
                  value={newReminder.scheduled_date}
                  onChange={(e) => setNewReminder({ ...newReminder, scheduled_date: e.target.value })}
                  className="w-full px-4 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-transparent focus:outline-none focus:ring-2 focus:ring-primary"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">
                  Time
                </label>
                <input
                  type="time"
                  value={newReminder.scheduled_time}
                  onChange={(e) => setNewReminder({ ...newReminder, scheduled_time: e.target.value })}
                  className="w-full px-4 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-transparent focus:outline-none focus:ring-2 focus:ring-primary"
                />
              </div>
            </div>
            <div className="mb-4">
              <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">
                Channel
              </label>
              <select
                value={newReminder.channel}
                onChange={(e) => setNewReminder({ ...newReminder, channel: e.target.value })}
                className="w-full px-4 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-transparent focus:outline-none focus:ring-2 focus:ring-primary"
              >
                <option value="sms">SMS</option>
                <option value="email">Email</option>
                <option value="telegram">Telegram</option>
                <option value="whatsapp">WhatsApp</option>
                <option value="push">Push Notification</option>
              </select>
            </div>
            <div className="mb-4">
              <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">
                Custom Message (optional)
              </label>
              <textarea
                value={newReminder.message}
                onChange={(e) => setNewReminder({ ...newReminder, message: e.target.value })}
                placeholder="Leave empty for default message"
                rows={2}
                className="w-full px-4 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-transparent focus:outline-none focus:ring-2 focus:ring-primary resize-none"
              />
            </div>
            <div className="flex justify-end gap-3">
              <Button variant="outline" onClick={() => setShowAddReminder(false)}>
                Cancel
              </Button>
              <Button onClick={handleAddReminder} disabled={!newReminder.scheduled_date}>
                Add Reminder
              </Button>
            </div>
          </div>
        )}

        {/* Reminders List */}
        {reminders.length === 0 ? (
          <div className="text-center py-8 text-slate-500">
            <Bell className="h-8 w-8 mx-auto mb-2 opacity-50" />
            <p>No reminders scheduled</p>
            <p className="text-sm">Click "Add Reminder" to schedule SMS or notifications</p>
          </div>
        ) : (
          <div className="space-y-3">
            {reminders.map((reminder, index) => (
              <ReminderItem
                key={reminder.id || index}
                reminder={reminder}
                onUpdate={(updates) => reminder.id && handleUpdateReminder(reminder.id, updates)}
                onDelete={() => reminder.id && handleDeleteReminder(reminder.id)}
              />
            ))}
          </div>
        )}
      </div>

      {/* Activity Log */}
      {activities.length > 0 && (
        <div className="bg-white dark:bg-slate-800 rounded-xl border border-slate-200 dark:border-slate-700 p-6">
          <h3 className="text-lg font-semibold text-slate-900 dark:text-white mb-4 flex items-center gap-2">
            <Clock className="h-5 w-5 text-primary" />
            Activity Log
          </h3>
          <div className="space-y-3">
            {activities.map((activity, index) => (
              <div
                key={index}
                className="flex items-start gap-3 text-sm"
              >
                <div className="w-2 h-2 rounded-full bg-slate-300 mt-2" />
                <div>
                  <p className="text-slate-700 dark:text-slate-300">{activity.description}</p>
                  <p className="text-slate-500 text-xs">
                    {new Date(activity.created_at).toLocaleString()}
                  </p>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

// Reminder Item Component with inline editing
function ReminderItem({
  reminder,
  onUpdate,
  onDelete,
}: {
  reminder: Reminder;
  onUpdate: (updates: Partial<Reminder>) => void;
  onDelete: () => void;
}) {
  const [isEditing, setIsEditing] = useState(false);
  const [editData, setEditData] = useState({
    scheduled_date: "",
    scheduled_time: "",
  });

  const scheduledDate = new Date(reminder.scheduled_for);
  const isPast = scheduledDate < new Date();

  const handleEdit = () => {
    setEditData({
      scheduled_date: scheduledDate.toISOString().split("T")[0],
      scheduled_time: scheduledDate.toTimeString().slice(0, 5),
    });
    setIsEditing(true);
  };

  const handleSave = () => {
    const newScheduledFor = new Date(`${editData.scheduled_date}T${editData.scheduled_time}`);
    onUpdate({ scheduled_for: newScheduledFor.toISOString() });
    setIsEditing(false);
  };

  const getStatusColor = (status: string) => {
    switch (status) {
      case "scheduled": return "bg-blue-100 text-blue-700";
      case "sent": return "bg-green-100 text-green-700";
      case "delivered": return "bg-green-100 text-green-700";
      case "failed": return "bg-red-100 text-red-700";
      default: return "bg-slate-100 text-slate-700";
    }
  };

  const getChannelIcon = (channel: string) => {
    switch (channel) {
      case "sms": return <Phone className="h-4 w-4" />;
      case "email": return <Mail className="h-4 w-4" />;
      case "telegram": return <Send className="h-4 w-4" />;
      default: return <Bell className="h-4 w-4" />;
    }
  };

  return (
    <div className={`p-4 rounded-lg border ${
      isPast ? "border-slate-200 bg-slate-50 dark:bg-slate-900" : "border-blue-200 bg-blue-50 dark:bg-blue-900/20"
    } dark:border-slate-700`}>
      {isEditing ? (
        <div className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <input
              type="date"
              value={editData.scheduled_date}
              onChange={(e) => setEditData({ ...editData, scheduled_date: e.target.value })}
              className="px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm"
            />
            <input
              type="time"
              value={editData.scheduled_time}
              onChange={(e) => setEditData({ ...editData, scheduled_time: e.target.value })}
              className="px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm"
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button variant="ghost" size="sm" onClick={() => setIsEditing(false)}>
              Cancel
            </Button>
            <Button size="sm" onClick={handleSave}>
              Save
            </Button>
          </div>
        </div>
      ) : (
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className={`p-2 rounded-lg ${
              reminder.channel === "sms" ? "bg-green-100 text-green-600" :
              reminder.channel === "email" ? "bg-red-100 text-red-600" :
              reminder.channel === "telegram" ? "bg-blue-100 text-blue-600" :
              "bg-slate-100 text-slate-600"
            }`}>
              {getChannelIcon(reminder.channel)}
            </div>
            <div>
              <div className="flex items-center gap-2">
                <p className="font-medium text-slate-900 dark:text-white">
                  {reminder.channel.toUpperCase()} Reminder
                </p>
                <span className={`px-2 py-0.5 rounded-full text-xs font-medium ${getStatusColor(reminder.status)}`}>
                  {reminder.status}
                </span>
              </div>
              <p className="text-sm text-slate-600 dark:text-slate-400">
                {scheduledDate.toLocaleDateString("en-IN", {
                  weekday: "short",
                  day: "numeric",
                  month: "short",
                  year: "numeric",
                })} at {scheduledDate.toLocaleTimeString("en-IN", {
                  hour: "2-digit",
                  minute: "2-digit",
                })}
                {reminder.days_before !== undefined && (
                  <span className="text-slate-500">
                    {" "}({reminder.days_before === 0 ? "Due day" : `${reminder.days_before}d before`})
                  </span>
                )}
              </p>
              {reminder.message && (
                <p className="text-sm text-slate-500 mt-1 italic">"{reminder.message}"</p>
              )}
            </div>
          </div>
          {reminder.status === "scheduled" && (
            <div className="flex items-center gap-1">
              <Button variant="ghost" size="sm" onClick={handleEdit}>
                <Edit2 className="h-4 w-4" />
              </Button>
              <Button variant="ghost" size="sm" onClick={onDelete} className="text-red-500 hover:text-red-600">
                <Trash2 className="h-4 w-4" />
              </Button>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
