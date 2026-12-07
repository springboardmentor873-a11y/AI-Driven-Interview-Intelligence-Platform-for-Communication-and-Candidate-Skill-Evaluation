
import api from "./api";

export interface NotificationItem {
  id: number;
  title: string;
  message: string;
  notification_type: string;
  template_id: number | null;
  session_id: number | null;
  is_read: boolean;
  created_at: string | null;
}

export interface NotificationsResponse {
  total: number;
  unread_count: number;
  notifications: NotificationItem[];
}

const getAuthHeaders = () => {
  const token = sessionStorage.getItem("access_token");

  if (!token) {
    throw new Error("Authentication required. Please log in again.");
  }

  return {
    Authorization: `Bearer ${token}`,
  };
};

export const getNotifications = async (): Promise<NotificationsResponse> => {
  const response = await api.get<NotificationsResponse>(
    "/api/notifications",
    {
      headers: getAuthHeaders(),
    }
  );

  return response.data;
};

export const markNotificationAsRead = async (
  notificationId: number
) => {
  const response = await api.patch(
    `/api/notifications/${notificationId}/read`,
    {},
    {
      headers: getAuthHeaders(),
    }
  );

  return response.data;
};
