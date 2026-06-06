/**
 * Notification utilities for user feedback
 */
import { message, notification } from 'antd';
import type { ArgsProps as MessageArgsProps } from 'antd/es/message';
import type { ArgsProps as NotificationArgsProps } from 'antd/es/notification';

// ============================================================================
// Message Utilities
// ============================================================================

/**
 * Show success message
 */
export const showSuccess = (content: string, duration: number = 3): void => {
  message.success(content, duration);
};

/**
 * Show error message
 */
export const showError = (content: string, duration: number = 5): void => {
  message.error(content, duration);
};

/**
 * Show warning message
 */
export const showWarning = (content: string, duration: number = 4): void => {
  message.warning(content, duration);
};

/**
 * Show info message
 */
export const showInfo = (content: string, duration: number = 3): void => {
  message.info(content, duration);
};

/**
 * Show loading message
 */
export const showLoading = (content: string = 'Loading...'): (() => void) => {
  return message.loading(content, 0);
};

// ============================================================================
// Notification Utilities
// ============================================================================

/**
 * Show success notification
 */
export const notifySuccess = (
  message: string,
  description?: string,
  duration: number = 4.5
): void => {
  notification.success({
    message,
    description,
    duration,
    placement: 'topRight'
  });
};

/**
 * Show error notification
 */
export const notifyError = (
  message: string,
  description?: string,
  duration: number = 0
): void => {
  notification.error({
    message,
    description,
    duration,
    placement: 'topRight'
  });
};

/**
 * Show warning notification
 */
export const notifyWarning = (
  message: string,
  description?: string,
  duration: number = 4.5
): void => {
  notification.warning({
    message,
    description,
    duration,
    placement: 'topRight'
  });
};

/**
 * Show info notification
 */
export const notifyInfo = (
  message: string,
  description?: string,
  duration: number = 4.5
): void => {
  notification.info({
    message,
    description,
    duration,
    placement: 'topRight'
  });
};

// ============================================================================
// Recommendation-specific notifications
// ============================================================================

/**
 * Show recommendation success notification
 */
export const notifyRecommendationSuccess = (count: number, strategy: string): void => {
  notifySuccess(
    'Recommendation Complete',
    `Successfully recommended ${count} samples using ${strategy} strategy.`,
    3
  );
};

/**
 * Show feedback success notification
 */
export const notifyFeedbackSuccess = (acceptedCount: number, rejectedCount: number): void => {
  notifySuccess(
    'Feedback Submitted',
    `Recorded ${acceptedCount} accepted and ${rejectedCount} rejected samples.`,
    3
  );
};

/**
 * Show anomaly detection success notification
 */
export const notifyAnomalySuccess = (anomalyCount: number, cleanCount: number): void => {
  notifySuccess(
    'Anomaly Detection Complete',
    `Detected ${anomalyCount} anomalies and ${cleanCount} clean samples.`,
    3
  );
};

/**
 * Show API error notification
 */
export const notifyAPIError = (error: any): void => {
  const message = error?.message || 'An error occurred';
  const description = error?.detail || error?.response?.data?.detail || 'Please try again later.';
  
  notifyError('API Error', `${message}\n${description}`);
};

/**
 * Show network error notification
 */
export const notifyNetworkError = (): void => {
  notifyError(
    'Network Error',
    'Unable to connect to the server. Please check your connection and try again.'
  );
};

/**
 * Show validation error notification
 */
export const notifyValidationError = (field: string, message: string): void => {
  notifyWarning(
    'Validation Error',
    `${field}: ${message}`
  );
};

// ============================================================================
// Progress notifications
// ============================================================================

/**
 * Show progress notification with key
 */
export const notifyProgress = (
  key: string,
  message: string,
  description?: string
): void => {
  notification.info({
    key,
    message,
    description,
    duration: 0,
    placement: 'topRight'
  });
};

/**
 * Update progress notification
 */
export const updateProgress = (
  key: string,
  message: string,
  description?: string
): void => {
  notification.info({
    key,
    message,
    description,
    duration: 0,
    placement: 'topRight'
  });
};

/**
 * Close progress notification
 */
export const closeProgress = (key: string): void => {
  notification.destroy(key);
};

// ============================================================================
// Batch operations
// ============================================================================

/**
 * Destroy all messages
 */
export const destroyAllMessages = (): void => {
  message.destroy();
};

/**
 * Destroy all notifications
 */
export const destroyAllNotifications = (): void => {
  notification.destroy();
};

/**
 * Destroy all feedback
 */
export const destroyAll = (): void => {
  destroyAllMessages();
  destroyAllNotifications();
};
