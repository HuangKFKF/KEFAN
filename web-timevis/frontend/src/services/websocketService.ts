import { store } from '../store/store';
import {
  setConnection,
  setConnected,
  addMessage,
  setError,
  incrementReconnectAttempts,
  resetReconnectAttempts,
} from '../store/slices/websocketSlice';
import { updateTaskProgress } from '../store/slices/trainingSlice';
import API_BASE_URL from '../config/api';

function resolveWebSocketUrl(): string {
  const pageProtocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';

  if (process.env.REACT_APP_WS_URL) {
    const configuredBase = process.env.REACT_APP_WS_URL.replace(/\/$/, '');
    return `${configuredBase}/api/v1/ws/connect`;
  }

  if (API_BASE_URL) {
    const wsBase = API_BASE_URL
      .replace(/^http:/, 'ws:')
      .replace(/^https:/, 'wss:')
      .replace(/\/$/, '');
    return `${wsBase}/api/v1/ws/connect`;
  }

  // In CRA development, connect to the frontend origin so setupProxy.js can
  // forward the WebSocket request to the backend target.
  return `${pageProtocol}//${window.location.host}/api/v1/ws/connect`;
}

class WebSocketService {
  private ws: WebSocket | null = null;
  private reconnectTimer: NodeJS.Timeout | null = null;
  private pingTimer: NodeJS.Timeout | null = null;
  private reconnectDelay = 3000;
  private maxReconnectAttempts = 5;
  private url: string;

  constructor() {
    this.url = resolveWebSocketUrl();
  }

  connect() {
    try {
      this.ws = new WebSocket(this.url);

      this.ws.onopen = this.handleOpen.bind(this);
      this.ws.onmessage = this.handleMessage.bind(this);
      this.ws.onclose = this.handleClose.bind(this);
      this.ws.onerror = this.handleError.bind(this);

      store.dispatch(setConnection(this.ws));
    } catch (error) {
      console.error('WebSocket connection failed:', error);
      store.dispatch(setError('WebSocket connection failed'));
      this.scheduleReconnect();
    }
  }

  disconnect() {
    if (this.reconnectTimer) {
      clearTimeout(this.reconnectTimer);
      this.reconnectTimer = null;
    }

    if (this.pingTimer) {
      clearInterval(this.pingTimer);
      this.pingTimer = null;
    }

    if (this.ws) {
      this.ws.close();
      this.ws = null;
    }

    store.dispatch(setConnection(null));
    store.dispatch(setConnected(false));
  }

  send(message: any) {
    if (this.ws && this.ws.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify(message));
    } else {
      console.warn('WebSocket is not connected');
    }
  }

  subscribeToTask(taskId: string) {
    this.send({
      type: 'subscribe_task',
      task_id: taskId,
    });
  }

  unsubscribeFromTask(taskId: string) {
    this.send({
      type: 'unsubscribe_task',
      task_id: taskId,
    });
  }

  ping() {
    this.send({
      type: 'ping',
    });
  }

  private handleOpen() {
    console.log('WebSocket connected:', this.url);
    store.dispatch(setConnected(true));
    store.dispatch(setError(null));
    store.dispatch(resetReconnectAttempts());

    this.ping();

    if (this.pingTimer) {
      clearInterval(this.pingTimer);
    }

    this.pingTimer = setInterval(() => {
      if (this.ws && this.ws.readyState === WebSocket.OPEN) {
        this.ping();
      }
    }, 30000);
  }

  private handleMessage(event: MessageEvent) {
    try {
      const message = JSON.parse(event.data);

      store.dispatch(addMessage(message));

      switch (message.type) {
        case 'training_progress':
          this.handleTrainingProgress(message);
          break;
        case 'task_completed':
          this.handleTaskCompleted(message);
          break;
        case 'system_notification':
          this.handleSystemNotification(message);
          break;
        case 'pong':
          console.log('Received pong from server');
          break;
        default:
          console.log('Received WebSocket message:', message);
      }
    } catch (error) {
      console.error('Failed to parse WebSocket message:', error);
    }
  }

  private handleClose(event: CloseEvent) {
    console.log('WebSocket disconnected:', event.code, event.reason);
    store.dispatch(setConnected(false));

    if (this.pingTimer) {
      clearInterval(this.pingTimer);
      this.pingTimer = null;
    }

    if (event.code !== 1000) {
      this.scheduleReconnect();
    }
  }

  private handleError(error: Event) {
    console.error('WebSocket error:', error);
    store.dispatch(setError('WebSocket connection error'));
    store.dispatch(setConnected(false));
  }

  private handleTrainingProgress(message: any) {
    const { task_id, ...progressData } = message;

    store.dispatch(
      updateTaskProgress({
        taskId: task_id,
        current_epoch: progressData.current_epoch || progressData.epoch || 0,
        progress: progressData.progress || 0,
        ...progressData,
      })
    );
  }

  private handleTaskCompleted(message: any) {
    const { task_id, status, result } = message;

    store.dispatch(
      updateTaskProgress({
        taskId: task_id,
        status,
        progress: 100,
        current_epoch: 0,
        result,
      })
    );

    if (status === 'completed') {
      this.showNotification('Training Complete', `Task ${task_id.slice(0, 8)} completed`);
    } else if (status === 'failed') {
      this.showNotification('Training Failed', `Task ${task_id.slice(0, 8)} failed`);
    }
  }

  private handleSystemNotification(message: any) {
    const { notification_type, message: text } = message;
    this.showNotification('System Notification', text, notification_type);
  }

  private scheduleReconnect() {
    const state = store.getState();
    const { reconnectAttempts, maxReconnectAttempts } = state.websocket;

    if (reconnectAttempts >= maxReconnectAttempts) {
      console.log('Max reconnection attempts reached');
      store.dispatch(setError('WebSocket reconnection failed'));
      return;
    }

    store.dispatch(incrementReconnectAttempts());

    this.reconnectTimer = setTimeout(() => {
      console.log(
        `Attempting to reconnect... (${reconnectAttempts + 1}/${maxReconnectAttempts})`
      );
      this.connect();
    }, this.reconnectDelay);
  }

  private showNotification(title: string, message: string, type: string = 'info') {
    if ('Notification' in window && Notification.permission === 'granted') {
      new Notification(title, {
        body: message,
        icon: '/favicon.ico',
      });
    }

    console.log(`${type}: ${title}: ${message}`);
  }

  static async requestNotificationPermission() {
    if ('Notification' in window && Notification.permission === 'default') {
      const permission = await Notification.requestPermission();
      return permission === 'granted';
    }
    return Notification.permission === 'granted';
  }
}

export const websocketService = new WebSocketService();

websocketService.connect();

WebSocketService.requestNotificationPermission();

export default websocketService;
