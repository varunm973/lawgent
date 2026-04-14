"use client";

import { useState, useEffect } from "react";
import {
  Calendar as CalendarIcon,
  Plus,
  ChevronLeft,
  ChevronRight,
  Clock,
  MapPin,
  Briefcase,
  AlertCircle,
  CheckCircle,
  ExternalLink,
  Trash2,
  Edit,
  Gavel,
  Users,
  FileText,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { useToast } from "@/lib/use-toast";
import { apiRequest, caseChatAPI } from "@/lib/api";

interface CalendarEvent {
  id: string;
  case_id: string | null;
  google_event_id: string | null;
  title: string;
  description: string | null;
  event_type: string;
  start_time: string;
  end_time: string;
  location: string | null;
  reminder_minutes: number;
  is_synced: boolean;
  created_at: string;
}

interface CaseChat {
  id: string;
  title: string;
}

const EVENT_TYPES = [
  { value: "hearing", label: "Court Hearing", icon: Gavel, color: "bg-red-500" },
  { value: "deadline", label: "Deadline", icon: AlertCircle, color: "bg-orange-500" },
  { value: "meeting", label: "Client Meeting", icon: Users, color: "bg-blue-500" },
  { value: "filing", label: "Filing", icon: FileText, color: "bg-green-500" },
  { value: "consultation", label: "Consultation", icon: Briefcase, color: "bg-purple-500" },
];

const DAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
const MONTHS = [
  "January", "February", "March", "April", "May", "June",
  "July", "August", "September", "October", "November", "December"
];

function formatTime(dateString: string): string {
  return new Date(dateString).toLocaleTimeString("en-IN", {
    hour: "2-digit",
    minute: "2-digit",
    hour12: true,
  });
}

function formatDate(dateString: string): string {
  return new Date(dateString).toLocaleDateString("en-IN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
  });
}

export default function CalendarPage() {
  const [events, setEvents] = useState<CalendarEvent[]>([]);
  const [cases, setCases] = useState<CaseChat[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [isConnected, setIsConnected] = useState(false);
  const [showNewEventModal, setShowNewEventModal] = useState(false);
  const [currentDate, setCurrentDate] = useState(new Date());
  const [selectedDate, setSelectedDate] = useState<Date | null>(null);
  const { toast } = useToast();

  useEffect(() => {
    checkCalendarStatus();
    fetchEvents();
    fetchCases();

    // Check if returning from OAuth
    const params = new URLSearchParams(window.location.search);
    if (params.get("connected") === "true") {
      toast({
        title: "Success!",
        description: "Google Calendar connected successfully",
      });
      setIsConnected(true);
      // Clean URL
      window.history.replaceState({}, "", "/dashboard/calendar");
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const checkCalendarStatus = async () => {
    try {
      const data = await apiRequest("/api/v1/calendar/status");
      setIsConnected(data.connected);
    } catch (error) {
      console.error("Failed to check calendar status:", error);
    }
  };

  const fetchEvents = async () => {
    try {
      setIsLoading(true);
      const data = await apiRequest("/api/v1/calendar/events");
      setEvents(Array.isArray(data) ? data : []);
    } catch (error) {
      console.error("Failed to load events:", error);
      setEvents([]);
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

  const connectGoogleCalendar = async () => {
    try {
      const data = await apiRequest("/api/v1/calendar/auth-url");
      window.location.href = data.auth_url;
    } catch (error) {
      toast({
        title: "Error",
        description: "Failed to get Google auth URL",
        variant: "destructive",
      });
    }
  };

  const deleteEvent = async (eventId: string) => {
    if (!confirm("Are you sure you want to delete this event?")) return;

    try {
      await apiRequest(`/api/v1/calendar/events/${eventId}`, { method: "DELETE" });
      setEvents(events.filter((e) => e.id !== eventId));
      toast({
        title: "Success",
        description: "Event deleted",
      });
    } catch (error) {
      toast({
        title: "Error",
        description: "Failed to delete event",
        variant: "destructive",
      });
    }
  };

  // Calendar navigation
  const prevMonth = () => {
    setCurrentDate(new Date(currentDate.getFullYear(), currentDate.getMonth() - 1, 1));
  };

  const nextMonth = () => {
    setCurrentDate(new Date(currentDate.getFullYear(), currentDate.getMonth() + 1, 1));
  };

  // Get calendar grid
  const getCalendarDays = () => {
    const year = currentDate.getFullYear();
    const month = currentDate.getMonth();
    const firstDay = new Date(year, month, 1);
    const lastDay = new Date(year, month + 1, 0);
    const startPadding = firstDay.getDay();
    const totalDays = lastDay.getDate();

    const days: (Date | null)[] = [];
    
    // Add padding for days before first of month
    for (let i = 0; i < startPadding; i++) {
      days.push(null);
    }
    
    // Add all days of month
    for (let i = 1; i <= totalDays; i++) {
      days.push(new Date(year, month, i));
    }

    return days;
  };

  const getEventsForDate = (date: Date) => {
    return events.filter((event) => {
      const eventDate = new Date(event.start_time);
      return (
        eventDate.getDate() === date.getDate() &&
        eventDate.getMonth() === date.getMonth() &&
        eventDate.getFullYear() === date.getFullYear()
      );
    });
  };

  const isToday = (date: Date) => {
    const today = new Date();
    return (
      date.getDate() === today.getDate() &&
      date.getMonth() === today.getMonth() &&
      date.getFullYear() === today.getFullYear()
    );
  };

  const getEventTypeInfo = (type: string) => {
    return EVENT_TYPES.find((t) => t.value === type) || EVENT_TYPES[0];
  };

  const getCaseTitle = (caseId: string | null) => {
    if (!caseId) return null;
    const caseItem = cases.find((c) => c.id === caseId);
    return caseItem?.title;
  };

  // Get today's and upcoming events
  const todayEvents = events.filter((e) => {
    const eventDate = new Date(e.start_time);
    const today = new Date();
    return (
      eventDate.getDate() === today.getDate() &&
      eventDate.getMonth() === today.getMonth() &&
      eventDate.getFullYear() === today.getFullYear()
    );
  });

  const upcomingEvents = events
    .filter((e) => new Date(e.start_time) > new Date())
    .sort((a, b) => new Date(a.start_time).getTime() - new Date(b.start_time).getTime())
    .slice(0, 5);

  return (
    <div className="p-6 max-w-7xl mx-auto">
      {/* Header */}
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">
            Calendar
          </h1>
          <p className="text-slate-600 dark:text-slate-400">
            Manage hearings, deadlines, and meetings
          </p>
        </div>
        <div className="flex items-center gap-3">
          {!isConnected ? (
            <Button onClick={connectGoogleCalendar} variant="outline">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                src="https://www.google.com/favicon.ico"
                alt="Google"
                className="h-4 w-4 mr-2"
              />
              Connect Google Calendar
            </Button>
          ) : (
            <span className="flex items-center gap-2 text-sm text-green-600 dark:text-green-400">
              <CheckCircle className="h-4 w-4" />
              Google Calendar Connected
            </span>
          )}
          <Button onClick={() => setShowNewEventModal(true)}>
            <Plus className="h-4 w-4 mr-2" />
            New Event
          </Button>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Calendar Grid */}
        <div className="lg:col-span-2 bg-white dark:bg-slate-800 rounded-lg border border-slate-200 dark:border-slate-700 p-4">
          {/* Month Navigation */}
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-lg font-semibold text-slate-900 dark:text-white">
              {MONTHS[currentDate.getMonth()]} {currentDate.getFullYear()}
            </h2>
            <div className="flex items-center gap-2">
              <button
                onClick={prevMonth}
                className="p-2 hover:bg-slate-100 dark:hover:bg-slate-700 rounded-lg"
              >
                <ChevronLeft className="h-5 w-5" />
              </button>
              <button
                onClick={() => setCurrentDate(new Date())}
                className="px-3 py-1 text-sm bg-slate-100 dark:bg-slate-700 rounded-lg hover:bg-slate-200"
              >
                Today
              </button>
              <button
                onClick={nextMonth}
                className="p-2 hover:bg-slate-100 dark:hover:bg-slate-700 rounded-lg"
              >
                <ChevronRight className="h-5 w-5" />
              </button>
            </div>
          </div>

          {/* Days Header */}
          <div className="grid grid-cols-7 gap-1 mb-2">
            {DAYS.map((day) => (
              <div
                key={day}
                className="text-center text-sm font-medium text-slate-500 dark:text-slate-400 py-2"
              >
                {day}
              </div>
            ))}
          </div>

          {/* Calendar Grid */}
          <div className="grid grid-cols-7 gap-1">
            {getCalendarDays().map((date, index) => {
              if (!date) {
                return (
                  <div key={`empty-${index}`} className="h-24 bg-slate-50 dark:bg-slate-900/50 rounded" />
                );
              }

              const dayEvents = getEventsForDate(date);
              const isCurrentDay = isToday(date);
              const isSelected =
                selectedDate &&
                date.getDate() === selectedDate.getDate() &&
                date.getMonth() === selectedDate.getMonth();

              return (
                <div
                  key={date.toISOString()}
                  onClick={() => setSelectedDate(date)}
                  className={`h-24 p-1 rounded cursor-pointer border transition-colors ${
                    isSelected
                      ? "border-blue-500 bg-blue-50 dark:bg-blue-900/20"
                      : "border-transparent hover:bg-slate-50 dark:hover:bg-slate-700"
                  } ${isCurrentDay ? "bg-blue-50 dark:bg-blue-900/30" : ""}`}
                >
                  <div
                    className={`text-sm font-medium mb-1 ${
                      isCurrentDay
                        ? "text-blue-600 dark:text-blue-400"
                        : "text-slate-700 dark:text-slate-300"
                    }`}
                  >
                    {date.getDate()}
                  </div>
                  <div className="space-y-0.5 overflow-hidden">
                    {dayEvents.slice(0, 2).map((event) => {
                      const typeInfo = getEventTypeInfo(event.event_type);
                      return (
                        <div
                          key={event.id}
                          className={`text-xs truncate px-1 py-0.5 rounded text-white ${typeInfo.color}`}
                        >
                          {event.title}
                        </div>
                      );
                    })}
                    {dayEvents.length > 2 && (
                      <div className="text-xs text-slate-500 dark:text-slate-400 px-1">
                        +{dayEvents.length - 2} more
                      </div>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        </div>

        {/* Sidebar */}
        <div className="space-y-6">
          {/* Today's Events */}
          <div className="bg-white dark:bg-slate-800 rounded-lg border border-slate-200 dark:border-slate-700 p-4">
            <h3 className="font-semibold text-slate-900 dark:text-white mb-3">
              Today&apos;s Events
            </h3>
            {todayEvents.length === 0 ? (
              <p className="text-sm text-slate-500 dark:text-slate-400">
                No events today
              </p>
            ) : (
              <div className="space-y-3">
                {todayEvents.map((event) => {
                  const typeInfo = getEventTypeInfo(event.event_type);
                  const TypeIcon = typeInfo.icon;
                  return (
                    <div
                      key={event.id}
                      className="flex items-start gap-3 p-2 rounded-lg hover:bg-slate-50 dark:hover:bg-slate-700"
                    >
                      <div className={`p-1.5 rounded ${typeInfo.color}`}>
                        <TypeIcon className="h-4 w-4 text-white" />
                      </div>
                      <div className="flex-1 min-w-0">
                        <p className="font-medium text-slate-900 dark:text-white text-sm truncate">
                          {event.title}
                        </p>
                        <p className="text-xs text-slate-500 dark:text-slate-400">
                          {formatTime(event.start_time)} - {formatTime(event.end_time)}
                        </p>
                        {event.location && (
                          <p className="text-xs text-slate-500 dark:text-slate-400 flex items-center gap-1 mt-1">
                            <MapPin className="h-3 w-3" />
                            {event.location}
                          </p>
                        )}
                      </div>
                      <button
                        onClick={() => deleteEvent(event.id)}
                        className="p-1 hover:bg-red-100 dark:hover:bg-red-900/30 rounded"
                      >
                        <Trash2 className="h-4 w-4 text-red-500" />
                      </button>
                    </div>
                  );
                })}
              </div>
            )}
          </div>

          {/* Upcoming Events */}
          <div className="bg-white dark:bg-slate-800 rounded-lg border border-slate-200 dark:border-slate-700 p-4">
            <h3 className="font-semibold text-slate-900 dark:text-white mb-3">
              Upcoming
            </h3>
            {upcomingEvents.length === 0 ? (
              <p className="text-sm text-slate-500 dark:text-slate-400">
                No upcoming events
              </p>
            ) : (
              <div className="space-y-3">
                {upcomingEvents.map((event) => {
                  const typeInfo = getEventTypeInfo(event.event_type);
                  return (
                    <div
                      key={event.id}
                      className="flex items-center gap-3 p-2 rounded-lg hover:bg-slate-50 dark:hover:bg-slate-700"
                    >
                      <div className={`w-1 h-10 rounded-full ${typeInfo.color}`} />
                      <div className="flex-1 min-w-0">
                        <p className="font-medium text-slate-900 dark:text-white text-sm truncate">
                          {event.title}
                        </p>
                        <p className="text-xs text-slate-500 dark:text-slate-400">
                          {formatDate(event.start_time)} • {formatTime(event.start_time)}
                        </p>
                      </div>
                      {event.is_synced && (
                        <span title="Synced with Google">
                          <CheckCircle className="h-4 w-4 text-green-500" />
                        </span>
                      )}
                    </div>
                  );
                })}
              </div>
            )}
          </div>

          {/* Event Types Legend */}
          <div className="bg-white dark:bg-slate-800 rounded-lg border border-slate-200 dark:border-slate-700 p-4">
            <h3 className="font-semibold text-slate-900 dark:text-white mb-3">
              Event Types
            </h3>
            <div className="space-y-2">
              {EVENT_TYPES.map((type) => {
                const TypeIcon = type.icon;
                return (
                  <div key={type.value} className="flex items-center gap-2">
                    <div className={`w-3 h-3 rounded ${type.color}`} />
                    <TypeIcon className="h-4 w-4 text-slate-600 dark:text-slate-400" />
                    <span className="text-sm text-slate-700 dark:text-slate-300">
                      {type.label}
                    </span>
                  </div>
                );
              })}
            </div>
          </div>
        </div>
      </div>

      {/* Selected Date Events */}
      {selectedDate && (
        <div className="mt-6 bg-white dark:bg-slate-800 rounded-lg border border-slate-200 dark:border-slate-700 p-4">
          <div className="flex items-center justify-between mb-4">
            <h3 className="font-semibold text-slate-900 dark:text-white">
              Events on {formatDate(selectedDate.toISOString())}
            </h3>
            <button
              onClick={() => setSelectedDate(null)}
              className="text-sm text-slate-500 hover:text-slate-700"
            >
              Clear Selection
            </button>
          </div>
          {getEventsForDate(selectedDate).length === 0 ? (
            <p className="text-slate-500 dark:text-slate-400">
              No events on this date.{" "}
              <button
                onClick={() => setShowNewEventModal(true)}
                className="text-blue-600 hover:underline"
              >
                Create one?
              </button>
            </p>
          ) : (
            <div className="space-y-3">
              {getEventsForDate(selectedDate).map((event) => {
                const typeInfo = getEventTypeInfo(event.event_type);
                const TypeIcon = typeInfo.icon;
                const caseTitle = getCaseTitle(event.case_id);

                return (
                  <div
                    key={event.id}
                    className="flex items-start gap-4 p-3 rounded-lg bg-slate-50 dark:bg-slate-700"
                  >
                    <div className={`p-2 rounded ${typeInfo.color}`}>
                      <TypeIcon className="h-5 w-5 text-white" />
                    </div>
                    <div className="flex-1">
                      <h4 className="font-medium text-slate-900 dark:text-white">
                        {event.title}
                      </h4>
                      {event.description && (
                        <p className="text-sm text-slate-600 dark:text-slate-400 mt-1">
                          {event.description}
                        </p>
                      )}
                      <div className="flex flex-wrap items-center gap-4 mt-2 text-sm text-slate-500 dark:text-slate-400">
                        <span className="flex items-center gap-1">
                          <Clock className="h-4 w-4" />
                          {formatTime(event.start_time)} - {formatTime(event.end_time)}
                        </span>
                        {event.location && (
                          <span className="flex items-center gap-1">
                            <MapPin className="h-4 w-4" />
                            {event.location}
                          </span>
                        )}
                        {caseTitle && (
                          <span className="flex items-center gap-1">
                            <Briefcase className="h-4 w-4" />
                            {caseTitle}
                          </span>
                        )}
                      </div>
                    </div>
                    <button
                      onClick={() => deleteEvent(event.id)}
                      className="p-2 hover:bg-red-100 dark:hover:bg-red-900/30 rounded"
                    >
                      <Trash2 className="h-4 w-4 text-red-500" />
                    </button>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}

      {/* New Event Modal */}
      {showNewEventModal && (
        <NewEventModal
          cases={cases}
          onClose={() => setShowNewEventModal(false)}
          onCreated={(event) => {
            setEvents([...events, event]);
            setShowNewEventModal(false);
            toast({
              title: "Success",
              description: "Event created" + (event.is_synced ? " and synced to Google Calendar" : ""),
            });
          }}
        />
      )}
    </div>
  );
}

// New Event Modal Component
function NewEventModal({
  cases,
  onClose,
  onCreated,
}: {
  cases: CaseChat[];
  onClose: () => void;
  onCreated: (event: CalendarEvent) => void;
}) {
  const [isLoading, setIsLoading] = useState(false);
  const [formData, setFormData] = useState({
    title: "",
    description: "",
    event_type: "hearing",
    start_date: "",
    start_time: "10:00",
    end_date: "",
    end_time: "11:00",
    location: "",
    case_id: "",
    reminder_minutes: 60,
  });
  const { toast } = useToast();

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();

    if (!formData.title.trim() || !formData.start_date || !formData.end_date) {
      toast({
        title: "Error",
        description: "Please fill in all required fields",
        variant: "destructive",
      });
      return;
    }

    try {
      setIsLoading(true);
      
      const startDateTime = new Date(`${formData.start_date}T${formData.start_time}:00`);
      const endDateTime = new Date(`${formData.end_date}T${formData.end_time}:00`);

      const data = await apiRequest("/api/v1/calendar/events", {
        method: "POST",
        body: JSON.stringify({
          title: formData.title,
          description: formData.description || undefined,
          event_type: formData.event_type,
          start_time: startDateTime.toISOString(),
          end_time: endDateTime.toISOString(),
          location: formData.location || undefined,
          case_id: formData.case_id || undefined,
          reminder_minutes: formData.reminder_minutes,
        }),
      });

      onCreated(data);
    } catch (error: any) {
      toast({
        title: "Error",
        description: error.message || "Failed to create event",
        variant: "destructive",
      });
    } finally {
      setIsLoading(false);
    }
  };

  // Set default dates
  useEffect(() => {
    const today = new Date();
    const dateStr = today.toISOString().split("T")[0];
    setFormData((f) => ({ ...f, start_date: dateStr, end_date: dateStr }));
  }, []);

  return (
    <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4">
      <div className="bg-white dark:bg-slate-800 rounded-lg max-w-lg w-full max-h-[90vh] overflow-y-auto">
        <div className="p-6">
          <h2 className="text-xl font-bold text-slate-900 dark:text-white mb-4">
            Create New Event
          </h2>

          <form onSubmit={handleSubmit} className="space-y-4">
            {/* Title */}
            <div>
              <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">
                Event Title *
              </label>
              <input
                type="text"
                value={formData.title}
                onChange={(e) => setFormData({ ...formData, title: e.target.value })}
                placeholder="e.g., Hearing - Sharma vs State"
                className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 rounded-lg bg-white dark:bg-slate-900"
                required
              />
            </div>

            {/* Event Type */}
            <div>
              <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">
                Event Type
              </label>
              <select
                value={formData.event_type}
                onChange={(e) => setFormData({ ...formData, event_type: e.target.value })}
                className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 rounded-lg bg-white dark:bg-slate-900"
              >
                {EVENT_TYPES.map((type) => (
                  <option key={type.value} value={type.value}>
                    {type.label}
                  </option>
                ))}
              </select>
            </div>

            {/* Date & Time */}
            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">
                  Start Date *
                </label>
                <input
                  type="date"
                  value={formData.start_date}
                  onChange={(e) => setFormData({ ...formData, start_date: e.target.value })}
                  className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 rounded-lg bg-white dark:bg-slate-900"
                  required
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">
                  Start Time *
                </label>
                <input
                  type="time"
                  value={formData.start_time}
                  onChange={(e) => setFormData({ ...formData, start_time: e.target.value })}
                  className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 rounded-lg bg-white dark:bg-slate-900"
                  required
                />
              </div>
            </div>

            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">
                  End Date *
                </label>
                <input
                  type="date"
                  value={formData.end_date}
                  onChange={(e) => setFormData({ ...formData, end_date: e.target.value })}
                  className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 rounded-lg bg-white dark:bg-slate-900"
                  required
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">
                  End Time *
                </label>
                <input
                  type="time"
                  value={formData.end_time}
                  onChange={(e) => setFormData({ ...formData, end_time: e.target.value })}
                  className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 rounded-lg bg-white dark:bg-slate-900"
                  required
                />
              </div>
            </div>

            {/* Location */}
            <div>
              <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">
                Location
              </label>
              <input
                type="text"
                value={formData.location}
                onChange={(e) => setFormData({ ...formData, location: e.target.value })}
                placeholder="e.g., Delhi High Court, Room 21"
                className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 rounded-lg bg-white dark:bg-slate-900"
              />
            </div>

            {/* Case */}
            <div>
              <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">
                Related Case
              </label>
              <select
                value={formData.case_id}
                onChange={(e) => setFormData({ ...formData, case_id: e.target.value })}
                className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 rounded-lg bg-white dark:bg-slate-900"
              >
                <option value="">No case linked</option>
                {cases.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.title}
                  </option>
                ))}
              </select>
            </div>

            {/* Description */}
            <div>
              <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">
                Description
              </label>
              <textarea
                value={formData.description}
                onChange={(e) => setFormData({ ...formData, description: e.target.value })}
                placeholder="Add any notes..."
                rows={3}
                className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 rounded-lg bg-white dark:bg-slate-900"
              />
            </div>

            {/* Reminder */}
            <div>
              <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">
                Reminder
              </label>
              <select
                value={formData.reminder_minutes}
                onChange={(e) => setFormData({ ...formData, reminder_minutes: Number(e.target.value) })}
                className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 rounded-lg bg-white dark:bg-slate-900"
              >
                <option value={15}>15 minutes before</option>
                <option value={30}>30 minutes before</option>
                <option value={60}>1 hour before</option>
                <option value={120}>2 hours before</option>
                <option value={1440}>1 day before</option>
              </select>
            </div>

            {/* Actions */}
            <div className="flex justify-end gap-3 pt-4">
              <Button type="button" variant="outline" onClick={onClose}>
                Cancel
              </Button>
              <Button type="submit" disabled={isLoading}>
                {isLoading ? "Creating..." : "Create Event"}
              </Button>
            </div>
          </form>
        </div>
      </div>
    </div>
  );
}
