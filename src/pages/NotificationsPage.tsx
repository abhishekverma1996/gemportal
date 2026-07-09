import { useEffect, useState, type ComponentType } from 'react';
import { useNavigate } from 'react-router-dom';
import { Bell, Clock3, RefreshCcw, Star, Trophy, ArrowRight } from 'lucide-react';
import { getFullApiUrl } from '@/lib/api-config';

interface UserNotification {
  id: number;
  bid_id: number;
  bid_no?: string;
  notif_type: string;
  notif_date: string;
  score?: number;
  title?: string;
  message?: string;
  is_read: boolean;
  created_at: string;
  ministry_state_name?: string;
  organisation_name?: string;
  consignee_city?: string;
  item_category?: string;
  estimated_bid_value?: string;
  emd_amount?: string;
  end_date?: string;
  bid_end_datetime?: string;
}

interface BidContext {
  bid_no: string;
  ministry_state_name?: string;
  organisation_name?: string;
  consignee_city?: string;
  item_category?: string;
  estimated_bid_value?: string;
  emd_amount?: string;
  end_date?: string;
  bid_end_datetime?: string;
}

type NotificationMeta = {
  label: string;
  subtitle: string;
  chipClass: string;
  icon: ComponentType<{ className?: string }>;
  cardClass: string;
  iconWrapClass: string;
};

const parseExtensionCount = (notification: UserNotification): number | null => {
  const sourceText = `${notification.title || ''} ${notification.message || ''}`;
  const xMatch = sourceText.match(/\(x(\d+)\)/i);
  if (xMatch?.[1]) return Number(xMatch[1]);
  const countMatch = sourceText.match(/extension\s*count\s*:\s*(\d+)/i);
  if (countMatch?.[1]) return Number(countMatch[1]);
  return null;
};

const getNotificationMeta = (n: UserNotification): NotificationMeta => {
  const type = String(n.notif_type || '').toLowerCase();

  if (type === 'favorite_daily' || type === 'fav_start' || type === 'fav_expiring' || type === 'fav_extended') {
    return {
      label: 'Favorite Alert',
      subtitle: 'Daily favorite bid reminder',
      chipClass: 'bg-amber-200/80 text-amber-900 border border-amber-300/80',
      icon: Star,
      cardClass: 'border-amber-300 bg-gradient-to-br from-amber-50 via-white to-orange-50 shadow-[0_8px_24px_-18px_rgba(217,119,6,0.65)]',
      iconWrapClass: 'bg-amber-100 text-amber-700 border border-amber-200',
    };
  }

  if (type === 'top5_extended') {
    return {
      label: 'Top Score Extended',
      subtitle: 'High-score bid got extended',
      chipClass: 'bg-emerald-200/80 text-emerald-900 border border-emerald-300/80',
      icon: Clock3,
      cardClass: 'border-emerald-300 bg-gradient-to-br from-emerald-50 via-white to-teal-50 shadow-[0_8px_24px_-18px_rgba(5,150,105,0.7)]',
      iconWrapClass: 'bg-emerald-100 text-emerald-700 border border-emerald-200',
    };
  }

  if (type === 're_extended') {
    const extCount = parseExtensionCount(n);
    const extensionText = extCount && extCount > 1 ? `Extended ${extCount} times` : 'Extended again';
    return {
      label: 'Re-Extended',
      subtitle: extensionText,
      chipClass: 'bg-lime-200/80 text-lime-900 border border-lime-300/80',
      icon: RefreshCcw,
      cardClass: 'border-lime-300 bg-gradient-to-br from-lime-50 via-white to-emerald-50 shadow-[0_8px_24px_-18px_rgba(101,163,13,0.7)]',
      iconWrapClass: 'bg-lime-100 text-lime-700 border border-lime-200',
    };
  }

  if (type === 'top5_found' || type === 'top_score') {
    return {
      label: 'Top Score New',
      subtitle: 'New high-score bid found',
      chipClass: 'bg-cyan-200/80 text-cyan-900 border border-cyan-300/80',
      icon: Trophy,
      cardClass: 'border-cyan-300 bg-gradient-to-br from-cyan-50 via-white to-sky-50 shadow-[0_8px_24px_-18px_rgba(14,116,144,0.7)]',
      iconWrapClass: 'bg-cyan-100 text-cyan-700 border border-cyan-200',
    };
  }

  return {
    label: 'Bid Update',
    subtitle: 'Notification',
    chipClass: 'bg-blue-200/80 text-blue-900 border border-blue-300/80',
    icon: Bell,
    cardClass: 'border-blue-200 bg-gradient-to-br from-blue-50 via-white to-indigo-50 shadow-[0_8px_24px_-18px_rgba(37,99,235,0.55)]',
    iconWrapClass: 'bg-blue-100 text-blue-700 border border-blue-200',
  };
};

const getReadableTitle = (n: UserNotification) => {
  const title = n.title || 'Bid update';
  if (String(n.notif_type || '').toLowerCase() === 're_extended') {
    return title.replace(/\s*\(x\d+\)\s*/gi, ' ').trim();
  }
  if (n.bid_no) {
    return title.replace(new RegExp(n.bid_no.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), 'gi'), '').replace(/\s{2,}/g, ' ').trim();
  }
  return title.trim();
};

const getReadableMessage = (n: UserNotification) => {
  const fallback = `Notification generated on ${n.notif_date}`;
  const raw = (n.message || fallback).trim();
  if (!n.bid_no) return raw;
  return raw
    .replace(new RegExp(n.bid_no.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), 'gi'), '')
    .replace(/\bBid\b\s*/gi, '')
    .replace(/\s{2,}/g, ' ')
    .trim();
};

const cleanText = (value?: string) => {
  const raw = String(value || '').trim();
  return raw.length ? raw : '';
};

const parseBidDate = (value?: string) => {
  const raw = cleanText(value);
  if (!raw) return null;

  const ddmmyyyyMatch = raw.match(
    /^(\d{1,2})-(\d{1,2})-(\d{4})(?:\s+(\d{1,2}):(\d{2})(?:\s*(AM|PM))?)?$/i
  );
  if (ddmmyyyyMatch) {
    const [, dayStr, monthStr, yearStr, hourStr, minuteStr, meridiem] = ddmmyyyyMatch;
    let hours = hourStr ? Number(hourStr) : 0;
    const minutes = minuteStr ? Number(minuteStr) : 0;

    if (meridiem) {
      const upperMeridiem = meridiem.toUpperCase();
      if (upperMeridiem === 'PM' && hours < 12) hours += 12;
      if (upperMeridiem === 'AM' && hours === 12) hours = 0;
    }

    const parsed = new Date(Number(yearStr), Number(monthStr) - 1, Number(dayStr), hours, minutes);
    return Number.isNaN(parsed.getTime()) ? null : parsed;
  }

  const parsed = new Date(raw);
  return Number.isNaN(parsed.getTime()) ? null : parsed;
};

const formatDateLabel = (value?: string) => {
  const raw = cleanText(value);
  if (!raw) return 'View Analytics';
  return raw;
};

const getClosingLabel = (value?: string) => {
  const raw = cleanText(value);
  if (!raw) return '';
  const end = parseBidDate(raw);
  if (!end) return '';
  const now = new Date();
  const endDay = new Date(end.getFullYear(), end.getMonth(), end.getDate()).getTime();
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime();
  const diffDays = Math.ceil((endDay - today) / (1000 * 60 * 60 * 24));
  if (diffDays < 0) return 'Closed';
  if (diffDays === 0) return 'Closing Today';
  if (diffDays === 1) return '1 Day to go';
  return `${diffDays} Days to go`;
};

const isPastNotificationDate = (value?: string) => {
  const raw = cleanText(value);
  if (!raw) return false;
  const parsed = new Date(raw);
  if (Number.isNaN(parsed.getTime())) return false;
  const notificationDay = new Date(parsed.getFullYear(), parsed.getMonth(), parsed.getDate()).getTime();
  const today = new Date();
  const todayDay = new Date(today.getFullYear(), today.getMonth(), today.getDate()).getTime();
  return notificationDay < todayDay;
};

export default function NotificationsPage() {
  const navigate = useNavigate();
  const [notifications, setNotifications] = useState<UserNotification[]>([]);
  const [bidContextByNo, setBidContextByNo] = useState<Record<string, BidContext>>({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [markingReadId, setMarkingReadId] = useState<number | null>(null);
  const [markingAllRead, setMarkingAllRead] = useState(false);
  const [deletingRead, setDeletingRead] = useState(false);
  const [deletingAll, setDeletingAll] = useState(false);
  const [showUnreadOnly, setShowUnreadOnly] = useState(false);

  const loadBidContext = async (bidNos: string[], token: string | null) => {
    if (!bidNos.length) return;
    try {
      const lookup: Record<string, BidContext> = {};
      const bidNoSet = new Set(bidNos);
      const headers = token ? { Authorization: `Bearer ${token}` } : {};
      const user = localStorage.getItem('user') ? JSON.parse(localStorage.getItem('user')!) : null;
      const userId = user?.id;
      if (!userId) return;

      const controller = new AbortController();
      const timer = window.setTimeout(() => controller.abort(), 8000);
      const response = await fetch(getFullApiUrl(`dashboard/${userId}/high-priority`), {
        headers,
        signal: controller.signal,
      });
      window.clearTimeout(timer);
      if (!response.ok) return;

      const payload = await response.json();
      const bidRows = Array.isArray(payload?.data) ? payload.data : [];

      bidRows.forEach((row: any) => {
        const bidNo = String(row.bid_no || row.bidNo || '').trim();
        if (!bidNo || !bidNoSet.has(bidNo) || lookup[bidNo]) return;
        lookup[bidNo] = {
          bid_no: bidNo,
          ministry_state_name: row.ministry_state_name || row.ministryStateName || '',
          organisation_name: row.organisation_name || row.organisationName || '',
          consignee_city: row.consignee_city || row.consigneeCity || '',
          item_category: row.item_category || row.itemCategory || row.boq_title || row.boqTitle || '',
          estimated_bid_value: row.estimated_bid_value || row.estimatedBidValue || '',
          emd_amount: row.emd_amount || row.emdAmount || '',
          end_date: row.end_date || row.endDate || '',
          bid_end_datetime: row.bid_end_datetime || row.bidEndDateTime || '',
        };
      });

      // Fallback: fetch missing bid context directly by bid_no
      const missingBidNos = bidNos.filter((bidNo) => !lookup[bidNo]);
      if (missingBidNos.length) {
        const detailRequests = missingBidNos.map(async (bidNo) => {
          try {
            const response = await fetch(getFullApiUrl(`bid/${encodeURIComponent(bidNo)}`), {
              headers,
            });
            if (!response.ok) return;
            const payload = await response.json();
            if (!payload?.success || !payload?.data) return;
            const row = payload.data;
            const normalizedBidNo = String(row.bidNo || bidNo).trim();
            if (!normalizedBidNo || lookup[normalizedBidNo]) return;
            lookup[normalizedBidNo] = {
              bid_no: normalizedBidNo,
              ministry_state_name: row.ministryStateName || '',
              organisation_name: row.organisationName || '',
              consignee_city: row.consigneeCity || '',
              item_category: row.itemCategory || row.boqTitle || '',
              estimated_bid_value: row.estimatedBidValue || '',
              emd_amount: row.emdAmount || '',
              end_date: row.endDate || '',
              bid_end_datetime: row.bidEndDateTime || '',
            };
          } catch {
            // ignore per-bid errors
          }
        });
        await Promise.all(detailRequests);
      }

      setBidContextByNo(lookup);
    } catch {
      // non-blocking, keep notifications visible even if context fetch fails
    }
  };

  useEffect(() => {
    const loadNotifications = async () => {
      try {
        setLoading(true);
        setError(null);
        const token = localStorage.getItem('token');
        const response = await fetch(getFullApiUrl('notifications?page=1&page_size=100'), {
          headers: token ? { Authorization: `Bearer ${token}` } : {},
        });

        if (!response.ok) {
          throw new Error(`Failed to fetch notifications (${response.status})`);
        }

        const payload = await response.json();
        const rows = Array.isArray(payload?.data) ? payload.data : [];
        const normalizedRows: UserNotification[] = rows.map((row: any, idx: number) => {
          const parsedScore = Number(row.score);
          return ({
          id: Number(row.id ?? row.notification_id ?? idx + 1),
          bid_id: Number(row.bid_id ?? row.bidId ?? 0),
          bid_no: row.bid_no ?? row.bidNo ?? row.bid_number ?? undefined,
          notif_type: row.notif_type ?? row.notification_type ?? row.type ?? 'Update',
          notif_date: row.notif_date ?? row.notification_date ?? row.created_at ?? '',
          score: Number.isFinite(parsedScore) ? parsedScore : undefined,
          title: row.title ?? row.notification_title ?? undefined,
          message: row.message ?? row.notification_message ?? undefined,
          is_read: Boolean(row.is_read ?? row.read ?? false),
          created_at: row.created_at ?? row.createdAt ?? row.notif_date ?? '',
          ministry_state_name: row.ministry_state_name ?? row.ministryStateName ?? undefined,
          organisation_name: row.organisation_name ?? row.organisationName ?? undefined,
          consignee_city: row.consignee_city ?? row.consigneeCity ?? undefined,
          item_category: row.item_category ?? row.itemCategory ?? row.boq_title ?? undefined,
          estimated_bid_value: row.estimated_bid_value ?? row.estimatedBidValue ?? undefined,
          emd_amount: row.emd_amount ?? row.emdAmount ?? undefined,
          end_date: row.end_date ?? row.endDate ?? undefined,
          bid_end_datetime: row.bid_end_datetime ?? row.bidEndDateTime ?? undefined,
        })});
        setNotifications(normalizedRows);

        // Background-only context fetch; never block initial notification rendering.
        const bidNos = Array.from(new Set(normalizedRows.map((r) => String(r.bid_no || '').trim()).filter(Boolean)));
        void loadBidContext(bidNos, token);
      } catch (e) {
        setError(e instanceof Error ? e.message : 'Failed to load notifications');
      } finally {
        setLoading(false);
      }
    };

    loadNotifications();
  }, []);

  const markAsRead = async (notificationId: number) => {
    const token = localStorage.getItem('token');
    try {
      setMarkingReadId(notificationId);
      const response = await fetch(getFullApiUrl(`notifications/${notificationId}/read`), {
        method: 'PATCH',
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      });
      if (response.ok) {
        setNotifications((prev) =>
          prev.map((item) => (item.id === notificationId ? { ...item, is_read: true } : item))
        );
      }
    } catch {
      // non-blocking
    } finally {
      setMarkingReadId(null);
    }
  };

  const openInAnalytics = async (notification: UserNotification) => {
    if (!notification.bid_no) return;
    if (!notification.is_read) {
      await markAsRead(notification.id);
    }
    navigate(`/analytics?bid=${encodeURIComponent(notification.bid_no)}`, {
      state: { bidNo: notification.bid_no },
    });
  };

  const markAllRead = async () => {
    const unread = notifications.filter((n) => !n.is_read);
    if (!unread.length) return;
    const token = localStorage.getItem('token');
    setMarkingAllRead(true);
    try {
      const response = await fetch(getFullApiUrl('notifications/read-all'), {
        method: 'PATCH',
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      });
      if (!response.ok) return;
      setNotifications((prev) => prev.map((n) => ({ ...n, is_read: true })));
    } finally {
      setMarkingAllRead(false);
    }
  };

  const deleteAll = async () => {
    const token = localStorage.getItem('token');
    setDeletingAll(true);
    try {
      const response = await fetch(getFullApiUrl('notifications'), {
        method: 'DELETE',
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      });
      if (!response.ok) return;
      setNotifications([]);
    } finally {
      setDeletingAll(false);
    }
  };

  const deleteRead = async () => {
    const token = localStorage.getItem('token');
    setDeletingRead(true);
    try {
      const response = await fetch(getFullApiUrl('notifications/read'), {
        method: 'DELETE',
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      });
      if (!response.ok) return;
      setNotifications((prev) => prev.filter((n) => !n.is_read));
    } finally {
      setDeletingRead(false);
    }
  };

  const displayedNotifications = showUnreadOnly
    ? notifications.filter((n) => !n.is_read)
    : notifications;
  const unreadCount = notifications.filter((n) => !n.is_read).length;

  if (loading) {
    return <p className="text-sm text-muted-foreground">Loading notifications...</p>;
  }

  if (error) {
    return <p className="text-sm text-destructive">{error}</p>;
  }

  if (!displayedNotifications.length) {
    return <p className="text-sm text-muted-foreground">No notifications available yet.</p>;
  }

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Bell className="h-5 w-5 text-primary" />
          <h1 className="text-xl font-semibold text-foreground">Notifications</h1>
        </div>
        <div className="flex items-center gap-4">
          <div className="text-xs text-muted-foreground">
            Unread: <span className="font-semibold text-foreground">{unreadCount}</span>
          </div>
          <button
            type="button"
            onClick={() => setShowUnreadOnly((prev) => !prev)}
            className="text-xs font-medium text-primary hover:underline"
          >
            {showUnreadOnly ? 'View All' : 'View Unread'}
          </button>
          <button
            type="button"
            onClick={() => void markAllRead()}
            disabled={!unreadCount || markingAllRead}
            className="text-xs font-medium text-primary hover:underline disabled:text-muted-foreground disabled:no-underline"
          >
            {markingAllRead ? 'Marking...' : 'Mark All Read'}
          </button>
          <button
            type="button"
            onClick={() => void deleteRead()}
            disabled={!notifications.some((n) => n.is_read) || deletingRead}
            className="text-xs font-medium text-primary hover:underline disabled:text-muted-foreground disabled:no-underline"
          >
            {deletingRead ? 'Deleting...' : 'Delete Read'}
          </button>
          <button
            type="button"
            onClick={() => void deleteAll()}
            disabled={!notifications.length || deletingAll}
            className="text-xs font-medium text-primary hover:underline disabled:text-muted-foreground disabled:no-underline"
          >
            {deletingAll ? 'Deleting...' : 'Delete All'}
          </button>
        </div>
      </div>

      <div className="space-y-3">
        {displayedNotifications.map((n) => (
          (() => {
            const meta = getNotificationMeta(n);
            const Icon = meta.icon;
            const extensionCount = parseExtensionCount(n);
            const context = n.bid_no ? bidContextByNo[n.bid_no] : undefined;
            const isExpiredFallback = Boolean(n.bid_no) && !context && !n.is_read && isPastNotificationDate(n.notif_date || n.created_at);
            const org = cleanText(n.organisation_name) || cleanText(context?.organisation_name) || 'N/A';
            const city = cleanText(n.consignee_city) || cleanText(context?.consignee_city) || 'N/A';
            const item = getReadableTitle(n) || cleanText(n.item_category) || cleanText(context?.item_category) || 'N/A';
            const bidAmount = cleanText(n.estimated_bid_value) || cleanText(context?.estimated_bid_value) || 'View Analytics';
            const emd = cleanText(n.emd_amount) || cleanText(context?.emd_amount) || 'View Analytics';
            const endDateRaw = cleanText(n.end_date) || cleanText(context?.end_date);
            const endDate = formatDateLabel(endDateRaw);
            const closingLabel = getClosingLabel(endDateRaw);
            return (
              <div
                key={n.id}
                className={`rounded-2xl border p-4 transition-all duration-200 ${meta.cardClass} ${n.bid_no ? 'cursor-pointer hover:-translate-y-[1px] hover:shadow-md' : ''} ${!n.is_read ? 'ring-2 ring-primary/20' : 'opacity-90'}`}
                onClick={() => {
                  if (n.bid_no) {
                    void openInAnalytics(n);
                  }
                }}
                role={n.bid_no ? 'button' : undefined}
                tabIndex={n.bid_no ? 0 : undefined}
                onKeyDown={(e) => {
                  if (n.bid_no && (e.key === 'Enter' || e.key === ' ')) {
                    e.preventDefault();
                    void openInAnalytics(n);
                  }
                }}
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className={`inline-flex h-7 w-7 items-center justify-center rounded-full ${meta.iconWrapClass}`}>
                      <Icon className="h-4 w-4" />
                    </span>
                    <span className={`rounded-full px-2 py-1 text-xs font-semibold ${meta.chipClass}`}>
                      {meta.label}
                    </span>
                    <span className="text-xs text-muted-foreground">{meta.subtitle}</span>
                    {String(n.notif_type || '').toLowerCase() === 're_extended' && extensionCount ? (
                      <span className="rounded-full bg-emerald-600 px-2 py-0.5 text-[10px] font-semibold text-white">
                        Extended {extensionCount} times
                      </span>
                    ) : null}
                  </div>
                  {isExpiredFallback ? (
                    <span className="rounded-full bg-destructive px-2 py-0.5 text-[10px] font-semibold text-destructive-foreground">
                      EXPIRED
                    </span>
                  ) : !n.is_read ? (
                    <span className="rounded-full bg-primary px-2 py-0.5 text-[10px] font-semibold text-primary-foreground">
                      NEW
                    </span>
                  ) : null}
                </div>

                <p className="mt-2 text-sm font-semibold text-foreground">
                  GEM No: {n.bid_no || 'N/A'} | {org} | {city}
                </p>
                <p className="mt-1 text-sm text-foreground">
                  {item}
                </p>
                <div className="mt-1 flex flex-wrap items-center justify-between gap-2 text-sm text-muted-foreground">
                  <div className="flex flex-wrap items-center gap-2">
                    <span>Bid Amount: {bidAmount}</span>
                    <span>|</span>
                    <span>EMD: {emd}</span>
                    <span>|</span>
                    <span>End Date: {endDate}</span>
                  </div>
                  {closingLabel ? (
                    <span className="font-semibold text-foreground">{closingLabel}</span>
                  ) : null}
                </div>
                {typeof n.score === 'number' ? (
                  <div className="mt-1">
                    <span className="rounded-full bg-white/85 px-2 py-0.5 text-xs font-semibold text-foreground shadow-sm">
                      Score: {n.score}
                    </span>
                  </div>
                ) : null}

                <div className="mt-3 flex items-center justify-between">
                  <p className="text-xs text-muted-foreground">{n.created_at}</p>
                  {n.bid_no ? (
                    <button
                      type="button"
                      className="inline-flex items-center gap-1 text-xs font-medium text-primary hover:underline"
                      onClick={(e) => {
                        e.stopPropagation();
                        void openInAnalytics(n);
                      }}
                      disabled={markingReadId === n.id}
                    >
                      Open in Analytics
                      <ArrowRight className="h-3.5 w-3.5" />
                    </button>
                  ) : null}
                </div>
              </div>
            );
          })()
        ))}
      </div>
    </div>
  );
}
